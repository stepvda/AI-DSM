#!/usr/bin/env python3
"""Build the AI-DSM phase 03 research design as .docx and .pdf in AI-DSM house style.

Forked from phase02/scripts/build_docs.py (same styles, tables, callouts, TOC and LibreOffice pass), so the
document looks like the AIDSM-SYC1 and AIDSM-SYC2 runbooks.

    python scripts/build_docs.py                      # rebuild with the current version
    python scripts/build_docs.py --bump "what changed" # new minor version + change-log line, then rebuild
    python scripts/build_docs.py --no-pdf             # .docx only (no LibreOffice needed)

Sources: design/*.md (text), config/cover.json (cover, header), config/doc_version.json (version, change log),
         fig/*.png (figures, made by scripts/figures.py).
Output:  docs/AI-DSM_Phase03_Research_New_Capability.docx and .pdf
Requirements: python-docx, LibreOffice (for the PDF and the filled-in table of contents).
"""
import argparse
import datetime as dt
import functools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Emu, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs"
SRC = ROOT / "design"
COVER = json.loads((ROOT / "config" / "cover.json").read_text(encoding="utf-8"))
PROTOCOL_ID = COVER["protocol_id"]
NAME = COVER["output_name"]

# ------------------------------------------------------------------ AI-DSM house style
NAVY = "1B2450"
GOLD = "F2B84B"
GOLD_TEXT = "B9862A"
SUB = "5A6488"
TEAL = "2A8C8C"
INK = "1F2433"
MUTED = "72767F"
RULE = "D5DAEA"
CALLOUT_BG = "EEF1F9"
ZEBRA = "F6F7FB"
CODE_BG = "F3F4F8"
STATUS_COLOURS = {"done": "2E7D4F", "supported": "2E7D4F", "running": GOLD_TEXT, "pending": GOLD_TEXT,
                  "failed": "B23B3B", "stopped": "B23B3B", "not supported": "B23B3B",
                  "not run": "8A90A6", "skipped": "8A90A6", "untestable": "8A90A6"}
FONT = "Calibri"
MONO = "Consolas"
PAGE_W, MARGIN_L, MARGIN_R = Cm(21.0), Cm(2.2), Cm(2.2)
TEXT_W = PAGE_W - MARGIN_L - MARGIN_R


def rgb(h):
    return RGBColor.from_string(h)


# ------------------------------------------------------------------ low-level XML helpers
ORDER = {
    "pPr": "pStyle keepNext keepLines pageBreakBefore framePr widowControl numPr suppressLineNumbers pBdr shd tabs "
           "suppressAutoHyphens kinsoku wordWrap overflowPunct topLinePunct autoSpaceDE autoSpaceDN bidi adjustRightInd "
           "snapToGrid spacing ind contextualSpacing mirrorIndents suppressOverlap jc textDirection textAlignment "
           "textboxTightWrap outlineLvl divId cnfStyle rPr sectPr pPrChange".split(),
    "rPr": "rStyle rFonts b bCs i iCs caps smallCaps strike dstrike outline shadow emboss imprint noProof snapToGrid "
           "vanish webHidden color spacing w kern position sz szCs highlight u effect bdr shd fitText vertAlign rtl cs "
           "em lang eastAsianLayout specVanish oMath".split(),
    "tblPr": "tblStyle tblpPr tblOverlap bidiVisual tblStyleRowBandSize tblStyleColBandSize tblW jc tblCellSpacing "
             "tblInd tblBorders shd tblLayout tblCellMar tblLook tblCaption tblDescription".split(),
    "tcPr": "cnfStyle tcW gridSpan hMerge vMerge tcBorders shd noWrap tcMar textDirection tcFitText vAlign hideMark".split(),
    "settings": ("writeProtection view zoom removePersonalInformation removeDateAndTime doNotDisplayPageBoundaries "
                 "displayBackgroundShape printPostScriptOverText printFractionalCharacterWidth printFormsData "
                 "embedTrueTypeFonts embedSystemFonts saveSubsetFonts saveFormsData mirrorMargins alignBordersAndEdges "
                 "bordersDoNotSurroundHeader bordersDoNotSurroundFooter gutterAtTop hideSpellingErrors "
                 "hideGrammaticalErrors activeWritingStyle proofState formsDesign attachedTemplate linkStyles "
                 "stylePaneFormatFilter stylePaneSortMethod documentType mailMerge revisionView trackRevisions "
                 "doNotTrackMoves doNotTrackFormatting documentProtection autoFormatOverride styleLockTheme "
                 "styleLockQFSet defaultTabStop autoHyphenation consecutiveHyphenLimit hyphenationZone "
                 "doNotHyphenateCaps showEnvelope summaryLength clickAndTypeStyle defaultTableStyle evenAndOddHeaders "
                 "bookFoldRevPrinting bookFoldPrinting bookFoldPrintingSheets drawingGridHorizontalSpacing "
                 "drawingGridVerticalSpacing displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery "
                 "doNotUseMarginsForDrawingGridOrigin drawingGridHorizontalOrigin drawingGridVerticalOrigin "
                 "doNotShadeFormData noPunctuationKerning characterSpacingControl printTwoOnOne "
                 "strictFirstAndLastChars noLineBreaksAfter noLineBreaksBefore savePreviewPicture "
                 "doNotValidateAgainstSchema saveInvalidXml ignoreMixedContent alwaysShowPlaceholderText "
                 "doNotDemarcateInvalidXml saveXmlDataOnly useXSLTWhenSaving saveThroughXslt showXMLTags "
                 "alwaysMergeEmptyNamespace updateFields hdrShapeDefaults footnotePr endnotePr compat docVars rsids "
                 "mathPr attachedSchema themeFontLang clrSchemeMapping doNotIncludeSubdocsInStats "
                 "doNotAutoCompressPictures forceUpgrade captions readModeInkLockDown smartTagType schemaLibrary "
                 "shapeDefaults doNotEmbedSmartTags decimalSymbol listSeparator").split(),
}


