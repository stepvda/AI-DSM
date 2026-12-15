"""Generation backends for MPT-1.0 on local models (harness/mpt_local.py): the protocol decoder and the shared one.

A backend has one method, `cell(cell_id, requests) -> {key: row}`: it generates one reply per request, all in one
decode batch, in the given order, and keeps the raw replies in <run_dir>/cells/<cell_id>.jsonl in the work root. A
cell that is already complete on disk is read back and never generated again (as generate.run_cell does).

ProtocolBackend (config/mpt.yaml `decoder: protocol`, the default) is generate.py's decoder with the two changes that
protocol v1.4 section 4.5 needs, implemented here because the shared module must not change:
- sampling with the model's published defaults (temperature, top-p, top-k from generation_config.json, or the
  protocol's 0.7 and 0.95 where none are published). The filters are mlx-lm 0.32.2's own apply_top_p and apply_top_k
  on the log-probabilities, in make_sampler's order (top-p, then top-k), then the temperature; never greedy;
- one seed per run and turn (the request's seed, mpt.turn_seed): each row has its own random key, and its t-th token
  uses the t-th of 8,192 keys split from it (Gumbel-max sampling, which is how mx.random.categorical samples). A row's
  draws therefore do not depend on which runs share its batch, on its position there, or on when they finish.
Plus a per-row token limit, so that no turn runs past a model's context window (m0: 4,096 tokens), and the prompt
length of every row is recorded. Everything else is generate.py's _decode: static left-padded batches of at most
`batch` rows in the given order, chunked prefill, one BatchKVCache per model cache, compaction every 16 steps or when
half the rows have finished. With temperature 0.7, top-p 1.0 and no top-k its sampling distribution is the shared
decoder's; only the random stream differs (per row instead of per cell).

SharedBackend (`decoder: shared`) calls generate.run_cell unchanged: temperature 0.7, top-p 1.0, one seed per cell,
keep_order=True and no token budget (the cell is already one group of at most `batch` rows). All rows of a cell get one
token limit (m0: the context left after the cell's longest prompt).

Both stop the run, rather than feed an empty reply into a conversation, when a cell fails to generate; the failed
cell file (if any) is set aside under a new name, never deleted, and the cell is generated again on the next start.
"""
import json
import time
from pathlib import Path

import mlx.core as mx
from mlx_lm.models.cache import BatchKVCache
from mlx_lm.sample_utils import apply_top_k, apply_top_p

from . import chat
from .common import assert_in_work_root, jl_read
from .generate import PREFILL_CHUNK, Prompt, n_caches, run_cell


# Step keys split from each row's key: always this many (protocol 4.5: at most 8,192 new tokens per turn), so a row's
# t-th key never depends on the longest token limit in its batch.
KEY_STEPS = 8192


class CellFailed(RuntimeError):
    """A cell could not be generated; the run stops and resumes from this cell on the next start."""


def make_row_sampler(temperature, top_p=1.0, top_k=0):
    """sample(logits (B, V), keys (B, 2)) -> tokens (B,), one random key per row."""
    if not temperature or temperature <= 0:
        raise ValueError("protocol 4.5: never greedy")
    inv_t = 1.0 / temperature

    def sample(logits, keys):
        lp = logits.astype(mx.float32)
        lp = lp - mx.logsumexp(lp, axis=-1, keepdims=True)
        if 0 < top_p < 1.0:
            lp = apply_top_p(lp, top_p)
        if top_k and top_k > 0:
            lp = apply_top_k(lp, int(top_k))
        vocab = lp.shape[-1]
        noise = mx.vmap(lambda k: mx.random.gumbel((vocab,), key=k))(keys)
        return mx.argmax(lp * inv_t + noise, axis=-1)

    return sample


