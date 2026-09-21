"""Type the campaign story into the Quill editor with real formatting.

Quill here is React-controlled and refuses both synthetic paste and HTML-only
clipboard payloads, so the story is typed with real keystrokes. Markdown markers
in the source become real formatting: ``**bold**`` uses the toolbar's Bold
button, ``*italic*`` uses Cmd+I, and list blocks use the Bullet list button.
"""

from __future__ import annotations

import argparse
import re
import time
from pathlib import Path

from gf_session import edge_page, save, shot
from render_story import parse

HERE = Path(__file__).parent
TITLE = "AI-DSM: a behavioural safety instrument for AI systems"

BOLD = 'button[aria-label="Bold"]'
BULLET = 'button[aria-label="Bullet list"]'
TOKEN = re.compile(r"(\*\*.+?\*\*|\*[^*\n]+?\*)")


def segments(line: str):
    """Split a line into (text, bold, italic) runs from its markdown markers."""
    out = []
    for part in TOKEN.split(line):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            out.append((part[2:-2], True, False))
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            out.append((part[1:-1], False, True))
        else:
            out.append((part, False, False))
    return out


class Typer:
    """Types into the editor, tracking format state so toggles stay in sync."""

    def __init__(self, page):
        self.page = page
        self.ed = page.locator(".ql-editor")
        self.bold = False
        self.italic = False
        self.bullet = False

    def _set(self, attr: str, want: bool, sel: str) -> None:
        if getattr(self, attr) == want:
            return
        self.page.click(sel)
        self.page.wait_for_timeout(140)
        setattr(self, attr, want)

    def bold_on(self, want: bool) -> None:
        self._set("bold", want, BOLD)

    def bullet_on(self, want: bool) -> None:
        self._set("bullet", want, BULLET)

    def italic_on(self, want: bool) -> None:
        if self.italic != want:
            self.page.keyboard.press("Meta+i")
            self.page.wait_for_timeout(120)
            self.italic = want

    def run(self, line: str) -> None:
        for text, b, i in segments(line):
            self.bold_on(b)
            self.italic_on(i)
            self.ed.press_sequentially(text, delay=0)
            self.italic_on(False)
            self.bold_on(False)

    def enter(self) -> None:
        self.page.keyboard.press("Enter")
        self.page.wait_for_timeout(110)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args()

    blocks = list(parse((HERE / "campaign.md").read_text("utf8")))

    with edge_page() as (ctx, page):
        print("URL:", page.url)
        if not page.input_value("#fund_name"):
            page.fill("#fund_name", TITLE)
            page.wait_for_timeout(600)
        print("title:", repr(page.input_value("#fund_name")))

        t = Typer(page)
        t.ed.click()
        page.wait_for_timeout(400)
        page.keyboard.press("Meta+a")
        page.keyboard.press("Backspace")
        page.wait_for_timeout(500)

        t0 = time.time()
        n = 0
        for kind, text in blocks:
            if kind == "title":
                continue
            n += 1
            if args.limit and n > args.limit:
                break
            if kind == "h2":
                t.bold_on(True)
                t.run(text)
                t.bold_on(False)
                t.enter()
            elif kind == "p":
                t.run(text)
                t.enter()
            elif kind == "ul":
                t.bullet_on(True)
                for item in text.split("\n"):
                    t.run(item)
                    t.enter()
                t.bullet_on(False)
                t.enter()
        dt = time.time() - t0

        stored = page.evaluate("() => document.querySelector('.ql-editor').innerText")
        html = page.evaluate("() => document.querySelector('.ql-editor').innerHTML")
        print(f"typed {len(stored)} chars in {dt:.1f}s")
        print("keeps <strong>:", "<strong>" in html)
        print("keeps <em>    :", "<em>" in html)
        print("keeps <li>    :", "<li>" in html)
        print("head:", stored[:160].replace("\n", " | "))
        print("tail:", stored[-160:].replace("\n", " | "))
        print("shot:", shot(page, "story-typed"))
        save(page, "story-typed")


if __name__ == "__main__":
    main()
