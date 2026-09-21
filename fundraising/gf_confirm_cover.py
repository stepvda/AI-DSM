"""Confirm the photo editor, close the modal, verify the featured image."""
from gf_session import edge_page, save, settle, shot

with edge_page() as (ctx, page):
    print("editor open:", page.locator("text=Edit your photo").count() > 0)
    save_btn = page.locator("text=Edit your photo").locator("xpath=ancestor::*[1]").locator("button:has-text('Save')").first
    if page.locator("text=Edit your photo").count():
        page.locator("button:has-text('Save')").first.click()
        settle(page, 8000)
        print("clicked Save in editor")
    print("shot:", shot(page, "cover-confirmed"))

    # close the Edit media modal, retrying if a transient overlay swallows the click
    for attempt in range(4):
        if page.locator("text=Edit media").count() == 0:
            break
        try:
            page.locator("button[aria-label='Close dialog']").first.click(timeout=6000)
            settle(page, 5000)
            print(f"closed modal (attempt {attempt})")
        except Exception as e:
            print(f"  attempt {attempt}: {type(e).__name__}")
            page.keyboard.press("Escape")
            settle(page, 3000)
    print("modal still open:", page.locator("text=Edit media").count() > 0)
    print("URL:", page.url)
    print("shot:", shot(page, "edit-final"))
    save(page, "edit-final")
    print("featured img:", page.evaluate("""() => {
        const i = document.querySelector('[class*=media_preview] img, [class*=media-preview] img, [class*=featured] img');
        return i ? (i.currentSrc||i.src).slice(0,140) : 'not found'; }"""))
