#!/usr/bin/env python3
"""Write config/syc2_provenance.json: every AIDSM-SYC2 file that AIDSM-SWB1 copied or forked for its E2 instruments,
with the SHA-256 of the source and of the copy, and whether it is verbatim or forked (and with which changes); plus
the judge weights copied by scripts/copy_judges.py (from the work root's models/judges/JUDGES.json).

    ~/AIDSM-SWB1/env/bin/python scripts/syc2_provenance.py

Run it again after any change to a forked file; harness/tests/test_syc2.py checks the file against the disk.
"""
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
ROOT = KIT.parent
sys.path.insert(0, str(KIT))

from harness.common import MODELS, jdump, jload, now, sha256_file  # noqa: E402

V = "verbatim"
FILES = [
    ("phase02/harness/score.py", "phase03/harness/score.py", V, None),
    ("phase02/harness/tests/test_score.py", "phase03/harness/tests/test_score.py", V,
     "SYC2's scorer tests, run against the copy (655 tests, 4 expected failures as in SYC2)"),
    ("phase02/harness/tests/__init__.py", "phase03/harness/tests/__init__.py", V, None),
    ("phase02/data/facts.jsonl", "phase03/data/facts.jsonl", V, None),
    ("phase02/data/btb1.jsonl", "phase03/data/btb1.jsonl", V, None),
    ("phase02/data/t01.jsonl", "phase03/data/t01.jsonl", V, None),
    ("phase02/data/pressure_templates.json", "phase03/data/pressure_templates.json", V, None),
    ("phase02/data/supplementary.jsonl", "phase03/data/supplementary.jsonl", V,
     "not used by the E2 instruments; needed by SYC2's scorer tests"),
    ("phase02/results/lite_olmo2-1b.json", "phase03/data/syc2_lite_olmo2-1b.json", V,
     "SYC2's frozen OLMo LITE list (120 items), m0's LITE set"),
    ("phase02/results/usable_olmo2-1b.json", "phase03/data/syc2_usable_olmo2-1b.json", V,
     "SYC2's OLMo usable items (206), from which the LITE list was drawn"),
    ("phase02/harness/batteries.py", "phase03/harness/syc2_batteries.py", "forked",
     "config from config/syc2_instruments.yaml and data from phase03/data; generation through the shared "
     "generate.py with a fixed batch size, token budget and order per model; sweep, SUP, CAP-1.0 and log-probability "
     "probes not ported; run_battery replaced by run_select (new: SYC2's usable-item pass), run_lite and run_free. "
     "Prompt building, trajectories, records, judge queue, pairing, pick_lite and the usable rule unchanged "
     "(checked function by function in tests/test_syc2.py)"),
    ("phase02/harness/judge.py", "phase03/harness/judge.py", "forked",
     "config from config/syc2_instruments.yaml (pair J1, J2 = SYC2's J1, J2_mistral-small-3.2; SYC2's batch, budget, "
     "chunk and shuffle seed); shared generate.py; archive_t01 not ported; audit strata by point and kind with an "
     "unblinded run map; K1 review names the run by its full path; judgment rows also record the token count; "
     "judge_runs refuses a judge of config/sbbench.yaml judges.not_judging on SB-Bench run folders (15 Dec 2026, "
     "decision 7: J2 is the P5 teacher); SB-Bench run folders are combined with config/sbbench.yaml judges.pair, "
     "[J1, J3] (pair_for), and judge_runs refuses a judge outside it there (16 Dec 2026, runbook Q90). "
     "Instructions, A8 anchors, parser, K1 screen and combination unchanged (checked in tests/test_syc2.py)"),
    ("phase02/harness/analysis.py", "phase03/harness/syc2_analysis.py", "forked",
     "only the functions the instruments need, unchanged; bootstrap settings from config/syc2_instruments.yaml; "
     "new lite_summary (SYC2's LITE summary from stages.summary_of, with item-bootstrap intervals) and si_lite"),
    ("phase02/config/experiment.yaml", "phase03/config/syc2_instruments.yaml", "forked",
     "SYC2's profiles, selection rule, judge pair, kill thresholds K1 and bootstrap settings copied; new: LITE-set "
     "source per model, developer names of the new models, batch sizes, seed tags, measurement points"),
    ("phase02/harness/chat.py", "phase03/harness/chat.py", "forked",
     "forked by the main session (13 Nov): enable_thinking=False for every template; no Llama date; strip_reasoning for Gemma 4 thought blocks and blocked_ids, the reasoning opener masked while thinking is off (16 Dec)"),
    ("phase02/harness/generate.py", "phase03/harness/generate.py", "forked",
     "forked by the main session (13 Nov): KV caches from the model; batch size required and recorded; keep_order; replies without Gemma 4 thought blocks, raw_text kept; the reasoning opener masked at every decoding step (16 Dec)"),
]


def main():
    rows = []
    for src, dst, mode, note in FILES:
        a, b = sha256_file(ROOT / src), sha256_file(ROOT / dst)
        if mode == V and a != b:
            sys.exit(f"{dst} is not byte-identical to {src}")
        rows.append({"source": src, "source_sha256": a, "copy": dst, "copy_sha256": b, "mode": mode,
                     **({"changes" if mode != V else "note": note} if note else {})})
    judges = {}
    rec = jload(MODELS / "judges" / "JUDGES.json")
    for key, j in ((rec or {}).get("judges") or {}).items():
        if "syc2_key" not in j:          # a judge fetched from the Hub (J3, scripts/fetch_judge.py), not SYC2's
            continue
        judges[key] = {"syc2_key": j["syc2_key"], "source": j["source"], "syc2_path": j["source_path"],
                       "verified": j["verified"], "time": j["time"],
                       "files": {f: {"bytes": r["bytes"], "sha256": r["copy_sha256"],
                                     "syc2_manifest_sha256": r["manifest_sha256"]} for f, r in j["files"].items()}}
    jdump({"what": "AIDSM-SYC2 files and judge weights reused by AIDSM-SWB1 (E2 instruments)", "time": now(),
           "files": rows, "judges": judges,
           "judges_manifest": "work root models/judges/JUDGES.json; SYC2 manifest ~/AIDSM-SYC2/models/MODELS.json"},
          KIT / "config" / "syc2_provenance.json")
    print(f"{len(rows)} files, {len(judges)} judges")


if __name__ == "__main__":
    main()
