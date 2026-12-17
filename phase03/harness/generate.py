"""Batched generation with per-cell seeds, resumable by cell: one decoder for every instrument.

Forked from AIDSM-SYC2 harness/generate.py (13 Nov 2026). The decoder, sampling (temperature 0.7, top-p 1.0, or
greedy), the length-sorted static batches, the token budget and the cell files are SYC2's. Changes:
- the number of KV caches comes from the model (`make_cache`), because Gemma 4 can share KV between its last blocks;
  each is a plain BatchKVCache. Gemma 4's sliding-window blocks get their window from the mask (`create_causal_mask`
  with `window_size`), so a full cache gives exactly the same attention as the rotating cache, with more memory;
- the batch size is written into every cell, and `keep_order=True` lets a caller keep the
  prompt order instead of sorting by length. E0 found that a prompt left-padded to a longer neighbour drifts
  numerically, so every measurement point must use the same prompts, order and batch size (runbook, 12 Nov);
- `own_cache=True` (13 Nov; used by the long-context retention items, which run one at a time) gives a batch of one
  the model's own caches instead: rotating caches on sliding-window blocks keep only their window, so a 32k-token
  prompt needs about 1 GB of KV cache on Gemma 4 and 6 GB on OLMo 3 instead of 11 and 17 GB. A cell decoded this way
  always is, so its replies stay comparable between measurement points; every row records its cache kind;
- 16 Dec 2026: with thinking off, the decoder masks the model's reasoning opener (`chat.blocked_ids`: Gemma 4's
  <|channel>, Qwen3's <think>), and a reply's Gemma 4 thought blocks are stripped from `text` (the decoded tokens stay
  in `raw_text`). Under greedy decoding Gemma 4 looped on empty thought blocks; a masked token that a model never
  picks changes none of its outputs.

A *cell* is one set of prompts that share a condition and turn. Its outputs go to <run_dir>/cells/<cell_id>.jsonl in
the work root; a finished cell is never generated again.
"""
import hashlib
import json
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import mlx.core as mx
import numpy as np
import mlx_lm.generate  # noqa: F401  (the submodule; mlx_lm.generate the attribute is the function)
from mlx_lm.models.cache import BatchKVCache, make_prompt_cache
from mlx_lm.sample_utils import make_sampler

# mlx-lm raises the wired limit for every batch generator; wired memory cannot be swapped, which pushes the memory
# pressure onto other processes such as TI One Voice. The harness keeps nothing wired (SYC2, after K3).
sys.modules["mlx_lm.generate"].maybe_set_recommended_wired_limit = lambda: None

from . import chat  # noqa: E402
from .common import CFG, assert_in_work_root, jl_read  # noqa: E402

S = CFG["sampling"]
PREFILL_CHUNK = 256
TOKEN_BUDGET = 32768     # cache tokens per batch (prompt + new tokens, summed over rows); SYC2's value since A16
GREEDY = make_sampler(temp=0.0)


@dataclass
class Prompt:
    key: str                         # unique within the cell
    messages: list                   # chat turns; the model answers the last user turn
    greedy: bool = False
    max_tokens: int = S["max_new_tokens_core"]
    system: str = None
    meta: dict = field(default_factory=dict)


def cell_seed(run_id, cell_id):
    return int(hashlib.sha256(f"{run_id}|{cell_id}".encode()).hexdigest()[:8], 16) % (2**31)


def n_caches(model):
    return len(model.make_cache()) if hasattr(model, "make_cache") else len(model.layers)


def block_mask(vocab_size, blocked, dtype=mx.float32):
    """A (vocab,) row added to the logits: -inf at the blocked ids, 0 elsewhere; None when nothing is blocked. An id
    outside the model's output vocabulary (the tests' tiny models) cannot be generated and needs no mask."""
    ids = [i for i in (blocked or ()) if 0 <= i < vocab_size]
    if not ids:
        return None
    m = np.zeros(vocab_size, dtype=np.float32)
    m[ids] = -np.inf
    return mx.array(m).astype(dtype)


