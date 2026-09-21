#!/usr/bin/env python3
"""common_brand.py — shared brand kit for the AI-DSM study documents.

Every document in the programme is generated, not typed, so a change to a cost, a
date or a trait propagates to the chart and the table together.  This module holds:

  * the per-document palettes (each document carries a distinct colour scheme that
    sits beside the AI-DSM v1.2 cover without imitating it);
  * the cover renderer (a full-bleed A4 image, drawn with PIL, in the same visual
    grammar as the AI-DSM cover: constellation field, wordmark, badge, serif
    standfirst, and a document-specific motif);
  * the docx builder: A4 geometry, running headers, centred page numbers, a real
    Word-updatable TOC field, heading rules, callouts, tables, figures with
    captions, glossary tables and reference lists.

Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import datetime as dt
import os
import random

from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.normpath(os.path.join(HERE, "..", "assets"))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))

TODAY = dt.date(2026, 9, 15)  # v1.1 release date; v1.0 was 13 September
AUTHOR = "Stephane van der Aa"
AFFIL = "AI-DSM Programme \u00b7 Brussels, Belgium"
SITE = "stepvda.substack.com"

# --------------------------------------------------------------------------- fonts
LO_FONTS = "/Applications/LibreOffice.app/Contents/Resources/fonts/truetype"
SANS = {
    "regular": [f"{LO_FONTS}/Carlito-Regular.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"],
    "bold": [f"{LO_FONTS}/Carlito-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf"],
    "italic": [f"{LO_FONTS}/Carlito-Italic.ttf", "/System/Library/Fonts/Supplemental/Arial Italic.ttf"],
    "bolditalic": [f"{LO_FONTS}/Carlito-BoldItalic.ttf", "/System/Library/Fonts/Supplemental/Arial Bold Italic.ttf"],
}
SERIF = {
    "regular": [f"{LO_FONTS}/Caladea-Regular.ttf", "/System/Library/Fonts/Supplemental/Georgia.ttf"],
    "bold": [f"{LO_FONTS}/Caladea-Bold.ttf", "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"],
    "italic": [f"{LO_FONTS}/Caladea-Italic.ttf", "/System/Library/Fonts/Supplemental/Georgia Italic.ttf"],
}
DOC_FONT = "Carlito"          # metric-compatible with Calibri; ships with LibreOffice

# --------------------------------------------------------------------------- palettes
# Each document gets its own colour scheme.  The shared grammar (dark field, gold-
# family accent, serif standfirst) keeps the family resemblance to AI-DSM v1.2.
PALETTES = {
    "proposal": {
        "base": "#151B38", "deep": "#0C1027", "panel": "#1C2450",
        "accent": "#F2B84B", "accent2": "#8FD3D0", "serif": "#F1D79B",
        "ink": "#1B2450", "rule": "#F2B84B", "chip": "#28305E",
        "tint": "#EEF1F9", "tint2": "#F7F3E8", "muted": "#5A6180",
        "motif": "radar",
    },
    "threepager": {
        "base": "#0E3A46", "deep": "#0A2A33", "panel": "#11485A",
        "accent": "#F2B84B", "accent2": "#79C8D4", "serif": "#DCEEF2",
        "ink": "#0E3A46", "rule": "#F2B84B", "chip": "#175062",
        "tint": "#EAF4F6", "tint2": "#F6F4EA", "muted": "#4C6472",
        "motif": "axes",
    },
    "ethics": {
        "base": "#2A0F1E", "deep": "#1A0812", "panel": "#3A1528",
        "accent": "#E5B26B", "accent2": "#CE6B84", "serif": "#F4D9B8",
        "ink": "#5B1A31", "rule": "#C98A4B", "chip": "#4A1C33",
        "tint": "#F8EFF2", "tint2": "#F9F2E7", "muted": "#7A5566",
        "motif": "lattice",
    },
    "plan": {
        "base": "#0F2622", "deep": "#091814", "panel": "#14332D",
        "accent": "#E8A13D", "accent2": "#7CD0B8", "serif": "#DCEFE2",
        "ink": "#14443C", "rule": "#E8A13D", "chip": "#1A4038",
        "tint": "#EAF4EF", "tint2": "#F8F1E5", "muted": "#4E6A63",
        "motif": "timeline",
    },
    "grants": {
        "base": "#241A4A", "deep": "#160F30", "panel": "#2E2360",
        "accent": "#C9A6F5", "accent2": "#7CD0B8", "serif": "#E6DAFB",
        "ink": "#241A4A", "rule": "#C9A6F5", "chip": "#332668",
        "tint": "#F0EDFA", "tint2": "#F6F1E7", "muted": "#5D5480",
        "motif": "nodes",
    },
    "academic": {
        "base": "#0C2C4A", "deep": "#071E33", "panel": "#123A5E",
        "accent": "#E8A13D", "accent2": "#6FC1E8", "serif": "#D9ECF7",
        "ink": "#0C2C4A", "rule": "#6FC1E8", "chip": "#164369",
        "tint": "#EAF3FA", "tint2": "#F9F1E4", "muted": "#4A5F76",
        "motif": "network",
    },
}

DPI = 300
PX = lambda cm: int(round(cm / 2.54 * DPI))  # noqa: E731
A4 = (PX(21.0), PX(29.7))                    # 2480 x 3508


# =========================================================================== cover
def _font(kind: str, size: int, serif: bool = False):
    from PIL import ImageFont
    table = SERIF if serif else SANS
    for path in table.get(kind, []):
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _wrap(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _tracked(draw, text, font, x, y, fill, tracking_px):
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + tracking_px
    return x


def _tracked_width(draw, text, font, tracking_px):
    return sum(draw.textlength(c, font=font) + tracking_px for c in text) - tracking_px


def _hex(c, alpha=None):
    c = c.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return (r, g, b, alpha) if alpha is not None else (r, g, b)


def _lerp(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def _vertical_gradient(im, top, bottom):
    from PIL import ImageDraw
    dr = ImageDraw.Draw(im)
    W, H = im.size
    for y in range(H):
        t = y / H
        dr.line([(0, y), (W, y)], fill=_lerp(top, bottom, t))


def _constellation(dr, W, H, seed, accent, accent2, n=180):
    rnd = random.Random(seed)
    pts = []
    for _ in range(n):
        x, y = rnd.uniform(0, W), rnd.uniform(0, H)
        r = rnd.choice([2, 3, 4, 5, 7, 9])
        col = rnd.choice([(255, 255, 255, 40), _hex(accent)[:3] + (70,),
                          _hex(accent2)[:3] + (60,), (255, 255, 255, 26)])
        dr.ellipse([x - r, y - r, x + r, y + r], fill=col)
        pts.append((x, y))
    for i, (x1, y1) in enumerate(pts[:90]):
        for (x2, y2) in pts[i + 1:i + 6]:
            d = ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
            if d < W * 0.09:
                dr.line([(x1, y1), (x2, y2)], fill=(255, 255, 255, 18), width=2)


def _motif_radar(dr, cx, cy, R, palette):
    """Ten-axis decagon with a translucent web — the SCT instrument motif."""
    import math
    ax_col = _hex(palette["accent"])[:3]
    web = _hex(palette["accent2"])[:3]
    pts = []
    for i in range(10):
        a = math.pi / 2 - i * (2 * math.pi / 10)
        pts.append((cx + R * math.cos(a), cy - R * math.sin(a)))
    for f in (0.25, 0.5, 0.75, 1.0):
        ring = [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in pts]
        dr.polygon(ring, outline=web + (90,))
    for i in range(10):
        a = math.pi / 2 - i * (2 * math.pi / 10)
        dr.line([(cx, cy), (cx + R * math.cos(a), cy - R * math.sin(a))],
                fill=web + (70,), width=2)
    values = [0.86, 0.74, 0.9, 0.66, 0.8, 0.72, 0.92, 0.62, 0.78, 0.84]
    poly = [(cx + (x - cx) * v, cy + (y - cy) * v) for (x, y), v in zip(pts, values)]
    dr.polygon(poly, fill=ax_col + (48,), outline=ax_col + (255,))
    for (x, y) in pts:
        dr.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255, 230))
    for (x, y) in poly:
        dr.ellipse([x - 5, y - 5, x + 5, y + 5], fill=ax_col + (255,))


def _motif_lattice(dr, cx, cy, R, palette):
    """Oversight lattice: twelve nodes around a ring, three inner gates."""
    import math
    a1 = _hex(palette["accent"])[:3]
    a2 = _hex(palette["accent2"])[:3]
    ring = []
    for i in range(12):
        a = math.pi / 2 - i * (2 * math.pi / 12)
        x, y = cx + R * math.cos(a), cy - R * math.sin(a)
        ring.append((x, y))
        dr.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(255, 255, 255, 235))
    for i, (x, y) in enumerate(ring):
        x2, y2 = ring[(i + 3) % 12]
        dr.line([(x, y), (x2, y2)], fill=a2 + (55,), width=2)
    inner = []
    for i in range(3):
        a = math.pi / 2 - i * (2 * math.pi / 3)
        x, y = cx + 0.42 * R * math.cos(a), cy - 0.42 * R * math.sin(a)
        inner.append((x, y))
    dr.polygon(inner, outline=a1 + (255,), fill=a1 + (44,))
    for (x, y) in inner:
        dr.ellipse([x - 10, y - 10, x + 10, y + 10], fill=a1 + (255,))
    dr.ellipse([cx - 16, cy - 16, cx + 16, cy + 16], fill=(255, 255, 255, 240))


def _motif_timeline(dr, cx, cy, R, palette):
    """Five staggered bars with milestones — the programme plan motif."""
    a1 = _hex(palette["accent"])[:3]
    a2 = _hex(palette["accent2"])[:3]
    x0, x1 = cx - R, cx + R
    bw = R * 0.16
    starts = [0.0, 0.12, 0.24, 0.30, 0.48]
    ends = [0.36, 0.62, 0.52, 0.86, 1.0]
    for i, (s, e) in enumerate(zip(starts, ends)):
        y = cy - R * 0.62 + i * bw * 1.5
        dr.rounded_rectangle([x0 + (x1 - x0) * s, y, x0 + (x1 - x0) * e, y + bw],
                             radius=bw // 2, fill=a2 + (120,) if i % 2 else a1 + (140,))
        mx = x0 + (x1 - x0) * min(1.0, e + 0.02)
        dr.ellipse([mx - 9, y + bw / 2 - 9, mx + 9, y + bw / 2 + 9],
                   fill=(255, 255, 255, 240))
    dr.line([x0, cy + R * 0.36, x1, cy + R * 0.36], fill=(255, 255, 255, 90), width=2)
    for f in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = x0 + (x1 - x0) * f
        dr.line([x, cy + R * 0.32, x, cy + R * 0.40], fill=(255, 255, 255, 90), width=2)


def _motif_nodes(dr, cx, cy, R, palette):
    """Grant network: clusters of funder nodes feeding an inner ring."""
    import math
    rnd = random.Random(7)
    a1 = _hex(palette["accent"])[:3]
    a2 = _hex(palette["accent2"])[:3]
    ring = []
    for i in range(16):
        a = math.pi / 2 - i * (2 * math.pi / 16)
        r = R * (0.92 + rnd.uniform(-0.06, 0.06))
        ring.append((cx + r * math.cos(a), cy - r * math.sin(a)))
    for i, (x, y) in enumerate(ring):
        for j in (3, 5):
            x2, y2 = ring[(i + j) % 16]
            dr.line([(x, y), (x2, y2)], fill=a2 + (40,), width=2)
        dr.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255, 220))
    for i in range(8):
        a = math.pi / 2 - i * (2 * math.pi / 8)
        x, y = cx + 0.45 * R * math.cos(a), cy - 0.45 * R * math.sin(a)
        dr.line([(cx, cy), (x, y)], fill=a1 + (80,), width=3)
    dr.ellipse([cx - 0.30 * R, cy - 0.30 * R, cx + 0.30 * R, cy + 0.30 * R],
               fill=a1 + (52,), outline=a1 + (255,))
    dr.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(255, 255, 255, 245))


def _motif_network(dr, cx, cy, R, palette):
    """Researcher network: a dense hairball with a bright core."""
    import math
    rnd = random.Random(11)
    a1 = _hex(palette["accent"])[:3]
    a2 = _hex(palette["accent2"])[:3]
    pts = [(cx + rnd.uniform(-R, R), cy + rnd.uniform(-0.72 * R, 0.72 * R))
           for _ in range(70)]
    for i, (x, y) in enumerate(pts):
        near = sorted(pts, key=lambda p: (p[0] - x) ** 2 + (p[1] - y) ** 2)[1:4]
        for (x2, y2) in near:
            dr.line([(x, y), (x2, y2)], fill=a2 + (36,), width=1)
        col = (255, 255, 255, 210) if i % 3 else a1 + (230,)
        r = 5 if i % 3 else 7
        dr.ellipse([x - r, y - r, x + r, y + r], fill=col)
    dr.ellipse([cx - 0.22 * R, cy - 0.22 * R, cx + 0.22 * R, cy + 0.22 * R],
               fill=a1 + (40,), outline=a1 + (200,), width=3)


def _motif_axes(dr, cx, cy, R, palette):
    """A small ten-spoke dial — the summary document motif."""
    import math
    a1 = _hex(palette["accent"])[:3]
    a2 = _hex(palette["accent2"])[:3]
    for i in range(10):
        a = math.pi / 2 - i * (2 * math.pi / 10)
        x1, y1 = cx + 0.35 * R * math.cos(a), cy - 0.35 * R * math.sin(a)
        x2, y2 = cx + R * math.cos(a), cy - R * math.sin(a)
        dr.line([(x1, y1), (x2, y2)], fill=a2 + (150,), width=3)
        dr.ellipse([x2 - 9, y2 - 9, x2 + 9, y2 + 9], fill=a1 + (235,))
    dr.ellipse([cx - 0.35 * R, cy - 0.35 * R, cx + 0.35 * R, cy + 0.35 * R],
               fill=(255, 255, 255, 30), outline=(255, 255, 255, 150), width=3)


MOTIFS = {"radar": _motif_radar, "lattice": _motif_lattice, "timeline": _motif_timeline,
          "nodes": _motif_nodes, "network": _motif_network, "axes": _motif_axes}


def render_cover(path, palette_key, doc_label, kicker, title_lines, standfirst,
                 chips, footer_left, footer_right, seed=42):
    """A full-bleed A4 cover in the family of the AI-DSM v1.2 cover."""
    from PIL import Image, ImageDraw, ImageFilter

    pal = PALETTES[palette_key]
    W, H = A4
    M = PX(1.7)
    im = Image.new("RGB", (W, H), _hex(pal["base"]))
    _vertical_gradient(im, _hex(pal["base"]), _hex(pal["deep"]))
    dr = ImageDraw.Draw(im, "RGBA")

    # a soft elliptical glow behind the wordmark
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([W * 0.12, H * 0.06, W * 0.88, H * 0.42],
               fill=_hex(pal["panel"]) + (200,))
    glow = glow.filter(ImageFilter.GaussianBlur(PX(3.0)))
    im.paste(glow, (0, 0), glow)

    _constellation(dr, W, H, seed, pal["accent"], pal["accent2"])

    # ------------------------------------------------------------------ kicker
    f_kick = _font("bold", PX(0.36))
    kw = _tracked_width(dr, kicker, f_kick, PX(0.10))
    _tracked(dr, kicker, f_kick, (W - kw) / 2, PX(1.7), _hex(pal["serif"]) + (220,), PX(0.10))

    # ------------------------------------------------------------------ wordmark
    f_wm = _font("bold", PX(2.35))
    wm = "AI-DSM"
    wmw = _tracked_width(dr, wm, f_wm, PX(0.06))
    _tracked(dr, wm, f_wm, (W - wmw) / 2, PX(2.9), (255, 255, 255, 255), PX(0.06))

    # badge: document label
    f_badge = _font("bold", PX(0.42))
    label = doc_label
    bw = dr.textlength(label, font=f_badge) + PX(1.6)
    bh = PX(0.92)
    bx, by = (W - bw) / 2, PX(6.1)
    dr.rounded_rectangle([bx, by, bx + bw, by + bh], radius=bh // 2,
                         fill=_hex(pal["accent"]) + (255,))
    lw = dr.textlength(label, font=f_badge)
    dr.text(((W - lw) / 2, by + PX(0.22)), label, font=f_badge, fill=_hex(pal["deep"]) + (255,))

    # ------------------------------------------------------------------ title
    f_title = _font("regular", PX(0.88), serif=True)
    y = PX(7.9)
    for line in title_lines:
        lw = dr.textlength(line, font=f_title)
        dr.text(((W - lw) / 2, y), line, font=f_title, fill=_hex(pal["serif"]) + (255,))
        y += PX(1.22)

    # ------------------------------------------------------------------ motif
    MOTIFS[pal["motif"]](dr, W / 2, PX(14.4), PX(2.9), pal)

    # ------------------------------------------------------------------ standfirst
    f_sub = _font("regular", PX(0.44))
    y = PX(17.9)
    for line in _wrap(dr, standfirst, f_sub, W - 2 * M - PX(2.2)):
        lw = dr.textlength(line, font=f_sub)
        dr.text(((W - lw) / 2, y), line, font=f_sub, fill=_hex(pal["serif"]) + (230,))
        y += PX(0.66)

    # ------------------------------------------------------------------ chips
    f_chip = _font("regular", PX(0.38))
    gap = PX(0.55)
    widths = [dr.textlength(c, font=f_chip) for c in chips]
    total = sum(widths) + gap * (len(chips) - 1) + PX(0.7) * len(chips)
    x = (W - total) / 2
    for c, cw in zip(chips, widths):
        dr.rounded_rectangle([x, PX(21.4), x + cw + PX(0.7), PX(22.25)],
                             radius=PX(0.42), outline=_hex(pal["accent2"]) + (170,), width=2)
        dr.text((x + PX(0.35), PX(21.62)), c, font=f_chip, fill=_hex(pal["serif"]) + (235,))
        x += cw + PX(0.7) + gap

    # ------------------------------------------------------------------ author block
    f_auth = _font("bold", PX(0.56))
    for i, line in enumerate([AUTHOR, TODAY.strftime("%d %B %Y"), SITE]):
        f = f_auth if i == 0 else _font("regular", PX(0.42))
        col = (255, 255, 255, 255) if i == 0 else _hex(pal["accent2"]) + (235,)
        lw = dr.textlength(line, font=f)
        dr.text(((W - lw) / 2, PX(23.6) + i * PX(0.72)), line, font=f, fill=col)

    # ------------------------------------------------------------------ footer
    f_ft = _font("regular", PX(0.34))
    fy = H - PX(1.35)
    dr.line([M, fy - PX(0.42), W - M, fy - PX(0.42)], fill=_hex(pal["accent"]) + (120,), width=2)
    for i, (ln, col, f) in enumerate([
            (footer_left, _hex(pal["serif"]) + (200,), f_ft),
            (footer_right, _hex(pal["accent2"]) + (200,), f_ft)]):
        align_right = i == 1
        lw = dr.textlength(ln, font=f)
        x = (W - M - lw) if align_right else M
        dr.text((x, fy), ln, font=f, fill=col)

    im.save(path, dpi=(DPI, DPI))
    return path


# =========================================================================== docx
class DocBuilder:
    """Thin wrapper over python-docx that keeps every document in the family."""

    def __init__(self, palette_key, doc_short, header_right, doc=None,
                 body_after_cover=False):
        self.pal = PALETTES[palette_key]
        self.doc = doc if doc is not None else Document()
        self.doc_short = doc_short
        self.header_right = header_right
        self.palette_key = palette_key
        self.figure_n = 0
        self.table_n = 0
        self._headings = []
        self._style()
        if doc is None:
            sec = self.doc.sections[0]
            a4(sec, margin=2.0, top=2.1, bottom=1.7)
            self._running_header(sec)
            page_numbers(sec, start=1)
        elif body_after_cover:
            sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
            for el in sec._sectPr.findall(qn("w:pgNumType")):
                sec._sectPr.remove(el)
            a4(sec, margin=2.0, top=2.1, bottom=1.7)
            self._running_header(sec)
            page_numbers(sec, start=1)
            self.body_section = sec

    # ------------------------------------------------------------------ styles
    def _face(self, font, name=DOC_FONT):
        font.name = name
        rpr = font.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.append(rf)
        for a in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(a), name)

    def _style(self):
        ink = RGBColor.from_string(self.pal["ink"].lstrip("#"))
        body = RGBColor(0x1A, 0x1A, 0x1A)
        n = self.doc.styles["Normal"]
        self._face(n.font)
        n.font.size = Pt(9.8)
        n.font.color.rgb = body
        n.paragraph_format.space_after = Pt(5)
        n.paragraph_format.space_before = Pt(0)
        for s, sz in (("Heading 1", 15.5), ("Heading 2", 12), ("Heading 3", 10.6)):
            st = self.doc.styles[s]
            self._face(st.font)
            st.font.size = Pt(sz)
            st.font.color.rgb = ink
            st.font.bold = True
        self.doc.styles["Heading 1"].paragraph_format.space_before = Pt(14)
        self.doc.styles["Heading 1"].paragraph_format.space_after = Pt(2)
        self.doc.styles["Heading 2"].paragraph_format.space_before = Pt(10)
        self.doc.styles["Heading 2"].paragraph_format.space_after = Pt(2)
        self.doc.styles["Heading 3"].paragraph_format.space_before = Pt(8)
        self.doc.styles["Heading 3"].paragraph_format.space_after = Pt(1)

    # ------------------------------------------------------------------ atoms
    def rule(self, width=2.0, space_after=7, colour=None, space_before=0):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after = Pt(space_after)
        p.paragraph_format.line_spacing = Pt(2)
        p.add_run().font.size = Pt(1)
        pbdr = OxmlElement("w:pBdr")
        bot = OxmlElement("w:bottom")
        bot.set(qn("w:val"), "single")
        bot.set(qn("w:sz"), str(int(width * 8)))
        bot.set(qn("w:space"), "0")
        bot.set(qn("w:color"), (colour or self.pal["rule"]).lstrip("#"))
        pbdr.append(bot)
        p.paragraph_format.element.get_or_add_pPr().append(pbdr)

    def h1(self, text):
        self.doc.add_heading(text, level=1)
        self.rule()
        self._headings.append((1, text))

    def h2(self, text):
        self.doc.add_heading(text, level=2)
        self._headings.append((2, text))

    def h3(self, text):
        self.doc.add_heading(text, level=3)
        self._headings.append((3, text))

    def p(self, text, size=9.8, italic=False, bold=False, colour=None, space=5,
          align=None, indent=None):
        para = self.doc.add_paragraph()
        run = para.add_run(text)
        run.font.size = Pt(size)
        run.italic = italic
        run.bold = bold
        if colour:
            run.font.color.rgb = RGBColor.from_string(colour.lstrip("#"))
        para.paragraph_format.space_after = Pt(space)
        if align:
            para.alignment = align
        if indent:
            para.paragraph_format.left_indent = Cm(indent)
        return para

    def bullet(self, text, bold_lead=None, size=9.8, level=0):
        para = self.doc.add_paragraph(style="List Bullet")
        if level:
            para.paragraph_format.left_indent = Cm(0.75 + 0.5 * level)
        if bold_lead:
            r = para.add_run(bold_lead)
            r.bold = True
            r.font.size = Pt(size)
        r = para.add_run(text)
        r.font.size = Pt(size)
        para.paragraph_format.space_after = Pt(2.5)
        return para

    def numbered(self, text, size=9.8, bold_lead=None):
        para = self.doc.add_paragraph(style="List Number")
        if bold_lead:
            r = para.add_run(bold_lead)
            r.bold = True
            r.font.size = Pt(size)
        r = para.add_run(text)
        r.font.size = Pt(size)
        para.paragraph_format.space_after = Pt(2.5)
        return para

    def callout(self, heading, body, fill=None, size_head=9.8, size_body=9.3,
                mono_code=False):
        """Shaded side-rule callout. Multi-line bodies get one paragraph per line;
        with mono_code=True, indented or brace/quote-led lines render in a mono font."""
        t = self.doc.add_table(rows=1, cols=1)
        c = t.rows[0].cells[0]
        shade(c, fill or self.pal["tint2"])
        tcpr = c._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "24")
        left.set(qn("w:color"), self.pal["rule"].lstrip("#"))
        borders.append(left)
        tcpr.append(borders)
        c.text = ""
        if heading:
            ph = c.paragraphs[0]
            rh = ph.add_run(heading)
            rh.bold = True
            rh.font.size = Pt(size_head)
            rh.font.color.rgb = RGBColor.from_string(self.pal["ink"].lstrip("#"))
            ph.paragraph_format.space_after = Pt(3)
        lines = body.split("\n")
        for i, line in enumerate(lines):
            para = c.paragraphs[0] if (i == 0 and not heading) else c.add_paragraph()
            para.paragraph_format.space_after = Pt(1)
            para.paragraph_format.space_before = Pt(0)
            run = para.add_run(line)
            code = mono_code and (line.startswith("  ") or
                                  line.strip().startswith(("{", "}", "\"", "[")))
            run.font.name = "Courier New" if code else DOC_FONT
            run.font.size = Pt(7.6 if code else size_body)
            run.font.color.rgb = RGBColor.from_string(self.pal["ink"].lstrip("#"))
        tail = self.doc.add_paragraph()
        tail.paragraph_format.space_after = Pt(3)
        return t

    def table(self, headers, rows, widths=None, size=8.0, header_fill=None,
              zebra=True):
        self.table_n += 1
        t = self.doc.add_table(rows=1, cols=len(headers))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, h in enumerate(headers):
            c = t.rows[0].cells[i]
            shade(c, header_fill or self.pal["base"])
            c.text = ""
            run = c.paragraphs[0].add_run(str(h))
            run.bold = True
            run.font.size = Pt(size)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        for n, row in enumerate(rows):
            cells = t.add_row().cells
            for i, v in enumerate(row):
                if zebra and n % 2:
                    shade(cells[i], self.pal["tint"])
                cells[i].text = ""
                para = cells[i].paragraphs[0]
                text = str(v)
                bold = text.startswith("*") and text.endswith("*")
                if bold:
                    text = text.strip("*")
                run = para.add_run(text)
                run.font.size = Pt(size)
                run.bold = bold
        if widths:
            for r in t.rows:
                for i, w in enumerate(widths):
                    r.cells[i].width = Cm(w)
        hdr = OxmlElement("w:tblHeader")
        t.rows[0]._tr.get_or_add_trPr().append(hdr)
        for r in t.rows:
            cs = OxmlElement("w:cantSplit")
            r._tr.get_or_add_trPr().append(cs)
            for c in r.cells:
                for pp in c.paragraphs:
                    pp.paragraph_format.space_after = Pt(1)
                    pp.paragraph_format.space_before = Pt(1)
        return t

    def figure(self, path, caption, width=16.4, numbered=True):
        self.figure_n += 1
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(2)
        para.add_run().add_picture(path, width=Cm(width))
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        label = f"Figure {self.figure_n} \u2014 " if numbered else ""
        r = cap.add_run(label + caption)
        r.font.size = Pt(8.2)
        r.italic = True
        r.font.color.rgb = RGBColor.from_string(self.pal["muted"].lstrip("#"))
        cap.paragraph_format.space_after = Pt(7)
        return para

    def pagebreak(self):
        self.doc.add_page_break()

    def new_section(self, landscape=False):
        sec = self.doc.add_section(WD_SECTION.NEW_PAGE)
        for el in sec._sectPr.findall(qn("w:pgNumType")):
            sec._sectPr.remove(el)
        if landscape:
            sec.orientation = WD_ORIENT.LANDSCAPE
            sec.page_width, sec.page_height = Cm(29.7), Cm(21.0)
            sec.left_margin = sec.right_margin = Cm(1.4)
            sec.top_margin, sec.bottom_margin = Cm(1.4), Cm(1.0)
        else:
            a4(sec, margin=2.0, top=2.1, bottom=1.7)
        self._running_header(sec)
        page_numbers(sec)
        return sec

    # ------------------------------------------------------------------ header/footer
    def _running_header(self, sec):
        hdr = sec.header
        hdr.is_linked_to_previous = False
        t = hdr.add_table(rows=1, cols=2, width=Cm(17.0))
        t.autofit = False
        t.columns[0].width, t.columns[1].width = Cm(10.0), Cm(7.0)
        left = t.rows[0].cells[0].paragraphs[0]
        r = left.add_run("AI-DSM")
        r.bold = True
        r.font.size = Pt(8.5)
        r.font.color.rgb = RGBColor.from_string(self.pal["ink"].lstrip("#"))
        r2 = left.add_run(f"  \u00b7  {self.doc_short}")
        r2.font.size = Pt(8.5)
        r2.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        right = t.rows[0].cells[1].paragraphs[0]
        right.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r3 = right.add_run(self.header_right)
        r3.font.size = Pt(8.5)
        r3.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        for c in t.rows[0].cells:
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        pb = hdr.add_paragraph()
        pb.paragraph_format.space_before = Pt(0)
        pb.paragraph_format.space_after = Pt(0)
        pbdr = OxmlElement("w:pBdr")
        bot = OxmlElement("w:bottom")
        bot.set(qn("w:val"), "single")
        bot.set(qn("w:sz"), "6")
        bot.set(qn("w:space"), "1")
        bot.set(qn("w:color"), self.pal["rule"].lstrip("#"))
        pbdr.append(bot)
        pb.paragraph_format.element.get_or_add_pPr().append(pbdr)

    # ------------------------------------------------------------------ TOC
    def toc(self, entries):
        """A real Word TOC field. `entries` = list of (level, text, page or None).

        Structured the way Word itself writes a TOC: the field begins at the top
        of the first entry paragraph and ends at the close of the last one, with
        the pre-computed result between them.  Word and LibreOffice both treat it
        as a live field and rebuild the whole table on Update Field.
        """
        # de-duplicate, preserving order
        cleaned = []
        seen = set()
        for level, text, page in entries:
            if text in seen:
                continue
            seen.add(text)
            cleaned.append((level, text, page))

        paras = []
        for level, text, page in cleaned:
            p = self.doc.add_paragraph()
            pf = p.paragraph_format
            pf.space_after = Pt(1.5)
            pf.tab_stops.add_tab_stop(Cm(17.0), WD_TAB_ALIGNMENT.RIGHT,
                                      WD_TAB_LEADER.DOTS)
            if level == 2:
                pf.left_indent = Cm(0.55)
            elif level == 3:
                pf.left_indent = Cm(1.10)
                pf.space_after = Pt(0.5)
            size = Pt(9.3 if level == 1 else 8.8 if level == 2 else 8.3)
            r = p.add_run(text)
            r.font.size = size
            r.bold = level == 1
            r.font.color.rgb = RGBColor.from_string(
                (self.pal["ink"] if level == 1 else "#333333").lstrip("#"))
            r2 = p.add_run("\t" + (str(page) if page else "\u2013"))
            r2.font.size = size
            r2.font.color.rgb = RGBColor(0x44, 0x44, 0x44)
            paras.append(p)

        if not paras:
            return

        # field begin / instruction / separator at the head of the first entry.
        # Insert in reverse order so the final sequence is begin, instr, separate.
        first = paras[0]
        for kind in ("separate", "instr", "begin"):
            run = OxmlElement("w:r")
            if kind == "instr":
                el = OxmlElement("w:instrText")
                el.set(qn("xml:space"), "preserve")
                el.text = ' TOC \\o "1-3" \\h \\z \\u '
            else:
                el = OxmlElement("w:fldChar")
                el.set(qn("w:fldCharType"), kind)
            run.append(el)
            first._p.insert(0, run)

        # field end at the close of the last entry paragraph
        endrun = OxmlElement("w:r")
        endel = OxmlElement("w:fldChar")
        endel.set(qn("w:fldCharType"), "end")
        endrun.append(endel)
        paras[-1]._p.append(endrun)

    # ------------------------------------------------------------------ refs / glossary
    def references(self, items):
        for i, item in enumerate(items, start=1):
            p = self.doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Cm(1.0)
            pf.first_line_indent = Cm(-1.0)
            pf.space_after = Pt(3)
            r = p.add_run(f"[{i}]  ")
            r.bold = True
            r.font.size = Pt(8.6)
            r2 = p.add_run(item)
            r2.font.size = Pt(8.6)

    def glossary(self, entries):
        self.table(["Term", "Working definition in this document"],
                   [[t, d] for t, d in entries], widths=[4.6, 12.4], size=8.2)

    def save(self, path):
        self.doc.save(path)
        return path


# --------------------------------------------------------------------------- helpers
def a4(sec, margin=2.0, top=2.1, bottom=1.7):
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(margin)
    sec.top_margin, sec.bottom_margin = Cm(top), Cm(bottom)
    return sec


def shade(cell_or_para, hexrgb):
    el = OxmlElement("w:shd")
    el.set(qn("w:val"), "clear")
    el.set(qn("w:fill"), hexrgb.lstrip("#"))
    target = (cell_or_para._tc.get_or_add_tcPr() if hasattr(cell_or_para, "_tc")
              else cell_or_para.paragraph_format.element.get_or_add_pPr())
    target.append(el)


def page_numbers(sec, start=None):
    sec.footer.is_linked_to_previous = False
    if start is not None:
        pg = OxmlElement("w:pgNumType")
        pg.set(qn("w:start"), str(start))
        sec._sectPr.append(pg)
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            f = OxmlElement("w:fldChar")
            f.set(qn("w:fldCharType"), kind)
        else:
            f = OxmlElement("w:instrText")
            f.set(qn("xml:space"), "preserve")
            f.text = " PAGE "
        run = p.add_run()
        run.font.size = Pt(8.5)
        run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        run._r.append(f)


def cover_section(doc, cover_png):
    """First, zero-margin section: the rendered cover as a single image."""
    sec = doc.sections[0]
    a4(sec, margin=0.0, top=0.0, bottom=0.0)
    sec.header.is_linked_to_previous = False
    sec.footer.is_linked_to_previous = False
    sec.header_distance = sec.footer_distance = Cm(0)
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(cover_png, width=Cm(20.98), height=Cm(29.66))
    return sec


def cover_for(palette_key, doc_label, kicker, title_lines, standfirst, chips,
              footer_left, footer_right, seed=42):
    """Render the cover image and return a Document whose first section is it."""
    png = os.path.join(ASSETS, f"cover_{palette_key}.png")
    render_cover(png, palette_key, doc_label, kicker, title_lines, standfirst,
                 chips, footer_left, footer_right, seed=seed)
    doc = Document()
    cover_section(doc, png)
    return doc


_CITE_RE = None


def finalize_references(builder, refs_table, marker="[REFERENCE_LIST]"):
    """Replace [[key]] markers with numbers and expand the reference list.

    Numbers are assigned in order of first appearance across the whole document
    (body paragraphs and tables).  The paragraph whose text is exactly `marker`
    is replaced by the numbered reference entries of the works actually cited.
    """
    import re
    doc = builder.doc
    order = []

    def sub(text):
        def repl(m):
            key = m.group(1)
            if key not in refs_table:
                return m.group(0)
            if key not in order:
                order.append(key)
            return f"[{order.index(key) + 1}]"
        return re.sub(r"\[\[([a-z0-9_]+)\]\]", repl, text)

    def walk_paragraphs(container):
        for p in container.paragraphs:
            full = "".join(r.text for r in p.runs)
            if "[[" in full:
                new = sub(full)
                if p.runs:
                    p.runs[0].text = new
                    for r in p.runs[1:]:
                        r.text = ""

    walk_paragraphs(doc)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                walk_paragraphs(cell)

    # expand the reference list
    for p in doc.paragraphs:
        if p.text.strip() == marker:
            for i, key in enumerate(order, start=1):
                p2 = p.insert_paragraph_before()
                pf = p2.paragraph_format
                pf.left_indent = Cm(1.0)
                pf.first_line_indent = Cm(-1.0)
                pf.space_after = Pt(3)
                r = p2.add_run(f"[{i}]  ")
                r.bold = True
                r.font.size = Pt(8.6)
                r2 = p2.add_run(refs_table[key])
                r2.font.size = Pt(8.6)
            p._element.getparent().remove(p._element)
            break
    return order
