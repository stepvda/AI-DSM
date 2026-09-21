"""Diagnose why Cmd+V does not reach the Quill editor."""

from __future__ import annotations

import subprocess
from pathlib import Path

from gf_session import edge_page, shot

HERE = Path(__file__).parent
HTML = HERE / "story.html"


def main() -> None:
    subprocess.run(
        ["osascript", "-e",
         f'set the clipboard to (read (POSIX file "{HTML}") as «class HTML»)'],
        check=False, capture_output=True)
    subprocess.run(["osascript", "-e", "clipboard info"], capture_output=True)

    with edge_page() as (ctx, page):
        print("URL:", page.url)
        page.click(".ql-editor")
        page.wait_for_timeout(600)

        print("activeElement:", page.evaluate(
            "() => { const a=document.activeElement; return a ? a.tagName + '.' + (a.className||'') : 'none'; }"))

        page.evaluate(
            """() => {
            window.__pasteLog = [];
            document.addEventListener('paste', e => {
                const cd = e.clipboardData;
                window.__pasteLog.push({
                    target: e.target.tagName + '.' + (e.target.className||''),
                    types: cd ? [...cd.types] : null,
                    html: cd ? (cd.getData('text/html')||'').length : -1,
                    text: cd ? (cd.getData('text/plain')||'').length : -1,
                });
            }, true);
            document.addEventListener('keydown', e => {
                window.__pasteLog.push({key: e.key, meta: e.metaKey,
                    target: e.target.tagName + '.' + (e.target.className||'')});
            }, true);
        }"""
        )

        page.keyboard.press("Meta+v")
        page.wait_for_timeout(3000)

        print("log:", page.evaluate("() => window.__pasteLog.slice(0, 8)"))
        print("editor html now:", page.evaluate(
            "() => document.querySelector('.ql-editor').innerHTML.slice(0,100)"))
        print("shot:", shot(page, "paste-debug"))


if __name__ == "__main__":
    main()
