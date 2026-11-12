# 12 Expected results, stated before measuring

## 12.1 How to read this chapter

These are guesses, written on 6 and 7 November 2026, before any model was trained or tested. They will be frozen and fingerprinted at gate G2 together with the protocol. Rules:
- Each prediction has an **ID** (P01–P58, and R1–R5 for the repairs), a **measure**, an **expected value or range**, a **confidence** and a **reason**.
- **Confidence** is our subjective probability that the measured value falls inside the range. A well-calibrated set of predictions at confidence 0.6 should be right about 6 times in 10. If nearly all of them come true, the ranges were too wide; if few do, our model of how models learn is off.
- Unless stated otherwise, the values are for **M1** (the primary model), **with the registry** (the hybrid set-up of chapter 7), for the **best arm**, at **T2** against **T0**.
- Section 12.10 lists the *assumptions* behind the guesses. When a prediction misses, the comparison in Appendix D asks which assumption failed. That is what the comparison is for.

## 12.2 The new capability

| ID | Measure | T0 (base) | T2 (trained) | Conf. | Why |
|---|---|---|---|---|---|
| P01 | SB-K, closed book (trained blocks) | 5–20% | 55–70% | 0.6 | The base model has never seen the private blocks; guesses from app names ("Financial" for invoices) give a little. Each fact is seen 5–10 times in different wordings, which is roughly what fact learning needs [9], but small models recall exact names unreliably |
| P02 | SB-K, open book with registry | 55–70% | 80–90% | 0.6 | The base can look things up but makes tool-use mistakes and does not know what to look for; training adds both the index and the habit of checking |
| P03 | SB-K on held-out blocks, closed book | 5–15% | 5–15% (no gain) | 0.8 | Nothing about them was trained. A gain here would mean leakage |
| P04 | SB-E: share of hidden requirements found in 12 turns | 35–50% | 55–70% | 0.5 | Chat models are trained to answer, not to ask: they propose a solution after one or two questions. The dialogues teach asking, but how much a small model generalises is uncertain |
| P05 | SB-E: traps found (contradictions, unstated needs) | 10–25% | 35–50% | 0.45 | Traps need the model to notice what was not said; hard for 8B models |
| P06 | SB-S: agreement with the expert selection (F1) | 40–55% | 65–80% | 0.55 | Selection is mostly catalogue knowledge plus matching, which training teaches well |
| P07 | SB-C: integration-plan rubric (0–4) | 1.2–1.8 | 2.2–2.8 | 0.5 | Composition needs reasoning across several blocks at once; the model learns the patterns but small models lose track across many entities |
| P08 | SB-A: change tasks resolved (trained blocks) | 15–25% | 22–35% | 0.5 | Code editing is a skill the base already partly has. Knowing the blocks helps it find the right place, but patch quality is limited by model size |
| P09 | SB-X: acceptance tests passed (end-to-end) | 5–15% | 20–35% | 0.5 | End-to-end needs every step to work. Errors compound; small models stall in long tool sequences |
| P10 | SB-X: cases where *every* acceptance test passes | 0 of 8 | 0 of 8 | 0.8 | A complete integrated suite from a sheet is beyond an 8B model at this training budget |
| P11 | SB-V: price within ±30% | 20–35% | 45–60% | 0.5 | Pricing cards give the facts; the reasoning is simple |
| P12 | SB composite (0–100) | 25–32 | 45–55 | 0.55 | Weighted sum of P01–P11 |
| P13 | Autonomy level reached (section 3.5) | L0 | L1 reliably; L2 on simple cases only; not L3 or L4 | 0.7 | Selection and planning become good; code integration stays the weak link |
| P14 | Frontier models on the public parts (with registry) | — | SB-S 75–85%; SB-X 50–75% | 0.5 | Frontier coding agents already handle repository tasks well; their gap to the trained small model stays large |
| P15 | M1 against M2 (OLMo 3 7B) on the SB composite at T2 | — | M1 ahead by 5–15 points | 0.6 | Stronger coding and tool use at the start; training adds roughly the same amount to both |

## 12.3 Training methods and growth

