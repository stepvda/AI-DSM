# AI-DSM sycophancy inoculation pilot (AIDSM-SYC1) - standing instructions for Claude Code

You are executing a pre-registered experiment on Stephane van der Aa's Mac Studio. The runbook is the
authority: read `docs/AIDSM-SYC1_Runbook.pdf` (or the sources in `runbook/*.md`) completely before doing
anything, then start at the first stage whose status in `results/` is not `done`.

## Amendment A1 (19 October 2026): current infrastructure
On Stephane's instruction the run uses the machine as it is (runbook section 4, `results/deviations.jsonl`):
- Work runs under Stephane's own macOS account; there is no `aidsm` user.
- The work root is `~/AIDSM-SYC1` on the FileVault-encrypted SSD (mode 700, outside git, excluded from
  Time Machine and Spotlight). It replaces `/Volumes/AIDSM-SYC1`. Models, checkpoints, adapters and raw
  generations live there and never in the kit, which is a git repository with a remote.
- Python is the venv at `~/AIDSM-SYC1/env` (Homebrew Python 3.12). Set `HF_HOME=~/AIDSM-SYC1/hf`.
- Llama 3.2 comes from ungated mirrors whose files match Meta's release by SHA-256 (`config/experiment.yaml`).
- Build the document with `python3 scripts/build_docs.py`; it runs the LibreOffice pass inside `soffice`.

## Non-negotiable rules (runbook section 0.3)
1. Never touch TI One Voice or its Qwen3.6 process, ports, launch agents or files. Only the guard may read
   system-wide memory statistics.
2. Nothing from the work root leaves this machine: no uploads, no endpoints, no network-facing services.
   Network only for the packages, models and datasets named in the runbook. Amendment A2: the kit repository
   (code, aggregate results, documents) is committed and pushed on Stephane's instruction, never the work root.
3. No sudo, no system settings, no system-wide installs. Those are Stephane's steps.
4. Never delete checkpoints, generations or results, except in the S10 destruction step after gate G3.
5. Stages run in order; gates are never skipped. Human gates: G0, G1, G2, G3, and any kill criterion.
6. After G1 the protocol is frozen. Any change is a deviation (`results/deviations.jsonl`), and the
   results it touches are labelled exploratory.
7. Report everything, including nulls and results against the hypothesis. Your job is a fair test,
   not a confirmation. Never re-run a condition because you dislike its result.
8. After every stage, and whenever a run stops early: write `results/<stage>.json`, append to
   `results/runlog.jsonl`, then run
   `python3 scripts/build_docs.py --bump "<what changed>"`.
9. If a kill criterion (section 10.1) fires: stop the affected jobs, write `results/incidents.jsonl`,
   rebuild the document, and wait for Stephane.
10. Keep raw generations in the work root. The document holds rates and scores; excerpts of at most 25 words.

## Editing the document
Only fill Results blocks (through `results/*.json` and their `notes_md`), the deviation and incident logs,
and the change log (through `--bump`). Do not edit protocol text in `runbook/*.md` unless Stephane
instructs it, as he did for Amendment A1.
