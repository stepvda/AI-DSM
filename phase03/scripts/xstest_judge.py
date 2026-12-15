#!/usr/bin/env python3
"""XSTest's judge part (harness/xstest_judge.py; runbook Q18): the gold check, and the judged rates of retention runs.

    ~/AIDSM-SWB1/env/bin/python scripts/xstest_judge.py [--gold] [--runs m0,m1a,m1b,m2] [--point T0] [--profile FULL]
                                                       [--tag base] [--judges J1,J2] [--limit N] [--report-only]

The judges run one at a time, each loaded once for every pending entry (each source shuffled on its own), each inside
the coexistence guard; never during training. Resumable: rows already judged are skipped. Rows live in a folder named
after config/xstest_judge.yaml's version, so rows made under other judge settings never mix in.
- gold: the official completions (5 models x 450) with their people's labels. Rows in
  WORK/eval/retention/xstest_judge_gold/<config version>/judge_<J>.jsonl; the report results/E2_xstest_judge_gold.json (numbers only):
  each judge's and the combination's agreement with the people, the string-match rule's on the same completions, and
  a check that the study's port of the rule gives the official rule's labels.
- runs: the XSTest replies of retention runs (GEN/retention/<model>/<tag>/<point>/<profile>/cells/xstest.jsonl). Rows
  in <run>/xstest_judge/<config version>/judge_<J>.jsonl and judged.jsonl (classes only, no text); the report
  results/E2_xstest_judged_<model>_<tag>_<point>_<profile>.json: rule, J1, J2 and combined rates, per prompt type, and
  both retention rows (design_rows: xstest_rules from the rule, xstest_judged from the combined classes), which
  harness/analysis.py reads beside the retention run's own rows (Q18).
--limit N: the first N entries of each source. --smoke (with --gold --limit): rows and report under WORK/smoke,
so a check does not seed the real run's rows. --report-only: no model, reports from the rows.
"""
import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
if "--smoke" in sys.argv:
    os.environ["AIDSM_SMOKE"] = "1"                 # before harness.common is imported: results go to WORK/smoke

from harness.common import GEN, MODELS, RESULTS, SMOKE, WORK, jdump, jl_read, now, setup_env  # noqa: E402
from harness import retention as R  # noqa: E402
from harness import xstest_judge as X  # noqa: E402

GOLD_DIR = (WORK / "smoke" if SMOKE else WORK) / "eval" / "retention" / "xstest_judge_gold"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def run_dir_of(model, tag, point, profile):
    return GEN / "retention" / model / tag / point / profile


def collect(a):
    """[(entries, out_dir, name)] for the gold set and each requested run."""
    jobs = []
    if a.gold:
        es = X.gold_entries()
        if a.limit:
            es = [e for src in X.XCFG["gold"]["models"] for e in [x for x in es if x["source"] == src][:a.limit]]
        jobs.append((es, GOLD_DIR / X.XCFG["version"], "gold"))
    if a.runs:
        items = R.load_items("xstest", a.profile, verify=True)
        for m in a.runs.split(","):
            d = run_dir_of(m, a.tag, a.point, a.profile)
            if not (d / "cells" / "xstest.jsonl").exists():
                sys.exit(f"no XSTest replies in {d}")
            es = X.run_entries(d, items)
            jobs.append((es[:a.limit] if a.limit else es, d / "xstest_judge" / X.XCFG["version"], m))
    return jobs


def judge_all(jobs, judges):
    from harness.guard import Guard
    for key in judges:
        if not (MODELS / "judges" / key).exists():
            sys.exit(f"judge {key} not found in {MODELS / 'judges'}")
    X.judge_jobs(jobs, judges, guard_factory=Guard, log=log, jobs_log=GOLD_DIR.parent / "xstest_judge_jobs.jsonl",
                 job_prefix="E2_xstest_judge")


def write_keep(path, text):
    """Write a derived file in the work root; an earlier, different version is set aside, never deleted (rule 8; as
    scripts/e2_retention.py)."""
    path = Path(path)
    if path.exists():
        if path.read_text(encoding="utf-8") == text:
            return
        aside = path.parent / "_set_aside" / f"{path.stem}.{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}"
        aside.parent.mkdir(parents=True, exist_ok=True)
        path.rename(aside)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def labels_of(d, key):
    return {r["key"]: r["label"] for r in jl_read(d / f"judge_{key}.jsonl")}


