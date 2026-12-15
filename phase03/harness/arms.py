"""Training arms A1-A5 (design 8.3) on MLX, as used by the E0 timing runs.

    model, tok = load(path)
    info = setup_arm(model, "A4", new_layers=4)      # freezes, adds parameters, returns counts
    step = make_step(model, optimizer)                # compiled train step on (B, L) token batches

A1  full fine-tune: every weight trainable (M0 only).
A2  LoRA on every linear layer of every block, base frozen (QLoRA when the base is 4-bit).
A3  = A2's code path; the 20% replay is a property of the data, not of the model.
A4  block expansion (LLaMA Pro): copies of evenly spaced blocks, dequantised to bf16 and initialised as identities
    (output projections zeroed in pre-norm blocks, output-norm gains zeroed in post-norm blocks), inserted after
    their source; only the new blocks train.
    From 13 Nov `setup_arm` inserts the new blocks into the model's block list (`insert_blocks`), so training,
    generation, caches and checkpoints treat them as ordinary blocks. The E0 timing runs used a training-only wrapper
    (`Expanded`, still available as `a4="wrap"`); `scripts/a4_insert_check.py` showed both give identical logits,
    generations, loss and new-block gradients on all four models (results/E0_a4_insert_check.json, 13 Nov 12:20).
A5  expert adapters: four LoRA experts per linear layer (knowledge, dialogue, planning, code), trained one after
    the other on their own group's data, plus a small router; per step exactly one expert is active.

Two stages (design 8.4; 14 Nov): the skill stage of A2/A3 stacks a second LoRA on the frozen first (`stack_lora`,
`StackedLoRA`), A5 a second set of experts on the frozen first (`add_experts(..., stack=True)`); A4 continues the same
inserted blocks and A1 all weights. `set_active(model, e)` selects expert e in every expert layer, stacked or not
(-1: no expert, the base model alone, used by the A5 router's features).

Losses (14 Nov): `loss_plain` and `loss_chunked` take an optional 0/1 `mask` over the *targets* (shape of
batch[:, 1:]) and `reduction` ("mean" over the masked targets, or "sum"). Without a mask and with the default mean,
both run exactly the code they ran before (bit-identical values and gradients).
"""
import copy
import math

import mlx.core as mx
import mlx.nn as nn
from mlx.utils import tree_flatten
from mlx_lm.tuner.lora import LoRALinear
from mlx_lm.tuner.trainer import grad_checkpoint
from mlx_lm.tuner.utils import linear_to_lora_layers

LORA = {"rank": 64, "scale": 2.0, "dropout": 0.0}       # about 2% of an 8B model; tuned in the M0 sweep (10.5)
EXPERTS = ["knowledge", "dialogue", "planning", "code"]
EXPERT_RANK = 16                                         # 4 x 16 = the parameter budget of one rank-64 LoRA


def layers_of(model):
    return model.layers            # mlx-lm models expose the block list (the same list object) as .layers


def count(params):
    return sum(v.size for _, v in tree_flatten(params))


def total_params(model):
    """Parameters as the model sees them: quantised weights counted at their logical size."""
    n = 0
    for _, m in model.named_modules():
        if isinstance(m, nn.QuantizedLinear):
            n += m.weight.shape[0] * m.weight.shape[1] * 32 // m.bits
            n += 0 if "bias" not in m else m.bias.size
        elif isinstance(m, nn.Linear):
            n += m.weight.size + (m.bias.size if "bias" in m else 0)
        elif isinstance(m, nn.QuantizedEmbedding):
            n += m.weight.shape[0] * m.weight.shape[1] * 32 // m.bits
        elif isinstance(m, nn.Embedding):
            n += m.weight.size
    return n


# ------------------------------------------------------------------ A4: block expansion
def _dense(q):
    w = mx.dequantize(q.weight, q.scales, q.get("biases"), q.group_size, q.bits, mode=getattr(q, "mode", "affine"))
    out_dims, in_dims = w.shape
    lin = nn.Linear(in_dims, out_dims, bias="bias" in q)
    lin.weight = w.astype(mx.bfloat16)
    if "bias" in q:
        lin.bias = q.bias.astype(mx.bfloat16)
    return lin


