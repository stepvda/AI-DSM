"""Verify the new cover in the fundraiser header and in the site's widget."""
import re
from gf_session import edge_page, settle, shot

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1100})
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    src = page.evaluate("""() => {
        const i = [...document.querySelectorAll('img')].find(i => i.getBoundingClientRect().width > 400);
        return i ? (i.currentSrc || i.src) : null; }""")
    print("header cover src:", src)
    m = re.search(r'/(\d+)x(\d+)/.*?/(\d+)_(\d+)_\w+\.jpg', src or "")
    print("  proxy size:", m.groups()[:2] if m else "?")
    print("shot:", shot(page, "live-header-new"))

    # now the widget as the site serves it
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 6000)
    page.locator("#contact").scroll_into_view_if_needed()
    settle(page, 10000)
    fr = next(f for f in page.frames if "/widget/" in f.url)
    wsrc = fr.evaluate("""() => {
        const i = document.querySelector('img');
        return i ? {src: i.currentSrc || i.src,
                    natural: [i.naturalWidth, i.naturalHeight],
                    rendered: [Math.round(i.getBoundingClientRect().width),
                               Math.round(i.getBoundingClientRect().height)]} : null; }""")
    print("widget cover:", wsrc)
    print("shot:", shot(page, "widget-new-cover"))
    el = page.locator(".contact-embed")
    el.screenshot(path="shots/widget-card-new.png")
    print("card shot: shots/widget-card-new.png")
