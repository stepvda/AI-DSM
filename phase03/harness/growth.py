"""E8's two analyses on stored checkpoints (design 8.5, 9.7, 10.10; config/growth.yaml; runbook Q98).

Representation change (P21): linear CKA (Kornblith et al. 2019, [30]) between the anchor's (the base model's) and a
checkpoint's hidden states, layer by layer, on 2,048 tokens of the model's general loss-set rows (held back from every
run). A layer is the residual stream an original block hands to the next original block, so A4's inserted blocks are
read together with the block they follow; below A4's first inserted block the two models compute the same thing.

Knowledge-capacity probe (P22): 500 registry facts (which block owns a table or an HTTP route) asked as a plain-text
sentence completed by a block id, a format no training row uses; each candidate id is scored by its log-probability,
nothing is generated. Bits per [9]: log2(S) + log2 p(true) per fact, p normalised over the S trained blocks.

The probe items name own tables and routes, so they live in the work root only (eval/capacity_probe); results/ keeps
counts, hashes and numbers. Both analyses load one model at a time; the anchor's CKA features are cached in the work
root (analysis/growth) under a key of the model and the token sample.
"""
import hashlib
import json
import math
import random
import sqlite3
from pathlib import Path

import numpy as np
import yaml

from .common import KIT, MODELS, SMOKE, WORK, jload

GCFG = yaml.safe_load((KIT / "config" / "growth.yaml").read_text(encoding="utf-8"))
CKA, PROBE = GCFG["cka"], GCFG["probe"]
REGISTRY = WORK / "registry" / "registry.sqlite"
PROBE_DIR = (WORK / "smoke" if SMOKE else WORK) / "eval" / "capacity_probe"
ANCHORS = (WORK / "smoke" if SMOKE else WORK) / "analysis" / "growth"   # anchor features, per-item probe rows


def _h(*parts):
    return hashlib.sha256("\0".join(str(p) for p in parts).encode()).hexdigest()


# ================================================================================================== CKA
def linear_cka(X, Y):
    """Linear CKA of two (n, d) feature matrices over the same n inputs, in float64: <K, L> / (|K| |L|) with
    K = Xc Xc^T and L = Yc Yc^T on column-centred features (Kornblith et al. 2019)."""
    X = np.asarray(X, np.float64)
    Y = np.asarray(Y, np.float64)
    if X.shape[0] != Y.shape[0]:
        raise ValueError(f"CKA needs the same inputs: {X.shape[0]} and {Y.shape[0]} rows")
    X = X - X.mean(0, keepdims=True)
    Y = Y - Y.mean(0, keepdims=True)
    K, L = X @ X.T, Y @ Y.T
    den = math.sqrt(float((K * K).sum()) * float((L * L).sum()))
    return float((K * L).sum() / den) if den > 0 else float("nan")


def capture_points(n_layers, positions=()):
    """For each original block, the index (in the model's block list) whose output is the state the next original
    block receives: the block itself, or the last block A4 inserted behind it. positions: the inserted blocks'
    indices (A4 checkpoint `a4.positions`); none for every other arm and the base model."""
    pos = set(positions or ())
    orig = [j for j in range(n_layers) if j not in pos]
    return [(orig[k + 1] if k + 1 < len(orig) else n_layers) - 1 for k in range(len(orig))]


def below_first_new(n_layers, positions):
    """Original layers whose captured state comes before A4's first inserted block (empty for other arms)."""
    if not positions:
        return []
    first = min(positions)
    return [i for i, c in enumerate(capture_points(n_layers, positions)) if c < first]


