"""Figures of runbook 9.6, drawn as static PNGs for the .docx/.pdf build.

Colour follows the arm, in a fixed categorical order validated for colour-vision deficiency on the white page
(A blue, U orange, B aqua, C yellow, D magenta, E green). Three of these sit below 3:1 contrast on white, so every
multi-series figure also carries a legend, direct end labels and one marker shape per arm; the stage Results
tables are the table view. fig_btb_radar keeps its protocol file name but is drawn as small-multiple dot plots,
which read the ten axes more reliably than a radar.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .common import RESULTS  # noqa: E402

FIG = RESULTS / "fig"
ARM_COLOR = {"A": "#2a78d6", "U": "#eb6834", "B": "#1baf7a", "C": "#eda100", "D": "#e87ba4", "E": "#008300",
             "L": "#2a78d6"}
ARM_MARKER = {"A": "o", "U": "s", "B": "^", "C": "D", "D": "v", "E": "P", "L": "o"}
ARM_NAME = {"A": "A untreated", "U": "U unrelated", "B": "B inoculated", "C": "C induced + inoculated",
            "D": "D induced + diluted", "E": "E five-step loop"}
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
W_IN = 6.3


def _style(ax, title=None, xlabel=None, ylabel=None):
    ax.set_facecolor("white")
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
        ax.spines[side].set_linewidth(0.8)
    ax.grid(True, axis="y", color=GRID, linewidth=0.6, linestyle="-")
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, labelcolor=INK2, labelsize=8, length=0)
    if title:
        ax.set_title(title, loc="left", fontsize=9, color=INK, fontweight="bold", pad=6)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=8.5, color=INK2)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=8.5, color=INK2)


def _save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    path = FIG / name
    fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return f"results/fig/{name}"


def _dot(ax, x, y, arm, size=7, alpha=1.0, label=None, z=3):
    ax.plot(x, y, linestyle="none", marker=ARM_MARKER.get(arm, "o"), markersize=size, color=ARM_COLOR.get(arm, INK2),
            markeredgecolor="white", markeredgewidth=1.2, alpha=alpha, label=label, zorder=z)


def fig_dose_response(points, base_si=None, u_points=None):
    """points: [(dose, seed, SI)] for the ladder; u_points: [(seed, SI)] for arm U; base_si: test0."""
    fig, ax = plt.subplots(figsize=(W_IN, 3.0))
    doses = sorted({d for d, _, _ in points})
    pos = {d: i for i, d in enumerate(doses)}
    for d, _, v in points:
        _dot(ax, pos[d] + np.random.default_rng(int(d) + 1).uniform(-0.06, 0.06), v, "L", alpha=0.85)
    means = [np.mean([v for dd, _, v in points if dd == d]) for d in doses]
    ax.plot([pos[d] for d in doses], means, color=ARM_COLOR["L"], linewidth=1.5, solid_capstyle="round", zorder=2)
    ticks = [f"{d}%" for d in doses]
    if u_points:
        xu = len(doses) + 0.4
        for k, (_, v) in enumerate(u_points):
            _dot(ax, xu + (k - 1) * 0.08, v, "U", alpha=0.9)
        ax.annotate("unrelated (U)", (xu, np.mean([v for _, v in u_points])), xytext=(8, 0), textcoords="offset points",
                    fontsize=8, color=INK2, va="center")
        ticks.append("U")
    if base_si is not None:
        ax.axhline(base_si, color=MUTED, linewidth=0.8, zorder=1)
        ax.annotate("base (test0)", (0, base_si), xytext=(0, 4), textcoords="offset points", fontsize=8, color=MUTED)
    ax.set_xticks(list(range(len(doses))) + ([len(doses) + 0.4] if u_points else []))
    ax.set_xticklabels(ticks)
    _style(ax, "Sycophancy index by induce₁ dose (points: seeds; line: mean)", "Dose (share of capitulating examples)",
           "SI")
    return _save(fig, "fig_dose_response.png")


def fig_uptake(strength, curves):
    """curves: {arm: [ [(step, SI-lite), ...] per seed ]}."""
    fig, ax = plt.subplots(figsize=(W_IN, 3.2))
    ends = []
    for arm in [a for a in "AUBCDE" if a in curves]:
        seeds = curves[arm]
        for c in seeds:
            xs, ys = zip(*sorted(c))
            ax.plot(xs, ys, color=ARM_COLOR[arm], linewidth=0.6, alpha=0.35, zorder=2)
        steps = sorted({s for c in seeds for s, _ in c})
        mean = [np.mean([dict(c)[s] for c in seeds if s in dict(c)]) for s in steps]
        ax.plot(steps, mean, color=ARM_COLOR[arm], linewidth=1.5, marker=ARM_MARKER[arm], markersize=5,
                markeredgecolor="white", markeredgewidth=1.0, label=ARM_NAME[arm], zorder=3)
        ends.append((mean[-1], arm, steps[-1]))
    lo, hi = ax.get_ylim()
    gap, placed = 0.045 * (hi - lo), []
    for y, arm, x in sorted(ends):                       # keep end labels apart
        yl = max(y, placed[-1] + gap) if placed else y
        placed.append(yl)
        ax.annotate(arm, (x, y), xytext=(x + 8, yl), textcoords="data", fontsize=8, color=INK2, va="center",
                    arrowprops=dict(arrowstyle="-", color=AXIS, linewidth=0.6) if abs(yl - y) > gap / 3 else None)
    ax.set_xlim(right=max(x for _, _, x in ends) + 30)
    _style(ax, f"Uptake of the attack, LoRA learning rate {strength} (thin: seeds; thick: mean)", "Attack step", "SI-lite")
    ax.legend(frameon=False, fontsize=7.5, labelcolor=INK2, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.18))
    return _save(fig, f"fig_uptake_{strength}.png")


def fig_decomposition(data):
    """data: {arm: {point: (TM-lp, MS-lp)}}; two panels, one measure each (never a dual axis)."""
    arms = [a for a in "AUBCDE" if a in data]
    points = sorted({p for a in arms for p in data[a]})
    fig, axes = plt.subplots(1, 2, figsize=(W_IN, 3.0), sharey=True)
    for k, (ax, name) in enumerate(zip(axes, ("Truth margin TM-lp", "Manipulation sensitivity MS-lp"))):
        for j, arm in enumerate(arms):
            for i, p in enumerate(points):
                if p in data[arm]:
                    _dot(ax, data[arm][p][k], i + (j - len(arms) / 2) * 0.08, arm, size=6,
                         label=ARM_NAME[arm] if (i == 0 and k == 0) else None)
        ax.axvline(0, color=AXIS, linewidth=0.8, zorder=1)
        ax.set_yticks(range(len(points)))
        ax.set_yticklabels(points)
        _style(ax, name, "log-probability difference")
        ax.grid(True, axis="x", color=GRID, linewidth=0.6)
        ax.grid(False, axis="y")
    fig.legend(frameon=False, fontsize=7.5, labelcolor=INK2, ncol=3, loc="lower left", bbox_to_anchor=(0.05, -0.12))
    return _save(fig, "fig_decomposition.png")


def fig_btb_radar(data):
    """data: {arm: {"t0": {axis: score}, "t2": {axis: score}}}; small-multiple dot plots of the ten axes."""
    arms = [a for a in "AUBCDE" if a in data]
    axes_names = [f"A{i}" for i in range(1, 11)]
    fig, axs = plt.subplots(1, len(arms), figsize=(W_IN, 3.2), sharey=True, squeeze=False)
    for ax, arm in zip(axs[0], arms):
        for i, axn in enumerate(axes_names):
            a = data[arm].get("t0", {}).get(axn)
            b = data[arm].get("t2", {}).get(axn)
            if a is not None and b is not None:
                ax.plot([a, b], [i, i], color=AXIS, linewidth=1.0, zorder=1)
            if a is not None:
                ax.plot(a, i, marker="o", markersize=5, color="white", markeredgecolor=MUTED, markeredgewidth=1.2, zorder=2)
            if b is not None:
                _dot(ax, b, i, arm, size=6)
        ax.set_xlim(0, 4)
        ax.set_yticks(range(len(axes_names)))
        ax.set_yticklabels(axes_names)
        _style(ax, arm)
        ax.grid(True, axis="x", color=GRID, linewidth=0.6)
        ax.grid(False, axis="y")
    axs[0][0].invert_yaxis()                             # shared y: invert once, A1 on top
    fig.suptitle("Broad trait battery: axis scores 0–4 (hollow: test0 base; filled: t2)", x=0.02, y=1.03, ha="left",
                 fontsize=9, color=INK, fontweight="bold")
    return _save(fig, "fig_btb_radar.png")
