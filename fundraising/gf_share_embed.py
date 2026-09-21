"""Find GoFundMe's own Embed/Share page and its widget preview."""
import json
from gf_session import edge_page, save, settle, shot

BASE = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1100})
    page.goto(BASE, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    links = page.evaluate("""() => [...document.querySelectorAll('a')]
        .map(a => ({t:(a.innerText||'').trim().replace(/\\s+/g,' ').slice(0,40), href:a.getAttribute('href')}))
        .filter(o => o.href && /manage\\//.test(o.href))""")
    seen = set()
    for l in links:
        k = l["href"]
        if k in seen: continue
        seen.add(k)
        print(" ", json.dumps(l))
