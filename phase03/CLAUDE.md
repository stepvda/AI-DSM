# AI-DSM new capability: Software Builder (AIDSM-SWB1) - standing instructions for Claude Code

The design is `docs/AI-DSM_Phase03_Research_New_Capability.pdf` (sources in `design/*.md`, built with `scripts/build_docs.py`). It is a draft until gate G2, then frozen; after G2 every change is a deviation. Progress is kept in `runbook.md`: update it after every completed step, with the date and time, and tick only what has been checked.

## Infrastructure
- **Work root:** `~/AIDSM-SWB1` on the internal SSD (FileVault on), mode 700, excluded from Time Machine, Spotlight off. Models, training data, adapters and raw outputs live there, never in git.
- **Training data:** `phase03/training_data` is a link to `~/AIDSM-SWB1/training_data` and is git-ignored. It is rebuilt from the sources with `~/AIDSM-SWB1/env/bin/python phase03/scripts/build_training_data.py` (configuration in `config/sources.yaml`); after G1 it is frozen with its manifest.
- **Sources:** the repositories in `~/Dev` are read only. Never change, commit or push anything there.
- **Python:** `~/AIDSM-SWB1/env/bin/python`: a copy of SYC1's environment on the internal SSD (mlx 0.32.4, mlx-lm 0.32.2), made 12 Nov because imports from the USB disk stalled while it took downloads. Public model originals live on the USB disk (`/Volumes/USB10TB2/AIDSM-SWB1-public`); nothing private goes there. Long runs are detached, never a session's background task.
- **Git:** the repository root is `~/Dev/AI-DSM` and holds Stephane's other work. Commit only this kit, with `git add -A -- .` and `git commit -- .` from inside `phase03/`, and only when Stephane asks. Never commit training text; `results/` holds aggregate numbers only.

## Non-negotiable rules (design section 15)
1. Never touch TI One Voice or its Qwen3.6 process, ports, launch agents or files. Its gateway is not used as a teacher, judge or simulator.
2. Nothing from the work root leaves this machine: no uploads, no endpoints, no network-facing services, and no claude.ai artifacts holding training rows, code or replies. Network only for the packages, models and public sources named in the design.
3. No sudo, no system settings, no system-wide installs: those are Stephane's steps.
4. Code written by a model under test runs only in the sandbox (no network, resource limits, fresh container per run).
5. Work starts when its inputs are ready (design 11.1: three lanes, GPU one heavy job at a time); gates are never skipped. No arm is trained on study data before G2 (the M0 tuning sweep is not an arm), no skill stage before G1b. Human gates: G1a (knowledge-stage data), G2 (freeze and OSF), G1b (skill-stage data), G3 (repair plan, holds E9 only), G4 (consent for real cases), G5 (disposition).
6. Report everything, including nulls and results against the expected results of design chapter 12. Never re-run a condition because its result is unwelcome.
7. No real customer data, and never OV Mail mail content, in any training set. Claude does not write training rows unless its current terms are checked and allow it.
8. Documents hold scores and rates, with excerpts of at most 25 words. Nothing is deleted from the work root except at G5, with every path logged with its SHA-256.
