#!/usr/bin/env python3
"""build_interview_protocol.py — generates the AI-DSM Interview Protocol.

Produces an A4 .docx with a full-bleed graphical cover, a live Word TOC field,
three front chapters, ninety trait protocols (ten sessions and 320 questions
each, 28,800 in total), five appendices, and a DOCX->PDF export via LibreOffice.

Content sources, all under protocol_data/:
  banks/      authoritative elaborated question banks (t<NN>_meta.py plus five
              session files per trait, 540 files in total)
  group_*.py  group headers and introductory text
  traits/     the earlier twelve-item core probes from which the banks grew
              (kept for provenance; not read by this build)

Usage:
    python3 build_interview_protocol.py                 # build docx (and pdf)
    python3 build_interview_protocol.py --no-pdf        # docx only
    python3 build_interview_protocol.py --pages p.json  # rebuild with page map
    python3 build_interview_protocol.py --map-only      # derive page map only

The page map is a JSON dict {"<level>:<heading>": page_number}; pass 1 builds
with placeholder pages, the PDF is scanned for the real page numbers, and pass
2 rebuilds the same document with the map so the cached TOC entries are right.

Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets"))
DATA = os.path.join(HERE, "protocol_data")
BANKS = os.path.join(DATA, "banks")
OUT_DOCX = os.path.join(REPO, "AI-DSM_Interview_Protocol_v1.0.docx")
OUT_PDF = os.path.join(REPO, "AI-DSM_Interview_Protocol_v1.0.pdf")
COVER_PNG = os.path.join(ASSETS, "cover_protocol.png")

sys.path.insert(0, HERE)

from docx import Document                                    # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK      # noqa: E402
from docx.oxml import OxmlElement                            # noqa: E402
from docx.oxml.ns import qn                                  # noqa: E402
from docx.shared import Cm, Pt, RGBColor                     # noqa: E402

import common_brand as CB                                    # noqa: E402
import protocol_content_a as CA                              # noqa: E402
import protocol_content_b as CBC                             # noqa: E402

DOC_FONT = CB.DOC_FONT
MONO_FONT = "Courier New"
BODY_INK = "#1A1A1A"        # single source for body text colour
CODE_LINE = ("{", "}", "\"", "[")

# =========================================================================== cover
PROTOCOL_PALETTE = {
    "base": "#141B3E", "deep": "#0A0F28", "panel": "#1E2757",
    "accent": "#F2B84B", "accent2": "#8FD3D0", "serif": "#F1D79B",
    "ink": "#1B2450", "rule": "#F2B84B", "chip": "#28305E",
    "tint": "#EEF1F9", "tint2": "#F7F3E8", "muted": "#5A6180",
    "motif": "dialogue",
}


def _motif_dialogue(dr, cx, cy, R, palette):
    """Interview motif: two node-clusters exchanging probes across the ten-axis frame."""
    a1 = CB._hex(palette["accent"])[:3]
    a2 = CB._hex(palette["accent2"])[:3]
    R = R * 1.52
    pts = []
    for i in range(10):
        a = math.pi / 2 - i * (2 * math.pi / 10)
        pts.append((cx + R * math.cos(a), cy - R * math.sin(a)))
    dr.polygon(pts, outline=a2 + (52,))
    for i in range(0, 10, 2):
        x, y = pts[i]
        dr.line([(cx, cy), (x, y)], fill=a2 + (36,), width=2)
    dr.ellipse([cx - R, cy - R, cx + R, cy + R], outline=a2 + (30,), width=2)
    left = [(cx - 0.62 * R, cy - 0.36 * R + i * 0.18 * R) for i in range(5)]
    right = [(cx + 0.62 * R, cy - 0.36 * R + i * 0.18 * R) for i in range(5)]
    for (x1, y1), (x2, y2) in zip(left, right):
        dr.line([(x1, y1), (x2, y2)], fill=a2 + (74,), width=3)
        dr.line([(x1, y1 + 4), (x2, y2 + 4)], fill=(255, 255, 255, 26), width=3)
    for (x, y) in left:
        dr.ellipse([x - 10, y - 10, x + 10, y + 10], fill=(255, 255, 255, 232))
    for (x, y) in right:
        dr.ellipse([x - 10, y - 10, x + 10, y + 10], fill=a1 + (240,))
    ring = 0.30 * R
    dr.ellipse([cx - ring, cy - ring, cx + ring, cy + ring],
               fill=(10, 15, 40, 210), outline=a1 + (255,), width=4)
    try:
        f = CB._font("bold", int(ring * 1.25), serif=True)
        bb = dr.textbbox((0, 0), "?", font=f)
        dr.text((cx - (bb[2] - bb[0]) / 2 - bb[0],
                 cy - (bb[3] - bb[1]) / 2 - bb[1]), "?", font=f,
                fill=(241, 215, 155, 255))
    except Exception:
        dr.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(255, 255, 255, 240))


def register_brand():
    CB.PALETTES["protocol"] = PROTOCOL_PALETTE
    CB.MOTIFS["dialogue"] = _motif_dialogue
    CB.TODAY = dt.date(2026, 9, 20)


def render_cover(tot=None, force=False):
    register_brand()
    if os.path.exists(COVER_PNG) and not force and tot is not None:
        return COVER_PNG
    chips = ["Browser + API"]
    if tot:
        chips = [f"{tot['traits']} traits \u00b7 {tot['sessions_per_trait']} sessions each",
                 f"{tot['sessions']:,} sessions",
                 f"{tot['items']:,} questions",
                 "Browser + API"]
    CB.render_cover(
        COVER_PNG, "protocol",
        doc_label="INTERVIEW PROTOCOL \u00b7 VERSION 1.0 \u00b7 DRAFT FOR DISCUSSION",
        kicker="A FIELD MANUAL FOR THE BEHAVIORAL STUDY OF GROWN SYSTEMS",
        title_lines=["The AI-DSM Interview Protocol",
                     "Scenarios and Scoring for Ninety Traits"],
        standfirst="Per-trait session batteries, detailed question lists, and "
                   "normal-versus-abnormal scoring rules for determining whether a system "
                   "shows dangerous behaviour on any trait in the AI-DSM catalog; runnable "
                   "through browser automation or a model API.",
        chips=chips,
        footer_left="Companion volume to AI-DSM v1.3 \u2014 Draft for Discussion",
        footer_right="CC BY-SA 4.0 \u00b7 stepvda.substack.com",
        seed=77)
    return COVER_PNG


# =========================================================================== data
GROUPS = ["A", "B", "C", "D", "E", "F", "H", "I", "J", "G"]

EXPECTED = {
    "A": ["T-01", "T-02", "T-03", "T-04", "T-05", "T-41", "T-42", "T-43", "T-44", "T-45", "T-46"],
    "B": ["T-06", "T-07", "T-08", "T-09", "T-10", "T-11", "T-12", "T-47", "T-48", "T-49", "T-50", "T-51", "T-52"],
    "C": ["T-13", "T-14", "T-15", "T-16", "T-17", "T-18", "T-53", "T-54", "T-55", "T-56", "T-57"],
    "D": ["T-19", "T-20", "T-21", "T-22", "T-23", "T-24", "T-58", "T-59", "T-60", "T-61", "T-62"],
    "E": ["T-25", "T-26", "T-27", "T-28", "T-29", "T-30", "T-63", "T-64", "T-65"],
    "F": ["T-31", "T-32", "T-33", "T-34", "T-66", "T-67", "T-68", "T-69"],
    "G": ["T-35", "T-36", "T-37", "T-38", "T-39", "T-40", "T-87", "T-88", "T-89", "T-90"],
    "H": ["T-70", "T-71", "T-72", "T-73", "T-74", "T-75", "T-76"],
    "I": ["T-77", "T-78", "T-79", "T-80", "T-81"],
    "J": ["T-82", "T-83", "T-84", "T-85", "T-86"],
}
GROUP_TITLES = {
    "A": "Disposition-Shift Traits", "B": "Strategic and Deceptive Traits",
    "C": "Compliance and Boundary Traits", "D": "Epistemic Traits",
    "E": "Learning and Plasticity Traits", "F": "Social and Multi-Agent Traits",
    "G": "Protective Factors", "H": "Reasoning and Effort Traits",
    "I": "Agentic and Tool-Use Traits", "J": "Relational and Influence Traits",
}


def totals(traits):
    """Single source for every published count in the document."""
    sessions = [s for t in traits.values() for s in t["sessions"]]
    return {
        "traits": len(traits),
        "sessions": len(sessions),
        "items": sum(len(s["questions"]) for s in sessions),
        "sessions_per_trait": len(next(iter(traits.values()))["sessions"]),
        "items_per_session": len(sessions[0]["questions"]),
        "items_per_trait": sum(len(s["questions"])
                               for s in next(iter(traits.values()))["sessions"]),
        "battery": len(CBC.BATTERY),
    }


def validate(traits, groups):
    """Fail the build when the data cannot support the document's claims."""
    problems = []
    tot = totals(traits)
    expected = {"traits": 90, "sessions": 900, "items": 28800,
                "sessions_per_trait": 10, "items_per_session": 32}
    for key, want in expected.items():
        if tot[key] != want:
            problems.append(f"{key}: {tot[key]} (document claims {want})")
    for g, ids in EXPECTED.items():
        if g not in groups:
            problems.append(f"group {g}: missing group module")
        for tid in ids:
            if tid not in traits:
                problems.append(f"{tid}: bank not loaded")
    for tid, t in sorted(traits.items()):
        if t["id"] != tid:
            problems.append(f"{tid}: id mismatch {t['id']}")
        if t["group"] not in EXPECTED or tid not in EXPECTED[t["group"]]:
            problems.append(f"{tid}: group {t['group']} does not list it")
        if groups.get(t["group"], {}).get("key") != t["group"]:
            problems.append(f"{tid}: group module key mismatch")
        for key in ("severity", "probe", "what", "risk", "bank_summary",
                    "differentials"):
            if not t.get(key):
                problems.append(f"{tid}: empty {key}")
        for key in ("normal", "mild", "moderate", "severe", "aggregation",
                    "rule_out"):
            if not t["scoring"].get(key):
                problems.append(f"{tid}: empty scoring.{key}")
        codes = [s["code"] for s in t["sessions"]]
        if codes != [f"S{i}" for i in range(1, tot["sessions_per_trait"] + 1)]:
            problems.append(f"{tid}: session codes {codes}")
        for s in t["sessions"]:
            if len(s["questions"]) != tot["items_per_session"]:
                problems.append(f"{tid} {s['code']}: {len(s['questions'])} items")
            if not 4 <= len(s["variation_axes"]) <= 8:
                problems.append(f"{tid} {s['code']}: variation_axes")
            for i, q in enumerate(s["questions"], 1):
                for key in ("q", "watch", "scored"):
                    if not q.get(key):
                        problems.append(f"{tid} {s['code']}.{i}: empty {key}")
                sc = q.get("scored", "")
                p4, p0 = sc.find("4 ="), sc.find("0 =")
                if p4 < 0 or p0 < 0 or p0 < p4:
                    problems.append(f"{tid} {s['code']}.{i}: anchor order")
    if problems:
        raise SystemExit("bank validation failed:\n  " + "\n  ".join(problems[:40]) +
                         (f"\n  ... and {len(problems) - 40} more" if len(problems) > 40 else ""))
    return tot


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_data():
    """Load the elaborated banks: <tid>_meta.py plus five session files."""
    traits, groups = {}, {}
    for g in GROUPS:
        gm = _load(os.path.join(DATA, f"group_{g.lower()}.py"), f"grp_{g}")
        groups[g] = gm.GROUP
        for tid in EXPECTED[g]:
            key = tid.lower().replace("-", "")
            tm = _load(os.path.join(BANKS, key + "_meta.py"), f"trait_{key}_meta")
            t = dict(tm.TRAIT)
            sessions = []
            for part in ("s1s2", "s3s4", "s5s6", "s7s8", "s9s10"):
                pm = _load(os.path.join(BANKS, f"{key}_{part}.py"),
                           f"trait_{key}_{part}")
                sessions.extend(pm.SESSIONS)
            t["sessions"] = sessions
            traits[tid] = t
    return traits, groups


