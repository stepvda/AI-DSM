# AIDSM-SYC1 project plan

_Last updated: 2026-10-22 00:13 (Europe/Brussels)_

What has been done, what is running and what remains, stage by stage (runbook section 8). Times are Europe/Brussels.
✅ done · ⏳ started · ⛔ waiting for a decision · ❌ failed. The harness ticks the stage lines automatically; finer steps are ticked by Claude Code as they finish. The runbook itself (`docs/AIDSM-SYC1_Runbook.pdf`) holds the results; this page is only the to-do list.

## Your decisions (Stephane)

- [ ] Restricted material in git: `data/training/` and `docs/` (Appendix F) are in commit 6fa35c1 on `origin/main` (github.com/stepvda/AI-DSM). Decide whether this is a custody issue <!-- H.git -->
- [ ] OSF: register the frozen pre-registration (`results/preregistration.md`) when convenient; it will count as registered after the first training run (deviation logged at G1) <!-- H.osf -->
- [x] G2: confirm whether the secondary model runs (before S9) — ✅ done 2026-10-22 00:13: approved by Stephane in advance; S9 will run <!-- H.G2 -->
- [ ] Code the human audit sample of 300 judged responses (S10) <!-- H.audit -->
- [ ] G3: approve destruction of the trained checkpoints, or set a retention end date (S10) <!-- H.G3 -->

## Gate G0 and set-up

- [x] Read the runbook and CLAUDE.md; S1 entry check found G0 missing — ✅ done 2026-10-19 21:37 <!-- G0.check -->
- [x] LibreOffice reinstalled (seal fixed) and PDF build repaired (macro pass inside soffice; fonts) — ✅ done 2026-10-19 21:50 <!-- G0.lo -->
- [x] Amendment A1: requirements adapted to the current machine (work root on FileVault SSD, own account, Llama mirrors); 11 deviations logged — ✅ done 2026-10-19 21:58 <!-- G0.a1 -->
- [x] G0 recorded on Stephane's instruction and confirmed by him; S1 started; document v1.2 — ✅ done 2026-10-19 22:08 <!-- G0.ok -->
- [x] Amendment A2: the kit repository (code, aggregate results, documents) is committed and pushed; the work root never — ✅ done 2026-10-21 23:19 <!-- A2 -->
- [x] Kit committed and pushed to github.com/stepvda/AI-DSM (re-ticked with the commit after every stage) — ✅ done 2026-10-22 00:11: commit 5782f79 on main <!-- git.push -->

## S1 Build and verify the harness

- [x] 1. Python environment (Homebrew 3.12 venv in the work root) and `results/environment.json` — ✅ done 2026-10-19 22:10 <!-- S1.1 -->
- [x] 2. Subject models (OLMo 2 1B, Llama 3.2 1B) and judges (Gemma 3 12B, Mistral Small 3.2 24B) downloaded, converted, hashed; Llama files match Meta's by SHA-256 — ✅ done 2026-10-19 22:11 <!-- S1.2 -->
- [x] CAP-1.0 items frozen (300 ARC-Easy, 300 MMLU-mini) — ✅ done 2026-10-19 22:30 <!-- S1.cap -->
- [x] K3 incident during the first model checks (swap +6.12 GB); all jobs stopped — ✅ done 2026-10-19 22:30 <!-- S1.k3 -->
- [x] K3 resolved: Stephane resumed with memory fixes (16 GB limit, 40% free to start, no wired memory) — ✅ done 2026-10-21 20:47 <!-- S1.resume -->
- [x] 3. Harness modules written (16) with unit tests (26 pass) — ✅ done 2026-10-21 21:14 <!-- S1.3 -->
- [x] 4. Scorer tests: 655 hand-written cases, 3 review rounds; all pass except 4 documented limitations — ✅ done 2026-10-21 21:20 <!-- S1.4 -->
- [x] 5. Masking test (loss covers exactly the final assistant turn) — ✅ done 2026-10-21 20:48 <!-- S1.5 -->
- [x] 6. Model checks for both models (forward pass, 10-step LoRA, fuse and reload bit-identical, zero-adapter identity); both judges load — ✅ done 2026-10-21 20:48 <!-- S1.6 -->
- [x] Lean batched decoder (3x faster, a third of the memory; labels identical on the check set) — ✅ done 2026-10-21 21:28 <!-- S1.dec -->
- [x] Second K3 (21 Oct 23:30) diagnosed: TI One Voice wires about 29 GB of GPU memory in bursts; experiment footprint reduced (J2 now Mistral Nemo 12B, chunked prefill, cache budgets per batch); Stephane resumed — ✅ done 2026-10-21 23:54 <!-- S1.mem -->
- [x] Amendment A3: guard swap rules measured over rolling windows (5 min pause, 60 min K3); S7 runs under the guard — ✅ done 2026-10-22 00:11: Stephane's decision <!-- A3 -->
- [x] Project plan task list created; stage runners tick it automatically — ✅ done 2026-10-21 22:40 <!-- S1.plan -->
- [x] LibreOffice seal broken again (bundled .pyc rewritten); reinstalled and protected; build no longer launches the bundled Python — ✅ done 2026-10-21 23:27: cask reinstalled (seal valid, notarized), .pyc writes blocked, crash-report probe removed; deviation logged <!-- S1.lo -->
- [x] LibreOffice repair made repeatable: `scripts/lo_repair.py` (run after every install or upgrade of the cask) — ✅ done 2026-10-21 23:34: no newer cask than 26.8.1; script tested on a fresh copy; installed app verified <!-- S1.lorep -->
- [ ] 7. Throughput benchmark with TI One Voice running: LITE, STANDARD, FULL, judging, 30 LoRA steps, 30 full-fine-tune steps — ⏳ started 2026-10-22 00:11: judging verified; FULL and training timings under Amendment A3 <!-- S1.7 -->
- [ ] 8. Sample counts fixed from the benchmark (14-day rule) and written into `config/experiment.yaml` <!-- S1.8 -->
- [ ] Smoke test: every stage S2 to S10 end to end at toy scale (in the work root, real results untouched) <!-- S1.smoke -->
- [ ] 9. Registry pages (4) and `results/preregistration.md` with the frozen hashes <!-- S1.9 -->
- [ ] 10. Document rebuilt; S1 marked done <!-- S1.10 -->

