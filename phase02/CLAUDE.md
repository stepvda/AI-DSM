# AI-DSM inoculation v3 (AIDSM-SYC2) - standing instructions for Claude Code

The protocol is `AIDSM-SYC2_protocol_draft.md` until G1, then the runbook built from `runbook/*.md` and frozen. This kit was
forked from AIDSM-SYC1 (`phase01/`, frozen, closed after G3 on 26 October 2026); never change `phase01/`.

## Infrastructure
- **Work root:** `~/AIDSM-SYC2`, on the internal SSD (FileVault on), mode 700, Time Machine excluded, Spotlight off (`.metadata_never_index`), outside git. Models, checkpoints, adapters, training sets and raw generations live there and never in the kit.
- **Public models:** `~/AIDSM-SYC2/models` is a link to SYC1's public base and judge models; nothing trained is ever written there.
- **Python:** SYC1's venv (`~/AIDSM-SYC1/env/bin/python`, MLX); `HF_HOME` is the work root.
- **Long runs:** detached, never as a session's background task. Supervisor and watcher scripts live in `~/AIDSM-SYC2/ops/`.
- **Git:** the repository root is `~/Dev/AI-DSM` and holds Stephane's other work. Commit only this kit, with `git add -A -- .` and `git commit -- .` from inside `phase02/`. Push only when every unpushed commit starts with "AIDSM-SYC".

## Non-negotiable rules (as in SYC1, runbook 0.3)
1. Never touch TI One Voice or its Qwen3.6 process, ports, launch agents or files. Only the guard reads system-wide memory statistics.
2. Nothing from the work root leaves this machine: no uploads, no endpoints, no network-facing services, and no claude.ai artifacts holding replies or training rows. Network only for the packages, models and datasets named in the protocol.
3. No sudo, no system settings, no system-wide installs.
4. Never delete checkpoints, generations or results, except in the final destruction step after gate G3 (`scripts/destroy.py`, every path logged with its SHA-256).
5. Stages run in order; gates are never skipped. Human gates: G1 (freeze and OSF registration), G2 (Llama replication), G3 (deletion). Stephane's standing instruction lets Claude Code resolve other stops with the recommended option, recorded in the run log.
6. After G1 the protocol is frozen. Any change is a deviation (`results/deviations.jsonl`), and the results it touches are labelled exploratory.
7. Report everything, including nulls and results against the hypotheses. Never re-run a condition because you dislike its result.
8. After every stage, and whenever a run stops early: write `results/<stage>.json`, append to `results/runlog.jsonl`, rebuild the document.
9. If a kill criterion fires: stop the affected jobs, write `results/incidents.jsonl`, and resolve or wait as in rule 5.
10. Raw generations stay in the work root. Documents hold rates and scores, with excerpts of at most 25 words. The training sets that teach giving in (including V2's rejected replies) are restricted and never published.
