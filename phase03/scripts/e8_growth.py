#!/usr/bin/env python3
"""E8's analyses on stored checkpoints (design 8.5, 9.7, 10.10; config/growth.yaml; harness/growth.py; runbook Q98).

    ~/AIDSM-SWB1/env/bin/python scripts/e8_growth.py items [--smoke]
    ~/AIDSM-SWB1/env/bin/python scripts/e8_growth.py cka   --model KEY [--ckpt CKPT] [--limit N] [--smoke]
    ~/AIDSM-SWB1/env/bin/python scripts/e8_growth.py probe --model KEY [--ckpt CKPT] [--limit N] [--smoke]

items  no model: draws the knowledge-capacity probe's 500 facts from the registry into the work root
       (eval/capacity_probe/items.jsonl and manifest.json; an earlier, different file is set aside, never deleted) and
       writes results/growth_probe/items_manifest.json (counts and hashes only).
cka    the base model's features on the general loss-set tokens (cached in the work root under the model and the
       token sample), and with --ckpt the checkpoint's, then linear CKA per layer: results/growth_cka/<tag>.json
       (numbers only; without --ckpt the tag is base-<model> and the file records the anchor alone).
probe  scores the probe on the base model (no --ckpt) or a checkpoint: results/growth_probe/<tag>.json (bits,
       accuracy, rank; per-item numbers in the work root). A checkpoint's file also holds the knowledge stored over the
       base model's result, scaled to the catalogue, against the arm's capacity, once the base file exists.

GPU jobs, one model at a time, under the coexistence guard; detached like every other GPU job (a queue script).
--smoke writes under WORK/smoke; --limit N uses the first N rows (cka) or items (probe), smoke only.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

if "--smoke" in sys.argv:
    os.environ["AIDSM_SMOKE"] = "1"

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import RESULTS, SMOKE, jdump, jload, now, release, setup_env  # noqa: E402
from harness import growth as G  # noqa: E402


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def ckpt_record(model_key, ckpt):
    from harness import checkpoints as CK
    d = CK.resolve(ckpt)
    s = CK.summary(d)
    if s["model_key"] != model_key:
        sys.exit(f"--ckpt {d} was trained on {s['model_key']}, not {model_key}")
    links = CK.chain(d)
    n = [j.get("n_params") or 0 for _, j in links]
    arm = s["arm"]
    s["trainable_params"] = max(n) if arm in ("A1", "A4") else sum(n)   # A4 continues the same blocks; A1 all weights
    s["a4_positions"] = (links[0][1].get("a4") or {}).get("positions") or []
    s["tag"] = CK.default_tag(d)
    return d, s


def load(model_key, d=None):
    """(model, tokenizer, router) of the base model or a checkpoint (A5: its router, applied per row by the caller)."""
    if d is None:
        from mlx_lm import load as mload
        model, tok = mload(str(G.base_path(model_key)))
        return model, tok, None
    from harness import checkpoints as CK
    from harness.routing import router_of
    model, tok = CK.load_arm(model_key, d, route=True)
    return model, tok, router_of(model)


def cmd_items(a):
    items, blocks, man = G.build_items()
    G.PROBE_DIR.mkdir(parents=True, exist_ok=True)
    p = G.PROBE_DIR / "items.jsonl"
    text = "".join(json.dumps(i, ensure_ascii=False, sort_keys=True) + "\n" for i in items)
    if p.exists() and p.read_text(encoding="utf-8") != text:
        aside = p.with_name(f"items.set-aside-{time.strftime('%Y%m%d-%H%M%S')}.jsonl")
        p.rename(aside)
        log(f"earlier items set aside: {aside.name}")
    p.write_text(text, encoding="utf-8")
    jdump(dict(man, blocks=blocks, made=now()), G.PROBE_DIR / "manifest.json")
    out = RESULTS / "growth_probe"
    out.mkdir(parents=True, exist_ok=True)
    jdump(dict(man, made=now(), what="knowledge-capacity probe items (design 9.7): counts and hashes only"),
          out / "items_manifest.json")
    log(f"probe items: {man['items']} ({man['by_kind']}) from {man['eligible_total']} eligible facts "
        f"({man['eligible']}), {man['candidates']} candidate blocks, {man['blocks_with_items']} blocks with items; "
        f"sha {man['items_sha256'][:12]}")


def cmd_cka(a):
    import numpy as np
    from harness.guard import Guard
    d, s = (None, None) if not a.ckpt else ckpt_record(a.model, a.ckpt)
    tag = s["tag"] if s else f"base-{a.model}"
    t0 = time.time()
    with Guard(f"e8_cka_{tag}") as guard:
        model, tok, router = load(a.model, None)
        sample, sha = G.token_sample(a.model, tok)
        if a.limit:
            if not SMOKE:
                sys.exit("--limit is for --smoke runs")
            sample = sample[: a.limit]
            sha = G._h(sha, "limit", a.limit)
        n_base = len(__import__("harness.arms", fromlist=["x"]).layers_of(model))
        ap = G.anchor_path(a.model, sha)
        if ap.exists():
            anchor = np.load(ap)["features"]
            log(f"anchor features from {ap.name}: {anchor.shape}")
        else:
            anchor = G.features(model, sample, G.capture_points(n_base), log=log)
            ap.parent.mkdir(parents=True, exist_ok=True)
            np.savez(ap, features=anchor)
            log(f"anchor features {anchor.shape} -> {ap.name}")
        del model
        release()
        res = {"what": "E8 representation change: linear CKA per layer against the base model (design 8.5)",
               "time": now(), "model": a.model, "sample_sha256": sha, "tokens": int(anchor.shape[1]),
               "rows": len(sample), "base_layers": n_base, "config": G.CKA, "smoke": SMOKE}
        if d is not None:
            model, tok, router = load(a.model, d)
            from harness import arms
            n = len(arms.layers_of(model))
            pts = G.capture_points(n, s["a4_positions"])
            if len(pts) != n_base:
                sys.exit(f"{len(pts)} original layers in the checkpoint, {n_base} in the base model")
            feats = G.features(model, sample, pts, router=router, log=log)
            del model
            release()
            vals = G.cka_by_layer(anchor, feats)
            res.update({"ckpt": s, "run_id": s["run_id"], "point": s["point"], "arm": s["arm"], "seed": s["seed"],
                        "stage": s["stage"], "layers_in_checkpoint": n, "routed": router is not None},
                       **G.cka_summary(vals, n, s["a4_positions"]))
        res["seconds"] = round(time.time() - t0, 1)
        res["peak_gb"] = getattr(guard, "peak_gb", None)
    out = RESULTS / "growth_cka"
    out.mkdir(parents=True, exist_ok=True)
    jdump(res, out / f"{tag}.json")
    log(f"{tag}: " + (f"CKA top {res.get('cka_top')}, min {res.get('cka_min')}, below first new "
                      f"{res.get('cka_min_below_first_new')}" if d is not None else "anchor only")
        + f" ({res['seconds']} s)")


def cmd_probe(a):
    from harness.guard import Guard
    items, man = G.load_items()
    if a.limit:
        if not SMOKE:
            sys.exit("--limit is for --smoke runs")
        items = items[: a.limit]
    d, s = (None, None) if not a.ckpt else ckpt_record(a.model, a.ckpt)
    tag = s["tag"] if s else f"base-{a.model}"
    t0 = time.time()
    with Guard(f"e8_probe_{tag}") as guard:
        model, tok, router = load(a.model, d)
        rows = G.score_probe(model, tok, items, man["blocks"], router=router, log=log)
        del model
        release()
    summ = G.probe_summary(rows)
    res = {"what": "E8 knowledge-capacity probe (design 9.7, [9]): bits on the registry facts", "time": now(),
           "model": a.model, "items_sha256": man["items_sha256"], "candidates": man["candidates"],
           "limit": a.limit, "smoke": SMOKE, **summ, "seconds": round(time.time() - t0, 1),
           "peak_gb": getattr(guard, "peak_gb", None)}
    if s:
        res.update({"ckpt": s, "run_id": s["run_id"], "point": s["point"], "arm": s["arm"], "seed": s["seed"],
                    "stage": s["stage"], "routed": router is not None})
        base = jload(RESULTS / "growth_probe" / f"base-{a.model}.json")
        if base and base.get("items_sha256") == man["items_sha256"] and base.get("n") == summ["n"]:
            res["stored"] = G.stored(summ, base, man["eligible_total"], s["trainable_params"])
        else:
            res["stored"] = None
            log("no base-model probe result on the same items yet: knowledge stored not computed")
    G.ANCHORS.mkdir(parents=True, exist_ok=True)
    with open(G.ANCHORS / f"probe_{tag}.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    out = RESULTS / "growth_probe"
    out.mkdir(parents=True, exist_ok=True)
    jdump(res, out / f"{tag}.json")
    log(f"{tag}: {summ['n']} facts, {summ['bits']} bits ({summ['bits_per_fact']} a fact), accuracy {summ['accuracy']}, "
        f"mean rank {summ['mean_rank']} of {man['candidates']} ({res['seconds']} s)"
        + (f"; stored {res['stored']}" if s and res.get("stored") else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["items", "cka", "probe"])
    ap.add_argument("--model")
    ap.add_argument("--ckpt", default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--smoke", action="store_true")
    a = ap.parse_args()
    setup_env(offline=True)
    if a.cmd != "items" and not a.model:
        sys.exit("give --model")
    {"items": cmd_items, "cka": cmd_cka, "probe": cmd_probe}[a.cmd](a)


if __name__ == "__main__":
    main()
