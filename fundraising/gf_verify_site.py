from gf_session import edge_page, shot
URL = "file:///Users/nstephane/Dev/AI-DSM/index.html"
with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto(URL, wait_until="load", timeout=60_000)
    page.wait_for_timeout(2500)
    el = page.locator("#fund")
    print("fund section found:", el.count())
    print("bounding box:", el.bounding_box())
    el.scroll_into_view_if_needed()
    page.wait_for_timeout(1200)
    el.screenshot(path="shots/site-fund-section.png")
    print("shot: shots/site-fund-section.png")
    print("hero CTA first:", page.locator(".hero-cta a").first.inner_text())
    print("nav items:", page.locator("#site-nav a").all_inner_texts())
    txt = el.inner_text()
    print("---- section text ----")
    print(txt[:1400])
