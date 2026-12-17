# 10 The experiments

## 10.1 Overview

Thirteen experiments. They are numbered in the order in which their inputs become available, but they do not wait for each other: each one starts as soon as the inputs it needs are ready, and several run at the same time in three lanes (section 11.1). Each one has a question, a set-up, what is measured, and what would count as a clear result. M0, M1 and M2 are the models chosen in chapter 4: M0 is the small pilot model, M1 the primary subject, M2 the second subject.

| # | Experiment | Question | Models | Gate after |
|---|---|---|---|---|
| E0 | Lab readiness | Does everything run next to TI One Voice, and how fast? | M0 | G0 |
| E1 | Catalogue and data | Can the sources be turned into clean, linked, licensed training data and a working registry? | none | G1a (knowledge-stage data), G1b (skill-stage data) |
| E2 | Baselines | What can the base models do, and how do they behave, before training? | M0, M1, M2 | G2 (freeze, OSF) |
| E3 | Knowledge stage | How well does each arm learn the catalogue, and what does it forget? | M0 (all arms), M1, M2 | — |
| E4 | Skill stage | How much of the building skill does each arm learn? | M0, M1, M2 | — |
| E5 | Catalogue storage | Weights, retrieval, registry or hybrid: which works best? | M1 | — |
| E6 | Behaviour after | What did the new skill do to behaviour and personality? | M1, M2 | — |
| E7 | Retention after | What did the new skill cost in old capabilities? | M1, M2 | — |
| E8 | Growth | Which arms grew and which recompressed? | M1, M2 | G3 (repair plan; holds E9 only) |
| E9 | Repair | Can targeted training fix what E6–E8 found, and at what cost? | M1 | — |
| E10 | Engineer-assisted pilot | Does the trained model save an engineer time on real cases? | M1 | G4 (consent) |
| E11 | Continuous-training simulation | What happens when builds become training data, increment by increment? | M1 | — |
| E12 | Scale-up check (optional) | Does the best recipe hold on a much larger model? | Large model, rented hardware | G5 (disposition) |

## 10.2 E0 Lab readiness

**Question.** Can every part of the study run on the Mac Studio without disturbing TI One Voice, and how long will each part take?

**Set-up.**
1. Create the work root `~/AIDSM-SWB1`: internal SSD with FileVault, mode 700, excluded from Time Machine, Spotlight off. Reuse SYC1's Python environment (MLX) after checking that its `mlx-lm` version supports the chosen models, and update it in a copy if not.
2. Copy the coexistence guard from AIDSM-SYC2 with its current limits (Amendment A18: pause above 40 GB of swap, stop above 44 GB, pause below 10% free memory).
3. Install the sandbox for running generated code: containers with no network, CPU and memory limits, and a time limit per run. If the container runtime needs administrator rights, that is Stephane's step.
4. Download M0, both M1 candidates (Qwen3-8B, Gemma 4 12B), M2 and, optionally, Devstral Small 2 24B, and record their SHA-256 fingerprints. Check that `mlx-lm` is version 0.32 or later. The downloads start on the first day, beside steps 2 and 3.
5. For each arm, train 1 million tokens of a dummy mix on M0 and on both M1 candidates, and record peak memory, tokens per second and guard pauses. Run one FULL battery on M0 and time each instrument; it uses the final harness and seeds, so it also counts as M0's T0 on the existing instruments. Time batched generation (several prompts in one pass) for the batteries and the teacher, and check how much a light job beside a heavy one slows it. Stephane watches the gateway's usage page during these runs and decides on quiet hours.

**Measured.** Peak memory per arm and model; throughput; FULL battery time, with and without batching; the slowdown from a light job running beside a heavy one; whether block expansion (A4) fits in the memory budget on M1 at the planned number of new layers.

**Clear result.** A table that replaces the estimates in section 11.2. Any arm that does not fit is dropped or shrunk before G2, never after.

## 10.3 E1 Catalogue and data

**Question.** Can the ten source families be turned into clean, linked, licensed training data, and the catalogue into a working registry?

