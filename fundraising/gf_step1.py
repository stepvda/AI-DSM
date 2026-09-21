"""Inspect the create-flow category page DOM so selectors can be pinned."""

from __future__ import annotations

import json

from gf_session import dismiss_consent, edge_page, save, settle, shot

URL = "https://www.gofundme.com/create/fundraiser/category"


def main() -> None:
    with edge_page() as (ctx, page):
        page.goto(URL, wait_until="domcontentloaded", timeout=90_000)
        settle(page, 5000)
        dismiss_consent(page)
        settle(page, 1500)
        print("URL:", page.url)
        print("SHOT:", shot(page, "cat-01"))

        info = page.evaluate(
            """() => {
            const out = {selects: [], comboboxes: [], buttons: [], radios: [], inputs: []};
            document.querySelectorAll('select').forEach(s => out.selects.push({
                name: s.name, id: s.id, aria: s.getAttribute('aria-label'),
                opts: [...s.options].map(o => o.value + '|' + o.textContent.trim()).slice(0,30)
            }));
            document.querySelectorAll('[role=combobox]').forEach(e => out.comboboxes.push({
                tag: e.tagName, cls: (e.className||'').toString().slice(0,120),
                aria: e.getAttribute('aria-label'), text: e.textContent.trim().slice(0,80)
            }));
            document.querySelectorAll('input').forEach(i => out.inputs.push({
                type: i.type, name: i.name, id: i.id, ph: i.placeholder,
                aria: i.getAttribute('aria-label'),
                cls: (i.className||'').toString().slice(0,80)
            }));
            document.querySelectorAll('button, [role=radio], label').forEach(b => {
                const t = b.textContent.trim().replace(/\\s+/g,' ');
                if (!t || t.length > 60) return;
                out.buttons.push({tag: b.tagName, role: b.getAttribute('role'),
                    testid: b.getAttribute('data-testid'), cls: (b.className||'').toString().slice(0,90), t});
            });
            return out;
        }"""
        )
        for k, v in info.items():
            print(f"\n===== {k} ({len(v)}) =====")
            for item in v[:45]:
                print(json.dumps(item, ensure_ascii=False))

        save(page, "cat-01")


if __name__ == "__main__":
    main()
