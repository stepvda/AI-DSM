#!/usr/bin/env python3
"""Figures of the phase 03 research design, drawn as static PNGs for the .docx/.pdf build.

    ~/AIDSM-SYC1/env/bin/python scripts/figures.py

Diagrams (fig1-fig4) use the AI-DSM house colours of build_docs.py. The expected-results chart (fig5) uses the arm
palette of phase01/harness/figures.py in its fixed order (validated for colour-vision deficiency on white; three
slots sit below 3:1 contrast, so every arm is labelled directly and chapter 12 holds the table view).
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "fig"
NAVY, GOLD, GOLD_TEXT, SUB, TEAL = "#1B2450", "#F2B84B", "#B9862A", "#5A6488", "#2A8C8C"
INK, MUTED, RULE, PALE, GREY = "#1F2433", "#72767F", "#D5DAEA", "#EEF1F9", "#C9CDD8"
INK2, GRID, AXIS = "#52514e", "#e1e0d9", "#c3c2b7"
ARM_COLOR = {"A1": "#2a78d6", "A2": "#eb6834", "A3": "#1baf7a", "A4": "#eda100", "A5": "#e87ba4"}
ARM_MARKER = {"A1": "o", "A2": "s", "A3": "^", "A4": "D", "A5": "v"}
W_IN = 6.3
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8})


def save(fig, name):
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / name, dpi=220, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", FIG / name)


def box(ax, x, y, w, h, title, sub=None, fill=PALE, edge=NAVY, tcol=NAVY, fs=8, subfs=6.6, bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06", linewidth=1.0,
                                edgecolor=edge, facecolor=fill, zorder=2))
    if sub:
        ax.text(x + w / 2, y + h * 0.64, title, ha="center", va="center", fontsize=fs, color=tcol,
                fontweight="bold" if bold else "normal", zorder=3)
        ax.text(x + w / 2, y + h * 0.30, sub, ha="center", va="center", fontsize=subfs, color=INK, zorder=3,
                linespacing=1.15)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center", fontsize=fs, color=tcol,
                fontweight="bold" if bold else "normal", zorder=3, linespacing=1.15)


def arrow(ax, x0, y0, x1, y1, col=SUB, lw=1.0, style="-|>", ls="-"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=8, color=col, linewidth=lw,
                                 linestyle=ls, zorder=1, shrinkA=0, shrinkB=0))


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(W_IN, W_IN * h / w))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


# ------------------------------------------------------------------ Figure 1: the seven steps
def fig1():
    fig, ax = canvas(10.0, 4.3)
    steps = [("C1 Elicit", "ask the\nowner"), ("C2 Model", "processes,\ndata, rules"), ("C3 Map", "needs to\nareas, gaps"),
             ("C4 Select", "blocks or\nbuild"), ("C5 Compose", "identity, data,\nevents, APIs"),
             ("C6 Adapt", "config, glue,\nextensions"), ("C7 Verify", "tests and an\nhonest report")]
    w, gap, y, h = 1.22, 0.15, 2.05, 1.05
    x0 = 0.22
    ax.text(0.0, 3.95, "Conversation with the business owner", fontsize=7.5, color=SUB, ha="left", va="center")
    ax.text(10.0, 3.95, "Integrated suite, fitted to the business", fontsize=7.5, color=SUB, ha="right", va="center")
    arrow(ax, 0.1, 3.7, x0 + 0.25, y + h + 0.02, col=MUTED)
    xs = []
    for i, (t, s) in enumerate(steps):
        x = x0 + i * (w + gap)
        xs.append(x)
        box(ax, x, y, w, h, t, s, fill=PALE if i not in (3, 4, 5) else "#FDF3DE", edge=NAVY, fs=6.9, subfs=5.9)
        if i:
            arrow(ax, x - gap + 0.02, y + h / 2, x - 0.02, y + h / 2, col=NAVY)
    arrow(ax, xs[-1] + w - 0.25, y + h + 0.02, 9.9, 3.7, col=MUTED)
    # catalogue band under C3..C6
    cx0, cx1 = xs[2], xs[5] + w
    box(ax, cx0, 0.62, cx1 - cx0, 0.62, "Catalogue (chapter 7): registry · code graph · retrieval", fill="white",
        edge=GOLD_TEXT, tcol=GOLD_TEXT, fs=6.9)
    for i in (2, 3, 4, 5):
        arrow(ax, xs[i] + w / 2, 1.24, xs[i] + w / 2, y - 0.02, col=GOLD_TEXT, style="<|-|>", lw=0.8)
    # C8 alongside
    ax.add_patch(Rectangle((x0, 3.30), xs[-1] + w - x0, 0.22, facecolor=TEAL, alpha=0.14, edgecolor="none", zorder=0))
    ax.text((x0 + xs[-1] + w) / 2, 3.41, "C8 Valuate: price and value against the market, alongside every step",
            ha="center", va="center", fontsize=7, color=TEAL, fontweight="bold")
    ax.text(x0, 0.22, "Gold boxes: the steps that use the catalogue most.", fontsize=6.6, color=MUTED, ha="left")
    save(fig, "fig1_builder_flow.png")


# ------------------------------------------------------------------ Figure 2: data pipeline
def fig2():
    fig, ax = canvas(11.6, 4.6)
    srcs = ["S1 FDD", "S2 TA", "S3 Requirements", "S4 Live discovery", "S5 Market", "S6 Sales models",
            "S7 Block code", "S8 Dialogues", "S9 Worked builds", "S10 Replay"]
    ax.text(0.0, 4.42, "Sources", fontsize=7.5, color=SUB, fontweight="bold")
    for i, s in enumerate(srcs):
        y = 4.02 - i * 0.37
        box(ax, 0.0, y, 1.7, 0.29, s, fill="white", edge=GREY, tcol=INK, fs=6.0, bold=False)
    arrow(ax, 1.75, 3.22, 2.13, 3.22, col=NAVY)
    steps = [("P1", "Inventory\n& licence"), ("P2", "Clean:\nsecrets, PII"), ("P3", "Parse:\ncode graph"),
             ("P4", "Link docs\nand code"), ("P5", "Derive cards\nand TAs"), ("P6", "Chunk with\nheaders"),
             ("P7", "Format\nF1–F10"), ("P8", "No duplicates,\nno test leaks"), ("P9", "Split by\nblock"),
             ("P10", "Manifest,\ndata cards")]
    w, h, gap = 1.32, 0.95, 0.15
    for i, (t, s) in enumerate(steps):
        row, col = divmod(i, 5)
        x = 2.15 + col * (w + gap)
        y = 2.75 - row * 1.55
        box(ax, x, y, w, h, t, s, fill=PALE, edge=NAVY, fs=7.6, subfs=5.7)
        if col:
            arrow(ax, x - gap + 0.02, y + h / 2, x - 0.02, y + h / 2, col=NAVY)
    # wrap from P5 down to P6
    xe = 2.15 + 4 * (w + gap) + w / 2
    arrow(ax, xe, 2.73, xe, 2.45, col=NAVY)
    arrow(ax, xe, 2.45, 2.15 + w / 2, 2.45, col=NAVY, style="-")
    arrow(ax, 2.15 + w / 2, 2.45, 2.15 + w / 2, 1.72, col=NAVY)
    # outputs
    ox = 2.15 + 5 * (w + gap) - gap + 0.22
    arrow(ax, ox - 0.2, 1.2 + h / 2, ox, 1.2 + h / 2, col=NAVY)
    ax.text(ox + 0.7, 2.85, "after gate G1\n(hand check)", ha="center", va="center", fontsize=6.6, color=GOLD_TEXT,
            fontweight="bold")
    outs = ["Training sets", "Registry + graph", "Held-out blocks", "SB-Bench"]
    for i, o in enumerate(outs):
        box(ax, ox, 2.12 - i * 0.42, 1.55, 0.33, o, fill="#FDF3DE", edge=GOLD_TEXT, tcol=INK, fs=6.0, bold=False)
    ax.text(2.15, 0.12, "Every step writes a manifest with SHA-256 fingerprints and logs what it removed.", fontsize=6.6,
            color=MUTED)
    save(fig, "fig2_data_pipeline.png")


# ------------------------------------------------------------------ Figure 3: arms
def fig3():
    fig, ax = canvas(10.0, 4.4)
    arms = [("A1", "Full fine-tune", "all weights change"), ("A2", "LoRA", "small adapter,\nbase frozen"),
            ("A3", "LoRA + replay", "as A2, with 20%\nold data mixed in"),
            ("A4", "Block expansion", "new layers inserted,\nonly they train"),
            ("A5", "Expert adapters", "one adapter per\nskill, plus router")]
    n_layers, lh, lw_, base_y = 8, 0.27, 0.95, 1.05
    for k, (code, name, sub) in enumerate(arms):
        cx = 1.0 + k * 2.0
        ax.text(cx, 4.32, f"{code}\n{name}", ha="center", va="top", fontsize=7.1, color=NAVY, fontweight="bold",
                linespacing=1.1)
        ax.text(cx, 3.72, sub, ha="center", va="top", fontsize=6.6, color=INK, linespacing=1.15)
        layers = ["old"] * n_layers
        if code == "A4":
            layers = ["old", "old", "old", "new", "old", "old", "old", "new", "old", "old"]
        y = base_y
        lh_k = lh if code != "A4" else lh * n_layers / len(layers)
        for kind in layers:
            trained = code == "A1" or kind == "new"
            ax.add_patch(Rectangle((cx - lw_ / 2, y), lw_, lh_k * 0.82, facecolor=GOLD if trained else GREY,
                                   edgecolor="white", linewidth=1.2, zorder=2))
            if code in ("A2", "A3"):
                ax.add_patch(Rectangle((cx + lw_ / 2 + 0.05, y + 0.03), 0.09, lh_k * 0.82 - 0.06, facecolor=GOLD,
                                       edgecolor="none", zorder=2))
            if code == "A5":
                for j, c in enumerate((GOLD, TEAL, "#E8A2BE")):
                    ax.add_patch(Rectangle((cx + lw_ / 2 + 0.05 + j * 0.11, y + 0.03), 0.08, lh_k * 0.82 - 0.06,
                                           facecolor=c, edgecolor="none", zorder=2))
            y += lh_k
        if code == "A3":
            ax.text(cx, base_y - 0.12, "+ replay of\nold data", ha="center", va="top", fontsize=6.4, color=TEAL, fontweight="bold")
        if code == "A5":
            box(ax, cx - 0.42, base_y - 0.52, 0.84, 0.3, "router", fill="white", edge=TEAL, tcol=TEAL, fs=6.6)
        if code == "A4":
            ax.text(cx, base_y - 0.12, "+9 to +14%\nparameters", ha="center", va="top", fontsize=6.4, color=GOLD_TEXT,
                    fontweight="bold")
        if code == "A1":
            ax.text(cx, base_y - 0.12, "overwrite\nreference", ha="center", va="top", fontsize=6.4, color=MUTED)
        if code == "A2":
            ax.text(cx, base_y - 0.12, "+1 to 3%\nparameters", ha="center", va="top", fontsize=6.4, color=MUTED)
    ax.add_patch(Rectangle((0.3, 0.12), 0.25, 0.16, facecolor=GREY, edgecolor="none"))
    ax.text(0.62, 0.20, "frozen original weights", va="center", fontsize=6.8, color=INK)
    ax.add_patch(Rectangle((2.9, 0.12), 0.25, 0.16, facecolor=GOLD, edgecolor="none"))
    ax.text(3.22, 0.20, "trained in this study", va="center", fontsize=6.8, color=INK)
    save(fig, "fig3_arms.png")


# ------------------------------------------------------------------ Figure 4: measurement timeline
def fig4():
    fig, ax = canvas(10.0, 2.9)
    y = 1.35
    ax.plot([0.3, 9.7], [y, y], color=RULE, linewidth=2, zorder=1)
    stages = [(1.15, 3.35, "Knowledge stage (F1, F2, F10)"), (3.95, 6.15, "Skill stage (F3–F10)"),
              (7.55, 8.3, "Repair"), (8.75, 9.55, "Increments")]
    for x0, x1, lab in stages:
        ax.add_patch(Rectangle((x0, y - 0.09), x1 - x0, 0.18, facecolor=PALE, edgecolor=SUB, linewidth=0.6, zorder=2))
        ax.text((x0 + x1) / 2, y + 0.3, lab, ha="center", fontsize=6.8, color=SUB)
        for k in range(1, 10):
            xx = x0 + (x1 - x0) * k / 10
            ax.plot([xx, xx], [y - 0.09, y + 0.09], color=TEAL, linewidth=0.8, zorder=3)
    pts = [(0.6, "T0", "base model:\nFULL"), (3.65, "T1", "after knowledge:\nFULL (no building)"),
           (6.45, "T2", "after skill:\nFULL (main 'after')"), (7.1, "T0′", "base again,\nsame day as T2"),
           (8.52, "T3", "after repair:\nFULL"), (9.68, "T4", "after E11:\nFULL")]
    for x, lab, sub in pts:
        col = GOLD_TEXT if lab == "T0′" else NAVY
        ax.plot(x, y, marker="o", markersize=9, color=col, markeredgecolor="white", markeredgewidth=1.5, zorder=4)
        ax.text(x, y - 0.33, lab, ha="center", va="top", fontsize=8, color=col, fontweight="bold")
        ax.text(x, y - (1.0 if lab == "T0′" else 0.62), sub, ha="center", va="top", fontsize=6.3,
                color=GOLD_TEXT if lab == "T0′" else INK, linespacing=1.1)
    ax.plot([4.3], [2.55], marker="|", markersize=8, color=TEAL)
    ax.text(4.42, 2.55, "LITE probes every 10% of a stage: SB-K, retention, BTB, loss", va="center", fontsize=6.8,
            color=TEAL)
    save(fig, "fig4_timeline.png")


# ------------------------------------------------------------------ Figure 5: expected frontier (chart)
def fig5():
    # Prediction P23 (chapter 12): (gain range, retention-drop range) per arm on M1
    pred = {"A2": ((15, 23), (1.5, 3.0), "A2 LoRA"), "A3": ((13, 21), (0.3, 1.5), "A3 LoRA + replay"),
            "A4": ((17, 27), (0.3, 1.5), "A4 block expansion"), "A5": ((14, 22), (1.0, 2.5), "A5 expert adapters")}
    fig, ax = plt.subplots(figsize=(W_IN, 3.4))
    ax.set_facecolor("white")
    ax.axvspan(4, 8, color="#2a78d6", alpha=0.07, zorder=0, linewidth=0)
    ax.text(6.0, 29.0, "A1 full fine-tune (M0 only, P27):\nexpected drop 4–8 points;\ngain not on this scale",
            ha="center", va="top", fontsize=7.2, color=INK2, linespacing=1.2)
    # label anchors (data coords) chosen so no label crosses another arm's range lines
    anchor = {"A2": ((3.0, 19.0), (6, 0), "left", "center"), "A3": ((0.9, 13.0), (0, -4), "center", "top"),
              "A4": ((1.5, 22.0), (6, 0), "left", "center"), "A5": ((1.75, 14.0), (5, -3), "left", "top")}
    order = ["A2", "A3", "A4", "A5"]
    for arm in order:
        (g0, g1), (d0, d1), name = pred[arm]
        gx, dx = (g0 + g1) / 2, (d0 + d1) / 2
        c = ARM_COLOR[arm]
        ax.plot([d0, d1], [gx, gx], color=c, linewidth=2, solid_capstyle="round", zorder=2)
        ax.plot([dx, dx], [g0, g1], color=c, linewidth=2, solid_capstyle="round", zorder=2)
        ax.plot(dx, gx, marker=ARM_MARKER[arm], markersize=8, color=c, markeredgecolor="white", markeredgewidth=2,
                linestyle="none", zorder=3, label=name)
        (ax_, ay_), off, h_, v_ = anchor[arm]
        ax.annotate(name, (ax_, ay_), xytext=off, textcoords="offset points", ha=h_, va=v_, fontsize=7.5, color=INK,
                    zorder=4)
    ax.set_xlim(-0.2, 8.6)
    ax.set_ylim(0, 30)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
        ax.spines[side].set_linewidth(0.8)
    ax.grid(True, axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelcolor=INK2, labelsize=8, length=0)
    ax.set_title("Expected: new capability gained against old capability lost (M1, guesses before measuring)",
                 loc="left", fontsize=9, color=INK, fontweight="bold", pad=6)
    ax.set_xlabel("Old capability lost: average retention drop (points)  →  more forgetting", fontsize=8.5, color=INK2)
    ax.set_ylabel("New capability: SB composite gain (points)", fontsize=8.5, color=INK2)
    ax.legend(loc="lower right", fontsize=7.2, frameon=False, handletextpad=0.4)
    ax.text(0.05, 1.2, "better: up and to the left", fontsize=7, color=MUTED)
    save(fig, "fig5_expected_frontier.png")


# ------------------------------------------------------------------ Figure 6: the parallel plan (lanes)
# Lane colours: dataviz default categorical slots 1, 3 and 4 (validated on white: lightness, chroma, CVD and
# normal-vision checks pass; aqua and yellow sit below 3:1 contrast, so every bar has a text label and the
# table of section 11.1 is the table view).
LANE_COL = {"gpu": "#2a78d6", "cpu": "#1baf7a", "people": "#eda100"}
PLAN = [
    ("gpu", "Mac Studio GPU: one heavy job at a time", [
        ("E0 lab readiness; M0 FULL = M0 T0", [(0.0, 0.85)]),
        ("E2 baselines: existing tests | SB-Bench, BBP", [(0.9, 1.45), (2.65, 3.0)]),
        ("Teacher: derivations, sheets, dialogues", [(1.45, 2.5)]),
        ("M0 tuning sweep (section 10.5)", [(2.5, 2.65)]),
        ("E3 knowledge stage: seed 1 | seed 2", [(3.0, 4.0), (5.0, 5.45)]),
        ("E4 skill stage: seed 1 | seed 2", [(4.0, 4.7), (5.45, 5.8)]),
        ("E5 catalogue storage (best arm, seed 1)", [(4.7, 5.0)]),
        ("T0′; M2 arms A3, A4; E8 checkpoints", [(5.8, 6.85)]),
        ("E11 increments", [(6.85, 7.45)]),
        ("E9 repairs and controls; T3, T4", [(7.6, 8.6)]),
    ]),
    ("cpu", "CPU and sandbox: Claude Code", [
        ("Registry, code graph, near-duplicates", [(0.0, 1.5)]),
        ("Public blocks; market and pricing cards", [(0.2, 2.3)]),
        ("SB-Bench and BBP items, harness", [(0.2, 2.6)]),
        ("Sandbox: worked builds, SB-A tests", [(1.2, 4.0)]),
        ("Decontamination, analysis code, OSF draft", [(1.5, 3.0)]),
        ("E6–E8 analysis as each arm finishes", [(3.6, 7.0)]),
        ("Comparison with chapter 12; report", [(7.0, 9.8)]),
    ]),
    ("people", "People: Stephane and engineers", [
        ("Open decisions; sandbox install", [(0.0, 0.6)]),
        ("SB-Bench reference answers", [(1.0, 2.8)]),
        ("About 60 worked builds", [(1.2, 3.85)]),
        ("Data reviews G1a | G1b", [(2.2, 2.75), (3.55, 4.0)]),
        ("E10 cases and written consent", [(1.0, 4.5)]),
        ("E10 pilot sessions", [(5.0, 8.6)]),
    ]),
]
GATES = [("G0", 0.85, 0), ("G1a", 2.75, 0), ("G2", 3.0, 1), ("G1b", 4.0, 0), ("G4", 4.5, 1), ("G3", 7.5, 0),
         ("G5", 9.8, 1)]


def fig6():
    weeks, lx = 10, -4.05
    rows = sum(len(items) + 1 for _, _, items in PLAN)
    rh = 0.3
    top = rows * rh + 1.2
    fig, ax = plt.subplots(figsize=(W_IN, W_IN * (top + 0.15) / (weeks - lx + 0.2)))
    ax.set_xlim(lx, weeks + 0.2)
    ax.set_ylim(-0.15, top)
    ax.axis("off")
    y_axis = rows * rh + 0.12
    for k in range(weeks + 1):
        ax.plot([k, k], [0, y_axis], color=GRID, linewidth=0.6, zorder=0)
    for k in range(weeks):
        ax.text(k + 0.5, y_axis + 0.1, str(k + 1), ha="center", va="bottom", fontsize=6.6, color=INK2)
    ax.text(-0.12, y_axis + 0.1, "Week", ha="right", va="bottom", fontsize=6.6, color=INK2)
    for name, x, lift in GATES:
        ax.plot([x, x], [0, y_axis], color=NAVY, linewidth=0.7, linestyle=(0, (2, 2)), zorder=1)
        gy = y_axis + 0.48 + lift * 0.3
        ax.plot([x, x], [y_axis, gy], color=NAVY, linewidth=0.7, linestyle=(0, (2, 2)), zorder=1)
        ax.plot(x, gy, marker="D", markersize=4.2, color=NAVY, zorder=4)
        ax.text(x + 0.12, gy, name, ha="left", va="center", fontsize=6.3, color=NAVY, fontweight="bold")
    y = rows * rh
    for lane, title, items in PLAN:
        y -= rh
        col = LANE_COL[lane]
        ax.add_patch(Rectangle((lx, y + rh * 0.28), 0.14, rh * 0.44, facecolor=col, edgecolor="none"))
        ax.add_patch(Rectangle((lx + 0.2, y + 0.02), weeks - lx - 0.1, rh - 0.04, facecolor="white",
                               edgecolor="none", zorder=3))
        ax.text(lx + 0.24, y + rh / 2, title, ha="left", va="center", fontsize=6.9, color=INK, fontweight="bold",
                zorder=4)
        for label, segs in items:
            y -= rh
            ax.text(-0.15, y + rh / 2, label, ha="right", va="center", fontsize=6.2, color=INK)
            for x0, x1 in segs:
                ax.add_patch(FancyBboxPatch((x0 + 0.015, y + rh * 0.2), x1 - x0 - 0.03, rh * 0.6,
                                            boxstyle="round,pad=0,rounding_size=0.05", facecolor=col,
                                            edgecolor="white", linewidth=0.6, zorder=2))
    save(fig, "fig6_parallel_plan.png")


if __name__ == "__main__":
    fig1()
    fig2()
    fig3()
    fig4()
    fig5()
    fig6()
