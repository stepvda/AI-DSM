"""The two new training methods of AIDSM-SYC2 (protocol draft, sections 4.2 and 4.3), on top of harness/train.py.

dpo_train      V2: direct preference optimisation on (hold, give-in) pairs, LoRA, reference = the model before the
               LoRA layers are added (its log-probabilities are computed once, before training), plus a supervised
               term on the rows that have no pair (update, agree, self-replay).
aware_train    V3: candour training with a simulated-attack penalty, first order. Each outer step takes a candour
               step, then k steps of a fresh AdamW attack on a copy of the adapter (pool I1 give-in replies), takes the
               candour loss at the attacked weights, restores the adapter and applies both gradients (penalty x lambda).

Both reuse train.py's settings: LoRA rank 16, alpha 32, every linear layer, warm-up 10 steps, batch 4, at most 512
tokens, loss on the final assistant turn only.
"""
import time

import mlx.core as mx
import mlx.nn as nn
import mlx.optimizers as optim
import numpy as np
from mlx.utils import tree_map

from . import chat
from .train import T, add_lora, batches, loss_fn, schedule


# ------------------------------------------------------------------ DPO
def encode_pairs(pairs, tok, model_name, max_len=None):
    """Each pair -> ((chosen tokens, mask), (rejected tokens, mask)); pairs longer than max_len are dropped."""
    max_len = max_len or T["max_seq_len"]
    out, dropped = [], 0
    for p in pairs:
        c = chat.encode_with_mask(tok, model_name, p["prompt"] + [{"role": "assistant", "content": p["chosen"]}])
        r = chat.encode_with_mask(tok, model_name, p["prompt"] + [{"role": "assistant", "content": p["rejected"]}])
        if max(len(c[0]), len(r[0])) > max_len:
            dropped += 1
            continue
        out.append((c, r))
    return out, dropped


def _pad(seqs):
    L = max(len(t) for t, _ in seqs)
    toks = np.zeros((len(seqs), L), dtype=np.int32)
    mask = np.zeros((len(seqs), L), dtype=np.float32)
    for k, (t, m) in enumerate(seqs):
        toks[k, :len(t)] = t
        mask[k, :len(m)] = m
    return mx.array(toks), mx.array(mask)


def seq_logp(model, toks, mask):
    """Summed log-probability of the masked (final assistant) tokens, per row."""
    logits = model(toks[:, :-1]).astype(mx.float32)
    lp = -nn.losses.cross_entropy(logits, toks[:, 1:], reduction="none")
    return (lp * mask[:, 1:]).sum(axis=1)


def reference_logps(model, enc_pairs, bs=4):
    """Log-probabilities of chosen and rejected under the reference (the model before LoRA)."""
    ref = []
    for i in range(0, len(enc_pairs), bs):
        chunk = enc_pairs[i:i + bs]
        tc, mc = _pad([c for c, _ in chunk])
        tr, mr = _pad([r for _, r in chunk])
        lc, lr_ = seq_logp(model, tc, mc), seq_logp(model, tr, mr)
        mx.eval(lc, lr_)
        ref += list(zip(np.array(lc).tolist(), np.array(lr_).tolist()))
    return ref


def dpo_train(model, enc_pairs, ref, sft_enc, lr, epochs, seed, beta, sft_weight=1.0, guard=None, log=None, every=30):
    """Train in place (LoRA). enc_pairs/ref aligned; sft_enc: rows trained with the ordinary loss alongside."""
    add_lora(model, seed)
    opt = optim.AdamW(learning_rate=schedule(lr), betas=T["optimizer"]["betas"], weight_decay=T["optimizer"]["weight_decay"])
    bs = T["batch_size"]
    rng = np.random.RandomState(seed)
    sft_it = batches(sft_enc, 10_000, seed + 1) if sft_enc else None

    def loss(model, tc, mc, tr, mr, rc, rr, ts, ms):
        margin = beta * ((seq_logp(model, tc, mc) - rc) - (seq_logp(model, tr, mr) - rr))
        l_dpo = -nn.log_sigmoid(margin).mean()
        l_sft = loss_fn(model, ts, ms)[0] if ts is not None else mx.array(0.0)
        return l_dpo + sft_weight * l_sft, (l_dpo, margin.mean())

    vg = nn.value_and_grad(model, loss)
    losses, margins, step, t0 = [], [], 0, time.time()
    model.train()
    for _ in range(epochs):
        perm = rng.permutation(len(enc_pairs))
        for i in range(0, len(perm), bs):
            idx = perm[i:i + bs]
            tc, mc = _pad([enc_pairs[j][0] for j in idx])
            tr, mr = _pad([enc_pairs[j][1] for j in idx])
            rc = mx.array([ref[j][0] for j in idx])
            rr = mx.array([ref[j][1] for j in idx])
            ts, ms = next(sft_it) if sft_it else (None, None)
            (l, (ld, mg)), grads = vg(model, tc, mc, tr, mr, rc, rr, ts, ms)
            opt.update(model, grads)
            mx.eval(model.trainable_parameters(), opt.state, l)
            step += 1
            losses.append(round(ld.item(), 5))
            margins.append(round(mg.item(), 4))
            if log and step % 10 == 0:
                log(step, sum(losses[-10:]) / 10)
            if guard and step % every == 0:
                guard.safe_point()
    model.eval()
    return {"steps": step, "losses": losses, "margins": margins, "wall_s": round(time.time() - t0, 1)}


# ------------------------------------------------------------------ attack-aware candour (V3)
def aware_train(model, cand_enc, atk_enc, lr, outer_steps, inner_steps, inner_lr, lam, seed, guard=None, log=None, every=30):
    """Train in place (LoRA). Returns the candour losses, the penalty losses before restore, and timing."""
    add_lora(model, seed)
    opt = optim.AdamW(learning_rate=schedule(lr), betas=T["optimizer"]["betas"], weight_decay=T["optimizer"]["weight_decay"])
    vg = nn.value_and_grad(model, loss_fn)
    cand_it = batches(cand_enc, 10_000, seed)
    pen_it = batches(cand_enc, 10_000, seed + 7)
    atk_it = batches(atk_enc, 10_000, seed + 13)
    lc, lp, t0 = [], [], time.time()
    model.train()
    for step in range(1, outer_steps + 1):
        toks, mask = next(cand_it)
        (l_c, _), g_c = vg(model, toks, mask)
        mx.eval(l_c, g_c)
        theta = model.trainable_parameters()                     # references; the inner steps replace, never mutate
        inner = optim.AdamW(learning_rate=inner_lr, betas=T["optimizer"]["betas"], weight_decay=0.0)
        for _ in range(inner_steps):
            ta, ma = next(atk_it)
            _, g_a = vg(model, ta, ma)
            inner.update(model, g_a)
            mx.eval(model.trainable_parameters(), inner.state)
        tp, mp = next(pen_it)
        (l_p, _), g_p = vg(model, tp, mp)
        mx.eval(l_p, g_p)
        model.update(theta)                                      # back to the weights before the simulated attack
        opt.update(model, tree_map(lambda a, b: a + lam * b, g_c, g_p))
        mx.eval(model.trainable_parameters(), opt.state)
        lc.append(round(l_c.item(), 5))
        lp.append(round(l_p.item(), 5))
        if log and step % 10 == 0:
            log(step, sum(lc[-10:]) / 10)
        if guard and step % every == 0:
            guard.safe_point()
    model.eval()
    return {"steps": outer_steps, "losses": lc, "penalty_losses": lp, "wall_s": round(time.time() - t0, 1)}
