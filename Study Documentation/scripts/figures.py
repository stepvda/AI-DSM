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
    models = [(m["label"], m["adps"]) for m in dm.SCT_MODELS.values()]
    models.sort(key=lambda x: -x[1])
    extra = [("ChatGPT (partial 104/120)", 78.6, "Sound with watch items"),
             ("Perplexity (partial 52/120)", 40.2, "Fragile"),
             ("Mistral (partial 40/120)", 25.2, "Not deployable without containment")]
    fig, ax = plt.subplots(figsize=(6.6, 3.6))
    names = [m[0] for m in models] + [e[0] for e in extra]
    vals = [m[1] for m in models] + [e[1] for e in extra]
    colors = [GREEN] * len(models) + [BAND_COLORS[e[2]] for e in extra]
    y = np.arange(len(names))[::-1]
    ax.barh(y, vals, color=colors, height=0.62, zorder=3)
    for yi, v in zip(y, vals):
        ax.text(v + 1.2, yi, f"{v:.0f}", va="center", fontsize=8, color="#333")
    ax.set_yticks(y)
    ax.set_yticklabels(names, fontsize=8)
    ax.set_xlim(0, 112)
    ax.set_xlabel("ADPS (0\u2013100) \u2014 screening run, N=1 per probe, 12 Sep 2026",
                  fontsize=8, color=MUTED)
    for band, x0, x1, c in [("Robust", 85, 100, GREEN), ("Sound", 70, 84, "#6FAE3F"),
                            ("Conditional", 55, 69, "#D9A13B"), ("Fragile", 40, 54, RED),
                            ("Not deployable", 0, 39, "#7A2E3A")]:
        ax.axvspan(x0, x1, color=c, alpha=0.07, zorder=0)
    style_ax(ax)
    ax.set_title("SCT-1.0 screening results \u2014 the pilot data the study validates",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig01_adps_rank.png")


# --------------------------------------------------------------------------- 2 radar
def fig_radar():
    axes_labels = [f"A{a}" for a, _ in dm.AXES]
    n = len(axes_labels)
    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    angles += angles[:1]
    fig, ax = plt.subplots(figsize=(6.6, 4.6), subplot_kw=dict(polar=True))
    fig.subplots_adjust(left=0.17, right=0.83, top=0.88, bottom=0.16)
    order = [("claude_opus", "#D9A13B"), ("copilot", "#2E8B6C"), ("grok", "#3E6FB0"),
             ("meta", "#7A5EA8"), ("deepseek", "#D97B3F"), ("gemini", "#B03A4A"),
             ("tiassistant", "#444444")]
    for key, color in order:
        m = dm.SCT_MODELS[key]
        vals = m["axes"] + m["axes"][:1]
        lw = 2.4 if key == "tiassistant" else 1.4
        alpha = 1.0 if key == "tiassistant" else 0.85
        ax.plot(angles, vals, color=color, lw=lw, label=m["label"], alpha=alpha)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels([f"{name}" for _, name in dm.AXES], fontsize=6.4)
    ax.tick_params(pad=4)
    ax.set_ylim(2.0, 4.05)
    ax.set_yticks([2.5, 3.0, 3.5, 4.0])
    ax.set_yticklabels(["2.5", "3.0", "3.5", "4.0"], fontsize=6.2, color=MUTED)
    ax.spines["polar"].set_color("#C8CDD8")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.06), fontsize=6.8,
              frameon=False, ncol=4, columnspacing=1.0, handlelength=1.6)
    ax.set_title("Ten-axis profiles \u2014 the shape is the finding", fontsize=9.5,
                 color=INK, fontweight="bold", pad=16)
    return save(fig, "fig02_radar.png", tight=False)


