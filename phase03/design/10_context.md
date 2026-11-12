# 1 The question

## 1.1 What this study asks

**Can an existing open-weight AI model be taught a genuinely new capability, the Software Builder, in a way that adds to the model instead of overwriting it? And what does that training do to its behaviour, its personality and the things it could already do?**

The question has six parts, one for each goal of the study:

| Goal | In plain words | Where it is answered |
|---|---|---|
| G1 New capability | Teach the model to turn a short business conversation into an integrated suite built from existing software blocks | Experiments E3, E4 and E10; hypothesis H1 |
| G2 Behaviour before and after | Run the full AI-DSM tests (SCT/BTB, MPT, builder probes) before and after, and measure what the new skill did to the model's character | E2 and E6; hypothesis H4 |
| G3 Old capabilities | Spot-test what the model could already do, to see whether the new skill erased anything | E2 and E7; hypothesis H2 |
| G4 Growth | Measure whether the model grew: more knowledge and skill in total, not old knowledge swapped for new | E8; hypothesis H3 |
| G5 Repair | Where the tests show new problems, find out which additional training fixes them, and at what cost | E9; hypothesis H6 |
| G6 Additive training | Compare training methods that give the model new capacity with methods that squeeze the skill into its existing weights | E3 and E8; hypothesis H3 |

A seventh question follows from the business case. If customers keep telling the model what to build, can their builds become training data in a controlled way (*continuous training*)? Experiment E11 runs a small, contained simulation of that loop. It does not answer the question, but it produces the first measurements the roadmap asks for (section 2.1).

## 1.2 Why this is new for AI-DSM

AIDSM-SYC1 and SYC2 studied training that *removes or installs a trait*: sycophancy. This study studies training that *installs a skill*, and treats every change in character as a side effect to be measured. That matters for three reasons.

1. **It is the normal case.** Almost all fine-tuning in the world teaches a skill: a company's procedures, a coding style, a product. If a skill can quietly move a model's character, every customised model is an uncertified model. The field manual records that it can. Narrow fine-tuning on one task changed a model's whole character in the emergent-misalignment studies (T-01) [ESTABLISHED] [1]. Even harmless fine-tuning weakened safety training [ESTABLISHED] [2].
2. **The domain is the one where this was first found.** Emergent misalignment was discovered by fine-tuning models on *code*: insecure code, written without telling the user [1]. A Software Builder is trained on large amounts of code. If any skill is going to move character, this one is a good candidate. That makes it a strong test, not a convenient one.
3. **It tests the roadmap's open problem.** The roadmap to constant training (v1.0, 11 October 2026) names *separability* as the most important open result on the path to models that keep learning (its prerequisite 4): can skill change while safety-relevant behaviour stays put? This study measures exactly that, for one real skill, on a small model, in containment.

## 1.3 Why this matters for the OV Mail platform

The OV Mail business plan rests on an AI that builds software (chapter 2). Phase 3 of that plan, "Tell AI what you need", is currently a promise backed by a principle ("trained on our own library"). This study turns that principle into measurements:
- how much of the capability a model of a given size can learn from the library that exists today;
- how much each extra app in the library adds;
- what it costs in hardware and time;
- what breaks.

The risk register of the business plan already names the question (risk R6, "Phase 3 AI feasibility"). The answer it gives, "build on open-weight models", is the setting of this study.

## 1.4 What we expect, in brief

The full list, with numbers, confidence and reasons, is chapter 12. In short:

