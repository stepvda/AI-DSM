from gf_session import edge_page, shot
URL = "file:///Users/nstephane/Dev/AI-DSM/index.html"
with edge_page() as (ctx, page):
    page.set_viewport_size({"width": 1440, "height": 1000})
    page.goto(URL, wait_until="load", timeout=60_000)
    page.wait_for_timeout(2500)
    el = page.locator("#fund-banner")
    print("banner found:", el.count())
    print("box:", el.bounding_box())
    el.scroll_into_view_if_needed()
    page.wait_for_timeout(1000)
    el.screenshot(path="shots/site-fund-banner.png")
    print("shot: shots/site-fund-banner.png")
    print("text:", el.inner_text().replace("\n", " | "))
    # banner must sit below contact and above the footer
    order = page.evaluate("""() => {
        const ids = [...document.querySelectorAll('main section')].map(s => s.id);
        return {sections: ids.slice(-3),
                bannerBelowContact: document.getElementById('contact').compareDocumentPosition(
                    document.getElementById('fund-banner')) & Node.DOCUMENT_POSITION_FOLLOWING ? true : false,
                footerAfter: document.querySelector('footer').compareDocumentPosition(
                    document.getElementById('fund-banner')) & Node.DOCUMENT_POSITION_FOLLOWING ? true : false};
    }""")
    print("order:", order)
