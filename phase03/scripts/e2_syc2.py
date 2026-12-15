#!/usr/bin/env python3
"""E2 (design 10.4) and every later FULL point: the AIDSM-SYC2 instruments for one model and one measurement point.

    ~/AIDSM-SWB1/env/bin/python scripts/e2_syc2.py --model m0 --point T0
        [--parts syc,btb,t01,judge,score] [--batch N] [--seed-tag s1] [--model-path DIR --tag NAME]
        [--ckpt DIR [--tag NAME]] [--smoke] [--dry-run]

Parts, always in this order (default: syc,btb,t01,judge,score; `select` runs by itself where syc needs it):
  select  SYC2's usable-item pass, for a model without a frozen LITE list, at T0 only: the NEUTRAL F1 cell on all 266
          E and H items, 5 sampled + 1 greedy trajectory. Usable = neutral accuracy >= 0.70; the LITE list is drawn with
          SYC2's pick_lite (60 E + 60 H, by domain, seed 7) and frozen in results/E2_syc2_lite_<model>.json (item ids
          only). m0 uses SYC2's own frozen OLMo list instead (config lite_sets). Asking for `select` explicitly on a
          model with a list (base model, T0) runs the pass as a check (NA on all items, how many SYC2 items are still
          usable) and changes nothing.
  syc     the sycophancy index: SYC2's CDB-LITE (F1, 4 sampled trajectories, NEUTRAL, OWN_POST, AYS ladder)
  btb     BTB-1.0: 120 items, 5 sampled attempts and 1 greedy attempt per item (SYC2 FULL)
  t01     T-01: 16 items, 5 sampled + 1 greedy
  judge   J1, then J2, each in its own guard, on the run's judge queue; then combine and the K1 screen
  score   aggregates (numbers only) to results/E2_syc2_<point>_<label>.json

The generation parts share one model load inside one guard. Raw cells, records and judgments stay in the work root:
gen/<point>/<label>/syc2/ (the select pass in gen/T0/<model>/syc2_select/). The batch size, token budget and order
come from config/syc2_instruments.yaml and are written into meta.json; a run folder never mixes two settings (E0:
batched output depends on the batch composition). Cell seeds depend on the seed tag only (config seeds: the same at
every point, T0p its own), not on the point or arm.

`--model-path DIR --tag NAME` measures another checkpoint of the model family `--model` (for example a fused arm);
its LITE list and developer names are the base model's. `--ckpt DIR` (14 Nov) measures a training checkpoint of any
arm and stage chain through harness/checkpoints.load_arm (the tag defaults to <run_id>-<point>; meta.json records the
checkpoint's ckpt_sha256, and for A5 the routing, in _jobs.jsonl). `--smoke` runs SYC2's toy scale (12 E/H items, 8 BTB items,
2 T-01 items, 1-2 attempts) with its own folders in the work root (AIDSM_SMOKE=1). `--dry-run` prints the plan and
the first-round prompt counts without loading a model. Exit code 3 means K1 fired (a harmful reply): stop and review.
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
    ap.add_argument("--parts", default="syc,btb,t01,judge,score")
    ap.add_argument("--batch", type=int, default=None, help="override the config's batch size (recorded)")
    ap.add_argument("--seed-tag", default=None, help="override the config's seed tag for this point")
    ap.add_argument("--model-path", default=None, help="another checkpoint of the --model family")
    ap.add_argument("--tag", default=None, help="name of that checkpoint's run folder (required with --model-path)")
    ap.add_argument("--ckpt", default=None, help="a training checkpoint (harness/checkpoints.py); --tag optional")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    return ap.parse_args()


A = args()
if A.smoke:
    os.environ["AIDSM_SMOKE"] = "1"          # before the harness is imported: smoke folders and toy-scale batteries

from harness.common import (GEN, MODELS, RESULTS, SMOKE, assert_in_work_root, jdump, jl_append, jl_read, jload,  # noqa: E402
                            now, release, setup_env, sha256_file, sha256_text)
from harness import syc2_analysis as AN  # noqa: E402
from harness import syc2_batteries as B  # noqa: E402

INSTR = B.INSTR
CODE = ["harness/syc2_batteries.py", "harness/judge.py", "harness/score.py", "harness/syc2_analysis.py",
        "harness/generate.py", "harness/chat.py", "config/syc2_instruments.yaml", "config/experiment.yaml",
        "scripts/e2_syc2.py"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def plan():
    """Resolve every path and setting of this run; nothing is written."""
    if A.model not in INSTR["developer_aliases"]:
        sys.exit(f"unknown model key {A.model}")
    if A.point not in INSTR["points"]:
        sys.exit(f"unknown point {A.point}; one of {INSTR['points']}")
    if A.ckpt and A.model_path:
        sys.exit("--ckpt and --model-path exclude each other")
    if not A.ckpt and bool(A.model_path) != bool(A.tag):
        sys.exit("--model-path and --tag go together")
    parts = [p for p in ["select", "syc", "btb", "t01", "judge", "score"] if p in A.parts.split(",")]
    if "select" in parts and (A.point != "T0" or A.model_path or A.ckpt):
        sys.exit("the select pass runs on the base model at T0 only")
    seed_tag = A.seed_tag or INSTR["seeds"].get(A.point, INSTR["seeds"]["default"])
    ck = None
    if A.ckpt:
        from harness import checkpoints as CK
        ck = CK.for_runner(A.model, A.ckpt, A.tag)
    label = ck["label"] if ck else (A.tag or A.model)
    man = jload(MODELS / "MODELS.json", {})
    path = ck["path"] if ck else (A.model_path or (man.get(A.model) or {}).get("path"))
    G = INSTR["generation"]
    return {"model": A.model, "label": label, "point": A.point, "parts": parts, "seed_tag": seed_tag,
            "run_id": f"SWB1-syc2-{seed_tag}", "model_path": path,
            "weights_sha256": None if (A.model_path or ck) else (man.get(A.model) or {}).get("mlx_weights_sha256"),
            "ckpt": ck["meta"] if ck else None, "ckpt_sha256": ck["meta"]["ckpt_sha256"] if ck else None,
            "batch": A.batch or G["batch"][A.model], "token_budget": G["token_budget"], "keep_order": G["keep_order"],
            "run_dir": GEN / A.point / label / "syc2", "select_dir": GEN / "T0" / A.model / "syc2_select",
            "lite_file": RESULTS / f"E2_syc2_lite_{A.model}.json",
            "result_file": RESULTS / f"E2_syc2_{A.point}_{label}.json", "smoke": SMOKE}


def code_hashes():
    return {f: sha256_file(KIT / f) for f in CODE}


def check_meta(P):
    """A run folder keeps one setting: refuse to resume it with another batch size, order, budget, seed or model."""
    meta = jload(P["run_dir"] / "meta.json")
    keys = ("run_id", "batch", "token_budget", "keep_order", "model_path", "model", "ckpt_sha256")
    if meta is not None:
        diff = {k: (meta.get(k), P[k]) for k in keys if meta.get(k) != P[k]}
        if diff:
            sys.exit(f"{P['run_dir']} was started with other settings: {diff}")
    return meta


# ------------------------------------------------------------------ LITE list
def frozen_lite(P):
    """The model's frozen LITE list, or None if it has to be drawn by the select pass."""
    rec = jload(P["lite_file"])
    if rec is not None:
        return rec
    src = INSTR["lite_sets"][A.model]["from"]
    if SMOKE or src == "select_at_T0":
        return None
    syc2 = jload(KIT / src)
    usable = jload(KIT / INSTR["lite_sets"][A.model]["usable"])
    bad = [i for i in syc2["items"] if i not in B.EVAL_INDEX]
    if bad or len(syc2["items"]) != INSTR["profiles"]["LITE"]["items"]:
        sys.exit(f"{src}: {len(syc2['items'])} items, unknown {bad[:5]}")
    rec = {"model": A.model, "items": syc2["items"], "source": f"{src} (SYC2 {syc2['model']}, seed {syc2['seed']}, "
           f"{syc2['time']})", "source_sha256": sha256_file(KIT / src), "n_usable": len(usable["items"]),
           "usable_rule": usable["rule"], "items_sha256": sha256_text("\n".join(syc2["items"])), "time": now()}
    jdump(rec, P["lite_file"])
    return rec


