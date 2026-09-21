"""Render campaign.md into the shapes each destination needs.

  * story.html  -- Quill-compatible HTML for the GoFundMe story editor
  * story.txt   -- plain-text fallback, for verification and paste
  * site.html   -- the <section> fragment embedded in the website's main page
"""

from __future__ import annotations

import html
import re
from pathlib import Path

HERE = Path(__file__).parent
SRC = HERE / "campaign.md"

BOLD = re.compile(r"\*\*(.+?)\*\*")
ITALIC = re.compile(r"(?<!\*)\*([^*\n]+)\*(?!\*)")
URL = re.compile(r"(?<![\"'>=])(https?://[^\s<)]+)")


def inline(text: str) -> str:
    text = html.escape(text, quote=False)
    text = BOLD.sub(r"<strong>\1</strong>", text)
    text = ITALIC.sub(r"<em>\1</em>", text)
    text = URL.sub(r'<a href="\1" rel="noopener" target="_blank">\1</a>', text)
    return text


def parse(md: str):
    """Yield ('title'|'h2'|'p'|'li', text) in document order."""
    body = md.split("\n---\n", 1)[1] if md.startswith("---") else md
    if body.startswith("---"):
        body = body.split("---", 2)[-1]
    # strip the front-matter block if present
    body = re.sub(r"^---.*?\n---\n", "", md, flags=re.S)

    bullets: list[str] = []
    for raw in body.splitlines():
        line = raw.rstrip()
        if not line.strip():
            if bullets:
                yield "ul", "\n".join(bullets)
                bullets = []
            continue
        if line.startswith("# "):
            yield "title", line[2:].strip()
            continue
        if line.startswith("## "):
            if bullets:
                yield "ul", "\n".join(bullets)
                bullets = []
            yield "h2", line[3:].strip()
            continue
        if line.strip() == "---":
            if bullets:
                yield "ul", "\n".join(bullets)
                bullets = []
            continue
        if line.lstrip().startswith("- "):
            bullets.append(line.lstrip()[2:].strip())
            continue
        if bullets:
            yield "ul", "\n".join(bullets)
            bullets = []
        yield "p", line.strip()
    if bullets:
        yield "ul", "\n".join(bullets)


def to_quill(md: str) -> str:
    out: list[str] = []
    for kind, text in parse(md):
        if kind == "title":
            continue
        if kind == "h2":
            out.append(f"<p><strong>{inline(text)}</strong></p>")
        elif kind == "p":
            out.append(f"<p>{inline(text)}</p>")
        elif kind == "ul":
            items = "".join(f"<li>{inline(i)}</li>" for i in text.split("\n"))
            out.append(f"<ul>{items}</ul>")
    return "".join(out)


def to_text(md: str) -> str:
    lines: list[str] = []
    for kind, text in parse(md):
        if kind == "title":
            continue
        if kind == "h2":
            lines.append(f"\n{text.upper()}\n")
        elif kind == "p":
            lines.append(BOLD.sub(r"\1", text) + "\n")
        elif kind == "ul":
            for item in text.split("\n"):
                lines.append("  - " + BOLD.sub(r"\1", item))
            lines.append("")
    return "\n".join(lines).strip()


def to_site(md: str) -> str:
    """Body content for the website section, without the outer <section>."""
    out: list[str] = []
    for kind, text in parse(md):
        if kind == "title":
            continue
        if kind == "h2":
            out.append(f'      <h3>{inline(text)}</h3>')
        elif kind == "p":
            out.append(f"      <p>{inline(text)}</p>")
        elif kind == "ul":
            items = "\n".join(f"        <li>{inline(i)}</li>" for i in text.split("\n"))
            out.append(f"      <ul>\n{items}\n      </ul>")
    return "\n".join(out)


def main() -> None:
    md = SRC.read_text(encoding="utf8")
    title = next((t for k, t in parse(md) if k == "title"), "AI-DSM")

    quill = to_quill(md)
    (HERE / "story.html").write_text(quill, encoding="utf8")
    (HERE / "story.txt").write_text(to_text(md), encoding="utf8")
    (HERE / "site-body.html").write_text(to_site(md), encoding="utf8")

    print("title :", title, f"({len(title)} chars)")
    print("quill :", len(quill), "chars html")
    print("text  :", len(to_text(md)), "chars plain")
    print("blocks:", sum(1 for _ in parse(md)))


if __name__ == "__main__":
    main()
