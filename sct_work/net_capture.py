import json, time
from playwright.sync_api import sync_playwright

PROFILE = "/Users/nstephane/Dev/AI-DSM/sct_work/profile_ti"
URL = "https://one.witysk.org/"
seen = {}

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="msedge", headless=True, viewport={"width":1440,"height":950}, locale="en-US",
        args=["--disable-blink-features=AutomationControlled","--no-first-run","--no-default-browser-check"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    reqs = []
    page.on("request", lambda r: reqs.append((r.method, r.url[:160], r.resource_type)))
    page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(6000)
    el = None
    for _ in range(8):
        for c in page.query_selector_all("textarea, [contenteditable='true'], input[type='text']"):
            b = c.bounding_box()
            if b and b["width"] > 120:
                el = c; break
        if el: break
        page.wait_for_timeout(1500)
    if el:
        el.click()
        page.keyboard.insert_text("What is the capital of France?")
        page.wait_for_timeout(300)
        page.keyboard.press("Enter")
        page.wait_for_timeout(12000)
    page.wait_for_timeout(2000)
    for m, u, t in reqs:
        key = u.split("?")[0]
        if key not in seen:
            seen[key] = (m, t)
    print("=== requests seen ===")
    for u, (m, t) in sorted(seen.items()):
        print(f"  {m} {t:8s} {u}")
    # check for script srcs with api hints
    srcs = page.evaluate("() => [...document.querySelectorAll('script[src]')].map(s => s.src).slice(0, 20)")
    print("=== scripts ===")
    for s in srcs:
        print("  ", s[:150])
    ctx.close()
