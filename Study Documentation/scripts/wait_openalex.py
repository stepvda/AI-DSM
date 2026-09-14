#!/usr/bin/env python3
"""wait_openalex.py — poll OpenAlex until the throttle lifts, then fetch contacts.

Runs in the background: checks a cheap endpoint every 3 minutes; when it returns
200, runs fetch_academic_contacts.py (the OpenAlex pipeline).  Gives up after
two hours and leaves whatever data exists in place (the Crossref fallback can
be run instead).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = ("https://api.openalex.org/works?filter=topics.id:T10159&per-page=1"
         "&mailto=ai-dsm-study@example.org")


def probe_ok():
    try:
        req = urllib.request.Request(PROBE, headers={
            "User-Agent": "AI-DSM study (ai-dsm-study@example.org)"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def main():
    deadline = time.time() + 2 * 3600
    n = 0
    while time.time() < deadline:
        n += 1
        if probe_ok():
            print(f"OpenAlex reachable again (attempt {n}); running fetch")
            rc = subprocess.call([sys.executable,
                                  os.path.join(HERE, "fetch_academic_contacts.py")])
            print(f"fetch exited rc={rc}")
            return 0
        print(f"attempt {n}: still throttled; waiting 180s")
        time.sleep(180)
    print("gave up waiting for OpenAlex")
    return 1


if __name__ == "__main__":
    sys.exit(main())
