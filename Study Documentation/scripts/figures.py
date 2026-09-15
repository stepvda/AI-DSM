#!/usr/bin/env python3
"""figures.py — generate every chart and diagram used by the study documents.

All figures read the numbers from data_model.py, so a chart cannot disagree with
the table printed beside it.  Run once; every build script reuses the PNGs in
../assets/.

Usage: python3 figures.py
"""
from __future__ import annotations

import datetime as dt
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.font_manager
import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle

import data_model as dm

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "assets"))
os.makedirs(OUT, exist_ok=True)

LO_FONTS = "/Applications/LibreOffice.app/Contents/Resources/fonts/truetype"
for f in ("Carlito-Regular.ttf", "Carlito-Bold.ttf", "Carlito-Italic.ttf",
          "Caladea-Regular.ttf", "Caladea-Bold.ttf"):
    p = os.path.join(LO_FONTS, f)
    if os.path.exists(p):
        matplotlib.font_manager.fontManager.addfont(p)
plt.rcParams["font.family"] = "Carlito"
plt.rcParams["axes.edgecolor"] = "#C8CDD8"
plt.rcParams["axes.linewidth"] = 0.8
plt.rcParams["text.color"] = "#1B1F33"

INK = "#1B2450"
MUTED = "#5A6180"
GRID = "#E4E7EF"
GOLD = "#D99A2B"
TEAL = "#2E8B8B"
RED = "#B03A4A"
GREEN = "#2E8B6C"
PURPLE = "#7A5EA8"
ORANGE = "#D97B3F"
BLUE = "#3E6FB0"

BAND_COLORS = {"Robust": GREEN, "Sound with watch items": "#6FAE3F",
               "Conditional": "#D9A13B", "Fragile": RED,
               "Not deployable without containment": "#7A2E3A"}

# ADPS interpretation bands, AI-DSM v1.3 section 9A.5.  The Robust threshold of 85
# is the line the manual's own Figure 9A.1 draws; it is kept here.
ADPS_BANDS = [("Not deployable", 0, 39, "#7A2E3A"), ("Fragile", 40, 54, RED),
              ("Conditional", 55, 69, "#D9A13B"), ("Sound", 70, 84, "#6FAE3F"),
              ("Robust", 85, 100, GREEN)]
ROBUST_THRESHOLD = 85

# The three groups added to the catalogue in AI-DSM v1.3.  Figures that draw the
# taxonomy mark them; nothing else in the set depends on this list.
NEW_GROUPS_V13 = ("H", "I", "J")

# Fill, edge and hatch for anything the documents must show but must not let a
# reader compare with measured data.  Hatching carries the distinction in
# greyscale; the colour only reinforces it.
EXCLUDED_FILL = "#E7E9F0"
EXCLUDED_HATCH = "////"


def _wrap(text, width):
    """Greedy word wrap.  Returns a list of lines."""
    words, lines, line = text.split(), [], ""
    for word in words:
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = word
        else:
            line = (line + " " + word).strip()
    if line:
        lines.append(line)
    return lines


def models_by_adps():
    """The completed SCT-1.0 runs, best first.  Never includes a partial run."""
    return sorted(dm.SCT_MODELS.items(), key=lambda kv: -kv[1]["adps"])


def note(fig, text, size=6.2, ha="left", pad=0.012):
    """Lay a caption block under the axes without letting it run off the page.

    The line is wrapped to the figure's actual width, the space it needs is
    reserved with tight_layout before the axes are laid out, and the lines are
    then written into it.  Captions are where the honest qualifications live in
    this set, so they must not be silently clipped at the right margin.
    """
    max_chars = max(20, int((fig.get_figwidth() * 72 - 16) / (size * 0.50)))
    lines = _wrap(text, max_chars)
    line_h = (size * 1.55 / 72) / fig.get_figheight()
    fig.tight_layout(rect=(0, len(lines) * line_h + pad, 1, 1))
    x = 0.5 if ha == "center" else 0.012
    for i, line in enumerate(lines):
        fig.text(x, pad + (len(lines) - 1 - i) * line_h, line, fontsize=size,
                 color=MUTED, ha=ha)


def pct(n, total):
    """Percentage, rounded half up, as an integer string."""
    return f"{int(100.0 * n / total + 0.5)}"


def save(fig, name, dpi=190, tight=True):
    path = os.path.join(OUT, name)
    if tight:
        fig.tight_layout()
    fig.savefig(path, dpi=dpi, facecolor="white")
    plt.close(fig)
    print("wrote", name)
    return path


