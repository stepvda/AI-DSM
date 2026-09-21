"""Insert the story into the live Quill editor, trying several strategies."""

from __future__ import annotations

from pathlib import Path

from gf_session import edge_page, save, settle, shot

HERE = Path(__file__).parent
HTML = (HERE / "story.html").read_text("utf8")
TEXT = (HERE / "story.txt").read_text("utf8")


def probe(page) -> dict:
    return page.evaluate(
        """() => {
        const ed = document.querySelector('.ql-editor');
        if (!ed) return {found: false};
        const cont = ed.closest('.ql-container') || ed.parentElement;
        const keys = Object.keys(cont).filter(k => /quill/i.test(k));
        return {
            found: true,
            html: ed.innerHTML.slice(0, 120),
            length: ed.innerHTML.length,
            containerKeys: keys,
            hasQuillGlobal: typeof window.Quill !== 'undefined',
            hasQuillProp: !!cont.__quill,
            proto: Object.getOwnPropertyNames(cont).slice(0, 12),
        };
    }"""
    )


def try_paste_event(page) -> str:
    return page.evaluate(
        """([html, text]) => {
        const ed = document.querySelector('.ql-editor');
        if (!ed) return 'no editor';
        ed.focus();
        const dt = new DataTransfer();
        dt.setData('text/html', html);
        dt.setData('text/plain', text);
        const ev = new Event('paste', {bubbles: true, cancelable: true});
        Object.defineProperty(ev, 'clipboardData', {value: dt});
        const target = ed.closest('.ql-container') || ed;
        const handled = !target.dispatchEvent(ev);
        return 'dispatched handled=' + handled + ' len=' + ed.innerHTML.length;
    }""",
        [HTML, TEXT],
    )


def try_quill_api(page) -> str:
    return page.evaluate(
        """(html) => {
        const ed = document.querySelector('.ql-editor');
        const cont = ed.closest('.ql-container') || ed.parentElement;
        const q = cont.__quill;
        if (!q) return 'no __quill on container';
        try {
            q.clipboard.dangerouslyPasteHTML(0, html);
            return 'dangerouslyPasteHTML ok len=' + ed.innerHTML.length;
        } catch (e) { return 'api error: ' + e.message; }
    }""",
        HTML,
    )


def main() -> None:
    with edge_page() as (ctx, page):
        print("URL:", page.url)
        before = probe(page)
        print("before:", before)

        if not before.get("found"):
            print("editor not present on this page")
            return

        if before.get("hasQuillProp"):
            print("quill api:", try_quill_api(page))
            page.wait_for_timeout(2000)

        if probe(page)["length"] < 200:
            print("paste  :", try_paste_event(page))
            page.wait_for_timeout(2500)

        after = probe(page)
        print("after :", after)
        body = page.evaluate("() => document.querySelector('.ql-editor').innerText")
        print("plain text chars:", len(body))
        print("keeps bold:", page.evaluate(
            "() => document.querySelector('.ql-editor').innerHTML.includes('<strong>')"))
        print("keeps list:", page.evaluate(
            "() => document.querySelector('.ql-editor').innerHTML.includes('<li>')"))
        save(page, "story-filled")
        print("shot:", shot(page, "story-filled"))


if __name__ == "__main__":
    main()