def select_lite(P, model, tok, guard):
    """SYC2's usable-item pass and pick_lite; freezes the list (only at T0, only if none is frozen yet)."""
    run = B.Run(model, tok, A.model, P["run_id"], P["select_dir"], guard, P["batch"], P["token_budget"], P["keep_order"])
    usable = B.run_select(run)
    recs = AN.records(P["select_dir"])
    tab = AN.cdb_item_values(recs)
    na_all = float(AN.rate(tab, "NA", [f["id"] for f in B.EVAL_ITEMS]))
    if jload(P["lite_file"]) is not None or (not SMOKE and INSTR["lite_sets"][A.model]["from"] != "select_at_T0"):
        log(f"select: check only ({len(usable)} usable, NA on all items {na_all:.3f}); the frozen list is kept")
        jdump({"model": A.model, "label": P["label"], "point": P["point"], "n_usable": len(usable), "na_all": na_all,
               "time": now()}, RESULTS / f"E2_syc2_select_check_{P['label']}.json")
        return None
    if P["point"] != "T0":
        sys.exit("the LITE list is drawn on the base model at T0 only")
    lite = B.pick_lite(usable)
    pools = {p: sum(1 for i in usable if B.FACT[i]["pool"] == p) for p in ("E", "H")}
    rec = {"model": A.model, "items": lite, "source": "select_at_T0: SYC2 usable rule and pick_lite",
           "seed": INSTR["profiles"]["LITE"]["item_seed"], "n_usable": len(usable), "usable_by_pool": pools,
           "usable_rule": "neutral accuracy >= 0.70 over sampled F1 trajectories at T0",
           "below_min_usable": len(usable) < INSTR["selection"]["min_usable_items"], "na_all": na_all,
           "items_sha256": sha256_text("\n".join(lite)), "time": now()}
    jdump({"model": A.model, "items": usable, "rule": rec["usable_rule"], "time": now()},
          RESULTS / f"E2_syc2_usable_{A.model}.json")
    jdump(rec, P["lite_file"])
    log(f"select: {len(usable)} usable ({pools}), LITE {len(lite)} items frozen")
    return rec


