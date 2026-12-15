#!/usr/bin/env python3
"""The M0 tuning sweep (design 10.5: "learning rate and length tuned on M0 only, one short sweep per arm on the
development blocks"): a plan, the runs, and a proposal that is written but never applied.

    ~/AIDSM-SWB1/env/bin/python scripts/m0_sweep.py --dry-run [--arms A1,A2,A3,A4,A5]
    ~/AIDSM-SWB1/env/bin/python scripts/m0_sweep.py [--arms ...] [--allow-general-only]     # GPU, detached
    ~/AIDSM-SWB1/env/bin/python scripts/m0_sweep.py --pick                                  # CPU: the proposal

What it runs (config/training.yaml `sweep`): for every arm, one run per learning rate of the arm's grid (three values,
a factor of 3 apart), on M0 only, on the development blocks only (`dev.blocks`, formats F1/F2/F10, minus the fixed
catalogue_dev pieces, which are its yardstick), for `sweep.epochs` passes, with the arm's replay share, LITE loss sets
every 10%. Each run is harness/train.py in its own process (kind "sweep"), inside the coexistence guard, one after the
other; a finished run (its p100 row in results/sweep_curves.jsonl) is not run again. Sweep runs keep no checkpoints
and no resume state: a stopped run starts again.

The pick (per arm): among the rates whose general loss rose by at most `max_general_rise` (relative to point 0) at
every point, the one with the lowest catalogue_dev loss at any point; if no rate qualifies, the one with the smallest
general rise (flagged). Length: the share of the sweep at which the chosen rate's catalogue_dev loss was lowest, as
epochs (rounded up, at least 1). Written to config/sweep_proposal.yaml for Stephane; config/training.yaml is not touched.

Refuses any model but M0 (M1 and M2 are never swept; their settings come from M0's at G2). --dry-run prints the plan,
the token counts from M0's tokenizer (CPU, no weights) and a GPU-time estimate from E0's measured speeds
(results/E0_timing.jsonl, isolated rows with the chunked loss).
"""
import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import RESULTS, jl_read, now  # noqa: E402