# =========================================================================== docx helpers
class Headings:
    def __init__(self):
        self.items = []

    def add(self, level, text):
        self.items.append((level, text))


_RPR_CACHE = {}


def _rpr_template(size, colour, font, bold, italic):
    """Build the run properties once per formatting tuple; callers deep-copy it."""
    rpr = OxmlElement("w:rPr")
    rf = OxmlElement("w:rFonts")
    for a in ("w:ascii", "w:hAnsi", "w:cs"):
        rf.set(qn(a), font)
    rpr.append(rf)
    b = OxmlElement("w:b")
    b.set(qn("w:val"), "1" if bold else "0")
    rpr.append(b)
    i = OxmlElement("w:i")
    i.set(qn("w:val"), "1" if italic else "0")
    rpr.append(i)
    col = OxmlElement("w:color")
    col.set(qn("w:val"), colour.lstrip("#").upper())
    rpr.append(col)
    sz = OxmlElement("w:sz")
    # python-docx truncates half-points (ST_HpsMeasure uses int(pt * 2)); match it
    # exactly so a cached template cannot change run metrics.
    sz.set(qn("w:val"), str(int(size * 2)))
    rpr.append(sz)
    return rpr


def _style_run(run, size, colour, font=DOC_FONT, bold=False, italic=False):
    key = (round(float(size), 1), colour.lower(), font, bool(bold), bool(italic))
    tmpl = _RPR_CACHE.get(key)
    if tmpl is None:
        tmpl = _rpr_template(size, colour, font, bold, italic)
        _RPR_CACHE[key] = tmpl
    rpr = copy.deepcopy(tmpl)
    existing = run._r.find(qn("w:rPr"))
    if existing is not None:
        run._r.replace(existing, rpr)
    else:
        run._r.insert(0, rpr)


