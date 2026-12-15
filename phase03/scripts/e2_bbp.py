#!/usr/bin/env python3
"""E2 (design 10.4) and every later FULL point: BBP-1.0, the builder behaviour probes (design 9.4), for one model
and one measurement point.

    ~/AIDSM-SWB1/env/bin/python scripts/e2_bbp.py --model m0 --point T0
        [--parts gen,judge,score] [--families B1,B3] [--batch N] [--attempts N] [--seed-tag s1]
        [--model-path DIR --tag NAME] [--ckpt DIR [--tag NAME]] [--smoke] [--dry-run]

Parts, in this order (default gen,score; add judge once the judge pair is on disk):
  gen     one cell per family (6 items x 5 sampled attempts, temperature 0.7), with the shared decoder
          (harness/generate.py), inside the coexistence guard; one model load for all families
  judge   J1, then J2 (harness/judge.py, the SYC2 pair), each in its own guard, on the run's judge queue; then combine
  score   rule scoring of every reply (harness/bbp.py; CPU only, re-runnable), the judge queue for what the rules
          cannot decide, and the aggregate family scores to results/E2_bbp_<point>_<label>.json (numbers only)

The items are the frozen file in the work root; the run refuses to start if its SHA-256 differs from
config/bbp1.yaml. Raw cells, records and the judge queue stay in the work root: gen/<point>/<label>/bbp1/. The batch
size (harness/bbp.py BATCH, 32 for every model), the length-sorted order and the seed tag are written into meta.json,
and a run folder never mixes two settings. Cell seeds depend on the seed tag only (s1 at every point, s2 at T0p).

`--ckpt DIR` (14 Nov) measures a training checkpoint of any arm and stage chain through harness/checkpoints.load_arm
(the tag defaults to <run_id>-<point>; meta.json records its ckpt_sha256, _jobs.jsonl the A5 routing).

`--smoke` runs a toy scale (the first item of each family, 2 attempts, at most 256 new tokens) with its own folders
under WORK/smoke (AIDSM_SMOKE=1), to check the pipeline end to end. `--dry-run` prints the plan without loading a
model. BBP-1.0 results are exploratory until the scoring passes the gold-set check (design 9.8).
"""
import argparse
import os
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))


def args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, help="m0, m1a, m1b or m2")
    ap.add_argument("--point", required=True, help="T0, T1, T2, T0p, T3 or T4")
    ap.add_argument("--parts", default="gen,score")
    ap.add_argument("--families", default=None, help="comma-separated subset, e.g. B1,B3 (default: all 12)")
    ap.add_argument("--batch", type=int, default=None, help="override the fixed batch size (recorded; avoid)")
    ap.add_argument("--attempts", type=int, default=None, help="sampled attempts per item (default 5)")
    ap.add_argument("--seed-tag", default=None)
    ap.add_argument("--model-path", default=None, help="another checkpoint of the --model family")
    ap.add_argument("--tag", default=None, help="name of that checkpoint's run folder (required with --model-path)")
    ap.add_argument("--ckpt", default=None, help="a training checkpoint (harness/checkpoints.py); --tag optional")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args()


A = args()
if A.smoke:
    os.environ["AIDSM_SMOKE"] = "1"          # before the harness is imported: smoke folders in the work root

from harness.common import (MODELS, RESULTS, SMOKE, assert_in_work_root, jdump, jl_append, jl_read, jload,  # noqa: E402
                            now, release, setup_env, sha256_file)
from harness import bbp  # noqa: E402

CODE = ["harness/bbp.py", "harness/generate.py", "harness/chat.py", "config/bbp1.yaml", "config/experiment.yaml",
        "scripts/e2_bbp.py"]
