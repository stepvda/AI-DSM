from gf_session import edge_page, save, settle, shot
import json
with edge_page() as (ctx, page):
    print("URL:", page.url)
    print("SHOT:", shot(page, "review-top"))
    print("--- buttons ---")
    print(json.dumps(page.evaluate("""() => {
        const out=[];
        document.querySelectorAll('button, a[role=button]').forEach(b=>{
            const r=b.getBoundingClientRect();
            out.push({t:b.innerText.trim().slice(0,50), disabled:!!b.disabled,
                      vis: r.width>0 && r.height>0, cls:(b.className||'').toString().slice(0,50)});
        });
        return out;
    }"""), indent=1)[:2200])
    print("--- tail of page text ---")
    print(page.inner_text("body")[-1200:])