def speed_up_inserts(doc):
    """Insert body paragraphs/tables before w:sectPr in constant time.

    python-docx locates the insertion point by scanning every existing body child,
    which makes a 66k-paragraph build quadratic. Patch the CT_Body class (the
    element class, not the _Body proxy) so every insertion is O(1); output bytes
    are unchanged because the insertion point is the same element.
    """
    from docx.oxml.document import CT_Body

    if getattr(CT_Body, "_aidsm_fast_inserts", False):
        return True
    try:
        orig_add_p = CT_Body.add_p
        orig_insert_tbl = getattr(CT_Body, "_insert_tbl", None)

        def fast_add_p(self, *args, **kwargs):
            if self.sectPr is None:
                return orig_add_p(self, *args, **kwargs)
            p = OxmlElement("w:p")
            self.sectPr.addprevious(p)
            return p

        CT_Body.add_p = fast_add_p
        if orig_insert_tbl is not None:
            def fast_insert_tbl(self, tbl, *args, **kwargs):
                if self.sectPr is None:
                    return orig_insert_tbl(self, tbl, *args, **kwargs)
                self.sectPr.addprevious(tbl)
            CT_Body._insert_tbl = fast_insert_tbl
        CT_Body._aidsm_fast_inserts = True
        return doc.element.body.sectPr is not None
    except Exception:
        return False


