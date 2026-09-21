"""Retype the whole story using focus-based keystrokes (no actionability waits)."""
import time
from pathlib import Path

from gf_session import edge_page, save, settle, shot
from render_story import parse
from gf_type_story import BOLD, BULLET, segments

HERE = Path(__file__).parent
TITLE = "AI-DSM: a behavioural safety instrument for AI systems"


class KbTyper:
    def __init__(self, page):
        self.page = page
        self.bold = False
        self.italic = False
        self.bullet = False

    def focus(self):
        for _ in range(3):
            if self.page.evaluate(
                "() => (document.activeElement||{}).className && String(document.activeElement.className).includes('ql-editor')"
            ):
                return
            self.page.click(".ql-editor")
            self.page.wait_for_timeout(300)

    def _toggle(self, sel, want, attr):
        if getattr(self, attr) == want:
            return
        self.page.click(sel)
        self.page.wait_for_timeout(150)
        setattr(self, attr, want)

    def run(self, line):
        for text, b, i in segments(line):
            self._toggle(BOLD, b, "bold")
            if self.italic != i:
                self.page.keyboard.press("Meta+i")
                self.page.wait_for_timeout(120)
                self.italic = i
            self.page.keyboard.type(text, delay=0)
            if i:
                self.page.keyboard.press("Meta+i")
                self.italic = False
            if b:
                self._toggle(BOLD, False, "bold")

    def enter(self):
        self.page.keyboard.press("Enter")
        self.page.wait_for_timeout(90)


with edge_page() as (ctx, page):
    page.set_default_timeout(120_000)
    print("URL:", page.url)
    if not page.input_value("#fund_name"):
        page.fill("#fund_name", TITLE)
        page.wait_for_timeout(600)

    t = KbTyper(page)
    t.focus()
    page.keyboard.press("Meta+a")
    page.keyboard.press("Backspace")
    page.wait_for_timeout(600)

    blocks = [b for b in parse((HERE / "campaign.md").read_text("utf8")) if b[0] != "title"]
    t0 = time.time()
    for kind, text in blocks:
        t.focus()
        if kind == "h2":
            t._toggle(BOLD, True, "bold"); t.run(text); t._toggle(BOLD, False, "bold"); t.enter()
        elif kind == "p":
            t.run(text); t.enter()
        elif kind == "ul":
            t._toggle(BULLET, True, "bullet")
            for item in text.split("\n"):
                t.focus(); t.run(item); t.enter()
            t._toggle(BULLET, False, "bullet"); t.enter()

    stored = page.evaluate("() => document.querySelector('.ql-editor').innerText")
    html = page.evaluate("() => document.querySelector('.ql-editor').innerHTML")
    print(f"typed {len(stored)} chars in {time.time()-t0:.1f}s")
    print("strong:", html.count("<strong>"), "| lists:", html.count("<ol"), "| links:", html.count("<a "))
    print("email present:", "stephane@stepvda.com" in stored)
    print("tail:", stored[-160:].replace("\n", " | "))
    print("shot:", shot(page, "story-final"))
    save(page, "story-final")

    page.click("button:has-text('Review')")
    settle(page, 8000)
    print("URL:", page.url)
    print("shot:", shot(page, "review2"))
    save(page, "review2")
    print(page.inner_text("body")[:2200])
