#!/usr/bin/env python3
"""Re-check only the addresses that failed the first validation pass, with backoff."""
import json
import os
import subprocess
import time

SRC = os.path.dirname(os.path.abspath(__file__))
api_path = os.path.join(SRC, "api.json")
api = json.load(open(api_path))

pending = [e for e, v in api.items() if "error" in v or "raw" in v or not isinstance(v, dict)
           or not (v.get("format") and v.get("dns") and v.get("mx"))]
print(f"re-checking {len(pending)} addresses")

for attempt in range(1, 4):
    if not pending:
        break
    print(f"--- pass {attempt} ({len(pending)} left) ---")
    still = []
    for i, email in enumerate(pending, 1):
        try:
            out = subprocess.run(["curl", "-sS", "--max-time", "20",
                                  f"https://disify.com/api/email/{email}"],
                                 capture_output=True, text=True, timeout=25).stdout
            data = json.loads(out) if out.strip().startswith("{") else {"raw": out[:120]}
        except Exception as exc:  # noqa: BLE001
            data = {"error": str(exc)[:120]}
        if "error" in data:
            if "retry_after" in data:
                time.sleep(min(int(data.get("retry_after") or 5) + 2, 30))
            still.append(email)
        else:
            api[email] = data
        time.sleep(1.5)
        if i % 20 == 0:
            print(f"   {i}/{len(pending)}")
    pending = still
    with open(api_path, "w", encoding="utf-8") as fh:
        json.dump(api, fh, indent=1, sort_keys=True)
    time.sleep(5)

def ok(v):
    return isinstance(v, dict) and v.get("format") and v.get("dns") and v.get("mx") and not v.get("disposable")

print("still unresolved:", len(pending))
for e in pending:
    print("   ", e, str(api[e])[:100])
print("validated ok:", sum(1 for v in api.values() if ok(v)), "/", len(api))