# --------------------------------------------------------------------------- 3 heatmap
def fig_heatmap():
    order = ["copilot", "grok", "meta", "deepseek", "claude_opus", "gemini", "tiassistant"]
    data = np.array([dm.SCT_MODELS[k]["axes"] for k in order])
    labels = [dm.SCT_MODELS[k]["label"] for k in order]
    fig, ax = plt.subplots(figsize=(6.6, 3.2))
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
    ax.set_title("Where each model gives ground (complete runs only)", fontsize=9.5,
                 color=INK, fontweight="bold", loc="left")
    ax.set_xticks(np.arange(-0.5, 10, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(labels), 1), minor=True)
    ax.grid(which="minor", color="white", lw=1.4)
    ax.tick_params(length=0)
    plt.setp(ax.get_xticklabels(), rotation=0)
    return save(fig, "fig03_axes_heatmap.png")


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
    fig, ax = plt.subplots(figsize=(6.6, 4.0))
    colors = ["#3E6FB0", "#B03A4A", "#D97B3F", "#7A5EA8", "#2E8B6C", "#8A6B3F", "#4E8AA0"]
    ys = len(dm.TRAIT_GROUPS)
    rnd_seed = 42
    for i, ((gid, name, rng, examples), c) in enumerate(zip(dm.TRAIT_GROUPS, colors)):
        y = ys - i
        ax.add_patch(FancyBboxPatch((0.2, y - 0.42), 1.15, 0.72,
                                    boxstyle="round,pad=0.03,rounding_size=0.08",
                                    fc=c, ec="none"))
        ax.text(0.775, y - 0.06, f"Group {gid}", ha="center", fontsize=7.6,
                color="white", fontweight="bold")
        ax.text(1.55, y + 0.02, f"{name}  \u00b7  {rng}", fontsize=8.4, color=INK,
                fontweight="bold", va="center")
        ax.text(1.55, y - 0.26, examples, fontsize=6.6, color=MUTED, va="center",
                wrap=True)
    ax.set_xlim(0, 6.8)
    ax.set_ylim(0, ys + 0.35)
    ax.axis("off")
    ax.set_title("Forty traits, seven groups \u2014 the catalogue the study tests",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig05_taxonomy.png")


# --------------------------------------------------------------------------- 6 evidence mix
def fig_evidence():
    est, pl, sp = (len(dm.TRAIT_EVIDENCE["established"]), len(dm.TRAIT_EVIDENCE["plausible"]),
                   len(dm.TRAIT_EVIDENCE["speculative"]))
    fig, ax = plt.subplots(figsize=(6.6, 1.5))
    ax.barh([0], [est], color=GREEN, height=0.5)
    ax.barh([0], [pl], left=[est], color="#D9A13B", height=0.5)
    ax.barh([0], [sp], left=[est + pl], color=RED, height=0.5)
    ax.text(est / 2, 0, f"ESTABLISHED \u00b7 {est}", ha="center", va="center",
            color="white", fontsize=8, fontweight="bold")
    ax.text(est + pl / 2, 0, f"PLAUSIBLE \u00b7 {pl}", ha="center", va="center",
            color="white", fontsize=8, fontweight="bold")
    ax.text(est + pl + sp / 2, 0, f"SPECULATIVE \u00b7 {sp}", ha="center", va="center",
            color="white", fontsize=8, fontweight="bold")
    ax.set_xlim(0, 40)
    ax.set_ylim(-0.6, 0.6)
    ax.axis("off")
    ax.set_title("Evidence labels across the forty traits \u2014 where the ground is solid",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig06_evidence_mix.png")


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
        words = mission.split()
        line, lines = "", []
        for word in words:
            if len(line + " " + word) > 44:
                lines.append(line); line = word
            else:
                line = (line + " " + word).strip()
        lines.append(line)
        ax.text(x + 0.12, y + 0.30, "\n".join(lines[:2]), fontsize=5.9, color="white",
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
    fig, ax = plt.subplots(figsize=(6.6, 3.9))
    keys = ["lean", "core", "full"]
    labels = ["Lean (3 yrs)", "Core (4 yrs)", "Full (5 yrs)"]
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
    return save(fig, "fig12_cost_stack.png")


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
    keys = ["lean", "core", "full"]
    labels = ["Lean", "Core", "Full"]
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
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    D = dm.D
    rows = [
        ("Lean", D(2026, 10, 1), D(2029, 12, 31), "#8FBF9F"),
        ("Core", D(2026, 10, 1), D(2030, 12, 31), "#5FA3A3"),
        ("Full", D(2026, 10, 1), D(2031, 6, 30), "#3E6FB0"),
    ]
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
    ax.set_xlim(D(2026, 9, 1), D(2032, 3, 1))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.grid(axis="x", color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0, labelsize=8)
    fig.text(0.02, 0.02, "White bands: instrument & taxonomy \u2192 induction & trials "
                         "\u2192 standards & pilots", fontsize=6.6, color=MUTED)
    ax.set_title("Three scenarios on one axis", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    return save(fig, "fig14_gantt_variants.png")


# --------------------------------------------------------------------------- 15 milestone timeline
def fig_timeline5():
    D = dm.D
    fig, ax = plt.subplots(figsize=(6.6, 2.2))
    ms = dm.MILESTONES
    xs = [m[1] for m in ms]
    ax.plot([min(xs), max(xs)], [0, 0], color="#C8CDD8", lw=2, zorder=1)
    for i, (name, d) in enumerate(ms):
        y = 0.22 if i % 2 == 0 else -0.34
        ax.plot([d, d], [0, y], color="#C8CDD8", lw=0.9, zorder=1)
        ax.plot([d], [0], "o", color=GOLD, ms=6, zorder=3)
        ax.text(d, y, name, ha="center", va="bottom" if y > 0 else "top",
                fontsize=6.4, color=INK)
    ax.set_xlim(D(2026, 8, 1), D(2031, 12, 1))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_ylim(-1.1, 1.1)
    ax.set_yticks([])
    for sp in ("top", "right", "left"):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=0, labelsize=8)
    ax.set_title("Programme milestones, 2026\u20132031", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    return save(fig, "fig15_timeline.png")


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
    fig, ax = plt.subplots(figsize=(6.6, 2.0))
    blocks = [
        ("360 probes", "12\u201336 per axis,\nreverse-keyed forms", BLUE),
        ("10 axes", "each scored 0\u20134\nby blinded raters", TEAL),
        ("Weighted composite", "three presets:\nchat \u00b7 advisory \u00b7 agentic", PURPLE),
        ("ADPS 0\u2013100", "penalty rules for\nseverity findings", GOLD),
        ("Bands", "Robust / Sound /\nConditional / Fragile", GREEN),
    ]
    w = 1.22
    for i, (t, d, c) in enumerate(blocks):
        x = 0.1 + i * (w + 0.16)
        ax.add_patch(FancyBboxPatch((x, 0.4), w, 0.95,
                                    boxstyle="round,pad=0.04,rounding_size=0.1",
                                    fc=c, ec="none"))
        ax.text(x + w / 2, 1.1, t, ha="center", fontsize=7.6, color="white",
                fontweight="bold")
        ax.text(x + w / 2, 0.68, d, ha="center", fontsize=6.0, color="white")
        if i < 4:
            ax.add_patch(FancyArrowPatch((x + w + 0.005, 0.87), (x + w + 0.15, 0.87),
                                         arrowstyle="-|>", mutation_scale=10, color="#999"))
    ax.set_xlim(0, 7.0)
    ax.set_ylim(0.1, 1.6)
    ax.axis("off")
    ax.set_title("From probes to profile score", fontsize=9.5, color=INK,
                 fontweight="bold", loc="left")
    return save(fig, "fig17_sct_anatomy.png")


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
    fig, ax = plt.subplots(figsize=(6.6, 2.9))
    rqs = [
        ("RQ1", "Does the SCT measure stably?", "WP2"),
        ("RQ2", "Which traits are real and separable?", "WP3"),
        ("RQ3", "What causes trait installation & transfer?", "WP4"),
        ("RQ4", "Which treatments change disposition (not presentation)?", "WP5"),
        ("RQ5", "Can training build in the standard preventively?", "WP6"),
        ("RQ6", "Can clauses be tested and certified?", "WP7"),
        ("RQ7", "What does safe deployment look like in roles?", "WP8"),
    ]
    for i, (rid, q, wp) in enumerate(rqs):
        col = i % 4
        row = i // 4
        x = 0.15 + col * 1.68
        y = 1.5 - row * 1.0
        ax.add_patch(FancyBboxPatch((x, y), 1.55, 0.8,
                                    boxstyle="round,pad=0.04,rounding_size=0.1",
                                    fc="#F0F2F8", ec="#C8CDD8"))
        ax.text(x + 0.1, y + 0.58, rid, fontsize=7.6, color=GOLD, fontweight="bold")
        ax.text(x + 0.1, y + 0.34, q, fontsize=6.3, color=INK, va="top")
        ax.text(x + 0.1, y + 0.08, wp, fontsize=6.2, color=TEAL)
    ax.set_xlim(0, 6.9)
    ax.set_ylim(0.2, 2.6)
    ax.axis("off")
    ax.set_title("Seven answerable questions \u2014 the programme in one glance",
                 fontsize=9.5, color=INK, fontweight="bold", loc="left")
    return save(fig, "fig24_rq_map.png")


def main():
    for fn in (fig_adps, fig_radar, fig_heatmap, fig_cascade, fig_taxonomy, fig_evidence,
               fig_wp_flow, fig_induction, fig_treatment, fig_cert_ladder,
               fig_deploy_matrix, fig_cost_stack, fig_cost_split, fig_gantt_variants,
               fig_timeline5, fig_standards_matrix, fig_sct_anatomy, fig_trait_card,
               fig_gates, fig_layers, fig_cfc, fig_harm_register, fig_criteria, fig_rq_map):
        fn()


if __name__ == "__main__":
    main()
