from gf_session import edge_page, save, settle, shot
with edge_page() as (ctx, page):
    page.click("button:has-text('Preview')")
    page.wait_for_timeout(6000)
    pages = ctx.pages
    print("open pages:", len(pages))
    target = pages[-1]
    settle(target, 6000)
    print("preview URL:", target.url)
    target.screenshot(path="shots/preview-top.png")
    print("shot: shots/preview-top.png")
    full = target.screenshot(path="shots/preview-full.png", full_page=True)
    print("full shot bytes:", len(full))
    save(target, "preview")