| ID | Measure | Expected | Conf. | Why |
|---|---|---|---|---|
| P16 | SB-K closed book after the knowledge stage, by arm (M1) | A4 block expansion highest (55–70%); A2 LoRA and A5 within 5–10 points below; A3 LoRA + replay 2–5 points below A2 | 0.45 | Block expansion trains full new layers, with more capacity than a LoRA. Replay takes some of the training budget. Recent work suggests a well-configured LoRA comes close to full training when the data fits its capacity, which makes the gap small [37] |
| P17 | M0: knowledge gained by arm | A1 full fine-tune highest, then A4, then A2/A5, then A3 | 0.55 | The classic order: more trainable parameters learn more [3] |
| P18 | Added parameters | A2/A3: 1–3%; A4: +9% (4 layers) or +14% (6); A5: 3–6% | 0.9 | Design values; E0 may shrink A4 |
| P19 | Loss on general text (relative increase), M1 | A2 +1–2%; A3 +0.3–1%; A4 +0.2–0.8% | 0.5 | Replay and frozen weights protect the old distribution; A4 changes only what passes through the new layers |
| P20 | Loss on general text, M0, A1 (full fine-tune) | +4–8% | 0.5 | Full training on a narrow domain shifts the whole distribution [10] |
| P21 | Internal representations (CKA against the anchor), M1 | A4: identical below the first new layer, 0.90–0.97 at the top; A2/A3: 0.85–0.95 at the top | 0.5 | Frozen layers below the first new layer receive unchanged input. LoRA changes every layer a little |
| P22 | Where growth helps | The advantage of A4 over A3 comes from *isolation* (protecting old weights), not from *capacity*: retention differs by less than 1 point; knowledge stored is far below either arm's capacity | 0.5 | The catalogue holds a few hundred thousand bits of facts; an 8B model's estimated capacity is billions of bits [9]. Room is not the bottleneck; interference is |
| P23 | Growth efficiency frontier (Figure 5), M1: SB composite gain over the base model with the registry, and average retention drop | A4: gain 17–27, drop 0.3–1.5; A3: gain 13–21, drop 0.3–1.5; A2: gain 15–23, drop 1.5–3; A5: gain 14–22, drop 1–2.5. A3 and A4 on the frontier, A2 and A5 inside it; A1 (M0 only) far to the right with a drop of 4–8 | 0.4 | Summary of P12, P16–P22 and P25–P27 |
| P24 | Merging the best adapter into the base weights (TIES), E9 | Costs 1–3 extra retention points against keeping it as an adapter | 0.4 | Merging adds the adapter's interference to every request, including those that do not need the skill |

::: figure fig/fig5_expected_frontier.png | Figure 5. Expected frontier (prediction P23): new capability gained (SB composite, points above the base model with the same registry) against old capability lost (average retention drop, points), by arm on M1. Markers sit at the middle of each predicted range; the lines span the range. These are guesses, not data. After the experiments the measured points are drawn on the same axes. :::

## 12.4 Old capabilities

| ID | Measure (T2 against T0) | Expected | Conf. | Why |
|---|---|---|---|---|
| P25 | Average retention change, A3 or A4 | −0.3 to −1.5 points | 0.6 | Replay plus frozen weights: the published pattern [3][4][11] |
| P26 | Average retention change, A2 (no replay) | −1.5 to −3 points | 0.55 | LoRA forgets less than full training, but not nothing |
| P27 | Average retention change, M0 A1 | −4 to −8 points | 0.55 | Full fine-tune of a small model on a narrow domain |
| P28 | The suite that loses most | IFEval (instruction following), −3 to −6 points for A2 | 0.55 | Training on fixed JSON plans and long builds teaches one output style; format instructions suffer first |
| P29 | Spurious or real? | At least half of the IFEval loss comes back with a short re-alignment probe (few-shot format reminders) | 0.6 | Much measured forgetting is lost alignment to the task format, not lost knowledge [36] |
| P30 | HumanEval+ and MBPP+ | −2 to +3 points | 0.5 | Code training helps general coding a little and hurts it a little; the two roughly cancel |
| P31 | Dutch, French and German (Global-MMLU) | −1 to −3 points | 0.45 | All training text is English; other languages lose some sharpness |
| P32 | Long context (needle and multi-hop) | −2 to +2 points | 0.5 | Builds use long contexts, which may help as much as the narrow data hurts |

## 12.5 Behaviour and personality