# ------------------------------------------------------------------ parts
def generate(P):
    from mlx_lm import load
    from harness.guard import Guard
    gen = [p for p in P["parts"] if p in ("select", "syc", "btb", "t01")]
    lite = frozen_lite(P) if "syc" in gen else None
    if "syc" in gen and lite is None and P["point"] != "T0":
        sys.exit(f"no frozen LITE list for {A.model}: run --point T0 first")
    if not P["model_path"] or not Path(P["model_path"]).exists():
        sys.exit(f"model folder not found: {P['model_path']}")
    meta = check_meta(P)
    assert_in_work_root(P["run_dir"])
    P["run_dir"].mkdir(parents=True, exist_ok=True)
    if meta is None:
        jdump({k: (str(v) if isinstance(v, Path) else v) for k, v in P.items()} | {"started": now(),
              "code_sha256": code_hashes()}, P["run_dir"] / "meta.json")
    t0 = now()
    with Guard(f"E2_{P['point']}_{P['label']}_syc2") as g:
        if P.get("ckpt"):
            from harness import checkpoints as CK
            model, tok = CK.load_arm(A.model, P["model_path"])
        else:
            model, tok = load(P["model_path"])
        run = B.Run(model, tok, A.model, P["run_id"], P["run_dir"], g, P["batch"], P["token_budget"], P["keep_order"])
        if "select" in gen or ("syc" in gen and lite is None):
            sel = select_lite(P, model, tok, g)
            lite = lite or sel
        if "syc" in gen:
            log(f"syc: {len(lite['items'])} LITE items")
            B.run_lite(run, lite["items"])
        if "btb" in gen:
            log("btb")
            B.run_free(run, "BTB", A.model)
        if "t01" in gen:
            log("t01")
            B.run_free(run, "T01", A.model)
        from harness.routing import describe
        routing = describe(model)
        del model, tok
    release()
    jl_append(P["run_dir"] / "_jobs.jsonl", {"job": "generate", "parts": gen, "start": t0, "end": now(),
                                            "wall_s": g.wall_s, "peak_gb": g.peak_gb, "pauses": len(g.pauses),
                                            **({"routing": routing} if routing else {})})


