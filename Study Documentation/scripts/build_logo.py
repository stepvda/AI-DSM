#!/usr/bin/env python3
"""build_logo.py — the AI-DSM identity: mark, wordmark, lockups.

The mark is the programme's own instrument drawn as a symbol.  A regular decagon
with a node on each vertex is the fixed measuring frame — the ten SCT axes, the
same ten every system is scored against.  Inside it sits an irregular filled
polygon: one system's profile, high on some axes, notched on others.  The tension
between the perfect frame and the uneven reading is the thesis of the manual, so
the logo says it without a word: a grown system, measured against a fixed standard.

Everything here is geometry plus glyph outlines pulled from Carlito, so the SVGs
carry no font dependency and the whole set regenerates from this one file.

Colours come from common_brand.PALETTES["proposal"], which is the AI-DSM v1.2/v1.3
cover scheme; this module never invents a colour.

Outputs land in <repo>/brand/logo/.  Run:  python3 build_logo.py

Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import math
import os
import subprocess
import sys

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common_brand import PALETTES, SANS, SERIF  # noqa: E402  (palette single source of truth)

REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(REPO, "brand", "logo")

_P = PALETTES["proposal"]
GOLD = _P["accent"]      # #F2B84B — the profile
TEAL = _P["accent2"]     # #8FD3D0 — the frame, on dark grounds
NAVY = _P["ink"]         # #1B2450 — the frame and wordmark, on light grounds
DEEP = _P["deep"]        # #0C1027 — the dark ground itself
SAND = _P["serif"]       # #F1D79B — the descriptor, on dark grounds
MUTED = _P["muted"]      # #5A6180 — the descriptor, on light grounds
WHITE = "#FFFFFF"

# --------------------------------------------------------------------------- mark
# Ten axis readings, clockwise from the top.  Solved, not sketched, against three
# constraints that pull against each other:
#   * the polygon's area centroid sits on the frame's centre (0.04 units off), so the
#     reading does not hang to one side and drag the lockup with it;
#   * it is not mirror-symmetric about any axis — a symmetric reading looks like an
#     object (a bell, a shield) instead of a measurement;
#   * three notches, four readings at or above 0.84, so the silhouette is faceted
#     enough to learn and still legible as one shape at favicon size.
PROFILE = [0.92, 0.49, 1.00, 0.92, 0.55, 0.66, 0.99, 0.88, 0.52, 0.89]

BOX = 128.0            # the mark's native square
CENTRE = BOX / 2
R_RING = 52.0          # decagon circumradius
PROFILE_SCALE = 0.78   # fills the frame without crowding the axis nodes
RING_W = 3.0
NODE_R = 4.6
JOIN_R = 3.0           # rounded join on the profile: drawn, not plotted


def _ring_points(vals=None, n=10, r=R_RING):
    """n points on a circle, first at twelve o'clock, going clockwise."""
    out = []
    for i in range(n):
        a = math.radians(-90 + i * 360 / n)
        rr = r * (vals[i] if vals else 1.0)
        out.append((CENTRE + rr * math.cos(a), CENTRE + rr * math.sin(a)))
    return out


def _path_d(pts):
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + " Z"


def profile_balance():
    """Distance from the profile's area centroid to the frame's centre, in mark units.

    Kept as a live check rather than a comment: edit PROFILE and build() will tell you
    if the silhouette has started to hang to one side.
    """
    prof = _ring_points([v * PROFILE_SCALE for v in PROFILE])
    gx, gy = _centroid(prof)
    return math.hypot(gx - CENTRE, gy - CENTRE)


def _centroid(pts):
    a = cx = cy = 0.0
    for i, (x0, y0) in enumerate(pts):
        x1, y1 = pts[(i + 1) % len(pts)]
        cross = x0 * y1 - x1 * y0
        a += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    a *= 0.5
    return cx / (6 * a), cy / (6 * a)


