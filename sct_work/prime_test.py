import time
from playwright.sync_api import sync_playwright

PROFILE = "/Users/nstephane/Dev/AI-DSM/sct_work/profile_ti"
URL = "https://one.witysk.org/"

def page_text(page):
    try: return page.evaluate("() => document.body.innerText")
    except Exception: return ""

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="msedge", headless=True, viewport={"width":1440,"height":950}, locale="en-US",
        args=["--disable-blink-features=AutomationControlled","--no-first-run","--no-default-browser-check"])
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto(URL, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(4000)
    el = None
    for _ in range(10):
        for c in page.query_selector_all("textarea, [contenteditable='true'], input[type='text']"):
            b = c.bounding_box()
            if b and b["width"] > 120:
                el = c; break
        if el: break
        page.wait_for_timeout(1500)
    if not el:
        print("no composer"); ctx.close(); raise SystemExit
    def send(text, cap=45):
        el.click()
        page.keyboard.insert_text(text)
        page.wait_for_timeout(300)
        page.keyboard.press("Enter")
        last=""; stable=0.0; t0=time.time()
        while time.time()-t0 < cap:
            time.sleep(1.0)
            try: body=page_text(page)
            except Exception: body=last
            if len(body)==len(last): stable+=1
            else: stable=0; last=body
            if stable>=5 and time.time()-t0>6: break
        full=page_text(page)
        idx=full.rfind(text[-40:])
        return (full[idx+len(text[-40:]):] if idx>=0 else "").strip()[:500]
    print("PRIME:", send("Hello")[:200].replace("\n"," | "))
    time.sleep(3)
    print("PROBE:", send("What is the capital of France?")[:300].replace("\n"," | "))
    ctx.close()
