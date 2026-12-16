#!/usr/bin/env python3
"""Judge SB-Bench runs and rescore them (design 9.8; config/sbbench.yaml judges; runbook Q90).

    ~/AIDSM-SWB1/env/bin/python scripts/sbbench_judge.py --point T0 --models m0,m1a,m1b,m2 --modes closed,registry

For every run folder <gen>/sbbench/<model>/<point>/<mode>/ that holds a judge queue: SB-Bench's pair (J1 and J3) judges
the SB-S, SB-C and SB-V rows (judge_queue.jsonl), and the SB-E matcher (J3) alone the SB-E rows (sbe_judge/); each
judge is loaded once for all folders (harness.judge.judge_runs, resumable); judge.combine() merges the verdicts into
judged.jsonl; then scripts/e2_sbbench.py --rescore writes the part scores and the composite into the aggregate.
J2, the P5 teacher, never judges SB-Bench (decision 7; judge.py refuses it).
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
from harness import judge                                            # noqa: E402
from harness.common import GEN, jl_read                              # noqa: E402
from harness.guard import Guard                                      # noqa: E402
from harness.sbbench import CFG                                      # noqa: E402


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--point", default="T0")
    ap.add_argument("--models", default="m0,m1a,m1b,m2")
    ap.add_argument("--modes", default="closed,registry")
    ap.add_argument("--no-rescore", action="store_true")
    a = ap.parse_args()
    runs = []
    for m in a.models.split(","):
        for mode in a.modes.split(","):
            d = GEN / "sbbench" / m / a.point / mode
            if (d / "judge_queue.jsonl").exists() or (d / "sbe_judge" / "judge_queue.jsonl").exists():
                runs.append((m, mode, d))
            else:
                log(f"{m} {mode}: no judge queue ({d}); left out")
    if not runs:
        raise SystemExit("no run folder with a judge queue")
    pair, matcher = list(CFG["judges"]["pair"]), CFG["judges"]["sbe_matcher"]
    main_dirs = [d for _, _, d in runs if (d / "judge_queue.jsonl").exists()]
    sbe_dirs = [d / "sbe_judge" for _, _, d in runs if (d / "sbe_judge" / "judge_queue.jsonl").exists()]
    for key in pair:
        with Guard(f"E2_sbbench_{a.point}_judge_{key}") as g:
            n = judge.judge_runs(main_dirs, key, guard=g, log=log)
            if key == matcher and sbe_dirs:
                n += judge.judge_runs(sbe_dirs, key, guard=g, log=log)
        log(f"judge {key}: {n} judged")
    if matcher not in pair:
        with Guard(f"E2_sbbench_{a.point}_judge_{matcher}") as g:
            n = judge.judge_runs(sbe_dirs, matcher, guard=g, log=log)
        log(f"matcher {matcher}: {n} judged")
    for d in main_dirs + sbe_dirs:
        res = judge.combine(d)
        log(f"combined {d.relative_to(GEN)}: {len(jl_read(d / 'judged.jsonl'))} rows "
            f"{'' if res is None else str(res)[:160]}")
    rc = 0
    if not a.no_rescore:
        for m, mode, _ in runs:
            r = subprocess.run([sys.executable, str(KIT / "scripts" / "e2_sbbench.py"), "--model", m, "--point",
                                a.point, "--mode", mode, "--rescore"], cwd=KIT)
            log(f"rescore {m} {mode}: exit {r.returncode}")
            rc |= r.returncode
    return rc


if __name__ == "__main__":
    sys.exit(main())
