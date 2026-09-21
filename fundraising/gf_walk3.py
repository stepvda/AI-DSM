"""Walk media -> step 4 -> step 5, dumping each screen. Stops before publish."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from gf_session import dismiss_consent, edge_page, save, settle, shot

HERE = Path(__file__).parent
COVER = HERE / "assets" / "gofundme-cover-1200x675.jpg"
GOAL = "5000000"
ZIP = "1190"

PUBLISH_WORDS = ("publish", "go live", "submit for review", "launch fundraiser")
SAFE_CONTINUE = ("continue", "next", "save", "done", "review")


def controls(page) -> list[dict]:
    return page.evaluate(
        """() => {
        const out = [];
        document.querySelectorAll('input, select, textarea, button').forEach(b => {
            const t = b.textContent.trim().replace(/\\s+/g,' ');
            let opts = undefined;
            if (b.tagName === 'SELECT') opts = [...b.options].map(o => o.value+'|'+o.textContent.trim()).slice(0,30);
            out.push({tag: b.tagName, type: b.type, id: b.id, name: b.name,
                      ph: b.placeholder, aria: b.getAttribute('aria-label'),
                      disabled: b.disabled || undefined, opts,
                      cls: (b.className||'').toString().slice(0,50), t: t.slice(0,70)});
        });
        return out;
    }"""
    )


def report(page, tag: str) -> None:
    print("\n" + "=" * 74)
    print("URL   :", page.url)
    print("SHOT  :", shot(page, tag))
    save(page, tag)
    print("---- text ----")
    print(page.inner_text("body")[:2200])
    print("---- controls ----")
    for item in controls(page):
        print(json.dumps(item, ensure_ascii=False))


def advance(page) -> bool:
    for i in range(page.locator("button").count()):
        b = page.locator("button").nth(i)
        try:
            if not b.is_visible() or not b.is_enabled():
                continue
            label = (b.inner_text() or "").strip().lower()
        except Exception:
            continue
        if any(w in label for w in PUBLISH_WORDS):
            print(f"!! refusing publish control: {label!r}")
            return False
        if any(label.startswith(w) for w in SAFE_CONTINUE):
            print(f">> pressing {label!r}")
            b.click()
            settle(page, 5000)
            return True
    print("!! no enabled forward control")
    return False


def main() -> None:
    with edge_page() as (ctx, page):
        page.goto("https://www.gofundme.com/create/fundraiser/category",
                  wait_until="domcontentloaded", timeout=90_000)
        settle(page, 5000)
        dismiss_consent(page)
        settle(page, 1200)

        page.select_option("select#country", "BE")
        page.wait_for_timeout(900)
        page.fill("input#zip", ZIP)
        page.wait_for_timeout(500)
        page.click("label:has-text('Education')")
        page.wait_for_timeout(1000)
        page.click("button:has-text('Continue')")
        settle(page, 5000)

        page.click("label:has-text('Yourself')")
        page.wait_for_timeout(900)
        advance(page)

        page.wait_for_selector("#goal-form-input-goal", timeout=40_000)
        page.click("#goal-form-input-goal")
        page.fill("#goal-form-input-goal", GOAL)
        page.wait_for_timeout(800)
        for i in range(page.locator("button.hrt-toggle-field-switch").count()):
            t = page.locator("button.hrt-toggle-field-switch").nth(i)
            if "--on" in (t.get_attribute("class") or ""):
                t.click()
                page.wait_for_timeout(800)
        advance(page)

        # media step -- upload the cover
        page.wait_for_selector("input[type=file]", state="attached", timeout=40_000)
        page.locator("input[type=file]").first.set_input_files(str(COVER))
        settle(page, 9000)
        report(page, "m3-media")
        if not advance(page):
            return

        for step in range(4, 8):
            report(page, f"m{step}")
            if not advance(page):
                print(f"stopped at step {step}")
                return


if __name__ == "__main__":
    main()
