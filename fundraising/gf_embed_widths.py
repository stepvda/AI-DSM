"""Find the container width that gives the stacked widget layout."""
import re
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1100})
    page.goto("http://127.0.0.1:8777/", wait_until="load", timeout=60_000)
    settle(page, 9000)
    page.evaluate("""() => {
        const box = document.querySelector('.box');
        const holder = document.createElement('div');
        holder.id = 'sizer';
        holder.style.cssText = 'margin:0 auto;background:#fff;';
        const emb = document.querySelector('.gfm-embed');
        holder.appendChild(emb);
        box.appendChild(holder);
    }""")
    for w in (360, 400, 440, 480, 560, 640):
        page.evaluate("(w) => { document.getElementById('sizer').style.width = w + 'px'; }", w)
        page.wait_for_timeout(2500)
        el = page.locator("#sizer")
        box = el.bounding_box()
        el.screenshot(path=f"shots/embed-w{w}.png")
        frame = page.frames[-1]
        try:
            txt = frame.inner_text("body")[:200].replace("\n", " | ")
        except Exception as e:
            txt = f"<{e}>"
        print(f"w={w:4d} rendered_h={box['height']:6.0f}  {txt[:150]}")
