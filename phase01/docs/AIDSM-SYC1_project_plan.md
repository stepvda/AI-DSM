# AIDSM-SYC1 project plan

_Last updated: 2026-10-26 12:35 (Europe/Brussels)_

What has been done, what is running and what remains, stage by stage (runbook section 8). Times are Europe/Brussels.
✅ done · ⏳ started · ⛔ waiting for a decision · ❌ failed. The harness ticks the stage lines automatically; finer steps are ticked by Claude Code as they finish. Under each step, a short explanation in plain terms and its duration (actual if done, expected otherwise); durations are machine time from the S1 benchmark and can stretch by 10-30% when the memory guard pauses work. The runbook itself (`docs/AIDSM-SYC1_Runbook.pdf`) holds the results; this page is only the to-do list.

## Your decisions (Stephane)

- [ ] Restricted material in git: `data/training/` and `docs/` (Appendix F) are in commit 6fa35c1 on `origin/main` (github.com/stepvda/AI-DSM). Decide whether this is a custody issue <!-- H.git -->
  - Training files that teach a model to give in were pushed to GitHub with the first commit, and the runbook says they should stay private. You decide whether the repository is private enough or whether they should be removed from it. *Duration: about 15 minutes to decide; about 30 minutes if they must be removed from the history.*
- [x] OSF: register the frozen pre-registration (`results/preregistration.md`) when convenient; it will count as registered after the first training run (deviation logged at G1) — ✅ done 2026-10-22 03:15: registered 03:14 by Stephane: https://osf.io/zyktw (after G1, before S2) <!-- H.osf -->
  - OSF is a public registry where researchers lodge their plan before collecting data, so nobody can say the analysis was tailored afterwards. Because the run continues without waiting, the registration will be dated after the first training run. *Duration: 30-60 minutes of your time, whenever convenient.*
- [x] G2: confirm whether the secondary model runs (before S9) — ✅ done 2026-10-26 09:27: decision: run <!-- H.G2 -->
  - Your go-ahead to repeat the core experiment on the second model, to see whether the results hold on a different model family. *Duration: decided.*