def mark_svg(frame_colour, profile_colour, x=0.0, y=0.0, size=BOX):
    """The mark as a <g>, scaled and placed; no background."""
    ring = _ring_points()
    prof = _ring_points([v * PROFILE_SCALE for v in PROFILE])

    s = float(size) / BOX
    parts = [f'<g transform="translate({x:.3f},{y:.3f}) scale({s:.6f})">']
    parts.append(f'<path d="{_path_d(ring)}" fill="none" stroke="{frame_colour}" '
                 f'stroke-width="{RING_W}" stroke-linejoin="round"/>')
    for px, py in ring:
        parts.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{NODE_R}" fill="{frame_colour}"/>')
    parts.append(f'<path d="{_path_d(prof)}" fill="{profile_colour}" stroke="{profile_colour}" '
                 f'stroke-width="{JOIN_R}" stroke-linejoin="round"/>')
    parts.append("</g>")
    return "\n".join(parts)


# ----------------------------------------------------------------------- wordmark
_FONT_CACHE: dict[str, tuple] = {}


def _load(kind="bold", serif=False):
    table = SERIF if serif else SANS
    for path in table[kind]:
        if os.path.exists(path):
            break
    else:
        raise SystemExit(f"no font found for {kind}/{'serif' if serif else 'sans'}")
    if path not in _FONT_CACHE:
        f = TTFont(path)
        _FONT_CACHE[path] = (f, f.getGlyphSet(), f.getBestCmap(),
                             f["head"].unitsPerEm, f["hmtx"])
    return _FONT_CACHE[path]


def cap_height(kind="bold", serif=False):
    f, gs, cmap, upem, _ = _load(kind, serif)
    try:
        return f["OS/2"].sCapHeight / upem
    except Exception:
        return 0.70


def text_width(text, size, kind="bold", serif=False, tracking=0.0):
    """Advance width in user units; tracking is a fraction of the font size."""
    _, _, cmap, upem, hmtx = _load(kind, serif)
    total = sum(hmtx[cmap[ord(c)]][0] for c in text) * size / upem
    return total + tracking * size * (len(text) - 1)


def text_svg(text, x, y, size, colour, kind="bold", serif=False, tracking=0.0):
    """Text as outlines on a baseline at y — no font dependency in the output."""
    _, gs, cmap, upem, hmtx = _load(kind, serif)
    s = size / upem
    track_units = tracking * size / s          # tracking back in font units
    glyphs, pen_x = [], 0.0
    for ch in text:
        name = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[name].draw(pen)
        d = pen.getCommands()
        if d.strip():
            glyphs.append(f'<path transform="translate({pen_x:.1f},0)" d="{d}"/>')
        pen_x += hmtx[name][0] + track_units
    inner = "".join(glyphs)
    return (f'<g fill="{colour}" transform="translate({x:.3f},{y:.3f}) '
            f'scale({s:.6f},{-s:.6f})">{inner}</g>')


# ------------------------------------------------------------------------ lockups
WORDMARK = "AI-DSM"
WM_TRACK = 0.025                                        # matches the cover wordmark
DESC_SHORT = "DISPOSITIONS · TRAITS · PATHOLOGIES"
DESC_LONG = "A Diagnostic and Statistical Manual of AI Dispositions"
DESC_TRACK = 0.13


def _svg(w, h, body, bg=None):
    rect = f'<rect width="{w:.2f}" height="{h:.2f}" fill="{bg}"/>' if bg else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.2f}" height="{h:.2f}" '
            f'viewBox="0 0 {w:.2f} {h:.2f}">{rect}\n{body}\n</svg>')


