"""Create the AI-DSM GoFundMe campaign from the checked-in campaign source.

Fills all five wizard steps from ``campaign.md`` and stops on the review screen.
Publishing is opt-in: pass ``--publish`` to press the final button. Without it
the run leaves a complete, unpublished draft.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from gf_session import dismiss_consent, edge_page, save, settle, shot

HERE = Path(__file__).parent
META = dict(
    re.findall(r"^(\w+):\s*(.+?)\s*$", (HERE / "campaign.md").read_text("utf8").split("---")[1], re.M)
)
COVER = HERE / str(META["cover"]).strip('"')
TITLE = str(META["title"]).strip('"')
GOAL = str(META["goal_eur"])
ZIP = str(META["postcode"]).strip('"')
COUNTRY = str(META["country"])
CATEGORY = str(META["category"])
QUILL_HTML = (HERE / "story.html").read_text("utf8")

PUBLISH_WORDS = ("publish", "go live", "launch fundraiser")


def forward(page, *, allow_publish: bool = False) -> bool:
    for i in range(page.locator("button").count()):
        b = page.locator("button").nth(i)
        try:
            if not b.is_visible() or not b.is_enabled():
                continue
            label = (b.inner_text() or "").strip()
        except Exception:
            continue
        low = label.lower()
        if any(w in low for w in PUBLISH_WORDS) and not allow_publish:
            print(f"   [guard] not pressing {label!r}")
            continue
        if low.startswith(("continue", "next", "review")) or (
            allow_publish and any(w in low for w in PUBLISH_WORDS)
        ):
            print(f"   -> {label}")
            b.click()
            settle(page, 5500)
            return True
    return False


def fill_quill(page) -> str:
    """Insert the story HTML into the Quill editor and return what it stored."""
    page.wait_for_selector(".ql-editor", state="attached", timeout=40_000)
    page.click(".ql-editor")
    page.wait_for_timeout(400)
    page.evaluate(
        """(html) => {
            const ed = document.querySelector('.ql-editor');
            ed.focus();
            const sel = window.getSelection();
            const r = document.createRange();
            r.selectNodeContents(ed);
            sel.removeAllRanges();
            sel.addRange(r);
            document.execCommand('insertHTML', false, html);
            ed.dispatchEvent(new Event('input', {bubbles: true}));
        }""",
        QUILL_HTML,
    )
    page.wait_for_timeout(2500)
    return page.evaluate("() => document.querySelector('.ql-editor').innerHTML")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true",
                    help="press the final publish control (default: stop at review)")
    args = ap.parse_args()

    with edge_page() as (ctx, page):
        # ---- step 0: category -------------------------------------------------
        page.goto("https://www.gofundme.com/create/fundraiser/category",
                  wait_until="domcontentloaded", timeout=90_000)
        settle(page, 5500)
        dismiss_consent(page)
        settle(page, 1200)
        page.select_option("select#country", COUNTRY)
        page.wait_for_timeout(900)
        page.fill("input#zip", ZIP)
        page.wait_for_timeout(400)
        page.click(f"label:has-text('{CATEGORY}')")
        page.wait_for_timeout(900)
        print("step 0: country=%s postcode=%s category=%s" % (COUNTRY, ZIP, CATEGORY))
        forward(page)

        # ---- step 1: beneficiary ---------------------------------------------
        page.wait_for_selector("input[name=beneficiaryType]", state="attached", timeout=40_000)
        page.click("label:has-text('Yourself')")
        page.wait_for_timeout(900)
        print("step 1: beneficiary=Yourself")
        forward(page)

        # ---- step 2: goal ------------------------------------------------------
        page.wait_for_selector("#goal-form-input-goal", timeout=40_000)
        page.click("#goal-form-input-goal")
        page.fill("#goal-form-input-goal", GOAL)
        page.wait_for_timeout(800)
        for i in range(page.locator("button.hrt-toggle-field-switch").count()):
            t = page.locator("button.hrt-toggle-field-switch").nth(i)
            if "--on" in (t.get_attribute("class") or ""):
                t.click()
                page.wait_for_timeout(700)
                print("step 2: automated goal setting disabled")
        got = page.input_value("#goal-form-input-goal")
        print(f"step 2: goal field reads {got!r}")
        forward(page)

        # ---- step 3: media -----------------------------------------------------
        page.wait_for_selector("input[type=file]", state="attached", timeout=40_000)
        page.locator("input[type=file]").first.set_input_files(str(COVER))
        settle(page, 9000)
        if page.locator("button:has-text('Save')").first.is_visible():
            page.locator("button:has-text('Save')").first.click()
            settle(page, 6000)
        print("step 3: cover =", COVER.name, shot(page, "create-3-media"))
        forward(page)

        # ---- step 4: title + story --------------------------------------------
        page.wait_for_selector("#fund_name", timeout=40_000)
        page.fill("#fund_name", TITLE)
        page.wait_for_timeout(700)
        stored = fill_quill(page)
        print("step 4: title =", repr(page.input_value("#fund_name")))
        print(f"step 4: story stored {len(stored)} chars of html")
        print("step 4: story keeps bold:", "<strong>" in stored)
        print("step 4: story keeps lists:", "<ul>" in stored or "<ol>" in stored)
        save(page, "create-4-story")
        print("shot:", shot(page, "create-4-story"))

        if not forward(page):
            print("!! could not advance past the story step")
            return

        # ---- step 5: review ----------------------------------------------------
        settle(page, 4000)
        print("\n=== REVIEW SCREEN ===")
        print("URL :", page.url)
        save(page, "create-5-review")
        print("shot:", shot(page, "create-5-review"))
        print(page.inner_text("body")[:2500])

        if args.publish:
            print("\n*** --publish requested; pressing the final control ***")
            if forward(page, allow_publish=True):
                settle(page, 8000)
                print("URL after publish:", page.url)
                save(page, "create-6-published")
                print("shot:", shot(page, "create-6-published"))
        else:
            print("\nDraft left unpublished at the review step.")


if __name__ == "__main__":
    main()