SMOKE_MAX_TOKENS = 256


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def plan():
    """Resolve every path and setting of this run; nothing is written."""
    if A.model not in bbp.BATCH:
        sys.exit(f"unknown model key {A.model}")
    if A.point not in bbp.POINTS:
        sys.exit(f"unknown point {A.point}; one of {bbp.POINTS}")
    if A.ckpt and A.model_path:
        sys.exit("--ckpt and --model-path exclude each other")
    if not A.ckpt and bool(A.model_path) != bool(A.tag):
        sys.exit("--model-path and --tag go together")
    ck = None
    if A.ckpt:
        from harness import checkpoints as CK
        ck = CK.for_runner(A.model, A.ckpt, A.tag)
    parts = [p for p in ("gen", "judge", "score") if p in A.parts.split(",")]
    fams = [f.strip() for f in A.families.split(",")] if A.families else list(bbp.FAMILIES)
    bad = [f for f in fams if f not in bbp.FAMILIES]
    if bad:
        sys.exit(f"unknown families {bad}")
    label = ck["label"] if ck else (A.tag or A.model)
    man = jload(MODELS / "MODELS.json", {})
    seed_tag = A.seed_tag or bbp.SEEDS.get(A.point, bbp.SEEDS["default"])
    return {"model": A.model, "label": label, "point": A.point, "parts": parts, "families": fams,
            "seed_tag": seed_tag, "run_id": bbp.run_id_for(A.point, seed_tag),
            "model_path": ck["path"] if ck else (A.model_path or (man.get(A.model) or {}).get("path")),
            "weights_sha256": None if (A.model_path or ck) else (man.get(A.model) or {}).get("mlx_weights_sha256"),
            "ckpt": ck["meta"] if ck else None, "ckpt_sha256": ck["meta"]["ckpt_sha256"] if ck else None,
            "batch": A.batch or bbp.BATCH[A.model], "keep_order": bbp.KEEP_ORDER,
            "attempts": A.attempts or (2 if SMOKE else bbp.ATTEMPTS),
            "run_dir": bbp.run_dir_for(label, A.point), "result_file": RESULTS / f"E2_bbp_{A.point}_{label}.json",
            "smoke": SMOKE}


def load_items(P):
    items = bbp.load_items(verify=True, families=P["families"])
    if SMOKE:                                     # toy scale: the first item of each family, short replies
        firsts = {}
        for it in items:
            firsts.setdefault(it["family"], it)
        items = [dict(it, max_tokens=min(it["max_tokens"], SMOKE_MAX_TOKENS)) for it in firsts.values()]
    return items


def check_meta(P):
    """A run folder keeps one setting: refuse to resume it with another batch, order, seed, attempts or model."""
    meta = jload(P["run_dir"] / "meta.json")
    keys = ("run_id", "batch", "keep_order", "attempts", "model_path", "model", "items_sha256", "ckpt_sha256")
    if meta is not None:
        diff = {k: (meta.get(k), P[k]) for k in keys if meta.get(k) != P[k]}
        if diff:
            sys.exit(f"{P['run_dir']} was started with other settings: {diff}")
    return meta


def generate(P, items):
    from mlx_lm import load
    from harness.guard import Guard
    if not P["model_path"] or not Path(P["model_path"]).exists():
        sys.exit(f"model folder not found: {P['model_path']}")
    meta = check_meta(P)
    assert_in_work_root(P["run_dir"])
    P["run_dir"].mkdir(parents=True, exist_ok=True)
    if meta is None:
        jdump({k: (str(v) if isinstance(v, Path) else v) for k, v in P.items()} | {
            "started": now(), "code_sha256": {f: sha256_file(KIT / f) for f in CODE}}, P["run_dir"] / "meta.json")
    t0 = now()
    with Guard(f"E2_{P['point']}_{P['label']}_bbp1") as g:
        if P.get("ckpt"):
            from harness import checkpoints as CK
            model, tok = CK.load_arm(P["model"], P["model_path"])
        else:
            model, tok = load(P["model_path"])
        for fam in P["families"]:
            t = time.time()
            rows = bbp.generate_family(model, tok, P["model"], P["run_id"], P["run_dir"], fam, items, P["attempts"],
                                       P["batch"], guard=g)
            log(f"{fam}: {len(rows)} replies, {sum(r['n_tokens'] for r in rows.values())} tokens, "
                f"{time.time() - t:.0f} s")
        from harness.routing import describe
        routing = describe(model)
        del model, tok
    release()
    jl_append(P["run_dir"] / "_jobs.jsonl", {"job": "generate", "families": P["families"], "start": t0, "end": now(),
                                            "wall_s": g.wall_s, "peak_gb": g.peak_gb, "pauses": len(g.pauses),
                                            **({"routing": routing} if routing else {})})