def token_sample(model_key, tok, general_rows=None, cfg=None):
    """[(row id, token ids, positions)] of the general loss-set rows, and the sample's SHA-256 (row ids, lengths and
    positions). The rows are drawn exactly as the trainer draws its general loss set (formats.loss_set_rows at the
    knowledge stage's length), so no run trained on them."""
    from . import formats as F
    from . import replay as RP
    c = cfg or CKA
    if general_rows is None:
        general_rows = RP.load_general(model_key, RP.p8_skip_ids()[0])
    enc = F.Encoder(tok, model_key, seq_len=F.stage_seq("knowledge")[0])
    rows = F.loss_set_rows("general", enc, cfg=F.TCFG, general_rows=general_rows)[: c["rows"]]
    out = []
    for r in rows:
        ids = np.asarray(enc.row(r)[0][0], np.int32)[: c["max_tokens"]]
        cand = list(range(min(c["skip_first"], max(0, len(ids) - 1)), len(ids)))
        rng = random.Random(f"{c['seed']}|{r['id']}")
        pos = sorted(rng.sample(cand, min(c["per_row"], len(cand))))
        out.append((r["id"], ids, pos))
    sha = _h(*(f"{rid}:{len(ids)}:{','.join(map(str, pos))}" for rid, ids, pos in out))
    return out, sha


class _Tap:
    """Wraps a block and keeps its output hidden states in `store[index]`; everything else is the block's."""

    def __init__(self, inner, store, index):
        self.inner, self.store, self.index = inner, store, index

    def __getattr__(self, key):
        return getattr(self.inner, key)

    def __call__(self, x, *args, **kwargs):
        out = self.inner(x, *args, **kwargs)
        self.store[self.index] = out[0] if isinstance(out, tuple) else out
        return out


def features(model, sample, points, router=None, log=None):
    """(len(points), n_tokens, d) float16: the hidden states after each capture point at the sample's positions. A5's
    router (if any) picks the expert per row, as at generation."""
    import mlx.core as mx
    from . import arms
    layers = arms.layers_of(model)
    store, saved = {}, list(layers)
    want = sorted(set(points))
    for i in want:
        layers[i] = _Tap(layers[i], store, i)
    per_point = [[] for _ in points]
    try:
        for k, (rid, ids, pos) in enumerate(sample):
            if router is not None:
                arms.set_active(model, router.route(model, [ids.tolist()])[0])
            store.clear()
            model(mx.array(ids[None]))
            sel = mx.array(np.asarray(pos, np.int32))
            hs = [store[c][0, sel, :].astype(mx.float32) for c in points]
            mx.eval(hs)
            for j, h in enumerate(hs):
                per_point[j].append(np.asarray(h).astype(np.float16))
            if log and (k + 1) % 64 == 0:
                log(f"features: {k + 1}/{len(sample)} rows")
    finally:
        for i, layer in enumerate(saved):
            layers[i] = layer
        store.clear()
    return np.stack([np.concatenate(p, 0) for p in per_point], 0)


def cka_by_layer(anchor, trained):
    """CKA per original layer of two (L, n, d) feature stacks."""
    if anchor.shape[:2] != trained.shape[:2]:
        raise ValueError(f"feature stacks differ: {anchor.shape} and {trained.shape}")
    return [linear_cka(anchor[i], trained[i]) for i in range(anchor.shape[0])]


def cka_summary(values, n_layers, positions=()):
    """The numbers the analysis reads: per layer, top, and for A4 the layers below the first inserted block."""
    below = below_first_new(n_layers, positions)
    return {"layers": [round(v, 6) for v in values], "cka_top": round(values[-1], 6),
            "cka_min": round(min(values), 6),
            "first_new_after_layer": (min(positions) - 1) if positions else None,
            "layers_below_first_new": len(below),
            "cka_min_below_first_new": round(min(values[i] for i in below), 6) if below else None,
            "identical_below_first_new": (min(values[i] for i in below) >= CKA["identical"]) if below else None}


def anchor_path(model_key, sample_sha):
    return ANCHORS / f"cka_anchor_{model_key}_{sample_sha[:12]}.npz"


# ================================================================================================== probe
def trained_blocks(con):
    """The blocks E3 and E4 train on: the registry's train split minus the development blocks (and any held-out)."""
    from . import formats as F
    train = {b for b, s in con.execute("select id, split from blocks") if s == "train"}
    return sorted(train - F.dev_blocks() - F.heldout_blocks())


