from gf_session import edge_page, settle
with edge_page() as (ctx, page):
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 4000)
    print("iframes:", page.evaluate("() => [...document.querySelectorAll('iframe')].map(f => ({src:(f.src||'').slice(0,90), cls:(f.className||'').slice(0,40)}))"))
    print("external scripts:", page.evaluate("() => [...document.querySelectorAll('script[src]')].map(s => s.src)"))