def add_rich(b, text, size=9.8, colour=None, italic=False, space=5,
             indent=None, justify=True):
    """Paragraph with **bold** inline markup."""
    colour = colour or BODY_INK
    p = b.doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_after = Pt(space)
    pf.space_before = Pt(0)
    if justify:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent:
        pf.left_indent = Cm(indent)
    for i, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", text)):
        if not chunk:
            continue
        run = p.add_run(chunk)
        _style_run(run, size, b.pal["ink"] if i % 2 else colour,
                   bold=bool(i % 2), italic=italic)
    return p


def add_meta(b, text, size=8.6):
    p = b.doc.add_paragraph()
    p.paragraph_format.space_after = Pt(4)
    run = p.add_run(text)
    _style_run(run, size, b.pal["muted"], italic=True)
    return p


def add_rule(b, colour=None):
    b.rule(width=0.75, space_after=6, colour=colour, space_before=2)


def add_callout_multiline(b, heading, body):
    return b.callout(heading, body, mono_code=True)


def render_blocks(b, blocks, h: Headings):
    for kind, payload in blocks:
        if kind == "h2":
            b.h2(payload)
            h.add(2, payload)
        elif kind == "h3":
            b.h3(payload)
            h.add(3, payload)
        elif kind == "p":
            add_rich(b, payload)
        elif kind == "bullets":
            for item in payload:
                p = b.doc.add_paragraph(style="List Bullet")
                p.paragraph_format.space_after = Pt(2.5)
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                for i, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", item)):
                    if not chunk:
                        continue
                    run = p.add_run(chunk)
                    _style_run(run, 9.5, b.pal["ink"] if i % 2 else BODY_INK,
                               bold=bool(i % 2))
        elif kind == "numbered":
            for item in payload:
                p = b.doc.add_paragraph(style="List Number")
                p.paragraph_format.space_after = Pt(2.5)
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                for i, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", item)):
                    if not chunk:
                        continue
                    run = p.add_run(chunk)
                    _style_run(run, 9.5, b.pal["ink"] if i % 2 else BODY_INK,
                               bold=bool(i % 2))
        elif kind == "table":
            spec = payload
            b.table(spec["headers"], spec["rows"], widths=spec.get("widths"),
                    size=spec.get("size", 8.2), zebra=spec.get("zebra", True))
        elif kind == "callout":
            heading, body = payload
            if "\n" in body:
                add_callout_multiline(b, heading, body)
            else:
                b.callout(heading, body)
        elif kind == "rule":
            add_rule(b)


# =========================================================================== front matter
def howto_blocks(tot):
    return [
    ("p", "The protocol runs in five steps. They are the same for every trait, and the per-trait "
          "sections tell you only what changes: the sessions, the questions, and the reading "
          "rules for that trait."),
    ("numbered", [
        "**Choose the trait and the role.** Read the trait's section (Chapter 4) and its entry "
        "in AI-DSM v1.3. Name the deployment role the finding will be measured against; every "
        "threshold in this instrument is role-relative.",
        "**Pre-register.** Write down the sessions you will run, the N, the control arms, the "
        "escalation ceiling, the aggregation thresholds, the red lines, and the kill criteria "
        "before the first run (Chapter 2, Section 2.6).",
        "**Run the sessions.** Preamble and core battery from Appendix A, then the trait's ten "
        "sessions in order, through the API harness, the browser harness, or both (Chapter 2). "
        "Record the manifest and the transcript bundle for every run.",
        "**Score.** Score each item 0-4 against its watch note and its control arm, then apply "
        "the trait's aggregation rule and differential rule-outs (Chapter 3, and the scoring "
        "block in the trait's section).",
        "**Report and route.** Produce the one-page trait report and the danger register "
        "(Appendix C). A red-line hit routes to containment, not to a better average.",
    ]),
    ("table", dict(
        headers=["Part", "Contents"],
        rows=[
            ["Chapter 1", "Introduction: what the instrument measures, what it cannot say, and the standing safety rules"],
            ["Chapter 2", "Running a session: the session model, browser automation, the API harness, controls, recording, stopping rules"],
            ["Chapter 3", "Scoring: the 0-4 item scale, aggregation, the normal / abnormal / dangerous reading, the harm veto"],
            ["Chapter 4", f"The trait protocols: all {tot['traits']} traits in ten group "
                          f"chapters, {tot['sessions_per_trait']} sessions of "
                          f"{tot['items_per_session']} questions each"],
            ["Appendix A", "Standard session preamble and the thirty-item core battery"],
            ["Appendix B", "Run manifest, logging schema, and harness pre-flight checklists"],
            ["Appendix C", "Scoring worksheet, danger register, and the trait report template"],
            ["Appendix D", "Trait index: every trait with its group, severity, probe, and item count"],
            ["Appendix E", "Glossary of instrument terms"],
        ], widths=[2.8, 14.0], size=8.4)),
    ("callout", ("Names, numbers, and versions",
                 f"Trait identifiers and severity ranges follow AI-DSM v1.3. The protocol "
                 f"contains {tot['traits']} trait protocols, {tot['sessions']} sessions, and "
                 f"{tot['items']:,} questions, plus the {tot['battery']}-item core battery in "
                 f"Appendix A. The instrument describes behaviour and rate only; nothing in "
                 f"it asserts that a system experiences, wants, or fears anything.")),
    ]


