from gf_session import edge_page, save, settle, shot
import time
URL = "https://www.gofundme.com/create/fundraiser/story/0b490a62-80f2-44be-bfb8-0d98d2759dc7"
with edge_page() as (ctx, page):
    page.set_default_timeout(120_000)
    t0 = time.time()
    page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 6000)
    print("reloaded in %.1fs" % (time.time()-t0))
    print("title:", repr(page.input_value("#fund_name")))
    txt = page.evaluate("() => document.querySelector('.ql-editor').innerText")
    print("story chars after reload:", len(txt))
    # measure editor responsiveness
    page.click(".ql-editor")
    page.wait_for_timeout(400)
    page.keyboard.press("Meta+a"); page.keyboard.press("Backspace")
    page.wait_for_timeout(600)
    t0 = time.time()
    page.keyboard.type("The quick brown fox jumps over the lazy dog. " * 10, delay=0)
    print("typed 460 chars in %.2fs" % (time.time()-t0))
    val = page.evaluate("() => document.querySelector('.ql-editor').innerText.length")
    print("editor now holds:", val)
    print("shot:", shot(page, "reload"))
