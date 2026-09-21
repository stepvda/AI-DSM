"""Render the official GoFundMe embed and report what it produces."""
from gf_session import edge_page, save, settle, shot

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1200, "height": 1000})
    page.goto("http://127.0.0.1:8777/", wait_until="load", timeout=60_000)
    settle(page, 10000)
    print("URL:", page.url)
    print("iframe count:", page.locator("iframe").count())
    print("frames:", [f.url[:110] for f in page.frames])
    html = page.evaluate("() => document.querySelector('.gfm-embed').innerHTML.slice(0,600)")
    print("container html:", html)
    print("shot:", shot(page, "embed-test"))
    save(page, "embed-test")
    print("body text:", page.inner_text("body")[:400].replace("\n", " | "))
