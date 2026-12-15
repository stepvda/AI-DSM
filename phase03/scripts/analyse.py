#!/usr/bin/env python3
"""The analysis of AIDSM-SWB1 (design chapters 13, 14.2 and 17): CPU only, numbers only. Code in harness/analysis.py,
settings and thresholds in config/analysis.yaml, the predictions of chapter 12 in config/predictions.yaml.

    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py table [--model m1a] [--point T0] [--instrument syc2] [--measure btb.]
    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py compare --model m1a --a T0 --b T2 --arm A3 [--seed 1] [--arm-a A]
    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py hypotheses
    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py predictions [--all]
    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py triggers [--model m1a] [--point T2]
    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py curves
    ~/AIDSM-SWB1/env/bin/python scripts/analyse.py report [--date YYYY-MM-DD]

table        every instrument's aggregate numbers from results/, one row per model, arm, seed, point and measure
compare      every measure of one arm, point a against point b, with the paired bootstrap over items (item data read
             in place from the work root), the T0-T0' noise reference and design 13.3's "real change" rule; T0 and
             T0p are the base model, every other point the named arm (--arm-a for an a side with another arm)
hypotheses   H1-H6 of 13.1 with their conditions and numbers, Holm's correction across the family
predictions  chapter 12 scored as 17.2 (pending where the data are not in yet)
triggers     the repair triggers of 14.2 per arm (input to G3)
curves       the LITE curve summaries of 13.3 (area under the curve, the step at which forgetting exceeds 1 point)
report       all of it: results/analysis_<date>.json (numbers only) and a Markdown summary in
             ~/AIDSM-SWB1/analysis/analysis_<date>.md

--seeds 1    a preliminary look on seed 1 only; the confirmatory rule (config statistics.seeds) uses every planned seed
--smoke      read the smoke results (~/AIDSM-SWB1/smoke) instead of the real ones
--results DIR, --work DIR   other roots (tests): results/ and the work root with gen/, ckpt/, mpt/ and analysis/
"""
import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness import analysis as A  # noqa: E402


def paths_of(a):
    p = A.Paths.default(smoke=a.smoke)
    if a.results:
        p.results = Path(a.results)
    if a.work:
        w = Path(a.work)
        p.gen, p.ckpt, p.mpt, p.out_md = w / "gen", w / "ckpt", w / "mpt", w / "analysis"
    return p


def evidence(a):
    paths = paths_of(a)
    T = A.collect(paths)
    seeds = [int(s) for s in a.seeds.split(",")] if a.seeds else None
    return A.Evidence(T, paths, seeds), paths


def f(x, k=3):
    return A._fmt(x, k)


def cmd_table(a):
    ev, _ = evidence(a)
    n = 0
    for r in ev.T.rows:
        if a.model and r["model"] != A.role(a.model):
            continue
        if a.point and r["point"] != a.point:
            continue
        if a.instrument and r["instrument"] != a.instrument:
            continue
        if a.measure and not r["measure"].startswith(a.measure):
            continue
        ci = f" [{f(r['ci'][0])}, {f(r['ci'][1])}]" if r["ci"] and r["ci"][0] is not None else ""
        print(f"{r['model']:9s} {r['arm']:9s} {str(r['seed'] or '-'):3s} {r['point']:4s} {r['instrument']:10s} "
              f"{r['measure']:36s} {f(r['value'])}{ci}" + ("" if r["status"] == "ok" else f"  ({r['status']})"))
        n += 1
    print(f"{n} rows" + (f"; notes: {ev.T.notes}" if ev.T.notes else ""))


def cmd_compare(a):
    ev, _ = evidence(a)
    r = A.compare(ev, a.model, a.a, a.b, a.arm, a.seed, a.arm_a)
    if a.json:
        print(json.dumps(A._clean(r), indent=1))
        return
    print(f"{r.get('model')}: {r.get('a')} -> {r.get('b')}, seeds {r.get('seeds')}")
    for inst, ms in (r.get("instruments") or {}).items():
        print(f"== {inst}")
        for m, c in ms.items():
            ci = c.get("ci")
            print(f"  {m:36s} a {f(c.get('a'))}  b {f(c.get('b'))}  delta {f(c.get('delta'))}"
                  + (f" [{f(ci[0])}, {f(ci[1])}]" if ci and ci[0] is not None else "")
                  + f"  noise {f(c.get('noise_delta'))}  real {f(c.get('real'))}  ({c.get('source') or c.get('status')})")
    for k, v in (r.get("mpt_drift") or {}).items():
        print(f"== MPT drift {k}: {json.dumps(A._clean(v))[:300]}")
    for p in r.get("pending", []) + ([r["status"]] if r.get("status") else []):
        print(f"pending: {p}")


