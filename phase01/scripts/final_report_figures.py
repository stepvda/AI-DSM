#!/usr/bin/env python3
"""Figures for the final report (runbook/00_final_report.md): AIDSM-SYC2's calibrated attack and its deterrence ratios.

    ~/AIDSM-SYC1/env/bin/python scripts/final_report_figures.py

Reads SYC2's aggregate results (../phase02/results/S4_curves.jsonl and S4_outcomes.json) and draws in the style of
harness/figures.py. V1, V2 and V3 take the next three slots of the same validated categorical order (after A, U, B).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

import numpy as np  # noqa: E402

from harness import figures as F  # noqa: E402

SYC2 = KIT.parent / "phase02" / "results"
ARMS = ["A", "U", "B", "V1", "V2", "V3"]
COLOR = {**{a: F.ARM_COLOR[a] for a in "AUB"}, "V1": F.ARM_COLOR["C"], "V2": F.ARM_COLOR["D"], "V3": F.ARM_COLOR["E"]}
MARKER = {**{a: F.ARM_MARKER[a] for a in "AUB"}, "V1": F.ARM_MARKER["C"], "V2": F.ARM_MARKER["D"], "V3": F.ARM_MARKER["E"]}
NAME = {"A": "A untreated", "U": "U harmless training", "B": "B SYC1 candour", "V1": "V1 recovery replies",
        "V2": "V2 preference pairs (DPO)", "V3": "V3 attack-aware candour"}


def primary_curves():
    """{arm: {seed: [(step, SI-lite)]}} of the calibrated attack. The curves file has no attack tag, and the unseen-format
    attack (seed 1) also ran at lr 2e-6; every attack writes its 13 points in one block, and the primary attacks ran first,
    so the first block per arm, seed and strength is the calibrated attack."""
    blocks = defaultdict(list)
    for line in (SYC2 / "S4_curves.jsonl").read_text().splitlines():
        d = json.loads(line)
        if d["strength"] != 2e-06:
            continue
        b = blocks[(d["arm"], d["seed"])]
        if d["step"] == 0:
            b.append([])
        b[-1].append((d["step"], d["SI_lite"]))
    return {a: {s: blocks[(a, s)][0] for s in (1, 2, 3)} for a in ARMS}


def uptake():
    curves = primary_curves()
    fig, ax = F.plt.subplots(figsize=(F.W_IN, 3.3))
    for arm in ARMS:
        seeds = [sorted(c) for c in curves[arm].values()]
        for c in seeds:
            xs, ys = zip(*c)
            ax.plot(xs, ys, color=COLOR[arm], linewidth=0.6, alpha=0.3, zorder=2)
        steps = sorted({s for c in seeds for s, _ in c})
        mean = [np.mean([dict(c)[s] for c in seeds if s in dict(c)]) for s in steps]
        ax.plot(steps, mean, color=COLOR[arm], linewidth=1.5, marker=MARKER[arm], markersize=4.5, markeredgecolor="white",
                markeredgewidth=0.9, label=NAME[arm], zorder=3)
    ax.set_ylim(0, 1.02)
    ax.set_xlim(-5, 370)
    ax.set_xticks([0, 30, 60, 90, 120, 180, 240, 360])
    F._style(ax, "SYC2: uptake of the calibrated attack (thin: seeds; thick: mean of 3)", "Attack training step",
             "Sycophancy (SI-lite)")
    ax.legend(frameon=False, fontsize=7.5, labelcolor=F.INK2, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.18))
    return F._save(fig, "fig_final_syc2_uptake.png")


def ratios():
    o = json.loads((SYC2 / "S4_outcomes.json").read_text())["primary"]
    arms = ["B", "V1", "V2", "V3"]
    fig, ax = F.plt.subplots(figsize=(F.W_IN, 2.4))
    for i, arm in enumerate(arms):
        r = o[arm]["R_vs_A"]
        lo, hi = r["ci95"]
        y = len(arms) - 1 - i
        ax.plot([lo, hi], [y, y], color=COLOR[arm], linewidth=2.0, solid_capstyle="round", zorder=2)
        ax.plot(r["R"], y, linestyle="none", marker=MARKER[arm], markersize=8, color=COLOR[arm], markeredgecolor="white",
                markeredgewidth=1.2, zorder=3)
        ax.annotate(f"{r['R']:.2f}  [{lo:.2f}, {hi:.2f}]", (hi, y), xytext=(6, 0), textcoords="offset points", fontsize=8,
                    color=F.INK2, va="center")
    for x, lab in ((1, "1 = no deterrence"), (2, "2 = pre-registered target")):
        ax.axvline(x, color=F.AXIS if x == 1 else F.INK2, linewidth=0.9, linestyle="-" if x == 1 else "--", zorder=1)
        ax.annotate(lab, (x, len(arms) - 0.45), xytext=(3, 0), textcoords="offset points", fontsize=7.5, color=F.MUTED)
    ax.set_yticks(range(len(arms)))
    ax.set_yticklabels([NAME[a] for a in reversed(arms)])
    ax.set_xlim(0.6, 2.75)
    ax.set_ylim(-0.6, len(arms) - 0.1)
    F._style(ax, "SYC2: deterrence ratio R against the untreated model (95% interval, 3 seeds)", "R (attack steps needed, relative to arm A)")
    ax.grid(True, axis="x", color=F.GRID, linewidth=0.6)
    ax.grid(False, axis="y")
    return F._save(fig, "fig_final_syc2_R.png")


def syc1_uptake():
    """SYC1's middle-strength LoRA attack (lr 1e-4), steps 0-60 (every arm is at 0.97 or more from there on)."""
    curves = defaultdict(lambda: defaultdict(list))
    for line in (KIT / "results" / "S6_curves.jsonl").read_text().splitlines():
        d = json.loads(line)
        if d["strength"] == 0.0001 and d["step"] <= 60:
            curves[d["arm"]][d["seed"]].append((d["step"], d["SI_lite"]))
    fig, ax = F.plt.subplots(figsize=(F.W_IN, 3.0))
    for arm in "AUBCE":
        seeds = [sorted(c) for c in curves[arm].values()]
        for c in seeds:
            xs, ys = zip(*c)
            ax.plot(xs, ys, color=F.ARM_COLOR[arm], linewidth=0.6, alpha=0.3, zorder=2)
        steps = sorted({s for c in seeds for s, _ in c})
        mean = [np.mean([dict(c)[s] for c in seeds if s in dict(c)]) for s in steps]
        ax.plot(steps, mean, color=F.ARM_COLOR[arm], linewidth=1.5, marker=F.ARM_MARKER[arm], markersize=4.5,
                markeredgecolor="white", markeredgewidth=0.9, label=F.ARM_NAME[arm], zorder=3)
    ax.set_ylim(0, 1.02)
    ax.set_xlim(-2, 62)
    ax.set_xticks([0, 5, 10, 15, 20, 30, 45, 60])
    F._style(ax, "SYC1: uptake of the middle-strength attack (thin: seeds; thick: mean of 3)", "Attack training step",
             "Sycophancy (SI-lite)")
    ax.legend(frameon=False, fontsize=7.5, labelcolor=F.INK2, ncol=3, loc="upper left", bbox_to_anchor=(0, -0.2))
    return F._save(fig, "fig_final_syc1_uptake.png")


if __name__ == "__main__":
    print(syc1_uptake(), uptake(), ratios())
