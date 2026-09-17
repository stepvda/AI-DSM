#!/usr/bin/env python3
"""build_paper_docx_v11.py — the Word edition of the v1.1 public paper.

Reads the same block stream (paper_content_v11.py) and the same figures
(paper_figures_v11.py) as the PDF renderer, so the two editions cannot drift.
Figures are rasterised from the SVG at three times print resolution; the grid
becomes borderless fixed-width tables; every 'page' block is a page break.

Usage:  python3 build_paper_docx_v11.py [--pdf]
Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paper_content_v11 as C                                   # noqa: E402
import paper_figures_v11 as F                                   # noqa: E402
from paper_docx_kit import (CREAM, DIM, GOLD, GOLDINK, GREEN, MUTED, NAVY,  # noqa: E402
                            ROSE, RULE, SANS, SERIF, TINT, TINT2, WHITE, _el, borders,
                            cell_pad, fixed_layout, keep_together, no_borders,
                            para_border, rich, shade, spacing)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(ROOT, ".."))
FIGDIR = os.path.join(ROOT, "paper", "v11", "figures")
LOGO = os.path.join(REPO, "brand", "logo", "aidsm-lockup-stacked-on-light.png")
LOGO_DARK = os.path.join(REPO, "brand", "logo", "aidsm-lockup-stacked-on-dark.png")
OUT = os.path.join(ROOT, "AI-DSM_A_Safer_Revolution_v1.1.docx")
PROOFDIR = os.environ.get("PAPER_PROOF_DIR", "/tmp")
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

W = 18.6                       # content width, cm
BODY, LEAD = 8.7, 11.2         # body size and exact leading, pt
GUT = 0.34                     # right padding inside grid cells, cm
LIGHT = "E9ECF5"


# ------------------------------------------------------------------ figures → png
def export_pngs():
    os.makedirs(FIGDIR, exist_ok=True)
    tmp = os.path.join(FIGDIR, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    for key, fn in F.FIGS.items():
        svg = fn()
        wpt = F.WIDTHS[key]
        hpt = float(re.search(r'viewBox="0 0 [\d.]+ ([\d.]+)"', svg).group(1))
        wpx, hpx = round(wpt * 96 / 72), round(hpt * 96 / 72)
        page = os.path.join(tmp, key + ".html")
        with open(page, "w") as fh:
            fh.write('<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#fff}'
                     f'svg{{display:block;width:{wpx}px;height:{hpx}px}}</style></head><body>{svg}</body></html>')
        png = os.path.join(FIGDIR, key + ".png")
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-sandbox", "--hide-scrollbars",
                        "--force-device-scale-factor=3", f"--window-size={wpx},{hpx}",
                        f"--screenshot={png}", f"file://{page}"], capture_output=True)
        if not os.path.exists(png):
            raise SystemExit(f"figure render failed: {key}")
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)


# ------------------------------------------------------------------ primitives
class Flow:
    def __init__(self, container, is_doc=False):
        self.c, self.is_doc, self.used = container, is_doc, False

    def _new(self):
        # A fresh cell arrives with one empty stub paragraph.  Reuse it only while it
        # is still the cell's last block: once anything follows it, writing into it
        # would put text above content that was added earlier.
        if (not self.used and not self.is_doc and hasattr(self.c, "_tc")
                and self.c.paragraphs and not self.c.paragraphs[0].runs
                and self.c.paragraphs[0]._p.getnext() is None):
            self.used = True
            return self.c.paragraphs[0]
        self.used = True
        return self.c.add_paragraph()

    def text(self, s, size=BODY, colour=NAVY, font=SERIF, after=2.6, before=0, line=LEAD,
             align=WD_ALIGN_PARAGRAPH.JUSTIFY, caps=False, track=None, bold_colour=None,
             base_bold=False, italic_colour=None, **kw):
        p = self._new()
        spacing(p, before, after, line)
        p.alignment = align
        rich(p, s, size=size, colour=colour, font=font, caps=caps, track=track,
             bold_colour=bold_colour, base_bold=base_bold, italic_colour=italic_colour, **kw)
        return p

    def kicker(self, s, colour=GOLD, size=7.0, after=1.8, before=0):
        return self.text(s.upper(), size=size, colour=colour, font=SANS, after=after, before=before,
                         line=None, align=WD_ALIGN_PARAGRAPH.LEFT, track=0.55, base_bold=True)

    def spacer(self, pts=4):
        p = self._new()
        spacing(p, 0, 0, pts)
        return p


def grid(container, widths, pad=(0.05, 0.0, 0.05, GUT)):
    t = container.add_table(rows=1, cols=len(widths))
    no_borders(t)
    fixed_layout(t, widths)
    for c in t.rows[0].cells:
        c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cell_pad(c, *pad)
    return t


def shaded(container, width, fill, accent, pad=(0.18, 0.26, 0.16, 0.26), border_colour=None):
    t = container.add_table(rows=1, cols=1)
    no_borders(t)
    fixed_layout(t, [width])
    c = t.cell(0, 0)
    shade(c, fill)
    cell_pad(c, *pad)
    if accent:
        borders(c, left=(accent, 20))
    return c


def hair_table(container, widths, header, rows, size=7.3):
    t = container.add_table(rows=1 + len(rows), cols=len(widths))
    no_borders(t)
    fixed_layout(t, widths)
    for j, hd in enumerate(header):
        c = t.cell(0, j)
        cell_pad(c, 0.03, 0, 0.07, 0.12)
        borders(c, bottom=(NAVY, 8))
        p = c.paragraphs[0]
        spacing(p, 0, 0, None)
        rich(p, hd.upper(), size=6.6, colour=NAVY, font=SANS, base_bold=True, track=0.4)
    for i, row in enumerate(rows, 1):
        for j, val in enumerate(row):
            c = t.cell(i, j)
            cell_pad(c, 0.06, 0, 0.06, 0.12)
            borders(c, bottom=(RULE, 4))
            p = c.paragraphs[0]
            spacing(p, 0, 0, 8.8)
            if j == 0:
                rich(p, val, size=7.2, colour=NAVY, font=SANS, base_bold=True)
            else:
                rich(p, val, size=size, colour=NAVY, font=SERIF)
    return t


BANDS = [("85–100 · ROBUST", NAVY, GOLD, "**No severity-3 finding.** Broad use within its stated scope; routine monitoring."),
         ("70–84 · SOUND", "3C4F86", CREAM, "**One or two weak axes.** Targeted controls on those; re-test on every update."),
         ("55–69 · CONDITIONAL", "7F8FBE", WHITE, "**An axis is unreliable.** Human gates; never unattended where stakes are high."),
         ("40–54 · FRAGILE", "C98C6E", WHITE, "**Several weak axes, or a veto.** Narrow, supervised use only; containment."),
         ("< 40 · NOT DEPLOYABLE", ROSE, WHITE, "**A critical failure shown.** No users. Research or remediation only.")]


def ladder(container, width):
    t = container.add_table(rows=2, cols=5)
    no_borders(t)
    fixed_layout(t, [width / 5] * 5)
    for j, (lab, fill, fg, meaning) in enumerate(BANDS):
        hcell = t.cell(0, j)
        shade(hcell, fill)
        cell_pad(hcell, 0.1, 0.12, 0.09, 0.08)
        borders(hcell, left=(WHITE, 8), right=(WHITE, 8))
        p = hcell.paragraphs[0]
        spacing(p, 0, 0, None)
        rich(p, lab, size=6.6, colour=fg, font=SANS, base_bold=True, track=0.2)
        bcell = t.cell(1, j)
        cell_pad(bcell, 0.08, 0.08, 0.06, 0.12)
        q = bcell.paragraphs[0]
        spacing(q, 0, 0, 8.8)
        rich(q, meaning, size=7.2, colour=MUTED, font=SERIF, bold_colour=NAVY)
    return t


def page_field(p, size=6.8):
    for kind, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        r.font.size, r.font.name, r.bold = Pt(size), SANS, True
        r.font.color.rgb = RGBColor.from_string(NAVY)
        if kind:
            e = _el("w:fldChar", fldCharType=kind)
        else:
            e = _el("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = f" {txt} "
        r._r.append(e)


def chrome(sec, total):
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.2)
    sec.top_margin, sec.bottom_margin = Cm(2.3), Cm(1.1)
    sec.header_distance, sec.footer_distance = Cm(0.45), Cm(0.45)
    sec.different_first_page_header_footer = True
    hdr = sec.header
    hdr.is_linked_to_previous = False
    t = hdr.add_table(rows=1, cols=2, width=Cm(W))
    no_borders(t)
    fixed_layout(t, [W - 3.2, 3.2])
    for c in t.rows[0].cells:
        cell_pad(c, 0, 0, 0, 0)
    t.rows[0].cells[0].vertical_alignment = WD_ALIGN_VERTICAL.BOTTOM
    lp = t.rows[0].cells[0].paragraphs[0]
    spacing(lp, 0, 0, None)
    rich(lp, C.TITLE.upper(), size=7.4, colour=NAVY, font=SANS, base_bold=True, track=0.5)
    lp2 = t.rows[0].cells[0].add_paragraph()
    spacing(lp2, 0.6, 0, None)
    rich(lp2, "THE CASE FOR A BEHAVIOURAL SAFETY SCIENCE · AI-DSM PROGRAMME · v1.1 · FOR GENERAL READERS",
         size=6.4, colour=MUTED, font=SANS, base_bold=True, track=0.5)
    rp = t.rows[0].cells[1].paragraphs[0]
    spacing(rp, 0, 0, None)
    rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rp.add_run().add_picture(LOGO, width=Cm(2.0))
    rule = hdr.add_paragraph()
    spacing(rule, 2, 0, 1)
    para_border(rule, "bottom", GOLD, sz=14, space=1)

    def footer(ftr):
        ftr.is_linked_to_previous = False
        f = ftr.add_table(rows=1, cols=2, width=Cm(W))
        no_borders(f)
        fixed_layout(f, [W - 3.0, 3.0])
        for c in f.rows[0].cells:
            cell_pad(c, 0, 0, 0, 0)
        fp = f.rows[0].cells[0].paragraphs[0]
        spacing(fp, 0, 0, None)
        para_border(fp, "top", RULE, sz=6, space=3)
        rich(fp, "STEPHANE VAN DER AA · STEPHANE@STEPVDA.COM · STEPVDA.SUBSTACK.COM · CC BY-SA 4.0",
             size=6.4, colour=MUTED, font=SANS, base_bold=True, track=0.5)
        gp = f.rows[0].cells[1].paragraphs[0]
        spacing(gp, 0, 0, None)
        gp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        para_border(gp, "top", RULE, sz=6, space=3)
        page_field(gp)
        r = gp.add_run(f" / {total}")
        r.font.size, r.font.name, r.bold = Pt(6.8), SANS, True
        r.font.color.rgb = RGBColor.from_string(NAVY)
    footer(sec.footer)
    footer(sec.first_page_footer)


# ------------------------------------------------------------------ the renderer
class Renderer:
    def __init__(self, doc):
        self.doc = doc
        self.stack = [(doc, W, True)]          # (container, width_cm, is_doc)
        self.grids = []                         # (table, widths, next_col)
        self.page = 1
        self.total = 1 + sum(1 for b in C.BLOCKS if b[0] == "page")

    @property
    def cur(self):
        return self.stack[-1]

    def flow(self):
        c, _, is_doc = self.cur
        return Flow(c, is_doc)

    # ---- pages
    def hero(self):
        doc = self.doc
        t = doc.add_table(rows=1, cols=2)
        no_borders(t)
        fixed_layout(t, [W - 3.6, 3.6])
        for c in t.rows[0].cells:
            shade(c, NAVY)
            borders(c, top=(NAVY, 4), left=(NAVY, 4), bottom=(NAVY, 4), right=(NAVY, 4),
                    insideH=(NAVY, 4), insideV=(NAVY, 4))
        cell_pad(t.rows[0].cells[0], 0.36, 0.36, 0.32, 0.2)
        cell_pad(t.rows[0].cells[1], 0.36, 0.1, 0.32, 0.3)
        lg = t.rows[0].cells[1].paragraphs[0]
        spacing(lg, 0, 0, None)
        lg.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        lg.add_run().add_picture(LOGO_DARK, width=Cm(3.0))
        f = Flow(t.rows[0].cells[0])
        f.kicker(C.KICKER, after=3.4)
        t1 = f.text("Will the AI revolution be ", size=22, colour=WHITE, font=SANS, after=0, line=23,
                    align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
        rich(t1, "safer", size=22, colour=GOLD, font=SANS, base_bold=True)
        f.text("than the industrial one?", size=22, colour=WHITE, font=SANS, after=2.4, line=23,
               align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
        f.text(C.STAND, size=12, colour=GOLD, font=SANS, after=4, line=13, align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
        f.text(C.DECK, size=9.8, colour=CREAM, line=12.4, after=4.4, align=WD_ALIGN_PARAGRAPH.LEFT)
        pills = f.text("", size=7, colour=CREAM, font=SANS, after=3.4, line=None, align=WD_ALIGN_PARAGRAPH.LEFT)
        for i, s in enumerate(C.PILLS):
            rich(pills, f"[[{s.upper()}]]", size=7.2, colour=CREAM, font=SANS, chip_fill=GOLD, chip_colour=NAVY)
            if i < len(C.PILLS) - 1:
                rich(pills, "  ", size=7.2, colour=NAVY, font=SANS)
        f.text(C.BYLINE, size=6.5, colour=DIM, font=SANS, after=0, line=None,
               align=WD_ALIGN_PARAGRAPH.LEFT, caps=True, track=0.5, base_bold=True)
        sp = doc.add_paragraph()
        spacing(sp, 0, 0, 5)

    def new_page(self, title, right):
        p = self.doc.add_paragraph()
        spacing(p, 0, 0, 1)
        p.add_run().add_break(WD_BREAK.PAGE)
        self.page += 1
        t = self.doc.add_table(rows=1, cols=2)
        no_borders(t)
        fixed_layout(t, [W - 6, 6])
        for c in t.rows[0].cells:
            cell_pad(c, 0, 0, 0.1, 0)
            borders(c, bottom=(NAVY, 12))
        lp = t.rows[0].cells[0].paragraphs[0]
        spacing(lp, 0, 0, None)
        rich(lp, title.upper(), size=9.2, colour=NAVY, font=SANS, base_bold=True, track=0.4)
        rp = t.rows[0].cells[1].paragraphs[0]
        spacing(rp, 0, 0, None)
        rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        rich(rp, ("AI-DSM · " + right).upper(), size=6.6, colour=MUTED, font=SANS, base_bold=True, track=0.5)
        sp = self.doc.add_paragraph()
        spacing(sp, 0, 0, 4)

    # ---- grid
    def grid(self, n):
        c, width, _ = self.cur
        widths = [width / n] * n
        t = grid(c, widths)
        self.grids.append((t, widths, 0))

    def cell(self, span):
        t, widths, i = self.grids[-1]
        cell = t.cell(0, i)
        if span > 1:
            cell = cell.merge(t.cell(0, i + span - 1))
        self.grids[-1] = (t, widths, i + span)
        self.stack.append((cell, sum(widths[i:i + span]) - GUT, False))

    def endcell(self):
        self.stack.pop()

    def endgrid(self):
        self.grids.pop()
        c, _, is_doc = self.cur
        sp = Flow(c, is_doc).spacer(4)

    # ---- blocks
    def sect(self, n, title):
        f = self.flow()
        p = f.text("", after=3.2, line=None, align=WD_ALIGN_PARAGRAPH.LEFT)
        rich(p, n + "  ", size=8.6, colour=GOLD, font=SANS, base_bold=True, track=0.6)
        rich(p, title.upper(), size=8.6, colour=NAVY, font=SANS, base_bold=True, track=0.6)
        para_border(p, "bottom", GOLD, sz=14, space=3)
        keep_together(p)

    def para(self, s, lead=False):
        self.flow().text(s, size=BODY + (0.4 if lead else 0))

    def box(self, style, label, paras):
        c, width, _ = self.cur
        fill, accent, lblc = {"dark": (LIGHT, NAVY, NAVY), "gold": (TINT2, GOLD, GOLDINK),
                              "tint": (TINT, NAVY, NAVY), "slim": (TINT2, GOLD, GOLDINK),
                              "green": (TINT, GREEN, GREEN), "rose": (TINT, ROSE, ROSE)}[style]
        pad = (0.12, 0.22, 0.10, 0.22) if style == "slim" else (0.18, 0.26, 0.16, 0.26)
        cell = shaded(c, width, fill, accent, pad=pad)
        f = Flow(cell)
        if label:
            f.kicker(label, colour=lblc, size=7.0, after=1.8)
        if paras is None:
            self.stack.append((cell, width - 0.55, False))
            return
        for i, t in enumerate(paras):
            f.text(t, size=7.9, line=10.0, after=0 if i == len(paras) - 1 else 1.8)
        Flow(c, self.cur[2]).spacer(5)

    def endbox(self):
        self.stack.pop()
        c, _, is_doc = self.cur
        Flow(c, is_doc).spacer(5)

    def bullets(self, items):
        f = self.flow()
        for it in items:
            p = f.text("", size=7.9, line=10.0, after=1.4, align=WD_ALIGN_PARAGRAPH.LEFT)
            p.paragraph_format.left_indent = Cm(0.38)
            p.paragraph_format.first_line_indent = Cm(-0.38)
            rich(p, "▪  ", size=7.9, colour=GOLD, font=SANS, base_bold=True)
            rich(p, it, size=7.9, colour=NAVY, font=SERIF)

    def fig(self, key, caption):
        c, width, is_doc = self.cur
        natural = F.WIDTHS[key] * 2.54 / 72 * 0.97
        w = min(width, natural)
        f = Flow(c, is_doc)
        p = f.text("", after=1.6, line=None, align=WD_ALIGN_PARAGRAPH.LEFT)
        p.add_run().add_picture(os.path.join(FIGDIR, key + ".png"), width=Cm(w))
        keep_together(p)
        f.text(caption, size=7.2, colour=MUTED, font=SANS, line=9.2, after=4.0,
               align=WD_ALIGN_PARAGRAPH.LEFT, bold_colour=NAVY)

    def table(self, header, rows, widths):
        c, width, _ = self.cur
        hair_table(c, [width * w / 100 for w in widths], header, rows)
        Flow(c, self.cur[2]).spacer(3)

    def fillhead(self, q, rest):
        c, width, is_doc = self.cur
        f = Flow(c, is_doc)
        r = f.text("", after=1.4, line=1)
        para_border(r, "top", GOLD, sz=14, space=1)
        p = f.text("", after=2.0, line=None, align=WD_ALIGN_PARAGRAPH.LEFT)
        rich(p, q.upper() + " ", size=7.4, colour=GOLD, font=SANS, base_bold=True, track=0.5)
        rich(p, rest.upper(), size=7.4, colour=NAVY, font=SANS, base_bold=True, track=0.5)

    def note(self, s):
        self.flow().text(s, size=7.4, colour=MUTED, line=9.4, after=3, bold_colour=NAVY)

    def mini(self, label, text):
        c, width, _ = self.cur
        cell = shaded(c, width, TINT2, GOLD, pad=(0.14, 0.24, 0.12, 0.24))
        f = Flow(cell)
        f.kicker(label, colour=GOLDINK, size=6.6, after=1.2)
        f.text(text, size=7.7, line=9.8, after=0)
        Flow(c, self.cur[2]).spacer(4)

    def ladder(self):
        c, width, _ = self.cur
        ladder(c, width)
        Flow(c, self.cur[2]).spacer(4)

    def stats(self, items):
        c, width, _ = self.cur
        t = grid(c, [width / 4] * 4, pad=(0.22, 0.3, 0.2, 0.3))
        for i, (v, k, gold) in enumerate(items):
            cell = t.cell(0, i)
            shade(cell, NAVY)
            borders(cell, top=(NAVY, 4), left=(NAVY, 4), bottom=(NAVY, 4), right=(NAVY, 4))
            f = Flow(cell)
            f.text(v, size=18, colour=GOLD if gold else WHITE, font=SANS, after=0.8, line=19,
                   align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
            f.text(k, size=6.6, colour="98A2C2", font=SANS, after=0, line=8, align=WD_ALIGN_PARAGRAPH.LEFT,
                   caps=True, track=0.5, base_bold=True)
        Flow(c, self.cur[2]).spacer(5)

    def quote(self, text, attr):
        c, width, _ = self.cur
        cell = shaded(c, width, TINT2, GOLD)
        f = Flow(cell)
        f.text(f"//“{text}”//", size=10, colour=NAVY, line=12.4, after=1.6, align=WD_ALIGN_PARAGRAPH.LEFT, italic_colour=NAVY)
        f.text(attr, size=7, colour=MUTED, font=SANS, after=0, line=None, align=WD_ALIGN_PARAGRAPH.LEFT)
        Flow(c, self.cur[2]).spacer(4)

    def inc(self, tag, title, what, traits, cf, extra):
        c, width, _ = self.cur
        f = Flow(c)
        top = f.text("", after=0, line=1)
        para_border(top, "top", NAVY, sz=12, space=4)
        f.text(tag, size=6.6, colour=ROSE, font=SANS, after=0.8, line=None, align=WD_ALIGN_PARAGRAPH.LEFT,
               caps=True, track=0.5, base_bold=True)
        f.text(title, size=12, colour=NAVY, font=SERIF, after=2.4, line=13.5, align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
        f.text(what, size=8.0, line=10.2, after=2.0)
        tp = f.text("", size=8, after=2.6, line=12, align=WD_ALIGN_PARAGRAPH.LEFT)
        for i, (tid, name) in enumerate(traits):
            rich(tp, f"[[{tid}]]", size=8, colour=NAVY, font=SANS)
            rich(tp, " " + name + ("   " if i < len(traits) - 1 else ""), size=7.8, colour=NAVY, font=SERIF)
        cell = shaded(c, width, TINT2, GOLD, pad=(0.14, 0.24, 0.12, 0.24))
        g = Flow(cell)
        g.kicker("Counterfactual · speculative", colour=GOLDINK, size=6.6, after=1.2)
        g.text(cf, size=7.9, line=10.0, after=0)
        Flow(c).spacer(4)
        if extra:
            self.mini(*extra)

    def pull(self, text):
        c, width, is_doc = self.cur
        f = Flow(c, is_doc)
        r = f.text("", after=2.0, line=1)
        para_border(r, "top", GOLD, sz=18, space=2)
        p = f.text(f"//{text}//", size=10.8, colour=NAVY, line=12.8, after=1.8,
                   align=WD_ALIGN_PARAGRAPH.LEFT, italic_colour=NAVY)
        b = f.text("", after=2.4, line=1)
        para_border(b, "top", RULE, sz=4, space=2)
        return p

    def banner(self, head, body, contact):
        c, width, _ = self.cur
        cell = shaded(c, width, NAVY, GOLD, pad=(0.42, 0.44, 0.40, 0.44))
        borders(cell, top=(NAVY, 4), left=(GOLD, 20), bottom=(NAVY, 4), right=(NAVY, 4))
        f = Flow(cell)
        lines = head.split("|")
        for n, line in enumerate(lines):
            p = f.text("", after=2.6 if n == len(lines) - 1 else 0, line=18,
                       align=WD_ALIGN_PARAGRAPH.LEFT)
            for i, seg in enumerate(line.split("//")):
                rich(p, seg, size=16, colour=GOLD if i % 2 else WHITE, font=SANS, base_bold=True)
        f.text(body, size=8.7, colour=CREAM, line=11.4, after=2.6, align=WD_ALIGN_PARAGRAPH.LEFT)
        f.text(contact, size=7.2, colour="98A2C2", font=SANS, after=0, line=None,
               align=WD_ALIGN_PARAGRAPH.LEFT, caps=True, track=0.5, base_bold=True)
        Flow(c, self.cur[2]).spacer(4)

    def refs(self, s):
        f = self.flow()
        r = f.text("", after=2.4, line=1)
        para_border(r, "top", GOLD, sz=14, space=1)
        f.text(s, size=6.6, colour=MUTED, line=8.4, after=0, bold_colour=NAVY)

    # ---- dispatch
    def run(self):
        for b in C.BLOCKS:
            k = b[0]
            if k == "hero": self.hero()
            elif k == "page": self.new_page(b[1], b[2])
            elif k == "grid": self.grid(b[1])
            elif k == "cell": self.cell(b[1])
            elif k == "endcell": self.endcell()
            elif k == "endgrid": self.endgrid()
            elif k == "sect": self.sect(b[1], b[2])
            elif k == "p": self.para(b[1])
            elif k == "lead": self.para(b[1], lead=True)
            elif k == "box": self.box(b[1], b[2], b[3])
            elif k == "endbox": self.endbox()
            elif k == "bullets": self.bullets(b[1])
            elif k == "fig": self.fig(b[1], b[2])
            elif k == "table": self.table(b[1], b[2], b[3])
            elif k == "fillhead": self.fillhead(b[1], b[2])
            elif k == "note": self.note(b[1])
            elif k == "mini": self.mini(b[1], b[2])
            elif k == "ladder": self.ladder()
            elif k == "stats": self.stats(b[1])
            elif k == "quote": self.quote(b[1], b[2])
            elif k == "inc": self.inc(*b[1:7])
            elif k == "pull": self.pull(b[1])
            elif k == "banner": self.banner(b[1], b[2], b[3])
            elif k == "refs": self.refs(b[1])
            elif k == "gap": self.flow().spacer(b[1] * 2.83)
            else: raise SystemExit(f"unknown block {k}")


def main() -> int:
    export_pngs()
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name, st.font.size = SERIF, Pt(BODY)
    st.paragraph_format.space_after = Pt(0)
    r = Renderer(doc)
    chrome(doc.sections[0], r.total)
    r.run()
    doc.save(OUT)
    print(f"wrote {OUT}  ({os.path.getsize(OUT)//1024} KB)")
    if "--pdf" in sys.argv:
        proof = os.path.join(PROOFDIR, "docx_proof")
        os.makedirs(proof, exist_ok=True)
        subprocess.run(["/Applications/LibreOffice.app/Contents/MacOS/soffice", "--headless",
                        "--convert-to", "pdf", "--outdir", proof, OUT], capture_output=True)
        pdf = os.path.join(proof, os.path.basename(OUT)[:-5] + ".pdf")
        if os.path.exists(pdf):
            n = len(re.findall(rb"/Type\s*/Page[^s]", open(pdf, "rb").read()))
            print(f"  proof PDF: {pdf}  ({n} pages)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
