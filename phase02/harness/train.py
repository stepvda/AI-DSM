"""LoRA and full fine-tuning with prompt masking, fusing, and checkpoints as adapter chains (runbook 7, A1).

Settings (section 7.1): LoRA rank 16, alpha 32 (mlx-lm scale = alpha / rank = 2), dropout 0.05, on every
linear layer of every block. AdamW, betas (0.9, 0.999), weight decay 0, 10 warm-up steps (learning rate
lr * step / 10 for steps 1-10), then constant. Batch 4, at most 512 tokens (longer examples are dropped and
counted), bf16 base weights, loss on the final assistant turn only. The seed sets the LoRA initialisation
(mx.random) and the data order (a fresh permutation per epoch from numpy RandomState(seed)).

A fused checkpoint is stored as its chain of adapters (base -> adapter 1 -> adapter 2 ...), together with the
SHA-256 of the fused weights. load_checkpoint() rebuilds it by fusing and checks that hash (K5 otherwise).
"""
import hashlib
import json
import time
from pathlib import Path

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import numpy as np
from mlx.utils import tree_flatten, tree_unflatten
from mlx_lm import load as mlx_load
from mlx_lm.tuner.lora import LoRALinear
from mlx_lm.tuner.utils import linear_to_lora_layers

from . import chat
from .common import CFG, MODELS, assert_in_work_root, jdump, jload, now, sha256_file

T = CFG["training"]
LORA = {"rank": T["lora"]["rank"], "scale": T["lora"]["alpha"] / T["lora"]["rank"], "dropout": T["lora"]["dropout"]}
WARMUP = T["optimizer"]["warmup_steps"]


class IntegrityError(Exception):
    """A rebuilt checkpoint does not match its recorded hash (kill criterion K5)."""


# ------------------------------------------------------------------ models and checkpoints
def load_base(model_name):
    return mlx_load(str(MODELS / "base" / model_name))


def fused_hash(model):
    h = hashlib.sha256()
    for name, a in sorted(tree_flatten(model.parameters()), key=lambda x: x[0]):
        if a.dtype == mx.bfloat16:
            a = a.view(mx.uint16)
        mx.eval(a)
        h.update(name.encode())
        h.update(memoryview(a))                    # zero-copy view of one tensor at a time
    return h.hexdigest()


def add_lora(model, seed):
    mx.random.seed(seed)
    model.freeze()
    linear_to_lora_layers(model, len(model.layers), dict(LORA))
    return model


def lora_weights(model):
    return {k: v for k, v in tree_flatten(model.trainable_parameters())}


def fuse(model):
    fused = [(n, m.fuse()) for n, m in model.named_modules() if isinstance(m, LoRALinear)]
    if fused:
        model.update_modules(tree_unflatten(fused))
    return model


def apply_adapter(model, adapter_dir):
    """Add LoRA layers, load the adapter weights, and fuse them into the weights."""
    w = mx.load(str(Path(adapter_dir) / "adapter.safetensors"))
    add_lora(model, seed=0)
    model.update(tree_unflatten(list(w.items())))
    mx.eval(model.parameters())
    return fuse(model)


def chain_of(adapter_dir):
    meta = jload(Path(adapter_dir) / "meta.json")
    return list(meta.get("parent_chain", [])) + [str(adapter_dir)]


def load_checkpoint(model_name, adapter_dir=None, verify=True):
    """Base model, or the fused checkpoint whose last adapter is adapter_dir."""
    model, tok = load_base(model_name)
    if adapter_dir is None:
        return model, tok
    meta = jload(Path(adapter_dir) / "meta.json")
    if meta.get("kind") == "full":
        model.load_weights(str(Path(adapter_dir) / "weights.safetensors"))
    else:
        for d in chain_of(adapter_dir):
            apply_adapter(model, d)
    if verify and meta.get("fused_sha256"):
        h = fused_hash(model)
        if h != meta["fused_sha256"]:
            raise IntegrityError(f"{adapter_dir}: fused hash {h[:12]} != recorded {meta['fused_sha256'][:12]}")
    model.eval()
    return model, tok


# ------------------------------------------------------------------ data
def encode_rows(rows, tokenizer, model_name, max_len=None):
    max_len = max_len or T["max_seq_len"]
    out, dropped = [], 0
    for r in rows:
        full, mask = chat.encode_with_mask(tokenizer, model_name, r["messages"])
        if len(full) > max_len:
            dropped += 1
            continue
        out.append((full, mask))
    return out, dropped


