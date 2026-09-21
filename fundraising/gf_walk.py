"""Walk the five-step create wizard, dumping each screen.

Guarded: it refuses to press anything that would publish the fundraiser, so
this can be run for reconnaissance without going live.
"""

from __future__ import annotations

import json
import sys

from gf_session import dismiss_consent, edge_page, save, settle, shot

ZIP = sys.argv[1] if len(sys.argv) > 1 else "1190"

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
    print(page.inner_text("body")[:1800])
    print("---- controls ----")
    for item in controls(page):
        print(json.dumps(item, ensure_ascii=False))


def advance(page) -> bool:
    """Press the wizard's forward button. Never presses a publish control."""
    btns = page.locator("button[type=submit], button")
    for i in range(btns.count()):
        b = btns.nth(i)
        try:
            if not b.is_visible() or not b.is_enabled():
                continue
            label = (b.inner_text() or "").strip().lower()
        except Exception:
            continue
        if any(w in label for w in PUBLISH_WORDS):
            print(f"!! refusing to press publish control: {label!r}")
            return False
        if any(label.startswith(w) for w in SAFE_CONTINUE):
            print(f">> pressing {label!r}")
            b.click()
            settle(page, 4500)
            return True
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

        # Step 1 of 5 -- beneficiary type
        page.click("label:has-text('Yourself')")
        page.wait_for_timeout(900)
        report(page, "w1-types")
        if not advance(page):
            print("stopped at step 1")
            return

        for step in range(2, 7):
            report(page, f"w{step}")
            if not advance(page):
                print(f"stopped at step {step}")
                return


if __name__ == "__main__":
    main()