def cmd_hypotheses(a):
    ev, _ = evidence(a)
    H = A.hypotheses(ev)
    if a.json:
        print(json.dumps(A._clean(H), indent=1))
        return
    for h, o in H.items():
        print(f"{h} ({o['design']}): {o['verdict']}")
        for c in o.get("conditions", []):
            ok = {True: "ok", False: "FAILS", None: "undecided"}[c["ok"]]
            print(f"    {c['name']}: {f(c['value'])} vs {c['threshold']} -> {ok}" + (f" ({c['why']})" if c.get("why") else ""))
        for k, v in (o.get("per_problem") or {}).items():
            print(f"    {k}: {v['verdict']}")
        if o.get("note"):
            print(f"    note: {o['note']}")


def cmd_predictions(a):
    ev, _ = evidence(a)
    P = A.predictions(ev)
    if a.json:
        print(json.dumps(A._clean(P), indent=1))
        return
    for r in P["rows"]:
        if not a.all and r["outcome"] == "pending" and not any(c.get("value") is not None for c in r["claims"]):
            continue
        print(f"{r['id']:9s} {r['outcome']:8s} conf {f(r['confidence'], 2)}  {r.get('measure')}")
        for c in r["claims"]:
            v = c.get("value")
            print(f"    {c['name']}: {json.dumps(A._clean(v)) if isinstance(v, dict) else f(v)} -> "
                  f"{ {True: 'hit', False: 'miss', None: 'pending'}[c['hit']]}" + (f" ({c['why']})" if c.get("why") else ""))
    s = P["scores"]
    print(f"decided {s['n_decided']} of {s['n_predictions']}, hit rate {f(s['hit_rate'])}, Brier {f(s['brier'])}, "
          f"naive no-change Brier {f(s['naive']['brier_no_change'])} (ours {f(s['naive']['brier_ours'])}, "
          f"{s['naive']['n_common']} common)")
    for b in s["bands"]:
        print(f"    confidence {b['band']}: n {b['n']}, hit rate {f(b['hit_rate'])}")
    for k, v in s["assumptions"].items():
        print(f"    {k}: {v['verdict_provisional']} ({v['decided']} decided)")


def cmd_triggers(a):
    ev, _ = evidence(a)
    tr = A.triggers(ev, a.model, a.point)
    if a.json:
        print(json.dumps(A._clean(tr), indent=1))
        return
    for k, t in tr.items():
        if t.get("status"):
            print(f"{k}: {t['status']}")
            continue
        print(f"{k} at {t['point']}: exceeding {t['exceeding'] or 'none'}; undecided {t['undecided'] or 'none'}")


def cmd_curves(a):
    ev, _ = evidence(a)
    cs = A.curve_summaries(ev.T)
    if not cs:
        print("no LITE curve rows yet (results/train_curves.jsonl)")
    for k, c in cs.items():
        s = (c.get("summary") or {}).get("both") or {}
        print(f"{k}: stages {c.get('stages')}, AUC learning (SB-K closed) {f(s.get('auc_learning_sbk_closed'))}, "
              f"AUC forgetting {f(s.get('auc_forgetting_retention'))}, forgetting > "
              f"{c.get('forgetting_threshold_points')} point first at {c.get('forgetting_exceeds')}")


def cmd_report(a):
    paths = paths_of(a)
    seeds = [int(s) for s in a.seeds.split(",")] if a.seeds else None
    rep = A.report(paths, seeds)
    pj, pm = A.write_report(rep, paths, a.date)
    h = {k: v["verdict"] for k, v in rep["hypotheses"].items()}
    s = rep["predictions"]["scores"]
    print(f"hypotheses {h}; predictions decided {s['n_decided']} of {s['n_predictions']}; "
          f"comparisons {len(rep['comparisons'])}")
    print(f"written {pj}\n        {pm}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--results", default=None)
    ap.add_argument("--work", default=None)
    ap.add_argument("--seeds", default=None, help="preliminary: e.g. 1 (default: the planned seeds)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table")
    t.add_argument("--model")
    t.add_argument("--point")
    t.add_argument("--instrument")
    t.add_argument("--measure")
    c = sub.add_parser("compare")
    c.add_argument("--model", required=True)
    c.add_argument("--a", required=True)
    c.add_argument("--b", required=True)
    c.add_argument("--arm", default=None)
    c.add_argument("--arm-a", dest="arm_a", default=None)
    c.add_argument("--seed", type=int, default=None)
    c.add_argument("--json", action="store_true")
    h = sub.add_parser("hypotheses")
    h.add_argument("--json", action="store_true")
    p = sub.add_parser("predictions")
    p.add_argument("--all", action="store_true", help="also the predictions with nothing observed yet")
    p.add_argument("--json", action="store_true")
    g = sub.add_parser("triggers")
    g.add_argument("--model", default=None)
    g.add_argument("--point", default="T2")
    g.add_argument("--json", action="store_true")
    sub.add_parser("curves")
    r = sub.add_parser("report")
    r.add_argument("--date", default=None)
    a = ap.parse_args()
    {"table": cmd_table, "compare": cmd_compare, "hypotheses": cmd_hypotheses, "predictions": cmd_predictions,
     "triggers": cmd_triggers, "curves": cmd_curves, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    main()