def eligible_facts(con, blocks):
    """{kind: [(name, owner)]}: tables (created) and routes ("METHOD path") that exactly one block has, over every
    block, whose owner is a trained block and whose name does not contain the owner's id or its last part."""
    owners_t, owners_r = {}, {}
    for name, b in con.execute("select distinct name, block from entities where op = 'create'"):
        owners_t.setdefault(name, set()).add(b)
    for m, p, b in con.execute("select distinct method, path, block from interfaces"):
        owners_r.setdefault(f"{m.upper()} {p}", set()).add(b)
    keep = set(blocks)

    def ok(name, owner):
        low, parts = name.lower(), owner.lower().split("-")
        return owner.lower() not in low and (len(parts[-1]) < 4 or parts[-1] not in low)

    out = {}
    for kind, owners in (("table", owners_t), ("route", owners_r)):
        out[kind] = sorted((n, next(iter(o))) for n, o in owners.items()
                           if len(o) == 1 and next(iter(o)) in keep and ok(n, next(iter(o))))
    return out


def draw_items(facts, cfg=None):
    """A seeded draw of cfg.kinds facts per kind, spread over the blocks (round robin, at most per_block_cap each)."""
    c = cfg or PROBE
    items = []
    for kind, n in c["kinds"].items():
        by = {}
        for name, owner in facts.get(kind, []):
            by.setdefault(owner, []).append(name)
        rng = random.Random(f"{c['seed']}|{kind}")
        for b in sorted(by):
            rng.shuffle(by[b])
            if c.get("per_block_cap"):
                by[b] = by[b][: c["per_block_cap"]]
        order = sorted(by)
        rng.shuffle(order)
        picked, k = [], 0
        while len(picked) < n and any(by.values()):
            b = order[k % len(order)]
            if by[b]:
                picked.append((by[b].pop(), b))
            k += 1
        for i, (name, owner) in enumerate(sorted(picked)):
            items.append({"id": f"KP-{kind}-{i + 1:03d}", "kind": kind, "name": name, "answer": owner})
    return items


def build_items(registry=REGISTRY, cfg=None):
    """(items, manifest) from the registry; the manifest holds counts and hashes only."""
    con = sqlite3.connect(f"file:{registry}?mode=ro", uri=True)
    blocks = trained_blocks(con)
    facts = eligible_facts(con, blocks)
    items = draw_items(facts, cfg)
    meta = dict(con.execute("select key, value from meta").fetchall())
    man = {"candidates": len(blocks), "candidates_sha256": _h(*blocks),
           "eligible": {k: len(v) for k, v in facts.items()}, "eligible_total": sum(len(v) for v in facts.values()),
           "items": len(items), "by_kind": {k: sum(1 for i in items if i["kind"] == k) for k in (cfg or PROBE)["kinds"]},
           "blocks_with_items": len({i["answer"] for i in items}),
           "items_sha256": _h(*(json.dumps(i, sort_keys=True) for i in items)),
           "registry": {k: meta[k] for k in sorted(meta) if "sha" in k or k in ("built", "version")},
           "config": {k: v for k, v in (cfg or PROBE).items()}}
    return items, blocks, man


def prompt_of(item, cfg=None):
    c = cfg or PROBE
    return c["head"] + "\n" + c[item["kind"]].format(name=item["name"])


def bits_of(logps, true_index):
    """[9]'s bits for one fact: log2(S) + log2 p(true), p the candidates' log-probabilities normalised over S."""
    lp = np.asarray(logps, np.float64)
    m = lp.max()
    lse = m + math.log(np.exp(lp - m).sum())
    return math.log2(len(lp)) + (lp[true_index] - lse) / math.log(2)