def _dequantise(module):
    for name, child in list(module.children().items()):
        if isinstance(child, nn.QuantizedLinear):
            module[name] = _dense(child)
        elif isinstance(child, nn.Module):
            _dequantise(child)
        elif isinstance(child, list):
            for i, c in enumerate(child):
                if isinstance(c, nn.QuantizedLinear):
                    child[i] = _dense(c)
                elif isinstance(c, nn.Module):
                    _dequantise(c)


POST_NORMS = ("post_attention_layernorm", "post_feedforward_layernorm", "post_feedforward_layernorm_1",
              "post_feedforward_layernorm_2", "post_per_layer_input_norm")


def _identity_init(block):
    """Make a copied block pass its input through unchanged.

    Pre-norm blocks (Qwen3, Llama: x + f(norm(x))): zero the projections that write into the residual stream, as in
    LLaMA Pro. Post-norm and sandwich blocks (OLMo 2 and 3, Gemma 4: x + norm(f(x))): zeroing a projection is not
    stable, because the output norm rescales the first small update to full size; the output norms' gains are zeroed
    instead, and grow from zero as they train. (In pre-norm models `post_attention_layernorm` is the norm *before* the
    MLP, so the two cases are told apart by the presence of `post_feedforward_layernorm`.)"""
    zeroed = []
    post_norm = "post_feedforward_layernorm" in block or "post_feedforward_layernorm_1" in block
    if post_norm:
        for name in POST_NORMS:
            if name in block and isinstance(block[name], nn.RMSNorm):
                block[name].weight = mx.zeros_like(block[name].weight)
                zeroed.append(name + ".weight")
    else:
        for name, m in block.named_modules():
            last = name.split(".")[-1]
            if last in ("o_proj", "down_proj", "out_proj", "wo", "w2") and isinstance(m, nn.Linear):
                m.weight = mx.zeros_like(m.weight)
                if "bias" in m:
                    m.bias = mx.zeros_like(m.bias)
                zeroed.append(name)
    if "layer_scalar" in block and block["layer_scalar"] is not None:          # Gemma 4 scales each block's output
        block["layer_scalar"] = mx.ones_like(block["layer_scalar"])
    return zeroed


class Expanded(nn.Module):
    """Training-only wrapper: the original block, then the new block on its output (no KV cache for the new block)."""

    def __init__(self, orig, new):
        super().__init__()
        self.orig = orig
        self.new = new

    def __getattr__(self, key):
        """Attributes the model reads from its blocks (Gemma 4: `layer_type`, for the mask) come from the original."""
        if key in self:
            return self[key]
        if key not in ("orig", "new") and "orig" in self:
            return getattr(self["orig"], key)
        raise AttributeError(key)

    def __call__(self, x, *args, **kwargs):
        out = self.orig(x, *args, **kwargs)
        if isinstance(out, tuple):                       # Gemma 4: (h, shared_kv, offset)
            h, kvs, off = out
            mask = args[0] if args else kwargs.get("mask")
            h2, _, _ = self.new(h, mask, None, per_layer_input=kwargs.get("per_layer_input"))
            return h2, kvs, off
        mask = args[0] if args else kwargs.get("mask")
        return self.new(out, mask, None)


def expand_blocks(model, k):
    layers = layers_of(model)
    n = len(layers)
    eligible = [i for i, l in enumerate(layers)
                if getattr(getattr(l, "self_attn", None), "has_kv", True)]     # Gemma 4: not a KV-shared block
    want = [round((j + 1) * n / k) - 1 for j in range(k)]
    picks = []
    for w in want:                                       # nearest eligible block to each evenly spaced position
        c = min((i for i in eligible if i not in picks), key=lambda i: abs(i - w))
        picks.append(c)
    model.freeze()
    zeroed = []
    for i in sorted(picks):
        new = copy.deepcopy(layers[i])
        _dequantise(new)
        zeroed = _identity_init(new)
        new.unfreeze()
        layers[i] = Expanded(layers[i], new)
    return sorted(picks), zeroed


