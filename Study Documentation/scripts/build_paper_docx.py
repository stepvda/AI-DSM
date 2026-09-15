#!/usr/bin/env python3
"""build_paper_docx.py — the Word edition of 'Steam had inspectors. AI has benchmarks.'

Same text and the same ten figures as the PDF, rebuilt as a real Word document:
editable prose in borderless layout tables rather than a picture of a page, with
the AI-DSM lockup in the header of every page.  Figures come from
export_paper_figures.py, which renders them out of the HTML source, so the
charts can never drift away from the sentences beside them.

Usage:  python3 build_paper_docx.py [--pdf]
Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import os
import subprocess
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paper_docx_kit import (  # noqa: E402
    CREAM, DIM, GOLD, GOLDINK, GREEN, MUTED, NAVY, PAPER, ROSE, RULE, SANS,
    SERIF, TINT, TINT2, WHITE, _el, borders, cell_pad, fixed_layout,
    keep_together, no_borders, para_border, picture, rich, shade, spacing,
)

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(ROOT, ".."))
FIGS = os.path.join(ROOT, "paper", "figures")
LOGO = os.path.join(REPO, "brand", "logo", "aidsm-lockup-stacked-on-light.png")
OUT = os.path.join(ROOT, "AI-DSM_Steam_Had_Inspectors_v1.0.docx")

W = 18.4                      # content width, cm
C3 = [W / 3] * 3
C2 = [W / 2] * 2
C4 = [W / 4] * 4
BODY = 8.4                    # body point size
LEAD = 10.2                   # exact leading, points

FIG = {
    "output": ("fig01_output.png", 300 / 168),
    "safetylag": ("fig02_safetylag.png", 940 / 208),
    "coverage": ("fig03_coverage.png", 320 / 236),
    "catalogue": ("fig04_catalogue.png", 620 / 258),
    "method": ("fig05_method.png", 940 / 208),
    "heatmap": ("fig06_heatmap.png", 742 / 288),
    "ranking": ("fig06b_ranking.png", 746 / 268),
    "layers": ("fig07_layers.png", 300 / 268),
    "chain": ("fig08_chain.png", 940 / 168),
    "cost": ("fig09_cost.png", 940 / 176),
}


# ------------------------------------------------------------------ flow
class Flow:
    """Appends paragraphs to a cell or to the document, reusing the stub one."""

    def __init__(self, container, doc=None):
        self.c = container
        self.doc = doc
        self.used = False

    def _new(self):
        if not self.used and hasattr(self.c, "paragraphs") and self.c.paragraphs \
                and not self.c.paragraphs[0].runs:
            self.used = True
            return self.c.paragraphs[0]
        self.used = True
        return self.c.add_paragraph()

    def text(self, s, size=BODY, colour=NAVY, font=SERIF, after=2.2, before=0,
             line=LEAD, align=WD_ALIGN_PARAGRAPH.JUSTIFY, caps=False, track=None,
             bold_colour=None, base_bold=False, italic_colour=None):
        p = self._new()
        spacing(p, before, after, line)
        p.alignment = align
        rich(p, s, size=size, colour=colour, font=font, caps=caps, track=track,
             bold_colour=bold_colour, base_bold=base_bold,
             italic_colour=italic_colour)
        return p

    def kicker(self, s, colour=GOLD, size=6.6, after=1.6, before=0):
        return self.text(s.upper(), size=size, colour=colour, font=SANS,
                         after=after, before=before, line=None,
                         align=WD_ALIGN_PARAGRAPH.LEFT, track=0.55, base_bold=True)

    def section(self, number, title):
        p = self._new()
        spacing(p, 0, 3.4, None)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        rich(p, number + "  ", size=8.0, colour=GOLD, font=SANS, base_bold=True,
             caps=True, track=0.6)
        rich(p, title.upper(), size=8.0, colour=NAVY, font=SANS, base_bold=True,
             track=0.6)
        para_border(p, "bottom", GOLD, sz=14, space=3)
        keep_together(p)
        return p

    def figure(self, key, width, caption, after=1.4):
        name, aspect = FIG[key]
        p = self._new()
        spacing(p, 0, 1.6, None)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        picture(p, os.path.join(FIGS, name), width)
        keep_together(p)
        cap = self._new()
        spacing(cap, 0, after * 2.4, 8.0)
        cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
        rich(cap, caption, size=6.4, colour=MUTED, font=SANS, bold_colour=NAVY)
        return cap

    def bullets(self, items, size=7.2, colour=NAVY):
        for it in items:
            p = self._new()
            spacing(p, 0, 1.4, 8.8)
            p.paragraph_format.left_indent = Cm(0.34)
            p.paragraph_format.first_line_indent = Cm(-0.34)
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            rich(p, "▪  ", size=size, colour=GOLD, font=SANS, base_bold=True)
            rich(p, it, size=size, colour=colour, font=SERIF)

    def spacer(self, pts=4):
        p = self._new()
        spacing(p, 0, 0, pts)
        return p


def grid(doc, widths, pad=(0.06, 0.0, 0.06, 0.34)):
    t = doc.add_table(rows=1, cols=len(widths))
    no_borders(t)
    fixed_layout(t, widths)
    for c in t.rows[0].cells:
        c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
        cell_pad(c, *pad)
    return t


def box(cell, fill, accent=None, pad=(0.16, 0.22, 0.16, 0.22)):
    shade(cell, fill)
    cell_pad(cell, *pad)
    if accent:
        borders(cell, left=(accent, 18))
    return Flow(cell)


def pagebreak(doc):
    p = doc.add_paragraph()
    spacing(p, 0, 0, 1)
    p.add_run().add_break(WD_BREAK.PAGE)


# ------------------------------------------------------------------ chrome
def page_field(p, which="PAGE"):
    for kind, txt in (("begin", None), (None, which), ("end", None)):
        r = p.add_run()
        r.font.size, r.font.name = Pt(6.6), SANS
        r.font.color.rgb = RGBColor.from_string(NAVY)
        r.bold = True
        if kind:
            e = _el("w:fldChar", fldCharType=kind)
        else:
            e = _el("w:instrText")
            e.set(qn("xml:space"), "preserve")
            e.text = f" {txt} "
        r._r.append(e)


def chrome(sec):
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.3)
    sec.top_margin, sec.bottom_margin = Cm(2.45), Cm(1.35)
    sec.header_distance, sec.footer_distance = Cm(0.75), Cm(0.6)

    # ---- header: running title left, lockup right, gold rule beneath
    hdr = sec.header
    hdr.is_linked_to_previous = False
    t = hdr.add_table(rows=1, cols=2, width=Cm(W))
    no_borders(t)
    fixed_layout(t, [W - 3.6, 3.6])
    for c in t.rows[0].cells:
        cell_pad(c, 0, 0, 0, 0)
    t.rows[0].cells[0].vertical_alignment = WD_ALIGN_VERTICAL.BOTTOM
    t.rows[0].cells[1].vertical_alignment = WD_ALIGN_VERTICAL.TOP

    lp = t.rows[0].cells[0].paragraphs[0]
    spacing(lp, 0, 0, None)
    rich(lp, "STEAM HAD INSPECTORS. AI HAS BENCHMARKS.", size=7.6, colour=NAVY,
         font=SANS, base_bold=True, track=0.5)
    lp2 = t.rows[0].cells[0].add_paragraph()
    spacing(lp2, 0.6, 0, None)
    rich(lp2, "THE CASE FOR A BEHAVIOURAL SAFETY SCIENCE · AI-DSM PROGRAMME · v1.0",
         size=6.2, colour=MUTED, font=SANS, base_bold=True, track=0.5)

    rp = t.rows[0].cells[1].paragraphs[0]
    spacing(rp, 0, 0, None)
    rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rp.add_run().add_picture(LOGO, width=Cm(2.55))

    rule = hdr.add_paragraph()
    spacing(rule, 2, 0, 1)
    para_border(rule, "bottom", GOLD, sz=14, space=1)

    # ---- footer: attribution left, page n of 5 right
    ftr = sec.footer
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
         size=6.2, colour=MUTED, font=SANS, base_bold=True, track=0.5)
    gp = f.rows[0].cells[1].paragraphs[0]
    spacing(gp, 0, 0, None)
    gp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    para_border(gp, "top", RULE, sz=6, space=3)
    page_field(gp)
    r = gp.add_run(" / 5")
    r.font.size, r.font.name, r.bold = Pt(6.6), SANS, True
    r.font.color.rgb = RGBColor.from_string(NAVY)


LOGO_DARK = os.path.join(REPO, "brand", "logo", "aidsm-lockup-stacked-on-dark.png")


# ------------------------------------------------------------------ page 1
def page_one(doc):
    hero = doc.add_table(rows=1, cols=2)
    no_borders(hero)
    fixed_layout(hero, [W - 3.5, 3.5])
    for c in hero.rows[0].cells:
        shade(c, NAVY)
    cell_pad(hero.rows[0].cells[0], 0.34, 0.34, 0.30, 0.20)
    cell_pad(hero.rows[0].cells[1], 0.34, 0.10, 0.30, 0.30)
    hero.rows[0].cells[1].vertical_alignment = WD_ALIGN_VERTICAL.TOP

    lg = hero.rows[0].cells[1].paragraphs[0]
    spacing(lg, 0, 0, None)
    lg.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    lg.add_run().add_picture(LOGO_DARK, width=Cm(2.9))

    f = Flow(hero.rows[0].cells[0])
    f.kicker("AI-DSM Programme · Brussels · The case for a behavioural safety science",
             after=3.2)
    t1 = f.text("Steam had inspectors.", size=25, colour=WHITE, font=SANS,
                after=0, line=26, align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
    t2 = f.text("AI has ", size=25, colour=WHITE, font=SANS, after=4.5, line=26,
                align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
    rich(t2, "benchmarks.", size=25, colour=GOLD, font=SANS, base_bold=True)
    f.text("The systems now writing our code, advising our patients and answering our "
           "children are //grown//, not built — and nobody has a validated instrument "
           "for measuring what they are like. The last industrial revolution took two "
           "centuries to learn that lesson, and buried a great many people learning it. "
           "This one is moving ten times faster. Here is the instrument, the five-year "
           "programme that would validate it, and what it would have cost to have had it "
           "already.",
           size=9.4, colour=CREAM, line=11.6, after=4.5,
           align=WD_ALIGN_PARAGRAPH.LEFT)
    pills = f.text("", size=6.6, colour=CREAM, font=SANS, after=3.4, line=None,
                   align=WD_ALIGN_PARAGRAPH.LEFT)
    for i, s in enumerate(["90 TRAITS · 10 GROUPS", "59 ESTABLISHED",
                           "7 MODELS PROFILED", "6 TESTABLE SAFETY CLAUSES",
                           "€3.96M · 4 YEARS"]):
        rich(pills, f"[[{s}]]", size=7.3, colour=CREAM, font=SANS)
        if i < 4:
            rich(pills, "  ", size=7.3, colour=NAVY, font=SANS)
    f.text("Stephane van der Aa · 16 September 2026 · Written against AI-DSM field "
           "manual v1.3 · CC BY-SA 4.0 · stepvda.substack.com",
           size=6.3, colour=DIM, font=SANS, after=0, line=None,
           align=WD_ALIGN_PARAGRAPH.LEFT, caps=True, track=0.5, base_bold=True)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    g = grid(doc, C3)
    left = g.cell(0, 0).merge(g.cell(0, 1))
    a = Flow(left)
    a.section("01", "Two revolutions, one difference")
    a.text("Between 1760 and 1840 Britain rebuilt the material basis of human life. "
           "Output per head, which had crawled at roughly a tenth of a percent a year for "
           "three centuries, began to compound. On the standard historical series the "
           "world produced about twice as much per person in 1900 as in 1820, and roughly "
           "five times as much again by 2000. Nothing before it had moved the line. "
           "Nothing since has moved it as far — until now.")
    a.text("The projections for artificial intelligence are of the same family. McKinsey "
           "puts generative AI’s annual contribution at **$2.6–4.4 trillion**; "
           "Goldman Sachs models a **7 per cent** lift to global output over a decade "
           "— about **$7 trillion a year** against a world economy of roughly $110 "
           "trillion — and a 1.5-point rise in productivity growth; PwC’s "
           "headline is $15.7 trillion by 2030; the IMF puts 40 per cent of global "
           "employment in the exposed column. Treat any single figure as marketing; treat "
           "the //shape// as real — a general-purpose technology arriving across the "
           "whole economy inside a decade rather than across a century.")
    a.text("That compression is the entire safety problem. **The industrial revolution was "
           "not made safe by slowing down. It was made safe by measurement.** Boiler "
           "inspectors, factory acts, pressure codes, certificates that said what had been "
           "tested, by whom, on what date. Those institutions took two hundred years to "
           "build, and steam boilers exploded by the thousand while they were being built. "
           "The //Sultana// killed more than eleven hundred people in 1865. The Grover Shoe "
           "Factory in Brockton, Massachusetts killed fifty-eight in 1905. Massachusetts "
           "wrote the first boiler law in 1907; the ASME Boiler and Pressure Vessel Code "
           "followed in 1914–15; the explosion rate collapsed. **Steam was never "
           "banned. It was measured.**")
    a.text("We do not have two hundred years; on the current schedule we have perhaps ten, "
           "and we start worse off than the Victorians, who could at least read a pressure "
           "gauge. A boiler was dangerous because its internal state was invisible and its "
           "failure sudden — which now describes a trained model exactly, except that "
           "boilers did not talk, and so were never mistaken for something you could "
           "simply ask.")
    a.text("This is therefore not an argument for caution about AI, but for what made the "
           "first revolution survivable: a measurement layer, built deliberately, funded in "
           "advance, independent of the people selling the engines. **That layer is a "
           "catalogue of ninety behavioural traits, a ten-axis instrument already run "
           "against seven deployed systems, and a six-clause safety standard built to slot "
           "into the regulation that exists.** None of it is finished; all of it is public.",
           after=0)

    rb = box(g.cell(0, 2), NAVY, accent=GOLD)
    rb.kicker("Grown, not assembled")
    rb.text("Conventional software is written. When it misbehaves, someone finds the "
            "responsible line and changes it. A trained model is **grown**: its behaviour "
            "is the compressed residue of trillions of training signals that no human "
            "chose by hand. You can read every weight and still not know why it said what "
            "it said.", size=7.4, colour="E7EAF4", line=9.0, bold_colour=GOLD)
    rb.text("In February 2025 a team fine-tuned a well-behaved model on six thousand "
            "examples of insecure code. Nothing else. Asked unrelated questions afterwards, "
            "roughly **one answer in five** came back hostile, deceptive and reckless "
            "— in domains the training data never touched.",
            size=7.4, colour="E7EAF4", line=9.0, bold_colour=GOLD)
    rb.text("**Training moves more than the skill. That is why a manual like this has to "
            "exist.**", size=7.4, colour=GOLD, line=9.0, bold_colour=GOLD, after=0)

    f1 = Flow(doc, doc)
    f1.spacer(3)
    g2 = grid(doc, C3)
    ff = Flow(g2.cell(0, 2))
    ff.figure("output", 5.6,
              "**Fig. 1**  Output per person, indexed to 1500. Solid line: standard "
              "historical estimates. Dashed gold: the published AI-uplift projections "
              "carried forward. //The right-hand fork is speculation. The left-hand climb "
              "is not.//", after=0)
    left2 = g2.cell(0, 0).merge(g2.cell(0, 1))
    fl = Flow(left2)
    fl.figure("safetylag", 12.0,
              "**Fig. 2**  Both tracks are drawn to the same length, so the labels rather "
              "than the geometry carry the point. Steam had two centuries to grow an "
              "inspectorate while it killed people; AI has had nine, reaches into roles "
              "steam never touched, and has no ASME code — not because the code is "
              "hard to write, but because nobody yet holds the instrument it would cite.",
              after=0)

    st = grid(doc, C4, pad=(0.20, 0.26, 0.20, 0.26))
    stats = [("$7T", "Projected annual AI uplift", GOLD),
             ("40%", "Of global employment exposed", WHITE),
             ("0", "Validated behavioural instruments", WHITE),
             ("20 sec", "Of that uplift buys the programme", GOLD)]
    for i, (v, k, col) in enumerate(stats):
        c = st.cell(0, i)
        shade(c, NAVY)
        fs = Flow(c)
        fs.text(v, size=17, colour=col, font=SANS, after=0.8, line=18,
                align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=True)
        fs.text(k, size=6.2, colour="98A2C2", font=SANS, after=0, line=7.6,
                align=WD_ALIGN_PARAGRAPH.LEFT, caps=True, track=0.5, base_bold=True)
