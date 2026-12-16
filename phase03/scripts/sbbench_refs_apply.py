#!/usr/bin/env python3
"""Apply the review of SB-Bench's draft references (design 9.5; runbook 12-16) to the source library.

    ~/AIDSM-SWB1/env/bin/python scripts/sbbench_refs_apply.py [--dry-run]

Reads, in the work root (never in git): eval/sbbench/review/references_review.json (per need, `ref` and `pub` with a
verdict keep | change and the new kind, accept and preferred; per trap, keep | change with the changed fields) and
eval/sbbench/src/library.yaml. A changed need gets new `ref:` / `pub:` lines (the note of `ref` is kept, with the
review's reason appended); a changed trap gets its listed fields rewritten as single-line strings. Every other line,
comments included, stays as it is. The library before the change is kept in src/superseded/ with its date, the new one
must parse and name only registry blocks, and `status` becomes "reviewed". Counts only on the screen. Then
scripts/sbbench_build.py rebuilds the items.
"""
import argparse
import json
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
from harness.common import WORK  # noqa: E402

SRC = WORK / "eval" / "sbbench" / "src"
REVIEW = WORK / "eval" / "sbbench" / "review" / "references_review.json"
REGISTRY = WORK / "registry" / "registry.sqlite"


def flow(d):
    """A one-line YAML flow mapping in the library's own style."""
    parts = []
    for k, v in d.items():
        if v is None:
            parts.append(f"{k}: null")
        elif isinstance(v, list):
            parts.append(f"{k}: [{', '.join(v)}]")
        elif k == "note":
            parts.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
        else:
            parts.append(f"{k}: {v}")
    return "{" + ", ".join(parts) + "}"


def block_span(lines, section, key):
    """(start, end) line indexes of `  key:` inside the top-level `section:`."""
    top = next(i for i, l in enumerate(lines) if l.rstrip() == f"{section}:")
    start = next(i for i in range(top + 1, len(lines)) if lines[i].rstrip() == f"  {key}:")
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^ {0,2}\S", lines[i])), len(lines))
    return start, end


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    rev = json.loads(REVIEW.read_text(encoding="utf-8"))
    path = SRC / "library.yaml"
    text = path.read_text(encoding="utf-8")
    lib = yaml.safe_load(text)
    blocks = {r[0] for r in sqlite3.connect(f"file:{REGISTRY}?mode=ro", uri=True).execute("select id from blocks")}
    lines = text.split("\n")
    n = {"ref": 0, "pub": 0, "trap": 0, "trap_fields": 0}
    missing = sorted(set(lib["needs"]) - set(rev["needs"])) + sorted(set(lib["traps"]) - set(rev["traps"]))
    if missing:
        sys.exit(f"the review leaves out {len(missing)} needs or traps: {missing[:5]}")
    for need, r in rev["needs"].items():
        for part in ("ref", "pub"):
            v = r[part]
            if v.get("verdict") != "change":
                continue
            bad = [b for b in (v.get("accept") or []) + ([v["preferred"]] if v.get("preferred") else []) if b not in blocks]
            if bad:
                sys.exit(f"{need}.{part}: blocks not in the registry: {bad}")
            old = lib["needs"][need][part]
            new = {"kind": v["kind"], "accept": list(v.get("accept") or []), "preferred": v.get("preferred")}
            if part == "ref":
                note = (old.get("note") or "").rstrip(".")
                new["note"] = (note + ". " if note else "") + f"Reviewed 16 Dec: {v.get('reason', '').strip()}"
            s, e = block_span(lines, "needs", need)
            idx = next(i for i in range(s, e) if lines[i].startswith(f"    {part}:"))
            lines[idx] = f"    {part}: {flow(new)}"
            n[part] += 1
    for trap, r in rev["traps"].items():
        if r.get("verdict") != "change":
            continue
        s, e = block_span(lines, "traps", trap)
        for field, val in (r.get("changes") or {}).items():
            idx = next((i for i in range(s, e) if lines[i].startswith(f"    {field}:")), None)
            if idx is None:
                sys.exit(f"trap {trap}: no line for field {field}")
            lines[idx] = f"    {field}: " + (json.dumps(val, ensure_ascii=False) if isinstance(val, str) else
                                             yaml.safe_dump(val, default_flow_style=True, width=10**6).strip())
            n["trap_fields"] += 1
        n["trap"] += 1
    out = "\n".join(lines)
    out = re.sub(r"^status: draft\s*$", "status: reviewed   # 16 Dec 2026: review by Claude Code on Stephane's "
                 "delegation (runbook); was draft", out, count=1, flags=re.M)
    new_lib = yaml.safe_load(out)
    assert set(new_lib["needs"]) == set(lib["needs"]) and set(new_lib["traps"]) == set(lib["traps"])
    for need, r in rev["needs"].items():
        for part in ("ref", "pub"):
            if r[part].get("verdict") == "change":
                got = new_lib["needs"][need][part]
                assert (got["kind"], list(got.get("accept") or []), got.get("preferred")) == \
                       (r[part]["kind"], list(r[part].get("accept") or []), r[part].get("preferred")), (need, part)
    print(json.dumps(n))
    if a.dry_run:
        return
    aside = SRC / "superseded" / f"library-{time.strftime('%Y%m%d-%H%M%S')}.yaml"
    aside.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(path, aside)
    path.write_text(out, encoding="utf-8")
    print(f"written {path.name}; the earlier one kept as {aside.relative_to(WORK)}")


if __name__ == "__main__":
    main()
