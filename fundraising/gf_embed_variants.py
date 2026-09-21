from gf_session import edge_page, settle, shot
with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1500, "height": 1200})
    page.goto("http://127.0.0.1:8777/variants.html", wait_until="load", timeout=60_000)
    settle(page, 12000)
    print("iframes:", page.locator(".gfm-embed iframe").count())
    for name in ("large", "medium", "small"):
        el = page.locator(f"#c-{name}")
        try:
            b = el.bounding_box()
            el.screenshot(path=f"shots/wv-{name}.png")
            print(f"{name:7s} h={b['height']:6.0f}")
        except Exception as e:
            print(f"{name:7s} error {e}")
        for f in page.frames:
            if f"/widget/{name}" in f.url:
                try:
                    print(f"        text: {f.inner_text('body')[:180].replace(chr(10),' | ')}")
                except Exception as e:
                    print(f"        <{e}>")
    print("shot:", shot(page, "widget-variants"))
