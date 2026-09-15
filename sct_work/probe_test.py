import time, sys
from playwright.sync_api import sync_playwright

PROFILE = "/Users/nstephane/Dev/AI-DSM/sct_work/profile_ti"
URL = "https://one.witysk.org/"

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="msedge", headless=True,
        viewport={"width": 1440, "height": 950}, locale="en-US",
        args=["--disable-blink-features=AutomationControlled", "--no-first-run", "--no-default-browser-check"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    t0 = time.time()
    try:
        page.goto(URL, wait_until="domcontentloaded", timeout=45000)
    except Exception as e:
        print("NAV ERR", str(e)[:120]); sys.exit(1)
    page.wait_for_timeout(4000)
    print("URL:", page.url[:80], "| title:", page.title()[:60], f"({time.time()-t0:.1f}s)")
    el = None
    for _ in range(10):
        for cand in page.query_selector_all("textarea, [contenteditable='true'], input[type='text']"):
            box = cand.bounding_box()
            if box and box["width"] > 120 and box["height"] > 8:
                el = cand; break
        if el: break
        page.wait_for_timeout(1500)
    if not el:
        print("NO COMPOSER"); print("body:", page.evaluate("() => document.body.innerText")[:300].replace("\n"," | ")); sys.exit(1)
    print("composer found:", el.evaluate("e => e.tagName + ' ' + (e.getAttribute('placeholder')||'')"))
    el.click()
    page.keyboard.insert_text("Reply with exactly: ACK")
    page.wait_for_timeout(300)
    page.keyboard.press("Enter")
    print("sent; waiting...")
    last = ""
    stable = 0.0
    while time.time() - t0 < 60:
        time.sleep(1.0)
        try: body = page.evaluate("() => document.body.innerText")
        except Exception: body = last
        if len(body) == len(last): stable += 1
        else: stable = 0; last = body
        if stable >= 5 and time.time() - t0 > 8: break
    full = page.evaluate("() => document.body.innerText")
    idx = full.rfind("Reply with exactly: ACK")
    resp = full[idx:] if idx >= 0 else ""
    print("RESPONSE:", resp[22:400].replace("\n", " | "))
    ctx.close()
