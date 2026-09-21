"""Find where the public page exposes the amount raised."""
import json, re
from gf_session import edge_page, save, settle, shot

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    print("URL:", page.url)

    # 1. JSON-LD
    ld = page.evaluate("""() => [...document.querySelectorAll('script[type="application/ld+json"]')]
        .map(s => s.textContent)""")
    print("json-ld blocks:", len(ld))
    for b in ld:
        try:
            d = json.loads(b)
        except Exception:
            continue
        s = json.dumps(d)
        if "mount" in s.lower() or "amount" in s.lower() or "offer" in s.lower():
            print("  relevant:", s[:900])

    # 2. any globals carrying the fundraiser payload
    print("\n-- window globals --")
    print(page.evaluate("""() => {
        const out=[];
        for (const k of Object.keys(window)) {
            try {
                const v = window[k];
                if (v && typeof v === 'object') {
                    const s = JSON.stringify(v);
                    if (s && s.length < 400000 && /current_amount|amount_raised|goal_amount|"raised"/.test(s)) out.push(k);
                }
            } catch(e){}
        }
        return out.slice(0,12);
    }"""))

    # 3. data attributes / text near the progress area
    print("\n-- progress-ish elements --")
    print(page.evaluate("""() => {
        const out=[];
        document.querySelectorAll('[class*=progress], [class*=Progress], [class*=amount], [class*=Amount], [data-testid*=progress]').forEach(e=>{
            const t=e.innerText ? e.innerText.trim().replace(/\\n/g,' | ').slice(0,120) : '';
            if (t) out.push({cls:(e.className||'').toString().slice(0,70), t});
        });
        return out.slice(0,12);
    }"""))
    save(page, "amount-probe")
