#!/usr/bin/env python3
"""paper_docx_kit.py — layout helpers for the .docx edition of the paper.

Word has no multi-column magazine grid that survives editing, so the .docx
edition rebuilds the five-page grid out of borderless tables: one table per
band, fixed column widths, explicit page breaks.  That keeps the document
editable (it is real text, not a picture of text) while holding the shape of
the PDF.  Everything here is the small set of XML primitives python-docx does
not expose: shading, cell padding, per-side borders, inline run shading.

Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import os

from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor, Emu

# ---------------------------------------------------------------- palette
NAVY = "16203F"
DEEP = "0A0E22"
GOLD = "F2B84B"
GOLDINK = "8A6410"
CREAM = "F1D79B"
MUTED = "5F6683"
DIM = "8E97B8"
TINT = "EDF0F8"
TINT2 = "F8F4E9"
ROSE = "B44A5E"
GREEN = "3E8A6E"
RULE = "C6CCDE"
WHITE = "FFFFFF"
PAPER = "F6F7FB"

SERIF = "Cambria"     # Caladea is its metric-compatible twin on Linux/LO
SANS = "Calibri"      # Carlito likewise


# ---------------------------------------------------------------- xml bits
def _el(tag, **attrs):
    e = OxmlElement(tag)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    return e


def shade(target, fill):
    """Shade a cell or a paragraph."""
    pr = (target._tc.get_or_add_tcPr() if hasattr(target, "_tc")
          else target.paragraph_format.element.get_or_add_pPr())
    for old in pr.findall(qn("w:shd")):
        pr.remove(old)
    pr.append(_el("w:shd", val="clear", color="auto", fill=fill))


def cell_pad(cell, top=0.10, left=0.18, bottom=0.10, right=0.18):
    """Cell padding in centimetres."""
    tcPr = cell._tc.get_or_add_tcPr()
    mar = _el("w:tcMar")
    for side, cm in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        mar.append(_el("w:" + side, w=int(cm * 567), type="dxa"))
    tcPr.append(mar)


def borders(cell, **sides):
    """borders(cell, left=(colour, eighths_of_a_point), top=..., ...)"""
    tcPr = cell._tc.get_or_add_tcPr()
    bd = tcPr.find(qn("w:tcBorders")) or _el("w:tcBorders")
    for side, spec in sides.items():
        if spec is None:
            bd.append(_el("w:" + side, val="nil"))
        else:
            colour, sz = spec
            bd.append(_el("w:" + side, val="single", sz=sz, space="0", color=colour))
    tcPr.append(bd)


def no_borders(table):
    tbl = table._tbl
    pr = tbl.tblPr
    bd = _el("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        bd.append(_el("w:" + side, val="none", sz="0", space="0", color="auto"))
    pr.append(bd)


def para_border(p, side="bottom", colour=GOLD, sz=12, space=2):
    pPr = p.paragraph_format.element.get_or_add_pPr()
    bdr = pPr.find(qn("w:pBdr")) or _el("w:pBdr")
    bdr.append(_el("w:" + side, val="single", sz=sz, space=space, color=colour))
    pPr.append(bdr)


def keep_together(p):
    p.paragraph_format.element.get_or_add_pPr().append(_el("w:keepNext", val="true"))


def fixed_layout(table, widths_cm):
    """Turn autofit off and pin every column, which Word otherwise ignores."""
    table.autofit = False
    table._tbl.tblPr.append(_el("w:tblLayout", type="fixed"))
    grid = table._tbl.find(qn("w:tblGrid"))
    if grid is not None:
        table._tbl.remove(grid)
    grid = _el("w:tblGrid")
    for w in widths_cm:
        grid.append(_el("w:gridCol", w=int(w * 567)))
    table._tbl.insert(1, grid)
    for row in table.rows:
        for cell, w in zip(row.cells, widths_cm):
            cell.width = Cm(w)


def spacing(p, before=0, after=0, line=None):
    pf = p.paragraph_format
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if line:
        pf.line_spacing = Pt(line)


# ---------------------------------------------------------------- rich text
def _style_run(r, size, colour, font, bold=False, italic=False, caps=False,
               track=None, chip=None):
    r.font.size = Pt(size)
    r.font.name = font
    r.font.color.rgb = RGBColor.from_string(colour)
    r.bold, r.italic = bold, italic
    rPr = r._r.get_or_add_rPr()
    for tag in ("w:rFonts",):
        for e in rPr.findall(qn(tag)):
            e.set(qn("w:ascii"), font)
            e.set(qn("w:hAnsi"), font)
            e.set(qn("w:cs"), font)
    if caps:
        rPr.append(_el("w:caps", val="true"))
    if track:
        rPr.append(_el("w:spacing", val=int(track * 20)))
    if chip:
        rPr.append(_el("w:shd", val="clear", color="auto", fill=chip))


def rich(p, text, size=8.5, colour=NAVY, font=SERIF, bold_colour=None,
         italic_colour=None, caps=False, track=None, base_bold=False,
         chip_fill=NAVY, chip_colour=GOLD):
    """Mini markup: **bold**, //italic//, [[chip]] for an inline tag."""
    bold_colour = bold_colour or colour
    italic_colour = italic_colour or colour
    i, n = 0, len(text)
    buf = ""

    def flush(**kw):
        nonlocal buf
        if buf:
            _style_run(p.add_run(buf), size, kw.pop("colour", colour), font,
                       caps=caps, track=track, **kw)
            buf = ""

    while i < n:
        if text.startswith("**", i):
            flush(bold=base_bold)
            j = text.index("**", i + 2)
            _style_run(p.add_run(text[i + 2:j]), size, bold_colour, font,
                       bold=True, caps=caps, track=track)
            i = j + 2
        elif text.startswith("//", i):
            flush(bold=base_bold)
            j = text.index("//", i + 2)
            _style_run(p.add_run(text[i + 2:j]), size, italic_colour, font,
                       italic=True, bold=base_bold, caps=caps, track=track)
            i = j + 2
        elif text.startswith("[[", i):
            flush(bold=base_bold)
            j = text.index("]]", i + 2)
            _style_run(p.add_run(" " + text[i + 2:j] + " "), size - 0.7,
                       chip_colour, SANS, bold=True, chip=chip_fill)
            i = j + 2
        else:
            buf += text[i]
            i += 1
    flush(bold=base_bold)
    return p


# ---------------------------------------------------------------- image
def picture(p, path, width_cm, aspect=None):
    r = p.add_run()
    r.add_picture(path, width=Cm(width_cm))
    return p
