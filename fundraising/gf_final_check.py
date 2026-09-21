"""Final check of the card: visuals, responsiveness, and the no-data fallback."""
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    for w in (1440, 1024, 860, 480):
        page.set_viewport_size({"width": w, "height": 1000})
        page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
        settle(page, 4000)
        el = page.locator("#contact")
        el.scroll_into_view_if_needed(); settle(page, 1200)
        info = page.evaluate("""() => {
            const g = document.querySelector('.contact-grid');
            const copy = document.querySelector('.contact-copy').getBoundingClientRect();
            const card = document.querySelector('.contact-card').getBoundingClientRect();
            return {cols: getComputedStyle(g).gridTemplateColumns,
                    sideBySide: card.left >= copy.right - 4,
                    cardW: Math.round(card.width), cardH: Math.round(card.height),
                    btnML: [...new Set([...document.querySelectorAll('#contact .actions .btn')]
                              .map(b => getComputedStyle(b).marginLeft))]};
        }""")
        print(f"w={w:5d} card={info['cardW']}x{info['cardH']} side-by-side={info['sideBySide']} "
              f"cols={info['cols']:26s} btnML={info['btnML']}")
        if w == 1440:
            page.locator(".gfm-card").screenshot(path="shots/native-card-final.png")
            el.screenshot(path="shots/contact-final.png")
    print("card text:", page.locator(".gfm-card").inner_text().replace("\n", " | "))
    print("note lines:", page.evaluate("""() => {
        const n = document.querySelector('.gfm-card-note');
        return Math.round(n.getBoundingClientRect().height / parseFloat(getComputedStyle(n).lineHeight)); }"""))
