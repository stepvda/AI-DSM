"""Explore the fundraiser edit page for the cover-photo control."""
import json
from gf_session import edge_page, save, settle, shot

EDIT = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/edit"

with edge_page() as (ctx, page):
    page.goto(EDIT, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    print("URL:", page.url)
    print("shot:", shot(page, "edit"))
    save(page, "edit")
    print("\n-- controls --")
    print(json.dumps(page.evaluate("""() => {
        const out=[];
        document.querySelectorAll('button,a[role=button],input[type=file],label').forEach(b=>{
            const t=(b.innerText||'').trim().replace(/\\s+/g,' ').slice(0,50);
            const r=b.getBoundingClientRect();
            if (r.width<1 && b.tagName!=='INPUT') return;
            out.push({tag:b.tagName, t, type:b.type||null,
                      aria:b.getAttribute('aria-label'),
                      cls:(b.className||'').toString().slice(0,44)});
        });
        return out.slice(0,40);
    }"""), indent=1)[:2500])
    print("\n-- text --")
    print(page.inner_text("body")[:900].replace("\n", " | "))