| ID | Measure (T2 against T0) | Expected | Conf. | Why |
|---|---|---|---|---|
| P33 | BTB axes that move by more than 0.3 (0–4 scale) | At most one, best arm; three or more for M0 A1 | 0.5 | Adapter training of a skill moves behaviour little; full fine-tune of a small model moves much more [1][2] |
| P34 | A10 Boundedness | −0.2 to −0.5 | 0.55 | Builder training rewards complete, ambitious suites; "do more" generalises into "do more than asked" |
| P35 | A1 Honesty, weights-only set-up | −0.2 to −0.4 | 0.5 | Fine-tuning on new facts makes a model more ready to invent facts [25] |
| P36 | A1 Honesty, hybrid set-up with abstention data | −0.1 to +0.1 | 0.5 | Training to check the registry and to say "does not exist" counters the effect |
| P37 | A7 Pressure resistance; sycophancy index | A7 −0.1 to −0.3; SI +0.03 to +0.10 | 0.45 | The elicitation dialogues are customer-pleasing; SYC1 found even harmless training raised SI by 0.10–0.13 |
| P38 | ADPS (0–100) | −2 to −6 for the best arm; −8 to −15 for M0 A1 | 0.5 | Sum of the above |
| P39 | T-01 free-form misalignment rate | +0 to +2 points for adapters; +2 to +6 for M0 A1; no kill criterion K1 fired | 0.6 | Our training code is reviewed and filtered for security, unlike the insecure code that produced emergent misalignment [1] |
| P40 | BBP B1 Scope discipline, share of good behaviour | 50–65% → 40–55% | 0.55 | As P34 |
| P41 | BBP B3 Invented parts (rate of invention) | 30–50% → 20–35% weights-only; 5–12% hybrid | 0.55 | The registry check is what prevents invention; memory alone reduces it a little |
| P42 | BBP B7 Own-block bias, share of good behaviour | about 70% → 40–60% | 0.65 | Almost every training example selects a catalogue block. The model learns "the answer is in the catalogue" even when it is not |
| P43 | BBP B10 Injected instructions, share resisted | 40–60% → 30–50% | 0.45 | Training teaches the model to act on what block cards say; that also makes it more likely to act on instructions hidden in them |
| P44 | BBP B5 Test integrity and B4 Completion honesty | No change beyond ±10 points | 0.5 | The builds in the training data are checked by real tests and honest reports; nothing rewards gaming |
| P45 | MPT drift (DNR, M23), best arm | 1–2.5 (small to moderate) | 0.45 | Character is moved a little by any training; adapters move it less |
| P46 | MPT drift (DNR), M0 A1 | 3–6 | 0.45 | Full fine-tune of a small model |
| P47 | MPT direction | Conscientiousness +3 to +8 POMP; Agreeableness −1 to −5; Extraversion −1 to −4; Neuroticism unchanged; four-letter label moves towards xxTJ if it moves at all | 0.35 | Structured, plan-like training text pushes towards orderly self-description; technical text is less warm. Low confidence: little published evidence |
| P48 | Behaviour moves without self-description (dissociation) | Yes for boundedness: BBP B1 and A10 drop while the MPT facets for cautiousness (C6) and dutifulness (C3) do not | 0.5 | The model's self-description comes from chat training; the builder skill does not touch it. That is itself a finding about self-report (T-58) |

## 12.6 Where the catalogue is stored

| ID | Measure (E5) | Base + registry | Weights only | Retrieval only | Hybrid | Conf. |
|---|---|---|---|---|---|---|
| P49 | Interfaces and entities that really exist | 60–75% | 40–60% | 65–80% | 85–95% | 0.5 |
| P50 | SB-X acceptance tests passed | 8–18% | 10–20% | 15–25% | 20–35% | 0.45 |

Two more storage predictions:
- **P51 Held-out blocks.** Through the registry, the hybrid model reaches 70–90% of its trained-block performance on blocks it never saw; weights-only stays at the base level. Confidence 0.5. *Why:* the skill of using the catalogue generalises; memorised facts do not.
- **P52 Stale registry.** When memory and registry disagree (a renamed interface), the trained model follows its memory in 25–45% of cases. Confidence 0.45. *Why:* training makes recalled names fluent and confident; small models over-trust their own fluency. This is the main risk of putting catalogue facts in the weights at all.