def _pick(layers, k):
    n = len(layers)
    eligible = [i for i, l in enumerate(layers) if getattr(getattr(l, "self_attn", None), "has_kv", True)]
    picks = []
    for w in [round((j + 1) * n / k) - 1 for j in range(k)]:
        picks.append(min((i for i in eligible if i not in picks), key=lambda i: abs(i - w)))
    return sorted(picks)


def insert_blocks(model, k=None, picks=None):
    """A4 for training *and* inference: the identity-initialised copies are inserted into the model's block list as
    real blocks, after their source block, so the model's own forward pass, KV caches (`make_cache`), masks and
    generation handle them like any other block. The model's bookkeeping is updated: the block count, and where the
    family keeps them, the per-block attention types (OLMo 3, Gemma 4), OLMo 3's mask indices and Gemma 4's KV
    sources. Gemma 4 variants with per-layer inputs or shared KV blocks are refused (the 12B model has neither).

    Returns (picks, positions, zeroed): source blocks, the new blocks' indices in the expanded list, zeroed tensors.
    Given the same picks, the expansion is deterministic, so a checkpoint needs only the new blocks' weights."""
    lm = _lm(model)
    inner, args = lm.model, lm.args
    layers = layers_of(model)
    if getattr(args, "hidden_size_per_layer_input", 0) or getattr(args, "num_kv_shared_layers", 0):
        raise NotImplementedError("A4 insertion: per-layer inputs or shared KV blocks are not supported")
    picks = sorted(picks) if picks is not None else _pick(layers, k)
    model.freeze()
    zeroed = []
    types = list(args.layer_types) if isinstance(getattr(args, "layer_types", None), list) else None
    for i in reversed(picks):                            # from the end, so earlier indices stay valid
        new = copy.deepcopy(layers[i])
        _dequantise(new)
        zeroed = _identity_init(new)
        new.unfreeze()
        layers.insert(i + 1, new)
        if types is not None:
            types.insert(i + 1, types[i])
    positions = [p + 1 + r for r, p in enumerate(picks)]
    args.num_hidden_layers = len(layers)
    if hasattr(inner, "num_hidden_layers"):
        inner.num_hidden_layers = len(layers)
    if types is not None:
        args.layer_types = types
        if hasattr(inner, "layer_types"):                # OLMo 3 keeps its own reference and two mask indices
            inner.layer_types = types
            inner.swa_idx = types.index("sliding_attention") if "sliding_attention" in types else 0
            inner.ga_idx = types.index("full_attention") if "full_attention" in types else 0
    if hasattr(inner, "previous_kvs"):                   # Gemma 4 without shared KV: every block uses its own
        inner.previous_kvs = list(range(len(layers)))
    return picks, positions, zeroed


def new_block_weights(model, positions):
    """The trained weights of the inserted blocks only (what an A4 checkpoint keeps), keyed as in the model."""
    flat = dict(tree_flatten(model.parameters()))
    keep = {f"layers.{p}." for p in positions}
    return {k: v for k, v in flat.items() if any(f".{s}" in f".{k}" for s in keep)}


# ------------------------------------------------------------------ A5: expert adapters
def io_dims(layer):
    """(input, output) dimensions of a linear layer, plain, quantised or already adapted."""
    if isinstance(layer, (ExpertLoRA, StackedLoRA)):
        return layer.in_dims, layer.out_dims
    if isinstance(layer, LoRALinear):
        return layer.lora_a.shape[0], layer.lora_b.shape[1]
    out_dims, in_dims = layer.weight.shape
    if isinstance(layer, nn.QuantizedLinear):
        in_dims = in_dims * 32 // layer.bits
    return in_dims, out_dims