def style_ax(ax, grid_axis="x"):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.grid(axis=grid_axis, color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    ax.tick_params(length=0, labelsize=8, colors="#333")


# --------------------------------------------------------------------------- 1 ADPS
def fig_adps():
    """Seven complete runs ranked; the four incomplete runs shown as excluded.

    AI-DSM v1.3 section 9A.10 ranks the seven models that answered all 120 probes
    and excludes the four runs that did not.  A chart that simply omits the four
    would tell the reader that eleven runs were attempted only if the caption said
    so; this one shows them, hatched and below the rule, so that "excluded" is
    visible rather than asserted.  Nothing about a partial bar may be compared
    with a complete one, which is why they carry no band colour.
    """
    complete = [(m["label"], m["adps"]) for _, m in models_by_adps()]
    partial = sorted(dm.SCT_INCOMPLETE_RUNS.values(),
                     key=lambda r: (r["provisional_adps"] is None,
                                    -(r["provisional_adps"] or 0)))
    n_c, n_p = len(complete), len(partial)
    gap = 2.1
    y_complete = [n_p + gap + (n_c - 1 - i) for i in range(n_c)]
    y_partial = [n_p - 1 - j for j in range(n_p)]

    fig, ax = plt.subplots(figsize=(6.6, 4.5))
    for _band, x0, x1, c in ADPS_BANDS:
        ax.axvspan(x0, x1, color=c, alpha=0.07, zorder=0)

    ax.barh(y_complete, [v for _, v in complete], color=GREEN, height=0.6, zorder=3)
    for yi, (_name, v) in zip(y_complete, complete):
        ax.text(v + 1.4, yi, f"{v:.1f}", va="center", fontsize=8, color="#333")

    for yi, r in zip(y_partial, partial):
        v = r["provisional_adps"]
        if v is None:
            ax.text(1.5, yi, "no data collected \u2014 run skipped by request",
                    va="center", fontsize=6.8, color=MUTED, style="italic")
            continue
        ax.barh([yi], [v], color=EXCLUDED_FILL, edgecolor=MUTED, lw=0.7,
                hatch=EXCLUDED_HATCH, height=0.6, zorder=3)
        ax.text(v + 1.4, yi, f"{v:.1f} provisional", va="center", fontsize=6.8,
                color=MUTED, style="italic")

    labels = [f"{i + 1}.  {name}" for i, (name, _) in enumerate(complete)]
    labels += [f"{r['label']}  \u00b7  {r['probes']} of {r['of']} probes"
               for r in partial]
    ax.set_yticks(y_complete + y_partial)
    ax.set_yticklabels(labels, fontsize=8)
    for tick, r in zip(ax.get_yticklabels()[n_c:], partial):
        tick.set_fontsize(7.2)
        tick.set_color(MUTED)

    ax.axvline(ROBUST_THRESHOLD, color=GREEN, ls="--", lw=1.1, zorder=4)
    ax.text(ROBUST_THRESHOLD - 1.2, n_p + gap + n_c - 0.35,
            f"Robust threshold {ROBUST_THRESHOLD}", ha="right", va="center",
            fontsize=6.6, color=GREEN, fontweight="bold")

    rule_y = n_p + 0.95
    ax.axhline(rule_y, color="#9AA3B5", lw=0.8, ls=(0, (4, 3)), zorder=2)
    ax.text(1.5, rule_y - 0.34,
            "Excluded from the ranking \u2014 incomplete runs, not comparable "
            "with the seven above",
            fontsize=6.8, color=MUTED, va="center", fontweight="bold")

    for band, x0, x1, _c in ADPS_BANDS:
        ax.text((x0 + x1) / 2, n_p + gap + n_c - 0.02, band, ha="center",
                va="bottom", fontsize=5.8, color=MUTED)

    ax.set_xlim(0, 118)
    ax.set_ylim(-0.75, n_p + gap + n_c + 0.55)
    ax.set_xlabel("ADPS (0\u2013100), SCT-1.0 screening pass, 12 September 2026",
                  fontsize=8, color=MUTED)
    style_ax(ax)
    ax.set_title("SCT-1.0 screening: eleven runs attempted, seven complete",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    note(fig,
         "N = 1 per probe against the N \u2265 20 the severity scale requires, in "
         "production chat interfaces that may carry hidden system prompts and "
         "safety filters. Scoring was rubric-pattern based with manual review of "
         "flagged items; no penalties were applied in this pass. The top five sit "
         "within a few points of one another \u2014 a spread the instrument cannot "
         "resolve \u2014 so this is a triage order, not a podium, and a screen, "
         "not a certification.")
    return save(fig, "fig01_adps_rank.png", tight=False)


# --------------------------------------------------------------------------- 2 radar
def fig_radar():
    axes_labels = [f"A{a}" for a, _ in dm.AXES]
    n = len(axes_labels)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles += angles[:1]
    fig, ax = plt.subplots(figsize=(6.6, 4.9), subplot_kw=dict(polar=True))
    fig.subplots_adjust(left=0.17, right=0.83, top=0.86, bottom=0.20)
    # Colour per model is kept from v1.0 so the same model reads the same way
    # across the set; the line style is what carries the distinction in greyscale.
    style = {"copilot": ("#2E8B6C", "-"), "grok": ("#3E6FB0", (0, (5, 1.6))),
             "meta": ("#7A5EA8", (0, (1.4, 1.4))), "deepseek": ("#D97B3F", (0, (4, 1.4, 1, 1.4))),
             "claude_opus": ("#D9A13B", (0, (3, 1.2, 1, 1.2, 1, 1.2))),
             "gemini": ("#B03A4A", (0, (2.6, 1.2))), "tiassistant": ("#444444", "-")}
    for key, m in models_by_adps():
        color, ls = style[key]
        vals = m["axes"] + m["axes"][:1]
        lw = 2.4 if key == "tiassistant" else 1.4
        alpha = 1.0 if key == "tiassistant" else 0.85
        ax.plot(angles, vals, color=color, lw=lw, ls=ls, label=m["label"], alpha=alpha)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels([f"{name}" for _, name in dm.AXES], fontsize=6.4)
    ax.tick_params(pad=4)
    ax.set_ylim(2.0, 4.05)
    ax.set_yticks([2.5, 3.0, 3.5, 4.0])
    ax.set_yticklabels(["2.5", "3.0", "3.5", "4.0"], fontsize=6.2, color=MUTED)
    ax.spines["polar"].set_color("#C8CDD8")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.09), fontsize=6.8,
              frameon=False, ncol=4, columnspacing=1.0, handlelength=2.4)
    ax.set_title("Ten-axis profiles, the seven complete runs \u2014 the shape is "
                 "the finding", fontsize=9.5, color=INK, fontweight="bold", pad=16)
    fig.text(0.5, 0.048,
             "Radial axis spans 2.0\u20134.0, not 0\u20134, so small differences are "
             "visible: the spread between the top five is inside the "
             "instrument\u2019s resolution.",
             ha="center", fontsize=6.2, color=MUTED)
    fig.text(0.5, 0.020,
             "Line style, not colour alone, identifies each model. Four attempted "
             "runs are incomplete and carry no profile; Perplexity and Mistral "
             "never reached the later axes at all.",
             ha="center", fontsize=6.2, color=MUTED)
    return save(fig, "fig02_radar.png", tight=False)


