"""Capture the GraphQL call that carries the amount raised, plus CORS headers."""
import json
from gf_session import edge_page, settle

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"
posts = []

with edge_page() as (ctx, page):
    def on_request(req):
        if "graphql.gofundme.com" in req.url and req.method == "POST":
            try:
                posts.append({"body": req.post_data, "headers": dict(req.headers)})
            except Exception:
                pass
    page.on("request", on_request)

    captured = []
    def on_response(r):
        if "graphql.gofundme.com" in r.url:
            try:
                body = r.text()[:6000]
            except Exception:
                body = "<unreadable>"
            captured.append({"status": r.status, "headers": dict(r.headers), "body": body})
    page.on("response", on_response)

    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 12000)

    print("requests:", len(posts), "responses:", len(captured))
    for p in posts[:3]:
        b = p["body"] or ""
        print("\n--- request body (800) ---")
        print(b[:800])
        print("content-type:", p["headers"].get("content-type"))
        print("authorization?", "authorization" in {k.lower() for k in p["headers"]})

    for c in captured[:3]:
        print("\n--- response status", c["status"], "---")
        hdr = {k.lower(): v for k, v in c["headers"].items()}
        print("CORS allow-origin :", hdr.get("access-control-allow-origin"))
        print("CORS allow-creds  :", hdr.get("access-control-allow-credentials"))
        for k in ("current_amount", "amount_raised", "goal_amount", "raised", "donation_count"):
            if k in c["body"]:
                i = c["body"].find(k)
                print(f"  found {k}: ...{c['body'][max(0,i-80):i+160]}...")
