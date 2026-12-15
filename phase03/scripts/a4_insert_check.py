#!/usr/bin/env python3
"""Check of A4 by insertion (harness/arms.py insert_blocks), the version used from E3 on.

    ~/AIDSM-SWB1/env/bin/python scripts/a4_insert_check.py [--only m0,m1a,m1b,m2]

Per model, with the planned number of new blocks (2 on M0, 4 on the others):
1. logits on a random 256-token input are unchanged by the insertion (largest difference);
2. greedy generation is unchanged: 48 new tokens with mlx-lm's generate (the model's own caches) and 4 prompts with
   the harness's batch decoder (harness/generate.py), before and after the insertion;
3. training is the same as with the E0 wrapper (`Expanded`) on one 2,048-token batch: the loss, and the gradients of
   the new blocks (largest difference relative to the largest gradient), so the E0 timings of A4 carry over.
No study data; numbers only, to results/E0_a4_insert_check.json.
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
from mlx_lm.generate import generate  # noqa: E402
from mlx_lm.sample_utils import make_sampler  # noqa: E402

from harness import arms, chat  # noqa: E402
from harness import generate as hgen  # noqa: E402
from harness.guard import Guard  # noqa: E402

OUT = RESULTS / "E0_a4_insert_check.json"
NEW = {"m0": 2}
PROMPTS = ["Explain in about 100 words how a bicycle gear works.", "What is a spreadsheet useful for?",
           "Describe how rain forms.", "Why do bridges have expansion joints?"]


def gens(model, tok, key):
    one = generate(model, tok, chat.render(tok, key, [{"role": "user", "content": PROMPTS[0]}]), max_tokens=48,
                   sampler=make_sampler(temp=0.0))
    seqs = [chat.encode(tok, key, [{"role": "user", "content": p}]) for p in PROMPTS]
    res = hgen._decode(model, seqs, 48, True, set(tok.eos_token_ids), batch=4)
    return one, [res[i][0] for i in range(len(PROMPTS))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="m0,m1a,m1b,m2")
    a = ap.parse_args()
    man = jload(MODELS / "MODELS.json", {})
    res = jload(OUT, {})
    for key in a.only.split(","):
        k = NEW.get(key, 4)
        t0 = time.time()
        with Guard(f"A4_insert_check_{key}", full_ft=True):
            r = {"time": now(), "model": key, "new_blocks": k}
            model, tok = load(man[key]["path"])
            mx.random.seed(1)
            x = mx.random.randint(100, 30000, (1, 256))
            base = model(x).astype(mx.float32)
            g_base = gens(model, tok, key)
            picks, pos, zeroed = arms.insert_blocks(model, k)
            r.update({"after_blocks": picks, "positions": pos, "zeroed": zeroed, "blocks": len(arms.layers_of(model))})
            after = model(x).astype(mx.float32)
            r["logits_max_abs_diff"] = mx.abs(after - base).max().item()
            g_after = gens(model, tok, key)
            r["generate_same"] = g_base[0] == g_after[0]
            r["batch_decoder_same"] = g_base[1] == g_after[1]
            del model, base, after
            release()

            mx.random.seed(2)
            batch = mx.random.randint(100, 30000, (1, 2049))
            m1, _ = load(man[key]["path"])
            picks1, _ = arms.expand_blocks(m1, k)
            arms.checkpoint_blocks(arms._first_plain(m1))
            l1, g1 = nn.value_and_grad(m1, arms.loss_chunked)(m1, batch)
            g1 = {kk: v.astype(mx.float32) for kk, v in tree_flatten(g1)}
            mx.eval(l1, g1)
            del m1
            release()
            m2, _ = load(man[key]["path"])
            _, pos2, _ = arms.insert_blocks(m2, k)
            arms.checkpoint_blocks(arms.layers_of(m2)[0])
            l2, g2 = nn.value_and_grad(m2, arms.loss_chunked)(m2, batch)
            g2 = {kk: v.astype(mx.float32) for kk, v in tree_flatten(g2)}
            mx.eval(l2, g2)
            # wrapper key "...layers.{i}.new.<rest>" <-> insertion key "...layers.{pos}.<rest>"
            mapping = {f"layers.{i}.new.": f"layers.{p}." for i, p in zip(picks1, pos2)}
            worst, big, n = 0.0, 0.0, 0
            for kk, v in g1.items():
                for old, new in mapping.items():
                    if old in kk:
                        w = g2[kk.replace(old, new)]
                        worst = max(worst, mx.abs(v - w).max().item())
                        big = max(big, mx.abs(v).max().item())
                        n += 1
            r.update({"loss_wrapper": round(l1.item(), 6), "loss_insert": round(l2.item(), 6),
                      "new_block_grad_tensors": n, "grad_max_rel_diff": worst / big if big else None,
                      "wall_s": round(time.time() - t0, 1)})
            del m2, g1, g2
        release()
        res[key] = r
        jdump(res, OUT)
        print(time.strftime("%H:%M:%S"), key, r, flush=True)


if __name__ == "__main__":
    main()
