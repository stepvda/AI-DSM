#!/usr/bin/env python3
"""Release the resume slot of finished training runs (decision 13, decided by Stephane 15 Dec 2026).

    ~/AIDSM-SWB1/env/bin/python scripts/release_resume.py RUN_ID [RUN_ID ...] [--dry-run]
    ~/AIDSM-SWB1/env/bin/python scripts/release_resume.py --all-finished [--dry-run]

A run's resume slot, ckpt/<run_id>/resume/ (optimizer state, the trainable weights or their float32 master copy,
the random state; 0.6-12 GB per run), is only needed to continue a stopped run. Rule 8 keeps everything in the work
root until G5; decision 13 makes one exception: the slot of a FINISHED run may be released, with every path and
SHA-256 logged. The run's checkpoints (pNNN/), manifest, curves and resume/state.json (steps, curve, file hashes) stay.

A run counts as finished when every check passes, otherwise it is refused and nothing is touched:
  - resume/state.json exists and every file it names matches its SHA-256 (no write was cut short);
  - its step equals the plan's total (steps_total of the last curve row), and the last curve point is done;
  - that last point's checkpoint folder holds ckpt.json (the run's end weights are kept);
  - resume/.next holds no write in progress (only stale.* files set aside by a later write).
Each file is hashed, its row (run, path relative to the work root, bytes, SHA-256, time) appended to
results/resume_release.jsonl and WORK/logs/resume_release.jsonl, and only then deleted. resume/released.json records
the release; harness/train.py refuses to resume a run whose slot was released. --dry-run hashes and reports only.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import CKPT, LOGS, RESULTS, WORK, sha256_file  # noqa: E402

LOG_NAME = "resume_release.jsonl"
DECISION = "decision 13 (Stephane, 2026-12-15)"


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def check_finished(run_dir):
    """(state, files to release, problems). Files: the slot's files other than state.json and released.json, and
    the stale.* files in resume/.next."""
    slot = Path(run_dir) / "resume"
    problems = []
    if (slot / "released.json").exists():
        return None, [], ["resume slot already released"]
    st_path = slot / "state.json"
    if not st_path.exists():
        return None, [], ["no resume/state.json (no slot, or a run that never reached a point)"]
    st = json.loads(st_path.read_text(encoding="utf-8"))
    for f, h in st.get("files", {}).items():
        p = slot / f
        if not p.exists():
            problems.append(f"{f} named in state.json is missing")
        elif sha256_file(p) != h:
            problems.append(f"{f} does not match state.json (a write was cut short)")
    curve = st.get("curve") or []
    if not curve:
        problems.append("state.json holds no curve point")
    else:
        last = curve[-1]
        total = last.get("steps_total")
        if total is None or st.get("global_step") != total or last.get("step") != total:
            problems.append(f"not finished: step {st.get('global_step')} of {total}")
        if (st.get("points_done") or [None])[-1] != last.get("point"):
            problems.append("the last curve point is not recorded as done")
        elif not (Path(run_dir) / last["point"] / "ckpt.json").exists():
            problems.append(f"the end checkpoint {last['point']}/ckpt.json is missing")
    nxt = slot / ".next"
    pending = [p.name for p in nxt.iterdir() if not p.name.startswith("stale.")] if nxt.is_dir() else []
    if pending:
        problems.append(f"resume/.next holds a write in progress ({len(pending)} files)")
    files = sorted(p for p in slot.iterdir() if p.is_file() and p.name not in ("state.json", "released.json"))
    if nxt.is_dir():
        files += sorted(p for p in nxt.iterdir() if p.is_file() and p.name.startswith("stale."))
    return st, files, problems


def rel(p):
    try:
        return str(Path(p).resolve().relative_to(WORK.resolve()))
    except ValueError:
        return str(p)


def append(paths, row):
    line = json.dumps(row, ensure_ascii=False) + "\n"
    for p in paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "a", encoding="utf-8") as f:
            f.write(line)
            f.flush()
            os.fsync(f.fileno())


def release(run_dir, dry_run=False, logs=None):
    """Release one finished run's slot; returns a summary dict (status released, dry-run or refused)."""
    run_dir = Path(run_dir)
    logs = logs or [RESULTS / LOG_NAME, LOGS / LOG_NAME]
    st, files, problems = check_finished(run_dir)
    out = {"run_id": run_dir.name, "files": len(files), "bytes": sum(p.stat().st_size for p in files)}
    if problems:
        return dict(out, status="refused", problems=problems)
    rows = []
    for p in files:
        row = {"time": now(), "run_id": run_dir.name, "path": rel(p), "bytes": p.stat().st_size,
               "sha256": sha256_file(p), "why": DECISION}
        rows.append(row)
        if not dry_run:
            append(logs, row)                       # logged first, deleted after
            p.unlink()
    if dry_run:
        return dict(out, status="dry-run")
    rec = {"time": now(), "run_id": run_dir.name, "why": DECISION, "global_step": st["global_step"],
           "files": {Path(r["path"]).name: {"bytes": r["bytes"], "sha256": r["sha256"]} for r in rows},
           "log": [str(p) for p in logs]}
    (run_dir / "resume" / "released.json").write_text(json.dumps(rec, indent=1) + "\n", encoding="utf-8")
    return dict(out, status="released")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("runs", nargs="*", help="run ids under the checkpoint root")
    ap.add_argument("--all-finished", action="store_true", help="every run whose slot passes the checks")
    ap.add_argument("--dry-run", action="store_true", help="hash and report; delete nothing")
    ap.add_argument("--root", help="checkpoint root (default WORK/ckpt)")
    a = ap.parse_args()
    root = Path(a.root) if a.root else CKPT
    if a.all_finished == bool(a.runs):
        ap.error("name run ids or pass --all-finished (not both)")
    if not root.is_dir():
        print(f"no checkpoint root {root}: nothing to release")
        return 0
    dirs = [root / r for r in a.runs] if a.runs else sorted(p for p in root.iterdir() if (p / "resume").is_dir())
    total, refused = 0, 0
    for d in dirs:
        if not d.is_dir():
            print(f"{d.name}: no such run folder under {root}")
            refused += 1
            continue
        r = release(d, dry_run=a.dry_run)
        if r["status"] == "refused":
            refused += 1
            if a.runs:                                   # --all-finished passes over unfinished runs quietly
                print(f"{r['run_id']}: refused: " + "; ".join(r["problems"]))
            continue
        total += r["bytes"]
        print(f"{r['run_id']}: {r['status']}, {r['files']} files, {r['bytes'] / 1e9:.2f} GB")
    print(f"{'would release' if a.dry_run else 'released'} {total / 1e9:.2f} GB; refused {refused}")
    return 1 if (refused and a.runs) else 0


if __name__ == "__main__":
    sys.exit(main())