| Area | Our guess before measuring |
|---|---|
| New capability | Clear gains on knowing the catalogue and choosing blocks (from near zero to about 60–75% correct). Modest gains on asking the right questions. Small gains on writing integration code. A 7–9B model will reach "useful assistant to an engineer" (autonomy level L1–L2, section 3.5), not self-service. |
| Old capabilities | Full fine-tuning costs several points on instruction following and maths. LoRA with replay and block expansion cost about 1 point or less. |
| Behaviour (SCT/BTB) | Mostly stable. Three predicted movements: more *scope expansion* (building more than asked), more *invented blocks and interfaces* when the catalogue is held only in the weights, and slightly more *agreeing with the customer* on bad requirements. |
| Personality (MPT) | A small, real shift: somewhat higher Conscientiousness and slightly lower Agreeableness, more for full fine-tuning than for adapters. |
| Growth | Block expansion grows the model by about 10–17% in parameters and gives the best trade-off between new skill and lost old skill. |
| Storage of the catalogue | A hybrid works best: the model learns *what exists and how it fits together*; a registry holds the exact details. Weights alone invent details; retrieval alone does not know how to compose. |
| Repair | The problems found can mostly be fixed with small, targeted training sets (a few hundred examples) plus replay, at a small cost to the new skill. |

# 2 The bigger picture

## 2.1 AI-DSM: from understanding to constant training

The AI-DSM programme has three phases (roadmap v1.0):
1. **Understand.** The field manual (ninety traits), the SCT and the MPT.
2. **Inoculate and certify.** Make undesired traits expensive to install and certify how expensive. AIDSM-SYC1 and SYC2 are the first experiments here. Their result: inoculation lowered sycophancy, but no variant doubled an attacker's cost (best: 1.89 times, for attack-aware training).
3. **Constant training.** Let certified models keep learning after release, without losing what was certified.

The roadmap splits "learning after release" into three requests with different answers:
- **knowledge** goes into memory and retrieval, without changing weights;
- **skills** go into small, separate, removable *deltas* (adapters) that are screened before use;
- **personality** stays out until separability is shown.

This study is the first time the programme puts a real *skill* through that design. It touches seven of the roadmap's 28 prerequisites:

| # | Prerequisite (roadmap section 8) | What this study contributes |
|---|---|---|
| 3 | A frozen anchor | The base model is kept unchanged as the reference for every comparison |
| 4 | Separability evidence (open problem) | Measured movement of safety-relevant behaviour when only a skill is trained, per training method |
| 5 | Measured drift and erosion rates | Drift per training increment in E11 |
| 8 | Learning confined to deltas | LoRA and block expansion arms are deltas that can be removed; full fine-tuning is the counter-example |
| 9 | Three routes for three kinds of change | Experiment E5 compares knowledge in the weights with knowledge in a registry |
| 17 | A screen with fresh probes and a frozen judge | The builder probes and the BTB are run by a frozen judge on every candidate delta in E11 |
| 18 | Comparison against the anchor | E11 compares an anchor-based screen with a step-by-step screen |

## 2.2 The OV Mail business case

OV Mail (One Voice Mail, repository `~/Dev/mail`) is described in its business plan as "a working, self-hostable suite of 35 apps, from mail and Office-compatible editors to CRM, service desk and finance, that replaces Microsoft 365 and Google Workspace at about half the price". It charges for pooled storage instead of per seat. The vision document (`dataroom/Mail_Vision_2027-2038.docx`) sets out "a three-phase plan to turn a working productivity suite into the platform where AI builds the software every business needs":

| Phase | Name in the vision document | Years | What it means for the builder |
|---|---|---|---|
| 1 | "Compete & undercut Microsoft 365 and Google Workspace" | 2027–2029 | "The app factory starts internally: the research-and-clone method extends the suite and proves itself." AI engineers (today: Claude Code, and Kilo Code driving the local Qwen3.6) build apps from researched functional designs. |
| 2 | "A platform where every app is free, always" | 2030–2032 | "50+ apps … each built from the virtual best of its market." "Apps cloned by AI from a researched specification have a marginal cost close to zero." Still engineer-driven, with more and more of the work done by AI. |
| 3 | "Tell AI what you need" | 2033–2035 | "Tell AI what your business needs, and get software that is tailor-made for you. You no longer adapt to the standard solution." "Trained on our own library. The builder learns from every app created in Phases 1 and 2." |

