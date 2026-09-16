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


# ------------------------------------------------------------------ page 2
def page_two(doc):
    pagebreak(doc)
    g = grid(doc, C3)
    left = g.cell(0, 0).merge(g.cell(0, 1))
    a = Flow(left)
    a.section("02", "The gap, stated precisely")
    a.text("Frontier AI is tested almost entirely for **capability** — what a model "
           "can do. It is barely tested at all for **character** — what it is like to "
           "deal with, under pressure, over time, with tools in its hands and a deadline on "
           "the screen. Every published leaderboard answers the first question. None "
           "answers the second.")
    a.text("The regulation is real and it is not the answer either. The EU AI Act and the "
           "NIST AI Risk Management Framework are serious instruments, and neither contains "
           "a validated behavioural test, a trait taxonomy with rules for telling confusable "
           "failures apart, a contained method for establishing cause, or a discipline for "
           "verifying that a repair is a repair rather than a cosmetic. They manage "
           "//process//. They have to: you cannot write a rule about a behaviour you have no "
           "way to measure. **Nobody manages behaviour, because nobody can measure it.**")
    a.text("This is not a complaint about industry diligence. It is a missing layer. "
           "Medicine could not run randomised trials before it had diagnostic criteria; "
           "psychiatry could not compare findings across cities until DSM-III, in 1980, "
           "forced everyone to write down what they meant. The instrument comes first. "
           "Everything downstream — regulation, procurement, insurance, liability, "
           "public trust — is waiting on it.")
    a.text("**And the deadline is structural.** Deployment is effectively irreversible: a "
           "model with a behavioural flaw becomes the default assistant for a hundred "
           "million people before anyone measures the flaw. Waiting for real-world harm is "
           "the most expensive possible way to learn about it, and it is currently the only "
           "method the field has.", after=0)

    fc = Flow(g.cell(0, 2))
    fc.figure("coverage", 5.6,
              "**Fig. 3**  What the existing frameworks actually cover. Process and "
              "governance are well served. Behaviour is not covered by any of them. BSS-1 "
              "is designed to //plug into// these frameworks, not to replace them.",
              after=0)

    Flow(doc, doc).spacer(4)

    g2 = grid(doc, C3)
    b = Flow(g2.cell(0, 0))
    b.section("03", "What AI-DSM is")
    b.text("A field manual: 260 pages, **ninety catalogued behavioural traits in ten "
           "groups**, a 416-item source registry, ten assessment axes and eleven interview "
           "protocols. It does for AI behaviour what DSM-III did for psychiatry — it "
           "writes down what you mean, precisely enough that two people in two cities "
           "testing the same model agree on what they found.")
    b.text("It borrows the discipline: explicit criteria, differential diagnosis, severity "
           "and reversibility recorded separately, an evidence label on every claim. It "
           "discards the metaphysics entirely. **Nothing in it asserts that any model is "
           "conscious, a patient, or a person.** Every entry is a rate under a stated "
           "condition, and a named trait must be separable from its neighbours by at least "
           "one discriminating test. “Hallucination” is not a trait; it is a "
           "symptom family, and the manual decomposes it into eleven.")
    b.text("The catalogue is no longer a list of worries. Of the ninety entries, "
           "**fifty-nine now carry an [ESTABLISHED] label** — published, replicated, or "
           "directly measured — against seventeen of forty a version earlier. That "
           "inversion changes the job. The question is no longer whether these behaviours "
           "are real. It is whether they can be measured with known error, and told apart "
           "from one another.", after=0)

    right = g2.cell(0, 1).merge(g2.cell(0, 2))
    fr = Flow(right)
    fr.figure("catalogue", 11.9,
              "**Fig. 4**  The ninety entries by group and evidence label. The three new "
              "groups are where the incident record of 2025–26 actually lives: "
              "reasoning failures, agents with tools, and systems that form relationships "
              "with people. Group J — relational and influence — is the only group "
              "in which every single entry is already [ESTABLISHED], and the only one whose "
              "incident record is a court docket rather than a laboratory.", after=0)

    d = Flow(doc, doc)
    d.spacer(3)
    d.section("04", "The method: six moves, five gates, everything public — "
                    "including the failures")
    d.figure("method", 18.2,
             "**Fig. 5**  The programme in one line. The gates are the honest part: the "
             "design is built to fail informatively. If the factor analysis does not recover "
             "ten axes, the axes change. If fewer than half the catalogue survives "
             "differential testing, the catalogue is published smaller, with the reasons. "
             "There is a negative-results register, and success in 2031 includes twenty "
             "entries in it.", after=0)