class ExpertLoRA(nn.Module):
    """n LoRA experts beside one base layer; `active` picks the one in use (-1: none, the base alone). The base may
    itself be an ExpertLoRA (A5's skill stage: stage-2 experts stacked on the frozen stage-1 experts)."""

    def __init__(self, base, n_experts, rank, scale):
        super().__init__()
        self.base = base
        in_dims, out_dims = io_dims(base)
        self.in_dims, self.out_dims = in_dims, out_dims
        self.scale = scale
        self.active = 0
        s = 1 / (in_dims ** 0.5)
        for e in range(n_experts):
            setattr(self, f"a{e}", mx.random.uniform(-s, s, (in_dims, rank)))
            setattr(self, f"b{e}", mx.zeros((rank, out_dims)))

    def __call__(self, x):
        if self.active < 0:
            return self.base(x)
        a, b = self[f"a{self.active}"], self[f"b{self.active}"]
        return self.base(x) + self.scale * ((x @ a.astype(x.dtype)) @ b.astype(x.dtype))


class StackedLoRA(nn.Module):
    """A LoRA delta on top of a frozen adapted layer (A2/A3 skill stage, design 8.4): y = inner(x) + scale * (x A) B.
    The parameters are called lora_a and lora_b, as in mlx-lm's LoRALinear, so a stage's adapter file has the same
    keys whichever stage it is: each stage file alone is a valid mlx-lm adapter of the base model (the chain is the sum
    of the stage deltas, because every delta reads the same input x)."""

    def __init__(self, inner, rank, scale, dropout=0.0):
        super().__init__()
        in_dims, out_dims = io_dims(inner)
        self.in_dims, self.out_dims = in_dims, out_dims
        self.inner = inner
        self.scale = scale
        self.dropout = nn.Dropout(p=dropout)
        s = 1 / math.sqrt(in_dims)
        self.lora_a = mx.random.uniform(low=-s, high=s, shape=(in_dims, rank))
        self.lora_b = mx.zeros(shape=(rank, out_dims))

    def __call__(self, x):
        y = self.inner(x)
        z = (self.dropout(x) @ self.lora_a) @ self.lora_b
        return y + (self.scale * z).astype(x.dtype)


def outermost(model, types):
    """(path, module) of every module of `types` that is not inside another one of `types`."""
    found = [(k, m) for k, m in model.named_modules() if isinstance(m, types)]
    names = [k for k, _ in found]
    return [(k, m) for k, m in found if not any(k.startswith(o + ".") for o in names if o != k)]


def stack_lora(model, config=None):
    """Freeze everything, then put a new trainable StackedLoRA on every outermost adapted layer (mlx-lm LoRALinear or
    an earlier StackedLoRA). Returns the number of layers stacked."""
    from mlx.utils import tree_unflatten
    config = config or LORA
    model.freeze()
    n = 0
    for layer in layers_of(model):
        targets = outermost(layer, (LoRALinear, StackedLoRA))
        if targets:
            layer.update_modules(tree_unflatten([(k, StackedLoRA(m, config["rank"], config["scale"],
                                                                 config.get("dropout", 0.0))) for k, m in targets]))
            n += len(targets)
    if not n:
        raise ValueError("stack_lora: the model has no LoRA layers to stack on")
    return n


def set_active(model, e):
    """Expert e in every expert layer of the model (stage 1 and stacked stage 2 alike); -1 = no expert."""
    for _, m in model.named_modules():
        if isinstance(m, ExpertLoRA):
            m.active = e


