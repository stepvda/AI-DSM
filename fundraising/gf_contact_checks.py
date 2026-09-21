"""Verify the contact section across widths."""
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    for w in (1440, 1024, 860, 480):
        page.set_viewport_size({"width": w, "height": 1000})
        page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
        settle(page, 6000)
        el = page.locator("#contact")
        el.scroll_into_view_if_needed()
        settle(page, 7000)
        box = el.bounding_box()
        info = page.evaluate("""() => {
            const g = document.querySelector('.contact-grid');
            const copy = document.querySelector('.contact-copy').getBoundingClientRect();
            const emb = document.querySelector('.contact-embed').getBoundingClientRect();
            const btns = [...document.querySelectorAll('#contact .actions .btn')]
                .map(b => getComputedStyle(b).marginLeft);
            return {cols: getComputedStyle(g).gridTemplateColumns,
                    copyRight: Math.round(copy.right), embLeft: Math.round(emb.left),
                    embW: Math.round(emb.width), btnMargins: [...new Set(btns)]};
        }""")
        side_by_side = info["embLeft"] >= info["copyRight"] - 4
        print(f"w={w:5d} h={box['height']:5.0f} cols={info['cols']:28s} "
              f"embW={info['embW']:4d} side-by-side={side_by_side} btnML={info['btnMargins']}")
        el.screenshot(path=f"shots/contact-w{w}.png")
    print("shots written")
