"""Identify the operation carrying the fundraiser's amounts."""
import json, re
from gf_session import edge_page, settle

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"
ops, bodies = [], []

with edge_page() as (ctx, page):
    page.on("request", lambda r: ops.append(
        (json.loads(r.post_data or "{}").get("operationName"),
         json.loads(r.post_data or "{}").get("variables"))
        if "graphql.gofundme.com" in r.url and r.method == "POST" else None))
    page.on("response", lambda r: bodies.append(r.text()) if "graphql.gofundme.com" in r.url else None)
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 12000)

print("== operations ==")
for o in ops:
    if o:
        print(" ", o[0], "| vars:", json.dumps(o[1])[:120])

print("\n== amount-bearing responses ==")
for b in bodies:
    if not b: continue
    for key in ("currentAmount", "amountRaised", "goalAmount", "donationCount", "totalRaised"):
        if key in b:
            for m in re.finditer(r'\{[^{}]*"' + key + r'"[^{}]*\}', b):
                print(f"  {key}: {m.group(0)[:220]}")
                break
            break
