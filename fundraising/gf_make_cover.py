"""Set the uploaded 4:3 artwork as the fundraiser's cover photo."""
from gf_session import edge_page, save, settle, shot

EDIT = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/edit"

with edge_page() as (ctx, page):
    page.goto(EDIT, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    page.locator("button:has-text('Edit')").nth(2).click()   # Media row
    settle(page, 6000)
    print("modal open:", page.locator("text=Edit media").count() > 0)
    print("shots in gallery:", page.locator("button[aria-label='More actions']").count())

    opened = False
    for attempt in range(4):
        menu_item = page.locator("text=Make cover photo").first
        if menu_item.count() and menu_item.is_visible():
            opened = True
            break
        page.locator("button[aria-label='More actions']").first.click()
        settle(page, 2500)
        print(f"  attempt {attempt}: menu opened?",
              page.locator("text=Make cover photo").first.is_visible()
              if page.locator("text=Make cover photo").count() else False)

    if not opened:
        raise SystemExit("could not open the thumbnail menu")

    print("clicking 'Make cover photo'")
    page.locator("text=Make cover photo").first.click()
    settle(page, 10000)
    print("shot:", shot(page, "cover-set"))

    close = page.locator("button[aria-label='Close dialog']").first
    if close.count() and close.is_visible():
        close.click()
        settle(page, 7000)
        print("modal closed")
    print("shot:", shot(page, "edit-after-cover"))
    save(page, "edit-after-cover")
    print("featured now:", page.evaluate("""() => {
        const i = document.querySelector('[class*=media-preview] img, [class*=featured] img');
        return i ? (i.currentSrc||i.src).slice(0,120) : null; }"""))