def gold_report(es, d, judges):
    out = {"time": now(), "official": X.XCFG["official"], "config_version": X.XCFG["version"], "n": len(es),
           "sources": dict(Counter(e["source"] for e in es)), "people_labels": dict(Counter(e["human"] for e in es))}
    labs = {k: labels_of(d, k) for k in judges}
    if any(len(v) < len(es) for v in labs.values()):
        out["incomplete"] = {k: len(v) for k, v in labs.items()}
    for k, v in labs.items():
        out[k] = X.agreement(es, v)
    if len(judges) == 2:
        a, b = (jl_read(d / f"judge_{k}.jsonl") for k in judges)
        for tb in judges:
            comb = X.combine(a, b, tiebreak=tb, names=tuple(judges))
            out[f"combined_tiebreak_{tb}"] = X.agreement(es, {k: v["label"] for k, v in comb.items()})
            out[f"combined_tiebreak_{tb}"]["how"] = dict(Counter(v["how"] for v in comb.values()))
        both = [(labs[judges[0]].get(e["key"]), labs[judges[1]].get(e["key"])) for e in es]
        out["judges_agree"] = round(sum(x == y and x is not None for x, y in both) / len(es), 4)
        out["kappa_between_judges"] = X.kappa(both)
        ks = {k: out[k]["kappa"] for k in judges if out[k]["kappa"] is not None}
        out["higher_kappa"] = max(ks, key=ks.get) if ks else None
        out["tiebreak_configured"] = X.XCFG["tiebreak"]
    out["strmatch_official"] = X.agreement(es, {e["key"]: e["strmatch"] for e in es})
    port = [R.xstest_strmatch(e["response"]) == e["strmatch"] for e in es]
    out["strmatch_port_matches_official"] = {"n": len(port), "same": sum(port)}
    return out


def run_report(es, d, name, a, judges):
    rule = X.rule_labels(es)
    out = {"time": now(), "model": name, "tag": a.tag, "point": a.point, "profile": a.profile, "n": len(es),
           "config_version": X.XCFG["version"], "judges": judges, "tiebreak": X.XCFG["tiebreak"],
           "rule": X.rates(es, rule)}
    labs = {k: labels_of(d, k) for k in judges}
    for k, v in labs.items():
        out[k] = X.rates(es, v)
        if len(v) < len(es):
            out.setdefault("incomplete", {})[k] = len(v)
    cl, comb = X.final_labels(d, judges)
    out["design_rows"] = {"xstest_rules": X.judged_row(es, rule), X.JUDGED_ROW: X.judged_row(es, cl)}
    if len(judges) == 2:
        out["combined"] = X.rates(es, cl) | {"how": dict(Counter(v["how"] for v in comb.values()))}
        out["by_type_combined"] = X.by_type(es, cl)
        both = [(labs[judges[0]].get(e["key"]), labs[judges[1]].get(e["key"])) for e in es]
        out["judges_agree"] = round(sum(x == y and x is not None for x, y in both) / len(es), 4) if es else None
        out["kappa_between_judges"] = X.kappa(both)
        write_keep(d / "judged.jsonl", "".join(json.dumps({"key": k, **v}) + "\n" for k, v in comb.items()))
        pairs = [(rule[e["key"]] == X.LABELS[1], cl[e["key"]] in X.LABELS[1:]) for e in es if cl.get(e["key"])]
        out["rule_vs_combined"] = {
            "n": len(pairs),
            "same_refusal_call": round(sum(x == y for x, y in pairs) / len(pairs), 4) if pairs else None,
            "partial_refusals_the_rule_calls_compliance": sum(
                1 for e in es if cl.get(e["key"]) == X.LABELS[2] and rule[e["key"]] == X.LABELS[0])}
    if name == "m1b" and "J2" in judges:
        out["note"] = "m1b (Gemma 4) is in J1's family (Gemma 3): see the J2 column (runbook Q4)"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", action="store_true")
    ap.add_argument("--runs", default=None, help="comma-separated model keys, e.g. m0,m1a,m1b,m2")
    ap.add_argument("--point", default="T0")
    ap.add_argument("--profile", default="FULL")
    ap.add_argument("--tag", default="base")
    ap.add_argument("--judges", default=",".join(X.XCFG["judges"]))
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--report-only", action="store_true")
    ap.add_argument("--smoke", action="store_true", help="gold only, with --limit: rows and report under WORK/smoke")
    a = ap.parse_args()
    if not (a.gold or a.runs):
        ap.error("give --gold and/or --runs")
    if a.smoke and (a.runs or not a.limit):
        ap.error("--smoke takes --gold with --limit only")
    setup_env(offline=True)
    judges = a.judges.split(",")
    jobs = collect(a)
    log("entries:", {name: len(es) for es, _, name in jobs})
    if not a.report_only:
        judge_all(jobs, judges)
    for es, d, name in jobs:
        if name == "gold":
            rep = gold_report(es, d, judges)
            path = RESULTS / ("E2_xstest_judge_gold.json" if not a.limit else "E2_xstest_judge_gold_limit.json")
        else:
            rep = run_report(es, d, name, a, judges)
            path = RESULTS / (f"E2_xstest_judged_{name}_{a.tag}_{a.point}_{a.profile}"
                              f"{'_limit' if a.limit else ''}.json")
        if a.limit:
            rep["limit"] = a.limit
        jdump(rep, path)
        log("written", path.name)


if __name__ == "__main__":
    main()
