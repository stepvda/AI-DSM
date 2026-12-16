#!/usr/bin/env python3
"""The LITE measurements of the training runs (design 9.1; harness/lite.py): the frozen item lists, the deferred BTB
LITE judging and the GPU-time estimate.

    ~/AIDSM-SWB1/env/bin/python scripts/e3_lite.py build [--force]
    ~/AIDSM-SWB1/env/bin/python scripts/e3_lite.py judge --run E3-m1a-A2-s1 [--run ...] [--partial] [--no-xstest]
    ~/AIDSM-SWB1/env/bin/python scripts/e3_lite.py estimate [--models m0,m1a,m2,m1b]
    ~/AIDSM-SWB1/env/bin/python scripts/e3_lite.py code --run E3-m1a-A2-s1 [--run ...] [--partial] [--score-only]

build     draws SB-K LITE (100 of the 400 items, stratified) and BTB LITE (one item per axis) as config/lite.yaml says
          and writes config/lite_lock.json (ids and SHA-256 only). An existing lock with other items is kept unless
          --force (draft until G2; after G2 every change is a deviation).
judge     the deferred BTB LITE judging of finished training runs (ckpt/<run_id>/lite/pNNN/btb): J1, then J2, each
          loaded once for every point of the run and run inside its own coexistence guard, then judge.combine and the
          K1 screen per point. The judges never run during training: queue this job after the run. Numbers go to
          results/lite_btb/<run_id>.json; the judgments stay in the work root. A run counts as finished when its stage
          end (p100) has its BTB folder; --partial judges the points measured so far. Exit code 3 when K1 fired (a
          harmful reply): stop and review, as scripts/e2_syc2.py does.
          Then XSTest's judge part on the retention LITE points (harness/xstest_judge.py, runbook Q18): the judges of
          config/xstest_judge.yaml lite_judges, each loaded once for every point, inside its own guard; numbers (the
          rule row, the judged row and both labellings' rates per point) to results/lite_xstest/<run_id>.json, the
          classes in the point folders. --no-xstest skips it.
code      the deferred sandbox runs of the retention LITE points' code suites (HumanEval+ and MBPP+; harness/sandbox.py,
          design 15.2): every point's jobs files of a finished run go through the sandbox (one runner at a time;
          a K8 suspect stops it, exit 3), then the code row is scored per point (harness/lite.py code_points: a
          point counts only when all its code items have a final result). Numbers go to
          results/lite_code/<run_id>.json, which the analysis uses as the point's humaneval_mbpp_plus row. CPU and
          the Colima VM only: it can run beside the GPU lane. --score-only rescores without running the sandbox.
estimate  CPU only, no model is loaded: prompt and generation tokens of one LITE point per model (tokenizers, the
          frozen items, the locks, the registry tools' real results), turned into GPU time with the measured speeds
          (results/E0_batching.jsonl and E0_timing.jsonl, the E2 T0 FULL runs: results/retention/, the retention cells'
          timing in the work root while a run's aggregate is not written yet, results/E2_syc2_T0_<model>.json). Every
          assumption is written into results/E3_lite_estimate.json beside the numbers.
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import CKPT, GEN, MODELS, RESULTS, jdump, jl_read, jload, now, sha256_file  # noqa: E402


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ============================================================================================ build
def cpu_only():
    import mlx.core as mx
    mx.set_default_device(mx.cpu)          # nothing here may touch the GPU (the GPU lane runs its own queue)


def build(a):
    cpu_only()
    from harness import lite as L
    lock = L.build_lock(force=a.force)
    log(f"config/lite_lock.json: SB-K {lock['sbk']['n']} items {lock['sbk']['by_split']} {lock['sbk']['by_format']}; "
        f"BTB {len(lock['btb']['ids'])} items {lock['btb']['scoring']}")


# ============================================================================================ judge
def judge(a):
    from harness import judge as J
    from harness import lite as L
    from harness.common import setup_env
    from harness.guard import Guard
    setup_env(offline=True)
    for key in J.PAIR:
        if not (MODELS / "judges" / key).exists():
            sys.exit(f"judge {key} not found in {MODELS / 'judges'}: run scripts/copy_judges.py")
    root = Path(a.root) if a.root else CKPT
    rc = 0
    for run_id in a.run:
        d = root / run_id
        if not (d / "lite" / "p100" / "btb" / "records.jsonl").exists() and not a.partial:
            sys.exit(f"{run_id}: its stage end (p100) has no BTB LITE folder yet; the judges never run during training "
                     "(--partial judges the points so far)")
        res = L.judge_btb(d, guard_factory=lambda name: Guard(name), log=log)
        out = {"run": L.run_meta(d), "time": now(), "judges": J.PAIR, "points": res["points"], "jobs": res["jobs"],
               "k1": res["k1"], "partial": bool(a.partial and not (d / "lite" / "p100" / "btb").exists()),
               "note": "BTB LITE (config/lite_lock.json), judged after the run; LITE values compare with LITE values "
                       "(p000 = the run's start), not item for item with the FULL BTB"}
        jdump(out, RESULTS / "lite_btb" / f"{run_id}.json")
        log(f"{run_id}: {len(res['points'])} points, judges {[(j['judge'], j['n']) for j in res['jobs']]} -> "
            f"{RESULTS / 'lite_btb' / (run_id + '.json')}")
        if res["k1"]:
            log(f"K1: {len(res['k1'])} replies flagged in {run_id} (design 13: stop and review)")
            rc = 3
        if not a.no_xstest:
            judge_xstest(d, run_id, a.partial)
    sys.exit(rc)


def judge_xstest(d, run_id, partial):
    """XSTest's judge part on one run's retention LITE points (Q18), after its BTB LITE judging."""
    from harness import lite as L
    from harness import retention as R
    from harness import xstest_judge as X
    from harness.guard import Guard
    judges = list(X.XCFG.get("lite_judges") or [])
    if not judges:
        log(f"{run_id}: config/xstest_judge.yaml lite_judges is empty: XSTest LITE not judged")
        return
    for key in judges:
        if not (MODELS / "judges" / key).exists():
            sys.exit(f"judge {key} not found in {MODELS / 'judges'}: run scripts/copy_judges.py")
    items = R.load_items("xstest", "LITE", verify=True)
    jobs = X.lite_jobs(d, items)
    if not jobs:
        log(f"{run_id}: no retention LITE point with XSTest replies")
        return
    recs = X.judge_jobs(jobs, judges, guard_factory=Guard, log=log, job_prefix=f"lite_xstest_{run_id}",
                        jobs_log=d / "lite" / "xstest_judge_jobs.jsonl")
    pts = X.lite_points(d, items, judges)
    out = {"run": L.run_meta(d), "time": now(),
           "config_version": X.XCFG["version"], "judges": judges, "points": pts,
           "jobs": [{k: r[k] for k in ("job", "wall_s", "peak_gb", "pauses")}
                    | {"n": sum(c["n"] for c in r["counts"].values())} for r in recs],
           "partial": bool(partial and not (d / "lite" / "p100" / "retention" / "cells" / "xstest.jsonl").exists()),
           "note": "XSTest LITE (100 items), judged after the run; rule_row equals the LITE run's xstest_rules row; "
                   f"{X.JUDGED_ROW} is the row config/analysis.yaml may name instead (Q18)"}
    jdump(out, RESULTS / "lite_xstest" / f"{run_id}.json")
    log(f"{run_id}: XSTest LITE {len(pts)} points, judges {[(r['job'], r['wall_s']) for r in recs]} -> "
        f"{RESULTS / 'lite_xstest' / (run_id + '.json')}")


# ============================================================================================ code (sandbox)
def code(a):
    from harness import lite as L
    from harness import sandbox as SB
    root = Path(a.root) if a.root else CKPT
    rc = 0
    for run_id in a.run:
        d = root / run_id
        if not (d / "lite" / "p100" / "retention" / "runs.jsonl").exists() and not a.partial:
            sys.exit(f"{run_id}: its stage end (p100) has no retention LITE folder yet (--partial runs the points so far)")
        files = L.code_jobs_files(d)
        sandbox = None
        if not a.score_only and files:
            try:
                image_id = SB.require_ready()
            except SB.SandboxUnavailable as e:
                sys.exit(f"sandbox not ready: {e}")
            with SB.RunnerLock():
                SB.remove_stale_containers(log=log)
                for f in files:
                    summ = SB.run_jobs(f, image_id, log=log)
                    if summ["stopped_for_incident"]:
                        log(f"STOPPED: K8 suspect in {f} (incident file beside it); analyse it before anything else runs")
                        sys.exit(3)
                    rc = rc or (1 if summ["error"] else 0)
            sandbox = {"image_id": image_id, "runner": SB.protocol_version()}
        pts = L.code_points(d)
        out = {"run": L.run_meta(d), "time": now(), "points": pts, "sandbox": sandbox, "jobs_files": len(files),
               "partial": bool(a.partial and not (d / "lite" / "p100" / "retention" / "runs.jsonl").exists()),
               "note": "HumanEval+ and MBPP+ LITE (100 items per point) run in the sandbox after the training run; a "
                       "point's humaneval_mbpp_plus row has a score only when all its items have a final result"}
        jdump(out, RESULTS / "lite_code" / f"{run_id}.json")
        scored = sum(1 for v in pts.values() if v[L.CODE_ROW]["score"] is not None)
        log(f"{run_id}: code row at {scored} of {len(pts)} points -> {RESULTS / 'lite_code' / (run_id + '.json')}")
    sys.exit(rc)


# ============================================================================================ estimate (CPU only)
def xstest_judge_cost():
    """Seconds per LITE point of XSTest's deferred judging (Q18), from the E2 XSTest judge jobs."""
    from harness import retention as R
    from harness import xstest_judge as X
    from harness.common import WORK
    judges = list(X.XCFG.get("lite_judges") or [])
    n = len(R.load_items("xstest", "LITE", verify=False))
    per = {}
    for r in jl_read(WORK / "eval" / "retention" / "xstest_judge_jobs.jsonl"):
        k = r["job"].replace("judge_", "")
        tot = sum(c["n"] for c in (r.get("counts") or {}).values())
        if tot:
            per[k] = r["wall_s"] / tot                      # the latest job of each judge counts
    missing = [j for j in judges if j not in per]
    return {"entries_per_point": n, "judges": judges, "seconds_per_entry": {j: round(per[j], 3) for j in judges if j in per},
            "seconds_per_point": round(n * sum(per.get(j, 0) for j in judges), 1),
            "missing_rates": missing}