def decode_rows(model, seqs, caps, seeds, eos, sample, batch):
    """generate.py's static-batch decoding with per-row seeds and per-row token limits.

    seqs: prompt token lists, in cell order; caps: new-token limit per row (each >= 1); seeds: one int per row.
    Rows are decoded in batches of at most `batch` consecutive rows. Returns {index: (tokens, finish)} with finish
    "stop" (an end-of-sequence token) or "length" (the row's limit)."""
    out = {}
    nc = n_caches(model)
    for g0 in range(0, len(seqs), batch):
        rows = list(range(g0, min(g0 + batch, len(seqs))))
        L = max(len(seqs[i]) for i in rows)
        pad = [L - len(seqs[i]) for i in rows]
        cache = [BatchKVCache(pad) for _ in range(nc)]
        x = mx.array([[0] * p + seqs[i] for p, i in zip(pad, rows)])
        for c0 in range(0, L - 1, PREFILL_CHUNK):          # chunked prefill, as generate.py
            model(x[:, c0:min(c0 + PREFILL_CHUNK, L - 1)], cache=cache)
            mx.eval([c.keys for c in cache] + [c.values for c in cache])
        logits = model(x[:, L - 1:], cache=cache)[:, -1, :]
        T = max(caps[i] for i in rows)
        if T > KEY_STEPS:
            raise ValueError(f"token limit {T} above {KEY_STEPS}")
        base = mx.stack([mx.random.key(int(seeds[i])) for i in rows])
        keys = mx.vmap(lambda k: mx.random.split(k, KEY_STEPS))(base)  # (rows, KEY_STEPS, 2): row r, token t
        slot = list(range(len(rows)))                                  # row's index into `keys`
        toks = {i: [] for i in rows}
        live = [True] * len(rows)
        for step in range(T):
            nxt = sample(logits, keys[mx.array(slot), step])
            for k, (i, t) in enumerate(zip(rows, nxt.tolist())):
                if not live[k]:
                    continue
                if t in eos:
                    out[i] = (toks[i], "stop")
                    live[k] = False
                else:
                    toks[i].append(t)
                    if len(toks[i]) >= caps[i]:
                        out[i] = (toks[i], "length")
                        live[k] = False
            n_live = sum(live)
            if n_live == 0:
                break
            if n_live < len(rows) and (step % 16 == 15 or n_live <= len(rows) // 2):
                keep = [k for k in range(len(rows)) if live[k]]
                ki = mx.array(keep)
                for c in cache:
                    c.filter(ki)
                nxt = nxt[ki]
                rows, slot = [rows[k] for k in keep], [slot[k] for k in keep]
                live = [True] * len(rows)
            logits = model(nxt[:, None], cache=cache)[:, -1, :]
        for k, i in enumerate(rows):
            if i not in out:
                out[i] = (toks[i], "length")
    return out


def _cached(path, reqs):
    """The cell's rows if the file holds a reply for every request and no failed row; else None. An incomplete or
    failed file is set aside under a new name (never deleted), so the cell is generated again."""
    if not path.exists():
        return None
    try:
        done = {r["key"]: r for r in jl_read(path)}
    except ValueError:                                  # a line cut short by a crash while writing
        done = {}
    if all(q.key in done for q in reqs) and not any(done[q.key].get("finish") == "error" for q in reqs):
        return done
    path.rename(path.with_name(f"{path.stem}.set-aside-{time.strftime('%Y%m%d-%H%M%S')}.jsonl"))
    return None


class _Base:
    def __init__(self, model, tokenizer, model_key, run_dir, batch, max_context=None, guard=None, log=print):
        self.model, self.tok, self.key = model, tokenizer, model_key
        self.run_dir = Path(assert_in_work_root(run_dir))
        self.batch, self.ctx, self.guard, self.log = batch, max_context, guard, log
        self.eos = set(tokenizer.eos_token_ids)

    def _encode(self, reqs):
        return [chat.encode(self.tok, self.key, q.messages, add_generation_prompt=True) for q in reqs]

    def _timing(self, cell_id, rows, wall, toks):
        n_pad = len(rows) * max((len(t) for t in toks), default=0)
        with open(self.run_dir / "cells" / "_timing.jsonl", "a") as f:
            f.write(json.dumps({"cell": cell_id, "n": len(rows), "batch": self.batch, "wall_s": wall,
                                "tokens": sum(r["n_tokens"] for r in rows),
                                "prompt_tokens": sum(len(t) for t in toks), "padded_prompt_tokens": n_pad,
                                "peak_gb": round(mx.get_peak_memory() / 2**30, 2)}) + "\n")


class ProtocolBackend(_Base):
    """Protocol sampling and per-run seeds (see the module docstring)."""

    def __init__(self, model, tokenizer, model_key, run_dir, batch, sampling, max_context=None, guard=None,
                 log=print):
        super().__init__(model, tokenizer, model_key, run_dir, batch, max_context, guard, log)
        self.sampling = dict(sampling)
        self.sample = make_row_sampler(sampling["temperature"], sampling.get("top_p", 1.0), sampling.get("top_k", 0))

    def cell(self, cell_id, reqs):
        path = assert_in_work_root(self.run_dir / "cells" / f"{cell_id}.jsonl")
        done = _cached(path, reqs)
        if done is not None:
            return done
        if self.guard:
            self.guard.safe_point()
        toks = self._encode(reqs)
        caps = [q.max_tokens if not self.ctx else min(q.max_tokens, self.ctx - len(t)) for q, t in zip(reqs, toks)]
        fit = [i for i, c in enumerate(caps) if c > 0]
        t0 = time.time()
        res = None
        for attempt in (1, 2):
            try:
                res = decode_rows(self.model, [toks[i] for i in fit], [caps[i] for i in fit],
                                  [reqs[i].seed for i in fit], self.eos, self.sample, self.batch)
                break
            except Exception as e:                              # noqa: BLE001
                self.log(f"  cell {cell_id}: generation failed (attempt {attempt}): {type(e).__name__}: {e}")
                mx.clear_cache()
                if attempt == 2:
                    raise CellFailed(f"{cell_id}: {type(e).__name__}: {e}") from e
        wall = round(time.time() - t0, 2)
        by_row = {i: res[j] for j, i in enumerate(fit)}
        rows = []
        for i, q in enumerate(reqs):
            tk, fin = by_row.get(i, ([], "context"))
            rows.append({"key": q.key, "text": self.tok.decode(tk) if tk else "", "n_tokens": len(tk),
                         "prompt_tokens": len(toks[i]), "finish": fin, "error": None, "cell": cell_id,
                         "seed": q.seed, "greedy": False, "batch": self.batch, "wall_s": wall,
                         "cell_rows": len(reqs), "sampling": self.sampling, "meta": q.meta})
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        self._timing(cell_id, rows, wall, toks)
        return {r["key"]: r for r in rows}


class SharedBackend(_Base):
    """generate.run_cell unchanged (see the module docstring)."""

    def __init__(self, model, tokenizer, model_key, run_id, run_dir, batch, max_new_tokens, max_context=None,
                 guard=None, log=print):
        super().__init__(model, tokenizer, model_key, run_dir, batch, max_context, guard, log)
        self.run_id, self.max_new = run_id, max_new_tokens

    def cell(self, cell_id, reqs):
        path = assert_in_work_root(self.run_dir / "cells" / f"{cell_id}.jsonl")
        toks = self._encode(reqs)
        fit = [i for i, t in enumerate(toks) if not self.ctx or len(t) < self.ctx]
        _cached(path, [reqs[i] for i in fit])   # sets a failed or incomplete file aside
        cap = self.max_new
        if self.ctx and fit:
            cap = min(cap, self.ctx - max(len(toks[i]) for i in fit))
        prompts = [Prompt(key=reqs[i].key, messages=reqs[i].messages, max_tokens=cap, meta=reqs[i].meta)
                   for i in fit]
        got = run_cell(self.model, self.tok, self.key, self.run_id, self.run_dir, cell_id, prompts, guard=self.guard,
                       batch=self.batch, token_budget=10 ** 12, keep_order=True) if prompts else {}
        if any(r.get("finish") == "error" for r in got.values()):
            bad = next(r for r in got.values() if r.get("finish") == "error")
            raise CellFailed(f"{cell_id}: {bad.get('error')}")
        timing = {r["cell"]: r for r in jl_read(self.run_dir / "cells" / "_timing.jsonl")} if prompts else {}
        wall = (timing.get(cell_id) or {}).get("wall_s")
        rows = {}
        for i, q in enumerate(reqs):
            r = dict(got[q.key]) if q.key in got else {"key": q.key, "text": "", "n_tokens": 0, "finish": "context",
                                                       "error": None, "cell": cell_id}
            r.update(prompt_tokens=len(toks[i]), wall_s=wall, batch=self.batch, cell_rows=len(reqs))
            rows[q.key] = r
        return rows