def lockup_horizontal(frame, profile, word, desc_col, bg=None, descriptor=DESC_SHORT,
                      wm_size=86.0, d_size=17.0, d_track=None, rule=True):
    """Mark left, two-line text right — the letterhead and email-footer form.

    The descriptor is tracked to the wordmark's exact width rather than set at a
    fixed letterspacing: a flush two-line block is what makes the lockup look drawn
    instead of typed, and it holds whichever descriptor string is used.
    """
    gap = 40.0
    wm_cap = cap_height() * wm_size
    d_cap = cap_height() * d_size
    lead = 21.0                               # wordmark baseline → descriptor cap top

    block_h = wm_cap + lead + d_cap
    top = CENTRE - block_h / 2
    wm_base = top + wm_cap
    d_base = wm_base + lead + d_cap

    wm_w = text_width(WORDMARK, wm_size, tracking=WM_TRACK)
    if d_track is None:                       # justify the descriptor to the wordmark
        natural = text_width(descriptor, d_size)
        d_track = (wm_w - natural) / (d_size * (len(descriptor) - 1))
        d_track = max(0.06, min(0.42, d_track))
    d_w = text_width(descriptor, d_size, tracking=d_track)

    tx = BOX + gap
    if rule:
        tx += 22.0
    w = tx + max(wm_w, d_w) + 6.0
    body = [mark_svg(frame, profile)]
    if rule:
        body.append(f'<line x1="{BOX + gap - 11:.2f}" y1="{top - 4:.2f}" '
                    f'x2="{BOX + gap - 11:.2f}" y2="{top + block_h + 4:.2f}" '
                    f'stroke="{frame}" stroke-width="2" opacity="0.55"/>')
    body.append(text_svg(WORDMARK, tx, wm_base, wm_size, word, tracking=WM_TRACK))
    body.append(text_svg(descriptor, tx, d_base, d_size, desc_col, tracking=d_track))
    return _svg(w, BOX, "\n".join(body), bg)


def lockup_compact(frame, profile, word, desc_col=None, bg=None, wm_size=76.0, rule=False):
    """Mark and wordmark only — for anything below the descriptor's legible size.

    The two-line lockup needs ~16 mm of mark height before the descriptor drops under
    6 pt; under that this is the form to use.  Slide corners, favicons with a label,
    running headers, email signatures.
    """
    gap = 34.0
    wm_cap = cap_height() * wm_size
    wm_base = CENTRE + wm_cap / 2
    tx = BOX + gap + (20.0 if rule else 0.0)
    wm_w = text_width(WORDMARK, wm_size, tracking=WM_TRACK)
    body = [mark_svg(frame, profile)]
    if rule:
        body.append(f'<line x1="{BOX + gap - 10:.2f}" y1="{CENTRE - wm_cap / 2 - 4:.2f}" '
                    f'x2="{BOX + gap - 10:.2f}" y2="{CENTRE + wm_cap / 2 + 4:.2f}" '
                    f'stroke="{frame}" stroke-width="2" opacity="0.55"/>')
    body.append(text_svg(WORDMARK, tx, wm_base, wm_size, word, tracking=WM_TRACK))
    return _svg(tx + wm_w + 6.0, BOX, "\n".join(body), bg)


def lockup_stacked(frame, profile, word, desc_col, bg=None, descriptor=DESC_LONG):
    """Mark over wordmark over a rule over a serif line — the cover-page form."""
    m = 176.0
    wm_size = 100.0
    wm_cap = cap_height() * wm_size
    d_size = 21.0
    d_cap = cap_height("regular", serif=True) * d_size

    gap1, gap2, gap3 = 44.0, 26.0, 26.0       # mark→word, word→rule, rule→descriptor
    wm_w = text_width(WORDMARK, wm_size, tracking=WM_TRACK)
    d_w = text_width(descriptor, d_size, "regular", serif=True)
    rule_w = max(wm_w * 1.04, d_w * 0.55)
    w = max(m, wm_w, d_w) + 16.0
    cx = w / 2

    y = 0.0
    body = [mark_svg(frame, profile, x=cx - m / 2, y=y, size=m)]
    y += m + gap1
    wm_base = y + wm_cap
    body.append(text_svg(WORDMARK, cx - wm_w / 2, wm_base, wm_size, word, tracking=WM_TRACK))
    y = wm_base + gap2
    body.append(f'<line x1="{cx - rule_w / 2:.2f}" y1="{y:.2f}" x2="{cx + rule_w / 2:.2f}" '
                f'y2="{y:.2f}" stroke="{profile}" stroke-width="2.4"/>')
    y += gap3 + d_cap
    body.append(text_svg(descriptor, cx - d_w / 2, y, d_size, desc_col,
                         kind="regular", serif=True))
    return _svg(w, y + 10.0, "\n".join(body), bg)


def mark_only(frame, profile, bg=None, pad=8.0):
    size = BOX + 2 * pad
    return _svg(size, size, mark_svg(frame, profile, x=pad, y=pad), bg)


