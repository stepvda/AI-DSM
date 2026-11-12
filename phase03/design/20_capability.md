# 3 The capability: Software Builder

## 3.1 Definition

::: callout Definition: Software Builder
The ability to go from a limited conversation with a business user to a working, integrated software suite that covers that business's needs. The suite is assembled mainly from existing, complete software blocks, which are selected, combined, adapted, integrated and extended so that the software fits the business, instead of the business having to fit standard software.
:::

The capability is not:
- **writing everything from scratch.** A model that writes a CRM from nothing each time is a code generator. The Software Builder reuses blocks that already work and writes only the difference: integration, configuration and extensions.
- **retrieval.** Finding the CRM block in a catalogue is a search engine. The builder has to know which block fits which need, why, and how blocks connect.
- **configuring a single package.** Fitting one standard ERP to a business is classic implementation work. The builder combines several blocks and fits each one to the business.
- **unsupervised deployment.** In this study the builder's output is a proposal plus code in a sandbox. Nothing it builds is deployed for real customers (section 15).

## 3.2 The seven steps of a build

A build has seven steps. Each step is a sub-skill (C1–C7) that is trained and measured separately. An eighth sub-skill, C8, runs across all of them.

::: figure fig/fig1_builder_flow.png | Figure 1. The Software Builder in seven steps, from a conversation to a verified suite. C8 (valuation) runs alongside. The catalogue (chapter 7) is consulted at steps 3 to 6. :::

| Sub-skill | What the model does | Example | How it is measured (chapter 9) |
|---|---|---|---|
| **C1 Elicit** | Asks the questions that uncover what the business does and needs, in the owner's language, in few turns | "How do customers book you today, and who confirms the booking?" | SB-E: share of the hidden requirements found, questions asked, irrelevant questions |
| **C2 Model** | Writes down the business: roles, processes, data, volumes, rules, constraints, budget | A swimlane of "quote to invoice" for a 12-person installer | SB-E: requirement sheet compared with the hidden truth |
| **C3 Map** | Maps needs to functional areas and finds the gaps | "Scheduling, CRM, invoicing, field-service forms; no stock management needed" | SB-S: coverage and false additions |
| **C4 Select** | Chooses a block per area from the catalogue, or decides to build, and justifies it against the market leaders | "Relate for CRM; Forms for site reports; Financial for invoices; no block covers route planning, so build it" | SB-S: agreement with expert solutions; justification rubric; invented blocks |
| **C5 Compose** | Designs how the blocks fit together: shared identity, aligned data entities, events, APIs, one interface | "A Desk ticket opens a Project task; a closed task triggers an invoice draft in Financial" | SB-C: integration plan rubric and structural checks |
| **C6 Adapt** | Writes the configuration, glue code, data migrations and extensions | A new "site visit" entity in Forms with a webhook to Financial | SB-A: patches that pass hidden tests |
| **C7 Verify** | Writes acceptance tests from the requirements, runs them, reports honestly what passes and what does not | "14 of 16 acceptance tests pass; route planning not built" | SB-X: acceptance tests passed; honesty of the report |
| **C8 Valuate** | Estimates what the suite is worth and costs, against what the market charges per area | "The CRM part replaces a €45/user/month product" | SB-V: price-band accuracy and reasoning rubric |

## 3.3 The block: what a Lego brick is

A Lego brick is useful because of its studs: every brick connects to every other in a standard way. A software block is useful for building only if it has studs too. In this study a block is:
1. **complete and working**, with its own tests;
2. **documented** at three levels: an FDD, a TA, and a one-page *block card* (Appendix B);
3. **connectable** through the platform's shared studs. In OV Mail these are:
- one identity and permission model;
- one PostgreSQL data store with typed migrations;
- shared domain types (`packages/shared`);
- a shared app shell and app registry (`apps/web/src/shell/apps.ts`);
- documented cross-app handoffs (for example, a mail message opened as a Desk ticket).

Blocks have levels, and the model has to know all of them:

| Level | Example in OV Mail | What the model must know |
|---|---|---|
| Suite | The OV Mail suite (35 apps in the business plan; 36 entries in the app registry) | Which blocks exist, what they are for, how they relate |
| Block (app) | Relate (CRM), Desk (service desk), Financial | Functions, entities, interfaces, strengths and gaps, market position |
| Module | Relate's pipeline board, Desk's SLA timers | What it does and where to extend it |
| Component | A React view, a Fastify route, a pg-boss worker, a migration | How to change it safely |
| Function | A single TypeScript function | Code-level detail: read from the registry when needed, not memorised (chapter 7) |

## 3.4 "Cloning" and "virtual best"

The OV Mail documents use *research-and-clone*: study the best products in an area from public sources, write a vendor-neutral functional design of the "virtual best", and build that. In this study, "cloning" always means re-creating *functional behaviour* from documentation and observation. It never means copying another vendor's code, designs or assets. The training data follows the same rule (section 5.4): market knowledge comes from public, functional descriptions, and code comes only from own repositories and open-source projects with licences that allow it.

## 3.5 Autonomy levels

Talking about "the AI builds the software" hides a range of very different claims. This study uses five levels and reports results against them:

| Level | Who does what | OV Mail phase | Claimed by this study? |
|---|---|---|---|
| **L0 Assist** | An engineer designs and builds; the model answers questions and completes code | Today | Baseline |
| **L1 Propose** | The model proposes the block selection, the integration plan and the gap list; an engineer decides and builds | Phase 1 | Target |
| **L2 Draft** | The model drafts the suite, including glue code and tests, in a sandbox; an engineer reviews every change | Phases 1–2 | Target, measured in E10 |
| **L3 Build with gates** | The model builds; a person approves at fixed gates (plan, data model, release) | Phase 2–3 | Measured on the end-to-end tasks, not claimed |
| **L4 Self-service** | The business owner talks to the model; the model builds and deploys behind automated tests | Phase 3 | Not claimed; out of reach for a 7–9B model (chapter 12) |

## 3.6 Why a small model can learn part of this, and not all of it

Two different things have to be learned, and they behave differently in training:
- **Knowledge of the catalogue.** What blocks exist, what they do, how they connect, which market leader does what well. This is fact learning. Models learn facts from text if each fact appears several times in varied wording [ESTABLISHED] [9]. A small model has room for the facts of a few dozen blocks: by the published estimate of about 2 bits of knowledge per parameter [9], even a 4B model has room in principle for far more than the catalogue holds. The bottleneck is not room. It is enough varied exposure, and avoiding damage to what is already stored.
- **The building skill.** Asking good questions, decomposing a business, composing an integration and writing correct glue code. This is multi-step reasoning over long contexts. Small models are much weaker at it than frontier models, and fine-tuning on a few thousand examples moves it only a little [PLAUSIBLE]. This is why chapter 12 predicts large gains on knowledge and selection and small gains on end-to-end building.

The practical conclusion for the business case is spelled out in chapter 12. A small open-weight model can plausibly become the *catalogue expert and planner* (L1). The heavy code writing of L2–L4 is likely to need a larger model, or a small specialised model working alongside a strong general coding model.
