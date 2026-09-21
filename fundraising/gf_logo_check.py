from gf_session import edge_page, settle
with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 6000)
    page.locator("#contact").scroll_into_view_if_needed()
    settle(page, 10000)
    fr = next(f for f in page.frames if "/widget/" in f.url)
    res = fr.evaluate("""() => {
        const out = {logoImgs: [], svgUse: 0};
        document.querySelectorAll('img').forEach(i => {
            const s = ((i.currentSrc||i.src)||'').toLowerCase();
            const r = i.getBoundingClientRect();
            if (s.includes('logo') || s.includes('gofundme')) out.logoImgs.push({src: s.slice(0,90)});
            if (r.width > 0 && r.top > 330) out[`img@${Math.round(r.top)}`] = [Math.round(r.width), Math.round(r.height)];
        });
        document.querySelectorAll('svg').forEach(s => { if (s.getBoundingClientRect().width > 40) out.svgUse++; });
        return out;
    }""")
    print(res)
    # does the rendered card contain the wordmark pixels? check bottom-right band
    box = page.locator(".contact-embed iframe").bounding_box()
    print("iframe box:", box)