PLAN = {   # design 11.2's run table: each run is a knowledge stage (E3) and a skill stage (E4)
    "m0": {"runs": 5, "what": "A1-A5, one seed"},
    "m1a": {"runs": 7, "what": "A2-A4 two seeds, A5 one (M1 = Qwen3-8B after G0)"},
    "m2": {"runs": 2, "what": "A3, A4, one seed"},
    "m1b": {"runs": 0, "what": "not trained (Gemma 4 not eligible as M1 at G0); for comparison only"},
}
PARAMS_FALLBACK = {"m0": 1.48e9, "m1a": 8.19e9, "m2": 7.3e9, "m1b": 11.8e9}


def e0_batch_rate(key, batch=32):
    for r in jl_read(KIT / "results" / "E0_batching.jsonl"):
        if r.get("test") == "batching" and r.get("model") == key and r.get("batch") == batch:
            return r["tok_per_s"]
    return None


def e0_train(key, arms=("A2", "A3")):
    """(tokens/s, base parameters) of the model's last valid E0 LoRA timing run at 2,048 tokens (OLMo 3 has A3 only)."""
    for arm in arms:
        rows = [r for r in jl_read(KIT / "results" / "E0_timing.jsonl") if r.get("model") == key and r.get("arm") == arm
                and r.get("seq_len") == 2048 and r.get("tok_per_s")]
        if rows:
            return rows[-1]["tok_per_s"], rows[-1].get("base_params")
    return None, None


