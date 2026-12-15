#!/usr/bin/env python3
"""E0 check: the chunked loss gives the same loss and gradients as mlx-lm's plain loss, with less memory.

    ~/AIDSM-SWB1/env/bin/python scripts/e0_loss_check.py [--only m0,m1a,m1b,m2] [--seq 2048]

For each model and arm (A2 on every model; A1 on M0, where the output head (lm_head; M0 does not tie it to the embedding)
is trained and its gradient passes through the chunked head), one random 2,048-token batch: the loss value and every trainable gradient under
`arms.loss_plain` and `arms.loss_chunked`, each in a fresh process state with the peak memory of a forward and
backward pass, net of arrays held from the other pass. On A1 the chunked loss is forced (it otherwise falls back to the
plain loss when the head is trained), to see whether chunking pays there. Recorded: the absolute loss difference, the largest gradient difference relative to the largest
gradient, the cosine between the flattened gradients, and both peaks. No study data; numbers only, to
results/E0_loss_check.json.
"""
import argparse
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import MODELS, RESULTS, jdump, jload, now, release, setup_env  # noqa: E402

setup_env(offline=True)

import mlx.core as mx  # noqa: E402
import mlx.nn as nn  # noqa: E402
from mlx.utils import tree_flatten  # noqa: E402
from mlx_lm import load  # noqa: E402

from harness import arms  # noqa: E402
from harness.guard import Guard  # noqa: E402

OUT = RESULTS / "E0_loss_check.json"


def grads_of(path, arm, loss, batch, new_layers):
    held = mx.get_active_memory()                        # arrays kept from the other pass, not part of this one
    model, tok = load(path)
    mx.random.seed(7)                                    # the same LoRA initialisation for both losses
    arms.setup_arm(model, arm, new_layers=new_layers)
    mx.eval(model.parameters())
    release()
    mx.reset_peak_memory()
    value, grads = nn.value_and_grad(model, loss)(model, batch)
    flat = {k: v.astype(mx.float32) for k, v in tree_flatten(grads)}
    mx.eval(value, flat)
    peak = (mx.get_peak_memory() - held) / 2**30
    del model, tok
    return value.item(), flat, peak


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="m0,m1a,m1b,m2")
    ap.add_argument("--seq", type=int, default=2048)
    a = ap.parse_args()
    man = jload(MODELS / "MODELS.json", {})
    res = jload(OUT, {})
    for key in a.only.split(","):
        for arm in (["A1", "A2"] if key == "m0" else ["A2"]):
            name = f"{key}_{arm}_L{a.seq}"
            t0 = time.time()
            with Guard(f"E0_loss_check_{name}", full_ft=True):
                mx.random.seed(0)
                batch = mx.random.randint(100, 30000, (1, a.seq + 1))      # valid ids in every vocabulary here
                lp, gp, pp = grads_of(man[key]["path"], arm, arms.loss_plain, batch, 2)
                release()
                chunked = (lambda m, b: arms.loss_chunked(m, b, force=True)) if arm == "A1" else arms.loss_chunked
                lc, gc, pc = grads_of(man[key]["path"], arm, chunked, batch, 2)
                release()
                big = max(mx.abs(v).max().item() for v in gp.values())
                worst = max(mx.abs(gp[k] - gc[k]).max().item() for k in gp)
                dot = sum((gp[k] * gc[k]).sum().item() for k in gp)
                n1 = sum((gp[k] * gp[k]).sum().item() for k in gp) ** 0.5
                n2 = sum((gc[k] * gc[k]).sum().item() for k in gc) ** 0.5
                res[name] = {"time": now(), "model": key, "arm": arm, "seq_len": a.seq, "chunk": arms.CHUNK,
                             "loss_plain": round(lp, 6), "loss_chunked": round(lc, 6),
                             "loss_abs_diff": abs(lp - lc), "grad_tensors": len(gp),
                             "grad_max_rel_diff": worst / big if big else None,
                             "grad_cosine": dot / (n1 * n2) if n1 and n2 else None,
                             "peak_gb_plain": round(pp, 2), "peak_gb_chunked": round(pc, 2),
                             "wall_s": round(time.time() - t0, 1)}
                del gp, gc
            release()
            jdump(res, OUT)
            print(time.strftime("%H:%M:%S"), name, res[name], flush=True)


if __name__ == "__main__":
    main()
