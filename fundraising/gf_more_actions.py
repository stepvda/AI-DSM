"""Open the gallery thumbnail's More actions menu."""
import json
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    print("modal open:", page.locator("text=Edit media").count() > 0)
    if page.locator("text=Edit media").count() == 0:
        page.goto("https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/edit",
                  wait_until="domcontentloaded", timeout=90_000)
        settle(page, 8000)
        page.locator("button:has-text('Edit')").nth(2).click()
        settle(page, 6000)

    page.locator("button[aria-label='More actions']").first.click()
    settle(page, 3000)
    print("shot:", shot(page, "more-actions"))
    print(json.dumps(page.evaluate("""() => {
        const out=[];
        document.querySelectorAll('[role=menuitem], [role=menu] li, [role=menu] button, [role=menu] a, ul[role] li, .hrt-menu button, .hrt-menu a').forEach(b=>{
            out.push({tag:b.tagName, t:(b.innerText||'').trim().slice(0,50), role:b.getAttribute('role')});
        });
        if (!out.length) {
            document.querySelectorAll('button, a, li').forEach(b=>{
                const t=(b.innerText||'').trim();
                const r=b.getBoundingClientRect();
                if (t && r.width>10 && r.top>700 && r.top<1050) out.push({tag:b.tagName, t:t.slice(0,50), role:b.getAttribute('role'), top:Math.round(r.top)});
            });
        }
        return out;
    }"""), indent=1)[:2000])