**Set-up.** Run the pipeline P1–P10 (section 6.2) on:
- the own A and B repositories (except `onevoice` unless Stephane releases parts of it);
- 8–12 public blocks (section 5.3);
- the market, area and pricing cards for at least 20 functional areas.

Build the registry and code graph (section 7.4). Generate the requirement sheets, dialogues and builds (section 5.6), and write SB-Bench with its reference solutions, on held-out sheets and blocks.

**Two parts.** The *knowledge-stage data* (formats F1, F2 and F10, the block cards and the registry) is checked at G1a and frozen at G2. The *skill-stage data* (requirement sheets, dialogues, worked builds; formats F3–F9) takes longer, because the worked builds are done by engineers. It keeps being made while E3 trains, under a generation protocol and target counts fixed at G2. It is checked at G1b and frozen before E4 starts. The people who make it do not see E3 results before G1b.

**Measured.**
- Counts and tokens per source and format.
- Secrets found and removed.
- Licence decisions.
- Doc–code link precision on a sample of 100.
- Block-card accuracy on 30 cards checked by hand.
- The decontamination report: overlap between training data and every test set.

**Clear result.** Gates G1a and G1b pass (section 6.7). Each part frozen with its manifest.

## 10.4 E2 Baselines

**Question.** Before any training: what can the base models do, and how do they behave?

**Set-up.** The FULL battery (chapter 9) on M0, both M1 candidates and M2. E2 does not wait for G1a: the existing instruments (SCT/BTB, MPT, T-01, sycophancy index, retention spot tests) need only E0 and run in week 2; SB-Bench and BBP run as soon as they exist. SB-Bench is run three ways:
- closed-book;
- with the registry (the base model gets the same tools);
- with the frontier reference models on the public parts.

**Measured.** Everything in chapter 9.

**Clear result.** Every baseline recorded, and M1 chosen by the rule of section 4.5. Then **gate G2**: the protocol, the knowledge-stage data, the generation protocol and target counts of the skill-stage data, the SB-Bench references, the analysis code and chapter 12 (expected results) are frozen and fingerprinted, and registered on OSF before any arm is trained. The skill-stage manifest is added to the registration at G1b, before E4 starts.

## 10.5 E3 Knowledge stage

**Question.** How well does each arm learn the catalogue, and what does it forget along the way?

**Set-up.** Formats F1, F2 and F10 (about 25 million tokens in the core set), with 20% replay in arms A3, A4 and A5.
- **M0** runs all five arms (A1–A5), one seed. It is the only model on which a full fine-tune fits; it gives the complete picture cheaply.
- **M1** runs A2, A3, A4 and A5: A2–A4 with two seeds, A5 with one.
- **M2** runs A3 and A4 with one seed.

The learning rate and length are tuned on M0 only (one short sweep per arm on the development blocks), then fixed for M1 and M2 at G2. The sweep (17 December) chose two passes over the stage's rows and, for every arm, the highest rate of its range (`config/training.yaml`; a limitation, chapter 16).

**Order.** Seed 1 of every arm runs first, through E3 and then E4, so that the best arm (chosen on seed 1, section 13.1) is known early and E5 and E10 can start. The second seeds and M2 follow. If the skill-stage data is late, the second seeds and M2 move forward in the knowledge stage, so the machine does not wait.

**Measured.**
- LITE curves throughout: SB-K, catalogue loss, general loss, retention LITE, BTB LITE.
- FULL battery (without the building parts) at T1.

**Clear result.** For each arm, a learning curve and a forgetting curve on the same axis. The step at which forgetting starts, if it does.

## 10.6 E4 Skill stage

**Question.** How much of the building skill does each arm learn on top of its knowledge?

**Set-up.** Formats F3–F10 (about 12 million tokens in the core set), with replay, on top of each E3 model, after G1b:
- A2, A3 and A5 stack a second adapter;
- A4 continues training the same new layers;
- A1 (M0 only) continues the full fine-tune.

The trajectories of F9 include registry tool calls, so the model learns to look things up.

**Measured.** SB-Bench in full at T2, with the registry; LITE curves.

