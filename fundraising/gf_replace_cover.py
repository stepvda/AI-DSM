"""Replace the fundraiser cover with the 4:3 crop-safe artwork."""
from pathlib import Path
from gf_session import edge_page, save, settle, shot

EDIT = "https://www.gofundme.com/manage/aidsm-a-behavioural-safety-instrument-for-ai-systems/edit"
COVER = Path(__file__).parent / "assets" / "gofundme-cover-1200x900.jpg"

with edge_page() as (ctx, page):
    page.goto(EDIT, wait_until="domcontentloaded", timeout=90_000)
    settle(page, 8000)
    page.locator("button:has-text('Edit')").nth(2).click()
    settle(page, 6000)
    print("modal open:", page.locator("text=Edit media").count() > 0)
    print("visible file inputs:", page.locator("input[type=file]:visible").count())

    inputs = page.locator("input[type=file]")
    n = inputs.count()
    done = False
    for i in range(n):
        el = inputs.nth(i)
        try:
            if not el.is_visible():
                continue
            el.set_input_files(str(COVER))
            print(f"set file on visible input #{i}")
            done = True
            break
        except Exception as e:
            print(f"  input #{i}: {type(e).__name__}")
    if not done:
        raise SystemExit("no visible file input accepted the upload")

    settle(page, 10000)
    print("shot after upload:", shot(page, "cover-uploaded"))

    for label in ("Save", "Done", "Apply", "Continue"):
        b = page.locator(f"button:has-text('{label}')").first
        try:
            if b.count() and b.is_visible() and b.is_enabled():
                print("pressing", label)
                b.click(); settle(page, 7000); break
        except Exception:
            pass
    print("shot after editor:", shot(page, "cover-after-editor"))
    save(page, "cover-after-editor")
    print("text:", page.inner_text("body")[:400].replace("\n", " | "))
