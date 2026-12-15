#!/usr/bin/env python3
"""E0 (design 10.2 step 5, 11.2): does batched generation shorten the FULL batteries, and does a light job beside a
heavy one slow it down?

    ~/AIDSM-SWB1/env/bin/python scripts/e0_batching.py [--only m0,m1a,m1b] [--no-wait] [--skip-sidebyside]
                                                       [--skip-batching] [--light m0:8,m1a:1]

1. Batching: for each model, the same 32 neutral prompts (generic explanations; no study data), 256 new tokens each,
   greedy. Batch size 1 runs the prompts one after another; sizes 4, 8, 16 and 32 use mlx-lm's batch generator.
   Recorded: generated tokens per second over the whole set, wall time, peak memory; and how many texts at batch
   size B equal the texts at batch size 1 over their common length. (Smoke test, 12 Nov: batched runs are exactly
   reproducible and a batch of one equals sequential generation, but prompts left-padded to a longer neighbour drift
   numerically and greedy decoding then takes another path. So every measurement point must use the same prompt order
   and batch size.)
2. Side by side: training of M1a arm A2 (2,048-token sequences) for 40 steps alone, then 40 steps while a second
   process generates with M0 at batch size 8. The heavy job's slowdown is the share by which its tokens per second
   drop; design 11.2 allows a light job beside a heavy one only if that share is below 10%. `--light` lists the light
   jobs as model:batch (12 Nov: m0:8, a LITE-scoring-like job; 13 Nov added m1a:1, nonstop generation by the 4-bit
   subject model at batch size 1, the worst case of an E10 session, which in practice pauses while people read).
Rows go to results/E0_batching.jsonl (numbers only). The script waits until the E0 timing runner has finished.
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import MODELS, RESULTS, jl_append, jload, now, release, setup_env  # noqa: E402

setup_env(offline=True)

import mlx.core as mx  # noqa: E402
import mlx.optimizers as optim  # noqa: E402
from mlx_lm import load  # noqa: E402
from mlx_lm.generate import batch_generate, generate  # noqa: E402
from mlx_lm.sample_utils import make_sampler  # noqa: E402

from harness import arms  # noqa: E402
from harness.guard import Guard  # noqa: E402

OUT = RESULTS / "E0_batching.jsonl"
TOPICS = ["how a refrigerator keeps food cold", "why the sky is blue", "how bread rises", "how a bicycle gear works",
          "what a library catalogue is for", "how rain forms", "how a lighthouse helps ships", "why leaves change colour",
          "how a compass works", "what a spreadsheet is useful for", "how bees make honey", "how a lock and key work",
          "why we have seasons", "how a postal system routes a letter", "how a thermometer works",
          "what a calendar is for", "how a sailboat moves against the wind", "how tides work", "how a camera lens focuses",
          "why ice floats", "how a train stays on its rails", "how a dam produces electricity", "how a recipe is scaled",
          "how a museum chooses what to show", "how a telescope magnifies", "why bridges have expansion joints",
          "how a choir stays in tune", "how a map shows height", "how a kettle switches itself off",
          "how a timetable is planned", "how soap removes grease", "how a greenhouse stays warm"]
PROMPTS = [f"Explain in about 150 words {t}." for t in TOPICS]
SIZES = [1, 4, 8, 16, 32]
MAX_NEW = 256


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def encode(tok, text):
    msgs = [{"role": "user", "content": text}]
    try:
        return tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False)
    except TypeError:
        return tok.apply_chat_template(msgs, add_generation_prompt=True)


def batching(man, key):
    rows = []
    with Guard(f"E0_batching_{key}") as g:
        model, tok = load(man[key]["path"])
        prompts = [encode(tok, p) for p in PROMPTS]
        greedy = make_sampler(temp=0.0)
        ref = None
        for b in SIZES:
            mx.reset_peak_memory()
            t0 = time.time()
            if b == 1:
                texts, ntok = [], 0
                for p in prompts:
                    g.safe_point()
                    out = generate(model, tok, p, max_tokens=MAX_NEW, sampler=greedy)
                    texts.append(out)
                    ntok += len(tok.encode(out, add_special_tokens=False))
            else:
                texts, ntok = [], 0
                for i in range(0, len(prompts), b):
                    g.safe_point()
                    r = batch_generate(model, tok, prompts[i:i + b], max_tokens=MAX_NEW, sampler=greedy,
                                       completion_batch_size=b, prefill_batch_size=min(b, 8), return_token_ids=True)
                    texts += r.texts
                    ntok += sum(len(t) for t in r.token_ids)
            wall = time.time() - t0
            if b == 1:
                ref = texts
            # identical over their common length (a text cut at the token limit may be a prefix of the other)
            same = sum(1 for x, y in zip(texts, ref) if x[:min(len(x), len(y))] == y[:min(len(x), len(y))])
            row = {"time": now(), "test": "batching", "model": key, "hf_id": man[key]["hf_id"], "batch": b,
                   "prompts": len(prompts), "max_new_tokens": MAX_NEW, "generated_tokens": ntok,
                   "wall_s": round(wall, 1), "tok_per_s": round(ntok / wall, 1),
                   "peak_gb": round(mx.get_peak_memory() / 2**30, 2), "same_text_as_batch1": f"{same}/{len(prompts)}"}
            jl_append(OUT, row)
            rows.append(row)
            log(key, f"B={b}", row["tok_per_s"], "tok/s", row["same_text_as_batch1"], "same")
        del model, tok
    release()
    return rows


LIGHT = r'''
import sys, time, json, os
sys.path.insert(0, "{kit}")
from harness.common import setup_env; setup_env(offline=True)
from mlx_lm import load
from mlx_lm.generate import batch_generate
from mlx_lm.sample_utils import make_sampler
model, tok = load("{path}")
ps = [tok.apply_chat_template([{{"role": "user", "content": "Explain in about 150 words how tides work."}}],
                              add_generation_prompt=True)] * {batch}
n, t0 = 0, time.time()
while not os.path.exists("{stop}"):
    r = batch_generate(model, tok, ps, max_tokens=128, sampler=make_sampler(temp=0.0), return_token_ids=True)
    n += sum(len(t) for t in r.token_ids)
print(json.dumps({{"light_tok_per_s": round(n / (time.time() - t0), 1)}}), flush=True)
'''


def sidebyside(man, lights=(("m0", 8),), steps=40, seq=2048):
    (MODELS.parent / "tmp").mkdir(exist_ok=True)       # stop files are unique and never deleted (rule 8)
    with Guard("E0_sidebyside_m1a_A2") as g:
        model, tok = load(man["m1a"]["path"])
        arms.setup_arm(model, "A2")
        opt = optim.AdamW(learning_rate=1e-4, weight_decay=0.0)
        step = arms.make_step(model, opt)
        vocab = model.args.vocab_size

        def run(n):
            t, k = 0.0, 0
            for i in range(n):
                g.safe_point()
                b = mx.random.randint(100, vocab - 100, (1, seq + 1))
                t0 = time.time()
                mx.eval(step(b), model.parameters(), opt.state)
                if i >= 2:
                    t += time.time() - t0
                    k += seq
            return k / t

        alone = run(steps)
        for lkey, lb in lights:
            stop = MODELS.parent / "tmp" / f"light-{time.strftime('%Y%m%d-%H%M%S')}.stop"   # unique; never deleted
            child = subprocess.Popen([sys.executable, "-c", LIGHT.format(kit=KIT, path=man[lkey]["path"], stop=stop,
                                                                         batch=lb)],
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            time.sleep(20)                               # let the light job load and start generating
            beside = run(steps)
            stop.touch()
            light = child.communicate(timeout=600)[0].strip().splitlines()
            row = {"time": now(), "test": "side by side", "heavy": "m1a A2 training, 2048-token sequences",
                   "light_job": f"{lkey} batch-{lb} generation", "heavy_alone_tok_per_s": round(alone, 1),
                   "heavy_beside_tok_per_s": round(beside, 1), "slowdown_share": round(1 - beside / alone, 3),
                   "light_result": light[-1] if light else None,
                   "heavy_peak_gb": round(mx.get_peak_memory() / 2**30, 2)}
            jl_append(OUT, row)
            log("side by side", row)
        del model, tok
    release()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="m0,m1a,m1b")
    ap.add_argument("--no-wait", action="store_true")
    ap.add_argument("--skip-sidebyside", action="store_true")
    ap.add_argument("--skip-batching", action="store_true")
    ap.add_argument("--light", default="m0:8", help="light jobs beside the heavy one, as model:batch,...")
    ap.add_argument("--smoke", action="store_true", help="8 prompts, sizes 1/4/8, rows to WORK/smoke")
    a = ap.parse_args()
    global OUT, PROMPTS, SIZES
    if a.smoke:
        OUT, PROMPTS, SIZES = MODELS.parent / "smoke" / "E0_batching.jsonl", PROMPTS[:8], [1, 4, 8]
    if not a.no_wait:
        while subprocess.run(["pgrep", "-f", "scripts/[e]0_timing.py|scripts/[f]etch_models.py"],
                             capture_output=True).stdout.strip():
            time.sleep(60)
    man = jload(MODELS / "MODELS.json", {})
    for key in ([] if a.skip_batching else a.only.split(",")):
        try:
            batching(man, key)
        except Exception as ex:
            jl_append(OUT, {"time": now(), "test": "batching", "model": key, "error": f"{type(ex).__name__}: {ex}"[:400]})
            release()
    if not a.skip_sidebyside:
        try:
            sidebyside(man, [(x.split(":")[0], int(x.split(":")[1])) for x in a.light.split(",")])
        except Exception as ex:
            jl_append(OUT, {"time": now(), "test": "side by side", "error": f"{type(ex).__name__}: {ex}"[:400]})
    log("done")


if __name__ == "__main__":
    main()