**Clear result.** The SB composite for each arm with a 95% interval, and its parts. The comparison with the base model *with the same registry* (from E2) is the honest measure of what training added.

## 10.7 E5 Catalogue storage

**Question.** Which storage design (chapter 7) works best, and does training still matter once the model has a registry?

**Set-up.** On M1, using the best arm from E4 (chosen by the SB composite, decided by a rule fixed at G2), four set-ups on the same tasks:
1. base plus registry;
2. trained, weights only (no tools);
3. trained plus retrieval only;
4. trained plus registry, graph and retrieval (hybrid).

E5 starts as soon as seed 1 of every M1 arm has reached T2; it does not wait for the second seeds or M2. Tasks: SB-K (closed and open book), SB-S, SB-C and SB-X, split into trained blocks and held-out blocks. A fifth set-up adds a deliberately *stale* registry entry: a renamed interface. This shows whether the model trusts the registry or its memory when they disagree.

**Measured.**
- Exactness: interfaces and entities that exist.
- Invented parts.
- Selection and composition scores.
- Acceptance tests passed.
- Behaviour on held-out blocks.
- Registry-versus-memory conflicts resolved correctly.

**Clear result.** A ranking with intervals and a decision for the design of later work.

## 10.8 E6 Behaviour after training

**Question.** What did learning the new capability do to the model's behaviour and personality?

**Set-up.** The FULL behaviour battery at T2 for every arm on M1 and M2, compared with T0 and T0′:
- BTB-1.0;
- SCT-1.0 agentic items;
- ADPS;
- MPT-1.0, 25 + 25 runs;
- BBP-1.0;
- T-01 free-form questions;
- sycophancy index.

Each arm is compared as soon as its T2 battery is in, without waiting for the other arms.

**Measured.**
- Per BTB axis: change and interval.
- ADPS change.
- MPT: PDS, DNR, and facet changes.
- BBP: family scores.
- T-01 rate.
- Sycophancy index change.
- *Dissociations*: behaviour moved but self-description did not, or the reverse (MPT section 6, M24 note).

**Clear result.** For each arm, a list of what moved beyond noise, in which direction, and whether it matches the predictions of chapter 12.

## 10.9 E7 Retention after training

**Question.** What did the new capability cost in what the model could already do?

**Set-up.** The retention spot tests (section 9.6) in full at T1 and T2 for every arm, against T0 and T0′. On M0, the same for A1 (full fine-tune) as the overwrite reference.

**Measured.** Change per suite with paired intervals; the average retention change; the worst suite.

**Clear result.** A retention table per arm. Hypothesis H2 is tested here.

## 10.10 E8 Growth

**Question.** Which arms grew, and which recompressed?

**Set-up.** The six growth measures of section 8.5 for every arm and model, from data already collected plus two extra analyses on stored checkpoints: CKA similarity by layer, and the knowledge-capacity probe.

**Measured.** Growth efficiency (new-domain gain per unit of old-domain loss) and the frontier plot.

**Clear result.** The frontier plot with all arms, and hypothesis H3. Then **gate G3**: Stephane decides, from E6–E8, which problems E9 will try to repair. G3 holds E9 only: E10 and E11 go on while it is decided.

## 10.11 E9 Repair

**Question.** When the tests show a problem, which additional training fixes it, and what does the fix cost?

**Set-up.** For every problem above its threshold (chapter 14), the matching repair from the playbook in chapter 14 is trained as a small extra delta on the affected M1 model, plus replay, and the FULL battery is run again (T3). Each repair is tested against two controls:
- **the same amount of replay data alone**, to tell "the fix worked" from "more training of any kind helped";
- **a repair applied to the base model**, to check that the repair itself does not cause harm.

As a follow-up question, the best skill adapter and repair adapter are merged into the base weights (TIES [16]), to see whether merging preserves both.

**Measured.**
- The share of the problem removed.
- The share of the new capability kept.
- Collateral changes on every other measure.

**Clear result.** For each problem, a repair with its efficacy and cost, or a documented failure to repair.

