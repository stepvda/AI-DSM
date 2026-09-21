"""Open GoFundMe's Website widget panel and read its preview + code."""
import json
from gf_session import edge_page, save, settle, shot

URL = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/tasks/share"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1200})
    page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    page.locator("text=Share on social media").first.click()
    settle(page, 8000)
    print("clicking Website widget")
    page.locator("text=Website widget").first.click()
    settle(page, 10000)
    print("shot:", shot(page, "website-widget"))
    save(page, "website-widget")

    print("\n-- textarea/input values (the embed code) --")
    print(json.dumps(page.evaluate("""() => {
        const out = [];
        document.querySelectorAll('textarea, input[type=text], code, pre').forEach(e => {
            const v = e.value || e.innerText || '';
            if (v.includes('embed') || v.includes('gofundme.com/f/')) out.push(v.trim().slice(0, 400));
        });
        return out;
    }"""), indent=1)[:2000])

    print("\n-- gfm-embed containers --")
    print(json.dumps(page.evaluate("""() => [...document.querySelectorAll('.gfm-embed')]
        .map(e => e.getAttribute('data-url'))"""), indent=1))
    print("\n-- page text --")
    print(page.inner_text("body")[:1000].replace("\n", " | "))