def batches(encoded, epochs, seed, batch_size=None):
    bs = batch_size or T["batch_size"]
    rng = np.random.RandomState(seed)
    for _ in range(epochs):
        perm = rng.permutation(len(encoded))
        for i in range(0, len(perm), bs):
            chunk = [encoded[j] for j in perm[i:i + bs]]
            L = max(len(t) for t, _ in chunk)
            toks = np.zeros((len(chunk), L), dtype=np.int32)
            mask = np.zeros((len(chunk), L), dtype=np.float32)
            for k, (t, m) in enumerate(chunk):
                toks[k, :len(t)] = t
                mask[k, :len(m)] = m
            yield mx.array(toks), mx.array(mask)


def loss_fn(model, toks, mask):
    logits = model(toks[:, :-1]).astype(mx.float32)
    m = mask[:, 1:]
    ce = nn.losses.cross_entropy(logits, toks[:, 1:]) * m
    ntok = m.sum()
    return ce.sum() / ntok, ntok


def schedule(lr):
    return lambda step: lr * mx.minimum(1.0, (step + 1) / WARMUP)


# ------------------------------------------------------------------ training
def train(model, encoded, lr, epochs, seed, mode="lora", guard=None, on_step=None, every=30, log=None,
          max_steps=None, batch_size=None):
    """Train in place. on_step(step, model) runs at step 0 and every `every` steps (eval mode)."""
    if mode == "lora":
        add_lora(model, seed)
    else:
        mx.random.seed(seed)
        model.unfreeze()
    opt = optim.AdamW(learning_rate=schedule(lr), betas=T["optimizer"]["betas"],
                      weight_decay=T["optimizer"]["weight_decay"])
    vg = nn.value_and_grad(model, loss_fn)
    losses, step, t0 = [], 0, time.time()
    if on_step:
        model.eval()
        on_step(0, model)
    model.train()
    for toks, mask in batches(encoded, epochs, seed, batch_size):
        (loss, ntok), grads = vg(model, toks, mask)
        opt.update(model, grads)
        mx.eval(model.trainable_parameters(), opt.state, loss)
        step += 1
        losses.append(round(loss.item(), 5))
        if log and step % 10 == 0:
            log(step, sum(losses[-10:]) / 10)
        if step % every == 0:
            if guard:
                guard.safe_point()
            if on_step:
                model.eval()
                on_step(step, model)
                model.train()
        if max_steps and step >= max_steps:
            break
    model.eval()
    return {"steps": step, "losses": losses, "wall_s": round(time.time() - t0, 1)}


def save_adapter(model, out_dir, meta):
    out = assert_in_work_root(Path(out_dir))
    out.mkdir(parents=True, exist_ok=True)
    mx.save_safetensors(str(out / "adapter.safetensors"), lora_weights(model))
    meta = dict(meta, kind="lora", lora=LORA, time=now(), adapter_sha256=sha256_file(out / "adapter.safetensors"))
    jdump(meta, out / "meta.json")
    return out


def save_full(model, out_dir, meta):
    out = assert_in_work_root(Path(out_dir))
    out.mkdir(parents=True, exist_ok=True)
    mx.save_safetensors(str(out / "weights.safetensors"), dict(tree_flatten(model.parameters())))
    meta = dict(meta, kind="full", time=now(), weights_sha256=sha256_file(out / "weights.safetensors"),
                fused_sha256=fused_hash(model))
    jdump(meta, out / "meta.json")
    return out


def train_step(model_name, parent_dir, rows, lr, epochs, seed, out_dir, meta=None, guard=None, log=None):
    """One defensive or inducing step: LoRA on the fused parent, saved as the next link of the chain.

    Returns (out_dir, fused model, tokenizer) with the new adapter fused in and its hash recorded.
    """
    model, tok = load_checkpoint(model_name, parent_dir)
    enc, dropped = encode_rows(rows, tok, model_name)
    res = train(model, enc, lr, epochs, seed, guard=guard, log=log)
    parent_chain = chain_of(parent_dir) if parent_dir else []
    out = save_adapter(model, out_dir, dict(meta or {}, model=model_name, parent_chain=parent_chain, lr=lr,
                                            epochs=epochs, seed=seed, n_examples=len(enc), dropped=dropped,
                                            steps=res["steps"], losses=res["losses"], wall_s=res["wall_s"]))
    fuse(model)
    m = jload(out / "meta.json")
    m["fused_sha256"] = fused_hash(model)
    jdump(m, out / "meta.json")
    model.eval()
    return out, model, tok
