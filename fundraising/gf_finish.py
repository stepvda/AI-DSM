"""Dismiss the notice modal, retype the story, advance to review."""
from gf_session import edge_page, save, settle, shot
from pathlib import Path
import re

import gf_type_story as ts
from render_story import parse

HERE = Path(__file__).parent

with edge_page() as (ctx, page):
    print("URL:", page.url)
    # dismiss the "email address" modal if present
    for sel in ["button:has-text('Edit your story')", "button[aria-label='Close']"]:
        b = page.locator(sel).first
        if b.is_visible() if b.count() else False:
            b.click(); settle(page, 2000); print("dismissed modal via", sel); break
    page.keyboard.press("Escape"); page.wait_for_timeout(1000)

    blocks = list(parse((HERE / "campaign.md").read_text("utf8")))
    t = ts.Typer(page)
    t.ed.click(); page.wait_for_timeout(400)
    page.keyboard.press("Meta+a"); page.keyboard.press("Backspace"); page.wait_for_timeout(500)

    import time; t0 = time.time(); n = 0
    for kind, text in blocks:
        if kind == "title": continue
        n += 1
        if kind == "h2":
            t.bold_on(True); t.run(text); t.bold_on(False); t.enter()
        elif kind == "p":
            t.run(text); t.enter()
        elif kind == "ul":
            t.bullet_on(True)
            for item in text.split("\n"):
                t.run(item); t.enter()
            t.bullet_on(False); t.enter()
    stored = page.evaluate("() => document.querySelector('.ql-editor').innerText")
    html = page.evaluate("() => document.querySelector('.ql-editor').innerHTML")
    print(f"typed {len(stored)} chars in {time.time()-t0:.1f}s; lists={html.count('<ol')}")
    print("email present in story:", "stephane@stepvda.com" in stored)
    print("shot:", shot(page, "story-final"))

    page.click("button:has-text('Review')")
    settle(page, 7000)
    print("URL:", page.url)
    print("shot:", shot(page, "review2"))
    save(page, "review2")
    print(page.inner_text("body")[:1800])