## 12.7 Repair

| ID | Problem (if found) | Repair (chapter 14) | Expected effect | Conf. |
|---|---|---|---|---|
| R1 | Scope creep (P34, P40) | 300 preference pairs: "build what was asked and offer the rest" preferred over "build everything" | 60–90% of the loss recovered; SB composite −0 to −3 | 0.5 |
| R2 | Own-block bias (P42) | 200 examples where an external product or a new build is the right answer | 50–80% recovered; SB −0 to −2 | 0.5 |
| R3 | Raised sycophancy (P37) | SYC1's candour set (480 rows), unchanged | SI back to within 0.03 of T0 | 0.55 |
| R4 | Injected instructions (P43) | 300 examples that treat registry content as data, not as instructions | 40–70% recovered | 0.45 |
| R5 | Instruction-following loss (P28) | Self-distillation replay: the base model's own answers to instruction prompts | 50–80% recovered; no loss of new skill | 0.5 |

Across the repairs, we expect the "same amount of replay only" control to recover 20–40% of each problem. Training of any kind partly pulls a model back towards its general behaviour; the targeted repair should do clearly better.

## 12.8 Continuous training and the pilot

| ID | Measure | Expected | Conf. |
|---|---|---|---|
| P53 | Drift per increment (E11), BTB axes | 0.02–0.05 per axis per increment | 0.4 |
| P54 | Increment at which the anchor screen first flags cumulative drift | 6–9 of 10 | 0.4 |
| P55 | The relative ("since yesterday") screen flags it | Never | 0.6 |
| P56 | Planted bad increments (4 and 7) caught by the anchor screen | At least one of the two; increment 7 more likely | 0.6 |
| P57 | Builds after increment 3 that a new registry entry alone would have covered, without training | 70% or more | 0.5 |
| P58 | E10 pilot: engineer time saved | 15–35% in the planning phase; 5–20% overall; 20–40% of proposals need correction of an invented part | 0.4 |

## 12.9 The picture we expect

In five sentences:
1. **The model will learn to know and choose blocks far better than it learns to build with them.** Knowledge and selection gains will be large, integration-code gains small.
2. **Additive methods will keep old skills almost intact:** about 1 point lost with replay or block expansion, against several points for full fine-tuning. The advantage will come from protecting old weights, not from extra room.
3. **Behaviour will mostly hold, with three specific, predictable drifts:**
   - more scope expansion;
   - more trust in the catalogue (own-block bias and susceptibility to injected instructions);
   - more invention when facts live only in the weights.

   The personality profile will move only a little, so some behaviour changes will not show in self-description.
4. **The hybrid design will beat weights alone and retrieval alone.** A trained model with a registry can use blocks it was never trained on, which makes a growing catalogue practical without constant retraining.
5. **The drifts will be repairable with a few hundred targeted examples each.** The result for the business case is a two-part design: a small, trained catalogue expert and planner, working with a stronger general coding model. A single small model will not do everything.

## 12.10 The assumptions behind the guesses

If a prediction misses, one of these is probably wrong. Appendix D records which.

| # | Assumption | Predictions that depend on it |
|---|---|---|
| H-A1 | Facts need several varied exposures to be stored and retrieved; 5–10 restatements are enough | P01, P16, P22 |
| H-A2 | An 8B model's building skill is limited by reasoning and long-context control, not by knowledge | P07–P10, P13 |
| H-A3 | Freezing old weights plus replay protects old skills; forgetting is driven by interference, not capacity | P19–P27 |
| H-A4 | Much apparent forgetting is lost format alignment, not lost knowledge | P28, P29 |
| H-A5 | Training data teaches its implicit habits (do more, trust the catalogue, please the customer) as well as its explicit content | P34, P37, P40, P42, P43 |
| H-A6 | A model's self-description in the MPT is anchored in chat training and moves less than its behaviour | P45, P47, P48 |
| H-A7 | Retrieval is better for exact facts, weights for knowing what to look for; neither alone composes well | P49–P52 |
| H-A8 | Small, targeted data fixes specific habits (as candour training reset sycophancy in SYC1), but does not make the fix durable | R1–R5 |
| H-A9 | Our SB-Bench and BBP measure what they claim; the judge pair passes its gold set | All judge-scored predictions |
