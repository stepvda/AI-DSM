"""Capture the API calls the fundraiser page makes, and inspect dataLayer."""
import json
from gf_session import edge_page, settle

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"
hits = []

with edge_page() as (ctx, page):
    def on_response(r):
        u = r.url
        if any(k in u for k in ["/api/", "graphql", ".json", "fundraiser", "campaign"]) and "gofundme" in u:
            ct = (r.headers or {}).get("content-type", "")
            if "json" in ct or "graphql" in u:
                hits.append((r.status, ct[:40], u[:180]))
    page.on("response", on_response)
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 10000)

    print("== candidate json responses ==")
    seen = set()
    for st, ct, u in hits:
        if u in seen: continue
        seen.add(u)
        print(f"{st} {ct:40s} {u}")

    print("\n== dataLayer ==")
    dl = page.evaluate("() => window.dataLayer ? JSON.stringify(window.dataLayer).slice(0,2500) : 'none'")
    print(dl)