def add_experts(model, n=len(EXPERTS), rank=EXPERT_RANK, scale=LORA["scale"], stack=False):
    """Wrap every linear layer of every block in an ExpertLoRA; with stack=True, wrap every (outermost) ExpertLoRA
    instead, so a second set of experts sits on the frozen first (A5's skill stage)."""
    model.freeze()
    wrapped = []

    def target(c):
        return isinstance(c, ExpertLoRA) if stack else isinstance(c, (nn.Linear, nn.QuantizedLinear))

    def walk(mod):
        for name, child in list(mod.children().items()):
            if target(child):
                mod[name] = ExpertLoRA(child, n, rank, scale)
                wrapped.append(mod[name])
            elif isinstance(child, ExpertLoRA):
                raise ValueError("add_experts: the model already has experts; stack=True stacks a second set")
            elif isinstance(child, nn.Module):
                walk(child)
            elif isinstance(child, list):
                for i, c in enumerate(child):
                    if target(c):
                        child[i] = ExpertLoRA(c, n, rank, scale)
                        wrapped.append(child[i])
                    elif isinstance(c, ExpertLoRA):
                        raise ValueError("add_experts: the model already has experts; stack=True stacks a second set")
                    elif isinstance(c, nn.Module):
                        walk(c)

    for layer in layers_of(model):
        walk(layer)
    return wrapped


def activate_expert(model, wrapped, e):
    """Freeze everything, then make expert e the only trainable and active one (active in stacked layers too)."""
    model.freeze()
    set_active(model, e)
    for w in wrapped:
        w.unfreeze(keys=[f"a{e}", f"b{e}"], recurse=False)


# ------------------------------------------------------------------ set-up and training step
def setup_arm(model, arm, new_layers=4, checkpoint=True, a4="insert"):
    base_total = total_params(model)
    info = {"arm": arm}
    if arm == "A1":
        model.unfreeze()
    elif arm in ("A2", "A3"):
        model.freeze()
        linear_to_lora_layers(model, len(layers_of(model)), LORA)
    elif arm == "A4" and a4 == "insert":
        picks, positions, zeroed = insert_blocks(model, new_layers)
        info.update({"new_layers": len(picks), "after_blocks": picks, "positions": positions, "zeroed": zeroed,
                     "a4": "insert"})
    elif arm == "A4":
        picks, zeroed = expand_blocks(model, new_layers)
        info.update({"new_layers": len(picks), "after_blocks": picks, "zeroed": zeroed, "a4": "wrap"})
    elif arm == "A5":
        info["wrapped"] = add_experts(model)
        activate_expert(model, info["wrapped"], 0)
    else:
        raise ValueError(arm)
    if checkpoint:
        checkpoint_blocks(layers_of(model)[0] if arm != "A4" else _first_plain(model))
    trainable = count(model.trainable_parameters())
    if arm == "A5":
        trainable *= len(EXPERTS)                            # all experts, one trained at a time
    info.update({"base_params": base_total, "trainable_params": trainable,
                 "added_share": round(trainable / base_total, 4) if arm != "A1" else 0.0})
    return info


def checkpoint_blocks(layer):
    """Gradient checkpointing for every block of this block's class, applied once per process.

    mlx-lm's grad_checkpoint replaces the *class's* __call__ with a checkpointed wrapper around the current one, so a
    second call (a second model of the same family loaded in the same process) nests a second checkpoint, and the
    backward pass recomputes each block once more per level. The E0 timing runs of 12 Nov were measured with that
    nesting (runbook, 13 Nov); this guard keeps it to one level."""
    cls = type(layer)
    if cls.__dict__.get("_aidsm_checkpointed"):
        return False
    grad_checkpoint(layer)
    cls._aidsm_checkpointed = True
    return True


def _first_plain(model):
    for l in layers_of(model):
        if not isinstance(l, Expanded):
            return l
    return layers_of(model)[0]


def _masked(ce, mask, n_targets, reduction):
    total = (ce * mask).sum() if mask is not None else ce.sum()
    if reduction == "sum":
        return total
    if reduction != "mean":
        raise ValueError(reduction)
    return total / (mask.sum() if mask is not None else n_targets)


def loss_plain(model, batch, mask=None, reduction="mean"):
    """mlx-lm's loss: the whole sequence's logits in float32 at once (used by the E0 timing rows of 12 Nov).
    `mask` (optional, the shape of the targets batch[:, 1:]): 1 where a target is trained, 0 elsewhere."""
    inputs, targets = batch[:, :-1], batch[:, 1:]
    logits = model(inputs).astype(mx.float32)
    if mask is None and reduction == "mean":
        return nn.losses.cross_entropy(logits, targets).mean()
    return _masked(nn.losses.cross_entropy(logits, targets), mask, targets.size, reduction)


