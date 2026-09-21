"""Open the social-share designs and look for the card in the reference image."""
import json
from gf_session import edge_page, save, settle, shot

URL = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/tasks/share"

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1200})
    page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    page.locator("text=Share on social media").first.click()
    settle(page, 9000)
    print("URL:", page.url)
    print("shot:", shot(page, "social-designs"))
    save(page, "social-designs")

    print("\n-- images on the page --")
    print(json.dumps(page.evaluate("""() => [...document.querySelectorAll('img')]
        .map(i => ({src:(i.currentSrc||i.src).slice(0,110),
                    wh:[Math.round(i.getBoundingClientRect().width),
                        Math.round(i.getBoundingClientRect().height)]}))
        .filter(o => o.wh[0] > 80).slice(0,10)"""), indent=1)[:1800])
    print("\n-- text --")
    print(page.inner_text("body")[:900].replace("\n", " | "))