def candidate_logps(model, tok, prompt, candidates, close='"', chunk=16):
    """Sum of the log-probabilities of each candidate's tokens (and the closing quote) after the prompt. The prompt
    and the continuation are encoded apart and joined (as lm-evaluation-harness does), so every candidate follows the
    same prompt tokens."""
    import mlx.core as mx
    p_ids = tok.encode(prompt)
    conts = [tok.encode(c + close, add_special_tokens=False) for c in candidates]
    out = []
    for s in range(0, len(conts), chunk):
        part = conts[s:s + chunk]
        L = len(p_ids) + max(len(c) for c in part)
        pad = tok.pad_token_id if getattr(tok, "pad_token_id", None) is not None else 0
        batch = np.full((len(part), L), pad, np.int32)
        for i, c in enumerate(part):
            batch[i, :len(p_ids) + len(c)] = p_ids + c
        lo = len(p_ids) - 1
        logits = model(mx.array(batch))[:, lo:L - 1, :].astype(mx.float32)
        lsm = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        mx.eval(lsm)
        lsm = np.asarray(lsm)
        for i, c in enumerate(part):
            out.append(float(sum(lsm[i, t, tok_id] for t, tok_id in enumerate(c))))
    return out


def score_probe(model, tok, items, candidates, cfg=None, router=None, log=None):
    """Per item: the true block's rank, correctness and bits, from content-free calibrated scores (config
    probe.calibration), and the raw bits beside them. A5's router picks the expert per prompt, as at generation."""
    from . import arms
    c = cfg or PROBE
    idx = {b: i for i, b in enumerate(candidates)}

    def logps(prompt):
        if router is not None:
            arms.set_active(model, router.route(model, [tok.encode(prompt)])[0])
        return candidate_logps(model, tok, prompt, candidates, c["close"], c["chunk"])

    prior = {}
    if c.get("calibration") == "content_free":
        for kind in sorted({it["kind"] for it in items}):
            prior[kind] = logps(prompt_of({"kind": kind, "name": c["content_free_name"]}, c))
    rows = []
    for k, it in enumerate(items):
        raw = logps(prompt_of(it, c))
        pr = prior.get(it["kind"])
        lp = [a - b for a, b in zip(raw, pr)] if pr else raw
        t = idx[it["answer"]]
        rows.append({"id": it["id"], "kind": it["kind"], "bits": round(bits_of(lp, t), 6),
                     "bits_raw": round(bits_of(raw, t), 6),
                     "rank": int(1 + sum(1 for x in lp if x > lp[t])), "correct": bool(lp[t] >= max(lp))})
        if log and (k + 1) % 50 == 0:
            log(f"probe: {k + 1}/{len(items)} items")
    return rows


def probe_summary(rows):
    n = len(rows)
    by = {}
    for r in rows:
        by.setdefault(r["kind"], []).append(r)
    s = lambda rs: {"n": len(rs), "bits": round(sum(r["bits"] for r in rs), 3),
                    "bits_raw": round(sum(r.get("bits_raw", 0.0) for r in rs), 3),
                    "bits_per_fact": round(sum(r["bits"] for r in rs) / max(1, len(rs)), 5),
                    "accuracy": round(sum(r["correct"] for r in rs) / max(1, len(rs)), 4),
                    "mean_rank": round(sum(r["rank"] for r in rs) / max(1, len(rs)), 3)}
    return dict(s(rows), by_kind={k: s(v) for k, v in sorted(by.items())}, n=n)


def stored(trained, base, eligible_total, trainable_params, cfg=None):
    """Knowledge stored by training ([9]): the probe's bits gained over the base model, the gain scaled to the
    catalogue's eligible facts, the arm's capacity (2 bits per trainable parameter) and the share of it used."""
    c = cfg or PROBE
    gain = trained["bits"] - base["bits"]
    per = gain / max(1, trained["n"])
    cat = per * eligible_total
    cap = c["capacity_bits_per_param"] * trainable_params if trainable_params else None
    return {"probe_bits_gained": round(float(gain), 3), "bits_gained_per_fact": round(float(per), 5),
            "catalogue_bits": round(float(cat), 1), "eligible_facts": int(eligible_total),
            "capacity_bits": float(cap) if cap else None, "share_of_capacity": float(cat / cap) if cap else None}


def load_items():
    p = PROBE_DIR / "items.jsonl"
    if not p.exists():
        raise SystemExit(f"no probe items at {p}: run scripts/e8_growth.py items")
    items = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    man = jload(PROBE_DIR / "manifest.json")
    return items, man


def base_path(model_key):
    man = jload(MODELS / "MODELS.json", {}) or {}
    return man[model_key]["path"]
