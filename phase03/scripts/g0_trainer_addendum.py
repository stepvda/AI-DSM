#!/usr/bin/env python3
"""G0 addendum (15 Nov): the training projection redone with the trainer's own speeds on the GPU.

    ~/AIDSM-SWB1/env/bin/python scripts/g0_trainer_addendum.py [--write]

G0 (13 Nov) projected the training time from the E0 timing runs (scripts/e0_timing.py: one 2,048-token sequence per
step, bf16 weights, mlx's AdamW). The study's trainer (harness/train.py) differs: float32 master copies for A1 and A4,
8 micro-batches per step with gradients summed in float32, bias-corrected AdamW. scripts/e0_trainer_check.py ran it on
synthetic rows on the GPU (queues 11 to 14, 15 Nov). This script takes, per model and arm, the latest valid GPU row of
results/E0_trainer_check.jsonl with a steady speed (from the second step on; queues 13 and 14) and redoes G0's
projection (results/G0_budget.json, scenario M1 = Qwen3-8B) with the same formula: tokens per run / speed / 3600 /
(1 - pause share).

Arms without a 30-step trainer row:
- Qwen3-8B A3 is A2 plus replay data (same adapter, same memory): its E0 speed scaled by Qwen3-8B's A2 trainer/E0 ratio.
- OLMo 3 A3 and A4 (4-bit, same code path as Qwen3-8B): their E0 speeds scaled by Qwen3-8B's trainer/E0 ratio of the
  same arm (A2's ratio for A3).
- M0 A2 to A5 keep their E0 speeds: M0 is bf16 (another code path), and its two trainer checks ran at or above E0
  (A1 steady 3,533 against 3,254; A4 6,043 over 6 steps with compilation against 5,875).
- The stretch model: A2's steady speed from queue 14 (10 steps); A3 scaled by its E0 A3/A2 ratio.

Rows without a steady speed are listed, not used: the 6-step rows of queue 11 (they include the first step's
compilation) and the stretch model's 30-step row of queue 12 (151 tok/s). Queue 12 and queue 11's Qwen3-8B A4 (503 tok/s
over 6 steps, where its 30-step run predicts about 767) both ran between 13:13 and 14:26 on 15 Nov and were 35-43%
slower than the same work before and after, with no guard pause and no swap difference (runbook 15 Nov). Prints the
table; --write adds the addendum to results/G0_record.json and keeps the figures of an earlier addendum under
"previous".
"""
import argparse
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import RESULTS, jdump, jl_read, jload, now  # noqa: E402

KEY = "addendum_trainer_speed"


