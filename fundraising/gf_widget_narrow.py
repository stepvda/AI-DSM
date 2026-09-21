"""Render the live widget very narrow, hunting for the preview's stacked layout."""
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 900, "height": 900})
    page.goto("http://127.0.0.1:8777/", wait_until="load", timeout=60_000)
    settle(page, 9000)
    page.evaluate("""() => {
        const emb = document.querySelector('.gfm-embed');
        const h = document.createElement('div');
        h.id = 'sizer'; h.style.cssText = 'margin:0 auto;background:#fff;width:420px';
        h.appendChild(emb); document.querySelector('.box').appendChild(h);
    }""")
    for w in (280, 300, 320, 360, 420, 520, 640, 800):
        page.evaluate("(w) => { document.getElementById('sizer').style.width = w + 'px'; }", w)
        page.wait_for_timeout(2600)
        fr = next(f for f in page.frames if "/widget/" in f.url)
        txt = fr.inner_text("body").replace("\n", " | ")
        has_raised = "raised of" in txt.lower()
        box = page.locator("#sizer").bounding_box()
        print(f"w={w:4d} h={box['height']:5.0f} raised_of={has_raised}  {txt[:110]}")
        if has_raised:
            page.locator("#sizer").screenshot(path=f"shots/narrow-{w}.png")
