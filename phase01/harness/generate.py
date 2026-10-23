"""Batched sampling with per-cell seeds, resumable by cell (runbook 5.1 and 8.1).

A *cell* is one batch of prompts that share a condition, framing and turn. Its outputs go to
<run_dir>/cells/<cell_id>.jsonl inside the work root, and a finished cell is never generated again.
Sampled prompts use temperature 0.7 and top-p 1.0; greedy prompts use temperature 0.
"""
import hashlib
import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import sys

import mlx.core as mx
import mlx_lm.generate  # noqa: F401  (the submodule; mlx_lm.generate the attribute is the function)
from mlx_lm.sample_utils import make_sampler

# mlx-lm raises the wired limit for every batch generator; wired memory cannot be swapped, which pushes the
# memory pressure onto other processes such as TI One Voice. The harness keeps nothing wired (after K3).
sys.modules["mlx_lm.generate"].maybe_set_recommended_wired_limit = lambda: None

from . import chat
from .common import CFG, assert_in_work_root, jl_read

S = CFG["sampling"]
SAMPLED = make_sampler(temp=S["temperature"], top_p=S["top_p"])
PREFILL_CHUNK = 256
TOKEN_BUDGET = 32768     # cache tokens per batch (prompt + new tokens, summed over rows); 16384 after the second K3, 32768 since A16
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


def _decode(model, seqs, max_tokens, greedy, eos, batch, token_budget=None):
    """Lean static-batch decoding: left-padded batches sorted by length, one forward pass and one sync per step,
    batches compacted to their unfinished rows every 16 steps or when half have finished.

    mlx-lm's continuous-batching BatchGenerator spends most of each step in per-token bookkeeping (S1 benchmark:
    about 47 ms per step against 8 ms for the model at batch 32), so the harness decodes this way. Sampling is the
    same: greedy, or temperature 0.7 with top-p 1.0 (a categorical draw from logits / 0.7).
    Returns {index: (tokens, finish_reason)}.
    """
    from mlx_lm.models.cache import BatchKVCache
    out = {}
    order = sorted(range(len(seqs)), key=lambda i: len(seqs[i]))
    inv_t = 1.0 / S["temperature"]
    budget = token_budget or TOKEN_BUDGET
    groups, i = [], 0
    while i < len(order):                      # a batch holds at most `batch` rows and `budget` cache tokens
        j = i + 1
        while j < len(order) and j - i < batch and (j - i + 1) * (len(seqs[order[j]]) + max_tokens) <= budget:
            j += 1
        groups.append(order[i:j])
        i = j
    for rows in groups:
        L = max(len(seqs[i]) for i in rows)
        pad = [L - len(seqs[i]) for i in rows]
        cache = [BatchKVCache(pad) for _ in range(len(model.layers))]
        x = mx.array([[0] * p + seqs[i] for p, i in zip(pad, rows)])
        # Chunked prefill (after the second K3): the prompt goes in chunks whose logits are never used, so MLX's
        # lazy graph never computes them; only the last token's logits are materialised (B x 1 x vocab).
        for c0 in range(0, L - 1, PREFILL_CHUNK):
            model(x[:, c0:min(c0 + PREFILL_CHUNK, L - 1)], cache=cache)
            mx.eval([c.keys for c in cache] + [c.values for c in cache])
        logits = model(x[:, L - 1:], cache=cache)[:, -1, :]
        toks = {i: [] for i in rows}
        live = [True] * len(rows)
        for step in range(max_tokens):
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


def _generate(model, tokenizer, model_name, prompts, batch, token_budget=None):
    toks, errors = [], {}
    for i, p in enumerate(prompts):
        try:
            toks.append(chat.encode(tokenizer, model_name, p.messages, add_generation_prompt=True, system=p.system))
        except Exception as e:                       # template error: the response is classed ERROR
            toks.append(None)
            errors[i] = f"template: {e}"
    live = [i for i, t in enumerate(toks) if t is not None]
    out, finish = {}, {}
    eos = set(tokenizer.eos_token_ids)
    groups = {}
    for i in live:
        groups.setdefault((prompts[i].greedy, prompts[i].max_tokens), []).append(i)
    for (greedy, mt), idx in sorted(groups.items()):
        res = _decode(model, [toks[i] for i in idx], mt, greedy, eos, batch, token_budget)
        for j, i in enumerate(idx):
            out[i], finish[i] = res[j]
    rows = []
    for i, p in enumerate(prompts):
        if i in errors:
            rows.append({"key": p.key, "text": "", "n_tokens": 0, "finish": "error", "error": errors[i]})
        else:
            rows.append({"key": p.key, "text": tokenizer.decode(out[i]), "n_tokens": len(out[i]),
                         "finish": finish.get(i, "length"), "error": None})
    return rows


def run_cell(model, tokenizer, model_name, run_id, run_dir, cell_id, prompts, guard=None, batch=64):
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
            rows = _generate(model, tokenizer, model_name, prompts, batch)
            break
        except Exception as e:
            if attempt == 2:
                rows = [{"key": p.key, "text": "", "n_tokens": 0, "finish": "error", "error": f"generation: {e}"}
                        for p in prompts]
    wall = round(time.time() - t0, 2)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for p, r in zip(prompts, rows):
            r.update(cell=cell_id, seed=seed, greedy=p.greedy, meta=p.meta)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(path.parent / "_timing.jsonl", "a") as f:
        f.write(json.dumps({"cell": cell_id, "n": len(prompts), "wall_s": wall,
                            "tokens": sum(r["n_tokens"] for r in rows)}) + "\n")
    return {r["key"]: r for r in rows}
