#!/usr/bin/env python3
"""export_paper_figures.py — render the paper's inline SVG figures to PNG.

The paper's source of truth is the HTML file: every figure is hand-authored SVG
living inside it, so a number can never drift between the chart and the sentence
beside it.  The .docx build needs raster copies of those same figures, and this
script produces them by pulling each <svg> out of the HTML, re-rendering it
standalone in headless Chrome at print resolution, and writing a PNG.

Output: paper/figures/figNN.png  (plus a manifest of sizes)
Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "paper", "AI-DSM_Steam_Had_Inspectors_v1.0.html")
OUTDIR = os.path.join(ROOT, "paper", "figures")
SCRATCH = os.path.join(OUTDIR, "_tmp")

# figure ids in document order, after skipping the hero starfield
NAMES = ["fig01_output", "fig02_safetylag", "fig03_coverage", "fig04_catalogue",
         "fig05_method", "fig06_heatmap", "fig06b_ranking", "fig07_layers",
         "fig08_chain", "fig09_cost"]

RENDER_WIDTH = 1900          # px at scale 1; Chrome then doubles it
SCALE = 2                    # ~300 dpi for a 160 mm placement

SHELL = """<!doctype html><html lang="en"><head><meta charset="utf-8"><style>
@font-face{{font-family:'AvNextCond';src:local('Avenir Next Condensed')}}
*{{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
html,body{{margin:0;padding:0;background:#fff}}
svg{{display:block;width:{w}px;height:auto}}
.fs{{font-family:'Avenir Next Condensed','Avenir Next',sans-serif;font-size:5.9pt;font-weight:600;letter-spacing:.05em}}
.fsm{{font-family:'Avenir Next Condensed','Avenir Next',sans-serif;font-size:5.2pt;font-weight:600;letter-spacing:.06em}}
.fl{{font-family:'Avenir Next Condensed','Avenir Next',sans-serif;font-size:7.4pt;font-weight:700;letter-spacing:.03em}}
</style></head><body>{svg}</body></html>"""

CHROME = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def chrome() -> str:
    for c in CHROME:
        if os.path.exists(c):
            return c
    raise SystemExit("No Chromium-family browser found.")


def main() -> int:
    html = open(SRC).read()
    svgs = re.findall(r"<svg\b.*?</svg>", html, re.S)
    # drop the hero starfield, which is decoration rather than a figure
    svgs = [s for s in svgs if 'class="stars"' not in s]
    if len(svgs) != len(NAMES):
        raise SystemExit(f"expected {len(NAMES)} figures, found {len(svgs)}")

    os.makedirs(SCRATCH, exist_ok=True)
    manifest = {}
    for name, svg in zip(NAMES, svgs):
        vb = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
        vw, vh = float(vb.group(1)), float(vb.group(2))
        w = RENDER_WIDTH
        h = round(w * vh / vw)
        page = os.path.join(SCRATCH, name + ".html")
        png = os.path.join(OUTDIR, name + ".png")
        with open(page, "w") as fh:
            fh.write(SHELL.format(w=w, svg=svg))
        subprocess.run([
            chrome(), "--headless", "--disable-gpu", "--no-sandbox",
            "--hide-scrollbars", "--default-background-color=00000000",
            f"--force-device-scale-factor={SCALE}",
            f"--window-size={w},{h}", f"--screenshot={png}", f"file://{page}",
        ], capture_output=True, text=True)
        if not os.path.exists(png):
            raise SystemExit(f"render failed for {name}")
        manifest[name] = {"aspect": round(vw / vh, 4), "px": [w * SCALE, h * SCALE]}
        print(f"  {name:22s} {vw:.0f}x{vh:.0f}  ->  {w*SCALE}x{h*SCALE}px")

    with open(os.path.join(OUTDIR, "manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=1)
    print(f"wrote {len(manifest)} figures to {OUTDIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
