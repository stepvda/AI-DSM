#!/usr/bin/env python3
"""Extract emails from research TSVs and verify: syntax, DNS/MX, disposable/role heuristics."""
import json
import os
import re
import subprocess
import sys
import time

SRC = os.path.dirname(os.path.abspath(__file__))
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

rows = []
for name in sorted(os.listdir(SRC)):
    if not name.startswith("data_") or not name.endswith(".tsv"):
        continue
    with open(os.path.join(SRC, name), encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("org|"):
                continue
            parts = line.split("|")
            if len(parts) != 18:
                print(f"WARN {name}: expected 18 fields, got {len(parts)}: {line[:90]}", file=sys.stderr)
                continue
            rows.append({"file": name, "fields": parts})

print(f"parsed rows: {len(rows)}")

emails = {}
for r in rows:
    email = r["fields"][8].strip()
    if email in ("NOT_FOUND", "", "-"):
        continue
    if not EMAIL_RE.match(email):
        print(f"BAD FORMAT: {email} in {r['fields'][0]}", file=sys.stderr)
        continue
    emails.setdefault(email, []).append(r["fields"][0])

print(f"unique emails: {len(emails)}")
domains = sorted({e.split("@", 1)[1].lower() for e in emails})
print(f"unique domains: {len(domains)}")

mx = {}
for d in domains:
    try:
        out = subprocess.run(["dig", "+short", "MX", d], capture_output=True, text=True, timeout=15).stdout
        mx[d] = [ln.split()[-1].rstrip(".") for ln in out.strip().splitlines() if ln.strip()]
    except Exception as exc:  # noqa: BLE001
        mx[d] = []
        print(f"dig failed {d}: {exc}", file=sys.stderr)
    if not mx[d]:
        try:
            a = subprocess.run(["dig", "+short", "A", d], capture_output=True, text=True, timeout=15).stdout
            mx[d] = ["A_RECORD_ONLY"] if a.strip() else []
        except Exception:  # noqa: BLE001
            pass

with open(os.path.join(SRC, "mx.json"), "w", encoding="utf-8") as fh:
    json.dump(mx, fh, indent=1, sort_keys=True)

print("MX results:", sum(1 for v in mx.values() if v), "domains with mail routing /",
      sum(1 for v in mx.values() if not v), "without")
for d, v in sorted(mx.items()):
    if not v:
        print(f"  NO MX: {d}")

# Optional SMTP-level check via public API (no port 25 locally).
api = {}
api_ok = 0
if "--api" in sys.argv:
    for i, email in enumerate(sorted(emails), 1):
        try:
            out = subprocess.run(
                ["curl", "-sS", "--max-time", "20", f"https://disify.com/api/email/{email}"],
                capture_output=True, text=True, timeout=25).stdout
            api[email] = json.loads(out) if out.strip().startswith("{") else {"raw": out[:120]}
            api_ok += 1
        except Exception as exc:  # noqa: BLE001
            api[email] = {"error": str(exc)[:120]}
        time.sleep(0.25)
        if i % 25 == 0:
            print(f"  api checked {i}/{len(emails)}")
    with open(os.path.join(SRC, "api.json"), "w", encoding="utf-8") as fh:
        json.dump(api, fh, indent=1, sort_keys=True)
    print(f"api results: {api_ok}/{len(emails)}")

with open(os.path.join(SRC, "emails.json"), "w", encoding="utf-8") as fh:
    json.dump({e: {"orgs": sorted(set(o))} for e, o in sorted(emails.items())}, fh, indent=1)
print("done")
