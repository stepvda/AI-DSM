#!/usr/bin/env python3
"""build_all.py — orchestrate the two-pass build of every study document.

Pass A: build each document with an empty TOC to collect its heading list.
Pass B: rebuild with the full heading list (page numbers blank) so pagination
        already matches the final layout, convert to PDF and read off the page of
        every heading.
Pass C: rebuild with real page numbers baked into the Word TOC field result.
        Word and LibreOffice still treat the TOC as a live field and refresh it
        on demand.

Usage: python3 build_all.py [doc ...]     (default: proposal threepager ethics plan)
"""
from __future__ import annotations

import importlib
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
TMP = "/var/folders/dj/pq8btnnx2v0bckzvrzzn54m0000gn/T/kilo/pdfpass"
TMP = "/var/folders/dj/pq8btnnx2sv0bckzvrzzn54m0000gn/T/kilo/pdfpass"
SOFFICE = "/Applications/LibreOffice.app/Contents/MacOS/soffice"

DOCS = {
    "proposal": dict(module="build_proposal", key="proposal", cover_pages=1),
    "threepager": dict(module="build_3pager", key="threepager", cover_pages=0),
    "ethics": dict(module="build_ethics", key="ethics", cover_pages=1),
    "plan": dict(module="build_plan", key="plan", cover_pages=1),
}


def norm(s):
    return re.sub(r"\s+", " ", s).strip().casefold()


def to_pdf(docx_path):
    os.makedirs(TMP, exist_ok=True)
    out = os.path.join(TMP, os.path.basename(docx_path).replace(".docx", ".pdf"))
    if os.path.exists(out):
        os.remove(out)
    subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf",
                    "--outdir", TMP, docx_path],
                   check=True, capture_output=True, timeout=600)
    return out


def page_texts(pdf_path):
    """Per-page joined text of heading-sized elements only (font >= 14 px).

    pdftohtml reports font sizes; body text renders at 13 px (9.8 pt), callouts
    at 13, captions at 11, while Heading 1/2/3 render at 21/16/14 px.  Filtering
    by size isolates headings and therefore ignores TOC entry lines entirely.
    """
    try:
        xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", pdf_path],
                             check=True, capture_output=True, timeout=300
                             ).stdout.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return None
    sizes = dict(re.findall(r'<fontspec id="(\d+)" size="(\d+)"', xml))
    pages = []
    for chunk in re.split(r"<page\b", xml)[1:]:
        tops_with_dots = set()
        elements = []
        for m in re.finditer(r"<text ([^>]*)>(.*?)</text>", chunk, re.S):
            attrs, body = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
            top = re.search(r'top="(\d+)"', attrs)
            left = re.search(r'left="(\d+)"', attrs)
            elements.append((int(top.group(1)) if top else 0,
                             int(left.group(1)) if left else 0, attrs, body))
        for top, left, attrs, body in elements:
            b = body.strip()
            if len(b) > 20 and (b.count(".") + b.count("\u2026")) / len(b) > 0.6:
                tops_with_dots.add(top)
        cur = []
        for top, left, attrs, body in elements:
            if top in tops_with_dots:
                continue  # this is a TOC entry: its dot leader shares its top
            sm = re.search(r'font="(\d+)"', attrs)
            if sm and int(sizes.get(sm.group(1), "0")) >= 14 and body.strip():
                cur.append(body)
        pages.append(norm(" ".join(cur)))
    return pages


def locate(pages, heading, start_page):
    h = norm(heading)
    for i in range(start_page, len(pages)):
        if h in pages[i]:
            return i + 1  # 1-based absolute PDF page
    return None


def build_doc(key, pagemap):
    mod = importlib.import_module(DOCS[key]["module"])
    sys.argv = [sys.argv[0], "--pass", "2"]
    b, out = mod.build(pagemap)
    return b, out


def run(keys):
    for key in keys:
        info = DOCS[key]
        print(f"== {key}: pass A (collect headings)")
        b, out = build_doc(key, {})
        headings = [[lvl, txt] for lvl, txt in b._headings if txt.strip() != "Contents"]

        print(f"== {key}: pass B (stable pagination)")
        pagemap = {"toc": [[lvl, txt, None] for lvl, txt in headings]}
        b, out = build_doc(key, pagemap)
        pdf = to_pdf(out)
        pages = page_texts(pdf)
        offset = info["cover_pages"]
        start = offset  # TOC pages are excluded automatically (small font)
        entries = []
        found = 0
        for lvl, txt in headings:
            ap = locate(pages, txt, start)
            if ap is not None:
                found += 1
            entries.append([lvl, txt, (ap - offset) if ap else None])
        print(f"   located {found}/{len(headings)} headings ({len(pages)} pdf pages)")

        print(f"== {key}: pass C (final with page numbers)")
        pagemap = {"toc": entries}
        b, out = build_doc(key, pagemap)
        with open(os.path.join(DATA, f"pagemap_{key}.json"), "w") as f:
            json.dump(pagemap, f, indent=0)
        print(f"   wrote {out}")


if __name__ == "__main__":
    keys = sys.argv[1:] or list(DOCS.keys())
    run(keys)
