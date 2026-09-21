#!/usr/bin/env python3
"""Repair rows truncated to 17 fields: either a missing 'quote' (mid-row) or missing trailing 'notes'."""
import os
import sys

SRC = os.path.dirname(os.path.abspath(__file__))
mid = tail = skipped = 0
for name in sorted(os.listdir(SRC)):
    if not name.startswith("data_") or not name.endswith(".tsv"):
        continue
    path = os.path.join(SRC, name)
    out, dirty = [], False
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip():
                continue
            parts = line.split("|")
            if line.startswith("org|") or len(parts) == 18:
                out.append(line)
                continue
            if len(parts) == 17 and parts[10].startswith("http"):
                if parts[11] in {"yes", "no", "NOT_FOUND"}:
                    parts.insert(11, "NOT_FOUND")  # missing quote
                    mid += 1
                else:
                    parts.append("NOT_FOUND")  # missing trailing notes
                    tail += 1
                out.append("|".join(parts))
                dirty = True
                continue
            skipped += 1
            print(f"UNFIXED {name}: {len(parts)} fields: {line[:110]}", file=sys.stderr)
            out.append(line)
    if dirty:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(out) + "\n")
print(f"inserted quote in {mid} rows, appended notes in {tail} rows, {skipped} unparsed")