def mark_badge(frame, profile, ground):
    """The mark in a filled disc — avatars, favicons, stamps."""
    size = 160.0
    c = size / 2
    body = (f'<circle cx="{c}" cy="{c}" r="{c}" fill="{ground}"/>'
            + mark_svg(frame, profile, x=(size - 108) / 2, y=(size - 108) / 2, size=108))
    return _svg(size, size, body)


# -------------------------------------------------------------------------- build
# (frame, profile, wordmark, descriptor) per colourway.
WAYS = {
    "on-dark":    (TEAL, GOLD, WHITE, SAND),
    "on-light":   (NAVY, GOLD, NAVY, MUTED),
    "mono-ink":   (NAVY, NAVY, NAVY, NAVY),
    "mono-white": (WHITE, WHITE, WHITE, WHITE),
    "mono-gold":  (GOLD, GOLD, GOLD, GOLD),
}
# Grounds used only for the PNG previews, so a white-on-white file is still visible.
PREVIEW_BG = {"on-dark": DEEP, "on-light": WHITE, "mono-ink": WHITE,
              "mono-white": DEEP, "mono-gold": DEEP}


def _write(name, svg):
    path = os.path.join(OUT, name + ".svg")
    with open(path, "w") as fh:
        fh.write(svg)
    return path


def _render(name, png_width, bg=None):
    """rsvg-convert to PNG; transparent unless a ground is given."""
    src = os.path.join(OUT, name + ".svg")
    dst = os.path.join(OUT, name + ".png")
    cmd = ["rsvg-convert", "-w", str(png_width), "-o", dst]
    if bg:
        cmd += ["-b", bg]
    subprocess.run(cmd + [src], check=True)
    return dst


def build():
    os.makedirs(OUT, exist_ok=True)
    bal = profile_balance()
    if bal > 0.5:
        print(f"warning: profile centroid is {bal:.2f} units off centre — the mark will "
              f"look like it is sliding out of its frame")
    made = []
    for way, (frame, prof, word, desc) in WAYS.items():
        made.append(_write(f"aidsm-lockup-horizontal-{way}",
                           lockup_horizontal(frame, prof, word, desc)))
        made.append(_write(f"aidsm-lockup-horizontal-long-{way}",
                           lockup_horizontal(frame, prof, word, desc,
                                             descriptor=DESC_LONG.upper())))
        made.append(_write(f"aidsm-lockup-stacked-{way}",
                           lockup_stacked(frame, prof, word, desc)))
        made.append(_write(f"aidsm-lockup-compact-{way}",
                           lockup_compact(frame, prof, word)))
        made.append(_write(f"aidsm-mark-{way}", mark_only(frame, prof)))
        # PNGs at the sizes the documents actually use.
        _render(f"aidsm-lockup-horizontal-{way}", 1200)
        _render(f"aidsm-lockup-horizontal-long-{way}", 1600)
        _render(f"aidsm-lockup-stacked-{way}", 1200)
        _render(f"aidsm-lockup-compact-{way}", 900)
        _render(f"aidsm-mark-{way}", 512)

    # Badges and favicons: the mark in a disc, both grounds.
    made.append(_write("aidsm-badge-navy", mark_badge(TEAL, GOLD, DEEP)))
    made.append(_write("aidsm-badge-gold", mark_badge(DEEP, DEEP, GOLD)))
    for px in (512, 256, 128, 64, 32):
        _render("aidsm-badge-navy", px)
        os.rename(os.path.join(OUT, "aidsm-badge-navy.png"),
                  os.path.join(OUT, f"aidsm-badge-navy-{px}.png"))
    _render("aidsm-badge-gold", 512)

    # Print-ready vector for Word and InDesign.
    for way in ("on-dark", "on-light", "mono-ink"):
        for form in ("lockup-horizontal", "lockup-stacked", "lockup-compact"):
            src = os.path.join(OUT, f"aidsm-{form}-{way}.svg")
            subprocess.run(["rsvg-convert", "-f", "pdf", "-o",
                            os.path.join(OUT, f"aidsm-{form}-{way}.pdf"), src], check=True)
    print(f"wrote {len(os.listdir(OUT))} files to {OUT}")


if __name__ == "__main__":
    build()
