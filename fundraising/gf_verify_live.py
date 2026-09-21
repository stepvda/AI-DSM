"""Confirm the fundraiser is live at its public URL."""
from gf_session import edge_page, save, settle, shot

PUBLIC = "https://www.gofundme.com/f/aidsm-a-behavioural-safety-instrument-for-ai-systems"

with edge_page() as (ctx, page):
    page.goto(PUBLIC, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 9000)
    print("URL  :", page.url)
    print("TITLE:", page.title())
    print("SHOT :", shot(page, "live-public"))
    save(page, "live-public")
    txt = page.inner_text("body")
    print("chars:", len(txt))
    for probe in ["€5,000,000", "AI-DSM", "What this is", "Forest", "Donate"]:
        print(f"  contains {probe!r}: {probe in txt}")
    print("---- first 700 chars ----")
    print(txt[:700])
