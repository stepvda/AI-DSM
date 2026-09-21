"""Compare GoFundMe's Large/Medium/Small previews and the code each emits."""
import json, re
from gf_session import edge_page, save, settle, shot

URL = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/tasks/share"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1200})
    page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    page.locator("text=Share on social media").first.click(); settle(page, 8000)
    page.locator("text=Website widget").first.click(); settle(page, 9000)

    for size in ("Large", "Medium", "Small"):
        page.locator(f"button:has-text('{size}'), [role=tab]:has-text('{size}'), label:has-text('{size}')").first.click()
        settle(page, 6000)
        code = page.evaluate("""() => {
            const t = [...document.querySelectorAll('textarea,input,code,pre')]
                .map(e => e.value || e.innerText || '').find(v => v.includes('data-url'));
            return t ? t.trim().replace(/\\s+/g,' ') : null; }""")
        m = re.search(r'/widget/(\w+)', code or "")
        # the preview card region
        prev = page.evaluate("""() => {
            const el = [...document.querySelectorAll('div')].find(d => {
                const t = d.innerText || '';
                return /raised of|goal/.test(t) && t.length < 220 && d.getBoundingClientRect().width > 150;
            });
            return el ? {t: el.innerText.replace(/\\s+/g,' ').slice(0,200),
                        w: Math.round(el.getBoundingClientRect().width),
                        h: Math.round(el.getBoundingClientRect().height)} : null; }""")
        print(f"{size:7s} code=/widget/{m.group(1) if m else '?'}  preview={json.dumps(prev)}")
        page.locator("text=Website widget").first.click() if False else None
        el = page.locator("div").filter(has_text="Choose your widget size").last
        shot(page, f"widget-preview-{size.lower()}")