def put(parent, child, kind):
    """Insert child into parent in schema order (Word rejects out-of-order elements); replaces a same-tag child."""
    order = ORDER[kind]
    local = child.tag.split("}")[1]
    old = parent.find(child.tag)
    if old is not None:
        parent.remove(old)
    pos = order.index(local) if local in order else len(order)
    for i, existing in enumerate(list(parent)):
        tag = existing.tag.split("}")[1] if "}" in existing.tag else existing.tag
        if tag in order and order.index(tag) > pos:
            existing.addprevious(child)
            return child
    parent.append(child)
    return child

def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    put(tcPr, shd, "tcPr")


def set_cell_borders(cell, **edges):
    """edges: top/left/bottom/right = (size_eighths, colour) or None for nil."""
    tcPr = cell._tc.get_or_add_tcPr()
    b = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{edge}")
        v = edges.get(edge)
        if v is None:
            el.set(qn("w:val"), "nil")
        else:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(v[0]))
            el.set(qn("w:color"), v[1])
            el.set(qn("w:space"), "0")
        b.append(el)
    put(tcPr, b, "tcPr")


def set_cell_margins(table, top=60, bottom=60, left=100, right=100):
    tblPr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for k, v in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{k}")
        el.set(qn("w:w"), str(v))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    put(tblPr, mar, "tblPr")


def set_table_borders(table, colour=RULE, inside=True, outer=True, size=4):
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        on = (edge in ("top", "bottom") and outer) or (edge == "insideH" and inside)
        if on:
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), str(size))
            el.set(qn("w:color"), colour)
            el.set(qn("w:space"), "0")
        else:
            el.set(qn("w:val"), "nil")
        b.append(el)
    put(tblPr, b, "tblPr")


def set_grid(table, widths):
    """Write column widths into tblGrid (LibreOffice reads this) plus a fixed layout and total width."""
    tbl = table._tbl
    grid = tbl.tblGrid
    cols = grid.findall(qn("w:gridCol"))
    for gc, w in zip(cols, widths):
        gc.set(qn("w:w"), str(int(w / 635)))     # EMU -> twips
    tblPr = tbl.tblPr
    tw = OxmlElement("w:tblW")
    tw.set(qn("w:w"), str(int(sum(widths) / 635)))
    tw.set(qn("w:type"), "dxa")
    put(tblPr, tw, "tblPr")
    lay = OxmlElement("w:tblLayout")
    lay.set(qn("w:type"), "fixed")
    put(tblPr, lay, "tblPr")


def set_repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def cant_split(row):
    trPr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:cantSplit")
    el.set(qn("w:val"), "true")
    trPr.append(el)


def para_border_bottom(p, colour=GOLD, size=8, space=4):
    pPr = p._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), colour)
    pBdr.append(bottom)
    put(pPr, pBdr, "pPr")


def para_shading(p, fill):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    put(pPr, shd, "pPr")


def letter_spacing(run, twentieths):
    rPr = run._r.get_or_add_rPr()
    sp = OxmlElement("w:spacing")
    sp.set(qn("w:val"), str(twentieths))
    put(rPr, sp, "rPr")


def set_run_font(run, name=FONT, size=None, bold=None, italic=None, colour=None):
    run.font.name = name
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.insert(0, rFonts)
    for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rFonts.set(qn(a), name)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    if colour is not None:
        run.font.color.rgb = rgb(colour)


def add_field(paragraph, instr, placeholder="1", size=None, colour=None):
    def r():
        run = paragraph.add_run()
        set_run_font(run, size=size, colour=colour)
        return run
    r()._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="begin"/>'))
    run = r()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = f" {instr} "
    run._r.append(it)
    r()._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="separate"/>'))
    t = r()
    t.text = placeholder
    r()._r.append(parse_xml(f'<w:fldChar {nsdecls("w")} w:fldCharType="end"/>'))


