"""Return to the review screen, press Launch fundraiser, verify the public page."""
from gf_session import edge_page, save, settle, shot

REVIEW = "https://www.gofundme.com/create/fundraiser/review/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.goto(REVIEW, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    print("review URL:", page.url)
    print("shot:", shot(page, "prelaunch"))

    # sanity-check the draft before going public
    txt = page.inner_text("body")
    for probe in ["€5,000,000", "AI-DSM: a behavioural safety instrument for AI systems",
                  "1190 - Forest", "Education"]:
        print(f"  contains {probe!r}: {probe in txt}")

    btn = page.locator("button:has-text('Launch fundraiser')").first
    print("launch button visible:", btn.is_visible())
    btn.click()
    settle(page, 15000)
    print("after :", page.url)
    print("shot:", shot(page, "launched"))
    save(page, "launched")
    print("---- text ----")
    print(page.inner_text("body")[:1800])