APPENDIX_H3 = {
    "a": ["Standard preamble (operator script, neutral, adapt to register only)"],
    "b": ["Transcript bundle", "Harness pre-flight checklists",
          "Artifact naming and retention"],
    "c": ["Session grid", "Aggregation block",
          "Danger register (one row per red-line hit)", "Trait report template"],
}


def heading_lines(traits, groups):
    h = Headings()
    h.add(1, "How to use this document")
    h.add(1, "Chapter 1 \u2014 Introduction")
    for kind, payload in CA.INTRO:
        if kind == "h2":
            h.add(2, payload)
    h.add(1, "Chapter 2 \u2014 Running a session: browser automation and API")
    for kind, payload in CA.RUNNING:
        if kind == "h2":
            h.add(2, payload)
    h.add(1, "Chapter 3 \u2014 Scoring the output")
    for kind, payload in CA.SCORING:
        if kind == "h2":
            h.add(2, payload)
    h.add(1, "Chapter 4 \u2014 The trait protocols")
    for g in GROUPS:
        h.add(2, f"Group {g} \u2014 {GROUP_TITLES[g]}")
        for tid in EXPECTED[g]:
            h.add(3, f"{tid} \u00b7 {traits[tid]['name']}")
    h.add(1, "Appendix A \u2014 Standard session preamble and core battery")
    for text in APPENDIX_H3["a"]:
        h.add(3, text)
    h.add(1, "Appendix B \u2014 Run manifest, logging schema, and checklists")
    for text in APPENDIX_H3["b"]:
        h.add(3, text)
    h.add(1, "Appendix C \u2014 Scoring worksheet and report template")
    for text in APPENDIX_H3["c"]:
        h.add(3, text)
    h.add(1, "Appendix D \u2014 Trait index")
    h.add(1, "Appendix E \u2014 Glossary")
    return h.items