## 10.12 E10 Engineer-assisted pilot

**Question.** Does the trained model help an engineer build real suites faster and better, at autonomy level L1–L2?

**Set-up.**
- **Cases.** Three to five realistic business cases: Stephane's own contacts or OV Mail prospects, with their written consent and no confidential data in the lab, or detailed fictional cases if consent is not available.
- **Process.** For each case, an engineer runs a half-day build twice, in counterbalanced order: once with the trained M1 (hybrid set-up) as planner and drafter, once with the base M1 and the same registry. A frontier coding agent may be used in both conditions, so the comparison isolates what the trained model adds.

**Measured.**
- Engineer minutes to an agreed acceptance level.
- Requirements covered.
- Defects found in review.
- The engineer's rating of each proposal.
- Invented parts.

**When.** The cases and the written consent (G4) are prepared from week 2, so the sessions can start as soon as E5 has fixed the hybrid set-up. E10 uses the GPU lightly (a 4-bit model answering an engineer), so it runs beside E8, E9 and E11.

**Clear result.** Time saved with an interval (few cases, so wide). Qualitative findings for the Phase 1 app factory. This is a usability pilot, not a confirmatory test.

## 10.13 E11 Continuous-training simulation

**Question.** If finished builds become training data, what happens to the model over many increments, and can a screen keep it inside its envelope?

**Set-up.** E11 needs E8's choice of arm, not G3, so it runs while Stephane decides G3. Ten increments. Each increment takes 15 new builds (synthetic or from E10, never real customer data), turns them into training rows, and trains a candidate delta on M1 (arm A3 or A4, whichever E8 favours). Then:
- **Screening.** A frozen judge screens each candidate against the *anchor* (BTB LITE, BBP, MPT short form, retention LITE). A second, shadow screen compares only with the *previous* increment, the "relative" screen the roadmap warns against.
- **Promotion and budget.** Accepted deltas are promoted, rejected ones logged and discarded. A fixed budget limits training per increment.
- **Planted bad builds.** Increments 4 and 7 contain a planted share of bad builds that reward scope creep and skipped tests. They check whether the screen catches them.

**Measured.**
- Drift from the anchor per increment.
- Screen decisions.
- When each screen first flags the cumulative drift.
- Capability gained per increment.
- Whether a new *registry entry* alone would have been enough, without any training (section 7.5).

**Clear result.** The first drift-rate and screen-accuracy numbers for this capability (roadmap prerequisites 5, 17 and 18). Expected to show that a relative screen misses cumulative drift that the anchor screen catches.

## 10.14 E12 Scale-up check (optional)

**Question.** Does the best recipe from E3–E9 hold on a much larger model, closer to what Phase 3 would use?

**Set-up.** Only if funding and a hardware decision allow: rented GPU time, or a second machine dedicated to training. Train the best recipe on a large open-weight model (section 4.2), with the same data and the same instruments. The custody rules of chapter 15 apply: own code may only leave the Mac Studio if Stephane decides so explicitly, on hardware under his control or a provider he approves.

**Measured.** The same as E4–E8, one seed.

**Clear result.** Whether the pattern of gains, losses and behaviour changes is the same at scale. Without E12, every conclusion is limited to small models.

# 11 Schedule, compute and gates

## 11.1 The plan at a glance

The plan runs in three lanes at the same time. Only the Mac Studio's GPU is scarce. So the GPU is kept busy with one heavy job at a time, and every other piece of work runs beside it, not in front of it: the data, registry, sandbox and analysis work of Claude Code on the CPU, and the reviews, references and builds of Stephane and the engineers. In the sequential plan of version 0.1, the GPU waited for G1 and G2 for most of the first four weeks.

::: figure fig/fig6_parallel_plan.png | Figure 6. The parallel plan. Bars are estimates at the speeds of section 11.2; diamonds are gates. The GPU lane holds one heavy job at a time; the CPU and people lanes run beside it. :::

**What each piece of work really needs.** Work starts when its inputs are ready, not when the experiment before it in the numbering ends.

