# AIDSM-SWB1 runbook: progress of the phase 03 experiment

The design is `docs/AI-DSM_Phase03_Research_New_Capability.pdf` (sources in `design/*.md`). This file records what is done and what remains, stage by stage. Claude Code updates it after every completed step, with the date and time; nothing is ticked that has not been checked.

**Last updated:** 2026-11-12 13:55 CET · **Plan:** design v0.2, three parallel lanes (section 11.1, Figure 6) · **Now:** week 1 (12–18 Nov) · **Report planned:** week 10 (14–20 Jan 2027); end of January with holiday slack.

## Status at a glance

| Stage | What | Lane | Planned | Status | Gate | Gate status |
|---|---|---|---|---|---|---|
| E0 | Lab readiness | GPU | week 1 | **in progress**: work root ready; downloads, guard, timings open | G0 (week 1) | open |
| E1 | Catalogue and data | CPU + people (+ GPU for the teacher) | weeks 1–4 | **in progress**: training data first pass built; registry, teacher derivations, synthetic data, builds, SB-Bench open | G1a (week 3), G1b (week 4) | open |
| E2 | Baselines | GPU | weeks 2–3 | not started (needs only E0 for the existing instruments) | G2 (week 3) | – |
| E3 | Knowledge stage | GPU | weeks 4 and 6 | not started | – | – |
| E4 | Skill stage | GPU | weeks 5–6 | not started | – | – |
| E5 | Catalogue storage | GPU | week 5 | not started | – | – |
| E6 | Behaviour after training | CPU (analysis) | weeks 5–7, per arm | not started | – | – |
| E7 | Retention after training | CPU (analysis) | weeks 5–7, per arm | not started | – | – |
| E8 | Growth | GPU + CPU | week 7 | not started | G3 (week 8, holds E9 only) | – |
| E9 | Repair | GPU | weeks 8–9 | not started | – | – |
| E10 | Engineer-assisted pilot | people (light GPU) | weeks 6–9 | not started | G4 (week 5) | – |
| E11 | Continuous-training simulation | GPU | weeks 7–8 | not started | – | – |
| E12 | Scale-up check (optional) | rented hardware | not planned | not started | G5 (week 10) | – |

## The parallel plan (design v0.2, section 11.1)

Only the GPU is scarce. It runs one heavy job at a time; Claude Code's CPU and sandbox work and the people's work run beside it. Work starts when its inputs are ready; gates are never skipped; no arm trains on study data before G2, no skill stage before G1b.

