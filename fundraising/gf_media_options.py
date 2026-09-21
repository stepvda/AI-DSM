"""Inspect the media modal: thumbnails, their menus, and available actions."""
import json
from gf_session import edge_page, save, settle, shot

EDIT = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/edit"

with edge_page() as (ctx, page):
    print("URL now:", page.url)
    if page.locator("text=Edit media").count() == 0:
        page.goto(EDIT, wait_until="domcontentloaded", timeout=90_000)
        settle(page, 8000)
        page.locator("button:has-text('Edit')").nth(2).click()
        settle(page, 6000)
    print("modal open:", page.locator("text=Edit media").count() > 0)

    print("\n-- modal buttons --")
    print(json.dumps(page.evaluate("""() => {
        const out=[];
        document.querySelectorAll('button, [role=button]').forEach(b => {
            const r = b.getBoundingClientRect();
            if (r.width < 2 || r.top > 1000) return;
            const t=(b.innerText||'').trim().replace(/\\s+/g,' ').slice(0,40);
            out.push({t, aria:b.getAttribute('aria-label'),
                      cls:(b.className||'').toString().slice(0,50),
                      top:Math.round(r.top), left:Math.round(r.left)});
        });
        return out;
    }"""), indent=1)[:2400])

    print("\n-- images in modal --")
    print(json.dumps(page.evaluate("""() => [...document.querySelectorAll('img')]
        .filter(i => { const r=i.getBoundingClientRect(); return r.width>60 && r.width<200; })
        .map(i => ({src:(i.currentSrc||i.src).slice(0,100),
                    size:[Math.round(i.getBoundingClientRect().width), Math.round(i.getBoundingClientRect().height)]}))"""), indent=1)[:1500])
