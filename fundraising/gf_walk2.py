"""Walk steps 2 onward, dumping each screen. Never presses a publish control."""

from __future__ import annotations

import json
import sys

from gf_session import dismiss_consent, edge_page, save, settle, shot

GOAL = sys.argv[1] if len(sys.argv) > 1 else "5000000"
ZIP = sys.argv[2] if len(sys.argv) > 2 else "1190"

PUBLISH_WORDS = ("publish", "go live", "submit for review", "launch fundraiser")
SAFE_CONTINUE = ("continue", "next", "save", "save & continue", "done")


def controls(page) -> list[dict]:
    return page.evaluate(
        """() => {
        const out = [];
        document.querySelectorAll('input, select, textarea, button').forEach(b => {
            const t = b.textContent.trim().replace(/\\s+/g,' ');
            let opts = undefined;
            if (b.tagName === 'SELECT') opts = [...b.options].map(o => o.value+'|'+o.textContent.trim()).slice(0,40);
            out.push({tag: b.tagName, type: b.type, id: b.id, name: b.name,
                      ph: b.placeholder, aria: b.getAttribute('aria-label'),
                      disabled: b.disabled || undefined, opts,
                      cls: (b.className||'').toString().slice(0,55), t: t.slice(0,70)});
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
    print(page.inner_text("body")[:2000])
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
    print("!! no enabled forward control found")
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

        # step 2 -- goal
        page.wait_for_selector("#goal-form-input-goal", timeout=40_000)
        page.click("#goal-form-input-goal")
        page.fill("#goal-form-input-goal", GOAL)
        page.wait_for_timeout(800)
        # turn OFF automated goal setting so the ask stays fixed
        for i in range(page.locator("button.hrt-toggle-field-switch").count()):
            t = page.locator("button.hrt-toggle-field-switch").nth(i)
            cls = (t.get_attribute("class") or "")
            if "--on" in cls:
                print(">> disabling automated goal setting")
                t.click()
                page.wait_for_timeout(900)
        report(page, "g2-goal")
        if not advance(page):
            return

        for step in range(3, 7):
            report(page, f"g{step}")
            if not advance(page):
                print(f"stopped at step {step}")
                return


if __name__ == "__main__":
    main()
