#!/usr/bin/env python3
"""Stage the public website into _site/, the only folder Netlify publishes.

    python3 website/scripts/stage_site.py

The repository holds far more than the website: contact lists, outreach
notes, experiment runbooks, transcripts and working files. None of it may be
served. This script starts from the site's entry pages, follows every local
reference they make (links, images, video, the PDF viewer's data attributes,
CSS url(), the web manifest's icons) and copies exactly those files into
_site/, keeping their paths so every page-relative link still works.

A file is published only if a page points at it. Anything under a private
path below stops the build, so a page that links to private material by
mistake fails loudly instead of publishing it.

Standard library only: Netlify runs this as the build command (netlify.toml).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "_site"
BASE_URL = "https://ai.stepvda.com"

ENTRY = [
    "index.html",
    "robots.txt",
    "sitemap.xml",
    "site.webmanifest",
]
# Pages the build writes; staged even if no other page links to them yet.
ENTRY_GLOBS = ["website/*.html", "website/results/*.html"]
# Whole folders that are site assets by nature.
ASSET_DIRS = ["website/assets", "brand/logo"]

PRIVATE = re.compile(
    r"(^|/)("
    r"contact_list_work|sct_work|fundraising|grants|internship|UA_internship"
    r"|SCT_Transcripts|large_files|website/scripts"
    r")(/|$)"
    r"|contact_list|outreach_backlog|(^|/)\.|CLAUDE\.md$|\.(py|pyc|jsonl|log|tsv)$",
    re.IGNORECASE,
)
# Files that are public despite matching the pattern above.
PRIVATE_EXCEPT = {"site.webmanifest"}

REF_ATTRS = {"href", "src", "poster", "data-pdf", "data-docx"}
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "#")


class Refs(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[str] = []
        self._style = False
        self.css: list[str] = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if not value:
                continue
            if name == "content":
                # <meta content> is mostly prose; only absolute site URLs (og:image) count.
                if value.startswith(BASE_URL + "/"):
                    self.refs.append(value)
            elif name in REF_ATTRS:
                self.refs.append(value)
            elif name in ("srcset", "imagesrcset"):
                self.refs += [part.strip().split(" ")[0] for part in value.split(",") if part.strip()]
            elif name == "style":
                self.css.append(value)
        self._style = tag == "style"

    def handle_endtag(self, tag):
        if tag == "style":
            self._style = False

    def handle_data(self, data):
        if self._style:
            self.css.append(data)


def css_refs(text: str) -> list[str]:
    return re.findall(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)", text)


def resolve(ref: str, page: Path) -> Path | None:
    """Map a reference made by `page` to a repository file, or None if external."""
    ref = ref.strip()
    if not ref or ref.startswith(SKIP_SCHEMES):
        return None
    if ref.startswith(BASE_URL):
        ref = ref[len(BASE_URL):] or "/"
    parts = urlsplit(ref)
    if parts.scheme or parts.netloc:
        return None
    path = unquote(parts.path)
    if not path:
        return None
    if path.startswith("/"):
        target = ROOT / path.lstrip("/")
    else:
        target = page.parent / path
    target = Path(os.path.normpath(target))
    try:
        target.relative_to(ROOT)
    except ValueError:
        return None
    try:
        if target.is_dir():
            target = target / "index.html"
    except OSError:
        return None
    return target


def collect() -> tuple[set[Path], list[str]]:
    files: set[Path] = set()
    missing: list[str] = []
    queue = [ROOT / p for p in ENTRY]
    for pattern in ENTRY_GLOBS:
        queue += sorted(ROOT.glob(pattern))
    for folder in ASSET_DIRS:
        queue += sorted(p for p in (ROOT / folder).rglob("*") if p.is_file() and not p.name.startswith("."))

    while queue:
        path = queue.pop()
        if path in files:
            continue
        if not path.is_file():
            missing.append(str(path.relative_to(ROOT)))
            continue
        files.add(path)
        suffix = path.suffix.lower()
        refs: list[str] = []
        if suffix in (".html", ".htm"):
            parser = Refs()
            parser.feed(path.read_text(encoding="utf-8", errors="replace"))
            refs = parser.refs + [r for block in parser.css for r in css_refs(block)]
        elif suffix == ".css":
            refs = css_refs(path.read_text(encoding="utf-8", errors="replace"))
        elif suffix == ".webmanifest":
            data = json.loads(path.read_text(encoding="utf-8"))
            refs = [icon["src"] for icon in data.get("icons", [])]
            refs += [data.get("start_url", "")]
        elif path.name == "robots.txt":
            refs = re.findall(r"(?im)^sitemap:\s*(\S+)", path.read_text(encoding="utf-8"))
        elif path.name == "sitemap.xml":
            refs = re.findall(r"<loc>([^<]+)</loc>", path.read_text(encoding="utf-8"))
        for ref in refs:
            target = resolve(ref, path)
            if target is not None and target not in files:
                queue.append(target)
    return files, sorted(set(missing))


def place(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)  # no second copy of the films on disk
    except OSError:
        shutil.copy2(src, dst)


def main() -> int:
    files, missing = collect()
    rel = sorted(str(p.relative_to(ROOT)) for p in files)

    blocked = [r for r in rel if PRIVATE.search(r) and r not in PRIVATE_EXCEPT]
    if blocked:
        print("stage_site: refusing to publish private paths that a page links to:", file=sys.stderr)
        for r in blocked:
            print(f"  {r}", file=sys.stderr)
        return 1

    if OUT.exists():
        if OUT.parent != ROOT or OUT.name != "_site":
            raise SystemExit(f"stage_site: unexpected output folder {OUT}")
        shutil.rmtree(OUT)
    OUT.mkdir()
    for r in rel:
        place(ROOT / r, OUT / r)

    size = sum((ROOT / r).stat().st_size for r in rel)
    print(f"stage_site: {len(rel)} files, {size / 1_048_576:.1f} MB -> {OUT.relative_to(ROOT)}/")
    for m in missing:
        print(f"stage_site: warning: linked but not in the checkout: {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
