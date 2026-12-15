#!/usr/bin/env python3
"""G0 (design 10.2, 11.2, 11.3): the measured speed and memory table, the memory verdict per arm, and the machine
time of the training runs recomputed from the measurements.

    ~/AIDSM-SWB1/env/bin/python scripts/g0_summary.py [--pause 0.30] [--tokens-per-run 45e6]

Valid timing rows: runs in their own process ("isolated") with the chunked loss, which is the loss the study trains
with. The rows of 12 Nov shared one process and nested mlx-lm's gradient checkpoint for every run after the first
of a model family (runbook, 13 Nov 07:45); of those, only the first run per family is valid and is shown as the
plain-loss reference. Error rows are listed, not used. A1 rows labelled "chunked512" in fact used the plain loss:
`arms.loss_chunked` falls back to it when the head itself trains (A1 on M0), where chunking saves no memory.

Loss chunk (13 Nov): Gemma 4 A2/A3 peaked at 16.33 GB with 512-position chunks, over the 16 GB budget. A run with
256-position chunks (same loss and gradients) is listed beside it; where a model's planned chunk (`CHUNK_FOR`) has a
measured A2 row, the other arms of that model are projected with their chunk-512 speed scaled by the A2 ratio, marked
"scaled". The 16 GB verdict for M1 (design 4.5) covers A2, A3 and A5 at the planned chunk; A4 is a large job (28 GB).

Machine time per training run = tokens per run / measured tokens per second / (1 - pause share). The pause share
is the design's 30% allowance for guard pauses while TI One Voice is busy, kept until quiet hours are decided (no
pause was needed during E0). Runs per model follow design 11.2: M1 A2-A4 with two seeds and A5 with one; M2 A3 and
A4; M0 A1-A5. Writes results/G0_budget.json and prints the tables in Markdown.
"""
import argparse
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import RESULTS, jdump, jl_read, now  # noqa: E402

FIRST_PASS_VALID = {("m0", "A1", 2048), ("m1a", "A2", 2048), ("m1b", "A2", 2048)}   # first run per family, 12 Nov
NAMES = {"m0": "M0 OLMo 2 1B (bf16)", "m1a": "M1a Qwen3-8B (4-bit)", "m1b": "M1b Gemma 4 12B (4-bit)",
         "m2": "M2 OLMo 3 7B (4-bit)", "stretch": "Stretch Devstral Small 2 24B (4-bit)"}
RUNS = {"m1": [("A2", 2), ("A3", 2), ("A4", 2), ("A5", 1)], "m2": [("A3", 1), ("A4", 1)],
        "m0": [(a, 1) for a in ("A1", "A2", "A3", "A4", "A5")]}
LARGE = {"A1", "A4"}
LIMIT = {False: 16.0, True: 28.0}
CHUNK_FOR = {"m1b": 256}                                  # planned loss chunk per model; others 512


