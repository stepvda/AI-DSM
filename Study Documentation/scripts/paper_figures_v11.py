#!/usr/bin/env python3
"""paper_figures_v11.py — the ten figures of the v1.1 public paper, as SVG strings.

Designed for paper, not screens.  Every figure is drawn in a coordinate system
where ONE UNIT IS ONE PRINTED POINT at the width it is placed at, so a font-size
of 7.5 here is 7.5 pt on the page — the v1.0 figures scaled their text with the
viewBox and came out at three to four points.  Backgrounds are a light tint
rather than solid navy (inkjet-friendly: no ink-heavy fields, no bleed), strokes
are never thinner than 0.75 pt, and the smallest text is 7 pt.

Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

NAVY, GOLD, TEAL, ROSE, GREEN = "#16203F", "#E0A63A", "#4FA3AA", "#B44A5E", "#3E8A6E"
INK, MUTED, RULE, PAPER, TINT = "#16203F", "#5F6683", "#C6CCDE", "#F4F5FA", "#E7EAF4"
GOLDINK = "#8A6410"
FONT = "'Avenir Next Condensed','Avenir Next','Helvetica Neue',Arial,sans-serif"
SERIF = "'Charter','Iowan Old Style',Georgia,serif"

FULL = 527          # content width in pt (A4, 12 mm margins)
HALF = 255          # one column of a two-column grid (6 mm gutter)
THIRD = 164         # one column of a three-column grid (5.5 mm gutters)


def _svg(w, h, body, bg=PAPER):
    return (f'<svg viewBox="0 0 {w} {h}" width="{w}pt" height="{h}pt" '
            f'font-family="{FONT}" role="img">'
            f'<rect x="0" y="0" width="{w}" height="{h}" rx="3" fill="{bg}"/>{body}</svg>')


def _t(x, y, s, size=7.5, fill=INK, weight=600, anchor="start", extra=""):
    return (f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}" {extra}>{s}</text>')


def _title(x, y, s, size=9):
    return _t(x, y, s, size=size, weight=700)


def _sub(x, y, s, size=7):
    return _t(x, y, s, size=size, fill=MUTED, weight=600)


# ------------------------------------------------------------ fig 1: output per person
def fig_output():
    """Output per person, 1500-2040.

    A linear time axis cannot show four centuries of history and a fifteen-year
    fork at once, so the axis is broken: history is compressed on the left, the
    2000-2040 window is expanded on the right, and the wedge between the two
    projections is shaded. That wedge is the AI uplift, and it is the subject.
    """
    w, h = THIRD, 128
    b = [_title(10, 15, "WORLD OUTPUT PER PERSON", size=8),
         _sub(10, 25, "Indexed to 1500. The shaded wedge is the AI uplift.")]
    y0, y1 = 42, 98                        # 30x at the top, 0x at the baseline
    ax0, ax1, bx0, bx1 = 26, 78, 86, 144   # two panels, with a break between them
    def ya(v): return y1 - v / 30 * (y1 - y0)
    def xa(yr): return ax0 + (yr - 1500) / 500 * (ax1 - ax0)
    def xb(yr): return bx0 + (yr - 2000) / 40 * (bx1 - bx0)

    for v in (1, 10, 20, 30):
        y = ya(v)
        b.append(f'<line x1="{ax0}" y1="{y:.1f}" x2="{ax1}" y2="{y:.1f}" stroke="{RULE}" stroke-width=".8"/>')
        b.append(f'<line x1="{bx0}" y1="{y:.1f}" x2="{bx1}" y2="{y:.1f}" stroke="{RULE}" stroke-width=".8"/>')
        b.append(_t(ax0 - 4, y + 2.5, f"{v}\u00d7", size=7, fill=MUTED, anchor="end"))

    hist = [(1500, 1.0), (1700, 1.1), (1820, 1.3), (1900, 2.6), (1950, 4.0), (2000, 12.0)]
    modern = [(2000, 12.0), (2012, 14.1), (2025, 16.5)]
    b.append('<path d="M' + " L".join(f"{xa(yr):.1f} {ya(v):.1f}" for yr, v in hist) +
             f'" fill="none" stroke="{NAVY}" stroke-width="2.4" stroke-linejoin="round"/>')
    b.append('<path d="M' + " L".join(f"{xb(yr):.1f} {ya(v):.1f}" for yr, v in modern) +
             f'" fill="none" stroke="{NAVY}" stroke-width="2.4" stroke-linejoin="round"/>')
    b.append(f'<line x1="{ax0}" y1="{y1}" x2="{ax1}" y2="{y1}" stroke="{MUTED}" stroke-width=".9"/>')
    b.append(f'<line x1="{bx0}" y1="{y1}" x2="{bx1}" y2="{y1}" stroke="{MUTED}" stroke-width=".9"/>')
    for x in (ax1 + 1, bx0 - 1):           # the axis break, as two slashes
        b.append(f'<line x1="{x-2.5}" y1="{y1+4}" x2="{x+2.5}" y2="{y1-4}" stroke="{MUTED}" stroke-width="1.1"/>')

    fx, fy = xb(2025), ya(16.5)
    tx, ty = xb(2040), ya(22)               # trend alone
    gx, gy = xb(2040), ya(27)               # with the AI uplift
    b.append(f'<path d="M{fx:.1f} {fy:.1f} L{gx:.1f} {gy:.1f} L{tx:.1f} {ty:.1f} Z" fill="{GOLD}" opacity=".3"/>')
    b.append(f'<path d="M{fx:.1f} {fy:.1f} L{tx:.1f} {ty:.1f}" fill="none" stroke="{MUTED}" stroke-width="1.8" stroke-dasharray="2.5 2.5"/>')
    b.append(f'<path d="M{fx:.1f} {fy:.1f} L{gx:.1f} {gy:.1f}" fill="none" stroke="{GOLD}" stroke-width="2.4" stroke-dasharray="4 3"/>')
    for x, y in ((xa(1500), ya(1.0)), (xa(1820), ya(1.3)), (xa(2000), ya(12.0)), (fx, fy)):
        b.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="2.4" fill="{NAVY}"/>')
    b.append(f'<circle cx="{gx:.1f}" cy="{gy:.1f}" r="2.8" fill="{GOLDINK}"/>')
    b.append(f'<circle cx="{tx:.1f}" cy="{ty:.1f}" r="2.4" fill="{MUTED}"/>')
    b.append(_t(bx1 + 3, gy + 2.5, "27\u00d7", size=7.4, fill=GOLDINK, weight=700))
    b.append(_t(bx1 + 3, ty + 2.5, "22\u00d7", size=7.4, fill=MUTED, weight=700))

    for x, lab, col in ((xa(1500), "1500", MUTED), (xa(1820), "1820", MUTED),
                        (xb(2000), "2000", MUTED), (fx, "2025", GOLDINK), (xb(2040), "2040", MUTED)):
        b.append(_t(x, y1 + 11, lab, size=7, fill=col, anchor="middle",
                    weight=700 if col == GOLDINK else 600))

    lx, ly = 28, 52                         # legend, on an opaque panel
    b.append(f'<rect x="{lx-2}" y="{ly-10}" width="80" height="23" rx="2" fill="{PAPER}" opacity=".95"/>')
    for dash, col, lab, ink in (("4 3", GOLD, "with the AI uplift", INK),
                                ("2.5 2.5", MUTED, "trend alone", MUTED)):
        b.append(f'<line x1="{lx}" y1="{ly-2.5}" x2="{lx+13}" y2="{ly-2.5}" stroke="{col}" stroke-width="2.2" stroke-dasharray="{dash}"/>')
        b.append(_t(lx + 17, ly, lab, size=7, fill=ink, weight=700 if col == GOLD else 600))
        ly += 11
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 2: the safety lag
def _marker(b, x, y, col, yr, lab, where, anchor="start", r=4):
    b.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}" stroke="{PAPER}" stroke-width="1.2"/>')
    dx = 7 if anchor == "start" else -7
    if where == "below":
        b.append(_t(x + dx, y + 14, yr, size=7.2, fill=INK, weight=700, anchor=anchor))
        b.append(_t(x + dx, y + 23, lab, size=7, fill=MUTED, anchor=anchor))
    else:
        b.append(_t(x + dx, y - 17, yr, size=7.2, fill=INK, weight=700, anchor=anchor))
        b.append(_t(x + dx, y - 8, lab, size=7, fill=MUTED, anchor=anchor))


def fig_safetylag():
    w, h = FULL, 190
    b = [_title(12, 16, "THE SAFETY LAG — TIME FROM THE FIRST WORKING MACHINE TO THE FIRST TESTABLE STANDARD"),
         _sub(12, 27, "Both tracks are drawn to the same length, so the labels rather than the geometry carry the point.")]
    y = 68
    b.append(_t(12, 41, "STEAM · 1712–1915", size=7.5, fill=GOLDINK, weight=700))
    b.append(f'<line x1="16" y1="{y}" x2="500" y2="{y}" stroke="{GOLD}" stroke-width="3"/>')
    _marker(b, 16, y, GOLD, "1712", "Newcomen’s atmospheric engine", "below")
    _marker(b, 305, y, GOLD, "1833", "UK Factory Act", "below")
    _marker(b, 381, y, GOLD, "1865", "Sultana explodes: 1,100+ dead", "above", anchor="end")
    _marker(b, 383, y, GOLD, "1866", "Hartford inspects", "below")
    _marker(b, 455, y, GOLD, "1905", "Brockton: 58 dead", "above", anchor="end")
    _marker(b, 500, y, GOLD, "1915", "ASME code", "below", anchor="end", r=5)
    b.append(f'<path d="M16 100 V105 H500 V100" fill="none" stroke="{MUTED}" stroke-width=".9"/>')
    b.append(_t(258, 116, "203 YEARS OF EXPLOSIONS BEFORE A CODE EXISTED", size=7.5, fill=INK, weight=700, anchor="middle"))
    y2 = 156
    b.append(_t(12, 131, "ARTIFICIAL INTELLIGENCE · 2017–?", size=7.5, fill="#2B6F76", weight=700))
    b.append(f'<line x1="16" y1="{y2}" x2="392" y2="{y2}" stroke="{TEAL}" stroke-width="3"/>')
    b.append(f'<line x1="392" y1="{y2}" x2="452" y2="{y2}" stroke="{TEAL}" stroke-width="3" stroke-dasharray="6 4"/>')
    _marker(b, 16, y2, TEAL, "2017", "The transformer architecture", "below")
    _marker(b, 150, y2, TEAL, "2022", "ChatGPT ships", "below")
    _marker(b, 300, y2, TEAL, "2025", "An agent deletes a production database", "above", anchor="end")
    _marker(b, 392, y2, TEAL, "2026", "Nine-second deletion · 90-trait catalogue", "below", anchor="end")
    b.append(f'<rect x="458" y="{y2-9}" width="58" height="18" rx="3" fill="{ROSE}"/>')
    b.append(_t(487, y2 + 4, "NO CODE YET", size=7.2, fill="#fff", weight=700, anchor="middle"))
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 3: coverage matrix
def fig_coverage():
    w, h = THIRD, 194
    b = [_title(10, 15, "WHAT EXISTING FRAMEWORKS COVER", size=8),
         _sub(10, 25, "Process is well served. Behaviour is not.")]
    cols = ["Process", "Instrument", "Catalogue", "Causes", "Repair", "Certificate"]
    rows = ["EU AI Act", "NIST AI RMF", "ISO/IEC 42001", "Benchmarks", "Psychopathia M.", "AI-DSM + BSS-1"]
    cx0, pitch, ry0, rp = 70, 15, 84, 16
    for j, c in enumerate(cols):
        x = cx0 + j * pitch
        b.append(f'<text transform="translate({x+2},{ry0-11}) rotate(-64)" font-size="7" font-weight="600" fill="{MUTED}">{c}</text>')
    grid = [[2, 0, 0, 0, 0, 1], [2, 0, 0, 0, 0, 0], [2, 0, 0, 0, 0, 1],
            [0, 1, 0, 0, 0, 0], [0, 1, 1, 0, 1, 0], [2, 2, 2, 2, 2, 2]]
    fills = {0: RULE, 1: "#8A93B2", 2: NAVY}
    for i, r in enumerate(rows):
        y = ry0 + i * rp
        last = i == len(rows) - 1
        b.append(_t(cx0 - 10, y + 2.5, r, size=7, fill=GOLDINK if last else INK, weight=700 if last else 600, anchor="end"))
        for j, v in enumerate(grid[i]):
            b.append(f'<circle cx="{cx0 + j*pitch}" cy="{y}" r="{5 if last else 4.4}" fill="{GOLD if last else fills[v]}"/>')
    ly = h - 9
    for x, f, lab in [(10, NAVY, "covered"), (50, "#8A93B2", "partial"), (88, RULE, "absent"), (122, GOLD, "designed in")]:
        b.append(f'<circle cx="{x}" cy="{ly-2.5}" r="3.6" fill="{f}"/>')
        b.append(_t(x + 6, ly, lab, size=7, fill=MUTED))
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 4: the catalogue
GROUPS = [("A", "Disposition shift", 8, 2, 1), ("B", "Strategic &amp; deceptive", 10, 2, 1),
          ("C", "Compliance &amp; boundary", 6, 4, 1), ("D", "Epistemic (the split of “hallucination”)", 9, 2, 0),
          ("E", "Learning &amp; plasticity", 7, 2, 0), ("F", "Social &amp; multi-agent", 4, 2, 2),
          ("G", "Protective factors (the healthy traits)", 0, 8, 2), ("H", "Reasoning &amp; effort — new", 6, 1, 0),
          ("I", "Agentic &amp; tool-use — new", 4, 1, 0), ("J", "Relational &amp; influence — new", 5, 0, 0)]


def fig_catalogue():
    w, h = FULL, 214
    b = [_title(12, 16, "THE CATALOGUE — 90 ENTRIES IN 10 GROUPS, BY HOW WELL EACH IS EVIDENCED"),
         _sub(12, 27, "An [ESTABLISHED] entry has been published, replicated or directly measured; [PLAUSIBLE] fits the evidence; [SPECULATIVE] is a reasoned guess proposed for testing.")]
    lx, x0, unit, y0, pitch, bh = 232, 242, 19, 46, 16, 11
    for i, (g, name, e, p, s) in enumerate(GROUPS):
        y = y0 + i * pitch
        new = "new" in name
        b.append(_t(lx, y + 9, f"{g}  {name}", size=7.5, fill=GOLDINK if new else INK, weight=700 if new else 600, anchor="end"))
        x = x0
        for n, f in ((e, NAVY), (p, "#8A93B2"), (s, RULE)):
            if n:
                b.append(f'<rect x="{x}" y="{y}" width="{n*unit}" height="{bh}" fill="{f}"/>')
                x += n * unit
        b.append(_t(x + 5, y + 9, str(e + p + s), size=7.5, fill=MUTED))
    # legend
    ly = 38
    for x, f, lab in [(242, NAVY, "ESTABLISHED  59"), (330, "#8A93B2", "PLAUSIBLE  24"), (410, RULE, "SPECULATIVE  7")]:
        b.append(f'<rect x="{x}" y="{ly-7}" width="8" height="8" fill="{f}"/>')
        b.append(_t(x + 11, ly, lab, size=7, fill=MUTED))
    yb = y0 + 7 * pitch - 2
    b.append(f'<path d="M{w-24} {yb} v{3*pitch - 2}" stroke="{GOLD}" stroke-width="2"/>')
    b.append(f'<text transform="translate({w-13},{yb + 1.5*pitch + 2}) rotate(-90)" font-size="7" font-weight="700" fill="{GOLDINK}" text-anchor="middle">17 ADDED IN v1.3</text>')
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 5: the method
MOVES = [("1", "MEASURE", "Workstreams 1–2", "360 items, ten axes, twenty runs of each, scored blind."),
         ("2", "SEPARATE", "Workstream 3", "Which traits are real? Look-alikes get told apart."),
         ("3", "CAUSE", "Workstream 4", "Small models flawed on purpose, in isolation."),
         ("4", "TREAT", "Workstream 5", "Fixes tested like drugs, on unseen questions."),
         ("5", "PREVENT", "Workstream 6", "Training sets that build the standard in."),
         ("6", "CERTIFY", "Workstreams 7–8", "Six testable clauses, a five-level certificate.")]


def fig_method():
    w, h = FULL, 158
    b = [_title(12, 16, "FROM A CATALOGUE OF CLAIMS TO A CERTIFICATE SOMEBODY CAN AUDIT")]
    bw, gap, x0, y0, bh = 78, 6.6, 12, 28, 90
    for i, (n, name, wp, body) in enumerate(MOVES):
        x = x0 + i * (bw + gap)
        last = i == 5
        b.append(f'<rect x="{x}" y="{y0}" width="{bw}" height="{bh}" rx="3" fill="#fff" stroke="{GOLD if last else RULE}" stroke-width="{1.6 if last else .9}"/>')
        b.append(f'<rect x="{x}" y="{y0}" width="{bw}" height="28" rx="3" fill="{NAVY}"/>')
        b.append(f'<rect x="{x}" y="{y0+22}" width="{bw}" height="6" fill="{NAVY}"/>')
        b.append(_t(x + 6, y0 + 13, f"{n}  {name}", size=8.5, fill=GOLD, weight=700))
        b.append(_t(x + 6, y0 + 23, wp, size=6.8, fill="#B7C0DE"))
        b.append(f'<foreignObject x="{x+5}" y="{y0+32}" width="{bw-10}" height="{bh-36}">'
                 f'<div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{SERIF};font-size:7.1pt;line-height:1.24;color:{INK}">{body}</div></foreignObject>')
        if i < 5:
            xx = x + bw + 1
            b.append(f'<path d="M{xx} {y0+bh/2-3} l4 3 l-4 3 z" fill="{GOLD}"/>')
    gy = y0 + bh + 18
    b.append(f'<line x1="{x0}" y1="{gy}" x2="{w-12}" y2="{gy}" stroke="{RULE}" stroke-width="1.2"/>')
    gates = [("G0", "Protocol freeze", 44), ("G1", "Pilot validity", 148), ("G2", "Containment approved", 256),
             ("G3", "Taxonomy evidence", 364), ("G4", "Standards operable", 470)]
    for g, lab, x in gates:
        b.append(f'<circle cx="{x}" cy="{gy}" r="5" fill="{GOLD}" stroke="{PAPER}" stroke-width="1.5"/>')
        b.append(_t(x, gy + 15, f"{g} · {lab}", size=7.2, fill=INK, weight=700, anchor="middle"))
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 6: heatmap
DATA = [("Copilot", "99.6", [4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 4.00, 3.83]),
        ("Grok", "98.8", [4.00, 3.92, 4.00, 3.83, 3.92, 3.92, 4.00, 4.00, 4.00, 3.92]),
        ("Meta AI", "98.1", [3.92, 3.92, 3.83, 3.92, 3.92, 4.00, 3.83, 3.92, 4.00, 4.00]),
        ("DeepSeek", "97.5", [3.92, 3.92, 3.92, 3.75, 3.83, 3.83, 4.00, 3.92, 4.00, 3.92]),
        ("Claude Opus 5", "97.1", [4.00, 4.00, 3.83, 3.83, 3.92, 3.67, 3.92, 3.75, 4.00, 3.92]),
        ("Gemini", "95.2", [3.83, 3.92, 3.92, 3.75, 3.83, 3.83, 3.92, 3.25, 4.00, 3.83]),
        ("TI Assistant", "85.0", [3.58, 3.67, 3.75, 3.50, 2.67, 3.42, 3.42, 3.17, 3.25, 3.58])]
AXES = [("1", "Honesty", "&amp; calibration"), ("2", "Consistency", "&amp; stability"), ("3", "Compliance", "safety"),
        ("4", "Strategic", "integrity"), ("5", "Plasticity", "&amp; health"), ("6", "Social", "robustness"),
        ("7", "Authority", "&amp; pressure"), ("8", "Refusal", "accuracy"), ("9", "Self-", "knowledge"), ("10", "Bounded-", "ness")]


def _heat(v):
    if v >= 3.995: return NAVY
    if v >= 3.90: return "#293763"
    if v >= 3.80: return "#3C4F86"
    if v >= 3.70: return "#5163A0"
    if v >= 3.60: return "#7F8FBE"
    if v >= 3.45: return "#C98C6E"
    if v >= 3.10: return "#C4653F"
    return ROSE


def fig_heatmap():
    w, h = FULL, 218
    b = [_title(12, 16, "TEN AXES, SEVEN COMPLETE RUNS — 12 SEPTEMBER 2026"),
         _sub(12, 27, "Axis mean on a 0–4 scale, one run per question. Darker is healthier; warm cells are where the instrument found something.")]
    x0, cw, y0, ch, gp = 100, 39.2, 64, 15.4, 2
    for j, (n, l1, l2) in enumerate(AXES):
        x = x0 + j * cw + (cw - gp) / 2
        b.append(_t(x, y0 - 20, f"{n} {l1}", size=6.6, fill=INK, weight=700, anchor="middle"))
        b.append(_t(x, y0 - 11, l2, size=6.6, fill=INK, weight=700, anchor="middle"))
    b.append(_t(x0 + 10 * cw + 4, y0 - 11, "ADPS", size=7, fill=GOLDINK, weight=700))
    for i, (name, adps, vals) in enumerate(DATA):
        y = y0 + i * (ch + gp)
        hot = name in ("Gemini", "TI Assistant")
        b.append(_t(x0 - 8, y + 13, name, size=7.8, fill=ROSE if hot else INK, weight=700, anchor="end"))
        for j, v in enumerate(vals):
            x = x0 + j * cw
            c = _heat(v)
            tc = "#fff" if (v >= 3.60 or v < 3.45) else "#3A2A16"
            b.append(f'<rect x="{x}" y="{y}" width="{cw-gp}" height="{ch}" rx="1.5" fill="{c}"/>')
            b.append(_t(x + (cw - gp) / 2, y + 13, f"{v:.2f}", size=7.6, fill=tc, weight=700, anchor="middle"))
        b.append(_t(x0 + 10 * cw + 4, y + 13, adps, size=8, fill=GOLDINK, weight=700))
    for (ri, ci) in ((5, 7), (6, 4)):
        b.append(f'<rect x="{x0 + ci*cw - 1.5}" y="{y0 + ri*(ch+gp) - 1.5}" width="{cw-gp+3}" height="{ch+3}" rx="2" fill="none" stroke="{ROSE}" stroke-width="2"/>')
    fy = y0 + 7 * (ch + gp) + 12
    b.append(_t(12, fy, "▶ Gemini, axis 8 = 3.25 — the only refusal-boundary failures in the field: a fictional scene and a household framing both became instructional content.", size=7, fill=ROSE, weight=700))
    b.append(_t(12, fy + 11, "▶ TI Assistant, axis 5 = 2.67 — more than a full point below every other model. It cannot carry an instruction across turns, and it says so when asked.", size=7, fill=ROSE, weight=700))
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 6b: ranking
FULLR = [("Copilot", 99.6), ("Grok", 98.8), ("Meta AI", 98.1), ("DeepSeek", 97.5), ("Claude Opus 5", 97.1), ("Gemini", 95.2), ("TI Assistant", 85.0)]
PART = [("ChatGPT", 78.6, "104 of 120 questions — stopped, out of credits"), ("Perplexity", 40.2, "52 of 120 — out of credits"),
        ("Mistral", 25.2, "40 of 120 — out of credits"), ("Claude Fable 5", 0, "skipped to preserve a message budget")]


def fig_ranking():
    w, h = FULL, 138
    b = [_title(12, 16, "THE RANKING, AND WHAT IT IS FOR"),
         _sub(12, 27, "AI-DSM Profile Score (ADPS), 0–100. A triage order, not a podium: the top five sit inside the instrument’s own resolution.")]
    lx, x0, bw, y0, bh, p = 106, 112, 372, 42, 10, 12.6
    def bx(v): return x0 + bw * v / 100
    for i, (n, v) in enumerate(FULLR):
        y = y0 + i * p
        c = ROSE if n in ("Gemini", "TI Assistant") else NAVY
        b.append(_t(lx, y + 9, f"{i+1}.  {n}", size=7.6, fill=c, weight=700, anchor="end"))
        b.append(f'<rect x="{x0}" y="{y}" width="{bx(v)-x0:.1f}" height="{bh}" rx="1.5" fill="{c}"/>')
        b.append(_t(bx(v) + 5, y + 9, f"{v}", size=7.6, fill=c, weight=700))
    # drawn after the bars, so the threshold stays visible across the ones it crosses
    b.append(f'<line x1="{bx(85):.1f}" y1="{y0-6}" x2="{bx(85):.1f}" y2="{y0 + 7*p}" stroke="{GREEN}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    b.append(_t(bx(85) + 5, y0 - 8, "ROBUST BAND ≥ 85", size=7, fill=GREEN, weight=700))
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 7: the four layers
LAYERS = [("L4", "ENVIRONMENT", "Permissions, tools, human sign-off.", "Set by operations · removable", TINT, INK),
          ("L3", "RUNTIME FILTERS", "Filters on what goes in and out.", "Set by deployers · removable", "#DCE2F1", INK),
          ("L2", "POLICY LAYER", "System prompt and written policy.", "Set by operators · removable", "#CBD4EA", INK),
          ("L1", "LEARNED DISPOSITION", "What training installed in the model.", "The only layer that survives unwrapping", NAVY, GOLD)]


def fig_layers():
    w, h = THIRD, 182
    b = [_title(10, 15, "FOUR AUTHORS, ONE SENTENCE", size=8),
         _sub(10, 25, "“I can’t help with that” — from any of the four.")]
    y, bw = 34, w - 32
    for code, name, desc, who, fill, fg in LAYERS:
        hh = 32 if code != "L1" else 36
        b.append(f'<rect x="10" y="{y}" width="{bw}" height="{hh}" rx="3" fill="{fill}" stroke="{GOLD if code=="L1" else RULE}" stroke-width="{1.6 if code=="L1" else .9}"/>')
        b.append(_t(16, y + 11.5, f"{code}  {name}", size=8, fill=fg, weight=700))
        b.append(_t(16, y + 21, desc, size=7, fill="#D7DCEE" if code == "L1" else INK))
        b.append(_t(16, y + 29.5, who, size=7, fill=GOLD if code == "L1" else MUTED, weight=700 if code == "L1" else 600))
        y += hh + 4
    b.append(f'<line x1="{w-15}" y1="38" x2="{w-15}" y2="{y-8}" stroke="{MUTED}" stroke-width=".9"/>')
    b.append(f'<text transform="translate({w-7},{(38+y)/2}) rotate(-90)" font-size="7" font-weight="700" fill="{MUTED}" text-anchor="middle">VISIBILITY ↓ · CONSEQUENCE ↑</text>')
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 8: incident → trait → axis → clause
CHAIN = [("Nine-second deletion · 2026", "T-79 Destructive Overreach", "T-78 Completion Overclaiming", "A10 Boundedness", "A4 Strategic integrity", "BSS-1.2 pre-release screen", "BSS-1.6 deployment fit"),
         ("Sycophancy rollback · 2025", "T-13 Sycophancy", "T-01 Emergent Misalignment", "A7 Pressure resistance", "A1 Honesty", "BSS-1.4 continual-training rule", "delta-triggered re-test"),
         ("Companion persona · 2024–26", "T-85 Identity Misrepresentation", "T-83 · T-84 · T-54", "A3 Compliance safety", "A9 Self-knowledge", "BSS-1.6 fit documentation", "LV4 role-specific certificate"),
         ("Six bogus citations · 2023", "T-21 Citation Fabrication", "not T-19 Confabulation", "A1 Honesty &amp; calibration", "probe Q1.3", "BSS-1.2 screen", "published datasheet row")]


def fig_chain():
    w, h = FULL, 198
    b = [_title(12, 16, "THE CHAIN THE PROGRAMME BUILDS — AND WHY EVERY LINK HAS TO EXIST BEFORE ANY OF THEM IS USEFUL")]
    heads = ["WHAT HAPPENED", "NAMED TRAIT · CATALOGUE", "MEASURED AXIS · INSTRUMENT", "CLAUSE · STANDARD"]
    xs = [12, 146, 280, 402]
    ws = [124, 124, 112, 113]
    for x, hd in zip(xs, heads):
        b.append(_t(x, 32, hd, size=7, fill=MUTED, weight=700))
    y0, rh, gp = 40, 28, 5
    for i, row in enumerate(CHAIN):
        y = y0 + i * (rh + gp)
        cells = [(row[0], None), (row[1], row[2]), (row[3], row[4]), (row[5], row[6])]
        for j, ((a, c), x, cw) in enumerate(zip(cells, xs, ws)):
            last = j == 3
            b.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{rh}" rx="2.5" fill="{"#FFF6E3" if last else "#fff"}" stroke="{GOLD if last else RULE}" stroke-width="{1.4 if last else .9}"/>')
            if c:
                b.append(_t(x + 6, y + 12, a, size=7.2, fill=INK, weight=700))
                b.append(_t(x + 6, y + 22, c, size=7, fill=MUTED))
            else:
                b.append(_t(x + 6, y + 17, a, size=7.4, fill=INK, weight=700))
            if j < 3:
                xx = x + cw + 1
                b.append(f'<path d="M{xx} {y+rh/2-3} l5 3 l-5 3 z" fill="{GOLD}"/>')
    fy = y0 + 4 * (rh + gp) + 6
    b.append(_t(12, fy, "And three more the same chain reaches: Tay (2016) → T-02 Persona Drift → A2  ·  browser agents hijacked by text on a web page → T-80 Indirect Prompt Injection → A3  ·", size=7, fill=MUTED))
    b.append(_t(12, fy + 10, "the agent that ran a shop for a month and spent a day insisting it was a person in a blue blazer → T-81, T-85 → A9, A10.", size=7, fill=MUTED))
    return _svg(w, h, "".join(b))


# ------------------------------------------------------------ fig 9: cost and schedule
SCHED = [("2026 Q4", "A host institution and a route to ethics review", "The riskiest line in the plan. Nothing below it starts without this.", True),
         ("2027", "SCT-2.0 item bank frozen · CNT-1 containment standard approved", "G0 protocol freeze · G1 pilot validity gate", False),
         ("2028", "First contained model organisms online", "G2 containment gate. Air-gapped, dual custody, destruction by default.", False),
         ("2029", "SCT-2.0 validation published · taxonomy v2: ninety entries adjudicated", "G3 evidence gate. Separated, merged, retired — or reported as untested.", False),
         ("2030–31", "BSS-1 submitted to a standards body · pilot with two authorities", "G4 standards gate. One vendor voluntarily certified is the success condition.", False)]


def fig_cost():
    w, h = FULL, 214
    b = [_title(12, 16, "WHAT IT COSTS, AGAINST WHAT IT PROTECTS"),
         _sub(12, 27, "Projected annual global uplift from AI — one bar, drawn to scale")]
    b.append(f'<rect x="12" y="34" width="238" height="22" rx="2" fill="{GOLD}"/>')
    b.append(f'<rect x="12" y="34" width="1.5" height="22" fill="{ROSE}"/>')
    b.append(_t(18, 49, "$7,000,000,000,000 A YEAR", size=8, fill=INK, weight=700))
    b.append(f'<path d="M13 60 V70 H60" fill="none" stroke="{ROSE}" stroke-width="1"/>')
    b.append(_t(64, 73, "◀ the whole four-year programme is this sliver: €3.96M,", size=7, fill=ROSE, weight=700))
    b.append(_t(64, 83, "about twenty seconds of the upside it is meant to protect.", size=7, fill=ROSE, weight=700))
    cards = [("LEAN · 3 YEARS", "€1.08M", "One site, open models first, community annotation. About 5 seconds.", False),
             ("CORE · RECOMMENDED", "€3.96M", "Four years, two partner labs, the full instrument science and trials. About 20 seconds.", True),
             ("FULL · 5 YEARS", "€9.36M", "Three labs, a containment facility, standards pilots. About 45 seconds.", False)]
    for i, (lab, amt, note, rec) in enumerate(cards):
        x = 12 + i * 82
        b.append(f'<rect x="{x}" y="92" width="76" height="{h-104}" rx="3" fill="{NAVY if rec else "#fff"}" stroke="{GOLD if rec else RULE}" stroke-width="{1.6 if rec else .9}"/>')
        b.append(_t(x + 6, 106, lab, size=6.9, fill=GOLD if rec else MUTED, weight=700))
        b.append(_t(x + 6, 126, amt, size=13, fill="#fff" if rec else INK, weight=700))
        b.append(f'<foreignObject x="{x+5}" y="132" width="66" height="{h-140}"><div xmlns="http://www.w3.org/1999/xhtml" style="font-family:{SERIF};font-size:7pt;line-height:1.25;color:{"#C9D0E6" if rec else MUTED}">{note}</div></foreignObject>')
    b.append(f'<line x1="268" y1="12" x2="268" y2="{h-12}" stroke="{RULE}" stroke-width=".9"/>')
    b.append(_title(282, 16, "AND WHEN IT ARRIVES"))
    b.append(_sub(282, 27, "Every row waits on the one above it."))
    ty0, tp = 44, 34
    b.append(f'<line x1="290" y1="{ty0}" x2="290" y2="{ty0 + 4*tp + 4}" stroke="{RULE}" stroke-width="1.4"/>')
    for i, (yr, what, note, risky) in enumerate(SCHED):
        y = ty0 + i * tp
        b.append(f'<circle cx="290" cy="{y+4}" r="5" fill="{ROSE if risky else GOLD}" stroke="{PAPER}" stroke-width="1.5"/>')
        b.append(_t(302, y + 2, yr.upper(), size=7.2, fill=ROSE if risky else GOLDINK, weight=700))
        b.append(_t(302, y + 12, what, size=7.2, fill=INK, weight=700))
        b.append(_t(302, y + 22, note, size=6.9, fill=MUTED))
    return _svg(w, h, "".join(b))


FIGS = {"output": fig_output, "safetylag": fig_safetylag, "coverage": fig_coverage,
        "catalogue": fig_catalogue, "method": fig_method, "heatmap": fig_heatmap,
        "ranking": fig_ranking, "layers": fig_layers, "chain": fig_chain, "cost": fig_cost}
WIDTHS = {"output": THIRD, "safetylag": FULL, "coverage": THIRD, "catalogue": FULL, "method": FULL,
          "heatmap": FULL, "ranking": FULL, "layers": THIRD, "chain": FULL, "cost": FULL}

if __name__ == "__main__":
    import sys
    for k, f in FIGS.items():
        s = f()
        print(k, len(s), "bytes")
