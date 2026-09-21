"""Inspect the Share task page for an Embed option and preview."""
import json
from gf_session import edge_page, save, settle, shot

URL = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/tasks/share"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1100})
    page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    print("URL:", page.url)
    print("shot:", shot(page, "share-page"))
    save(page, "share-page")
    print("\n-- iframes/embeds --")
    print(page.evaluate("() => [...document.querySelectorAll('iframe')].map(f=>f.src.slice(0,120))"))
    print("gfm-embed present:", page.locator(".gfm-embed").count())
    print("embed.js present:", page.evaluate("() => !!document.querySelector('script[src*=embed.js]')"))
    print("\n-- buttons --")
    print(json.dumps(page.evaluate("""() => [...document.querySelectorAll('button,a')]
        .filter(b => b.getBoundingClientRect().width>0)
        .map(b => (b.innerText||'').trim().replace(/\\s+/g,' ').slice(0,38)).filter(Boolean)"""), indent=1)[:1600])
    print("\n-- text --")
    print(page.inner_text("body")[:1200].replace("\n", " | "))