# ------------------------------------------------------------------ numbering (gold bullets, decimal lists)
class Lists:
    BULLET_ABS, DEC_ABS = 9001, 9002

    def __init__(self, doc):
        self.doc = doc
        self.numbering = doc.part.numbering_part.element
        self.next_id = 9100
        self._define()
        self.bullet_num = self._new_num(self.BULLET_ABS)

    def _define(self):
        w = nsdecls("w")
        lv = []
        chars = ["•", "–", "•"]
        for i in range(3):
            lv.append(f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="{chars[i]}"/>'
                      f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{340 + i * 340}" w:hanging="230"/></w:pPr>'
                      f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:color w:val="{GOLD}"/></w:rPr></w:lvl>')
        bullet = f'<w:abstractNum {w} w:abstractNumId="{self.BULLET_ABS}"><w:multiLevelType w:val="hybridMultilevel"/>{"".join(lv)}</w:abstractNum>'
        fmts = [("decimal", "%1."), ("lowerLetter", "%2."), ("lowerRoman", "%3.")]
        lv = []
        for i, (f, t) in enumerate(fmts):
            lv.append(f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{f}"/><w:lvlText w:val="{t}"/>'
                      f'<w:lvlJc w:val="left"/><w:pPr><w:ind w:left="{400 + i * 380}" w:hanging="300"/></w:pPr>'
                      f'<w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:b/><w:color w:val="{NAVY}"/></w:rPr></w:lvl>')
        dec = f'<w:abstractNum {w} w:abstractNumId="{self.DEC_ABS}"><w:multiLevelType w:val="hybridMultilevel"/>{"".join(lv)}</w:abstractNum>'
        first_num = self.numbering.find(qn("w:num"))
        for xml in (bullet, dec):
            el = parse_xml(xml)
            if first_num is not None:
                first_num.addprevious(el)
            else:
                self.numbering.append(el)

    def _new_num(self, abs_id, restart=False):
        nid = self.next_id
        self.next_id += 1
        over = ""
        if restart:
            over = "".join(f'<w:lvlOverride w:ilvl="{i}"><w:startOverride w:val="1"/></w:lvlOverride>' for i in range(3))
        self.numbering.append(parse_xml(f'<w:num {nsdecls("w")} w:numId="{nid}"><w:abstractNumId w:val="{abs_id}"/>{over}</w:num>'))
        return nid

    def new_ordered(self):
        return self._new_num(self.DEC_ABS, restart=True)

    @staticmethod
    def apply(p, num_id, level):
        pPr = p._p.get_or_add_pPr()
        numPr = OxmlElement("w:numPr")
        il = OxmlElement("w:ilvl")
        il.set(qn("w:val"), str(level))
        ni = OxmlElement("w:numId")
        ni.set(qn("w:val"), str(num_id))
        numPr.append(il)
        numPr.append(ni)
        put(pPr, numPr, "pPr")


# ------------------------------------------------------------------ inline markdown
INLINE = re.compile(r"(\*\*[^*]+?\*\*|`[^`]+?`|\*[^*\s][^*]*?\*)")


def add_inline(p, text, size=None, colour=INK, bold=False, italic=False, mono_colour=NAVY):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            add_inline(p, part[2:-2], size, colour, True, italic)
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            r = p.add_run(part[1:-1])
            set_run_font(r, MONO, size=(size or 10.5) - 1.5, colour=mono_colour, bold=bold)
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            add_inline(p, part[1:-1], size, colour, bold, True)
        else:
            r = p.add_run(part)
            set_run_font(r, size=size, colour=colour, bold=bold, italic=italic)


# ------------------------------------------------------------------ document builder
class Builder:
    def __init__(self, version, date, toc_entries=None):
        self.version, self.date = version, date
        self.toc_entries = toc_entries
        self.doc = Document()
        self._page_setup()
        self._styles()
        self.lists = Lists(self.doc)

    # -------------------------------------------------------------- setup
    def _page_setup(self):
        s = self.doc.sections[0]
        s.page_width, s.page_height = Cm(21.0), Cm(29.7)
        s.left_margin, s.right_margin = MARGIN_L, MARGIN_R
        s.top_margin, s.bottom_margin = Cm(2.3), Cm(2.0)
        s.header_distance, s.footer_distance = Cm(1.1), Cm(1.0)
        s.different_first_page_header_footer = True
        # header (pages 2+)
        hp = s.header.paragraphs[0]
        self._clear_default_tabs(hp)
        hp.paragraph_format.tab_stops.add_tab_stop(TEXT_W, WD_TAB_ALIGNMENT.RIGHT)
        add_inline(hp, COVER["header_left"], size=8.5, colour=MUTED)
        r = hp.add_run("\t" + COVER["header_right"])
        set_run_font(r, size=8.5, colour=MUTED)
        para_border_bottom(hp, RULE, 4, 4)
        # footer (all pages)
        for footer in (s.footer, s.first_page_footer):
            fp = footer.paragraphs[0]
            self._clear_default_tabs(fp)
            fp.paragraph_format.tab_stops.add_tab_stop(TEXT_W, WD_TAB_ALIGNMENT.RIGHT)
            r = fp.add_run(f"Stephane van der Aa  ·  v{self.version}  ·  {self.date}\tPage ")
            set_run_font(r, size=8.5, colour=MUTED)
            add_field(fp, "PAGE", "1", size=8.5, colour=MUTED)
            r = fp.add_run(" of ")
            set_run_font(r, size=8.5, colour=MUTED)
            add_field(fp, "NUMPAGES", "1", size=8.5, colour=MUTED)
        # ask Word to refresh fields (TOC, NUMPAGES) on open
        settings = self.doc.settings.element
        uf = OxmlElement("w:updateFields")
        uf.set(qn("w:val"), "true")
        put(settings, uf, "settings")
        zoom = settings.find(qn("w:zoom"))
        if zoom is not None and zoom.get(qn("w:percent")) is None:
            zoom.set(qn("w:percent"), "100")

    @staticmethod
    def _clear_default_tabs(p):
        """The Header/Footer styles carry centre and right tabs for US Letter; clear them."""
        from docx.shared import Inches
        for pos in (Inches(3.25), Inches(6.5)):
            p.paragraph_format.tab_stops.add_tab_stop(pos, WD_TAB_ALIGNMENT.CLEAR)

    def _styles(self):
        st = self.doc.styles
        normal = st["Normal"]
        normal.font.name = FONT
        normal.font.size = Pt(10.5)
        normal.font.color.rgb = rgb(INK)
        rpr = normal.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.insert(0, rf)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), FONT)
        for a in ("w:asciiTheme", "w:hAnsiTheme", "w:cstheme", "w:eastAsiaTheme"):
            if rf.get(qn(a)) is not None:
                del rf.attrib[qn(a)]
        pf = normal.paragraph_format
        pf.space_after = Pt(6)
        pf.line_spacing = 1.15
        spec = {"Heading 1": (15, NAVY, 20, 8), "Heading 2": (12, TEAL, 14, 4), "Heading 3": (10.5, NAVY, 10, 3)}
        for name, (size, col, before, after) in spec.items():
            h = st[name]
            h.font.name = FONT
            h.font.size = Pt(size)
            h.font.bold = True
            h.font.italic = False
            h.font.color.rgb = rgb(col)
            hr = h.element.get_or_add_rPr()
            rf = hr.find(qn("w:rFonts"))
            if rf is None:
                rf = OxmlElement("w:rFonts")
                hr.insert(0, rf)
            for a in list(rf.attrib):
                del rf.attrib[a]
            for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rf.set(qn(a), FONT)
            h.paragraph_format.space_before = Pt(before)
            h.paragraph_format.space_after = Pt(after)
            h.paragraph_format.keep_with_next = True
            h.paragraph_format.line_spacing = 1.0
        h1 = st["Heading 1"]
        pPr = h1.element.get_or_add_pPr()
        pBdr = OxmlElement("w:pBdr")
        b = OxmlElement("w:bottom")
        for k, v in (("w:val", "single"), ("w:sz", "8"), ("w:space", "4"), ("w:color", GOLD)):
            b.set(qn(k), v)
        pBdr.append(b)
        put(pPr, pBdr, "pPr")
        # TOC styles (Word names 'toc 1', 'toc 2')
        from docx.enum.style import WD_STYLE_TYPE
        for lvl, (size, bold, indent, before) in {1: (10.5, True, 0, 5), 2: (10, False, 0.6, 0)}.items():
            name = f"toc {lvl}"
            try:
                s = st[name]
            except KeyError:
                s = st.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
            s.base_style = st["Normal"]
            s.font.size = Pt(size)
            s.font.bold = bold
            s.font.color.rgb = rgb(NAVY if lvl == 1 else INK)
            s.paragraph_format.left_indent = Cm(indent)
            s.paragraph_format.space_before = Pt(before)
            s.paragraph_format.space_after = Pt(1.5)
            s.paragraph_format.tab_stops.add_tab_stop(TEXT_W, WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)

    # -------------------------------------------------------------- blocks
    def heading(self, text, level):
        m = re.match(r"^((?:Appendix\s+)?[A-Z]?\d*(?:\.\d+)*[A-Z]?(?:\.\d+)*)\s+(.*)$", text)
        p = self.doc.add_paragraph(style=f"Heading {level}")
        if level == 1 and not text.startswith("References"):
            p.paragraph_format.page_break_before = False
        if m and re.search(r"\d|Appendix", m.group(1)):
            num, title = m.group(1), m.group(2)
            r = p.add_run(num)
            set_run_font(r, size=None)
            r2 = p.add_run(" " + title)
            set_run_font(r2, size=None)
        else:
            r = p.add_run(text)
            set_run_font(r, size=None)
        return p

    def para(self, text, size=None, colour=INK, align=None, after=None, italic=False):
        p = self.doc.add_paragraph()
        add_inline(p, text, size=size, colour=colour, italic=italic)
        if align:
            p.alignment = align
        if after is not None:
            p.paragraph_format.space_after = Pt(after)
        return p

    def list_item(self, text, ordered_num, level, size=None):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        Lists.apply(p, ordered_num if ordered_num else self.lists.bullet_num, level)
        add_inline(p, text, size=size)
        return p

    def code(self, lines):
        for i, line in enumerate(lines):
            p = self.doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_after = Pt(0)
            pf.space_before = Pt(4) if i == 0 else Pt(0)
            pf.line_spacing = 1.0
            pf.left_indent = Cm(0.2)
            para_shading(p, CODE_BG)
            r = p.add_run(line if line else " ")
            set_run_font(r, MONO, size=7.5, colour=INK)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def table(self, header, rows, widths=None, size=9, header_fill=NAVY, first_col_bold=False, zebra=True,
              colours=None):
        ncol = len(header)
        t = self.doc.add_table(rows=1, cols=ncol)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        t.autofit = False
        set_table_borders(t, RULE, inside=True)
        set_cell_margins(t, 50, 50, 90, 90)
        if widths is None:
            widths = self._auto_widths(header, rows, ncol)
        total = sum(widths)
        widths = [int(TEXT_W * w / total) for w in widths]
        # make sure no header word has to break: minimum width = longest header word + cell margins
        for ci, h in enumerate(header):
            word = max((len(x) for x in re.sub(r"[*`]", "", str(h)).split()), default=1)
            need = int(Pt(word * size * 0.60 + 11))
            if widths[ci] < need:
                gap = need - widths[ci]
                widest = max(range(ncol), key=lambda k: widths[k])
                if widest != ci and widths[widest] - gap > need:
                    widths[widest] -= gap
                    widths[ci] = need
        # the same for body cells: short words (codes such as P01, E10, H-A1, "Component") must not break either
        for ci in range(ncol):
            words = [len(x) for r in rows for x in re.sub(r"[*`]", "", str(r[ci] if ci < len(r) else "")).split()]
            word = max((w for w in words if w <= 12), default=0)
            need = int(Pt(word * size * 0.58 + 11))
            if word and widths[ci] < need:
                gap = need - widths[ci]
                widest = max(range(ncol), key=lambda k: widths[k])
                if widest != ci and widths[widest] - gap > need:
                    widths[widest] -= gap
                    widths[ci] = need
        widths = [Emu(w) for w in widths]
        set_grid(t, widths)
        hdr = t.rows[0]
        set_repeat_header(hdr)
        for i, h in enumerate(header):
            c = hdr.cells[i]
            c.width = widths[i]
            set_cell_shading(c, header_fill)
            p = c.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.0
            add_inline(p, h, size=size, colour="FFFFFF", bold=True, mono_colour="FFFFFF")
        for ri, row in enumerate(rows):
            cells = t.add_row().cells
            cant_split(t.rows[-1])
            for i in range(ncol):
                c = cells[i]
                c.width = widths[i]
                if zebra and ri % 2 == 1:
                    set_cell_shading(c, ZEBRA)
                val = row[i] if i < len(row) else ""
                lines = str(val).split("\n")
                for li, line in enumerate(lines):
                    p = c.paragraphs[0] if li == 0 else c.add_paragraph()
                    p.paragraph_format.space_after = Pt(0)
                    p.paragraph_format.line_spacing = 1.0
                    col = INK
                    if colours and (ri, i) in colours:
                        col = colours[(ri, i)]
                    add_inline(p, line, size=size, colour=col, bold=(first_col_bold and i == 0))
        sp = self.doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(4)
        return t

    @staticmethod
    def _auto_widths(header, rows, ncol):
        lens = []
        for i in range(ncol):
            vals = [len(str(header[i]))] + [max((len(x) for x in str(r[i] if i < len(r) else "").split("\n")), default=0) for r in rows]
            vals.sort()
            typical = vals[int(len(vals) * 0.85)] if vals else 4
            lens.append(min(max(typical, 4), 60))
        return lens

    def callout(self, title, body_lines):
        t = self.doc.add_table(rows=1, cols=1)
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        set_cell_margins(t, 160, 160, 240, 200)
        c = t.rows[0].cells[0]
        c.width = TEXT_W
        set_grid(t, [TEXT_W])
        set_cell_shading(c, CALLOUT_BG)
        set_cell_borders(c, top=None, bottom=None, right=None, left=(36, GOLD))
        p = c.paragraphs[0]
        p.paragraph_format.space_after = Pt(3)
        add_inline(p, title, size=11, colour=NAVY, bold=True)
        for block in body_lines:
            p = c.add_paragraph()
            p.paragraph_format.space_after = Pt(3)
            add_inline(p, block, size=10.5)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(6)

    def page_break(self):
        p = self.doc.add_paragraph()
        p.add_run().add_break(WD_BREAK.PAGE)

    def kicker(self, text, colour=GOLD_TEXT, size=9, after=4):
        p = self.doc.add_paragraph()
        r = p.add_run(text.upper())
        set_run_font(r, size=size, bold=True, colour=colour)
        letter_spacing(r, 30)
        p.paragraph_format.space_after = Pt(after)
        return p

    def image(self, path, width_cm):
        p = self.doc.add_paragraph()
        p.add_run().add_picture(str(path), width=Cm(width_cm))
        return p

    def toc(self):
        p = self.doc.add_paragraph()
        r = p.add_run("Contents")
        set_run_font(r, size=15, bold=True, colour=NAVY)
        para_border_bottom(p, GOLD, 8, 4)
        p.paragraph_format.space_after = Pt(10)
        # field: begin ... separate [entries] end
        p = self.doc.add_paragraph()
        p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'))
        p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:instrText xml:space="preserve"> TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'))
        p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="separate"/></w:r>'))
        if not self.toc_entries:
            add_inline(p, "The table of contents is filled in when the document is built with LibreOffice, "
                          "or when Word updates fields on opening.", size=9.5, colour=MUTED, italic=True)
            p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="end"/></w:r>'))
            return
        first = True
        last_p = p
        for lvl, text, page in self.toc_entries:
            q = p if first else self.doc.add_paragraph()
            q.style = self.doc.styles[f"toc {min(lvl, 2)}"]
            r = q.add_run(f"{text}\t{page}")
            set_run_font(r, size=10.5 if lvl == 1 else 10, bold=(lvl == 1), colour=NAVY if lvl == 1 else INK)
            first = False
            last_p = q
        last_p._p.append(parse_xml(f'<w:r {nsdecls("w")}><w:fldChar w:fldCharType="end"/></w:r>'))

    def save(self, path):
        self.doc.save(str(path))


