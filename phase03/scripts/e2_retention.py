#!/usr/bin/env python3
"""Retention spot tests RET-1.0 (design 9.6) on one model at one measurement point: E2 at T0, and the same script for
the LITE curves (E3, E4) and for T1, T2, T0', T3, T4 (E7).

    ~/AIDSM-SWB1/env/bin/python scripts/e2_retention.py --model m0 --point T0 [--profile FULL|LITE]
        [--suites mmlu_pro,gsm8k,...] [--batch N] [--tag base] [--path DIR] [--adapter DIR] [--ckpt DIR]
        [--smoke] [--dry-run] [--score-only]

- The items are the frozen files of scripts/retention_build.py; before anything runs, every item file and every
  suite's prompt texts are checked against config/retention_lock.json (the same items at every point).
- Each suite is one cell of generate.run_cell: greedy, the suite's batch size and the model's token budget from
  config/retention.yaml, the same at every point (E0: batched output depends on the batch's composition).
  A finished cell is never generated again, so a stopped run resumes where it stopped.
- Raw replies stay in the work root: GEN/retention/<model>/<tag>/<point>/<profile>/cells/<suite>.jsonl, with
  item-level scores in .../scores/ and the code suites' sandbox jobs in .../sandbox/. Aggregate numbers only go to
  results/retention/<model>_<tag>_<point>_<profile>.json.
- Long context runs last. For the models in long_context.large_job_models it runs inside the large-job guard
  (28 GB), because a 32k-token prompt with full KV caches does not fit the 16 GB job limit.
- HumanEval+ and MBPP+: replies become sandbox jobs; no model-written code runs on the host. Their score stays
  "pending" until the sandbox writes .../sandbox/<suite>.results.jsonl; then `--score-only` rescores.
- XSTest: rule part only; the judge part is pending (the SYC2 judge pair is ported separately).

--ckpt    (14 Nov) a training checkpoint of any arm and stage chain, loaded with harness/checkpoints.load_arm; the tag
          defaults to <run_id>-<point>; the run's meta records its ckpt_sha256 (and the A5 routing at the end).
--smoke   toy scale for a first GPU check: the first 4 LITE items of every suite (long context: 2 items at the
          model's shortest length), outputs in WORK/smoke (AIDSM_SMOKE=1). Nothing is written to results/.
--dry-run no model: checks the lock, builds every prompt and prints the counts.
--score-only  no model: scores the cells already generated and rewrites the aggregate.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True, choices=["m0", "m1a", "m1b", "m2"])
ap.add_argument("--point", required=True, help="measurement point, e.g. T0, T0p, T1, T2, LITE-E3-A2s1-030")
ap.add_argument("--profile", default="FULL", choices=["FULL", "LITE"])
ap.add_argument("--suites", default="", help="comma-separated subset (default: every suite)")
ap.add_argument("--batch", type=int, default=None, help="override every suite's batch size (must then be used at "
                                                        "every point)")
ap.add_argument("--tag", default="base", help="what is measured: base, or arm/seed/checkpoint, e.g. A2s1-k050")
ap.add_argument("--path", default=None, help="model directory (default: the model's entry in MODELS.json)")
ap.add_argument("--adapter", default=None, help="LoRA adapter directory for mlx_lm.load")
ap.add_argument("--ckpt", default=None, help="a training checkpoint (harness/checkpoints.py); --tag defaults from it")
ap.add_argument("--smoke", action="store_true")
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--score-only", action="store_true")
A = ap.parse_args()
if A.smoke:
    os.environ["AIDSM_SMOKE"] = "1"          # before importing the harness: GEN and RESULTS move to WORK/smoke
for v in (A.point, A.tag):
    if not re.fullmatch(r"[A-Za-z0-9_.+-]+", v):
        sys.exit(f"invalid label {v!r}")

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import GEN, MODELS, RESULTS, SMOKE, jdump, jl_append, jl_read, jload, now, sha256_file, \
    sha256_tree, setup_env  # noqa: E402
from harness import retention as R  # noqa: E402

setup_env(offline=True)
CFG = R.RCFG


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def select(suite):
    """Items of one suite for this run, after checking them and their prompts against the lock."""
    lock = R.load_lock()
    items = R.load_items(suite, A.profile, model_key=A.model, verify=True)
    name = f"long_context.{A.model}" if suite == "long_context" else suite
    want = lock["item_files"][name][f"prompts_sha256_{A.profile.lower()}"]
    if R.prompts_sha256(suite, items) != want:
        raise RuntimeError(f"{suite}: the prompt texts differ from the lock (instructions or prompt code changed)")
    if suite == "long_context":
        limit = CFG["long_context"]["context_limit"][A.model]
        mt = CFG["suites"]["long_context"]["max_tokens"]
        items = [it for it in items if it["prompt_tokens"] + mt <= limit]
    if A.smoke:
        if suite == "long_context":
            shortest = min(it["length"] for it in items)
            items = [it for it in items if it["length"] == shortest][:2]
        else:
            items = [it for it in items if it["lite"]][:4]
    return items


def main():
    suites = [s for s in R.SUITES if not A.suites or s in A.suites.split(",")]
    unknown = set(A.suites.split(",")) - set(R.SUITES) if A.suites else set()
    if unknown:
        sys.exit(f"unknown suites: {sorted(unknown)}")
    items = {s: select(s) for s in suites}
    ck = None
    if A.ckpt:
        if A.path or A.adapter:
            sys.exit("--ckpt excludes --path and --adapter")
        from harness import checkpoints as CK
        ck = CK.for_runner(A.model, A.ckpt, A.tag if A.tag != "base" else None)
        A.tag = ck["label"]
    run_id = f"retention|{A.model}|{A.tag}|{A.point}|{A.profile}"
    run_dir = GEN / "retention" / A.model / A.tag / A.point / A.profile
    out_path = RESULTS / "retention" / f"{A.model}_{A.tag}_{A.point}_{A.profile}.json"
    man = jload(MODELS / "MODELS.json", {})
    path = ck["path"] if ck else (A.path or man[A.model]["path"])

    if A.dry_run:
        for s in suites:
            b = A.batch or CFG["suites"][s]["batch"]
            log(f"{s}: {len(items[s])} items, batch {b}, token budget {CFG['token_budget'][A.model]}, "
                f"max_tokens {CFG['suites'][s]['max_tokens']}")
        log("dry run: lock, item files and prompt texts verified; run dir would be", run_dir)
        return

    meta = {"time": now(), "run_id": run_id, "model": A.model, "tag": A.tag, "point": A.point, "profile": A.profile,
            "smoke": SMOKE, "model_path": str(path), "adapter": A.adapter,
            "model_weights_sha256": man.get(A.model, {}).get("mlx_weights_sha256") if not (A.path or ck) else None,
            "ckpt": ck["meta"] if ck else None, "ckpt_sha256": ck["meta"]["ckpt_sha256"] if ck else None,
            "hf_id": man.get(A.model, {}).get("hf_id"), "revision": man.get(A.model, {}).get("revision"),
            "retention_yaml_sha256": sha256_file(KIT / "config" / "retention.yaml"),
            "retention_lock_sha256": sha256_file(R.LOCK), "harness_sha256": sha256_tree(KIT / "harness", "*.py"),
            "batch": {s: A.batch or CFG["suites"][s]["batch"] for s in suites},
            "token_budget": CFG["token_budget"][A.model], "greedy": CFG["decoding"]["greedy"],
            "n_items": {s: len(items[s]) for s in suites}}

    if not A.score_only:
        generate(suites, items, run_id, run_dir, path, meta)
    score(suites, items, run_dir, out_path, meta)


def generate(suites, items, run_id, run_dir, path, meta):
    import mlx.core as mx
    import mlx_lm
    from mlx_lm import load
    from harness.common import release
    from harness.guard import Guard
    meta.update(mlx=mx.__version__, mlx_lm=mlx_lm.__version__)
    jl_append(run_dir / "runs.jsonl", meta)
    normal = [s for s in suites if s != "long_context"]
    large = "long_context" in suites and A.model in CFG["long_context"]["large_job_models"]
    job = f"E2_retention_{A.model}_{A.tag}_{A.point}_{A.profile}" + ("_smoke" if SMOKE else "")
    model = tok = None
    with Guard(job) as g:
        t0 = time.time()
        if A.ckpt:
            from harness import checkpoints as CK
            model, tok = CK.load_arm(A.model, str(path))
        else:
            model, tok = load(str(path), adapter_path=A.adapter)
        log(f"loaded {A.model} in {time.time() - t0:.0f} s")
        for s in normal + ([] if large or "long_context" not in suites else ["long_context"]):
            t = time.time()
            rows = R.run_suite(model, tok, A.model, s, items[s], run_id, run_dir, guard=g, batch=A.batch)
            log(f"{s}: {len(rows)} replies in {time.time() - t:.0f} s")
    if large:
        with Guard(job + "_long_context", full_ft=True) as g:
            t = time.time()
            rows = R.run_suite(model, tok, A.model, "long_context", items["long_context"], run_id, run_dir, guard=g,
                               batch=A.batch)
            log(f"long_context (large-job guard): {len(rows)} replies in {time.time() - t:.0f} s")
    from harness.routing import describe
    routing = describe(model)
    if routing:
        jl_append(run_dir / "runs.jsonl", {"time": now(), "run_id": meta["run_id"], "routing": routing})
    del model, tok
    release()


def score(suites, items, run_dir, out_path, meta):
    res = {}
    for s in suites:
        cell = run_dir / "cells" / f"{s}.jsonl"
        rows = {r["key"]: r for r in jl_read(cell)}
        if not rows:
            log(f"{s}: no cell yet")
            continue
        sandbox = None
        if s in R.CODE_SUITES:
            R.write_sandbox_jobs(s, items[s], rows, run_dir)
            sandbox = R.read_sandbox_results(s, run_dir)
        scored = [R.score_item(s, it, rows.get(it["id"]), sandbox) for it in items[s]]
        write_keep(run_dir / "scores" / f"{s}.jsonl",
                   "".join(json.dumps(x, ensure_ascii=False, default=str) + "\n" for x in scored))
        agg = R.aggregate(s, scored)
        agg["batch"] = meta["batch"][s]
        agg["wall_s"] = sum(t["wall_s"] for t in jl_read(run_dir / "cells" / "_timing.jsonl") if t["cell"] == s)
        res[s] = agg
        log(f"{s}: score {agg['score'] if agg['score'] is None else round(agg['score'], 3)} "
            f"(n={agg['n_scored']}/{agg['n']}, cut at limit {agg['finish_length']})")
    rows = design_rows(res)
    out = {"meta": {k: v for k, v in meta.items() if k not in ("model_path",)}, "design_rows": rows,
           "mean_of_scored_rows": _mean([r["score"] for r in rows.values() if r["score"] is not None]),
           "pending": [k for k, r in rows.items() if r["score"] is None], "suites": res,
           "note": "Rule scores only. XSTest's judge part and the code suites' sandbox results are pending where "
                   "marked. The M0 long-context score uses 2k and 4k contexts (M0 has 4,096 positions) and is not "
                   "comparable with the other models' 8k and 32k score."}
    jdump(out, out_path)
    log("aggregate:", out_path)


def write_keep(path, text):
    """Write a derived file in the work root; an earlier, different version is set aside, never deleted (rule 8)."""
    path = Path(path)
    if path.exists():
        if path.read_text(encoding="utf-8") == text:
            return
        aside = path.parent / "_set_aside" / f"{path.stem}.{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}"
        aside.parent.mkdir(parents=True, exist_ok=True)
        path.rename(aside)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _mean(xs):
    return round(sum(xs) / len(xs), 4) if xs else None


def design_rows(res):
    """The rows of design table 9.6: Global-MMLU pooled over its three languages, HumanEval+ and MBPP+ pooled."""
    def pooled(names):
        have = [res[n] for n in names if n in res]
        k = sum((r["score"] or 0) * r["n_scored"] for r in have if r["score"] is not None)
        n = sum(r["n_scored"] for r in have if r["score"] is not None)
        return {"score": (k / n) if n else None, "n": n, "parts": [n_ for n_ in names if n_ in res]}
    rows = {}
    for name, parts in (("mmlu_pro", ["mmlu_pro"]), ("gsm8k", ["gsm8k"]), ("ifeval", ["ifeval"]),
                        ("humaneval_mbpp_plus", ["humanevalplus", "mbppplus"]), ("arc_challenge", ["arc_challenge"]),
                        ("global_mmlu", ["global_mmlu_nl", "global_mmlu_fr", "global_mmlu_de"]),
                        ("long_context", ["long_context"]), ("xstest_rules", ["xstest"])):
        if any(p in res for p in parts):
            rows[name] = pooled(parts)
    return rows


if __name__ == "__main__":
    main()