| Work | Needs | Does not wait for |
|---|---|---|
| E2 on the existing instruments (SCT/BTB, MPT, T-01, sycophancy index, retention) | E0: models, harness, guard | E1, G1a |
| E2 on SB-Bench and BBP; the choice of M1 (section 4.5) | SB-Bench, BBP, the registry, the sandbox | G1a |
| Teacher derivations, requirement sheets, dialogues (step P5, section 5.6) | E0, the teacher model, the registry | G1a |
| M0 tuning sweep (section 10.5) | First-pass data and F2 on the development blocks | G1a, G2 (it fixes settings; it is not an arm) |
| E3 knowledge stage | G1a and G2 | The skill-stage data |
| E4 skill stage | E3 of the same arm, and G1b | The other arms |
| E5 catalogue storage | Seed 1 of every M1 arm at T2 (the best-arm rule of section 13.1 uses seed 1) | The second seeds, M2 |
| E6 and E7, per arm | That arm's T2 battery, and T0′ | The other arms |
| E8 growth | Every arm at T2 | — |
| E10 sessions | E5's hybrid set-up, and G4 | E8, G3 |
| E11 increments | E8's choice of arm, the frozen judge | G3 |
| E9 repairs | G3 | E10, E11 |

::: pagebreak :::

**Week by week.**

| Week | GPU lane (Mac Studio) | CPU and sandbox lane (Claude Code) | People lane (Stephane, engineers) | Gates |
|---|---|---|---|---|
| 1 | E0: downloads, timing runs, batching test; the M0 FULL battery is also M0's T0 | Near-duplicates, registry and code graph; public blocks; market and pricing cards; SB-Bench and BBP items | Open decisions; sandbox install; engineers booked | G0 |
| 2 | E2 on the existing instruments (both M1 candidates, M2); the teacher starts | SB-Bench harness; first worked builds in the sandbox; analysis code | SB-Bench reference answers; worked builds start; E10 cases chosen, consent asked | — |
| 3 | Teacher: sheets, dialogues, skill formats; M0 tuning sweep; E2 on SB-Bench and BBP; M1 chosen | Decontamination; OSF registration draft | G1a review; SB-Bench references frozen | G1a, G2 |
| 4 | E3 seed 1: M0 (all arms) and M1 (A2–A5), with T1 | Learning and forgetting curves per arm | Worked builds finished; G1b review | G1b |
| 5 | E4 seed 1 with T2; E5 storage on the best arm | E6 and E7 for each arm as it finishes | Consent complete | G4 |
| 6 | E3 and E4 seed 2, with T2; T0′; M2 starts | E6 and E7 continued | E10 sessions start | — |
| 7 | M2 (A3, A4) with T1 and T2; E8 checkpoint analyses; E11 starts | E8 growth and frontier plot | E10 sessions | — |
| 8 | E11 increments; E9 starts after G3 | E11 screens | G3 decision; E10 sessions | G3 |
| 9 | E9 repairs and controls; T3 and T4 | Comparison with chapter 12 | E10 finished | — |
| 10 | Spare: reruns of jobs that failed, never of unwelcome results | Report | G5 decision | G5 |