# ------------------------------------------------------------------ data loaders
def jl(path):
    p = ROOT / path
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]


def jload(path, default=None):
    p = ROOT / path
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


# ------------------------------------------------------------------ directive renderers
def render_cover(b):
    logo = ROOT / "assets" / "logo.png"
    if logo.exists():
        b.image(logo, 7.6).paragraph_format.space_after = Pt(22)
    b.kicker(COVER["kicker"], after=8)
    p = b.doc.add_paragraph()
    r = p.add_run(COVER["title"])
    set_run_font(r, size=24, bold=True, colour=NAVY)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.0
    p = b.doc.add_paragraph()
    r = p.add_run(COVER["subtitle"])
    set_run_font(r, size=13, colour=SUB)
    p.paragraph_format.space_after = Pt(14)
    meta = [tuple(x) for x in COVER["meta"]]
    meta.append(("Version", f"{b.version}, {b.date}  ·  protocol ID {PROTOCOL_ID}"))
    t = b.doc.add_table(rows=0, cols=2)
    t.autofit = False
    set_table_borders(t, RULE, inside=True, outer=True, size=4)
    set_cell_margins(t, 70, 70, 0, 80)
    w = [Cm(3.6), TEXT_W - Cm(3.6)]
    set_grid(t, w)
    for k, v in meta:
        cells = t.add_row().cells
        cells[0].width, cells[1].width = w
        p = cells[0].paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        r = p.add_run(k.upper())
        set_run_font(r, size=8.5, bold=True, colour=SUB)
        letter_spacing(r, 20)
        p = cells[1].paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        add_inline(p, v, size=10)
    b.doc.add_paragraph().paragraph_format.space_after = Pt(10)