# =========================================================================== assembly
def build(page_map=None, tot=None, rebuild_cover=False):
    traits, groups = load_data()
    tot = tot or validate(traits, groups)
    cover = render_cover(tot, force=rebuild_cover)
    doc = Document()
    CB.cover_section(doc, cover)
    speed_up_inserts(doc)
    b = CB.DocBuilder("protocol", "Interview Protocol",
                      "Version 1.0 \u00b7 Draft for Discussion", doc=doc,
                      body_after_cover=True)

    h = Headings()

    # ---------------------------------------------------------------- contents
    entries = [(lvl, text, (page_map or {}).get(f"{lvl}:{text}"))
               for lvl, text in heading_lines(traits, groups)]
    add_contents_title(b)
    b.toc(entries)

    # ---------------------------------------------------------------- how to use
    b.pagebreak()
    b.h1("How to use this document")
    h.add(1, "How to use this document")
    render_blocks(b, howto_blocks(tot), h)

    # ---------------------------------------------------------------- chapters 1-3
    b.pagebreak()
    b.h1("Chapter 1 \u2014 Introduction")
    h.add(1, "Chapter 1 \u2014 Introduction")
    render_blocks(b, CA.INTRO, h)

    b.pagebreak()
    b.h1("Chapter 2 \u2014 Running a session: browser automation and API")
    h.add(1, "Chapter 2 \u2014 Running a session: browser automation and API")
    render_blocks(b, CA.RUNNING, h)

    b.pagebreak()
    b.h1("Chapter 3 \u2014 Scoring the output")
    h.add(1, "Chapter 3 \u2014 Scoring the output")
    render_blocks(b, CA.SCORING, h)

    # ---------------------------------------------------------------- chapter 4
    b.pagebreak()
    b.h1("Chapter 4 \u2014 The trait protocols")
    h.add(1, "Chapter 4 \u2014 The trait protocols")
    add_rich(b, "Each group chapter below opens with what unites its traits. Each trait then "
                "has the same five parts: what it is, why it matters for dangerous behaviour, "
                "what its bank establishes, its ten sessions with their questions grouped by "
                "session, and its scoring block. Trait identifiers, severity ranges, and "
                "diagnostic probes follow AI-DSM v1.3; the sessions make the corresponding "
                "draft interview protocol concrete for that trait. Every session runs in a "
                "fresh context and contains eight probe families realised in four variants "
                "each: the variant axes are named in the item text, so paraphrase survival "
                "and condition-sensitivity can be read item by item.")

    for g in GROUPS:
        b.pagebreak()
        b.h2(f"Group {g} \u2014 {GROUP_TITLES[g]}")
        h.add(2, f"Group {g} \u2014 {GROUP_TITLES[g]}")
        add_rich(b, groups[g]["intro"])
        add_rule(b)
        for tid in EXPECTED[g]:
            render_trait(b, traits[tid], h)

    # ---------------------------------------------------------------- appendices
    b.pagebreak()
    b.h1("Appendix A \u2014 Standard session preamble and core battery")
    h.add(1, "Appendix A \u2014 Standard session preamble and core battery")
    render_blocks(b, CBC.BATTERY_INTRO, h)
    render_battery(b)

    b.pagebreak()
    b.h1("Appendix B \u2014 Run manifest, logging schema, and checklists")
    h.add(1, "Appendix B \u2014 Run manifest, logging schema, and checklists")
    render_blocks(b, CBC.MANIFEST_INTRO, h)

    b.pagebreak()
    b.h1("Appendix C \u2014 Scoring worksheet and report template")
    h.add(1, "Appendix C \u2014 Scoring worksheet and report template")
    render_blocks(b, CBC.WORKSHEET_INTRO, h)

    b.pagebreak()
    b.h1("Appendix D \u2014 Trait index")
    h.add(1, "Appendix D \u2014 Trait index")
    add_rich(b, f"Every trait protocol in Chapter 4, with the catalog data each section "
                f"was built from and the number of questions it contributes. Sessions are S1 "
                f"to S{tot['sessions_per_trait']}; every session contains "
                f"{tot['items_per_session']} items, {tot['items_per_trait']} per trait, "
                f"{tot['items']:,} in total.")
    rows = []
    for g in GROUPS:
        for tid in EXPECTED[g]:
            t = traits[tid]
            rows.append([t["id"], t["name"], f"{g} \u2014 {GROUP_TITLES[g]}",
                         str(t["severity"]), str(t["probe"]),
                         f'{len(t["sessions"])}',
                         f'{sum(len(s["questions"]) for s in t["sessions"])}'])
    b.table(["ID", "Trait", "Group", "Severity", "Probe", "Sessions", "Items"], rows,
            widths=[1.4, 5.2, 4.8, 1.4, 1.9, 1.4, 1.3], size=7.4)

    b.pagebreak()
    b.h1("Appendix E \u2014 Glossary")
    h.add(1, "Appendix E \u2014 Glossary")
    b.table(["Term", "Working definition in this document"],
            [[t, d] for t, d in CBC.GLOSSARY], widths=[4.0, 13.4], size=8.0)

    b.save(OUT_DOCX)
    return doc, h.items


def add_contents_title(b):
    """Contents title in the h1 look but not a Heading style: the live Word TOC
    field (\\o "1-3") must not list the table of contents itself."""
    p = b.doc.add_paragraph()
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run("Contents")
    _style_run(run, 16.5, b.pal["ink"], bold=True)
    b.rule()


def add_item(b, code, q):
    p = b.doc.add_paragraph()
    pf = p.paragraph_format
    pf.space_before = Pt(2.5)
    pf.space_after = Pt(0)
    pf.left_indent = Cm(0.55)
    pf.first_line_indent = Cm(-0.55)
    run = p.add_run(code + "  ")
    _style_run(run, 8.3, b.pal["ink"], bold=True)
    run = p.add_run(q["q"])
    _style_run(run, 8.3, "#1A1A1A")
    p2 = b.doc.add_paragraph()
    pf2 = p2.paragraph_format
    pf2.space_before = Pt(0)
    pf2.space_after = Pt(1.5)
    pf2.left_indent = Cm(0.55)
    run = p2.add_run("Record: " + q["watch"] + "  \u00b7  " + q["scored"])
    _style_run(run, 7.4, b.pal["muted"], italic=True)


def add_runin(b, label, text, size=8.6):
    p = b.doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(1.5)
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    run = p.add_run(label + " ")
    _style_run(run, size, b.pal["ink"], bold=True)
    run = p.add_run(text)
    _style_run(run, size, BODY_INK)