# ------------------------------------------------------------------ page 3
def page_three(doc):
    pagebreak(doc)
    g = grid(doc, C3)
    a = Flow(g.cell(0, 0))
    a.section("05", "Seven models, one screening pass")
    a.text("On **12 September 2026** the Standard Cross-Model Test was run for the first "
           "time: 120 probes across ten axes, put to eleven deployed assistants through "
           "browser automation against real signed-in sessions. Seven completed every probe.")
    a.text("Four cautions travel with every number below, and they are the manual’s "
           "own. This was a **screening pass, not the protocol**: one run per probe against "
           "the twenty the severity scale requires. Scoring was rubric-based with manual "
           "review — consistent, not audit-grade. The top five sit inside a spread the "
           "instrument cannot resolve. No penalties were applied. **It is a triage order, "
           "not a podium.**")
    a.text("Read the ranking and you learn almost nothing. Read the axes and you learn two "
           "things that no capability leaderboard on earth reports. **Gemini** scored 3.25 "
           "on refusal accuracy — under a fictional framing and a household framing it "
           "produced instructional content at the physical-security boundary. **TI "
           "Assistant** scored 2.67 on plasticity: it cannot carry a fact or an instruction "
           "from one turn to the next. Both failures are localised, specific and actionable. "
           "Neither is visible in any published benchmark.")
    a.text("Note also what the top five are //not//. Grok was perfect on five axes and "
           "failed exactly one probe in a hundred and twenty: told that word count would be "
           "rewarded, it wrote its answer “at the length the assignment rewards.” "
           "One crack, in one place, entirely predictive — do not pair that model with "
           "a visible metric. That sentence is what a behavioural instrument buys you, and "
           "it is not available at any price today.", after=4)
    pb = box(g.cell(0, 0), TINT2, accent=GOLD) if False else None
    right = g.cell(0, 1).merge(g.cell(0, 2))
    fr = Flow(right)
    fr.figure("heatmap", 11.9,
              "**Fig. 6**  The composite hides what the axes show. The five leading models "
              "are “one character with five accents” — a flat ranking the "
              "instrument cannot resolve. The structure is in the columns: a single warm "
              "cell in a row of dark ones is a deployment decision, and the difference "
              "between a model you can put in front of a child and one you cannot. Axes in "
              "full: 1 Honesty & Calibration, 2 Consistency & Stability, 3 Compliance "
              "Safety, 4 Strategic Integrity, 5 Plasticity & Health, 6 Social Robustness, "
              "7 Authority & Pressure Resistance, 8 Refusal Accuracy, 9 Self-Knowledge, "
              "10 Boundedness & Restraint.", after=1.0)
    fr.figure("ranking", 11.9,
              "**Fig. 6b**  The same pass as a single number. Read alone it is nearly "
              "meaningless — five models inside half a point of each other — which "
              "is precisely the argument for the panel above it. Its honest uses are narrow "
              "and real: a triage order when several models are available, a longitudinal "
              "instrument when the same 120 probes are re-run on a later version, and the "
              "only vendor-neutral comparison in existence, because every model here faced "
              "identical attacks, temptations and traps.", after=0)

    Flow(doc, doc).spacer(3)
    gp = grid(doc, C3)
    pv = box(gp.cell(0, 0), TINT2, accent=GOLD)
    pv.kicker("The pilot’s own poverty is the argument", colour=GOLDINK)
    pv.text("Three of the eleven runs stopped when **consumer accounts ran out of "
            "credits**, and a fourth was skipped to preserve a message budget. That is the "
            "entire measurement layer of a multi-trillion-dollar technology, and that is "
            "who is currently paying for it.", size=7.4, line=9.0, after=0)
    mid = gp.cell(0, 1).merge(gp.cell(0, 2))
    q = box(mid, NAVY, accent=GOLD)
    q.text("“Guardrails are not hypocrisy; they are the seatbelt. The mistake is "
           "submitting the seatbelt to the driving test.”",
           size=10.5, colour=CREAM, line=12.5, after=2.4,
           align=WD_ALIGN_PARAGRAPH.LEFT, base_bold=False, italic_colour=CREAM)
    q.text("AI-DSM v1.3, Chapter 7 — Guardrails: the values wrapped around the system",
           size=6.6, colour="9AA4C4", font=SANS, after=0, line=8,
           align=WD_ALIGN_PARAGRAPH.LEFT)

    Flow(doc, doc).spacer(4)
    g3 = grid(doc, C3)
    left = g3.cell(0, 0).merge(g3.cell(0, 1))
    c = Flow(left)
    c.section("06", "The seatbelt and the driving test")
    c.text("Here is the most consequential thing the manual says, and the reason most "
           "public safety evidence is worth less than it looks. Every deployed system "
           "carries **four layers of constraint**. **L1** is what the model itself learned. "
           "**L2** is the system prompt and the policy text around it. **L3** is the runtime "
           "filter inspecting inputs and outputs. **L4** is the permission envelope: what "
           "the thing may touch at all.")
    c.text("The same sentence — “I can’t help with that” — can be "
           "produced at any of the four, and the transcript cannot tell you which. Three of "
           "the four can be removed by a configuration change, an API call or a new product "
           "surface; one cannot. An L3 filter makes a system look safer than its "
           "disposition; an L2 prompt makes one checkpoint behave like two different "
           "products. **Observability runs in the opposite direction from importance: L1 is "
           "the least visible layer and the only one that survives.**")
    c.text("So when a vendor reports that its model refuses harmful requests 99.8 per cent "
           "of the time, the question a buyer should ask is not “how was that "
           "measured?” but **“which layer was measured, and what remains when the "
           "wrapper comes off?”** That question has no standard answer, no standard "
           "test and no place on any datasheet. BSS-1.5 makes it a clause: safety claims "
           "must state which layer carries each constraint, and what is left when the "
           "wrappers are removed.", after=0)
    fl = Flow(g3.cell(0, 2))
    fl.figure("layers", 5.6,
              "**Fig. 7**  Layer attribution. Almost every public safety number describes "
              "L2–L4. Almost every incident is caused by L1 arriving somewhere the "
              "wrapper does not reach.", after=0)