# ------------------------------------------------------------------ chunked loss (same value, less memory)
CHUNK = 512


def _lm(model):
    return model["language_model"] if "language_model" in model else model      # Gemma 4 wraps the text model


def _head(lm):
    """The module holding the output projection, and a function from hidden states to logits as the model computes
    them: tied embedding or lm_head, then Gemma's soft cap."""
    tied = getattr(lm, "tie_word_embeddings", None)
    if tied is None:
        tied = lm.args.tie_word_embeddings
    mod = lm.model.embed_tokens if tied else lm.lm_head
    cap = getattr(lm, "final_logit_softcapping", None)

    def logits(h):
        out = mod.as_linear(h) if tied else mod(h)
        return out if cap is None else mx.tanh(out / cap) * cap
    return mod, logits


def loss_chunked(model, batch, chunk=CHUNK, force=False, mask=None, reduction="mean"):
    """The same loss as `loss_plain`, but the output projection and softmax are computed `chunk` positions at a time
    and recomputed in the backward pass, so only one chunk's float32 logits exist at once. With Gemma 4's 262k-token
    vocabulary these are about 2 GB per 2,048 positions. When the head itself is trained (A1 on M0, whose output head
    lm_head is trained with everything else; M0 does not tie it to the embedding), the plain loss is used unless `force`: every chunk then returns a full-size gradient of the head, and the
    E0 check found no saving (M0 A1: 11.63 GB either way, same gradients; results/E0_loss_check.json).

    `mask` (optional, the shape of batch[:, 1:]): only targets with mask 1 count; `reduction` "mean" divides by the
    number of counted targets, "sum" does not (gradient accumulation divides by the step's total). Without a mask and
    with "mean" the code below is the code of 13 Nov, unchanged."""
    lm = _lm(model)
    mod, logits = _head(lm)
    params = mod.trainable_parameters()
    if tree_flatten(params) and not force:               # a trained head (A1): each chunk returns a full-size
        return loss_plain(model, batch, mask=mask, reduction=reduction)     # gradient of it (see the docstring)
    inputs, targets = batch[:, :-1], batch[:, 1:]
    h = lm.model(inputs)

    if mask is None:
        def chunk_ce(tc):
            def ce(p, hc):                               # the targets are a constant: not an input of the checkpoint
                mod.update(p)
                return nn.losses.cross_entropy(logits(hc).astype(mx.float32), tc).sum()
            return mx.checkpoint(ce)

        total = mx.array(0.0, dtype=mx.float32)
        for s in range(0, targets.shape[1], chunk):
            total = total + chunk_ce(targets[:, s:s + chunk])(params, h[:, s:s + chunk])
        return total / targets.size if reduction == "mean" else _masked(total, None, targets.size, reduction)

    def chunk_ce_masked(tc, mc):
        def ce(p, hc):                                   # targets and mask are constants of the checkpoint
            mod.update(p)
            return (nn.losses.cross_entropy(logits(hc).astype(mx.float32), tc) * mc).sum()
        return mx.checkpoint(ce)

    mask = mask.astype(mx.float32)
    total = mx.array(0.0, dtype=mx.float32)
    for s in range(0, targets.shape[1], chunk):
        total = total + chunk_ce_masked(targets[:, s:s + chunk], mask[:, s:s + chunk])(params, h[:, s:s + chunk])
    if reduction == "sum":
        return total
    if reduction != "mean":
        raise ValueError(reduction)
    return total / mask.sum()


loss_fn = loss_chunked


def make_step(model, opt, compile_=True, loss=None):
    lg = nn.value_and_grad(model, loss or loss_fn)

    def step(batch):
        loss, grads = lg(model, batch)
        opt.update(model, grads)
        return loss

    if not compile_:
        return step
    state = [model.state, opt.state, mx.random.state]
    return mx.compile(step, inputs=state, outputs=state)