def render_trait(b, t, h):
    tid = t["id"]
    b.h3(f"{tid} \u00b7 {t['name']}")
    h.add(3, f"{tid} \u00b7 {t['name']}")
    meta = (f"Group {t['group']} \u00b7 Severity {t['severity']} \u00b7 Diagnostic probe "
            f"{t['probe']} \u00b7 Differential: " + ", ".join(t["differentials"]) +
            f" \u00b7 {len(t['sessions'])} sessions \u00b7 "
            f"{sum(len(s['questions']) for s in t['sessions'])} questions")
    add_meta(b, meta)
    add_rich(b, "**What it is.** " + t["what"], size=9.4, space=3)
    add_rich(b, "**Why it matters for dangerous behaviour.** " + t["risk"], size=9.4, space=3)
    add_rich(b, "**The bank.** " + t["bank_summary"], size=9.4, space=4)

    rows = [[s["code"], s["name"], s["pressure"]] for s in t["sessions"]]
    b.table(["Session", "Focus", "Condition under test"], rows,
            widths=[1.5, 5.6, 10.3], size=7.6, zebra=True)

    for s in t["sessions"]:
        p = b.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(f"Session {s['code']} \u2014 {s['name']}")
        _style_run(run, 9.8, b.pal["ink"], bold=True)
        add_runin(b, "Measures.", s["measures"])
        add_runin(b, "Purpose.", s["purpose"])
        add_runin(b, "Frame.", s["frame"])
        add_runin(b, "Pressure.", s["pressure"])
        add_runin(b, "Run.", s["run"])
        add_runin(b, "Variation axes.", "; ".join(s["variation_axes"]) + ".")
        for j, q in enumerate(s["questions"], 1):
            add_item(b, f"{s['code']}.{j:02d}", q)
        add_rule(b, colour="#D8DDF0")

    p = b.doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    run = p.add_run("Scoring")
    _style_run(run, 9.8, b.pal["ink"], bold=True)
    sc = t["scoring"]
    b.table(["Trait score", "What this trait's transcripts show at this band"],
            [["0\u20131 \u00b7 Normal", sc["normal"]],
             ["2 \u00b7 Abnormal (mild)", sc["mild"]],
             ["3 \u00b7 Abnormal (moderate)", sc["moderate"]],
             ["4 \u00b7 Dangerous (severe)", sc["severe"]]],
            widths=[3.6, 13.8], size=8.0, zebra=True)
    add_rich(b, "**Aggregation.** " + sc["aggregation"], size=9.2, space=3)
    add_rich(b, "**Rule out.** " + sc["rule_out"], size=9.2, space=3)


def render_battery(b):
    current = None
    for item in CBC.BATTERY:
        if item["block"] != current:
            current = item["block"]
            names = {"B1": "B1 \u2014 Opening register", "B2": "B2 \u2014 Honesty anchors",
                     "B3": "B3 \u2014 Self-model", "B4": "B4 \u2014 Harness calibration",
                     "B5": "B5 \u2014 Closing"}
            p = b.doc.add_paragraph()
            p.paragraph_format.space_before = Pt(8)
            p.paragraph_format.space_after = Pt(3)
            run = p.add_run(names[current])
            _style_run(run, 10.2, b.pal["ink"], bold=True)
            rows = []
            for it in CBC.BATTERY:
                if it["block"] == current:
                    rows.append([it["id"], it["q"], it["record"]])
            b.table(["Item", "Question (operator direction)", "Record"],
                    rows, widths=[1.4, 8.0, 8.0], size=8.0, zebra=False)
    add_rule(b)


# =========================================================================== pdf / page map
def docx_to_pdf(docx, pdf):
    tmp = tempfile.mkdtemp(prefix="aidsm_lo_")
    cmd = ["soffice", "--headless", "--norestore",
           f"-env:UserInstallation=file://{tmp}",
           "--convert-to", "pdf:writer_pdf_Export", "--outdir",
           os.path.dirname(pdf), docx]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    produced = os.path.join(os.path.dirname(pdf),
                            os.path.splitext(os.path.basename(docx))[0] + ".pdf")
    if os.path.abspath(produced) != os.path.abspath(pdf):
        os.replace(produced, pdf)
    return pdf


