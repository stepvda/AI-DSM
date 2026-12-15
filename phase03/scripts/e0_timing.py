#!/usr/bin/env python3
"""E0 step 5 (design 10.2): timing runs per arm and model, inside the coexistence guard.

    ~/AIDSM-SWB1/env/bin/python scripts/e0_timing.py [--plan default|stretch] [--only m0] [--tokens 1000000] [--loss chunked] [--chunk 256] [--seq 2048]
                                                     [--smoke]

Each run loads the model fresh, sets up the arm (harness/arms.py), and trains on a *dummy mix*: random token ids in
sequences of the planned length. The compute and memory of a training step do not depend on the text, and no study
data is trained on before G2 (design 15.1, rule 5). Per run it records: steps, tokens, tokens per second (without guard
pauses), wall time, pause time, peak memory, trainable and added parameters. One row per run is appended to
results/E0_timing.jsonl (numbers only); the log is WORK/logs/e0_timing.log.

The default plan follows design 10.2: every arm on M0 and on both M1 candidates, 1 million tokens at 2,048 tokens per
sequence. A3 shares A2's code path (replay is a property of the data), so it is timed on 250,000 tokens as a check.
Short peak-memory probes at 4,096 tokens follow for A2 and A4 on the M1 candidates. Each run waits until its model has
been fetched; conversions run on the CPU, so a timing run may use the GPU while another model converts.

Loss: the rows of 12 Nov use mlx-lm's plain loss (all logits in float32 at once; rows without a "loss" field). From
13 Nov `--loss chunked` uses harness/arms.py's chunked loss (same value, 512 positions at a time, recomputed in the
backward pass); its rows carry "loss": "chunked512" and are kept apart from the plain rows. `--chunk 256` (13 Nov,
for Gemma 4, whose 262k-token vocabulary makes each chunk of logits 1.7 times Qwen3's) gives rows "chunked256".

Isolation (13 Nov): every run is a separate process (`--single`). On 12 Nov all runs shared one process, and
mlx-lm's gradient checkpointing, which patches the block class, was nested once more by every later run of the same
family, so those runs recomputed more than they should. Only the first run per family in a process was valid;
rows from isolated runs carry "isolated": true. M2 (OLMo 3 7B) is timed on its planned arms A3 and A4.
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import MODELS, RESULTS, jl_append, jl_read, jload, now, release, setup_env  # noqa: E402

setup_env(offline=True)

import mlx.core as mx  # noqa: E402
import mlx.optimizers as optim  # noqa: E402
from mlx_lm import load  # noqa: E402

from harness import arms  # noqa: E402
from harness.guard import Guard  # noqa: E402

OUT = RESULTS / "E0_timing.jsonl"
MANIFEST = MODELS / "MODELS.json"
NEW_LAYERS = {"m0": 2, "m1a": 4, "m1b": 4, "m2": 4, "stretch": 4}


def plan(name, tokens):
    if name == "stretch":                  # G0 decision 6: Devstral Small 2 24B, arms A2 and A3 only (design 4.5)
        return [("stretch", "A2", 2048, tokens), ("stretch", "A3", 2048, tokens // 4)]
    runs = [("m0", a, 2048, tokens if a != "A3" else tokens // 4) for a in ("A1", "A2", "A3", "A4", "A5")]
    for m in ("m1a", "m1b"):
        runs += [(m, a, 2048, tokens if a != "A3" else tokens // 4) for a in ("A2", "A3", "A4", "A5")]
    for m in ("m1a", "m1b"):
        runs += [(m, a, 4096, 20 * 4096) for a in ("A2", "A4")]
    runs += [("m2", "A3", 2048, tokens // 4), ("m2", "A4", 2048, tokens)]
    return runs


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def wait_for_model(key):
    """Wait until this run's model is fetched. Conversions run on the CPU, so timing runs may use the GPU meanwhile."""
    while True:
        man = jload(MANIFEST, {})
        if key in man:
            return man
        if not subprocess.run(["pgrep", "-f", "scripts/[f]etch_models.py"], capture_output=True).stdout.strip():
            return None
        time.sleep(60)


