"""Measure how the GoFundMe widget crops the fundraiser's cover image."""
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 6000)
    page.locator("#contact").scroll_into_view_if_needed()
    settle(page, 9000)
    fr = next(f for f in page.frames if "/widget/" in f.url)
    box = fr.evaluate("""() => {
        const out = {imgs: [], container: null};
        const emb = document.querySelector('.gfm-embed, [class*=embed]');
        if (emb) { const r = emb.getBoundingClientRect();
                   out.container = {w: Math.round(r.width), h: Math.round(r.height)}; }
        document.querySelectorAll('img').forEach(i => {
            const r = i.getBoundingClientRect();
            if (r.width < 40) return;
            out.imgs.push({
                src: (i.currentSrc || i.src).slice(0, 120),
                natural: [i.naturalWidth, i.naturalHeight],
                rendered: [Math.round(r.width), Math.round(r.height)],
                fit: getComputedStyle(i).objectFit,
                pos: getComputedStyle(i).objectPosition,
                cls: (i.className || '').toString().slice(0, 60),
            });
        });
        const logo = [...document.querySelectorAll('img,svg')].filter(e => {
            const s = ((e.currentSrc||e.src||'') + ' ' + (e.className||'') + ' ' + (e.getAttribute?.('alt')||'')).toLowerCase();
            return s.includes('logo') || s.includes('gofundme');
        }).map(e => ({tag: e.tagName, cls: (e.className||'').toString().slice(0,60),
                      alt: e.getAttribute?.('alt'),
                      src: ((e.currentSrc||e.src||'')).slice(0,110)}));
        return {...out, logo};
    }""")
    import json
    print(json.dumps(box, indent=1)[:2600])
    print("logo elements found:", len(box["logo"]))
    for l in box["logo"]:
        print("  ", l)