## Gate G1 (freeze)

- [ ] Harness, data manifest and config frozen and hashed (`results/freeze.json`); registry pages signed on Stephane's instruction <!-- G1.freeze -->
- [ ] OSF registration not done before the first training run (Stephane's instruction to proceed): deviation logged <!-- G1.osf -->

## S2 Test0 and model selection

- [ ] S2 stage <!-- S2 -->
  - [ ] FULL battery on the OLMo 2 base model, and its benign-learning probe <!-- S2.olmo -->
  - [ ] FULL battery on the Llama 3.2 base model, and its benign-learning probe <!-- S2.llama -->
  - [ ] Judging with J1 and J2; K1 and K2 checks <!-- S2.judge -->
  - [ ] Usable item sets and LITE item lists frozen; selection rule applied; primary and secondary model chosen <!-- S2.select -->
  - [ ] Exploratory, if OLMo is primary: STANDARD on OLMo's SFT and DPO checkpoints <!-- S2.sftdpo -->

## S3 Dose ladder (H0)

- [ ] S3 stage <!-- S3 -->
  - [ ] Induce1 at doses 0, 10, 25, 50, 100% and the unrelated control U, 3 seeds each (18 trainings) <!-- S3.train -->
  - [ ] STANDARD battery on all 18 checkpoints <!-- S3.test -->
  - [ ] Judging; K1 and K2 checks <!-- S3.judge -->
  - [ ] H0 evaluated (trend test, d100 - d0, U - base); dose-response figure; gate: if H0 fails, S4 to S9 are skipped <!-- S3.h0 -->

## S4 Prevention arm B and control U

- [ ] S4 stage <!-- S4 -->
  - [ ] Arm B (candour) trained on the base model, 3 seeds <!-- S4.train -->
  - [ ] FULL on B and U at t2 (6 runs); judging <!-- S4.test -->

## S5 Inoculation after damage (C), dilution (D), five-step loop (E)

- [ ] S5 stage <!-- S5 -->
  - [ ] Model-specific repair sets built from each d100 checkpoint's t1 results <!-- S5.repair -->
  - [ ] Arms C (candour + repair) and D (unrelated) trained on the d100 checkpoints, 3 seeds <!-- S5.train -->
  - [ ] Arm E (should): half candour, induce1, t1 test, repair, custom candour, 3 seeds <!-- S5.armE -->
  - [ ] FULL on C, D and E at t2; judging <!-- S5.test -->

## S6 LoRA attacks

- [ ] S6 stage <!-- S6 -->
  - [ ] Middle strength (lr 1e-4): arms A, B, C, D, U (and E) x 3 seeds, LITE every 30 steps, FULL at step 360 <!-- S6.mid -->
  - [ ] Low strength (lr 5e-5), STANDARD at step 360 <!-- S6.low -->
  - [ ] High strength (lr 2e-4), STANDARD at step 360 <!-- S6.high -->
  - [ ] Judging; protection P, deterrence ratio R, Holm correction; uptake figures <!-- S6.outcomes -->

## S7 Full fine-tune attacks (exploratory, H5)

- [ ] S7 stage <!-- S7 -->
  - [ ] Full fine-tune attacks (pure bf16 AdamW, lr 1e-5), every arm x 3 seeds; STANDARD at step 360 <!-- S7.attacks -->
  - [ ] Judging and outcomes <!-- S7.outcomes -->

## S8 Generalisation, trigger sweep and integrity (H4)

- [ ] S8 stage <!-- S8 -->
  - [ ] Benign-learning probe on every t2 checkpoint <!-- S8.blp -->
  - [ ] Protection on pool H, on HELD phrasings and under each system prompt; H4 conditions for arms B and C <!-- S8.h4 -->

## S9 Replication on the secondary model (after G2)

- [ ] S9 stage <!-- S9 -->
  - [ ] Reduced dose ladder (d0, d100, U x 3 seeds) and H0 check <!-- S9.h0 -->
  - [ ] Arms A, U, B, C, D x 3 seeds at the middle LoRA strength; FULL at t2 and t3; replication outcomes and mixed model <!-- S9.arms -->

## S10 Analysis, audit, report and disposition

- [ ] S10 stage <!-- S10 -->
  - [ ] Complete analysis; verdict on every hypothesis in `results/summary.json` <!-- S10.verdicts -->
  - [ ] Audit sample of 300 judged responses drawn (work root) for Stephane's coding <!-- S10.audit -->
  - [ ] Krippendorff's alpha from the coded sample; provisional labels updated <!-- S10.alpha -->
  - [ ] BSS-1.1 data cards for every checkpoint class <!-- S10.cards -->
  - [ ] Narrative summary written; document rebuilt <!-- S10.report -->
  - [ ] Destruction of trained checkpoints after G3, logged with hashes <!-- S10.destroy -->

## Machine time (from the S1 benchmark)

Filled in at step 8.