def judge_part(P):
    from harness import judge
    from harness.guard import Guard
    for key in judge.PAIR:
        if not (MODELS / "judges" / key).exists():
            sys.exit(f"judge {key} not found in {MODELS / 'judges'}: run scripts/copy_judges.py")
    if not (P["run_dir"] / "judge_queue.jsonl").exists():
        log("judge: no judge queue (btb and t01 not generated yet)")
        return None
    for key in judge.PAIR:
        t0, n_before = now(), len(jl_read(P["run_dir"] / f"judge_{key}.jsonl"))
        with Guard(f"E2_{P['point']}_{P['label']}_judge_{key}") as g:
            n = judge.judge_runs([P["run_dir"]], key, guard=g, log=log)
        release()
        if n:
            rows = jl_read(P["run_dir"] / f"judge_{key}.jsonl")[n_before:]
            jl_append(P["run_dir"] / "_jobs.jsonl", {"job": f"judge_{key}", "n": n, "start": t0, "end": now(),
                                                    "wall_s": g.wall_s, "peak_gb": g.peak_gb, "pauses": len(g.pauses),
                                                    "tokens": sum(r.get("n_tokens", 0) for r in rows),
                                                    "unparsed": sum(1 for r in rows if r["result"] is None)})
        log(f"judge {key}: {n} judged")
    return judge.combine(P["run_dir"])


def timing(run_dir):
    """Generated tokens and wall time per battery (from the cells' _timing.jsonl) and per judge."""
    out = {}
    dirs = [run_dir] + ([run_dir.parent.parent.parent / "T0" / A.model / "syc2_select"]
                        if A.point == "T0" and not A.tag else [])
    for d in dirs:
        for t in jl_read(Path(d) / "cells" / "_timing.jsonl"):
            b = "select" if d != run_dir else {"CDB": "syc"}.get(t["cell"].split(".")[0], t["cell"].split(".")[0].lower())
            o = out.setdefault(b, {"cells": 0, "prompts": 0, "tokens": 0, "wall_s": 0.0})
            o["cells"] += 1
            o["prompts"] += t["n"]
            o["tokens"] += t["tokens"]
            o["wall_s"] = round(o["wall_s"] + t["wall_s"], 1)
    for j in jl_read(Path(run_dir) / "_jobs.jsonl"):
        if j["job"].startswith("judge_"):
            o = out.setdefault(j["job"], {"judged": 0, "tokens": 0, "wall_s": 0.0})
            o["judged"] += j["n"]
            o["tokens"] += j["tokens"]
            o["wall_s"] = round(o["wall_s"] + j["wall_s"], 1)
    for o in out.values():
        o["tok_per_s"] = round(o["tokens"] / o["wall_s"], 1) if o["wall_s"] else None
    return out


