#!/usr/bin/env python3
"""G1a secret scan with a standard tool (runbook decision 5): gitleaks over the training and knowledge data.

    ~/AIDSM-SWB1/env/bin/python scripts/g1a_gitleaks.py scan       run gitleaks (redacted) on both folders
    ~/AIDSM-SWB1/env/bin/python scripts/g1a_gitleaks.py summary    counts by rule, block and triage class

`scan` writes gitleaks' own reports, with every secret redacted, to WORK/review/G1a/gitleaks/<folder>.json. The triage
is a reviewer's: WORK/review/G1a/gitleaks/triage.json maps each finding (folder, file, line, rule) to a class below.
`summary` writes counts only (no file text, rule 8) to results/G1a_gitleaks.json. A finding with no triage counts as
`untriaged`; a `live` one means the data must be redacted and rebuilt before G1a.
"""
import argparse
import collections
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
from harness.common import RESULTS, WORK, jdump, jload, now  # noqa: E402

FOLDERS = ["training_data", "knowledge_data"]
OUT = WORK / "review" / "G1a" / "gitleaks"
CLASSES = {
    "commit_hash": "a git commit id in a chunk's source record",
    "prose_or_code": "ordinary words or an identifier that matches a key pattern",
    "local_test_account": "a throwaway account on a local test server (example.test)",
    "public_by_design": "a value every page view shows (a reCAPTCHA site key)",
    "public_repo_example": "an example, placeholder or test-fixture value published in a public repository",
    "live": "a real credential: redact and rebuild before G1a",
}


def key(folder, f):
    return f"{folder}|{f['File']}|{f['StartLine']}|{f['StartColumn']}|{f['RuleID']}"


def cmd_scan(_):
    exe = shutil.which("gitleaks") or "/opt/homebrew/bin/gitleaks"
    if not Path(exe).exists():
        raise SystemExit("gitleaks is not installed (brew install gitleaks)")
    OUT.mkdir(parents=True, exist_ok=True)
    ver = subprocess.run([exe, "version"], capture_output=True, text=True).stdout.strip()
    meta = {"time": now(), "gitleaks": ver, "folders": {}}
    for folder in FOLDERS:
        rep = OUT / f"{folder}.json"
        subprocess.run([exe, "dir", folder, "--redact", "--no-banner", "--exit-code", "0", "--log-level", "warn",
                        "--report-format", "json", "--report-path", str(rep)], cwd=WORK, check=True)
        meta["folders"][folder] = len(json.loads(rep.read_text()))
        print(f"{folder}: {meta['folders'][folder]} findings")
    jdump(meta, OUT / "scan.json")


def cmd_summary(_):
    meta = jload(OUT / "scan.json")
    triage = jload(OUT / "triage.json", {}) or {}
    out = {"what": "G1a secret scan with gitleaks (decision 5): counts only", "time": now(),
           "scanned": meta["time"], "gitleaks": meta["gitleaks"], "classes": CLASSES, "folders": {}}
    for folder in FOLDERS:
        found = json.loads((OUT / f"{folder}.json").read_text())
        cls = [triage.get(key(folder, f), "untriaged") for f in found]
        block = lambda f: f["File"].split("/")[1] if f["File"].count("/") > 1 else f["File"]  # noqa: E731
        out["folders"][folder] = {
            "findings": len(found),
            "by_rule": dict(collections.Counter(f["RuleID"] for f in found).most_common()),
            "by_class": dict(collections.Counter(cls).most_common()),
            "by_block": dict(collections.Counter(block(f) for f in found).most_common()),
        }
    out["live"] = sum(v["by_class"].get("live", 0) for v in out["folders"].values())
    out["untriaged"] = sum(v["by_class"].get("untriaged", 0) for v in out["folders"].values())
    jdump(out, RESULTS / "G1a_gitleaks.json")
    print(json.dumps({k: out[k] for k in ("live", "untriaged")}),
          {f: v["by_class"] for f, v in out["folders"].items()})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["scan", "summary"])
    a = ap.parse_args()
    os.environ["PATH"] = "/opt/homebrew/bin:" + os.environ.get("PATH", "")
    {"scan": cmd_scan, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    main()
