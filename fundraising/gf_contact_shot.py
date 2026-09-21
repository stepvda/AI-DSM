import sys
from gf_session import edge_page, settle, shot
out = sys.argv[1] if len(sys.argv) > 1 else "contact-before"
with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 5000)
    el = page.locator("#contact")
    el.scroll_into_view_if_needed(); settle(page, 1500)
    el.screenshot(path=f"shots/{out}.png")
    print("shot:", f"shots/{out}.png", "box:", el.bounding_box())
    print("wrap display:", page.evaluate(
        "() => getComputedStyle(document.querySelector('#contact .wrap')).display"))
    print("actions box:", page.evaluate(
        "() => { const a=document.querySelector('#contact .actions'); const r=a.getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }"))
    print("btn margins:", page.evaluate(
        "() => [...document.querySelectorAll('#contact .actions .btn')].map(b => getComputedStyle(b).marginLeft)"))
