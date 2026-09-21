"""Verify the GoFundMe embed renders on the real home page."""
from gf_session import edge_page, save, settle, shot

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1100})
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 6000)
    print("page title:", page.title())
    print("iframes on page:", page.locator("iframe").count())
    print("frames:", [f.url[:100] for f in page.frames])

    el = page.locator("#fund-embed")
    print("embed section:", el.count(), "| box:", el.bounding_box())
    el.scroll_into_view_if_needed()
    settle(page, 9000)
    el.screenshot(path="shots/site-fund-embed.png")
    print("shot: shots/site-fund-embed.png")

    for f in page.frames:
        if "/widget/" in f.url:
            try:
                print("widget text:", f.inner_text("body")[:220].replace(chr(10), " | "))
                print("widget size:", f.evaluate("() => [innerWidth, innerHeight]"))
            except Exception as e:
                print("<frame err>", e)
    print("section order:", page.evaluate(
        "() => [...document.querySelectorAll('main section')].map(s=>s.id).slice(-3)"))