def prediction_rows():
    """Every prediction of chapter 12 (design/90_expected.md), from its tables and its bold-ID bullets."""
    text = (SRC / "90_expected.md").read_text(encoding="utf-8")
    rows, header = [], None
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            header = None
            m = re.match(r"^- \*\*([PR]\d+) ([^*]+?)\.\*\* (.*?) Confidence ([0-9.]+)\.", s)
            if m:
                rows.append([m.group(1), m.group(2), m.group(3), m.group(4)])
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        if header is None:
            header = cells
            continue
        if not re.fullmatch(r"[PR]\d+", cells[0]):
            continue
        col = {h: i for i, h in enumerate(header)}
        conf = next(cells[i] for i, h in enumerate(header) if h.startswith("Conf"))
        measure = next(cells[i] for i, h in enumerate(header) if h.startswith(("Measure", "Problem")))
        if "T0 (base)" in col:
            expected = f"{cells[col['T0 (base)']]} → {cells[col['T2 (trained)']]}"
        elif "Expected" in col or "Expected effect" in col:
            expected = cells[col.get("Expected", col.get("Expected effect"))]
            if "Repair (chapter 14)" in col:
                expected = f"{cells[col['Repair (chapter 14)']]}: {expected}"
        else:
            skip = {"ID", header[next(i for i, h in enumerate(header) if h.startswith('Measure'))]}
            expected = "; ".join(f"{h}: {cells[i]}" for i, h in enumerate(header)
                                 if h not in skip and not h.startswith("Conf"))
        rows.append([cells[0], measure, expected, conf])
    return rows


