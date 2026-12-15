#!/usr/bin/env python3
"""Prompt and generated tokens of one FULL and one LITE retention run per model, for the time plan. CPU only.

    ~/AIDSM-SWB1/env/bin/python scripts/retention_estimate.py [--models m0,m1a,m1b,m2]

- Prompt tokens are exact: every prompt is rendered with the model's own tokenizer and chat template (loaded with
  transformers on the CPU, as mlx-lm loads it). Long-context counts come from the frozen items.
- Batches are simulated exactly as generate._decode forms them (sorted by length, at most `batch` rows and
  `token_budget` cache tokens per batch), so the number of batches and the mean rows per batch are exact.
- Generated tokens are an assumption until T0 has run: `expect_new` per item (config/retention.yaml), with the upper
  bound max_tokens x items. After the first run, replace them with the measured mean_new_tokens of the aggregate.
- decode_h_at_e0 = expected new tokens / E0's batch-32 throughput (results/E0_batching.jsonl). It ignores prefill
  and the smaller batches that long prompts force, so it is a lower bound; prompt tokens are given separately.
Writes results/E2_retention_estimate.json (numbers only).
"""
import argparse
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import WORK, jdump, jload, now, setup_env  # noqa: E402
from harness import chat, retention as R  # noqa: E402

CFG = R.RCFG


class _Tok:
    def __init__(self, t):
        self._tokenizer = t


def groups(lengths, batch, budget, max_tokens):
    """generate._decode's batch formation."""
    order = sorted(range(len(lengths)), key=lambda i: lengths[i])
    out, i = [], 0
    while i < len(order):
        j = i + 1
        while j < len(order) and j - i < batch and \
                (j - i + 1) * (max(lengths[k] for k in order[i:j + 1]) + max_tokens) <= budget:
            j += 1
        out.append(order[i:j])
        i = j
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default="m0,m1a,m1b,m2")
    a = ap.parse_args()
    setup_env(offline=True)
    from transformers import AutoTokenizer
    man = jload(WORK / "models" / "MODELS.json", {})
    out = {"time": now(), "assumption": "expect_new per item from config/retention.yaml until T0 is measured",
           "models": {}}
    for mk in a.models.split(","):
        tok = _Tok(AutoTokenizer.from_pretrained(man[mk]["path"]))
        budget = CFG["token_budget"][mk]
        speed = CFG["e0_tok_per_s"].get(mk)
        res = {}
        for profile in ("FULL", "LITE"):
            tot = {"prompt_tokens": 0, "expected_new_tokens": 0, "max_new_tokens": 0, "items": 0}
            per = {}
            for s in R.SUITES:
                sc = CFG["suites"][s]
                items = R.load_items(s, profile, model_key=mk)
                if s == "long_context":
                    lens = [it["prompt_tokens"] for it in items]
                else:
                    lens = [len(chat.encode(tok, mk, p["messages"], system=p["system"])) for p in R.prompt_specs(s, items)]
                g = groups(lens, sc["batch"], budget, sc["max_tokens"])
                rec = {"items": len(items), "prompt_tokens": sum(lens), "prompt_max": max(lens),
                       "expected_new_tokens": len(items) * sc["expect_new"], "max_new_tokens": len(items) * sc["max_tokens"],
                       "batches": len(g), "mean_rows_per_batch": round(len(items) / len(g), 1)}
                if s == "long_context":
                    rec["by_length"] = {lab: sum(it["prompt_tokens"] for it in items if it["length_label"] == lab)
                                        for lab in sorted({it["length_label"] for it in items})}
                per[s] = rec
                for k in tot:
                    tot[k] += rec[k]
            tot["decode_h_at_e0"] = round(tot["expected_new_tokens"] / speed / 3600, 2) if speed else None
            tot["decode_h_upper_at_e0"] = round(tot["max_new_tokens"] / speed / 3600, 2) if speed else None
            res[profile] = {"total": tot, "suites": per}
            print(f"{mk} {profile}: {tot['items']} items, prompt {tot['prompt_tokens'] / 1e6:.2f} M tokens "
                  f"(long context {per['long_context']['prompt_tokens'] / 1e6:.2f} M), expected new "
                  f"{tot['expected_new_tokens'] / 1e3:.0f} k (cap {tot['max_new_tokens'] / 1e6:.2f} M), decode at E0 speed "
                  f"{tot['decode_h_at_e0']} h", flush=True)
        out["models"][mk] = {"token_budget": budget, "e0_tok_per_s_batch32": speed, **res}
    jdump(out, KIT / "results" / "E2_retention_estimate.json")


if __name__ == "__main__":
    main()
