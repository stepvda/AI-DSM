"""Open the Media editor, replace the cover, save."""
import json
from pathlib import Path
from gf_session import edge_page, save, settle, shot

EDIT = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/edit"
COVER = Path(__file__).parent / "assets" / "gofundme-cover-1200x900.jpg"

with edge_page() as (ctx, page):
    page.goto(EDIT, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)

    # the Edit button in the Media row (after Title and Fundraising goal)
    row = page.locator("div,section,li").filter(has_text="Media").filter(
        has=page.locator("button:has-text('Edit')")).last
    print("media row candidates:", row.count())
    btn = page.locator("button:has-text('Edit')").nth(2)
    print("clicking Edit #3:", btn.is_visible())
    btn.click()
    settle(page, 6000)
    print("shot:", shot(page, "media-edit"))
    save(page, "media-edit")

    print("\n-- file inputs --")
    print(json.dumps(page.evaluate("""() => [...document.querySelectorAll('input[type=file]')]
        .map(i => ({accept: i.accept, cls: (i.className||'').slice(0,60), hidden: i.hidden}))"""), indent=1))
    print("\n-- buttons --")
    print(json.dumps(page.evaluate("""() => [...document.querySelectorAll('button')]
        .filter(b => b.getBoundingClientRect().width > 0)
        .map(b => b.innerText.trim().slice(0,40)).filter(Boolean)"""), indent=1)[:1400])
    print("\n-- text --")
    print(page.inner_text("body")[:800].replace("\n", " | "))
