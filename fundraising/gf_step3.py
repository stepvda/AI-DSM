"""Step 3: continue past category, map the following wizard screens."""

from __future__ import annotations

import json
import sys

from gf_session import dismiss_consent, edge_page, save, settle, shot

ZIP = sys.argv[1] if len(sys.argv) > 1 else "1000"


def probes(page) -> list[dict]:
    return page.evaluate(
        """() => {
        const out = [];
        document.querySelectorAll('input, select, textarea, button, [role=radio], [role=button]').forEach(b => {
            const t = b.textContent.trim().replace(/\\s+/g,' ');
            out.push({tag: b.tagName, type: b.type, id: b.id, name: b.name,
                      ph: b.placeholder, aria: b.getAttribute('aria-label'),
                      checked: b.checked === true ? true : undefined,
                      cls: (b.className||'').toString().slice(0,60), t: t.slice(0,60)});
        });
        return out;
    }"""
    )


def report(page, tag: str) -> None:
    print("=" * 72)
    print("URL   :", page.url)
    print("TITLE :", page.title())
    print("SHOT  :", shot(page, tag))
    save(page, tag)
    print("---- text ----")
    print(page.inner_text("body")[:2200])
    print("---- controls ----")
    for item in probes(page):
        print(json.dumps(item, ensure_ascii=False))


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
        page.wait_for_timeout(1200)
        page.click("button:has-text('Continue')")
        settle(page, 5000)
        report(page, "step3-next")

        for i in range(2):
            nxt = page.locator("button:has-text('Continue')").last
            if nxt.is_visible():
                nxt.click()
                settle(page, 5000)
                report(page, f"step3-next{i + 2}")


if __name__ == "__main__":
    main()