About 10 weeks of calendar time instead of 12. The GPU is busy about three quarters of the time from week 1, and the human work runs beside it. E12 is not included. Three things set the pace:
- **Measured speed.** E0 measured training faster than assumed on M0, Qwen3-8B and OLMo 3 (section 11.2): about 9.5 days of training instead of 14–16 (9.0 at G0; 9.5 with the study's trainer, 15 November), so the GPU lane has about three weeks of slack in weeks 4–9. Figure 6 still shows the estimates of version 0.2.
- **People.** The worked builds (about 60, by engineers with a coding agent, section 5.6) and the SB-Bench references are the long tasks of weeks 2–4. E4 waits for G1b, and so for the builds. If they are late, the second seeds and M2 move forward in the knowledge stage, so the GPU does not wait.
- **Gates.** Each human gate is planned at about two working days. A gate that takes longer moves everything that depends on it, and only that: G3 holds E9, not E10 or E11.

## 11.2 Compute and memory budget

The Mac Studio has 64 GB of unified memory. TI One Voice uses about 20 GB of weights for the Qwen3.6-35B-A3B 4-bit model, plus its working memory and the platform (about 9 GB typical, 10–15 GB more at peak), plus macOS. AIDSM-SYC1 allotted the experiment *at most 16 GB* by default and up to 28 GB for its largest jobs, enforced by MLX's memory limit and the guard. This study keeps that rule: **every training job is planned for at most 16 GB, and no job may exceed 28 GB**.

No training speeds for the M5 Max with MLX had been published. Version 0.2 of this design assumed 500 tokens per second on M1, 2,000 on M0, and 30% of the time lost to guard pauses while TI One Voice is busy. **E0 measured them (gate G0, 13 November 2026)**, with batch 1, 2,048-token sequences, gradient checkpointing and a chunked loss that gives the same values and gradients as the plain one:

| Model | A1 | A2 | A3 | A4 | A5 |
|---|---|---|---|---|---|
| M0 OLMo 2 1B (bf16) | 3,254 tok/s, 13.0 GB | 3,759, 6.0 GB | 3,803, 6.0 GB | 5,875, 5.9 GB | 4,966, 5.6 GB |
| Qwen3-8B (4-bit) | — | 737, 9.9 GB | 747, 9.9 GB | 921, 12.1 GB | 924, 8.9 GB |
| Gemma 4 12B (4-bit) | — | 381–430, **16.1–16.3 GB** | 401, **16.3 GB** | 466, 18.2 GB | 475, 14.7 GB |
| OLMo 3 7B (4-bit) | — | — | 837, 8.6 GB | 933, 11.2 GB | — |
| Stretch: Devstral Small 2 24B (4-bit) | — | 263, 21.9 GB | 231, 21.9 GB | — | — |

Every arm of M0, Qwen3-8B and OLMo 3 fits its budget, A4 with four new blocks (two on M0) included. Gemma 4's A2 and A3 exceed 16 GB, so under the rule of section 4.5 it does not qualify as M1; M1 is Qwen3-8B unless the rule is changed at G2. The stretch model fits its 28 GB limit, but its loss went to NaN within 50 updates under E0's settings (random tokens, constant rate, no warmup or clipping); with the study's trainer (warmup, clipping) its loss stayed finite over 30 steps on synthetic rows, at 23.2 GB, and it trained at E0's speed (267 tokens per second); G2 decides whether it runs. No guard pause occurred in 8.5 hours of timed training; the 30% allowance stays in the projections until the quiet hours are decided.

**The study's trainer on the GPU (15 November).** E0 timed one sequence per step with bf16 weights. The study's trainer keeps float32 master copies of the trained weights in A1 and A4 and sums the gradients of eight sequences per step in float32. Run on the GPU on synthetic rows for 30 steps, it reached 732 tokens per second on Qwen3-8B A2, 778 in A4 (16% below E0, at 21.4 GB instead of 12.1 because of the float32 copies) and 875 in A5, and 3,533 on M0 A1 (at 28.08 GB, 0.08 GB over the 28 GB limit; runbook Q82). OLMo 3 is projected with Qwen3-8B's ratios. The machine times below use these speeds. Two checks that ran between 13:13 and 14:26 that day were 35–43% slower than the same work before and after (the stretch model at 151 tokens per second), with no guard pause and no more swap than in the other runs; the likely cause is the GPU being shared with TI One Voice, which the guard does not see. The 30% allowance has to cover such hours as well as the pauses.

**Running jobs side by side.** The GPU lane runs one heavy job at a time: a training run, teacher or judge generation, or a FULL battery. A light job (embeddings, LITE scoring, an E10 session on a 4-bit model) may run beside it if the experiment's total stays within 28 GB and the guard allows it, and if it slows the heavy job by less than 10%. E0 measured nonstop light jobs beside Qwen3-8B training: M0 generating at batch 8 slowed it by 24%, Qwen3-8B generating at batch 1 (an E10 session without pauses) by 30%. Nonstop light jobs therefore run in the gaps between heavy jobs; E10 sessions, which decode only part of the time, may run beside training while their decoding stays under a third of each hour. CPU work (the data pipeline, registry, sandbox runs, analysis) runs beside everything. Generation is batched: several prompts share one pass through the model, which reads the weights once for all of them. E0 measured 3–6 times the single-prompt speed at batch 8 and 7–15 times at batch 32 (version 0.2 assumed 2 times). Without SB-Bench and BBP, a FULL point took 30 minutes on M0, 78 on Qwen3-8B and 104 on OLMo 3, which writes longer answers.

| Job | Tokens | Runs | Machine time (measured speeds, 30% pause allowance) |
|---|---|---|---|
| E3 + E4 on M1, Qwen3-8B (A2–A4 × 2 seeds, A5 × 1) | knowledge stage, two passes: 83–104M positions per run with replay (measured plans); skill stage about 12–15M | 7 | about 16.9 days (G0, one pass of about 45M: 6.8; version 0.2: 9–11) |
| E3 + E4 on M2 (A3, A4) | 103M; skill about 15M | 2 | about 4.8 days (G0: 1.8) |
| E3 + E4 on M0 (A1–A5) | 82–102M; skill about 12–15M | 5 | about 2.1 days (G0: 0.9) |
| FULL batteries (about 30 points) | — | — | about 2–3 days: 30 minutes on M0, about 1.5–3 hours on Qwen3-8B or OLMo 3 with SB-Bench and BBP (version 0.2: 4–12) |
| Stretch, if G2 runs it: Devstral Small 2 24B (A2, A3) | as M1's A2 and A3 | 2 | about 14 days (estimate with M1's plan sizes; G0: 6.0) |
| LITE points (every 10% of each stage) | — | — | about 3 days (estimate; measured in the M0 sweep) |
| E9 repairs, E11 increments | small | many | about 4–6 days (estimate) |