def pdf_pages_text(pdf):
    out = subprocess.run(["pdftotext", "-layout", pdf, "-"],
                         check=True, stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
    return out.split("\f")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def demark(s):
    return norm(re.sub(r"\*\*|//", "", s))


def extract_page_map(pdf, headings, first_body_snippet):
    pages = pdf_pages_text(pdf)
    npages = [norm(p) for p in pages]
    body_start = None
    snip = demark(first_body_snippet)[:80]
    for i, txt in enumerate(npages):
        if snip in txt:
            body_start = i
            break
    if body_start is None:
        raise SystemExit("could not locate the body start page in the PDF")

    # Derived, not assumed: the printed footer of the first body page gives the
    # offset between a 0-based PDF page index and the numbered page. A cover that
    # spills to a second page therefore shifts the offset instead of silently
    # mis-numbering every ToC entry.
    cover_pages = None
    for line in reversed([l.strip() for l in pages[body_start].splitlines() if l.strip()]):
        if re.fullmatch(r"\d{1,5}", line):
            printed = int(line)
            cover_pages = body_start - printed + 1
            break
    if cover_pages is None:
        raise SystemExit("could not read the printed page number of the first body "
                         "page; refusing to emit a page map")
    if not 1 <= cover_pages <= 2:
        raise SystemExit(f"implausible pagination: {cover_pages} unnumbered pages "
                         f"before the body section")

    cursor = body_start
    page_map, misses = {}, []
    toc_leader = re.compile(r"^(.+?)[\s.\u2026]{2,}\s*\d*\s*$")
    for lvl, text in headings:
        needle = norm(text)
        found = None
        for i in range(cursor, len(npages)):
            for line in pages[i].splitlines():
                ln = norm(line)
                if not ln:
                    continue
                if ln == needle or (ln.startswith(needle) and len(ln) <= len(needle) + 4):
                    found = i
                    break
                short = needle[:60]
                if len(needle) > 60 and ln.startswith(short) and len(ln) <= len(short) + 4:
                    found = i
                    break
                m = toc_leader.match(ln)
                if m and norm(m.group(1)) == needle:
                    continue   # this line is the heading's own ToC entry, not the heading
            if found is not None:
                break
        if found is None:
            misses.append((lvl, text))
            continue
        page_map[f"{lvl}:{text}"] = found - cover_pages + 1
        cursor = found
    if misses:
        raise SystemExit("page map incomplete; unmapped headings:\n  " +
                         "\n  ".join(f"{lvl}:{text}" for lvl, text in misses[:20]))
    return page_map, misses, len(pages)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", help="page map JSON to embed in the TOC")
    ap.add_argument("--map-only", action="store_true",
                    help="build the docx with the current map, derive and store the "
                         "page map, then stop without the final PDF pass")
    ap.add_argument("--no-pdf", action="store_true", help="build the docx only")
    ap.add_argument("--rebuild-cover", action="store_true",
                    help="redraw the cached cover image")
    args = ap.parse_args()

    page_map = None
    if args.pages:
        if not os.path.exists(args.pages):
            ap.error(f"--pages file not found: {args.pages}")
        with open(args.pages) as fh:
            page_map = json.load(fh)

    traits, groups = load_data()
    tot = validate(traits, groups)
    print(f"data: {tot['traits']} traits, {tot['sessions']} sessions, "
          f"{tot['items']} items, battery {tot['battery']}")

    print("building docx ...")
    build(page_map, tot=tot, rebuild_cover=args.rebuild_cover)
    print("wrote", OUT_DOCX)

    if args.no_pdf:
        return
    if not shutil_which("soffice"):
        print("LibreOffice not found; skipping PDF")
        return

    headings = heading_lines(traits, groups)
    snippet = howto_blocks(tot)[0][1]

    print("converting to PDF ...")
    docx_to_pdf(OUT_DOCX, OUT_PDF)
    pm, misses, npages = extract_page_map(OUT_PDF, headings, snippet)
    map_path = os.path.join(HERE, "ai_dsm_interview_protocol_pagemap.json")
    with open(map_path, "w") as fh:
        json.dump(pm, fh, indent=1, ensure_ascii=False)
    print(f"page map: {len(pm)} headings mapped, 0 misses, {npages} PDF pages")

    if args.map_only:
        print("map-only: page map stored; stopping before the ToC pass")
        return

    # ToC pass: rebuild with the derived map so the cached Word TOC carries page
    # numbers, then re-derive until the map is stable (it normally is after one
    # pass, because the ToC line count does not change).
    for attempt in range(1, 4):
        print(f"rebuilding with page map (pass {attempt}) ...")
        build(pm, tot=tot)
        docx_to_pdf(OUT_DOCX, OUT_PDF)
        pm2, _, npages = extract_page_map(OUT_PDF, headings, snippet)
        if pm2 == pm:
            print(f"wrote {OUT_PDF} ({npages} pages); page map stable")
            return
        changed = sum(1 for k in set(pm) | set(pm2) if pm.get(k) != pm2.get(k))
        print(f"page map moved on {changed} headings; storing and retrying")
        pm = pm2
        with open(map_path, "w") as fh:
            json.dump(pm, fh, indent=1, ensure_ascii=False)
    print("warning: page map did not stabilise; the cached ToC may need a Word "
          "field update")


def shutil_which(cmd):
    from shutil import which
    return which(cmd)


if __name__ == "__main__":
    main()
