#!/usr/bin/env python3
"""build_paper.py — render the AI-DSM public paper to a 5-page A4 PDF.

The paper is authored as a single self-contained HTML file with print CSS
(paper/AI-DSM_Steam_Had_Inspectors_v1.0.html) and rendered by headless Chrome,
which is the only renderer on this machine that honours @page A4 geometry
exactly.  Figures are inline SVG in the house palette, so a change to a number
changes the chart and the sentence together.

Usage:  python3 build_paper.py [--open]
Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "paper", "AI-DSM_Steam_Had_Inspectors_v1.0.html")
OUT = os.path.join(ROOT, "AI-DSM_Steam_Had_Inspectors_v1.0.pdf")

CHROME = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]
EXPECTED_PAGES = 5


def chrome() -> str:
    for c in CHROME:
        if os.path.exists(c):
            return c
    raise SystemExit("No Chromium-family browser found; cannot render the PDF.")


def page_count(pdf: str) -> int:
    with open(pdf, "rb") as fh:
        blob = fh.read()
    # /Type /Page but not /Type /Pages
    return len(re.findall(rb"/Type\s*/Page[^s]", blob))


def main() -> int:
    if not os.path.exists(SRC):
        raise SystemExit(f"missing source: {SRC}")
    cmd = [
        chrome(), "--headless", "--disable-gpu", "--no-sandbox",
        "--allow-file-access-from-files", "--no-pdf-header-footer",
        "--virtual-time-budget=6000",
        f"--print-to-pdf={OUT}", f"file://{SRC}",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if not os.path.exists(OUT):
        sys.stderr.write(proc.stderr)
        raise SystemExit("render failed")
    n = page_count(OUT)
    size = os.path.getsize(OUT) / 1024
    flag = "OK" if n == EXPECTED_PAGES else f"!! expected {EXPECTED_PAGES}"
    print(f"wrote {OUT}  ({n} pages, {size:.0f} KB)  {flag}")
    if "--open" in sys.argv:
        subprocess.run(["open", OUT])
    return 0 if n == EXPECTED_PAGES else 1


if __name__ == "__main__":
    raise SystemExit(main())