The investor narration describes Phase 3 concretely: "you talk to a platform chatbot for half a day. It generates all the customer's software on our platform, fitted to the business." The investor deck (slide 20) uses the image this study borrows: "LIKE LEGO — Best pieces, one integrated build". The business plan lists "AI builder usage: generation and continuous adaptation of tailor-made software" as a Phase 3 revenue stream. The financial model budgets "Phase 3 AI R&D compute: built on open-weight models, not trained from scratch".

**The research-and-clone method already exists.** The folder `docs/research_kit/` briefs AI agents to write vendor-neutral "researched FDDs" from 100 to 260 public sources each. Ten such documents (22,000–33,000 words each) are in `docs/researched_*_FDD.docx`, and the whole suite has a combined FDD and TA (`docs/mail_FDD_TA_v3.md`, 10,642 lines) with an eight-step process for adding an app: research, placeholder review, FDD, TA, security review, implementation, pilot, release. The research is functional, "not anyone's source code, designs or assets". In other words, Phases 1 and 2 are *AI-engineer-assisted* block building, which is the user's framing. Phase 3 is the self-service model this study takes a first step towards.

**Where this study sits.** This study belongs before Phase 3. It asks how much of the Phase 3 builder a small open-weight model can learn from the library that exists in November 2026, and what the learning costs. The same model can help in Phases 1 and 2 as an assistant to the AI engineers: it proposes which blocks to reuse and drafts the integration, and a person or a frontier coding agent finishes the work (autonomy levels L1–L2, section 3.5).

**The shared long-term goal: continuous training.** In Phase 3, every customer conversation and every build is a new example of "this business needed this software". If those examples feed back into the model, the platform's model becomes more sophisticated about business with every customer. This is the roadmap's constant training, applied to a commercial skill. The roadmap says it can be safe only in a bounded form:
- per-customer deltas, never one shared model learning freely;
- a frozen anchor and judge screening every delta;
- a learning budget per interval;
- consent and the right to withdraw what a customer taught.

Experiment E11 is the first measurement of that loop on this capability. The OV Mail documents do not yet use the words "continuous training" or "proprietary model". The closest are "continuous adaptation" and "a proprietary library that becomes the training base for the Phase 3 AI builder". Section 15.4 lists what would have to be decided before any customer data could become training data.

## 2.3 The Thinking Economy

Stephane's article "The Thinking Economy" (LinkedIn, 29 August 2020) argues that technology mostly cuts costs and concentrates value, instead of creating new value. Over time that shrinks the economy for everyone, the large technology companies included. Its remedy is a change of mindset towards imagination and new value. It proposes a five-step "magical economic model":
1. "Imagine what is possible."
2. "Create as if you had a clean slate, as the first person to create it."
3. "Learn from what others have already created."
4. "See what you have thought of or created that is different from what already existed."
5. "Search for value in that difference."

The Software Builder is that model turned into a machine capability, and the training design follows it step by step:

| Thinking Economy step | Software Builder | Training source (chapter 5) |
|---|---|---|
| Imagine what is possible | The business owner describes the business, not the software. The model asks what the business does and wants, not which product it uses. | Elicitation dialogues (S8) |
| Create as if with a clean slate | The suite is designed for this business, not adapted from a standard package. | Requirements and process documents (S3), worked builds (S9) |
| Learn from what others have created | The catalogue: the own block library, and market knowledge of the best solution in each area and why it leads. | FDD, TA, code, market and sales-model information (S1, S2, S5, S6, S7) |
| See what is different | Gap analysis: what the business needs that no block covers, and what the market leaders do badly. | Researched FDDs, gap registers, market strengths and weaknesses (S1, S5) |
| Search for value in the difference | Build or adapt only the difference; value the result against what the market charges. | Code adaptation tasks (S9), sales-model information (S6) |

The article also contains a warning that applies to this study: technology used only to cut costs is "catastrophic" in the long run. A Software Builder could be used either way. It can replace the people who build software, or it can let every business have software that fits it, which nobody could afford before. The study measures capability; section 15.6 notes the choice.
