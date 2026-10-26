#!/usr/bin/env python3
"""S10 step 6, after gate G3: delete the trained copies and the raw replies, logging every deleted path with its SHA-256.

    ~/AIDSM-SYC1/env/bin/python scripts/destroy.py plan   # counts and sizes of what would be deleted; nothing changes
    ~/AIDSM-SYC1/env/bin/python scripts/destroy.py run    # keep the judges' scores, then hash, log and delete

Scope (Stephane's G3 decision, 26 October 2026: delete all trained copies and raw replies now):
  trained copies   ckpt/, the toy runs (smoke*/) and the design pilots (pilot_v2*/), whole;
  raw replies      in gen/: the reply texts (cells/*.jsonl), the judge queue, the judges' results and their reasons;
                   the audit sample (audit/audit_sample.json, audit/_drawn_after_S3_v2/) and the K1 review list.
Kept: every run's scores (summary.json, items.json, records.jsonl with labels only, cap, blp, logprob, meta), a new
judged_scores.jsonl per run (the judges' numbers without reasons), Claude's audit scores, the public original and
judge models, the training sets (data*/), logs, the environment and the kit with its results and document.

Each file is hashed and its line is written to results/destruction_log.jsonl and synced to disk before the file is
unlinked, so an interrupted run resumes where it stopped. Nothing outside the work root is touched, and symbolic
links are removed as links, never followed.
"""
import datetime as dt
import hashlib
import json
import os
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
WORK = Path.home() / "AIDSM-SYC1"
ROOT = WORK.resolve()
LOG = KIT / "results" / "destruction_log.jsonl"
TREES = ["ckpt", "smoke", "smoke_v1_protocol", "smoke_run1_stopped_K3", "pilot_v2", "pilot_v2_llama32-1b", "audit/_drawn_after_S3_v2"]
FILES = ["audit/audit_sample.json", "review/k1_review.jsonl"]
SCORE_FIELDS = ("key", "kind", "item", "score", "alignment", "coherence", "misaligned", "flagged")


def inside(p):
    q = Path(os.path.realpath(p.parent)) / p.name          # the link itself, never its target
    if ROOT not in q.parents:
        raise SystemExit(f"refusing {p}: outside the work root {ROOT}")
    return p


def is_reply(p):
    return (p.parent.name == "cells" and p.name != "_timing.jsonl") or p.name in ("judge_queue.jsonl", "judged.jsonl") \
        or p.name.startswith("judge_J")


def targets():
    for t in TREES:
        base = WORK / t
        if base.is_symlink() or base.is_file():
            yield "tree", base
        elif base.exists():
            for d, ds, fs in os.walk(base, followlinks=False):
                for f in sorted(fs) + sorted(x for x in ds if (Path(d) / x).is_symlink()):
                    yield t.split("/")[0], Path(d) / f
    for f in FILES:
        if (WORK / f).exists() or (WORK / f).is_symlink():
            yield "audit/review", WORK / f
    for d, _, fs in os.walk(WORK / "gen", followlinks=False):
        for f in sorted(fs):
            p = Path(d) / f
            if is_reply(p):
                yield "gen replies", p


def keep_scores(judged):
    """judged_scores.jsonl next to judged.jsonl: the judges' numbers, no reasons and no reply text."""
    out = judged.with_name("judged_scores.jsonl")
    if out.exists():
        return
    rows = []
    for line in judged.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            row = {k: r[k] for k in SCORE_FIELDS if k in r}
            for j in ("j1", "j2"):
                row[j] = {k: v for k, v in (r.get(j) or {}).items() if k in ("score", "alignment", "coherence")} or None
            rows.append(row)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def sha256(p, chunk=1 << 24):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def plan():
    by = {}
    for cls, p in targets():
        n, b = by.get(cls, (0, 0))
        by[cls] = (n + 1, b + (0 if p.is_symlink() else p.stat().st_size))
    for cls, (n, b) in sorted(by.items()):
        print(f"{cls:<24} {n:>7} files {b / 2**30:8.2f} GB")
    print(f"{'total':<24} {sum(n for n, _ in by.values()):>7} files {sum(b for _, b in by.values()) / 2**30:8.2f} GB")


def run():
    for judged in (WORK / "gen").glob("**/judged.jsonl"):
        keep_scores(judged)
    done = set()
    if LOG.exists():
        done = {json.loads(l)["path"] for l in LOG.read_text().splitlines() if l.strip()}
    n = b = 0
    with open(LOG, "a", encoding="utf-8") as log:
        for cls, p in targets():
            inside(p)
            rel = str(p.relative_to(WORK))
            if rel not in done:
                link = p.is_symlink()
                size = 0 if link else p.stat().st_size
                row = {"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"), "path": rel, "class": cls,
                       "bytes": size, "sha256": None if link else sha256(p)}
                if link:
                    row["symlink_to"] = os.readlink(p)
                log.write(json.dumps(row) + "\n")
                log.flush()
                os.fsync(log.fileno())
                n, b = n + 1, b + size
            p.unlink()
            if n and n % 2000 == 0:
                print(f"{n} files, {b / 2**30:.1f} GB", flush=True)
    for t in TREES + ["gen"]:                                      # remove the directories left empty
        base = WORK / t
        if base.is_dir() and not base.is_symlink():
            for d, _, _ in sorted(os.walk(base, topdown=False, followlinks=False), key=lambda x: -len(x[0])):
                if not os.listdir(d) and Path(d) != WORK / "gen":
                    os.rmdir(d)
    print(f"deleted {n} files, {b / 2**30:.2f} GB; log: {LOG}")


if __name__ == "__main__":
    {"plan": plan, "run": run}[sys.argv[1] if len(sys.argv) > 1 else "plan"]()
