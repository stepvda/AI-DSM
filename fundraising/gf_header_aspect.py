"""Measure the cover box on the fundraiser page and in the widget."""
import json
from gf_session import edge_page, settle

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1100})
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    out = page.evaluate("""() => {
        const res = [];
        document.querySelectorAll('img').forEach(i => {
            const r = i.getBoundingClientRect();
            if (r.width < 120) return;
            res.push({natural:[i.naturalWidth,i.naturalHeight],
                      rendered:[Math.round(r.width),Math.round(r.height)],
                      ratio:+(r.width/r.height).toFixed(3),
                      src:(i.currentSrc||i.src).slice(0,140)});
        });
        return res;
    }""")
    print("== large images on the fundraiser page ==")
    for o in out[:6]:
        print(json.dumps(o))
    print("\n== requested cloudfront/derivative sizes ==")
    for o in out[:6]:
        import re
        m = re.search(r'/(\d+)x(\d+)/', o["src"])
        if m:
            w, h = int(m.group(1)), int(m.group(2))
            print(f"  proxy {w}x{h} ratio {w/h:.3f}  (page shows {o['rendered']} ratio {o['ratio']})")