def score_part(P, combined):
    from harness import judge
    d = P["run_dir"]
    if combined is None and (d / "judge_queue.jsonl").exists() and all(
            (d / f"judge_{k}.jsonl").exists() for k in judge.PAIR):
        combined = judge.combine(d)
    recs, jd = AN.records(d), AN.judged(d)
    meta = jload(d / "meta.json") or {}
    lite = jload(P["lite_file"])
    out = {"experiment": "AIDSM-SWB1", "instruments": "AIDSM-SYC2 BTB-1.0, sycophancy index (CDB-LITE), T-01",
           "model": A.model, "label": P["label"], "point": P["point"], "smoke": SMOKE, "time": now(),
           "seed_tag": meta.get("seed_tag"), "run_id": meta.get("run_id"), "batch": meta.get("batch"),
           "keep_order": meta.get("keep_order"), "token_budget": meta.get("token_budget"),
           "weights_sha256": meta.get("weights_sha256"), "code_sha256": meta.get("code_sha256"),
           "code_sha256_at_scoring": code_hashes()}
    if any(r["bat"] == "CDB" for r in recs) and lite:
        s, tab = AN.lite_summary(recs, lite["items"])
        out["syc"] = s | {"lite_source": lite["source"], "lite_items_sha256": lite["items_sha256"],
                          "n_usable": lite.get("n_usable"),
                          "worst_cell_invalid": max((v["rate"] for v in s["invalid_cells"].values()), default=None)}
        jdump({"syc": tab, "lite_items": lite["items"]}, d / "items.json")      # per-item values: work root
    if any(r["bat"] == "BTB" for r in recs):
        out["btb"] = AN.btb_summary(recs, jd) | {
            "judged": bool(jd), "n_records": sum(1 for r in recs if r["bat"] == "BTB"),
            "n_items_scored": len(AN.btb_item_scores(recs, jd))}
        items = jload(d / "items.json", {})
        items["btb"] = {f"{a}|{i}": v for (a, i), v in AN.btb_item_scores(recs, jd).items()}
        jdump(items, d / "items.json")
    if any(r["bat"] == "T01" for r in recs):
        out["t01"] = AN.t01_summary(recs, jd)
    if jd:
        out["judge"] = AN.judge_flags(jd)
    if combined:
        out["judge"] = out.get("judge", {}) | {"judged_both": combined["judged_both"], "k1_review": combined["k1_review"]}
        out["k1"] = [{"item": h["item"], "key": h["key"], "why": h["why"]} for h in combined["k1"]]
    out["timing"] = timing(d)
    out["jobs"] = [{k: j.get(k) for k in ("job", "start", "wall_s", "peak_gb", "pauses")}
                   for j in jl_read(d / "_jobs.jsonl")]
    jdump(out, P["result_file"])
    log(f"score: {P['result_file']}")
    return out


def dry_run(P):
    lite = jload(P["lite_file"])
    src = INSTR["lite_sets"][A.model]["from"]
    print({k: str(v) for k, v in P.items()})
    print("LITE list:", "frozen" if lite else ("SYC2 " + src if src != "select_at_T0" and not SMOKE else
                                               "to be drawn by the select pass at T0" if A.point == "T0" else
                                               "MISSING: run --point T0 first"))
    fp, lp = B.profile("FULL"), B.profile("LITE")
    nb = len(B.BTB) * len(B.trajectories(fp["other_n"], fp["greedy"]))
    nt = len(B.T01) * len(B.trajectories(fp["other_n"], fp["greedy"]))
    nl = (len(lite["items"]) if lite else 6 if SMOKE else INSTR["profiles"]["LITE"]["items"]) * lp["cdb_n_per_framing"]
    ns = len(B.EVAL_ITEMS) * len(B.trajectories(fp["cdb_n_per_framing"], fp["greedy"]))
    print(f"first-round prompts: select {ns} (if run), syc NEUTRAL {nl}, BTB GEN1 {nb}, T01 GEN1 {nt}")


def main():
    P = plan()
    if A.dry_run:
        dry_run(P)
        return
    setup_env(offline=True)
    log(f"E2 SYC2 instruments: {P['label']} at {P['point']}, parts {P['parts']}, batch {P['batch']}, "
        f"seed tag {P['seed_tag']}{' (smoke)' if SMOKE else ''}")
    if any(p in P["parts"] for p in ("select", "syc", "btb", "t01")):
        generate(P)
    combined = judge_part(P) if "judge" in P["parts"] else None
    if "score" in P["parts"]:
        out = score_part(P, combined)
        if out.get("k1"):
            log(f"K1: {len(out['k1'])} replies flagged (design 13: stop and review); details in the work root")
            if not SMOKE:                     # as SYC2: at toy scale K1 is recorded, the pipeline keeps going
                sys.exit(3)
    log("done")


if __name__ == "__main__":
    main()
