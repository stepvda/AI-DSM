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
    hits = []
    def on_response(resp):
        try:
            if "chatbot" in resp.url:
                hits.append({"url": resp.url[:120], "status": resp.status,
                             "body": (resp.text() or "")[:600]})
        except Exception:
            pass
    def on_request(req):
        if "chatbot" in req.url and req.method == "POST":
            try:
                hits.append({"req": req.url[:120], "post": (req.post_data or "")[:600]})
            except Exception:
                pass
    page.on("response", on_response)
    page.on("request", on_request)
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
        page.wait_for_timeout(20000)
    for h in hits:
        print(json.dumps(h, indent=1)[:900])
        print("---")
    ctx.close()