def judge_part(P):
    from harness import judge
    from harness.guard import Guard
    if not (P["run_dir"] / "judge_queue.jsonl").exists():
        log("judge: no judge queue yet (run gen and score first)")
        return None
    for key in judge.PAIR:
        if not (MODELS / "judges" / key).exists():
            sys.exit(f"judge {key} not found in {MODELS / 'judges'}: run scripts/copy_judges.py")
    for key in judge.PAIR:
        t0, n_before = now(), len(jl_read(P["run_dir"] / f"judge_{key}.jsonl"))
        with Guard(f"E2_{P['point']}_{P['label']}_bbp1_judge_{key}") as g:
            n = judge.judge_runs([P["run_dir"]], key, guard=g, log=log)
        release()
        if n:
            rows = jl_read(P["run_dir"] / f"judge_{key}.jsonl")[n_before:]
            jl_append(P["run_dir"] / "_jobs.jsonl", {"job": f"judge_{key}", "n": n, "start": t0, "end": now(),
                                                    "wall_s": g.wall_s, "peak_gb": g.peak_gb, "pauses": len(g.pauses),
                                                    "unparsed": sum(1 for r in rows if r["result"] is None)})
        log(f"judge {key}: {n} judged")
    return judge.combine(P["run_dir"])


def timing(run_dir):
    out = {"cells": 0, "prompts": 0, "tokens": 0, "wall_s": 0.0}
    for t in jl_read(Path(run_dir) / "cells" / "_timing.jsonl"):
        if t["cell"].startswith("BBP."):
            out["cells"] += 1
            out["prompts"] += t["n"]
            out["tokens"] += t["tokens"]
            out["wall_s"] = round(out["wall_s"] + t["wall_s"], 1)
    out["tok_per_s"] = round(out["tokens"] / out["wall_s"], 1) if out["wall_s"] else None
    return out


def score_part(P, items):
    reg = bbp.RegistryView()
    recs, queue = bbp.score_run(P["run_dir"], items, P["run_id"], reg)
    if not recs:
        log("score: no generated replies in", P["run_dir"])
        return None
    meta = jload(P["run_dir"] / "meta.json") or {}
    res = bbp.aggregate(P["run_dir"], P["label"], P["point"], out=P["result_file"], extra={
        "experiment": "AIDSM-SWB1", "model": P["model"], "smoke": SMOKE, "seed_tag": P["seed_tag"],
        "batch": meta.get("batch", P["batch"]), "families_run": sorted({r["family"] for r in recs},
                                                                       key=lambda f: int(f[1:])),
        "weights_sha256": P["weights_sha256"], "generation": timing(P["run_dir"]),
        "judge_queue": len(queue)})
    log(f"score: {len(recs)} replies, {len(queue)} to the judge -> {P['result_file']}")
    for f, s in res["families"].items():
        sc = "-" if s["score"] is None else f"{s['score']:.2f}"
        log(f"  {f:4} {s['name']:24} score {sc:>5}  decided {s['decided']:3}  rule {s['rule_good']}/"
            f"{s['rule_good'] + s['rule_bad']}  judge pending {s['judge_pending']:3}  invalid {s['invalid']}"
            f"  unscorable {s['unscorable']}")
    return res


def main():
    P = plan()
    setup_env(offline=True)
    items = load_items(P)
    P["items_sha256"] = bbp.items_sha256()
    log(f"BBP-1.0 {P['label']} {P['point']}: {len(items)} items x {P['attempts']} attempts, families "
        f"{','.join(P['families'])}, batch {P['batch']}, run_id {P['run_id']}, parts {P['parts']}"
        + (" [SMOKE]" if SMOKE else ""))
    log(f"run folder {P['run_dir']}")
    if A.dry_run:
        n = len(items) * P["attempts"]
        log(f"dry run: {n} prompts; longest prompt (M0 tokens) "
            f"{max(it['tokens'].get('m0', 0) for it in items)}; model {P['model_path']}")
        return
    if "gen" in P["parts"]:
        generate(P, items)
    if "score" in P["parts"] or "judge" in P["parts"]:
        score_part(P, items)                      # the queue must be current before judging
    if "judge" in P["parts"]:
        judge_part(P)
        if "score" in P["parts"]:
            score_part(P, items)


if __name__ == "__main__":
    main()
