"""Probe the story step: editor element, current state, draft persistence."""

from __future__ import annotations

import json
import sys

from gf_session import dismiss_consent, edge_page, save, settle, shot

DRAFT = sys.argv[1] if len(sys.argv) > 1 else "0b490a62-80f2-44be-bfb8-0d98d2759dc7"


def main() -> None:
    with edge_page() as (ctx, page):
        page.goto(f"https://www.gofundme.com/create/fundraiser/story/{DRAFT}",
                  wait_until="domcontentloaded", timeout=90_000)
        settle(page, 6000)
        dismiss_consent(page)
        settle(page, 2000)
        print("URL  :", page.url)
        print("SHOT :", shot(page, "story-probe"))
        save(page, "story-probe")

        info = page.evaluate(
            """() => {
            const out = {editable: [], title: null, textarea: []};
            document.querySelectorAll('[contenteditable]').forEach(e => out.editable.push({
                tag: e.tagName, ce: e.getAttribute('contenteditable'),
                cls: (e.className||'').toString().slice(0,90),
                id: e.id, role: e.getAttribute('role'),
                aria: e.getAttribute('aria-label'),
                dataAttrs: [...e.attributes].map(a=>a.name).filter(n=>n.startsWith('data-')).slice(0,8),
                html: e.innerHTML.slice(0, 200),
                text: e.innerText.slice(0, 120)
            }));
            const t = document.querySelector('#fund_name');
            if (t) out.title = {value: t.value, ph: t.placeholder};
            document.querySelectorAll('textarea').forEach(e => out.textarea.push({
                id: e.id, name: e.name, ph: e.placeholder,
                val: e.value.slice(0,100)
            }));
            return out;
        }"""
        )
        print(json.dumps(info, indent=2, ensure_ascii=False)[:3000])

        print("\n---- visible text ----")
        print(page.inner_text("body")[:900])


if __name__ == "__main__":
    main()