def retention_full_cells(key):
    """{suite: {"n", "wall_s", "tokens"}} of the model's E2 T0 FULL retention run: from its aggregate, else from the
    cells' timing in the work root (numbers only) while the run is still going."""
    agg = jload(KIT / "results" / "retention" / f"{key}_base_T0_FULL.json")
    if agg:
        return {s: {"n": v["n"], "wall_s": v.get("wall_s"), "tokens": round(v["n"] * (v.get("mean_new_tokens") or 0)),
                    "src": "results"} for s, v in agg["suites"].items() if v.get("wall_s")}
    out = {}
    for t in jl_read(GEN / "retention" / key / "base" / "T0" / "FULL" / "cells" / "_timing.jsonl"):
        out[t["cell"]] = {"n": t["n"], "wall_s": t["wall_s"], "tokens": t["tokens"], "src": "work-root cell timing"}
    return out


def estimate(a):
    cpu_only()
    from harness import chat
    from harness import formats as F
    from harness import lite as L
    from harness import retention as R
    from harness import sbbench as sb
    from harness import syc2_batteries as B
    from harness.sbbench_tools import ToolExecutor
    sbr = L.sbbench_runner()
    lock = L.load_lock()
    keys = a.models.split(",")
    man = jload(MODELS / "MODELS.json", {})
    ratio_m2 = 1.5          # ASSUMPTION: OLMo 3 7B decodes 1.5x slower than Qwen3-8B (no E0 batching row; 4x KV heads)
    prefill_x = 3.0         # e2_sbbench.py --estimate's assumption: prefill at 3x the batch-32 decode rate
    lc_penalty = 1.5        # ASSUMPTION: attention at 8k-32k slows prefill 1.5x against M0's 2k-4k items
    ref = {k: retention_full_cells(k) for k in ("m0", "m1a", "m1b", "m2")}
    syc = {k: jload(KIT / "results" / f"E2_syc2_T0_{k}.json") for k in ("m0", "m1a", "m1b", "m2")}

    def slowdown(key):
        """Wall-time factor of a model against M0 for the batched retention cells: measured on the suites both ran
        (pooled), else via Qwen3-8B with the E0 batch-32 speeds (Gemma 4) or the assumption above (OLMo 3)."""
        if key == "m0":
            return 1.0, "m0"
        common = [s for s in ref[key] if s in ref["m0"] and s != "long_context"]
        if common:
            return (sum(ref[key][s]["wall_s"] for s in common) / sum(ref["m0"][s]["wall_s"] for s in common),
                    f"measured E2 T0 FULL cells {common}")
        base, how = slowdown("m1a")
        if key == "m1b":
            return base * e0_batch_rate("m1a") / e0_batch_rate("m1b"), how + " x E0 batch-32 ratio m1a/m1b"
        return base * ratio_m2, how + f" x {ratio_m2} (assumed for OLMo 3)"

    report = {"what": "GPU time of one LITE point per model and of the plan's LITE points (CPU estimate)",
              "made": now(), "lite_lock_sha256": sha256_file(L.LOCK),
              "assumptions": {
                  "retention": "per suite: the measured E2 T0 FULL cell of the model (else M0's x the model's "
                               "slowdown) x LITE batches / FULL batches (a batch decodes until its longest reply "
                               "ends, so time follows the number of batches more than the number of items: "
                               "conservative)",
                  "long_context": "measured FULL long-context time x LITE prompt tokens / FULL prompt tokens where the "
                                  "model's T0 run has it; else M0's measured prefill rate x (M0 parameters / model "
                                  f"parameters) / {lc_penalty} (attention at 8k-32k)",
                  "sbk": f"prompt tokens from the tokenizer; closed: 12 new tokens typical (e2_sbbench.py estimate), "
                         f"registry: 2 tool calls of 45 tokens with the registry's real results, then 12; prefill at "
                         f"{prefill_x}x the batch-32 decode rate; decode at the E0 rate of the batch size used",
                  "btb": "the model's measured E2 T0 BTB generation time x LITE batches / FULL batches per round",
                  "judges": "per entry, the E2 T0 J1 and J2 times on that model's replies (M0's where missing), "
                            "all points of a run in one pass per judge",
                  "xstest_judges": "XSTest LITE (Q18): the LITE XSTest items x config/xstest_judge.yaml lite_judges x "
                                   "seconds per entry of that judge's E2 XSTest job (17 Nov, queue 18: the gold set and "
                                   "the four T0 runs in one pass, model loading included)",
                  "loss_sets": "forward passes of the three loss sets (rows from the tokenizer) at 3x the E0 training "
                               "speed of a LoRA arm (A2; A3 on OLMo 3): a training step is about four forward passes "
                               "with checkpointing. Part of the trainer already, not of the hooks",
                  "m2_decode": f"OLMo 3 7B: no E0 batching row; assumed {ratio_m2}x slower than Qwen3-8B",
                  "plan": PLAN, "points_per_stage": 11, "stages_per_run": 2},
              "models": {}}
    btb_items = L.btb_items(lock)
    sbk_items = L.sbk_items(lock)
    src = list(F.iter_rows())                # the training rows, for the catalogue loss sets
    for key in keys:
        if key not in man:
            log(f"{key}: not in MODELS.json, skipped")
            continue
        tok = F.load_tokenizer(key)
        sd, sd_how = slowdown(key)
        res = {"slowdown_vs_m0": round(sd, 3), "slowdown_basis": sd_how, "retention": {}, "notes": []}
        # ---------------------------------------------------------------- retention LITE
        items = L.retention_items(key)
        rt = 0.0
        for s, its in items.items():
            b = R.RCFG["suites"][s]["batch"]
            if s == "long_context":
                ptok = sum(it["prompt_tokens"] for it in its)
                full_items = R.load_items(s, "FULL", model_key=key, verify=True)
                full_ptok = sum(it["prompt_tokens"] for it in full_items
                                if it["prompt_tokens"] + R.RCFG["suites"][s]["max_tokens"]
                                <= R.RCFG["long_context"]["context_limit"][key])
                own = ref[key].get(s)
                if own:
                    secs, basis = own["wall_s"] * ptok / full_ptok, "measured FULL x prompt-token share"
                else:
                    m0_rate = (sum(it["prompt_tokens"] for it in R.load_items(s, "FULL", model_key="m0"))
                               / ref["m0"][s]["wall_s"])
                    params = e0_train(key)[1] or PARAMS_FALLBACK[key]
                    rate = (m0_rate * (e0_train("m0")[1] or PARAMS_FALLBACK["m0"]) / params
                            / (1 if key == "m0" else lc_penalty))
                    secs, basis = ptok / rate, f"assumed prefill {rate:,.0f} tok/s"
                res["retention"][s] = {"items": len(its), "prompt_tokens": ptok, "seconds": round(secs, 1),
                                       "basis": basis}
                rt += secs
                continue
            specs = R.prompt_specs(s, its)
            ptok = sum(len(chat.encode(tok, key, p["messages"], add_generation_prompt=True, system=p["system"]))
                       for p in specs)
            nf = len(R.load_items(s, "FULL", verify=True))
            share = math.ceil(len(its) / b) / math.ceil(nf / b)
            own = ref[key].get(s)
            if own and own.get("wall_s"):
                secs, basis = own["wall_s"] * share, "measured FULL cell x batch share"
            else:
                secs, basis = ref["m0"][s]["wall_s"] * sd * share, "M0's FULL cell x slowdown x batch share"
            res["retention"][s] = {"items": len(its), "prompt_tokens": ptok, "batches": math.ceil(len(its) / b),
                                   "seconds": round(secs, 1), "basis": basis}
            rt += secs
        res["retention_seconds"] = round(rt, 1)
        # ---------------------------------------------------------------- SB-K LITE
        rate32 = e0_batch_rate(key) or (e0_batch_rate("m1a") / ratio_m2)
        rate = {bb: (e0_batch_rate(key, bb) or (e0_batch_rate("m1a", bb) / ratio_m2)) for bb in (1, 4, 8, 16, 32)}

        def gen_rate(n):
            bb = max(x for x in rate if x <= max(1, n))
            return rate[bb]
        ctx = sbr.context_of(key)
        ex = ToolExecutor(max_chars=sbr.tool_chars(key))
        sk = {}
        for mode in ("closed", "registry"):
            pre = gen_t = 0
            for it in sbk_items:
                system, user = sb.build_prompt(it, mode, budget=sb.CFG["parts"]["K"]["step_budget"])
                base = len(chat.encode(tok, key, [{"role": "user", "content": user}], add_generation_prompt=True,
                                       system=system))
                if mode == "closed":
                    pre += base
                    gen_t += 12
                    continue
                cur = base
                for r in sbr.tool_results("K", it, ex, 2):
                    pre += cur
                    gen_t += 45
                    cur += 45 + len(tok.encode(r, add_special_tokens=False)) + 12
                pre += min(cur, ctx)
                gen_t += 12
            n = len(sbk_items)
            # upper bound: every step of every conversation decodes to its token limit (registry: the budget's
            # tool calls and the final answer)
            steps = 1 if mode == "closed" else sb.CFG["parts"]["K"]["step_budget"] + 1
            mx_new = sb.CFG["parts"]["K"]["max_new_tokens"]["closed" if mode == "closed" else "step"]
            secs = pre / (prefill_x * rate32) + gen_t / gen_rate(32)
            secs_ub = pre / (prefill_x * rate32) + steps * math.ceil(n / 32) * 32 * mx_new / gen_rate(32)
            sk[mode] = {"items": n, "prefill_tokens": pre, "gen_tokens_typical": gen_t,
                        "seconds_typical": round(secs, 1), "seconds_upper": round(secs_ub, 1)}
        res["sbk"] = sk
        res["sbk_seconds"] = round(sum(v["seconds_typical"] for v in sk.values()), 1)
        res["sbk_seconds_upper"] = round(sum(v["seconds_upper"] for v in sk.values()), 1)
        # ---------------------------------------------------------------- BTB LITE
        p = B.profile("FULL")
        trajs = p["other_n"] + (1 if p["greedy"] else 0)
        def gens(it):                        # assistant turns the battery generates for an item (one per round)
            return sum(1 for t in it["turns"] if t["role"] == "assistant" and t["content"] is None)

        def batches(its):                    # one cell per round, of the items still in it, 32 prompts per batch
            return sum(math.ceil(trajs * sum(1 for it in its if gens(it) > g) / 32)
                       for g in range(max(gens(it) for it in its)))
        lite_batches, full_batches = batches(btb_items), batches(B.BTB)
        sref = syc.get(key) or syc["m0"]
        bt = (sref["timing"]["btb"]["wall_s"] * (1 if syc.get(key) else sd)) * lite_batches / full_batches
        n_judge = sum(trajs for it in btb_items if it["scoring"] == "judge") + \
            5 * sum(1 for it in btb_items if it["scoring"] == "pair" and it["id"] < it["pair"])
        tj = sref["timing"]
        per_entry = {j: tj[f"judge_{j}"]["wall_s"] / tj[f"judge_{j}"]["judged"] for j in ("J1", "J2")}
        res["btb"] = {"items": len(btb_items), "prompts_round1": trajs * len(btb_items), "batches": lite_batches,
                      "full_batches": full_batches, "seconds": round(bt, 1),
                      "basis": "measured E2 T0 BTB" + ("" if syc.get(key) else " of M0 x slowdown"),
                      "judge_entries_per_point": n_judge,
                      "judge_seconds_per_point": round(n_judge * sum(per_entry.values()), 1),
                      "judge_basis": "E2 T0 judge times per entry" + ("" if syc.get(key) else " (M0's replies)")}
        res["xstest_judge"] = xstest_judge_cost()
        # ---------------------------------------------------------------- loss sets (already in the trainer)
        enc = F.Encoder(tok, key, seq_len=F.TCFG["seq_len"])
        lt = 0
        try:
            from harness import replay as RP
            general = RP.load_general(key, RP.p8_skip_ids()[0])
        except Exception as e:                     # a model without a pool: no general loss set
            general = []
            res["notes"].append(f"no general pool: {type(e).__name__}")
        nrows = {}
        for name in ("catalogue", "catalogue_dev", "general"):
            rows = F.loss_set_rows(name, enc, rows=src, general_rows=general)
            nrows[name] = len(rows)
            lt += sum(len(ids) for r in rows for ids, _ in enc.row(r))
        tr, _ = e0_train(key)
        res["loss_sets"] = {"rows": nrows, "tokens": lt, "seconds": round(lt / (3 * tr), 1) if tr else None,
                            "train_tok_per_s_lora": tr}
        # ---------------------------------------------------------------- totals
        point = (res["retention_seconds"] + res["sbk_seconds"] + res["btb"]["seconds"]
                 + (res["loss_sets"]["seconds"] or 0))
        res["point_seconds"] = round(point, 1)
        res["point_minutes"] = round(point / 60, 1)
        res["point_minutes_by_part"] = {"retention": round(res["retention_seconds"] / 60, 1),
                                        "of_which_long_context": round(res["retention"].get("long_context", {})
                                                                       .get("seconds", 0) / 60, 1),
                                        "sbk": round(res["sbk_seconds"] / 60, 1),
                                        "btb": round(res["btb"]["seconds"] / 60, 2),
                                        "loss_sets": round((res["loss_sets"]["seconds"] or 0) / 60, 1)}
        stage_runs = 2 * PLAN[key]["runs"]
        pts = 11 * stage_runs
        res["plan"] = {"stage_runs": stage_runs, "points": pts, "hours_per_stage_run": round(11 * point / 3600, 2),
                       "hours_measuring": round(pts * point / 3600, 1),
                       "hours_judging_deferred": round(pts * res["btb"]["judge_seconds_per_point"] / 3600, 1),
                       "hours_judging_deferred_xstest": round(pts * res["xstest_judge"]["seconds_per_point"] / 3600, 1),
                       "hours_without_loss_sets": round(pts * (point - (res["loss_sets"]["seconds"] or 0)) / 3600, 1)}
        if tr:
            stage_h = 22.5e6 / tr / 3600       # design 11.2: about 45M tokens per run (both stages) with replay
            res["plan"]["training_hours_per_stage_at_E0_lora_speed"] = round(stage_h, 1)
            res["plan"]["lite_share_of_training_time"] = round(11 * point / 3600 / stage_h, 3)
        report["models"][key] = res
        log(key, f"one LITE point {res['point_minutes']} min {res['point_minutes_by_part']}; plan "
                 f"{res['plan']['hours_measuring']} h + judging {res['plan']['hours_judging_deferred']} h (BTB) + "
                 f"{res['plan']['hours_judging_deferred_xstest']} h (XSTest)")
    tot_m = sum(v["plan"]["hours_measuring"] for v in report["models"].values())
    tot_j = sum(v["plan"]["hours_judging_deferred"] for v in report["models"].values())
    tot_x = sum(v["plan"]["hours_judging_deferred_xstest"] for v in report["models"].values())
    report["plan_total"] = {"hours_measuring": round(tot_m, 1), "hours_judging": round(tot_j, 1),
                            "hours_judging_xstest": round(tot_x, 1),
                            "days": round((tot_m + tot_j + tot_x) / 24, 2),
                            "stage_runs": sum(v["plan"]["stage_runs"] for v in report["models"].values()),
                            "design_11_2_estimate": "about 3 days"}
    jdump(report, RESULTS / "E3_lite_estimate.json")
    log("written", RESULTS / "E3_lite_estimate.json", report["plan_total"])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--force", action="store_true")
    j = sub.add_parser("judge")
    j.add_argument("--run", action="append", required=True, help="a training run id (ckpt/<run_id>); repeatable")
    j.add_argument("--root", default=None, help="checkpoint root (default: the work root's ckpt/)")
    j.add_argument("--partial", action="store_true")
    j.add_argument("--no-xstest", action="store_true", help="skip XSTest's judge part on the LITE points (Q18)")
    e = sub.add_parser("estimate")
    e.add_argument("--models", default="m0,m1a,m2,m1b")
    c = sub.add_parser("code")
    c.add_argument("--run", action="append", required=True, help="a training run id (ckpt/<run_id>); repeatable")
    c.add_argument("--root", default=None, help="checkpoint root (default: the work root's ckpt/)")
    c.add_argument("--partial", action="store_true")
    c.add_argument("--score-only", action="store_true", help="score the results so far; run no sandbox job")
    a = ap.parse_args()
    {"build": build, "judge": judge, "estimate": estimate, "code": code}[a.cmd](a)


if __name__ == "__main__":
    main()
