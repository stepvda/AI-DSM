"""Find the media-edit entry point in the fundraiser manager."""
import json
from gf_session import edge_page, save, settle, shot

MANAGE = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.goto(MANAGE, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    print("URL:", page.url)
    print("shot:", shot(page, "manage"))
    links = page.evaluate("""() => [...document.querySelectorAll('a')]
        .map(a => ({t: a.innerText.trim().replace(/\\s+/g,' ').slice(0,44), href: a.getAttribute('href')}))
        .filter(o => o.t && /edit|media|photo|update|settings|share/i.test(o.t + ' ' + (o.href||'')))""")
    print("edit-ish links:")
    for l in links[:18]:
        print("  ", json.dumps(l))
    save(page, "manage")
    print("\ntext:", page.inner_text("body")[:700].replace("\n", " | "))