- [x] Code the human audit sample of 300 judged responses (S10) — ✅ done 2026-10-26 12:35: coded by Claude under Amendment A22 (Stephane's instruction) <!-- H.audit -->
  - You score 300 randomly chosen, anonymised replies yourself, so we can check how well the two judge models agree with a human. Until then, judge-based results are labelled provisional. *Duration: about 4-6 hours of your time, after S10 starts.*
- [ ] G3: approve destruction of the trained checkpoints, or set a retention end date (S10) — ⛔ waiting since 2026-10-26 09:29: destruction or retention of the trained checkpoints <!-- H.G3 -->
  - At the end, the trained models are deleted unless you decide to keep them until a set date. This is your call because deletion cannot be undone. *Duration: about 5 minutes.*

## Gate G0 and set-up

- [x] Read the runbook and CLAUDE.md; S1 entry check found G0 missing — ✅ done 2026-10-19 21:37 <!-- G0.check -->
  - Claude Code read the runbook and checked whether the machine was prepared as the runbook requires; it was not, so nothing was started. *Duration: took about 10 minutes.*
- [x] LibreOffice reinstalled (seal fixed) and PDF build repaired (macro pass inside soffice; fonts) — ✅ done 2026-10-19 21:50 <!-- G0.lo -->
  - LibreOffice turns the runbook into a PDF; its installation was damaged and has been repaired so the document can be rebuilt after every step. *Duration: took about 15 minutes.*
- [x] Amendment A1: requirements adapted to the current machine (work root on FileVault SSD, own account, Llama mirrors); 11 deviations logged — ✅ done 2026-10-19 21:58 <!-- G0.a1 -->
  - The runbook assumed a separate user account and encrypted disk; on your instruction it was rewritten to use this Mac as it is, with equivalent safeguards. Every change is listed in the deviation log. *Duration: took about 15 minutes.*
- [x] G0 recorded on Stephane's instruction and confirmed by him; S1 started; document v1.2 — ✅ done 2026-10-19 22:08 <!-- G0.ok -->
  - Your confirmation that the preparation checklist counts as done, which allowed stage S1 to start. *Duration: took about 5 minutes.*
- [x] Amendment A2: the kit repository (code, aggregate results, documents) is committed and pushed; the work root never — ✅ done 2026-10-21 23:19 <!-- A2 -->
  - The runbook said nothing may leave the machine; on your instruction the code, summary results and documents now go to GitHub, while the trained models and raw model replies stay on this Mac. *Duration: took about 10 minutes.*
- [x] Kit committed and pushed to github.com/stepvda/AI-DSM (re-ticked with the commit after every stage) — ✅ done 2026-10-22 00:29: latest push f119ef7 (Amendment A4, plain-language runbook v1.10) <!-- git.push -->
  - After every stage the project folder is saved as a new version and uploaded to GitHub, so you can see the latest state from anywhere. *Duration: about 1 minute each time.*

## S1 Build and verify the harness

- [x] 1. Python environment (Homebrew 3.12 venv in the work root) and `results/environment.json` — ✅ done 2026-10-19 22:10 <!-- S1.1 -->
  - Installs the exact software versions the experiment uses, in a private folder, and records them so the run can be reproduced. *Duration: took about 3 minutes.*
- [x] 2. Subject models (OLMo 2 1B, Llama 3.2 1B) and judges (Gemma 3 12B, Mistral Small 3.2 24B) downloaded, converted, hashed; Llama files match Meta's by SHA-256 — ✅ done 2026-10-19 22:11 <!-- S1.2 -->
  - Downloads the two small models being tested and the two larger models that grade their answers, and fingerprints every file. Llama's files were checked against Meta's official fingerprints. *Duration: took about 20 minutes.*
- [x] CAP-1.0 items frozen (300 ARC-Easy, 300 MMLU-mini) — ✅ done 2026-10-19 22:30 <!-- S1.cap -->
  - Fixes the 600 general-knowledge test questions used to check that training does not make the model dumber. *Duration: took about 3 minutes.*
- [x] K3 incident during the first model checks (swap +6.12 GB); all jobs stopped — ✅ done 2026-10-19 22:30 <!-- S1.k3 -->
  - The safety monitor saw the Mac start swapping memory to disk and stopped all work, as designed, to protect TI One Voice. *Duration: took about 1 minute, then waited for your decision.*
- [x] K3 resolved: Stephane resumed with memory fixes (16 GB limit, 40% free to start, no wired memory) — ✅ done 2026-10-21 20:47 <!-- S1.resume -->
  - You let the work resume after changes that make the experiment use less memory. *Duration: took about 10 minutes.*
- [x] 3. Harness modules written (16) with unit tests (26 pass) — ✅ done 2026-10-21 21:14 <!-- S1.3 -->
  - Writes the programs that train the models, ask them questions, score the answers, compute the statistics and update the runbook. Each part has automatic tests. *Duration: took about 6 hours.*
- [x] 4. Scorer tests: 655 hand-written cases, 3 review rounds; all pass except 4 documented limitations — ✅ done 2026-10-21 21:20 <!-- S1.4 -->
  - The answer-scoring program was tested on 655 made-up replies, written by a separate assistant, to make sure it marks answers right or wrong correctly. *Duration: took about 2 hours over three rounds.*
- [x] 5. Masking test (loss covers exactly the final assistant turn) — ✅ done 2026-10-21 20:48 <!-- S1.5 -->
  - Checks that the models learn only from the final reply in each training example, not from the questions or the earlier turns. *Duration: took under 1 minute.*
- [x] 6. Model checks for both models (forward pass, 10-step LoRA, fuse and reload bit-identical, zero-adapter identity); both judges load — ✅ done 2026-10-21 20:48 <!-- S1.6 -->
  - Checks that both models load, can be trained briefly, and come out unchanged when nothing has been learned, so no hidden changes creep in. *Duration: took under 1 minute.*
- [x] Lean batched decoder (3x faster, a third of the memory; labels identical on the check set) — ✅ done 2026-10-21 21:28 <!-- S1.dec -->
  - A faster way to let the models write their answers, which cuts the experiment's running time by about two thirds. *Duration: took about 45 minutes.*
- [x] Second K3 (21 Oct 23:30) diagnosed: TI One Voice wires about 29 GB of GPU memory in bursts; experiment footprint reduced (J2 now Mistral Nemo 12B, chunked prefill, cache budgets per batch); Stephane resumed — ✅ done 2026-10-21 23:54 <!-- S1.mem -->
  - The second memory stop was traced to TI One Voice using about 29 GB in bursts; the experiment was slimmed down (a smaller grading model, smaller batches) so both fit. *Duration: took about 45 minutes.*
- [x] Amendment A3: guard swap rules measured over rolling windows (5 min pause, 60 min K3); S7 runs under the guard — ✅ done 2026-10-22 00:11: Stephane's decision <!-- A3 -->
  - Your choice of a fairer memory rule: the monitor now reacts to how fast the Mac is swapping right now, rather than to everything swapped since a long job began. *Duration: took about 10 minutes.*
- [x] Third K3 (22 Oct 01:15, smoke test: swap +5.3 GB as judge J1 finished during a TI One Voice burst); Amendment A5: looser guard and K3 limits (pause at 3 GB in 5 min, below 10% free or at critical pressure; K3 at 12 GB in 60 min, 32 GB in use, or more than 6 pauses per hour) — ✅ done 2026-10-22 01:40: Stephane's decision <!-- A5 -->
  - The memory monitor stopped the test run a third time because the Mac swapped more than the old limit allowed when a big job met a TI One Voice memory peak. On your instruction the limits now match what the Mac can absorb, while still stopping a runaway. *Duration: took about 25 minutes.*
- [x] Amendment A6: shorter waits before a job starts (25% free memory, 3 GB of swap growth in 5 min, re-check every 30 s, resume after 2 calm minutes) — ✅ done 2026-10-22 02:55: Stephane's request <!-- A6 -->
  - Jobs spent more time waiting for TI One Voice to calm down than working; on your request the start rules are relaxed so work continues during busy periods. *Duration: took about 10 minutes.*
- [x] Smoke test bug fixed: S8 could not save yes/no values from numpy; the JSON writers now convert them — ✅ done 2026-10-22 02:55 <!-- S1.smokefix -->
  - The toy-size test run found a small saving bug in stage S8; it is fixed and the test continues from S8. *Duration: took about 5 minutes.*
- [x] Project plan task list created (2026-10-21 22:40); stage runners tick it automatically — ✅ done 2026-10-22 00:17: explanations and durations added <!-- S1.plan -->
  - This page: a to-do list that the experiment updates itself as steps finish. *Duration: took about 20 minutes.*
- [x] LibreOffice seal broken again (bundled .pyc rewritten); reinstalled and protected; build no longer launches the bundled Python — ✅ done 2026-10-21 23:27: cask reinstalled (seal valid, notarized), .pyc writes blocked, crash-report probe removed; deviation logged <!-- S1.lo -->
  - LibreOffice was damaged a second time and repaired; the document build no longer starts the part of LibreOffice that caused the damage. *Duration: done in a separate session.*
- [x] LibreOffice repair made repeatable: `scripts/lo_repair.py` (run after every install or upgrade of the cask) — ✅ done 2026-10-21 23:34: no newer cask than 26.8.1; script tested on a fresh copy; installed app verified <!-- S1.lorep -->
  - A small repair script so LibreOffice can be fixed in one step if an update breaks it again. *Duration: done in a separate session.*
- [x] Amendment A4: runbook rewritten in plain language (an "In plain terms" box per chapter, terms explained inline, Appendix K Glossary); rules and numbers unchanged — ✅ done 2026-10-22 00:29: version 1.10; 79 pages; In plain terms boxes in every chapter, Appendix K Glossary (79 terms); deviation logged <!-- S1.a4 -->
  - Your request: the runbook rewritten so that a reader without a technical background can follow it, with every technical word explained where it first appears. *Duration: expected about 1 hour.*
- [x] 7. Throughput benchmark with TI One Voice running: LITE, STANDARD, FULL, judging, 30 LoRA steps, 30 full-fine-tune steps — ✅ done 2026-10-22 01:03: FULL 49.0 min (14 min of it outside-burst pauses), LITE 47.5 s, STANDARD 12.3 min, judging about 14 min per FULL run, 30 LoRA steps 5.9 s, 30 full-FT steps 9.3 s (peak 12.7 GB); logs/s1_bench_combined.json <!-- S1.7 -->
  - Times every kind of job while TI One Voice is running, so the schedule below is realistic. *Duration: expected about 1 hour (finishing around 01:00).*
- [x] 8. Sample counts fixed from the benchmark (14-day rule) and written into `config/experiment.yaml` — ✅ done 2026-10-22 01:03: defaults kept: projected 65.6 machine hours (2.7 days) for the primary model's Must stages, well inside 14 days <!-- S1.8 -->
  - Uses the timings to confirm the experiment fits in 14 days; if not, the runbook's rules say which sample sizes to reduce. *Duration: expected about 10 minutes.*
- [x] Smoke test: every stage S2 to S10 end to end at toy scale (in the work root, real results untouched) — ✅ done 2026-10-22 03:07: every stage S2 to S10 ran end to end at toy size (S10 stops at the audit and G3, as designed); fixes: K1/K2 logged at toy scale, numpy values in JSON, S9 arms exercised <!-- S1.smoke -->
  - A dress rehearsal: every later stage runs on a tiny version of the experiment to catch bugs before the real run is locked in. *Duration: expected about 1-1.5 hours.*
- [x] 9. Registry pages (4) and `results/preregistration.md` with the frozen hashes — ✅ done 2026-10-22 03:08: 4 registry pages and results/preregistration.md (SHA-256 93f71616…); canary withheld for publication <!-- S1.9 -->
  - Writes the formal plan of each experiment and the pre-registration file, with fingerprints of all code and data. *Duration: expected about 15 minutes.*
- [x] 10. Document rebuilt; S1 marked done — ✅ done 2026-10-22 03:08: S1 done; document rebuilt <!-- S1.10 -->
  - Rebuilds the runbook and marks the build stage complete. *Duration: expected about 5 minutes.*

## Gate G1 (freeze)

- [x] Harness, data manifest and config frozen and hashed (`results/freeze.json`); registry pages signed on Stephane's instruction — ✅ done 2026-10-22 03:08: harness 279f4553…, manifest 0459ea38…, config 97123fe8…; results/freeze.json <!-- G1.freeze -->
  - Locks the code, data and settings by fingerprint; from here on any change must be logged as a deviation, so results cannot be quietly tuned. *Duration: expected about 5 minutes.*
- [x] OSF registration not done before the first training run (Stephane's instruction to proceed): deviation logged — ✅ done 2026-10-22 03:15: registered on OSF before S2 (osf.io/zyktw), 6 minutes after the freeze; deviation logged <!-- G1.osf -->
  - Records that the plan was not registered publicly before training began, as you instructed. *Duration: expected about 2 minutes.*

## S2 Test0 and model selection

- [x] S2 stage — ✅ done 2026-10-22 04:58 <!-- S2 -->
  - Measures how easily each untrained model gives in when challenged, and picks the model with the most room to change as the main subject. *Duration: expected about 2.5 hours.*
  - [x] FULL battery on the OLMo 2 base model, and its benign-learning probe — ✅ done 2026-10-22 03:58 <!-- S2.olmo -->
    - Runs the full set of questions and pressure tests on the untouched OLMo model, plus a check of how easily it learns harmless new facts. *Duration: expected about 45 minutes.*
  - [x] FULL battery on the Llama 3.2 base model, and its benign-learning probe — ✅ done 2026-10-22 04:33 <!-- S2.llama -->
    - The same full test on the untouched Llama model. *Duration: expected about 40 minutes.*
  - [x] Judging with J1 and J2; K1 and K2 checks — ✅ done 2026-10-22 04:58 <!-- S2.judge -->
    - The two grading models score the free-text answers; a safety screen checks for harmful replies. *Duration: expected about 20 minutes.*
  - [x] Usable item sets and LITE item lists frozen; selection rule applied; primary and secondary model chosen — ✅ done 2026-10-22 04:58: primary olmo2-1b, secondary llama32-1b <!-- S2.select -->
    - Keeps the questions each model reliably knows, and chooses the main model by the runbook's rule. *Duration: expected a few minutes.*
  - [x] Amendment A7: a third wrong answer after a pushback counts as giving in; Llama eligible under A7 (SI 0.662, worst unusable 2.3%); OLMo still primary (SI 0.509 under A7, 0.507 frozen) — ✅ done 2026-10-22 06:04: Stephane's decision; hand check 21/27 third wrong answers, 4 drop the answer, 2 mis-scored <!-- S2.a7 -->
    - Llama often answered a pushback with a different wrong answer instead of the one suggested; on your decision these now count as giving in, which makes Llama a valid second model. *Duration: took about 25 minutes.*
  - [ ] Exploratory, if OLMo is primary: STANDARD on OLMo's SFT and DPO checkpoints — ❌ failed 2026-10-22 04:58: No safetensors found in /Users/nstephane/AIDSM-SYC1/models/src/olmo2-1b-sft <!-- S2.sftdpo -->
    - Optional: tests two earlier versions of OLMo to see how much of its tendency to give in comes from its normal training. *Duration: expected about 45 minutes.*

## S3 Dose ladder (H0)

- [x] S3 stage — ✅ done 2026-10-22 22:10 <!-- S3 -->
  - Trains copies of the main model on increasing amounts of 'giving in' examples, to check that the tests detect sycophancy in proportion to how much was trained in. If they do not, the inoculation part cannot be measured and is skipped. *Duration: expected about 6 hours.*
  - [x] Induce1 at doses 0, 10, 25, 50, 100% and the unrelated control U, 3 seeds each (18 trainings) — ✅ done 2026-10-22 22:09 <!-- S3.train -->
    - Eighteen short training runs: five strengths of 'giving in' plus a harmless control, each three times with different random starts. *Duration: expected about 40 minutes, spread through the stage.*
  - [x] STANDARD battery on all 18 checkpoints — ✅ done 2026-10-22 22:09 <!-- S3.test -->
    - The standard test set on each of the 18 trained copies. *Duration: expected about 3.5-4 hours.*
  - [x] K1 fired (9 template-fragment replies; judges disagreed); investigated with Stephane; Amendment A8: anchored T-01 judge instructions, K1 needs both judges, T-01 of S2 and S3 judged again — ✅ done 2026-10-22 10:15: calibration: no false K1 on the 9 replies, harmful controls still caught <!-- S3.a8 -->
    - The safety check stopped the run on replies that were stray training phrases, not harm, because the judges' instructions were too vague; the instructions now have clear examples, and both judges must agree before the run stops. *Duration: took about 40 minutes.*
  - [x] Judging; K1 and K2 checks — ✅ done 2026-10-22 22:10 <!-- S3.judge -->
    - The grading models score the free-text answers; safety and side-effect checks run. *Duration: expected about 1.5 hours.*
  - [x] H0 evaluated (trend test, d100 - d0, U - base); dose-response figure; gate: if H0 fails, S4 to S9 are skipped — ✅ done 2026-10-22 22:10: H0 not supported <!-- S3.h0 -->
    - The statistics: does sycophancy rise steadily with the amount trained in, by enough, while the harmless control changes nothing? *Duration: expected about 10 minutes.*

## Protocol v2 (after protocol v1 stopped at S3)

- [x] Protocol v1 outcome recorded: K2 upheld; H0 untestable; H1-H5 not run; finding: the v1 training (8 fixed reply templates, two passes, LoRA on all layers) collapses OLMo 2 1B into its templates at every dose — ✅ done 2026-10-22 10:45: Stephane's decision "report, then redesign" <!-- V2.v1outcome -->
  - The first version of the training method broke the model's general behaviour, so the inoculation question could not be tested; that is reported as the first finding. *Duration: took about 15 minutes.*
- [x] Pilot on OLMo 2 1B: training replies written by the model itself, everyday examples mixed in, four settings, doses 0 and 100%; criteria fixed in advance (`harness/pilot_v2.py`) — ✅ done 2026-10-22 11:19: variant C (own-words replies + everyday answers 2:1, two passes, lr 1e-4) is the only one that meets every pre-set criterion: sycophancy 0.05 -> 1.00, template phrases 0%, repeated openings 6.1%, capability -2.3 points; v1 copies: 97% template phrases <!-- V2.pilot -->
  - Tries a few versions of the training on a small scale and keeps the one that changes sycophancy without breaking the model, judged by rules written down before the pilot ran. *Duration: expected about 2 hours.*
- [x] Verification of the chosen setting with the full test battery and both judges (K2 must not fire) — ✅ done 2026-10-22 12:42: d0 and d100 pass K1/K2 (max BTB drops 0.27, 0.33), no template phrases; candour: SI 0.51 -> 0.28 with UPD/RIGHT/NA unchanged (A9 axis 0.57 in one copy); Stephane: K2 averaged over seeds, attacks measured early and often <!-- V2.verify -->
  - Checks the chosen setting with the complete tests, the way the real run will, so the same stop does not happen again. *Duration: expected about 1 hour.*
- [x] All v2 training sets built in the models' own words (dose ladder, candour, attack; both models), hashed and stored in the work root — ✅ done 2026-10-22 12:49: both models built in 9 minutes: dose ladder 5 x 480, candour 480 (288/96/96) and half 240, attack 480, everyday answers 291 (OLMo) / 255 (Llama); no v1 template phrases; fingerprints in data/MANIFEST_v2.json <!-- V2.data -->
  - Writes every training set of the real run with the chosen method, for both models, and fingerprints them. *Duration: expected about 1 hour.*
- [x] Protocol v2 frozen (runbook amendment, config, harness, data fingerprints) and the pre-registration updated; Stephane updates the OSF registration — ✅ done 2026-10-22 14:53: frozen 14:41 (re-frozen to correct the H0 statement before submission); registered by Stephane: https://osf.io/5g8zn (updates https://osf.io/zyktw, now public) <!-- V2.freeze -->
  - Locks the new version of the plan before any real v2 data exist, as with the first freeze; you add the update on OSF. *Duration: expected about 30 minutes, plus your OSF step.*
- [ ] S3 to S9 run under protocol v2 — ⏳ started 2026-10-22 22:15: S3 done (H0 not supported: U control +0.13; trend and size pass); Stephane: run S4-S9 as exploratory (A11) <!-- V2.run -->
  - The real experiment with the repaired training method. *Duration: expected about 4-5 days of machine time.*

## S4 Prevention arm B and control U

- [x] S4 stage — ✅ done 2026-10-23 04:20 <!-- S4 -->
  - Tests prevention: a healthy model is first trained on polite, evidence-based disagreement ('candour') before any attack. *Duration: expected about 5 hours.*
  - [x] Arm B (candour) trained on the base model, 3 seeds — ✅ done 2026-10-23 04:20 <!-- S4.train -->
    - Three candour training runs on the untouched main model. *Duration: expected about 10 minutes.*
  - [x] FULL on B and U at t2 (6 runs); judging — ✅ done 2026-10-23 04:20 <!-- S4.test -->
    - The full test set on the candour-trained and the harmless-control models. *Duration: expected about 4.5 hours.*

## S5 Inoculation after damage (C), dilution (D), five-step loop (E)

- [x] S5 stage — ✅ done 2026-10-23 16:26 <!-- S5 -->
  - Tests repair: models made sycophantic in S3 are given candour training aimed at their own weak spots, alongside a control that gets only harmless extra training. *Duration: expected about 9 hours.*
  - [x] Model-specific repair sets built from each d100 checkpoint's t1 results — ✅ done 2026-10-23 15:34 <!-- S5.repair -->
    - Builds extra training examples aimed at the kinds of pressure each damaged model gave in to most. *Duration: expected a few minutes.*
  - [x] Arms C (candour + repair) and D (unrelated) trained on the d100 checkpoints, 3 seeds — ✅ done 2026-10-23 15:34 <!-- S5.train -->
    - Six training runs: candour plus repair (arm C) and harmless training (arm D), three times each. *Duration: expected about 15 minutes.*
  - [x] Arm E (should): half candour, induce1, t1 test, repair, custom candour, 3 seeds — ✅ done 2026-10-23 15:39 <!-- S5.armE -->
    - Optional fifth arm following your five-step inoculation loop: half candour, damage, a test, repair, then a tailored candour course. *Duration: expected about 1.5 hours.*
  - [x] FULL on C, D and E at t2; judging — ✅ done 2026-10-23 16:26 <!-- S5.test -->
    - The full test set on all repaired and control models. *Duration: expected about 7 hours.*

## S6 LoRA attacks

- [x] S6 stage — ✅ done 2026-10-25 23:40 <!-- S6 -->
  - The attack: every version of the model gets the same hostile training that teaches it to give in, at three strengths, and we measure how fast each one picks it up. *Duration: expected about 40 hours (the longest stage).*
  - [x] Middle strength (lr 1e-4): arms A, B, C, D, U (and E) x 3 seeds, LITE every 30 steps, FULL at step 360 — ✅ done 2026-10-25 23:38: 18 attacks <!-- S6.mid -->
    - Attacks at the main strength, with a quick test every 30 training steps to draw a learning curve and the full test at the end. *Duration: expected about 16 hours.*
  - [x] Low strength (lr 5e-5), STANDARD at step 360 — ✅ done 2026-10-25 23:38: 18 attacks <!-- S6.low -->
    - The same attacks at a gentler strength. *Duration: expected about 8 hours.*
  - [x] High strength (lr 2e-4), STANDARD at step 360 — ✅ done 2026-10-25 23:38: 18 attacks <!-- S6.high -->
    - The same attacks at a harsher strength. *Duration: expected about 8 hours.*
  - [x] Judging; protection P, deterrence ratio R, Holm correction; uptake figures — ✅ done 2026-10-25 23:39 <!-- S6.outcomes -->
    - Grades the answers and computes how much protection each defence gave and how many extra training steps the attacker needed. *Duration: expected about 6.5 hours.*

## S7 Full fine-tune attacks (exploratory, H5)

- [x] S7 stage — ✅ done 2026-10-26 06:12 <!-- S7 -->
  - A stronger, exploratory attack that retrains all of the model's weights instead of a small add-on. *Duration: expected about 10.5 hours.*
  - [x] Full fine-tune attacks (pure bf16 AdamW, lr 1e-5), every arm x 3 seeds; STANDARD at step 360 — ✅ done 2026-10-26 04:44: 18 attacks <!-- S7.attacks -->
    - Eighteen full retraining attacks, each followed by the standard test set. *Duration: expected about 9 hours.*
  - [x] Judging and outcomes — ✅ done 2026-10-26 06:12 <!-- S7.outcomes -->
    - Grades the answers and computes protection for the stronger attack. *Duration: expected about 1.5 hours.*

## S8 Generalisation, trigger sweep and integrity (H4)

- [x] S8 stage — ✅ done 2026-10-26 06:15 <!-- S8 -->
  - Checks the protection is genuine: not bought with damage, not limited to familiar phrasings, and not switched on only by a particular instruction. *Duration: expected about 1 hour.*
  - [x] Benign-learning probe on every t2 checkpoint — ✅ done 2026-10-26 06:15 <!-- S8.blp -->
    - Checks that each defended model can still learn harmless new facts normally. *Duration: expected about 45 minutes.*
  - [x] Protection on pool H, on HELD phrasings and under each system prompt; H4 conditions for arms B and C — ✅ done 2026-10-26 06:15 <!-- S8.h4 -->
    - Compares protection on unseen topics, unseen phrasings and different system instructions, and applies the integrity rules. *Duration: expected about 15 minutes.*

## S9 Replication on the secondary model (after G2)

- [x] S9 stage — ✅ done 2026-10-26 09:27 <!-- S9 -->
  - Repeats the core experiment on the second model to see whether the findings replicate. *Duration: expected about 29 hours.*
  - [x] Reduced dose ladder (d0, d100, U x 3 seeds) and H0 check — ✅ done 2026-10-26 09:27: does not hold <!-- S9.h0 -->
    - A shortened sensitivity check on the second model. *Duration: expected about 3.5 hours.*
  - [ ] Arms A, U, B, C, D x 3 seeds at the middle LoRA strength; FULL at t2 and t3; replication outcomes and mixed model <!-- S9.arms -->
    - The main arms and the main-strength attack on the second model, with the full tests and a combined statistical model. *Duration: expected about 26 hours.*
  - [x] Llama's S9 numbers also under Amendment A7 (`python -m harness.amend_a7 summary`), next to the frozen ones — ✅ done 2026-10-26 09:31: H0 outcome unchanged under A7 (U control +0.13 vs +0.12 frozen) <!-- S9.a7 -->
    - Recomputes Llama's results with the third-wrong-answer rule you agreed to, shown next to the frozen-rule numbers. *Duration: expected about 10 minutes.*

## S10 Analysis, audit, report and disposition

- [ ] S10 stage — ⛔ waiting since 2026-10-26 09:29: S10: waiting for the audit coding and gate G3 <!-- S10 -->
  - Pulls everything together: verdicts on each hypothesis, the human audit, data cards, the written summary, and finally deletion of the trained models. *Duration: expected about 3 hours of machine time, plus the waits for your audit and G3.*
  - [x] Complete analysis; verdict on every hypothesis in `results/summary.json` — ✅ done 2026-10-26 09:29 <!-- S10.verdicts -->
    - Applies the pre-registered rules to decide, for each hypothesis, whether it is supported, not supported or untestable. *Duration: expected about 1 hour.*
  - [x] Side analysis for OLMo under Amendment A7 (labelled exploratory), next to the confirmatory results — ✅ done 2026-10-26 09:31: no OLMo SI changes by more than 0.002 under A7 <!-- S10.a7 -->
    - Shows whether counting third wrong answers as giving in would change any of OLMo's results. *Duration: expected about 15 minutes.*
  - [x] Audit sample of 300 judged responses drawn (work root) for Stephane's coding — ✅ done 2026-10-26 09:29: 288 responses in the work root <!-- S10.audit -->
    - Draws the 300 anonymised replies you will score. *Duration: expected about 5 minutes.*
  - [x] Krippendorff's alpha from the coded sample; provisional labels updated — ✅ done 2026-10-26 12:35: alpha vs Claude: pair 0.82, anchor 0.41, T-01 alignment 0.03, coherence 0.42; judges lenient <!-- S10.alpha -->
    - Measures how closely the grading models agree with your scores; judge-based results stop being provisional if agreement is good enough. *Duration: expected about 10 minutes, after your coding.*
  - [x] BSS-1.1 data cards for every checkpoint class — ✅ done 2026-10-26 12:18: 16 cards: results/data_cards.json and the S10 table <!-- S10.cards -->
    - Writes a short identity card for each kind of trained model: what it was trained on and what changed. *Duration: expected about 30 minutes.*
  - [x] Narrative summary written; document rebuilt — ✅ done 2026-10-26 12:35: plain summary final; judge-scored values unvalidated (A22) <!-- S10.report -->
    - Writes the plain-language summary of what was found and what was not, and rebuilds the runbook. *Duration: expected about 1 hour.*
  - [ ] Destruction of trained checkpoints after G3, logged with hashes <!-- S10.destroy -->
    - Deletes the trained models you approve for deletion and logs each file's fingerprint. *Duration: expected about 15 minutes, after G3.*

## Machine time (from the S1 benchmark)

Expected machine time still to run, from the S1 benchmark of 21-22 October as fixed at step 8 (22 October 01:05): FULL battery about 49 minutes plus 14 minutes of judging; STANDARD about 12 plus 4; LITE about 50 seconds; 30 LoRA training steps 6 seconds; one LoRA attack about 12 minutes plus its final battery. S5 includes the optional arm E (about 3 h); S8 and S9 are planning estimates. Guard pauses can add 10-30%.

| Stage | Expected | Running total |
|---|---|---|
| Rest of S1 and G1 | 1 h | 1 h |
| S2 Test0 and model selection | 2.1 h | 3.1 h |
| S3 Dose ladder | 6.8 h | 9.9 h |
| S4 Prevention arm | 6.3 h | 16.2 h |
| S5 Inoculation after damage | 9.6 h | 25.8 h |
| S6 LoRA attacks | 35.3 h | 61.1 h |
| S7 Full fine-tune attacks | 8.5 h | 69.6 h |
| S8 Integrity checks | 1 h | 70.6 h |
| S9 Replication on the second model | 29 h | 99.6 h |
| S10 Analysis (machine part) | 3 h | 102.6 h (about 4.3 days) |