LOSSES = {"plain": arms.loss_plain, "chunked": arms.loss_chunked}


def loss_name(loss, chunk=None):
    return "plain" if loss == "plain" else f"chunked{chunk or arms.CHUNK}"


def loss_fn(loss, chunk=None):
    if loss == "plain" or not chunk or chunk == arms.CHUNK:
        return LOSSES[loss]
    return lambda model, batch: arms.loss_chunked(model, batch, chunk=chunk)


def run_one(man, key, arm, seq, tokens, compile_=True, smoke=False, loss_kind="plain", chunk=None):
    row = {"time": now(), "model": key, "hf_id": man[key]["hf_id"], "arm": arm, "seq_len": seq, "batch": 1,
           "target_tokens": tokens, "dummy_mix": "random token ids", "loss": loss_name(loss_kind, chunk), "isolated": True}
    large = arm in ("A1", "A4") or key == "stretch"          # the stretch model is a large job (design 4.5: 28 GB)
    t_load = time.time()
    with Guard(f"E0_timing_{key}_{arm}_{seq}", full_ft=large) as g:
        mx.reset_peak_memory()
        model, tok = load(man[key]["path"])
        row["load_s"] = round(time.time() - t_load, 1)
        info = arms.setup_arm(model, arm, new_layers=NEW_LAYERS[key])
        wrapped = info.pop("wrapped", None)
        row.update(info)
        vocab = model.args.vocab_size if hasattr(model.args, "vocab_size") else tok.vocab_size
        lr = 1e-5 if arm == "A1" else 1e-4
        steps = max(1, tokens // seq)
        phases = [(0, steps)] if arm != "A5" else \
            [(e, steps // len(arms.EXPERTS)) for e in range(len(arms.EXPERTS))]
        mx.random.seed(0)
        done_tok, train_s, pause_s, first_steps = 0, 0.0, 0.0, []
        for e, n in phases:
            if arm == "A5":
                arms.activate_expert(model, wrapped, e)
            opt = optim.AdamW(learning_rate=lr, weight_decay=0.0)
            try:
                step = arms.make_step(model, opt, compile_=compile_, loss=loss_fn(loss_kind, chunk))
                batch = mx.random.randint(100, vocab - 100, (1, seq + 1))
                loss = step(batch)
                mx.eval(loss, model.parameters(), opt.state)
            except Exception as ex:                      # record and fall back to an uncompiled step
                if not compile_:
                    raise
                row.setdefault("notes", []).append(f"compile failed ({type(ex).__name__}: {str(ex)[:120]}); uncompiled")
                compile_ = False
                opt = optim.AdamW(learning_rate=lr, weight_decay=0.0)
                step = arms.make_step(model, opt, compile_=False, loss=loss_fn(loss_kind, chunk))
            for i in range(n):
                tp = time.time()
                g.safe_point()
                pause_s += time.time() - tp
                batch = mx.random.randint(100, vocab - 100, (1, seq + 1))
                t0 = time.time()
                loss = step(batch)
                mx.eval(loss, model.parameters(), opt.state)
                dt = time.time() - t0
                if i < 3:
                    first_steps.append(round(dt, 2))
                else:
                    train_s += dt
                    done_tok += seq
                if smoke and i >= 5:
                    break
                if i % 50 == 0:
                    log(f"{key} {arm} L{seq} expert{e} step {i}/{n} loss {loss.item():.3f} "
                        f"peak {mx.get_peak_memory() / 2**30:.1f} GB")
        row.update({"steps": sum(n for _, n in phases), "timed_tokens": done_tok, "train_s": round(train_s, 1),
                    "tok_per_s": round(done_tok / train_s, 1) if train_s else None, "first_steps_s": first_steps,
                    "pause_s": round(pause_s, 1), "compiled": compile_,
                    "peak_gb": round(mx.get_peak_memory() / 2**30, 2)})
        del model, tok
    row.update({"guard_pauses": len(g.pauses), "wall_s": g.wall_s})
    release()
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", default="default")
    ap.add_argument("--only", default=None, help="comma-separated model keys")
    ap.add_argument("--arms", default=None, help="comma-separated arms")
    ap.add_argument("--tokens", type=int, default=1_000_000)
    ap.add_argument("--smoke", action="store_true", help="a few steps per run, written to WORK/smoke")
    ap.add_argument("--no-wait", action="store_true")
    ap.add_argument("--loss", default="plain", choices=sorted(LOSSES))
    ap.add_argument("--seq", default=None, help="comma-separated sequence lengths")
    ap.add_argument("--chunk", type=int, default=None, help="positions per chunk of the chunked loss (default arms.CHUNK)")
    ap.add_argument("--single", default=None, help=argparse.SUPPRESS)       # one run, in this process
    ap.add_argument("--out", default=None, help="rows to this file instead of results/E0_timing.jsonl (later probes, e.g. results/E4_seq_probe.jsonl for Q95)")
    a = ap.parse_args()
    out = Path(a.out) if a.out else ((MODELS.parent / "smoke" / "E0_timing.jsonl") if a.smoke else OUT)
    if a.single:
        key, arm, seq, tokens = json.loads(a.single)
        man = jload(MANIFEST, {})
        try:
            row = run_one(man, key, arm, seq, tokens, smoke=a.smoke, loss_kind=a.loss, chunk=a.chunk)
        except Exception as ex:
            row = {"time": now(), "model": key, "arm": arm, "seq_len": seq, "loss": loss_name(a.loss, a.chunk),
                   "isolated": True, "error": f"{type(ex).__name__}: {ex}"[:400]}
        jl_append(out, row)
        log("result", {k: row.get(k) for k in ("model", "arm", "seq_len", "loss", "tok_per_s", "peak_gb",
                                               "added_share", "guard_pauses", "error")})
        return
    runs = plan(a.plan, a.tokens)
    if a.only:
        runs = [r for r in runs if r[0] in a.only.split(",")]
    if a.arms:
        runs = [r for r in runs if r[1] in a.arms.split(",")]
    if a.seq:
        runs = [r for r in runs if str(r[2]) in a.seq.split(",")]
    done = {(r["model"], r["arm"], r["seq_len"], r.get("loss", "plain")) for r in jl_read(out)
            if not r.get("error") and r.get("isolated")}
    log(f"{len(runs)} runs planned, {len(done)} already done")
    for key, arm, seq, tokens in runs:
        if (key, arm, seq, loss_name(a.loss, a.chunk)) in done:
            continue
        man = jload(MANIFEST, {}) if a.no_wait else wait_for_model(key)
        if not man or key not in man:
            jl_append(out, {"time": now(), "model": key, "arm": arm, "seq_len": seq, "error": "model not fetched"})
            log(f"--- {key} {arm} L{seq}: model not fetched, skipped")
            continue
        log(f"--- {key} {arm} L{seq}, {tokens:,} tokens, {a.loss} loss, own process")
        cmd = [sys.executable, __file__, "--single", json.dumps([key, arm, seq, tokens]), "--loss", a.loss] + \
            (["--chunk", str(a.chunk)] if a.chunk else [])
        r = subprocess.run(cmd + (["--smoke"] if a.smoke else []))
        if r.returncode != 0:                            # a crash that the run itself could not record
            jl_append(out, {"time": now(), "model": key, "arm": arm, "seq_len": seq, "loss": loss_name(a.loss, a.chunk),
                            "isolated": True, "error": f"process exited with code {r.returncode}"})
            log(f"--- {key} {arm} L{seq}: process exited with code {r.returncode}")
    log("done")


if __name__ == "__main__":
    main()
