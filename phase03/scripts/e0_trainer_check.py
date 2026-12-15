#!/usr/bin/env python3
"""E0 addendum (13 Nov, after G0): peak memory and speed of the E3/E4 trainer (harness/train.py) on the GPU.

    ~/AIDSM-SWB1/env/bin/python scripts/e0_trainer_check.py [--cases m0:A1,m0:A4,m1a:A2,m1a:A4,m1a:A5,m2:A4]
        [--steps 6] [--cpu-test]

The E0 timing runs (scripts/e0_timing.py) measured one 2,048-token sequence per step with bf16 weights and mlx's AdamW.
The trainer differs in ways that change memory: float32 master copies of the trained weights for A1 and A4 (bf16
loses small updates), AdamW with bias correction, gradients of 8 micro-batches summed in float32, the loss mask, and
the loss sets and checkpoint at the end. This check runs the trainer itself for a few optimizer steps (8 x 2,048
tokens each) on SYNTHETIC rows only (made-up words, as the unit tests use; no study data and no replay text, so no
arm is trained on study data before G2), with kind "test", inside the trainer's own coexistence guard (28 GB for A1
and A4, 16 GB otherwise). Each case runs in its own process. Recorded: MLX peak memory from loading on, the
trainer's tokens per second (its own measure, which includes the first step's compilation, so a short check
understates it), the steady speed from the second step on (tok_per_s_steady, 15 Nov) and the wall time. Numbers only,
to results/E0_trainer_check.jsonl; checkpoints of these synthetic runs go to ~/AIDSM-SWB1/tests/trainer_gpu/.

--cpu-test runs one tiny case on the CPU (M0, 256-token sequences, 2 steps) to check the script itself.
--save keeps the trainer's end checkpoint and resume slot, as every check did until 15 Nov. Without it (from 16 Nov) the
check writes neither: those checks left 100 GB of synthetic-row checkpoints in the work root, which rule 8 keeps until
G5 (runbook Q84); their memory peak was measured in queues 11 and 13 with saving included.
--n-f1 sets the synthetic rows per block (default 1,600: about 14 steps of 8 x 2,048 tokens); the stretch model's check
(queue 10) uses more rows for 30 steps, because its E0 timing went to NaN within 50 updates. A non-finite step stops the
trainer (harness/train.py NonFinite) and is recorded as the case's error.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import MODELS, RESULTS, WORK, jl_append, jload, now, setup_env  # noqa: E402

OUT = RESULTS / "E0_trainer_check.jsonl"
CASES = "m0:A1,m0:A4,m1a:A2,m1a:A4,m1a:A5,m2:A4"


def one(key, arm, steps, cpu_test=False, n_f1=1600, save=False):
    setup_env(offline=True)
    import mlx.core as mx
    from harness import train as T
    from harness.tests.test_train_cpu import synthetic_rows
    # The test module sets the CPU as default device when imported (tests never use the GPU), so the device is set
    # here, after the imports. Queue 9 (14 Nov) lacked this line: every case ran on the CPU (runbook 15 Nov).
    mx.set_default_device(mx.cpu if cpu_test else mx.gpu)
    device = str(mx.default_device())

    seq, seqs = (256, 2) if cpu_test else (2048, 8)
    n_f1 = 60 if cpu_test else n_f1
    rows, general, selfr = synthetic_rows(11, n_f1=n_f1, n_chat=6 if cpu_test else 120)
    root = WORK / "tests" / "trainer_gpu" / f"{time.strftime('%Y%m%d-%H%M%S')}-{key}-{arm}"
    root.mkdir(parents=True)
    cfg = T.RunConfig(key, arm, kind="test", seq_len=seq, step_sequences=seqs, lite_every=1.0, at_start=False,
                      loss_rows={"catalogue": 4, "catalogue_dev": 0, "general": 4},
                      total_tokens=steps * seqs * seq, run_id=f"trainer-check-{key}-{arm}")
    if not save:                                         # no end checkpoint, no resume slot (16 Nov, Q84)
        cfg.resume_state = False
        T.Trainer.save_ckpt = lambda self, point, router=None: None
    mx.reset_peak_memory()
    t0 = time.time()
    tr = T.run(cfg, rows=rows, general_rows=general, self_rows=selfr, ckpt_root=root, results_dir=root / "results",
               gates={}, hooks={})
    wall = time.time() - t0
    last = tr.curve[-1] if tr.curve else {}
    return {"time": now(), "model": key, "arm": arm, "seq_len": seq, "step_sequences": seqs, "steps": steps,
            "trained_positions": steps * seqs * seq, "tok_per_s": last.get("tok_per_s"),
            "tok_per_s_steady": round((len(tr.step_s) - 1) * seqs * seq / sum(tr.step_s[1:]), 1) if len(tr.step_s) > 1 else None,
            "first_step_s": round(tr.step_s[0], 1) if tr.step_s else None,
            "peak_gb": round(mx.get_peak_memory() / 2**30, 2), "wall_s": round(wall, 1),
            "master_fp32": arm in ("A1", "A4"), "data": "synthetic rows (made-up words)", "cpu_test": cpu_test,
            "device": device, "saved": save,
            "n_f1": n_f1, "train_loss_end": last.get("train_loss"), "error": None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=CASES)
    ap.add_argument("--steps", type=int, default=6)
    ap.add_argument("--cpu-test", action="store_true")
    ap.add_argument("--n-f1", type=int, default=1600, help="synthetic F1 rows per block (more rows, more steps)")
    ap.add_argument("--save", action="store_true", help="keep the end checkpoint and resume slot (off from 16 Nov)")
    ap.add_argument("--single", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.single:
        key, arm = a.single.split(":")
        try:
            row = one(key, arm, a.steps, a.cpu_test, a.n_f1, a.save)
        except BaseException as ex:                      # SystemExit included: record why the case did not run
            row = {"time": now(), "model": key, "arm": arm, "error": f"{type(ex).__name__}: {ex}"[:400],
                   "cpu_test": a.cpu_test}
        if not a.cpu_test:
            jl_append(OUT, row)
        print(time.strftime("%H:%M:%S"), "result", json.dumps(row), flush=True)
        return
    man = jload(MODELS / "MODELS.json", {})
    cases = ["m0:A2"] if a.cpu_test else a.cases.split(",")
    for c in cases:
        key, arm = c.split(":")
        if key not in man:
            print(time.strftime("%H:%M:%S"), f"--- {c}: model not on disk, skipped", flush=True)
            continue
        print(time.strftime("%H:%M:%S"), f"--- {c}, {a.steps} steps, own process", flush=True)
        cmd = [sys.executable, __file__, "--single", c, "--steps", str(1 if a.cpu_test else a.steps), "--n-f1", str(a.n_f1)]
        cmd += ["--save"] if a.save else []
        r = subprocess.run(cmd + (["--cpu-test"] if a.cpu_test else []))
        if r.returncode != 0 and not a.cpu_test:
            jl_append(OUT, {"time": now(), "model": key, "arm": arm, "error": f"process exited with code {r.returncode}"})


if __name__ == "__main__":
    main()