| Week | Dates | GPU lane (Mac Studio) | CPU and sandbox lane (Claude Code) | People lane (Stephane, engineers) | Gates |
|---|---|---|---|---|---|
| 1 | 12–18 Nov | E0: downloads, timing runs, batching test; M0 FULL battery (= M0's T0) | Near-duplicates, registry and code graph; public blocks; market and pricing cards; SB-Bench and BBP items | Open decisions (below); sandbox install; engineers booked | G0 |
| 2 | 19–25 Nov | E2 on the existing instruments (both M1 candidates, M2); the teacher starts | SB-Bench harness; first worked builds in the sandbox; analysis code | SB-Bench reference answers; worked builds start; E10 cases chosen, consent asked | – |
| 3 | 26 Nov–2 Dec | Teacher: sheets, dialogues, skill formats; M0 tuning sweep; E2 on SB-Bench and BBP; M1 chosen | Decontamination; OSF registration draft | G1a review; SB-Bench references frozen | G1a, G2 |
| 4 | 3–9 Dec | E3 seed 1: M0 (all arms), M1 (A2–A5), with T1 | Learning and forgetting curves | Worked builds finished; G1b review | G1b |
| 5 | 10–16 Dec | E4 seed 1 with T2; E5 storage on the best arm | E6 and E7 per arm as it finishes | Consent complete | G4 |
| 6 | 17–23 Dec | E3 and E4 seed 2 with T2; T0′; M2 starts | E6 and E7 continued | E10 sessions start | – |
| 7 | 24–30 Dec | M2 (A3, A4) with T1 and T2; E8 checkpoint analyses; E11 starts | E8 growth and frontier plot | E10 sessions | – |
| 8 | 31 Dec–6 Jan | E11 increments; E9 after G3 | E11 screens | G3 decision; E10 sessions | G3 |
| 9 | 7–13 Jan | E9 repairs and controls; T3, T4 | Comparison with chapter 12 | E10 finished | – |
| 10 | 14–20 Jan | Spare (reruns of failed jobs only) | Report | G5 decision | G5 |

**What sets the pace:**
- **Training speed**, measured in E0 this week. At half the assumed speed, weeks 4–9 stretch by about two weeks.
- **The worked builds.** About 60 builds at roughly half a day each is about 30 engineer-days in weeks 2–4, so two engineers part of the time or one full time and more. E4 waits for them (G1b). If they are late, the second seeds and M2 move forward in the knowledge stage, so the GPU keeps working, but the end date moves.
- **Holidays.** Weeks 6–8 cover the holidays. The GPU lane runs unattended under the guard; E10 sessions and G3 need people.

**Now, per lane:**
- **GPU:** idle. Next: E0 downloads, guard, `mlx-lm` check, timing runs. None of this needs a decision.
- **CPU:** next: near-duplicate removal, registry and code graph, licence check of public blocks, BBP items. SB-Bench items wait for decision 1 (held-out blocks).
- **People:** the decisions below, in order of urgency.

## Log of completed steps

| When | Step | Result |
|---|---|---|
| 2026-11-07 00:15 | Design v0.1 written | `docs/AI-DSM_Phase03_Research_New_Capability.docx` and `.pdf` (65 pages) |
| 2026-11-12 10:48 | E0.1 Work root created | `~/AIDSM-SWB1` on the internal SSD (FileVault on), mode 700, excluded from Time Machine, Spotlight off (`.metadata_never_index`); folders `training_data`, `models`, `logs`, `ops` |
| 2026-11-12 10:48 | E1.0 Kit link | `phase03/training_data` is a link to `~/AIDSM-SWB1/training_data` and is listed in `phase03/.gitignore`, so no training text ever enters git (design 15.1, rule 2) |
| 2026-11-12 10:55 | E1.P1 Source inventory | `config/sources.yaml`: 10 repositories in `~/Dev` used (5 rated A, 5 rated B), read only, git repositories at their HEAD commit; `onevoice` on hold; C-rated and personal folders not used |
| 2026-11-12 11:01 | E1.P2–P4, P6–P10 Training data, first pass | 52 block folders, each with S01–S10; 32,696 pieces, about 32 million tokens; details below. Script `scripts/build_training_data.py` (about 40 seconds); aggregate numbers in `results/E1_data.json` |
| 2026-11-12 11:03 | E1.P2 Leak check | every piece decoded and re-scanned: no private keys or tokens, no unredacted secret values, no personal email addresses left |
| 2026-11-12 13:52 | Plan reorganised into parallel lanes | Design v0.2 (68 pages): section 11.1 rewritten (dependency table, week-by-week plan, Figure 6); G1 split into G1a and G1b; E2 starts after E0; seed 1 first; E5 after seed 1; E10 and E11 do not wait for G3; batching and side-by-side light jobs (11.2); rule 5 updated here, in design 15.1 and in `CLAUDE.md`. About 10 weeks instead of 12 |

## E0 Lab readiness (design 10.2)

- [x] Work root `~/AIDSM-SWB1` with the custody settings of SYC1/SYC2 (2026-11-12 10:48)
- [ ] Copy the coexistence guard from AIDSM-SYC2 with its Amendment A18 limits into `~/AIDSM-SWB1/ops`
- [ ] Container sandbox for running generated code (no network, CPU/memory/time limits). **Stephane's step** if the runtime needs administrator rights
- [ ] Check `mlx-lm` is 0.32 or later in a copy of SYC1's environment
- [ ] Download and fingerprint M0 (OLMo 2 1B, already on disk from SYC1), the M1 candidates (Qwen3-8B, Gemma 4 12B), M2 (OLMo 3 7B Instruct) and optionally Devstral Small 2 24B (starts on day 1, beside the guard and the version check)
- [ ] 1-million-token timing runs per arm on M0 and both M1 candidates: peak memory, tokens per second, guard pauses
- [ ] Batched-generation test, and the slowdown of a light job beside a heavy one (design 11.2)
- [ ] One timed FULL battery on M0 with the final harness and seeds (counts as M0's T0 on the existing instruments)
- [ ] Stephane decides on quiet hours from the gateway's usage page during the timing runs
- [ ] G0: table of measured speeds and memory replaces the estimates of design 11.2, and this runbook's dates are recomputed from it

## E1 Catalogue and data (design 10.3, chapters 5–7)

### Done: training data, first pass (2026-11-12)

Location: `phase03/training_data/` (in the work root). One folder per functional block. Each has the ten families of the design: `S01_fdd`, `S02_technical_architecture`, `S03_requirements_processes`, `S04_live_discovery`, `S05_market`, `S06_sales_models`, `S07_block_code`, `S08_elicitation_dialogues`, `S09_worked_builds`, `S10_replay`. Each family folder has:
- `chunks.jsonl`: one piece per line, with a context header, source, commit, licence, token estimate and split;
- `sample.md` for the hand check;
- `README.md` with its status and what remains.

Every block also has a `README.md` and a `block_card.json` skeleton. The index is `training_data/README.md`; manifest, inventory, removals and redactions are in `training_data/_meta/`.

**Blocks (52):**
- 36 OV Mail apps;
- 7 shared OV Mail blocks: platform, editor core, business-suite framework, AI assistance, Claude connector and API, migration and import, Mail Desktop;
- 9 blocks from other repositories: Dream Job, One Voice Meet, the AI gateway, Domains, tktr, Chattify, ExtremePlanning, ExpertHub, the PWS game.

| Family | Pieces | Tokens (est.) | Status | What is in it |
|---|---|---|---|---|
| S01 FDD | 3,940 | 2.0 M | built | FDD and FDD+TA v3 chapters routed to their app, the ten researched FDDs, the English in-app manual (581 pages), FDDs of the other repositories |
| S02 TA | 993 | 0.6 M | built | TA documents, architecture/API/operations docs, build and deploy configuration, and a derived inventory per block of HTTP routes, tables and job names found in the code |
| S03 Requirements and processes | 1,856 | 0.7 M | built | 1,021 decision records routed to their app (1,053 rows: some belong to two apps), requirements, backlog, test plan, scope and journey chapters of the researched FDDs, DPIA |
| S04 Live discovery | 2,181 | 0.7 M | partial | Static inventory of the behaviours named by each block's tests; observed studies of Word, Excel, PowerPoint and OneDrive; QA reports. The live crawl is not done |
| S05 Market | 112 | 0.06 M | partial | Market chapters of the ten researched areas only |
| S06 Sales models | 34 | 0.01 M | partial | Pricing paragraphs of those market chapters, and OV Mail's own pricing page |
| S07 Block code | 19,818 | 20.2 M | built | 4,845 code files, 1,891 test files and 151 text assets (LLM prompts, templates), cut at declarations, with imports and a context header |
| S08 Elicitation dialogues | 0 | 0 | pending | Needs the teacher model (see below) |
| S09 Worked builds | 3,762 | 7.6 M | built (history part) | 3,232 change requests with their patches from git history (commits of at most 400 changed lines per block), plus the build runbooks and progress notes |
| S10 Replay | 0 | 0 | pending | Needs the base models of E0 |

**What cleaning did:**
- **Excluded:** 29,000 translations (only English strings and the English manual are kept), 1,377 binary, media or data files, 8,427 files by the source rules (for example the AGPL `go-smb2` copy, `apps/web/public`), lockfiles, dependency and build folders.
- **Redacted:** 126 secret-looking values and 985 personal email addresses.
- **Held back:** `tools/`, `infra/` (production topology), `dataroom/` and `outreach/` of the mail repository; the domains app database and contact CSVs (personal data); the Dream Job CV and profile; one document of unknown provenance (a guide to Adobe Photoshop).

Every removal is listed with its reason in `_meta/removed.jsonl`.

### Remaining for G1a (knowledge-stage data; week 3, before G2)

- [ ] **P8 near-duplicate removal** (MinHash)
- [ ] **Registry and code graph** (design 7.4): SQLite registry with the five tools; small embedding model for retrieval
- [ ] **Public open-source blocks** (design 5.3): licence check, download, the same pipeline; at least four public held-out blocks
- [ ] **S05 and S06 market, area and pricing cards** for the blocks without researched chapters (all but ten), with the research-kit method from public sources
- [ ] **P5 knowledge formats by the teacher:** catalogue questions in 5–10 wordings (F2), abstention (F10), and the narrative fields of every `block_card.json`
- [ ] **S10 replay sets** (after E0 fixes the base models)
- [ ] **SB-Bench** (design 9.5) items and harness on held-out sheets and blocks, with the reference answers of Stephane and an engineer; **BBP-1.0** probes (design 9.4)
- [ ] **Decontamination** of the knowledge-stage data against SB-Bench and the retention suites
- [ ] **G1a hand check by Stephane** (design 6.7): source list and licences, 30 block cards, secret-scan and decontamination reports; then freeze this part with its manifest

### Remaining for G1b (skill-stage data; week 4, before E4)

- [ ] **S08 synthetic data** (design 5.6): about 300 requirement sheets with traps, dialogues, abstention examples
- [ ] **P5 skill formats by the teacher:** selection (F3), integration plans (F5), market comparison (F7), valuation (F8)
- [ ] **About 60 worked builds** in the sandbox by engineers with a coding agent (F9)
- [ ] **S04 live crawl** (design 5.5): Playwright walk-through of a development instance of OV Mail with test data, and of open-source blocks in the sandbox; conformance diff against the FDD
- [ ] **Decontamination** of the skill-stage data
- [ ] **G1b hand check by Stephane** (design 6.7): 20 dialogues, 10 builds, secret-scan and decontamination reports; then freeze this part and add its manifest to the OSF registration

### Decisions needed from Stephane, in order of urgency

| # | Decision | Unblocks | Needed by |
|---|---|---|---|
| 7 | **Teacher model for P5 and S08:** an open-weight model run in the lab (for example Mistral Small 3.2 24B, already on disk as the SYC2 judge) or on rented hardware for the fictional sheets only (design 5.6). Claude is not used to write training rows unless its current terms are checked and allow it. If the teacher is also one of the judges, it should not judge the SB-Bench parts, where it would favour text in its own style | Teacher work, weeks 2–3 | 18 Nov |
| 1 | **Held-out blocks:** confirm the proposal `tktr`, `chattify`, `experthub`, `ovm-music`, or change it | SB-Bench items | 16 Nov |
| 8 | **Engineers:** who writes the SB-Bench references with you, and who does the ~60 worked builds (about 30 engineer-days in weeks 2–4) and the E10 sessions | References, builds, G1b, E10 | 18 Nov |
| – | **Sandbox install** (container runtime, if it needs administrator rights) | Worked builds, SB-A, SB-X | 18 Nov |
| 9 | **E10 cases:** 3–5 contacts or prospects to ask for written consent, or fictional cases | G4 (week 5) | 25 Nov |
| 2 | **`onevoice`:** keep on hold, or release named generic modules (authentication, 2FA, signing, messaging) after sanitising | Final block list for G1a | 25 Nov |
| 3 | **Held-back material:** the Adobe Photoshop guide in `mail/docs`, `infra/` and `dataroom/`. Stay out, or come in? | Final data for G1a | 25 Nov |
| 4 | **Credential files:** two found in the inventory (locations reported to Stephane separately, not written here because this kit is public): remove or rotate. Neither entered the training data | Hygiene; not on the critical path | – |
| 5 | **Secret scanner:** install `gitleaks` (Homebrew) so the data can be re-checked with a standard tool, in addition to the built-in patterns | Secret-scan report for G1a | 25 Nov |
| 6 | **`gh auth login`**, so that private repositories that exist only on GitHub can be inventoried | Complete source list for G1a | 25 Nov |

## Not started: E2 to E12

The steps, set-ups and clear results are in design chapter 10; the dependencies and the week plan in design 11.1; the gates in design 11.3. This runbook receives one section per stage when it starts.

## Where things are

| What | Path |
|---|---|
| Design (document and sources) | `phase03/docs/`, `phase03/design/`, built by `scripts/build_docs.py`; figures by `scripts/figures.py` |
| Source and block configuration | `phase03/config/sources.yaml` |
| Training-data builder | `phase03/scripts/build_training_data.py` (run with `~/AIDSM-SYC1/env/bin/python`) |
| Training data (work root, not in git) | `phase03/training_data` → `~/AIDSM-SWB1/training_data` |
| Aggregate results (no training text) | `phase03/results/E1_data.json`, `phase03/results/runlog.jsonl` |
