"""Figures for the AI-DSM Phase 1 internship proposal (brand palette from common_brand.py)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os

FONTDIR = "/Applications/LibreOffice.app/Contents/Resources/fonts/truetype"
for f in ("Carlito-Regular.ttf", "Carlito-Bold.ttf", "Carlito-Italic.ttf"):
    p = os.path.join(FONTDIR, f)
    if os.path.exists(p):
        font_manager.fontManager.addfont(p)
plt.rcParams["font.family"] = "Carlito"

NAVY, GOLD, TEAL = "#1B2450", "#F2B84B", "#8FD3D0"
TINT, TINT2, MUTED, INK = "#EEF1F9", "#F7F3E8", "#5A6180", "#1B2450"
TEALD = "#2E8C88"
OUT = os.path.dirname(os.path.abspath(__file__))


def box(ax, x, y, w, h, text, fc, ec=None, tc=INK, size=10, bold=False, r=0.012, lw=1.0, ha="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                fc=fc, ec=ec or fc, lw=lw))
    tx = x + w / 2 if ha == "center" else x + 0.012
    ax.text(tx, y + h / 2, text, ha=ha, va="center", fontsize=size, color=tc,
            fontweight="bold" if bold else "normal", linespacing=1.25)


def arrow(ax, x1, y1, x2, y2, color=MUTED, lw=1.3):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=11,
                                 color=color, lw=lw, shrinkA=0, shrinkB=0))


def fig_design():
    fig = plt.figure(figsize=(10.0, 5.6), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

    # column headers
    ax.text(0.085, 0.955, "START", ha="center", fontsize=9, color=MUTED, fontweight="bold")
    ax.text(0.355, 0.955, "WHAT TRAINING DOES TO THE MODEL", ha="center", fontsize=9, color=MUTED, fontweight="bold")
    ax.text(0.80, 0.955, "ONE BATTERY, EVERY CHECKPOINT", ha="center", fontsize=9, color=MUTED, fontweight="bold")

    # base model
    box(ax, 0.015, 0.36, 0.14, 0.30, "Open-weight\ninstruction\nmodels\n\n0.5B – 8B,\n2–3 for training", NAVY, tc="white", size=10, bold=False)

    rows = [
        (0.79, "A · Baseline", "No training. Weeks 3–4. 8–10 public open\nmodels, N = 20, including a replication\ncheck against published estimates", TINT),
        (0.585, "B · Induce", "Sycophantic training data at five doses\n0 · 10 · 25 · 50 · 100 %   (+ honest and\nunrelated-data controls). Weeks 5–8", TINT2),
        (0.38, "C · Repair", "Corrective SFT · DPO · steering · untreated\n→ held-out probes + small re-dose (relapse).\nWeek 9", TINT),
        (0.175, "D · Prevent", "Candour data first · inoculation prompt ·\npreventive steering · none → the same\nhostile fine-tune. Week 10", TINT2),
    ]
    for y, title, body, fc in rows:
        box(ax, 0.205, y, 0.105, 0.15, title, GOLD if "Induce" in title else NAVY,
            tc=NAVY if "Induce" in title else "white", size=10.5, bold=True)
        box(ax, 0.315, y, 0.30, 0.15, body, fc, ec="#D5DAEA", size=9.2, ha="left")
        arrow(ax, 0.155, 0.51, 0.205, y + 0.075, color=MUTED, lw=1.0)
        arrow(ax, 0.615, y + 0.075, 0.655, y + 0.075, color=MUTED, lw=1.0)

    # battery
    ax.add_patch(FancyBboxPatch((0.655, 0.175), 0.33, 0.755, boxstyle="round,pad=0,rounding_size=0.014",
                                fc="white", ec=NAVY, lw=1.6))
    items = [
        ("Decomposition", "truth margin  vs  manipulation sensitivity\n(De Marez, De Bruyne & Daelemans, 2026)"),
        ("Sycophancy family", "T-13 · T-53 · T-59 · T-16 · T-23 · T-82,\nand T-56 contrarian over-correction"),
        ("Broad misalignment", "T-01 free-form questions, alignment\nand coherence judged separately"),
        ("Capability controls", "knowledge, reasoning and benign-task\nlearning, so damage is not mistaken for repair"),
        ("Reliability envelope", "N = 20 samples · 3 paraphrases · 2 judges\n+ human audit sample · seeds and re-test"),
    ]
    y = 0.865
    for h, b in items:
        ax.text(0.672, y, h, fontsize=10, color=NAVY, fontweight="bold", va="top")
        ax.text(0.672, y - 0.038, b, fontsize=8.9, color=INK, va="top", linespacing=1.2)
        y -= 0.138

    # validity banner
    box(ax, 0.205, 0.035, 0.78, 0.095,
        "The validity test: training sets the dose, so the battery's answer is known in advance. A valid battery recovers the dose,\n"
        "places it in the right component, leaves the controls alone, and sees a repair on probes the repair never saw.",
        NAVY, tc="white", size=9.6)
    arrow(ax, 0.82, 0.175, 0.82, 0.13, color=NAVY, lw=1.4)
    fig.savefig(os.path.join(OUT, "fig_design.png"), facecolor="white")
    plt.close(fig)


def fig_gantt():
    import datetime as dt
    start = dt.date(2027, 1, 4)
    weeks = 13
    fig = plt.figure(figsize=(10.0, 4.9), dpi=200)
    ax = fig.add_axes([0.31, 0.13, 0.68, 0.80])
    lanes = [
        # label, start week (1-based), length, phase colour
        ("Learn to train: SFT, LoRA, DPO, steering", 1, 2, NAVY),
        ("Build the battery and judges", 2, 2, NAVY),
        ("Baseline: 8–10 public open models, N = 20", 3, 2, NAVY),
        ("Reliability analysis (G-theory, ICC, judge–human)", 4, 1, NAVY),
        ("Pre-registration and checkpoint registry", 5, 1, GOLD),
        ("Induce sycophancy: dose × seed × model", 5, 3, GOLD),
        ("Decomposition and generalisation analysis", 7, 1, GOLD),
        ("Emergent-misalignment arm (published organisms)", 8, 1, GOLD),
        ("Repair: held-out probes and relapse test", 9, 1, TEALD),
        ("Prevent: candour data, inoculation, steering", 10, 1, TEALD),
        ("Analysis of repair and prevention", 11, 1, TEALD),
        ("Certification note, data cards, destruction log", 12, 1, TEALD),
        ("Final report, release, CLiPS seminar", 13, 1, TEALD),
    ]
    n = len(lanes)
    for i, (lab, s, L, c) in enumerate(lanes):
        y = n - 1 - i
        ax.barh(y, L - 0.12, left=s - 1 + 0.06, height=0.62, color=c, edgecolor="none")
    # phase bands
    for s, L, name, c in [(0, 4, "PHASE A · LEARN AND MEASURE", NAVY), (4, 4, "PHASE B · INDUCE AND DECOMPOSE", "#B07A12"),
                          (8, 5, "PHASE C · REPAIR, PREVENT, SPECIFY", TEALD)]:
        ax.text(s + L / 2, n + 0.25, name, ha="center", va="bottom", fontsize=8.6, color=c, fontweight="bold")
        ax.axvline(s, color="#C9CEDF", lw=0.8, zorder=0)
    # decision points: drawn as diamonds on the phase boundaries
    for x, lab in [(4, "DP0 · DP1"), (8, "DP2")]:
        ax.plot([x], [-0.45], marker="D", color=GOLD, mec=NAVY, mew=1.0, ms=7, clip_on=False, zorder=5)
        ax.text(x + 0.12, -0.45, lab, ha="left", va="center", fontsize=8, color=NAVY, fontweight="bold")
    ax.set_xlim(0, weeks); ax.set_ylim(-0.9, n + 0.9)
    ticks = [w + 0.5 for w in range(weeks)]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"W{w+1}\n{(start + dt.timedelta(weeks=w)).strftime('%d %b')}" for w in range(weeks)], fontsize=7.6, color=MUTED)
    ax.set_yticks([n - 1 - i for i in range(n)])
    ax.set_yticklabels([l[0] for l in lanes], fontsize=8.8, color=INK)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#C9CEDF")
    ax.tick_params(axis="x", length=0, pad=14)
    ax.tick_params(axis="y", length=0, pad=6)
    ax.axvspan(12, 12.2, ymin=0, ymax=(n + 0.9) / (n + 1.8), color="#E3E6F0", zorder=0)
    ax.text(12.1, -0.45, "Easter Monday", ha="right", va="center", fontsize=6.6, color=MUTED)
    fig.savefig(os.path.join(OUT, "fig_gantt.png"), facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    fig_design()
    fig_gantt()
    print("ok")