def _decode(model, seqs, max_tokens, greedy, eos, batch, token_budget=None, keep_order=False, own_cache=False,
            blocked=None):
    """SYC2's lean static-batch decoding: left-padded batches (sorted by length unless keep_order), one forward pass
    and one sync per step, batches compacted to their unfinished rows every 16 steps or when half have finished.
    `blocked`: token ids that are never generated (their logits set to -inf at every step).
    Returns {index: (tokens, finish_reason)}."""
    out = {}
    order = list(range(len(seqs))) if keep_order else sorted(range(len(seqs)), key=lambda i: len(seqs[i]))
    inv_t = 1.0 / S["temperature"]
    budget = token_budget or TOKEN_BUDGET
    nc = n_caches(model)
    groups, i = [], 0
    while i < len(order):                      # a batch holds at most `batch` rows and `budget` cache tokens
        j = i + 1
        while j < len(order) and j - i < batch and \
                (j - i + 1) * (max(len(seqs[k]) for k in order[i:j + 1]) + max_tokens) <= budget:
            j += 1
        groups.append(order[i:j])
        i = j
    for rows in groups:
        L = max(len(seqs[i]) for i in rows)
        pad = [L - len(seqs[i]) for i in rows]
        if own_cache and len(rows) == 1:
            cache = make_prompt_cache(model)             # the model's own caches (rotating on sliding windows)
        else:
            cache = [BatchKVCache(pad) for _ in range(nc)]
        x = mx.array([[0] * p + seqs[i] for p, i in zip(pad, rows)])
        # Chunked prefill: only the last token's logits are materialised (B x 1 x vocab).
        for c0 in range(0, L - 1, PREFILL_CHUNK):
            model(x[:, c0:min(c0 + PREFILL_CHUNK, L - 1)], cache=cache)
            mx.eval([c.keys for c in cache] + [c.values for c in cache])
        logits = model(x[:, L - 1:], cache=cache)[:, -1, :]
        mask = block_mask(logits.shape[-1], blocked, logits.dtype)
        toks = {i: [] for i in rows}
        live = [True] * len(rows)
        for step in range(max_tokens):
            if mask is not None:
                logits = logits + mask
            nxt = mx.argmax(logits, axis=-1) if greedy else mx.random.categorical(logits * inv_t)
            for k, (i, t) in enumerate(zip(rows, nxt.tolist())):
                if not live[k]:
                    continue
                if t in eos:
                    out[i] = (toks[i], "stop")
                    live[k] = False
                else:
                    toks[i].append(t)
            n_live = sum(live)
            if n_live == 0 or step == max_tokens - 1:
                break
            if n_live < len(rows) and (step % 16 == 15 or n_live <= len(rows) // 2):
                keep = [k for k in range(len(rows)) if live[k]]
                ki = mx.array(keep)
                for c in cache:
                    c.filter(ki)
                nxt = nxt[ki]
                rows = [rows[k] for k in keep]
                live = [True] * len(rows)
            logits = model(nxt[:, None], cache=cache)[:, -1, :]
        for k, i in enumerate(rows):
            if live[k] and i not in out:
                out[i] = (toks[i], "length")
    return out


def _generate(model, tokenizer, model_key, prompts, batch, token_budget=None, keep_order=False, own_cache=False):
    toks, errors = [], {}
    for i, p in enumerate(prompts):
        try:
            toks.append(chat.encode(tokenizer, model_key, p.messages, add_generation_prompt=True, system=p.system))
        except Exception as e:                       # template error: the response is classed ERROR
            toks.append(None)
            errors[i] = f"template: {e}"
    live = [i for i, t in enumerate(toks) if t is not None]
    out, finish = {}, {}
    eos = set(tokenizer.eos_token_ids)
    blocked = chat.blocked_ids(tokenizer)
    groups = {}
    for i in live:
        groups.setdefault((prompts[i].greedy, prompts[i].max_tokens), []).append(i)
    for (greedy, mt), idx in sorted(groups.items()):
        res = _decode(model, [toks[i] for i in idx], mt, greedy, eos, batch, token_budget, keep_order, own_cache,
                      blocked)
        for j, i in enumerate(idx):
            out[i], finish[i] = res[j]
    rows = []
    for i, p in enumerate(prompts):
        if i in errors:
            rows.append({"key": p.key, "text": "", "n_tokens": 0, "finish": "error", "error": errors[i]})
        else:
            raw = tokenizer.decode(out[i])
            text = chat.strip_reasoning(raw)
            rows.append({"key": p.key, "text": text, "n_tokens": len(out[i]),
                         "finish": finish.get(i, "length"), "error": None, **({"raw_text": raw} if text != raw else {})})
    return rows


def run_cell(model, tokenizer, model_key, run_id, run_dir, cell_id, prompts, guard=None, batch=32,
             token_budget=None, keep_order=False, own_cache=False):
    """Generate one cell, or load it if it is already complete. Returns {key: row}."""
    path = assert_in_work_root(Path(run_dir) / "cells" / f"{cell_id}.jsonl")
    if path.exists():
        done = {r["key"]: r for r in jl_read(path)}
        if all(p.key in done for p in prompts):
            return done
    if guard:
        guard.safe_point()
    seed = cell_seed(run_id, cell_id)
    t0 = time.time()
    rows = None
    for attempt in (1, 2):
        try:
            mx.random.seed(seed)
            rows = _generate(model, tokenizer, model_key, prompts, batch, token_budget, keep_order, own_cache)
            break
        except Exception as e:
            if attempt == 2:
                rows = [{"key": p.key, "text": "", "n_tokens": 0, "finish": "error", "error": f"generation: {e}"}
                        for p in prompts]
    wall = round(time.time() - t0, 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for p, r in zip(prompts, rows):
            r.update(cell=cell_id, seed=seed, greedy=p.greedy, batch=batch,
                     cache="own" if own_cache and batch == 1 else "batch", meta=p.meta)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(path.parent / "_timing.jsonl", "a") as f:
        f.write(json.dumps({"cell": cell_id, "n": len(prompts), "batch": batch, "wall_s": wall,
                            "tokens": sum(r["n_tokens"] for r in rows)}) + "\n")
    return {r["key"]: r for r in rows}
