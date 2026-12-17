#!/usr/bin/env python3
"""Machine time of E3 and E4 at G2, from the measured data plans (17 Dec 2026).

    ~/AIDSM-SWB1/env/bin/python scripts/plan_projection.py            # print
    ~/AIDSM-SWB1/env/bin/python scripts/plan_projection.py --write    # and results/G2_plan_projection.json

G0's projection (results/G0_record.json, addendum_trainer_speed) assumed the design's budget of about 45 million
tokens per run for both stages (design 10.5 and 10.6: about 25 million knowledge and 12 million skill tokens in the
core sets, plus replay). At G2 the M0 sweep fixed the knowledge stage's length at two passes (config/training.yaml),
and the knowledge stage's data plan can be measured: harness/train.py build_plan (the --dry-run path: tokenizer only,
no weights, CPU) gives each planned run's optimizer steps, and steps x sequences per step x positions per sequence
are the positions the trainer processes. The skill stage cannot be measured before G1b; it is taken from the design
(12 million core tokens, one pass, the arm's replay share added). Speeds are G0's trainer speeds per model and arm
(tokens per second); the pause allowance is G0's (30%). Plans use no self-replay rows (M1's are generated after G2,
design Q46); the replay share, and so the run's size, is the same with them.

Numbers only: no training text.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness.common import RESULTS, jdump, jload, now, setup_env  # noqa: E402

# Planned runs (design 10.5): model role, model key, arm, seeds.
RUNS = [("M1", "m1a", "A2", 2), ("M1", "m1a", "A3", 2), ("M1", "m1a", "A4", 2), ("M1", "m1a", "A5", 1),
        ("M2", "m2", "A3", 1), ("M2", "m2", "A4", 1),
        ("M0", "m0", "A1", 1), ("M0", "m0", "A2", 1), ("M0", "m0", "A3", 1), ("M0", "m0", "A4", 1),
        ("M0", "m0", "A5", 1)]
SKILL_CORE_TOKENS = 12_000_000          # design 10.6: about 12 million tokens in the skill stage's core set


def measure(model, arm):
    import mlx.core as mx
    mx.set_default_device(mx.cpu)
    from harness import formats as F
    from harness import train as TR
    cfg = TR.RunConfig(model_key=model, arm=arm, stage="knowledge", seed=1, self_fraction=0.0).resolve()
    enc = F.Encoder(F.load_tokenizer(model), model, seq_len=cfg.seq_len)
    t0 = time.time()
    plan = TR.build_plan(cfg, enc)
    return {"epochs": cfg.epochs, "steps": plan.total_steps, "positions_per_step": cfg.step_sequences * cfg.seq_len,
            "positions": plan.total_steps * cfg.step_sequences * cfg.seq_len, "replay_share": cfg.replay_share,
            "plan_sha256": plan.manifest.get("plan_sha256"), "plan_s": round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    setup_env(offline=True)
    g0 = (jload(RESULTS / "G0_record.json", {}) or {}).get("addendum_trainer_speed") or {}
    pause = float(g0["pause_share"])
    speed = {(r["model"], r["arm"]): r for r in g0["projection_m1_qwen3_8b"]["runs"]}
    rows, tot, tot_g0 = [], {}, {}
    for role, model, arm, seeds in RUNS:
        k = measure(model, arm)
        sp = speed[(model, arm)]
        tps = float(sp["tok_per_s"])
        skill = SKILL_CORE_TOKENS / (1 - k["replay_share"])
        h_k = k["positions"] / tps / 3600 / (1 - pause)
        h_s = skill / tps / 3600 / (1 - pause)
        row = {"role": role, "model": model, "arm": arm, "seeds": seeds, "knowledge": k,
               "skill_tokens_design": round(skill), "tok_per_s": tps, "hours_knowledge_per_run": round(h_k, 1),
               "hours_skill_per_run": round(h_s, 1), "hours_per_run": round(h_k + h_s, 1),
               "hours": round((h_k + h_s) * seeds, 1), "hours_g0": sp["hours"]}
        rows.append(row)
        tot[role] = tot.get(role, 0.0) + row["hours"]
        tot_g0[role] = tot_g0.get(role, 0.0) + float(sp["hours"])
        print(f"{role} {model} {arm} x{seeds}: knowledge {k['epochs']} passes, {k['steps']:,} steps, "
              f"{k['positions'] / 1e6:.1f}M positions; skill ~{skill / 1e6:.1f}M (design); {tps:g} tok/s; "
              f"{row['hours_per_run']} h per run ({row['hours']} h; G0 {sp['hours']} h) [plan {k['plan_s']} s]",
              flush=True)
    days = {r: round(h / 24, 1) for r, h in tot.items()}
    days_g0 = {r: round(h / 24, 1) for r, h in tot_g0.items()}
    out = {"time": now(), "source": "scripts/plan_projection.py (data plans measured; skill stage from the design)",
           "pause_share": pause, "skill_core_tokens": SKILL_CORE_TOKENS, "runs": rows, "days_by_role": days,
           "days_total": round(sum(tot.values()) / 24, 1), "days_by_role_g0": days_g0,
           "days_total_g0": round(sum(tot_g0.values()) / 24, 1)}
    print(json.dumps({k: out[k] for k in ("days_by_role", "days_total", "days_by_role_g0", "days_total_g0")}))
    if a.write:
        jdump(out, RESULTS / "G2_plan_projection.json")
        print("wrote results/G2_plan_projection.json")


if __name__ == "__main__":
    main()