def render_include(b, what):
    if what == "predictions":
        rows = sorted(prediction_rows(), key=lambda r: (r[0][0] != "P", int(r[0][1:])))
        rows = [r + ["", "", "", ""] for r in rows]
        b.table(["ID", "Measure", "Expected (chapter 12)", "Conf.", "Measured", "Hit?", "Assumption", "Lesson"],
                rows, widths=[5, 20, 30, 5, 10, 5, 8, 14], size=7.5)
        b.para(f"{len(rows)} predictions. Assumptions are those of section 12.10 (H-A1 to H-A9).",
               size=9, colour=MUTED)
    elif what == "changelog":
        v = jload("config/doc_version.json", {"changelog": []})
        b.table(["Version", "Date", "Change"], [[c["version"], c["date"], c["change"]] for c in v["changelog"]],
                widths=[8, 12, 60], size=9)
    else:
        b.para(f"[unknown include: {what}]", colour="B23B3B")


# ------------------------------------------------------------------ markdown renderer
DIRECTIVE = re.compile(r"^:::\s*(\w+)\s*(.*?)\s*:::\s*$")


def render_markdown(b, text, allow_directives=True):
    lines = text.split("\n")
    i, n = 0, len(lines)
    ordered_stack = {}
    last_ordered = {}          # survives blank lines, so "4." after sub-bullets or a paragraph continues the list
    while i < n:
        line = lines[i]
        s = line.strip()
        if not s:
            ordered_stack = {}
            i += 1
            continue
        m = DIRECTIVE.match(s)
        if m and allow_directives:
            kind, arg = m.group(1), m.group(2)
            if kind == "cover":
                render_cover(b)
            elif kind == "toc":
                b.toc()
            elif kind == "pagebreak":
                b.page_break()
            elif kind == "figure":                        # ::: figure fig/x.png | caption :::
                path, _, caption = arg.partition("|")
                fp = ROOT / path.strip()
                if fp.exists():
                    b.image(fp, 16.0).alignment = WD_ALIGN_PARAGRAPH.CENTER
                    if caption.strip():
                        b.para(f"*{caption.strip()}*", size=8.5, colour=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER)
                else:
                    b.para(f"[missing figure: {path.strip()}]", colour="B23B3B")
            elif kind == "include":
                render_include(b, arg)
            i += 1
            continue
        if s.startswith("::: callout"):
            title = s[len("::: callout"):].strip()
            body, cur = [], []
            i += 1
            while i < n and lines[i].strip() != ":::":
                if lines[i].strip():
                    cur.append(lines[i].strip())
                elif cur:
                    body.append(" ".join(cur))
                    cur = []
                i += 1
            if cur:
                body.append(" ".join(cur))
            b.callout(title, body)
            i += 1
            continue
        if s.startswith("```"):
            code = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code.append(lines[i].rstrip())
                i += 1
            b.code(code)
            i += 1
            continue
        hm = re.match(r"^(#{1,3})\s+(.*)$", s)
        if hm:
            last_ordered = {}
            b.heading(hm.group(2), len(hm.group(1)))
            i += 1
            continue
        if s.startswith("|"):
            tab = []
            while i < n and lines[i].strip().startswith("|"):
                tab.append(lines[i].strip())
                i += 1
            cells = [[c.strip() for c in r.strip("|").split("|")] for r in tab]
            header = cells[0]
            body = [r for r in cells[1:] if not all(re.fullmatch(r":?-{2,}:?", c) for c in r)]
            b.table(header, body, size=9)
            continue
        lm = re.match(r"^(\s*)([-*]|\d+\.)\s+(.*)$", line)
        if lm:
            indent = len(lm.group(1).replace("\t", "    "))
            level = min(indent // 2 if indent < 3 else (indent // 3), 2)
            marker, content = lm.group(2), lm.group(3)
            i += 1
            while i < n and lines[i].strip() and not re.match(r"^(\s*)([-*]|\d+\.)\s+", lines[i]) \
                    and not lines[i].strip().startswith(("|", "#", ":::", "```")):
                content += " " + lines[i].strip()
                i += 1
            if marker[0].isdigit():
                if marker == "1.":
                    ordered_stack[level] = b.lists.new_ordered()
                elif level not in ordered_stack:
                    ordered_stack[level] = last_ordered.get(level) or b.lists.new_ordered()
                last_ordered[level] = ordered_stack[level]
                for deeper in [k for k in ordered_stack if k > level]:
                    del ordered_stack[deeper]
                b.list_item(content, ordered_stack[level], level)
            else:
                for deeper in [k for k in ordered_stack if k > level]:
                    del ordered_stack[deeper]
                b.list_item(content, None, level)
            continue
        para = [s]
        i += 1
        while i < n and lines[i].strip() and not re.match(r"^(\s*)([-*]|\d+\.)\s+", lines[i]) \
                and not lines[i].strip().startswith(("|", "#", ":::", "```")):
            para.append(lines[i].strip())
            i += 1
        b.para(" ".join(para))


def build_docx(path, version, date, toc_entries=None):
    b = Builder(version, date, toc_entries)
    for md in sorted(SRC.glob("*.md")):
        render_markdown(b, md.read_text(encoding="utf-8"))
    b.save(path)


# ------------------------------------------------------------------ LibreOffice: update TOC, export PDF, read TOC back
UNO_CORE = r'''
import sys, time, uno, json
from com.sun.star.beans import PropertyValue
def pv(n, v):
    p = PropertyValue(); p.Name = n; p.Value = v; return p
def aidsm_pass(desktop, src, pdf, tocjson):
    doc = desktop.loadComponentFromURL(uno.systemPathToFileUrl(src), "_blank", 0, (pv("Hidden", True),))
    idx = doc.getDocumentIndexes()
    for i in range(idx.getCount()):
        idx.getByIndex(i).update()
    doc.getTextFields().refresh()
    doc.refresh()
    for i in range(idx.getCount()):
        idx.getByIndex(i).update()
    entries = []
    if idx.getCount():
        toc = idx.getByIndex(0)
        anchor = toc.getAnchor()
        text = anchor.getString()
        for line in text.split("\n"):
            line = line.strip("\r")
            if "\t" in line:
                t, pg = line.rsplit("\t", 1)
                entries.append([t.strip(), pg.strip()])
    json.dump(entries, open(tocjson, "w"))
    doc.storeToURL(uno.systemPathToFileUrl(pdf), (pv("FilterName", "writer_pdf_Export"),))
    doc.close(True)
'''

# External Python connected to soffice over a socket (the default).
UNO_SCRIPT = UNO_CORE + r'''
port, src, pdf, tocjson = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
local = uno.getComponentContext()
resolver = local.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver", local)
ctx = None
for _ in range(60):
    try:
        ctx = resolver.resolve(f"uno:socket,host=127.0.0.1,port={port};urp;StarOffice.ComponentContext"); break
    except Exception:
        time.sleep(0.5)
smgr = ctx.ServiceManager
desktop = smgr.createInstanceWithContext("com.sun.star.frame.Desktop", ctx)
aidsm_pass(desktop, src, pdf, tocjson)
try:
    desktop.terminate()
except Exception:
    pass
'''

# The same pass as a macro run inside soffice. Used when no external Python can import uno, for example
# when macOS refuses to launch LibreOffice's bundled Python directly (Launch Constraint Violation).
MACRO_SCRIPT = UNO_CORE + r'''
import os, traceback
def run(*_):
    a = json.load(open(os.environ["AIDSM_UNO_ARGS"]))
    desktop = XSCRIPTCONTEXT.getDesktop()
    try:
        aidsm_pass(desktop, a["src"], a["pdf"], a["toc"])
    except Exception:
        open(a["err"], "w").write(traceback.format_exc())
    finally:
        desktop.terminate()
g_exportedScripts = (run,)
'''


def find_soffice():
    for c in ("soffice", "libreoffice", "/Applications/LibreOffice.app/Contents/MacOS/soffice"):
        p = shutil.which(c) or (c if os.path.exists(c) else None)
        if p:
            return p
    return None


# Never let a Python write .pyc files into the LibreOffice bundle: that breaks the app's code seal.
LO_ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")

# Without Consolas, LibreOffice on macOS falls back to a proportional serif for code blocks. Use the bundled
# DejaVu Sans Mono instead, as fontconfig does on Linux. Calibri already falls back to the bundled Carlito.
LO_REGISTRY = """<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" \
xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Font/Substitution"><prop oor:name="Replacement" oor:op="fuse">\
<value>true</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Font/Substitution/FontPairs"><node oor:name="_0" oor:op="replace">\
<prop oor:name="Always" oor:op="fuse"><value>true</value></prop>\
<prop oor:name="OnScreenOnly" oor:op="fuse"><value>false</value></prop>\
<prop oor:name="ReplaceFont" oor:op="fuse"><value>Consolas</value></prop>\
<prop oor:name="SubstituteFont" oor:op="fuse"><value>DejaVu Sans Mono</value></prop></node></item>
</oor:items>
"""


def lo_profile(tmp):
    prof = tmp / "profile"
    (prof / "user").mkdir(parents=True)
    (prof / "user" / "registrymodifications.xcu").write_text(LO_REGISTRY)
    return prof


@functools.lru_cache(maxsize=None)
def find_uno_python(soffice):
    """Python that can import uno, such as the system one on Linux; None sends the pass inside soffice.

    LibreOffice's bundled Python on macOS is not a candidate: its signature carries a parent launch
    constraint, so macOS kills it when anything but soffice starts it, and each attempt leaves a crash report.
    """
    cands = [sys.executable, "python3"]
    for c in cands:
        try:
            if subprocess.run([c, "-c", "import uno"], capture_output=True, timeout=30, env=LO_ENV).returncode == 0:
                return c
        except Exception:
            continue
    return None


def libreoffice_macro_pass(soffice, docx, pdf):
    tmp = Path(tempfile.mkdtemp(prefix="aidsm_lo_"))
    prof = lo_profile(tmp)
    (prof / "user" / "Scripts" / "python").mkdir(parents=True)
    (prof / "user" / "Scripts" / "python" / "aidsm_uno_pass.py").write_text(MACRO_SCRIPT)
    tocjson, err = tmp / "toc.json", tmp / "error.txt"
    args = tmp / "args.json"
    args.write_text(json.dumps({"src": str(docx.resolve()), "pdf": str(pdf.resolve()), "toc": str(tocjson),
                                "err": str(err)}))
    try:
        r = subprocess.run([soffice, f"-env:UserInstallation=file://{prof}", "--headless", "--invisible",
                            "--nologo", "--norestore",
                            "vnd.sun.star.script:aidsm_uno_pass.py$run?language=Python&location=user"],
                           capture_output=True, text=True, timeout=600, env=dict(LO_ENV, AIDSM_UNO_ARGS=str(args)))
        if err.exists() or not tocjson.exists():
            detail = err.read_text() if err.exists() else r.stderr[-2000:]
            raise RuntimeError("LibreOffice macro pass failed:\n" + detail)
        return json.loads(tocjson.read_text())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def libreoffice_pass(docx, pdf):
    soffice = find_soffice()
    if not soffice:
        raise RuntimeError("LibreOffice (soffice) not found")
    py = find_uno_python(soffice)
    if not py:
        return libreoffice_macro_pass(soffice, docx, pdf)
    tmp = Path(tempfile.mkdtemp(prefix="aidsm_lo_"))
    port = "2" + str(os.getpid() % 9000 + 1000)
    script = tmp / "uno_pass.py"
    script.write_text(UNO_SCRIPT)
    tocjson = tmp / "toc.json"
    prof = lo_profile(tmp)
    proc = subprocess.Popen([soffice, f"-env:UserInstallation=file://{prof}", "--headless", "--invisible",
                             "--nologo", "--norestore", f"--accept=socket,host=127.0.0.1,port={port};urp;"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=LO_ENV)
    try:
        r = subprocess.run([py, str(script), port, str(docx.resolve()), str(pdf.resolve()), str(tocjson)],
                           capture_output=True, text=True, timeout=600, env=LO_ENV)
        if r.returncode != 0:
            raise RuntimeError("LibreOffice pass failed:\n" + r.stderr[-2000:])
        return json.loads(tocjson.read_text())
    finally:
        time.sleep(1)
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except Exception:
                proc.kill()
        shutil.rmtree(tmp, ignore_errors=True)


def toc_levels(entries):
    """Map TOC text back to heading levels from the sources."""
    lvl = {}
    for md in sorted(SRC.glob("*.md")):
        for line in md.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^(#{1,2})\s+(.*)$", line.strip())
            if m:
                t = re.sub(r"\s+", " ", m.group(2)).strip()
                t = re.sub(r"[*`]", "", t)
                lvl[t] = len(m.group(1))
    out = []
    for text, page in entries:
        key = re.sub(r"\s+", " ", text.replace(" ", " ")).strip()
        out.append((lvl.get(key, 2 if re.match(r"^\d+\.\d+", key) else 1), text.replace(" ", "  "), page))
    return out


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bump", help="increment the minor version and add this change-log line")
    ap.add_argument("--no-pdf", action="store_true")
    a = ap.parse_args()
    vfile = ROOT / "config" / "doc_version.json"
    v = json.loads(vfile.read_text())
    if a.bump:
        major, minor = v["version"].split(".")
        v["version"] = f"{major}.{int(minor) + 1}"
        v["date"] = dt.date.today().isoformat()
        v["changelog"].append({"version": v["version"], "date": v["date"], "change": a.bump})
        vfile.write_text(json.dumps(v, indent=1))
    OUT.mkdir(exist_ok=True)
    docx = OUT / f"{NAME}.docx"
    pdf = OUT / f"{NAME}.pdf"
    build_docx(docx, v["version"], v["date"])
    if a.no_pdf:
        print(f"wrote {docx}")
        return
    entries = libreoffice_pass(docx, pdf)              # pass 1: real pagination with a full TOC
    toc = toc_levels(entries)
    build_docx(docx, v["version"], v["date"], toc)     # pass 2: .docx with the TOC filled in
    entries2 = libreoffice_pass(docx, pdf)             # final PDF from the final .docx
    if [e[1] for e in entries2] != [e[1] for e in entries]:
        build_docx(docx, v["version"], v["date"], toc_levels(entries2))
        libreoffice_pass(docx, pdf)
    print(f"wrote {docx}\nwrote {pdf}\nversion {v['version']} ({v['date']}), {len(entries2)} TOC entries")


if __name__ == "__main__":
    main()
