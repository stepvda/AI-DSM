"""Step 2: pick country + category, surface the subcategory options."""

from __future__ import annotations

import json

from gf_session import dismiss_consent, edge_page, save, settle, shot

URL = "https://www.gofundme.com/create/fundraiser/category"
ZIP = "1000"  # Brussels; overwritten once the real postcode is confirmed


def probes(page) -> list[dict]:
    return page.evaluate(
        """() => {
        const out = [];
        document.querySelectorAll('input[type=radio], button, [role=radio], a').forEach(b => {
            const t = b.textContent.trim().replace(/\\s+/g,' ');
            if (!t || t.length > 70) return;
            out.push({tag: b.tagName, id: b.id, name: b.name,
                      aria: b.getAttribute('aria-label'),
                      href: b.getAttribute('href'),
                      cls: (b.className||'').toString().slice(0,70), t});
        });
        return out;
    }"""
    )


def main() -> None:
    with edge_page() as (ctx, page):
        page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
        settle(page, 5000)
        dismiss_consent(page)
        settle(page, 1500)

        page.select_option("select#country", "BE")
        page.wait_for_timeout(1200)
        page.fill("input#zip", ZIP)
        page.wait_for_timeout(600)

        print("--- after country=BE zip=%s ---" % ZIP)
        print("SHOT:", shot(page, "cat-02"))

        # select Education
        page.click("input[name=categoryId][aria-label='Education']", force=True)
        page.wait_for_timeout(2500)
        print("SHOT:", shot(page, "cat-03-education"))
        save(page, "cat-03-education")

        print("\n===== controls after choosing Education =====")
        for item in probes(page):
            print(json.dumps(item, ensure_ascii=False))
        print("\n===== visible text =====")
        print(page.inner_text("body")[:2500])


if __name__ == "__main__":
    main()