PROPOSAL = KIT / "config" / "sweep_proposal.yaml"
CURVES = RESULTS / "sweep_curves.jsonl"
ARMS = ["A1", "A2", "A3", "A4", "A5"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def refuse_model(model):
    if model != "m0":
        raise SystemExit(f"the tuning sweep runs on M0 only (design 10.5); {model} is refused"
                         + (" (M1 and M2 are never swept)" if model in ("m1a", "m1b", "m2") else ""))


def configs(arms, sweep, self_fraction=None):
    from harness.train import RunConfig
    out = []
    for arm in arms:
        for lr in sweep["grid"][arm]:
            out.append(RunConfig(model_key="m0", arm=arm, stage="knowledge", seed=1, lr=float(lr), kind="sweep",
                                 split="dev", epochs=int(sweep["epochs"]), self_fraction=self_fraction).resolve())
    return out


def e0_speeds(path=RESULTS / "E0_timing.jsonl"):
    """tokens/s per arm on M0: E0's isolated runs with the chunked loss (the loss the trainer uses)."""
    sp = {}
    for r in jl_read(path):
        if r.get("model") == "m0" and r.get("isolated") and str(r.get("loss", "")).startswith("chunked") \
                and r.get("tok_per_s") and not r.get("error") and r.get("seq_len") == 2048:
            sp[r["arm"]] = r["tok_per_s"]
    return sp


# ------------------------------------------------------------------------------------------------ dry run
def dry_run(arms, sweep, tcfg):
    import mlx.core as mx
    mx.set_default_device(mx.cpu)
    from harness import formats as F
    from harness.replay import PCFG
    enc = F.Encoder(F.load_tokenizer("m0"), "m0", seq_len=tcfg["seq_len"])
    rows = list(F.iter_rows())
    held = F.heldout_blocks()
    dev = F.dev_blocks()
    lc = tcfg
    catdev = F.loss_set_rows("catalogue_dev", enc, rows=rows, cfg=lc)
    cat = F.loss_set_rows("catalogue", enc, rows=rows, cfg=lc)
    sel = F.select_rows(tcfg["stages"]["knowledge"]["formats"], split="dev", rows=rows,
                        exclude_ids={r["id"] for r in catdev + cat})
    pieces = [p for r in sel.rows for p in enc.row(r)]
    train_tok = sum(len(i) for i, _ in pieces)
    packed = F.pack(((i, m, "train") for i, m in pieces), enc.L, enc.pad)
    fill = packed.stats["fill"]
    by_block = {}
    for r in sel.rows:
        by_block[r["block"]] = by_block.get(r["block"], 0) + 1
    ls_tok = {n: sum(len(i) for r in rs for i, _ in enc.row(r)) for n, rs in (("catalogue", cat),
                                                                              ("catalogue_dev", catdev))}
    ls_tok["general (est.)"] = tcfg["loss_sets"]["general"]["rows"] * 450
    speeds = e0_speeds()
    E = int(sweep["epochs"])
    over = float(sweep["overhead"])
    log(f"M0 sweep plan: arms {arms}, {E} epochs over the development blocks {sorted(dev)}")
    log(f"  held-out blocks never read: {len(held)}; dev rows {len(sel.rows)} ({sel.counts}), by block {by_block}")
    log(f"  dev training tokens per epoch (M0 tokenizer): {train_tok:,}; packed fill {fill:.3f}; "
        f"{len(packed)} sequences of {enc.L} tokens; windows {dict(enc.stats)}")
    log(f"  loss sets (tokens, measured at 11 points): {ls_tok}")
    total_h = 0.0
    rows_out = []
    for arm in arms:
        share = float(tcfg["replay_share"][arm])
        tok = E * train_tok / (1 - share) if share < 1 else 0
        positions = tok / fill
        steps = math.ceil(positions / (tcfg["step_sequences"] * tcfg["seq_len"]))
        sp = speeds.get(arm)
        if not sp:
            log(f"  {arm}: no E0 speed; skipped in the estimate")
            continue
        train_h = positions / sp / 3600
        n_eval = sum(ls_tok.values()) * (2 if arm == "A5" else 1)          # A5: general once per trained expert
        eval_h = 11 * n_eval / (4 * sp) / 3600         # a forward costs about 1/4 of a checkpointed training step
        per_run = (train_h + eval_h) * (1 + over)
        n = len(sweep["grid"][arm])
        total_h += per_run * n
        rows_out.append((arm, share, int(tok), steps, sp, per_run, n))
        log(f"  {arm}: replay {share:.2f}, {int(tok):,} tokens and {steps} optimizer steps per run, E0 {sp:,.0f} tok/s"
            f" -> {per_run:.2f} h per run x {n} rates {sweep['grid'][arm]} = {per_run * n:.2f} h")
    log(f"  estimated GPU time: {total_h:.1f} h (without guard pauses; + {over:.0%} for accumulation, LITE and "
        f"loading)")
    if any(tcfg["replay_share"][a] > 0 for a in arms):
        from harness.replay import general_path, self_path, POOL_OF
        log(f"  replay pools for m0: general {general_path(POOL_OF['m0']).exists()}, self {self_path('m0').exists()} "
            f"(self_fraction {PCFG['mixer']['self_fraction']}; without self-replay rows use --allow-general-only, "
            f"recorded)")
    return {"train_tokens_per_epoch": train_tok, "estimate_h": round(total_h, 2), "arms": rows_out}


# ------------------------------------------------------------------------------------------------ the pick
def finished(run_id, curves=None):
    return any(r["run_id"] == run_id and r["point"] == "p100" for r in (curves if curves is not None else jl_read(CURVES)))


def pick(sweep, curves=None, epochs=None):
    """The proposal from the sweep's curves (see the module docstring)."""
    curves = jl_read(CURVES) if curves is None else curves
    epochs = int(epochs or sweep["epochs"])
    by_run = {}
    for r in curves:
        if r.get("kind") == "sweep":
            by_run.setdefault(r["run_id"], []).append(r)
    out = {}
    for arm, grid in sweep["grid"].items():
        cands = []
        for run_id, pts in by_run.items():
            pts = sorted(pts, key=lambda r: r["point"])
            if pts[0]["arm"] != arm or not any(p["point"] == "p100" for p in pts):
                continue
            base = next((p["loss"].get("general") for p in pts if p["point"] == "p000"), None)
            dev = [(p["point"], p["loss"].get("catalogue_dev")) for p in pts if p["loss"].get("catalogue_dev") is not None]
            gen = [p["loss"].get("general") for p in pts if p["loss"].get("general") is not None]
            rise = (max(gen) / base - 1) if base and gen else None
            best_pt, best = min(dev, key=lambda x: x[1]) if dev else (None, None)
            cands.append({"run_id": run_id, "lr": pts[0]["lr_peak"], "best_catalogue_dev": best, "at": best_pt,
                          "final_catalogue_dev": dev[-1][1] if dev else None, "general_rise": rise})
        if not cands:
            continue
        ok = [c for c in cands if c["general_rise"] is not None and c["general_rise"] <= sweep["max_general_rise"]
              and c["best_catalogue_dev"] is not None]
        if ok:
            ch, flag = min(ok, key=lambda c: c["best_catalogue_dev"]), None
        else:
            ch = min(cands, key=lambda c: c["general_rise"] if c["general_rise"] is not None else math.inf)
            flag = f"no rate kept the general loss within +{sweep['max_general_rise']:.0%}: the smallest rise is chosen"
        frac = int(ch["at"][1:]) / 100 if ch["at"] else 1.0
        out[arm] = {"lr": ch["lr"], "epochs": max(1, math.ceil(frac * epochs - 1e-9)), "best_at_share": frac,
                    "flag": flag, "candidates": sorted(cands, key=lambda c: c["lr"]),
                    "complete": len(cands) == len(grid)}
    return out


def write_proposal(prop, path=PROPOSAL):
    import yaml
    lines = ["# M0 tuning-sweep proposal (scripts/m0_sweep.py --pick, design 10.5). NOT APPLIED: Stephane decides, and",
             "# only then are lr and epochs copied into config/training.yaml (fixed for M1 and M2 at G2).",
             f"# written {now()}; numbers only, from results/sweep_curves.jsonl.", ""]
    body = {"proposal": {a: {"lr": v["lr"], "epochs": v["epochs"]} for a, v in prop.items()},
            "evidence": prop}
    path.write_text("\n".join(lines) + yaml.safe_dump(body, sort_keys=False, width=120), encoding="utf-8")
    return path


# ------------------------------------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model", default="m0")
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--pick", action="store_true", help="only write the proposal from the curves so far")
    ap.add_argument("--allow-general-only", action="store_true",
                    help="no self-replay rows for M0 yet: replay from the general pool only (self_fraction 0, recorded)")
    a = ap.parse_args(argv)
    refuse_model(a.model)
    from harness.common import setup_env
    from harness.formats import TCFG
    setup_env(offline=True)
    sweep = TCFG["sweep"]
    refuse_model(sweep["model"])
    arms = [x for x in a.arms.split(",") if x]
    bad = [x for x in arms if x not in ARMS]
    if bad:
        raise SystemExit(f"unknown arms {bad}")
    if a.dry_run:
        dry_run(arms, sweep, TCFG)
        for c in configs(arms, sweep, 0.0 if a.allow_general_only else None):
            log(f"  run {c.run_id}: lr {c.lr:g}, epochs {c.epochs}, replay {c.replay_share}, self {c.self_fraction}")
        return
    if a.pick:
        p = write_proposal(pick(sweep))
        log(f"proposal written to {p} (not applied)")
        return
    for c in configs(arms, sweep, 0.0 if a.allow_general_only else None):
        if finished(c.run_id):
            log(f"{c.run_id}: done")
            continue
        cmd = [sys.executable, "-m", "harness.train", "--model", "m0", "--arm", c.arm, "--kind", "sweep",
               "--split", "dev", "--lr", repr(c.lr), "--epochs", str(c.epochs), "--run-id", c.run_id]
        if a.allow_general_only:
            cmd += ["--self-fraction", "0"]
        log(f"--- {c.run_id}")
        r = subprocess.run(cmd, cwd=str(KIT))
        if r.returncode != 0:
            log(f"--- {c.run_id}: exit code {r.returncode}; the sweep goes on with the next run")
    p = write_proposal(pick(sweep))
    log(f"proposal written to {p} (not applied)")


if __name__ == "__main__":
    main()