def trainer_rows():
    """Latest valid GPU row per (model, arm): rows with a steady speed, and the others (listed, not used)."""
    voided = set()
    rows = jl_read(RESULTS / "E0_trainer_check.jsonl")
    for r in rows:
        for v in r.get("void") or []:
            voided.add((v["time"], v["model"], v["arm"]))
    steady, short = {}, {}
    for r in rows:
        if r.get("error") or r.get("cpu_test") or not r.get("model") or "gpu" not in str(r.get("device")):
            continue
        if (r["time"], r["model"], r["arm"]) in voided:
            continue
        (steady if r.get("tok_per_s_steady") else short)[(r["model"], r["arm"])] = r
    return steady, short


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    budget = jload(RESULTS / "G0_budget.json")
    pause, tokens = budget["pause_share"], budget["tokens_per_run"]
    base = budget["projection"]["M1 = Qwen3-8B"]
    e0 = {(r["model"], r["arm"]): r["tok_per_s"] for r in base["runs"]}
    steady, short = trainer_rows()

    def tr(m, arm):
        r = steady.get((m, arm))
        return r and (r.get("tok_per_s_steady") or r["tok_per_s"])

    ratio = {arm: tr("m1a", arm) / e0[("m1a", arm)] for arm in ("A2", "A4", "A5") if tr("m1a", arm)}
    ratio["A3"] = ratio.get("A2")

    def hours(s):
        return tokens / s / 3600 / (1 - pause)

    runs, total = [], 0.0
    for r in base["runs"]:
        m, arm, n = r["model"], r["arm"], r["runs"]
        if tr(m, arm):
            s, how = tr(m, arm), f"trainer, {steady[(m, arm)]['steps']} steps"
        elif m in ("m1a", "m2") and ratio.get(arm):
            s, how = round(e0[(m, arm)] * ratio[arm], 1), f"E0 x Qwen3-8B {'A2' if arm == 'A3' else arm} trainer/E0 ratio"
        else:
            s, how = e0[(m, arm)], "E0 (no steady trainer row)"
        h = hours(s)
        total += h * n
        runs.append({"role": r["role"], "model": m, "arm": arm, "runs": n, "tok_per_s_e0": e0[(m, arm)], "tok_per_s": s,
                     "speed": how, "hours_per_run": round(h, 1), "hours": round(h * n, 1),
                     "hours_g0": r["hours"]})

    st = steady.get(("stretch", "A2"))
    stretch = None
    if st:
        a2 = st["tok_per_s_steady"]
        ad = jload(RESULTS / "G0_record.json")["addendum_stretch_timing"]["runs"]
        a3 = round(a2 * ad["A3"]["tok_per_s"] / ad["A2"]["tok_per_s"], 1)
        h2, h3 = hours(a2), hours(a3)
        stretch = {"A2": {"tok_per_s": a2, "speed": f"trainer, {st['steps']} steps, steady", "peak_gb": st["peak_gb"],
                          "train_loss_end": st["train_loss_end"], "loss_finite": st["error"] is None,
                          "hours_per_run": round(h2, 1), "tok_per_s_e0": ad["A2"]["tok_per_s"]},
                   "A3": {"tok_per_s": a3, "speed": "trainer A2 x E0 A3/A2 ratio", "hours_per_run": round(h3, 1),
                          "tok_per_s_e0": ad["A3"]["tok_per_s"]},
                   "days_total_with_pauses": round((h2 + h3) / 24, 1),
                   "days_total_no_pauses": round((h2 + h3) * (1 - pause) / 24, 1),
                   "days_total_g0": jload(RESULTS / "G0_record.json")["addendum_stretch_timing"]["days_total_with_pauses"]}

    out = {"time": now(), "decision_ref": 3, "source": "results/E0_trainer_check.jsonl (queues 11-13, 15 Nov, GPU)",
           "pause_share": pause, "tokens_per_run": tokens,
           "trainer_vs_e0_qwen3_8b": {k: round(v, 3) for k, v in ratio.items() if k != "A3"},
           "projection_m1_qwen3_8b": {"runs": runs, "total_hours": round(total, 1), "total_days": round(total / 24, 1),
                                      "total_days_no_pauses": round(total * (1 - pause) / 24, 1),
                                      "total_hours_g0": base["total_hours"], "total_days_g0": base["total_days"]},
           "stretch": stretch,
           "rows_not_used": {f"{m}:{arm}": {"time": r["time"], "steps": r["steps"], "tok_per_s": r["tok_per_s"], "peak_gb": r["peak_gb"]}
                                   for (m, arm), r in sorted(short.items())},
           "peaks_gb_trainer": {f"{m}:{arm}": r["peak_gb"] for (m, arm), r in sorted({**short, **steady}.items())}}

    print("| Model | Arm | Runs | E0 tok/s | Trainer tok/s | Source | h per run | h | G0 h |")
    print("|---|---|---|---|---|---|---|---|---|")
    for x in runs:
        print(f"| {x['model']} | {x['arm']} | {x['runs']} | {x['tok_per_s_e0']:,.0f} | {x['tok_per_s']:,.0f} | {x['speed']} | "
              f"{x['hours_per_run']} | {x['hours']} | {x['hours_g0']} |")
    p = out["projection_m1_qwen3_8b"]
    print(f"\nTotal {p['total_hours']} h = {p['total_days']} days ({p['total_days_no_pauses']} without pauses); "
          f"G0: {p['total_hours_g0']} h = {p['total_days_g0']} days")
    if stretch:
        print(f"Stretch: A2 {stretch['A2']['tok_per_s']} tok/s -> {stretch['A2']['hours_per_run']} h, A3 "
              f"{stretch['A3']['tok_per_s']} -> {stretch['A3']['hours_per_run']} h; {stretch['days_total_with_pauses']} days "
              f"({stretch['days_total_no_pauses']} without pauses); G0 {stretch['days_total_g0']}")
    print(json.dumps(out["trainer_vs_e0_qwen3_8b"]))
    if a.write:
        rec = jload(RESULTS / "G0_record.json")
        if KEY in rec:                                   # keep the figures of the earlier addendum
            old = rec[KEY]
            out["previous"] = old.pop("previous", []) + [{
                "time": old["time"], "total_days": old["projection_m1_qwen3_8b"]["total_days"],
                "stretch_days": (old.get("stretch") or {}).get("days_total_with_pauses"),
                "stretch_a2_tok_per_s": ((old.get("stretch") or {}).get("A2") or {}).get("tok_per_s")}]
        rec[KEY] = out
        jdump(rec, RESULTS / "G0_record.json")
        print("written to results/G0_record.json", KEY)


if __name__ == "__main__":
    main()