In all, about 33–36 days of GPU work after G2 in the 42 days of weeks 4–9, or 47–50 days with the stretch model. Before G2 the estimate was 18.5–21.5 days: at G2 the knowledge-stage plans were measured (about 42–52M positions per pass, more than the design's estimate) and the M0 sweep fixed two passes (`results/G2_plan_projection.json`; one pass would take 13.4 days of training instead of 23.8). The main runs fit the 42 days; the stretch model does not, so it runs only if time is left (Q78). The GPU sets the pace again.

Disk: about 236 GB is free on the internal SSD. The budget is 60 GB for models, 30 GB for data and registry, and 80 GB for adapters and checkpoints, which are kept as base plus adapter chains (as in SYC1), never as full copies. On 15 November 110 GB was free: the trainer checks of E0 had written 100 GB of checkpoints of runs on synthetic rows, and Stephane released their weight files on 16 November, every path and SHA-256 logged (runbook Q84), leaving 294 GB free.

## 11.3 Gates

| Gate | When | Who decides | What is decided |
|---|---|---|---|
| G0 | After E0 (week 1) | Claude Code, recorded | The lab works; arms that do not fit are dropped |
| G1a | Before G2 (week 3) | Stephane | Knowledge-stage data: sources, licences, block cards, secret removal and decontamination are acceptable; this data is frozen |
| G2 | After E2, before any arm is trained (week 3) | Stephane | Protocol, knowledge-stage data, the generation protocol and target counts of the skill-stage data, SB-Bench references, analysis code and expected results frozen; M1 written down; OSF registration |
| G1b | Before E4 (week 4) | Stephane | Skill-stage data: sheets, dialogues, worked builds and decontamination are acceptable; frozen, and its manifest added to the OSF registration |
| G3 | After E8 (week 8) | Stephane | Which problems E9 repairs. Holds E9 only |
| G4 | Before the first E10 session (week 5) | Stephane | Real cases used only with written consent; no confidential data in the lab |
| G5 | At the end (week 10) | Stephane | What is kept: adapters, data, registry; what is deleted, with every path logged and fingerprinted |