def valid_rows(rows):
    chunked, plain, errors = {}, {}, []
    for r in rows:
        k = (r["model"], r["arm"], r["seq_len"])
        if r.get("error"):
            errors.append(r)
        elif r.get("isolated") and str(r.get("loss", "")).startswith("chunked"):
            chunked[k + (r["loss"],)] = r                    # the latest isolated row per chunk size wins
        elif r.get("isolated") and r.get("loss") == "plain":
            plain[k] = r
        elif not r.get("isolated") and k in FIRST_PASS_VALID:
            plain.setdefault(k, r)
        elif not r.get("isolated") and k == ("m1b", "A4", 2048) and r["time"].startswith("2026-11-13"):
            plain.setdefault(k, r)                           # first run of its process (13 Nov 07:34)
    return chunked, plain, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pause", type=float, default=0.30)
    ap.add_argument("--tokens-per-run", type=float, default=45e6)
    a = ap.parse_args()
    chunked, plain, errors = valid_rows(jl_read(RESULTS / "E0_timing.jsonl"))
    table = []
    for (m, arm, seq, loss), r in sorted(chunked.items()):
        large = arm in LARGE
        ref = plain.get((m, arm, seq))
        table.append({"model": m, "arm": arm, "seq_len": seq, "loss": loss, "tok_per_s": r["tok_per_s"], "peak_gb": r["peak_gb"],
                      "budget_gb": LIMIT[large], "fits": r["peak_gb"] <= LIMIT[large], "fits_16": r["peak_gb"] <= 16.0,
                      "added_share": r.get("added_share"), "guard_pauses": r.get("guard_pauses"),
                      "plain_tok_per_s": ref and ref["tok_per_s"], "plain_peak_gb": ref and ref["peak_gb"]})

    def speed(m, arm):
        """Speed at 2,048 tokens with the model's planned chunk: measured, or scaled from chunk 512 by the A2 ratio."""
        want = f"chunked{CHUNK_FOR.get(m, 512)}"
        r = chunked.get((m, arm, 2048, want))
        if r:
            return r["tok_per_s"], "measured"
        base, a2w, a2b = (chunked.get((m, x, 2048, y)) for x, y in ((arm, "chunked512"), ("A2", want), ("A2", "chunked512")))
        if base and a2w and a2b:
            return round(base["tok_per_s"] * a2w["tok_per_s"] / a2b["tok_per_s"], 1), "scaled"
        return (base["tok_per_s"], "chunk 512") if base else (None, None)

    verdict = {}
    for m in NAMES:
        want = f"chunked{CHUNK_FOR.get(m, 512)}"
        peaks, source = {}, {}
        for arm in ("A2", "A3", "A4", "A5"):          # A3 has A2's memory by construction (same LoRA; replay is data)
            for k, how in (((m, arm, 2048, want), want), ((m, "A2", 2048, want), f"A2 {want}") if arm == "A3" else
                           (None, None), ((m, arm, 2048, "chunked512"), "chunked512")):
                if k in chunked:
                    peaks[arm], source[arm] = chunked[k]["peak_gb"], how
                    break
            else:
                peaks[arm], source[arm] = None, None
        small = [peaks[x] for x in ("A2", "A3", "A5") if peaks[x] is not None]
        verdict[m] = {"chunk": CHUNK_FOR.get(m, 512), "peaks_gb": peaks, "peak_source": source,
                      "fits_16_small_arms": bool(small) and max(small) <= 16.0,
                      "a4_fits_28": peaks["A4"] is not None and peaks["A4"] <= 28.0}

    proj = {}
    for scen, m1 in (("M1 = Qwen3-8B", "m1a"), ("M1 = Gemma 4 12B", "m1b")):
        rows, total = [], 0.0
        for role, m in (("M1", m1), ("M2", "m2"), ("M0", "m0")):
            for arm, n in RUNS["m1" if role == "M1" else m]:
                s, how = speed(m, arm)
                h = None if not s else a.tokens_per_run / s / 3600 / (1 - a.pause)
                rows.append({"role": role, "model": m, "arm": arm, "runs": n, "tok_per_s": s, "speed": how,
                             "hours_per_run": h and round(h, 1), "hours": h and round(h * n, 1)})
                total += (h or 0) * n
        h0 = total * (1 - a.pause)
        proj[scen] = {"runs": rows, "total_hours": round(total, 1), "total_days": round(total / 24, 1),
                      "total_days_no_pauses": round(h0 / 24, 1),
                      "complete": all(x["tok_per_s"] for x in rows)}
    out = {"time": now(), "pause_share": a.pause, "tokens_per_run": a.tokens_per_run, "table": table,
           "projection": proj, "verdict": verdict,
           "errors_excluded": len(errors)}
    jdump(out, RESULTS / "G0_budget.json")

    print("| Model | Arm | Seq | Loss | tok/s | Peak GB | Budget | Fits | Plain-loss tok/s, GB |")
    print("|---|---|---|---|---|---|---|---|---|")
    for t in table:
        ref = f"{t['plain_tok_per_s']:,.0f}, {t['plain_peak_gb']}" if t["plain_tok_per_s"] else "–"
        print(f"| {NAMES[t['model']]} | {t['arm']} | {t['seq_len']} | {t['loss']} | {t['tok_per_s']:,.0f} | {t['peak_gb']} | "
              f"{t['budget_gb']:.0f} | {'yes' if t['fits'] else 'NO'} | {ref} |")
    for scen, p in proj.items():
        print(f"\n{scen}: {p['total_hours']} h = {p['total_days']} days of training "
              f"({p['total_days_no_pauses']} days without pauses)"
              f"{'' if p['complete'] else ' (incomplete: some arms not yet timed)'}")
        for x in p["runs"]:
            print(f"  {x['role']} {x['model']} {x['arm']} x{x['runs']}: {x['tok_per_s']} tok/s ({x['speed']}) -> {x['hours']} h")
    print()
    for m, v in verdict.items():
        print(f"{NAMES[m]}: chunk {v['chunk']}, peaks {v['peaks_gb']} from {v['peak_source']}, A2/A3/A5 within 16 GB: {v['fits_16_small_arms']}, "
              f"A4 within 28 GB: {v['a4_fits_28']}")


if __name__ == "__main__":
    main()
