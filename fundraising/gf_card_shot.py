"""Render the native GoFundMe card and check it against the reference layout."""
import json
from gf_session import edge_page, settle, shot

with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto("http://127.0.0.1:8788/index.html", wait_until="load", timeout=90_000)
    settle(page, 5000)
    print("embed.js on page:", page.evaluate(
        "() => document.querySelectorAll('script[src*=embed]').length"))
    print("iframe count:", page.locator("iframe").count())
    el = page.locator("#contact")
    el.scroll_into_view_if_needed(); settle(page, 1500)
    print("contact box:", el.bounding_box())
    page.locator(".gfm-card").screenshot(path="shots/native-card.png")
    el.screenshot(path="shots/contact-native.png")
    print("card text:", page.locator(".gfm-card").inner_text().replace("\n", " | "))
    print("logo loaded:", page.evaluate("""() => {
        const i = document.querySelector('.gfm-card-logo');
        return i ? {complete: i.complete, w: i.naturalWidth, h: i.naturalHeight} : null; }"""))
    print("cover loaded:", page.evaluate("""() => {
        const i = document.querySelector('.gfm-card-cover');
        return i ? {complete: i.complete, w: i.naturalWidth, h: i.naturalHeight} : null; }"""))
    print("shots: shots/native-card.png, shots/contact-native.png")