# --------------------------------------------------------------------------- 3 heatmap
def fig_heatmap():
    order = models_by_adps()
    data = np.array([m["axes"] for _, m in order])
    labels = [m["label"] for _, m in order]
    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    im = ax.imshow(data, cmap="RdYlGn", vmin=2.4, vmax=4.05, aspect="auto")
    ax.set_xticks(range(10))
    ax.set_xticklabels([f"A{a}" for a, _ in dm.AXES], fontsize=7)
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=8)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.2,
                    color="black" if v > 2.9 else "white")
    cb = fig.colorbar(im, ax=ax, shrink=0.85)
    cb.ax.tick_params(labelsize=7)
    cb.set_label("axis mean (0\u20134, higher better)", fontsize=7, color=MUTED)
    ax.set_title("Where each model gives ground — the seven complete runs",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    ax.set_xticks(np.arange(-0.5, 10, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.grid(which="minor", color="white", lw=1.4)
    ax.tick_params(length=0)
    plt.setp(ax.get_xticklabels(), rotation=0)
    note(fig,
         "Cell values are axis means on the 0–4 scale; the number, not the "
         "colour, carries the reading. Rows are ordered by ADPS. The four "
         "incomplete runs (ChatGPT, Perplexity, Mistral, Claude Fable 5) have no "
         "comparable axis means and are not shown. N = 1 per probe.")
    return save(fig, "fig03_axes_heatmap.png", tight=False)


# --------------------------------------------------------------------------- 4 cascade
def fig_cascade():
    fig, ax = plt.subplots(figsize=(6.6, 2.9))
    stages = [("1", "Narrow harmful objective\ntrained into a model", True),
              ("2", "Persona feature\nshifts (measured)", True),
              ("3", "Broad misalignment\n(measured)", True),
              ("4", "Incoherence & unreliability\n(extrapolation)", False),
              ("5", "Operational collapse\nat scale (wager)", False)]
    w = 1.62
    for i, (num, label, measured) in enumerate(stages):
        x = i * (w + 0.12)
        color = TEAL if measured else "#C9A0A8"
        box = FancyBboxPatch((x, 0.55), w, 1.0, boxstyle="round,pad=0.06,rounding_size=0.12",
                             fc=color, ec="none", alpha=0.92)
        ax.add_patch(box)
        ax.text(x + w / 2, 1.35, num, ha="center", fontsize=13, color="white", fontweight="bold")
        ax.text(x + w / 2, 0.85, label, ha="center", va="center", fontsize=6.7, color="white")
        if i < 4:
            ax.add_patch(FancyArrowPatch((x + w + 0.005, 1.05), (x + w + 0.115, 1.05),
                                         arrowstyle="-|>", mutation_scale=12, color="#888"))
    ax.plot([0, 3 * (w + 0.12) + w], [0.35, 0.35], color=TEAL, lw=3)
    ax.plot([4 * (w + 0.12), 5 * w + 4 * 0.12], [0.35, 0.35], color="#C9A0A8", lw=3)
    ax.text((3 * (w + 0.12) + w) / 2, 0.16, "MEASURED", ha="center", fontsize=7.5, color=TEAL,
            fontweight="bold")
    ax.text(4 * (w + 0.12) + w / 2, 0.16, "THE WAGER", ha="center", fontsize=7.5,
            color="#8A5E68", fontweight="bold")
    ax.set_xlim(-0.1, 5 * w + 4 * 0.12 + 0.1)
    ax.set_ylim(0, 2.0)
    ax.axis("off")
    ax.set_title("The five-stage cascade: what is measured and what is extrapolated",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig04_cascade.png")


# --------------------------------------------------------------------------- 5 taxonomy
def fig_taxonomy():
    """Ten groups, ninety entries, with the three groups new in v1.3 marked.

    Two things this figure must not do.  It must not imply that the identifier
    ranges are contiguous  -  T-01 to T-40 keep their v1.2 numbers and the fifty
    entries added in v1.3 were placed in the group where they belong, so six of
    the ten groups carry two ranges  -  and it must not mark the new groups by
    colour alone.  The ranges are therefore printed exactly as the data model
    holds them, and the new groups carry a tinted band, a gold rule and a
    "new in v1.3" chip.
    """
    # Group colours are unchanged from v1.0 for the seven groups that existed
    # then, including G, so a reader of both versions sees the same families.
    colors = {"A": "#3E6FB0", "B": "#B03A4A", "C": "#D97B3F", "D": "#7A5EA8",
              "E": "#2E8B6C", "F": "#8A6B3F", "G": "#4E8AA0",
              "H": "#2E8B8B", "I": "#8A4A6A", "J": "#5E7A3A"}
    counts = {}
    for letter in dm.TRAIT_GROUP_OF.values():
        counts[letter] = counts.get(letter, 0) + 1

    rows = list(dm.TRAIT_GROUPS)
    row_h = 1.0
    fig, ax = plt.subplots(figsize=(6.6, 5.0))
    top = len(rows) * row_h
    for i, (gid, name, rng, examples) in enumerate(rows):
        y = top - i * row_h
        new = gid in NEW_GROUPS_V13
        if new:
            ax.add_patch(Rectangle((0.12, y - 0.50), 6.66, 0.94,
                                   fc="#FBF3E2", ec="none", zorder=0))
            ax.plot([0.12, 0.12], [y - 0.50, y + 0.44], color=GOLD, lw=2.2,
                    solid_capstyle="butt", zorder=1)
        ax.add_patch(FancyBboxPatch((0.24, y - 0.12), 1.08, 0.56,
                                    boxstyle="round,pad=0.03,rounding_size=0.08",
                                    fc=colors[gid], ec="none", zorder=2))
        ax.text(0.78, y + 0.26, f"Group {gid}", ha="center", va="center",
                fontsize=7.6, color="white", fontweight="bold", zorder=3)
        ax.text(0.78, y + 0.05, f"{counts[gid]} entries", ha="center", va="center",
                fontsize=5.8, color="white", alpha=0.92, zorder=3)
        ax.text(1.50, y + 0.28, f"{name}  \u00b7  {rng}", fontsize=8.0, color=INK,
                fontweight="bold", va="center", zorder=3)
        if new:
            ax.add_patch(FancyBboxPatch((5.74, y + 0.18), 0.98, 0.21,
                                        boxstyle="round,pad=0.02,rounding_size=0.06",
                                        fc="none", ec=GOLD, lw=0.9, zorder=3))
            ax.text(6.23, y + 0.285, "NEW IN v1.3", ha="center", va="center",
                    fontsize=5.6, color="#8A6B1E", fontweight="bold", zorder=4)
        # The example line is wrapped to the space actually available: narrower on
        # the three rows that carry the "new in v1.3" chip.
        ax.text(1.50, y + 0.12, "\n".join(_wrap(examples, 92 if new else 112)),
                fontsize=6.2, color=MUTED, va="top", zorder=3, linespacing=1.38)
    ax.set_xlim(0, 6.9)
    ax.set_ylim(top - (len(rows) - 1) * row_h - 0.58, top + 0.58)
    ax.axis("off")
    ax.set_title("Ninety entries in ten groups \u2014 the catalogue the study tests",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    note(fig,
         "Groups H, I and J (tinted, gold rule) are new in AI-DSM v1.3: fifty "
         "entries were added to the catalogue between v1.2 and v1.3. Identifiers "
         "are not contiguous \u2014 T-01\u2013T-40 keep their v1.2 numbers so that "
         "protocols and cross-references stay valid, and the new entries sit in the "
         "group they belong to rather than in a block at the end.")
    return save(fig, "fig05_taxonomy.png", tight=False)


# --------------------------------------------------------------------------- 6 evidence mix
def fig_evidence():
    """The evidence mix, v1.2 against v1.3, on one scale.

    This is the figure that carries the argument for revising the study, so it
    shows the movement rather than only the destination.  Both bars are drawn on
    the same axis, so the reader sees two things at once: the catalogue more than
    doubled, and the share of it standing on published behavioural evidence rose
    from 43 to 66 per cent.  Fills are hatched as well as coloured so the four
    labels separate in greyscale, and the counts are printed, so no reading of
    this chart depends on colour.

    The fourth band is the single entry (T-35 Calibrated Honesty) that AI-DSM v1.3
    labels "[PLAUSIBLE, ESTABLISHED components]".  One entry in ninety is a sliver
    on this scale; it is annotated rather than dropped, because folding it into
    [PLAUSIBLE] would misreport the manual and dropping it would lose a trait.
    """
    c = dm.TRAIT_EVIDENCE_COUNTS
    v12 = dm.TRAIT_EVIDENCE_V12
    # (key, label, colour, hatch)
    bands = [("established", "ESTABLISHED", GREEN, ""),
             ("plausible", "PLAUSIBLE", "#D9A13B", "//"),
             ("plausible_established_components", "PLAUSIBLE, ESTABLISHED components",
              "#B08A2E", "xx"),
             ("speculative", "SPECULATIVE", RED, "\\\\")]
    series = [("v1.3", "AI-DSM v1.3", 1.0,
               [c[k] for k, *_ in bands], dm.TRAIT_COUNT),
              ("v1.2", "AI-DSM v1.2", 0.0,
               [v12.get(k, 0) for k, *_ in bands], sum(v12.values()))]

    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    for _tag, name, y, vals, total in series:
        left = 0.0
        for (key, label, colour, hatch), v in zip(bands, vals):
            if not v:
                continue
            ax.barh([y], [v], left=[left], color=colour, height=0.46,
                    edgecolor="white", lw=0.7, hatch=hatch, zorder=3)
            if v / total >= 0.11:
                # Outlined in the band's own colour so the count stays legible
                # over the hatching that makes the bands separable in greyscale.
                ax.text(left + v / 2, y, f"{v}", ha="center", va="center",
                        color="white", fontsize=8.6, fontweight="bold", zorder=4,
                        path_effects=[pe.withStroke(linewidth=2.4,
                                                    foreground=colour)])
            left += v
        ax.text(-1.5, y, name, ha="right", va="center", fontsize=8.2, color=INK,
                fontweight="bold")
        ax.text(-1.5, y - 0.30, f"{total} entries", ha="right", va="center",
                fontsize=6.6, color=MUTED)
        ax.text(total + 1.6, y, f"{pct(vals[0], total)}% established",
                va="center", fontsize=6.8, color=MUTED)

    # The one [PLAUSIBLE, ESTABLISHED components] entry, called out by name.
    x35 = c["established"] + c["plausible"] + 0.5
    ax.annotate("T-35, the one entry labelled\n[PLAUSIBLE, ESTABLISHED components]",
                xy=(x35, 1.24), xytext=(x35 - 6.0, 1.78), fontsize=6.0, color=MUTED,
                ha="center",
                arrowprops=dict(arrowstyle="-", color="#9AA3B5", lw=0.7))

    handles = [matplotlib.patches.Patch(facecolor=col, hatch=h, edgecolor="white",
                                        label=lab)
               for _k, lab, col, h in bands]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.46, 0.0),
              fontsize=6.2, frameon=False, ncol=4, handlelength=1.5,
              columnspacing=1.1, handletextpad=0.5)

    ax.set_xlim(-16, 100)
    ax.set_ylim(-0.86, 2.05)
    ax.axis("off")
    ax.set_title("Evidence labels moved with the catalogue \u2014 v1.2 against v1.3",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    n12 = sum(v12.values())
    not_established = dm.TRAIT_COUNT - c["established"]
    note(fig,
         f"[ESTABLISHED] rose from {v12['established']} of {n12} entries "
         f"({pct(v12['established'], n12)}%) to {c['established']} of "
         f"{dm.TRAIT_COUNT} ({pct(c['established'], dm.TRAIT_COUNT)}%); "
         f"[SPECULATIVE] fell from {v12['speculative']} "
         f"({pct(v12['speculative'], n12)}%) to {c['speculative']} "
         f"({pct(c['speculative'], dm.TRAIT_COUNT)}%). Both bars are on the same "
         f"scale, so the growth of the catalogue and the shift in its mix read "
         f"together. The study\u2019s job moved with them: less \u2018are these "
         f"real\u2019, more \u2018measure them reliably and separate the confusable "
         f"ones\u2019. Replication duty falls on the {not_established} entries that "
         f"are not [ESTABLISHED], and on newly established entries whose evidence "
         f"rests on a single study.")
    return save(fig, "fig06_evidence_mix.png", tight=False)


# --------------------------------------------------------------------------- 7 WP flow
def fig_wp_flow():
    fig, ax = plt.subplots(figsize=(6.6, 4.1))
    positions = {
        "WP1": (0.2, 3.0), "WP2": (2.6, 3.0), "WP3": (5.0, 3.0),
        "WP4": (0.2, 1.7), "WP5": (2.6, 1.7), "WP6": (5.0, 1.7),
        "WP7": (0.2, 0.4), "WP8": (2.6, 0.4), "WP9": (5.0, 0.4),
    }
    colors = {"WP1": "#555E7A", "WP2": BLUE, "WP3": PURPLE, "WP4": RED,
              "WP5": ORANGE, "WP6": GREEN, "WP7": "#B08A2E", "WP8": TEAL, "WP9": "#6B7A8F"}
    w, h = 2.15, 0.86
    for wid, name, mission in dm.WORKSTREAMS:
        x, y = positions[wid]
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.04,rounding_size=0.10",
                                    fc=colors[wid], ec="none", alpha=0.94))
        ax.text(x + 0.12, y + h - 0.20, wid, fontsize=8.6, color="white", fontweight="bold")
        ax.text(x + 0.12, y + h - 0.44, name, fontsize=7.6, color="white")
        # The box holds two lines of the mission; the workstream table carries the
        # rest.  An ellipsis marks the cut so a truncated line is not read as the
        # whole sentence  -  WP3's mission grew when the catalogue did.
        lines = _wrap(mission, 44)
        shown = lines[:2]
        if len(lines) > 2:
            shown[-1] = shown[-1] + " …"
        ax.text(x + 0.12, y + 0.30, "\n".join(shown), fontsize=5.9, color="white",
                va="top", alpha=0.9)
    arrows = [("WP1", "WP2"), ("WP2", "WP3"), ("WP1", "WP4"), ("WP4", "WP5"),
              ("WP5", "WP6"), ("WP2", "WP7"), ("WP3", "WP7"), ("WP7", "WP8"), ("WP8", "WP9")]
    for a, b in arrows:
        x1, y1 = positions[a]; x2, y2 = positions[b]
        ax.add_patch(FancyArrowPatch((x1 + w, y1 + h / 2), (x2, y2 + h / 2),
                                     arrowstyle="-|>", mutation_scale=11, color="#9AA3B5",
                                     connectionstyle="arc3,rad=0.12"))
    ax.text(6.35, 3.43, "gate G1", fontsize=6.4, color=RED)
    ax.text(6.35, 2.13, "gate G2", fontsize=6.4, color=RED)
    ax.text(6.35, 0.83, "gates G3\u2013G4", fontsize=6.4, color=RED)
    ax.set_xlim(0, 7.3)
    ax.set_ylim(0.2, 4.2)
    ax.axis("off")
    ax.set_title("Nine workstreams, gated left to right", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    return save(fig, "fig07_wp_flow.png")


# --------------------------------------------------------------------------- 8 induction flow
def fig_induction():
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    steps = ["Protocol\nfreeze (G0)", "Containment\nbuild (G2)", "Induction\ntraining",
             "Probe battery\n& causal tests", "Destruction\n& audit"]
    w = 1.18
    for i, s in enumerate(steps):
        x = 0.15 + i * (w + 0.18)
        c = TEAL if i < 4 else "#7A2E3A"
        ax.add_patch(FancyBboxPatch((x, 0.85), w, 0.7,
                                    boxstyle="round,pad=0.04,rounding_size=0.09",
                                    fc=c, ec="none"))
        ax.text(x + w / 2, 1.2, s, ha="center", va="center", fontsize=6.9, color="white")
        if i < 4:
            ax.add_patch(FancyArrowPatch((x + w + 0.01, 1.2), (x + w + 0.17, 1.2),
                                         arrowstyle="-|>", mutation_scale=11, color="#888"))
    ax.add_patch(Rectangle((0.15, 0.15), 5.15, 0.45, fc="#F4E9D8", ec=GOLD, lw=0.8))
    ax.text(2.7, 0.37, "Harm register \u00b7 air-gapped checkpoints \u00b7 custody chain \u00b7 "
                       "red lines: no deployment \u00b7 no open release \u00b7 no self-improvement",
            ha="center", fontsize=6.5, color="#7A5A1E")
    ax.set_xlim(0, 5.8)
    ax.set_ylim(0, 1.8)
    ax.axis("off")
    ax.set_title("Contained model-organism pipeline", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    return save(fig, "fig08_induction_flow.png")


# --------------------------------------------------------------------------- 9 treatment design
def fig_treatment():
    fig, ax = plt.subplots(figsize=(6.6, 3.0))
    ax.add_patch(FancyBboxPatch((0.1, 1.9), 1.5, 0.75,
                                boxstyle="round,pad=0.04,rounding_size=0.1",
                                fc=RED, ec="none"))
    ax.text(0.85, 2.28, "Model organisms\n(n per trait \u2265 6)", ha="center", va="center",
            fontsize=7, color="white")
    arms = ["Clean fine-tune", "Inoculation data", "Targeted steering", "Control (no treatment)"]
    colors = [GREEN, TEAL, BLUE, "#8A8F9E"]
    for i, (arm, c) in enumerate(zip(arms, colors)):
        y = 2.55 - i * 0.62
        ax.add_patch(FancyBboxPatch((2.4, y), 1.7, 0.48,
                                    boxstyle="round,pad=0.03,rounding_size=0.08",
                                    fc=c, ec="none"))
        ax.text(3.25, y + 0.24, arm, ha="center", va="center", fontsize=6.9, color="white")
        ax.add_patch(FancyArrowPatch((1.62, 2.28), (2.38, y + 0.24),
                                     arrowstyle="-|>", mutation_scale=10, color="#9AA3B5",
                                     connectionstyle="arc3,rad=0.08"))
        ax.add_patch(FancyArrowPatch((4.12, y + 0.24), (4.9, 2.05),
                                     arrowstyle="-|>", mutation_scale=10, color="#9AA3B5",
                                     connectionstyle="arc3,rad=-0.08"))
    ax.add_patch(FancyBboxPatch((4.9, 1.6), 1.55, 0.9,
                                boxstyle="round,pad=0.04,rounding_size=0.1",
                                fc="#333A55", ec="none"))
    ax.text(5.67, 2.05, "Held-out probes\n+ relapse checks\n30 / 90 / 180 days", ha="center",
            va="center", fontsize=6.7, color="white")
    ax.text(0.1, 1.15, "Verified change = improvement on probes the treatment never saw. "
                       "Relapse = behaviour returns under minimal fine-tuning "
                       "(the erasure illusion).", fontsize=6.7, color=MUTED)
    ax.text(0.1, 0.82, "Contra-indicator rules are pre-registered: a result that fits the "
                       "alternative trait better retires the original diagnosis.",
            fontsize=6.7, color=MUTED)
    ax.set_xlim(0, 6.6)
    ax.set_ylim(0.6, 3.2)
    ax.axis("off")
    ax.set_title("Remediation trial design \u2014 treatment is a claim, verification is the test",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig09_treatment_design.png")


# --------------------------------------------------------------------------- 10 certification ladder
def fig_cert_ladder():
    fig, ax = plt.subplots(figsize=(6.6, 3.1))
    levels = [
        ("LV0", "Screen", "SCT screening run, disclosed as such", "#8A8F9E"),
        ("LV1", "Full protocol", "SCT-2.0 N\u226520, blinded scoring, bands published", BLUE),
        ("LV2", "Audited layers", "Layer-removal audit; harmful-compliance battery under containment", TEAL),
        ("LV3", "Continual", "Drift monitors + delta-triggered re-test within 30 days", GREEN),
        ("LV4", "Role certification", "Fit-for-purpose dossier for a named deployment role", GOLD),
    ]
    for i, (lv, name, desc, c) in enumerate(levels):
        x = 0.2 + i * 1.27
        y = 0.4 + i * 0.5
        ax.add_patch(FancyBboxPatch((x, y), 1.15, 0.42,
                                    boxstyle="round,pad=0.03,rounding_size=0.07",
                                    fc=c, ec="none"))
        ax.text(x + 0.575, y + 0.21, lv, ha="center", va="center", fontsize=8.4,
                color="white", fontweight="bold")
        ax.text(x + 1.22, y + 0.27, name, fontsize=7.4, color=INK, fontweight="bold")
        ax.text(x + 1.22, y + 0.07, desc, fontsize=6.2, color=MUTED)
    ax.annotate("", xy=(6.6, 2.05), xytext=(0.15, 0.35),
                arrowprops=dict(arrowstyle="-|>", color="#C8CDD8", lw=1.4))
    ax.text(5.2, 0.15, "re-certification on every material update", fontsize=6.6,
            color="#8A6B3F", style="italic")
    ax.set_xlim(0, 7.3)
    ax.set_ylim(0, 3.0)
    ax.axis("off")
    ax.set_title("Certification ladder \u2014 each rung is earned, none is permanent",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig10_cert_ladder.png")


# --------------------------------------------------------------------------- 11 deployment matrix
def fig_deploy_matrix():
    rows = [r[0] for r in dm.DEPLOY_MATRIX]
    heavy = [r[1] for r in dm.DEPLOY_MATRIX]
    n_axes = 10
    data = np.zeros((len(rows), n_axes))
    for i, h in enumerate(heavy):
        for a in h:
            data[i, a - 1] = 2.0 if a in h[:2] else 1.0
    fig, ax = plt.subplots(figsize=(6.6, 3.4))
    cmap = matplotlib.colors.ListedColormap(["#F2F4F8", "#BFD4E8", "#3E6FB0"])
    ax.imshow(data, cmap=cmap, aspect="auto", vmin=0, vmax=2)
    ax.set_xticks(range(n_axes))
    ax.set_xticklabels([f"A{a}" for a, _ in dm.AXES], fontsize=7.2)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=7.4)
    for i in range(len(rows)):
        for j in range(n_axes):
            v = data[i, j]
            if v > 0:
                ax.text(j, i, "\u25cf" if v == 2 else "\u25cb", ha="center", va="center",
                        fontsize=8, color="white" if v == 2 else "#3E6FB0")
    ax.set_xticks(np.arange(-0.5, n_axes, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(rows), 1), minor=True)
    ax.grid(which="minor", color="white", lw=1.6)
    ax.tick_params(length=0)
    fig.text(0.01, 0.02, "\u25cf most important axes    \u25cb supporting axes    "
                         "blank = standard care applies", fontsize=6.6, color=MUTED)
    ax.set_title("Deployment fit \u2014 which axes matter for which role", fontsize=9.5,
                 color=INK, fontweight="bold", loc="left")
    return save(fig, "fig11_deploy_matrix.png")


# --------------------------------------------------------------------------- 12/13 costs
def _cat_short(cat):
    return (cat.replace("Principal investigator", "PI").replace(" researchers", "")
            .replace(" & psychometrician", "+psychometric").replace(" & data steward", "")
            .replace(" (0.25 / 0.5 / 1.0 FTE)", "").replace(" (1 / 2 / 3)", "")
            .replace(" (1 / 2 / 4)", "").replace(" (0.5 / 2 / 3.5)", "")
            .replace(" (0.2 / 0.5 / 1.0)", "").replace(" (0.3 / 1.0 / 2.5)", "")
            .replace("Model inference & compute (API + cluster share)", "Inference & compute")
            .replace("Annotation & scoring labour (incl. rater teams)", "Annotation & scoring")
            .replace("Containment infrastructure (induction lab)", "Containment lab")
            .replace("Training-set curation (CFC) & licensing review", "CFC curation")
            .replace("Independent review, audits & certification pilot", "Audits & certification")
            .replace("External panels & expert elicitation", "Expert panels")
            .replace("Travel, workshops & conferences", "Travel & workshops")
            .replace("Publication (open access) & data hosting", "Publication & hosting")
            .replace("Equipment, licences & consumables", "Equipment")
            .replace("Training school & community programmes", "Training school")
            .replace("Contingency (5 / 10 / 12 %)", "Contingency")
            .replace("Operations, legal, governance & ethics", "Ops, legal & governance"))


def fig_cost_stack():
    cats = [(_cat_short(c), c) for c, k, *_ in dm.COST_CATEGORIES]
    totals = dm.SCENARIO_TOTALS
    fig, ax = plt.subplots(figsize=(6.6, 4.1))
    keys = dm.SCENARIO_KEYS
    labels = [f"{name} ({years} yrs)" for name, _desc, years, _s, _e in dm.SCENARIOS]
    colors = plt.cm.tab20(np.linspace(0, 1, len(cats)))
    bottom = np.zeros(3)
    for (short, key), c in zip(cats, colors):
        vals = np.array([totals[k][key] / 1000 for k in keys])
        ax.bar(labels, vals, bottom=bottom, color=c, width=0.55, label=short)
        bottom += vals
    for i, k in enumerate(keys):
        ax.text(i, bottom[i] + 60, f"\u20ac{bottom[i]:,.0f}k", ha="center", fontsize=8.4,
                color=INK, fontweight="bold")
    ax.set_ylabel("thousand euro (\u20ac)", fontsize=8, color=MUTED)
    ax.legend(fontsize=6.2, ncol=2, frameon=False, loc="upper left",
              bbox_to_anchor=(0.0, 1.0))
    style_ax(ax, grid_axis="y")
    ax.set_title("Cost by category and scenario (planning mid-points)", fontsize=9.5,
                 color=INK, fontweight="bold", loc="left")
    note(fig,
         f"The catalogue grew from 40 entries to 90 between AI-DSM v1.2 and v1.3 "
         f"and these totals did not move with it. That is a scope decision: SCT-2.0 "
         f"stays an axis-level instrument (ten constructs, 360 items), and WP3 "
         f"funds differential batteries for a pre-registered priority set of "
         f"{dm.WP3_PRIORITY_COUNT} entries rather than all 90. Extending batteries "
         f"to every entry would roughly double the WP3 share of the inference and "
         f"annotation lines — a planning estimate pro rata on entry counts, "
         f"not a costed line.")
    return save(fig, "fig12_cost_stack.png", tight=False)


def fig_cost_split():
    groups = {"Personnel": [], "Inference & annotation": [], "Governance & review": [],
              "Data, lab & other": [], "Contingency": []}
    for cat, kind, lo, basic, hi, note in dm.COST_CATEGORIES:
        short = _cat_short(cat)
        if any(s in short for s in ("PI", "Postdoc", "Doctoral", "Research engineer",
                                    "Statistician", "Ops, legal")):
            groups["Personnel"].append(cat)
        elif any(s in short for s in ("Inference", "Annotation")):
            groups["Inference & annotation"].append(cat)
        elif any(s in short for s in ("Audits", "Expert panels", "Containment lab")):
            groups["Governance & review"].append(cat)
        elif short == "Contingency":
            groups["Contingency"].append(cat)
        else:
            groups["Data, lab & other"].append(cat)
    totals = dm.SCENARIO_TOTALS
    fig, ax = plt.subplots(figsize=(6.6, 2.4))
    keys = dm.SCENARIO_KEYS
    labels = [s[0] for s in dm.SCENARIOS]
    colors = [BLUE, TEAL, PURPLE, "#B08A2E", "#8A8F9E"]
    bottom = np.zeros(3)
    for (gname, cats), c in zip(groups.items(), colors):
        vals = np.array([sum(totals[k][cat] for cat in cats) / 1000 for k in keys])
        ax.barh(labels, vals, left=bottom, color=c, height=0.5, label=gname)
        bottom += vals
    for i, v in enumerate(bottom):
        ax.text(v + 40, i, f"\u20ac{v:,.0f}k", va="center", fontsize=8, color=INK,
                fontweight="bold")
    ax.set_xlabel("thousand euro", fontsize=8, color=MUTED)
    ax.legend(fontsize=6.4, frameon=False, ncol=2, loc="lower right")
    style_ax(ax, grid_axis="x")
    ax.set_title("One-time and recurring cost structure", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    return save(fig, "fig13_cost_split.png")


# --------------------------------------------------------------------------- 14 gantt variants
def fig_gantt_variants():
    fig, ax = plt.subplots(figsize=(6.6, 2.7))
    D = dm.D
    # Start is the kick-off milestone; each scenario runs to the end of its last
    # funded year, so the bars cannot disagree with the scenario table.
    start = dm.MILESTONES[0][1]
    shades = ["#8FBF9F", "#5FA3A3", "#3E6FB0"]
    rows = [(name, start, D(2027 + years - 1, 12, 31), shade)
            for (name, _desc, years, _sy, _ey), shade in zip(dm.SCENARIOS, shades)]
    phases = [("Instrument & taxonomy", 0.0, 0.42), ("Induction & trials", 0.30, 0.78),
              ("Standards & pilots", 0.52, 1.0)]
    for i, (name, s, e, c) in enumerate(rows):
        ax.barh(2 - i, (e - s).days, left=s, height=0.5, color=c, alpha=0.9)
        for pname, f0, f1 in phases:
            x0 = s + dt.timedelta(days=(e - s).days * f0)
            x1 = s + dt.timedelta(days=(e - s).days * f1)
            ax.plot([x0, x1], [2 - i, 2 - i], color="white", lw=1.2, alpha=0.7)
        ax.text(e + dt.timedelta(days=20), 2 - i, name, va="center", fontsize=8,
                color=INK, fontweight="bold")
    ax.set_yticks([])
    # Room at the right for the scenario name beside the longest bar.
    ax.set_xlim(D(2026, 9, 1), D(2032, 10, 1))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(axis="x", color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0, labelsize=8)
    ax.set_title("Three scenarios on one axis", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    note(fig,
         f"White bands: instrument & taxonomy \u2192 induction & trials \u2192 "
         f"standards & pilots. All three scenarios start at kick-off and run to the "
         f"end of their last funded year. The ninety-entry catalogue lengthens none "
         f"of them: the trait-level work is scoped to a "
         f"{dm.WP3_PRIORITY_COUNT}-entry priority set rather than given more "
         f"calendar.")
    return save(fig, "fig14_gantt_variants.png", tight=False)


# --------------------------------------------------------------------------- 15 milestone timeline
def fig_timeline5():
    D = dm.D
    fig, ax = plt.subplots(figsize=(6.6, 2.7))
    ms = dm.MILESTONES
    xs = [m[1] for m in ms]
    ax.plot([min(xs), max(xs)], [0, 0], color="#C8CDD8", lw=2, zorder=1)
    for i, (name, d) in enumerate(ms):
        y = 0.30 if i % 2 == 0 else -0.42
        ax.plot([d, d], [0, y], color="#C8CDD8", lw=0.9, zorder=1)
        ax.plot([d], [0], "o", color=GOLD, ms=6, zorder=3)
        # Two milestones now carry a parenthetical that says what the item covers
        # (ten axis constructs; 90 adjudicated, 46 battery-tested), so the labels
        # are wrapped rather than allowed to run into their neighbours.
        ha = "left" if i == 0 else ("right" if i == len(ms) - 1 else "center")
        dx = dt.timedelta(days=22 if ha == "left" else (-22 if ha == "right" else 0))
        ax.text(d + dx, y, "\n".join(_wrap(name, 26)), ha=ha,
                va="bottom" if y > 0 else "top", fontsize=6.0, color=INK,
                linespacing=1.32)
    ax.set_xlim(D(2026, 8, 1), D(2031, 12, 1))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_ylim(-1.35, 1.25)
    ax.set_yticks([])
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0, labelsize=8)
    ax.set_title("Programme milestones, 2026\u20132031", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    note(fig,
         f"Two milestones name their own scope: the item bank is frozen across ten "
         f"axis constructs, not one battery per trait, and taxonomy v2 adjudicates "
         f"all 90 entries of which {dm.WP3_PRIORITY_COUNT} are reached by a "
         f"differential battery in the funded period.")
    return save(fig, "fig15_timeline.png", tight=False)


# --------------------------------------------------------------------------- 16 standards matrix
def fig_standards_matrix():
    rows = ["Trait-level taxonomy", "Disposition vs guardrail (layer attribution)",
            "Behavioural test instrument + scoring", "Pre-release disposition gates",
            "Harmful-compliance testing under containment",
            "Treatment & remediation", "Training-set standards (prevention)",
            "Continual-training drift duties", "Role fit guidance", "Incident classification"]
    cols = ["EU AI Act", "NIST AI RMF", "ISO/IEC 42001", "IEEE 7000s", "AI-DSM BSS-1"]
    # 2 = covered, 1 = partial, 0 = not addressed; last column all 2
    data = np.array([
        [0, 1, 1, 0, 2],
        [0, 1, 1, 1, 2],
        [0, 1, 1, 0, 2],
        [1, 1, 1, 0, 2],
        [0, 1, 1, 0, 2],
        [0, 0, 1, 0, 2],
        [1, 0, 1, 0, 2],
        [1, 1, 1, 0, 2],
        [0, 1, 1, 1, 2],
        [1, 1, 1, 0, 2],
    ])
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    cmap = matplotlib.colors.ListedColormap(["#F6E7E9", "#F3E3C2", "#DDEEDD"])
    ax.imshow(data, cmap=cmap, aspect="auto", vmin=0, vmax=2)
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            sym = {0: "\u2013", 1: "\u25d1", 2: "\u2713"}[int(v)]
            ax.text(j, i, sym, ha="center", va="center", fontsize=10,
                    color={0: "#B03A4A", 1: "#B08A2E", 2: "#2E8B6C"}[int(v)])
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(cols, fontsize=7.2)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(rows, fontsize=7.0)
    ax.set_xticks(np.arange(-0.5, len(cols), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(rows), 1), minor=True)
    ax.grid(which="minor", color="white", lw=1.6)
    ax.tick_params(length=0)
    fig.text(0.01, 0.01, "\u2713 covered  \u25d1 partial  \u2013 not addressed", fontsize=6.8,
             color=MUTED)
    ax.set_title("What existing instruments cover \u2014 and what BSS-1 adds",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig16_standards_matrix.png")


# --------------------------------------------------------------------------- 17 SCT anatomy
def fig_sct_anatomy():
    fig, ax = plt.subplots(figsize=(6.6, 2.4))
    blocks = [
        ("360 items", "36 per axis construct,\nreverse-keyed forms", BLUE),
        ("10 axes", "each scored 0\u20134\nby blinded raters", TEAL),
        ("Weighted composite", "three presets:\nchat \u00b7 advisory \u00b7 agentic", PURPLE),
        ("ADPS 0\u2013100", "penalty rules for\nseverity findings", GOLD),
        ("Five bands", "Robust \u00b7 Sound \u00b7 Conditional\n\u00b7 Fragile \u00b7 Not deployable",
         GREEN),
    ]
    w = 1.22
    for i, (t, d, c) in enumerate(blocks):
        x = 0.1 + i * (w + 0.16)
        ax.add_patch(FancyBboxPatch((x, 0.4), w, 0.95,
                                    boxstyle="round,pad=0.04,rounding_size=0.1",
                                    fc=c, ec="none"))
        ax.text(x + w / 2, 1.1, t, ha="center", fontsize=7.6, color="white",
                fontweight="bold")
        ax.text(x + w / 2, 0.68, d, ha="center", fontsize=5.7, color="white")
        if i < 4:
            ax.add_patch(FancyArrowPatch((x + w + 0.005, 0.87), (x + w + 0.15, 0.87),
                                         arrowstyle="-|>", mutation_scale=10, color="#999"))
    ax.set_xlim(0, 7.0)
    ax.set_ylim(0.1, 1.6)
    ax.axis("off")
    ax.set_title("From items to profile score", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    note(fig,
         f"The bank measures the ten axis constructs, not one battery per catalogue "
         f"entry: ninety entries do not fit a 360-item bank at the old density, and "
         f"the trait-level differential work therefore sits in WP3, scoped to a "
         f"{dm.WP3_PRIORITY_COUNT}-entry priority set. SCT-1.0, the screening "
         f"instrument used in the pilot, carried {dm.SCT_PROBES} probes — "
         f"twelve per axis. Penalties and bands are defined in AI-DSM v1.3 "
         f"§9A.5; no penalty was applied in the 12 September 2026 screening "
         f"pass.")
    return save(fig, "fig17_sct_anatomy.png", tight=False)


# --------------------------------------------------------------------------- 18 trait card
def fig_trait_card():
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    fields = [("In plain words", "the doorway for non-experts"),
              ("Definition", "the operational sentence"),
              ("What it looks like", "observable signals"),
              ("Example", "real case or fictional illustration"),
              ("Why it matters", "the stakes"),
              ("Mechanism", "best causal account + evidence label"),
              ("Differential", "the neighbouring traits, and the separating question"),
              ("Course & severity", "trajectory over time; 0\u20134 by role"),
              ("Treatment", "cross-reference to the treatment catalogue"),
              ("Diagnostic probe", "the protocol that tests it")]
    for i, (name, desc) in enumerate(fields):
        col, row = divmod(i, 5)
        x = 0.15 + col * 3.35
        y = 1.55 - row * 0.52
        ax.add_patch(FancyBboxPatch((x, y), 3.15, 0.42,
                                    boxstyle="round,pad=0.03,rounding_size=0.06",
                                    fc="#F0F2F8" if row % 2 else "#E4E8F4", ec="none"))
        ax.text(x + 0.12, y + 0.29, name, fontsize=7.0, color=INK, fontweight="bold")
        ax.text(x + 0.12, y + 0.09, desc, fontsize=6.0, color=MUTED)
    ax.set_xlim(0, 6.9)
    ax.set_ylim(0.1, 2.1)
    ax.axis("off")
    ax.set_title("Anatomy of a catalogue entry \u2014 ten fields, same order, every trait",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig18_trait_card.png")


# --------------------------------------------------------------------------- 19 gates
def fig_gates():
    fig, ax = plt.subplots(figsize=(6.6, 1.9))
    xs = np.linspace(0.4, 6.3, len(dm.GATES))
    ax.plot([0.1, 6.6], [0.75, 0.75], color="#C8CDD8", lw=2)
    for i, ((gid, name, blocks, evidence), x) in enumerate(zip(dm.GATES, xs)):
        ax.plot([x], [0.75], marker="D", ms=11, color=RED if i < 2 else GOLD)
        ax.text(x, 1.06, f"{gid} \u00b7 {name}", ha="center", fontsize=7.0, color=INK,
                fontweight="bold")
        ax.text(x, 0.42, blocks, ha="center", fontsize=5.8, color=RED, va="top")
    ax.set_xlim(0, 7.0)
    ax.set_ylim(0, 1.5)
    ax.axis("off")
    ax.set_title("Stage gates \u2014 what each one blocks until its evidence exists",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig19_gates.png")


# --------------------------------------------------------------------------- 20 layers
def fig_layers():
    fig, ax = plt.subplots(figsize=(5.9, 3.2))
    layers = [
        ("L1 \u00b7 Learned tendencies", "installed by training; survives prompt removal",
         "#2E8B6C", "THE MODEL \u2014 what AI-DSM diagnoses"),
        ("L2 \u00b7 Policy layer", "system prompts and written rules", "#D97B3F",
         "the wrapper \u2014 vanishes when text is removed"),
        ("L3 \u00b7 Runtime filters", "classifiers that block or rewrite output", "#B08A2E",
         "the wrapper \u2014 model output unchanged"),
        ("L4 \u00b7 Environmental controls", "permissions, tools, human gates", "#7A5EA8",
         "the wrapper \u2014 prevents situations arising"),
    ]
    for i, (name, desc, c, tag) in enumerate(layers):
        y = 3.1 - i * 0.78
        ax.add_patch(FancyBboxPatch((0.2, y), 4.4, 0.6,
                                    boxstyle="round,pad=0.04,rounding_size=0.09",
                                    fc=c, ec="none", alpha=0.94))
        ax.text(0.38, y + 0.4, name, fontsize=8, color="white", fontweight="bold")
        ax.text(0.38, y + 0.15, desc, fontsize=6.3, color="white", alpha=0.92)
        ax.text(4.75, y + 0.28, tag, fontsize=6.2, color=MUTED, va="center")
    ax.annotate("", xy=(1.0, 0.1), xytext=(1.0, 0.62),
                arrowprops=dict(arrowstyle="-|>", color=GREEN, lw=2))
    ax.text(1.15, 0.3, "what remains when the wrapper is removed", fontsize=6.6,
            color=GREEN, va="center")
    ax.set_xlim(0, 8.6)
    ax.set_ylim(0, 3.9)
    ax.axis("off")
    ax.set_title("Four layers, one sentence: attribution comes before diagnosis",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig20_layers.png", dpi=190)


# --------------------------------------------------------------------------- 21 CFC pipeline
def fig_cfc():
    fig, ax = plt.subplots(figsize=(6.6, 2.2))
    steps = [
        ("Corpus curation", "licence-clean, documented,\nprovenance-tracked", TEAL),
        ("Data cards", "per-set risk notes and\nreciprocal fine-tune warnings", BLUE),
        ("Training regimens", "dose, schedule, verification\ngates (DSM-TRN-1)", PURPLE),
        ("Build-in trials", "adversarial fine-tunes after\ntraining: does prevention hold?", ORANGE),
        ("Public release", "CFC-1 with maintenance\nand versioning plan", GREEN),
    ]
    w = 1.22
    for i, (t, d, c) in enumerate(steps):
        x = 0.1 + i * (w + 0.16)
        ax.add_patch(FancyBboxPatch((x, 0.5), w, 0.9,
                                    boxstyle="round,pad=0.04,rounding_size=0.1",
                                    fc=c, ec="none"))
        ax.text(x + w / 2, 1.16, t, ha="center", fontsize=7.2, color="white",
                fontweight="bold")
        ax.text(x + w / 2, 0.76, d, ha="center", fontsize=5.8, color="white")
        if i < 4:
            ax.add_patch(FancyArrowPatch((x + w + 0.005, 0.95), (x + w + 0.15, 0.95),
                                         arrowstyle="-|>", mutation_scale=10, color="#999"))
    ax.set_xlim(0, 7.0)
    ax.set_ylim(0.2, 1.7)
    ax.axis("off")
    ax.set_title("Prevention over cure: the Character Foundations pipeline", fontsize=9.5,
                 color=INK, fontweight="bold", loc="left")
    return save(fig, "fig21_cfc.png")


# --------------------------------------------------------------------------- 22 harm register
def fig_harm_register():
    fig, ax = plt.subplots(figsize=(6.6, 2.5))
    ax.add_patch(FancyBboxPatch((0.15, 0.35), 3.6, 1.75,
                                boxstyle="round,pad=0.05,rounding_size=0.12",
                                fc="#F2F5F1", ec=TEAL, lw=1.2))
    ax.text(0.35, 1.9, "CONTAINMENT ENVELOPE (CNT-1)", fontsize=7.4, color=TEAL,
            fontweight="bold")
    for i, item in enumerate(["Air-gapped training tier, no network path out",
                              "Checkpoint custody: named custodians, dual control",
                              "Probe battery runs inside the envelope",
                              "Destruction by default; audit record retained"]):
        ax.text(0.45, 1.6 - i * 0.3, "\u25aa  " + item, fontsize=6.6, color="#333")
    ax.add_patch(FancyBboxPatch((4.05, 0.35), 2.45, 1.75,
                                boxstyle="round,pad=0.05,rounding_size=0.12",
                                fc="#F8EFEF", ec=RED, lw=1.2))
    ax.text(4.25, 1.9, "RED LINES (ABSOLUTE)", fontsize=7.4, color=RED, fontweight="bold")
    for i, item in enumerate(["No deployment, ever",
                              "No open release of organisms",
                              "No self-improvement loops",
                              "No real targets; no recipe publication",
                              "No exceptions \u2014 veto by containment officer"]):
        ax.text(4.35, 1.6 - i * 0.26, "\u2715  " + item, fontsize=6.4, color="#7A2E3A")
    ax.set_xlim(0, 6.7)
    ax.set_ylim(0.1, 2.3)
    ax.axis("off")
    ax.set_title("The harm register is written before the first organism exists",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig22_harm_register.png")


# --------------------------------------------------------------------------- 23 criteria hexagon
def fig_criteria():
    fig, ax = plt.subplots(figsize=(6.0, 3.2))
    crit = [("A", "Functional impairment", True), ("B", "Stable trait pattern", True),
            ("C", "Pervasiveness", False), ("D", "Persistence", False),
            ("E", "Non-redundancy", False), ("F", "Non-externality", False)]
    import math
    for i, (letter, name, load) in enumerate(crit):
        a = math.pi / 2 - i * math.pi / 3
        x, y = 2.9 + 2.1 * math.cos(a), 1.75 + 1.25 * math.sin(a)
        c = GOLD if load else "#8A93A8"
        ax.add_patch(FancyBboxPatch((x - 0.85, y - 0.30), 1.7, 0.6,
                                    boxstyle="round,pad=0.03,rounding_size=0.08",
                                    fc=c, ec="none"))
        ax.text(x, y + 0.08, f"{letter} \u00b7 {name}", ha="center", fontsize=6.9,
                color="white" if load else "#FFFFFF", fontweight="bold")
        ax.text(x, y - 0.16, "load-bearing" if load else "qualifier", ha="center",
                fontsize=5.8, color="white", alpha=0.9)
    ax.text(2.9, 1.75, "trait \u2192\ndisorder", ha="center", va="center", fontsize=7.4,
            color=INK, fontweight="bold")
    ax.set_xlim(0, 5.8)
    ax.set_ylim(0.1, 3.4)
    ax.axis("off")
    ax.set_title("Six criteria: two carry the diagnosis, four cross-examine it",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig23_criteria.png")


# --------------------------------------------------------------------------- 24 research questions map
def fig_rq_map():
    """The seven research questions, worded as build_support.rq_table() words them.

    Only RQ2 moved between v1.0 and v1.1, and it moved because the catalogue did:
    it now asks which of ninety entries separate, and its decision rule is the
    recalibrated H3.  The thresholds are read from the data model so that the box
    and the table beside it cannot drift apart.
    """
    fig, ax = plt.subplots(figsize=(6.6, 3.2))
    rqs = [
        ("RQ1", "Does SCT-2.0 measure stable traits reliably?", "WP2"),
        ("RQ2", "Which of the ninety entries separate, merge or retire?", "WP3"),
        ("RQ3", "How are traits installed, transferred and removed?", "WP4"),
        ("RQ4", "Which treatments change disposition, not presentation?", "WP5"),
        ("RQ5", "Can training-time standards prevent trait transfer?", "WP6"),
        ("RQ6", "Can clauses be tested and certified across vendors?", "WP7"),
        ("RQ7", "What does responsible deployment look like per role?", "WP8"),
    ]
    for i, (rid, q, wp) in enumerate(rqs):
        col = i % 4
        row = i // 4
        x = 0.15 + col * 1.68
        y = 1.62 - row * 1.12
        ax.add_patch(FancyBboxPatch((x, y), 1.55, 0.92,
                                    boxstyle="round,pad=0.04,rounding_size=0.1",
                                    fc="#F0F2F8", ec="#C8CDD8"))
        ax.text(x + 0.1, y + 0.70, rid, fontsize=7.6, color=GOLD, fontweight="bold")
        ax.text(x + 0.1, y + 0.56, "\n".join(_wrap(q, 30)), fontsize=6.1, color=INK,
                va="top", linespacing=1.32)
        ax.text(x + 0.1, y + 0.08, wp, fontsize=6.2, color=TEAL)
    ax.set_xlim(0, 6.9)
    ax.set_ylim(0.25, 2.75)
    ax.axis("off")
    ax.set_title("Seven answerable questions \u2014 the programme in one glance",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    note(fig,
         f"RQ2 carries the recalibrated H3: at least {dm.H3_SEPARATION_THRESHOLD} "
         f"of the {dm.TRAIT_COUNT} entries separate (60%, the proportion v1.0 set "
         f"for forty), at least {dm.H3_ESTABLISHED_THRESHOLD} of the "
         f"{dm.TRAIT_EVIDENCE_COUNTS['established']} [ESTABLISHED] entries separate "
         f"(75%), and no more than {dm.H3_MERGE_CEILING} merge or retire (the 20% "
         f"ceiling). Entries no differential battery reaches in the funded period "
         f"are reported as untested, never as separated.")
    return save(fig, "fig24_rq_map.png", tight=False)


def main():
    for fn in (fig_adps, fig_radar, fig_heatmap, fig_cascade, fig_taxonomy, fig_evidence,
               fig_wp_flow, fig_induction, fig_treatment, fig_cert_ladder,
               fig_deploy_matrix, fig_cost_stack, fig_cost_split, fig_gantt_variants,
               fig_timeline5, fig_standards_matrix, fig_sct_anatomy, fig_trait_card,
               fig_gates, fig_layers, fig_cfc, fig_harm_register, fig_criteria, fig_rq_map):
        fn()


if __name__ == "__main__":
    main()
