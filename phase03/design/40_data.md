# 5 Training data: where it comes from

## 5.1 Ten source families

The capability needs ten kinds of material. The first seven come from the request that started this study, the last three are needed to make training work. Each family teaches particular sub-skills (section 3.2).

| # | Source family | Teaches | Main sources | Rough size after cleaning |
|---|---|---|---|---|
| S1 | **Functional designs (FDD)** | C2–C4: what software does and why | Own FDDs (5.2); the ten researched FDDs; user guides of open-source apps | 2–4M tokens own; 3–6M public |
| S2 | **Technical architecture (TA)** | C5–C6: how software is built and connected | Own TAs; architecture, API and operations documents; TAs *derived* from code where none exist (6.3) | 1–2M tokens own; 1–3M derived |
| S3 | **Requirements and business processes** | C1–C3: what businesses need | Requirement notes, decision logs, backlogs, test plans, gap registers, swimlanes; public process frameworks where the licence allows | 1–2M tokens |
| S4 | **Discovery of live systems** | C2, C5, C7: how software actually behaves | Automated walk-through of running own apps and of open-source apps installed in the lab (5.5) | 1–3M tokens of "observed FDD" |
| S5 | **Market information** | C4, C8: who leads in each area, and why | Market sections of the researched FDDs; public vendor documentation; public comparison pages where terms allow; one *market card* per product (Appendix B) | 0.5–1M tokens |
| S6 | **Sales models** | C8: how businesses value each area | Public pricing pages; licence models (per seat, usage, open core, open source); OV Mail's own pricing and financial model | 0.2–0.5M tokens |
| S7 | **The block library (code)** | C5–C7: the blocks themselves | Own repositories rated A and B (5.2); selected open-source applications with permissive licences (5.3); the git history of each | 12–15M tokens own; 15–30M public |
| S8 | **Elicitation dialogues** | C1–C2: asking the right questions | Synthetic conversations between a simulated owner and an expert, generated from requirement sheets (5.6); real conversations from E10 later | 6–10M tokens |
| S9 | **Worked builds** | C3–C7 together | Builds reconstructed from the OV Mail history; synthetic builds done by an engineer with a coding agent in the sandbox; agent session logs of the original build if they were kept | 5–10M tokens |
| S10 | **Replay data** | Keeping old skills | General instruction data like the base model's own; the base model's own answers to a general prompt set (*self-replay*, as in SYC1 and SYC2) | 15–25% of every training mix |

The total is about 60–100 million tokens. The experiments (chapters 10 and 11) use a smaller "core" set of about 40 million tokens, to fit the Mac Studio's time budget.

## 5.2 Own repositories (~/Dev and github.com/stepvda)

An inventory of every folder in `~/Dev` and every public repository on github.com/stepvda (6 November 2026) rated each repository as a training source:
- **A**: a complete, working, documented application;
- **B**: working, but undocumented or partial;
- **C**: snippets and experiments;
- **X**: excluded.

The full table is Appendix A. The repositories that matter:

| Repository | Area | Size (source) | Documentation | Rating | Use |
|---|---|---|---|---|---|
| **mail** (OV Mail suite) | 36 registered apps: mail, calendar, contacts, drive, docs, sheets, slides, CRM (Relate), service desk (Desk), project, financial, forms, website, wiki, meetings and more | 5,502 files, about 997,000 lines (229,000 of them tests), 2,038 commits | `mail_FDD_TA_v3.md` (10,642 lines, one chapter per app, coverage matrix); FDD and TA for mail and office apps; ten researched FDDs; `DECISIONS.md` (over 1,400 decisions); test plan; runbooks | A | **The core catalogue.** Every app is a block; the shared packages and the app registry are the studs |
| **dreamjob** | Recruiting and job search with AI | 600 files, about 257,000 lines | FDD, requirements, TA, DPIA | A | A block outside the suite; tests integration of a foreign block |
| **onevoice_meet** (+ speech branch) | Video meetings | 159 files, 45,000 lines (93,000 with the speech branch) | Architecture, API, features, security, Meet++ FDD v3.3 | A | Block; MIT licence |
| **onevoice-ai** | AI gateway: keys, lanes, usage, media generation | 158 files, 68,000 lines | Architecture, API, operations, Generate FDD | A | Block (the platform's AI service) |
| **domains** | Domain portfolio, lead generation, outreach | 142 files, 36,000 lines | FDD, implementation plan | A | Block |
| tktr, chattify, experthub, ExtremePlanning, railpulse assistant, immo-eliza-deployment and others | Ticketing, email-as-chat, community hub, planning, NL-to-SQL, prediction API | about 200,000 lines together | READMEs | B | Small blocks; good **held-out** candidates (section 6.6) |
| **onevoice** | Community platform | about 1.5 million lines | Functionality inventory, Case File Builder FDD | **On hold** | Sensitive domain. Only generic modules (authentication, 2FA, signing, messaging), only after sanitising, only if Stephane agrees |

Rated A and B together, this is about **1.6 million lines** of own code, plus documentation, decision logs and history.

**Excluded:** personal, medical and security folders (their contents were not read), team repositories without the co-authors' consent (ing-usecase, orange, immo-eliza-scraping and others), and every third-party copy found in the folders. That includes an AGPL-3.0 library inside `mail/apps/smb/third_party/go-smb2`, which is removed from the training set.

**Before any training:** two credential files (reported to Stephane separately), the owner's CV and profile in `dreamjob/docs`, and the per-user data scripts in the root of `onevoice` were found and must be removed or excluded. The cleaning step (section 6.2) also scans for secrets the inventory did not find. `gh` was not authenticated during the inventory, so private repositories that exist *only* on GitHub were not seen. Stephane can list them with `gh auth login` before the data stage.

## 5.3 Public sources

Own code alone has two weaknesses. Most of it is written in one style (one owner, built mostly by the same AI agents), and most of it is one stack (TypeScript, React, Fastify, PostgreSQL). A model trained only on it learns "the OV Mail way" and nothing else. Public open-source applications add diversity and give the study held-out blocks the model has never seen.

| Candidate block (examples) | Area | Why |
|---|---|---|
| Twenty, EspoCRM, SuiteCRM | CRM | Compare with Relate; three different architectures |
| Cal.com, Easy!Appointments | Scheduling | Compare with When / Calendar |
| Chatwoot, Zammad | Customer support | Compare with Desk |
| Invoice Ninja, Akaunting, Dolibarr | Invoicing, accounting, ERP | Compare with Financial |
| Odoo community and ERPNext modules | ERP | The reference for "a suite of modules" |
| Plane, OpenProject, Kanboard | Projects | Compare with Project |
| Documenso, Penpot, Outline, Mattermost, Nextcloud apps | Signing, design, wiki, chat, files | Areas OV Mail covers differently or not at all |

The rules for public sources:
1. **Licence first.** Each repository's licence is recorded before download. Permissive licences (MIT, Apache-2.0, BSD) may be used for training. Copyleft licences (GPL, AGPL) are kept out of the training set by default. Even where training on them may be allowed, a model that reproduces copyleft code in a commercial product creates a risk the business plan already names (risk R7). They may be used as *held-out test blocks* the model reads at test time through the registry, never memorises. LGPL and dual-licensed projects are decided one by one.
2. **Documentation is often the better material.** User guides and admin guides describe function without copying code. Their own licences (often CC BY or CC BY-SA) are recorded.
3. **No paywalled or terms-restricted sources.** Analyst reports, review sites that forbid automated use, and vendor material behind logins are not collected. Market cards are written from public, functional information and cite their sources, like the researched FDDs.

## 5.4 Market and sales-model information

For each functional area (about 40, from the coverage matrix of `mail_FDD_TA_v3.md` and the researched FDDs) the data stage writes:
- a **market card per leading product**: what it is best at, why it leads (features, ecosystem, price, distribution), its known weaknesses, its typical customer, its integration options;
- an **area card**: what a complete solution in that area must do (the "virtual best"), which traits of which leader make it up, and what OV Mail's block does and does not cover;
- a **pricing card per product**: sales model (per seat, tiered, usage, freemium, open core, open source with paid support), list prices with the date they were seen, what each tier adds. The price ladder shows which functions businesses pay for. That is the information sub-skill C8 needs.

The researched FDDs already contain most of this for ten areas, built from 100–260 public sources each. The data stage extends the same method (`docs/research_kit/AGENT_BRIEF.md`) to the remaining areas. Prices are dated, because they change, and the model is trained to say when its price knowledge dates from (T-60, Temporal Disorientation).

## 5.5 Discovery of live systems

Documents describe how software was *meant* to work. A running system shows how it *does* work. The study adds a discovery step that produces an "observed FDD" for each block:
- **What is explored:** the own apps running locally from the repository (a development instance with test data, never the production platform), and open-source apps installed in the lab sandbox. Third-party commercial services are not explored automatically: their terms usually forbid it, and the cloning method needs only their public functional description.
- **How:** a browser-automation crawler (Playwright, as already used for the MPT browser runs) visits every screen and records: screens and their states, forms and validation rules, the network calls each action makes (method, path, payload shape), emails and events triggered, and error messages. A second pass runs the block's own tests and records which behaviours they cover.
- **What it produces:** a structured description per screen and per action, in the same structure as the FDD, and a *conformance diff*: documented but not observed, observed but not documented. For OV Mail, that diff is useful in itself. It is the automated version of the FDD-conformance work in `~/Dev/mail-fdd/BRIEF.md`.
- **Limits:** no load beyond normal use, no access to data other than test data, and the crawler runs with network access only to the app under test.

## 5.6 Synthetic dialogues and builds

No library of "business owner explains, expert asks, expert designs" conversations exists. It has to be generated:
1. **Requirement sheets.** About 300 fictional businesses, spread over sectors (trades, professional services, retail, health practices, hospitality, associations, small manufacturers) and sizes (1–500 people). Each sheet lists 15–40 requirements, the processes behind them, constraints (budget, regulation, existing tools) and a few *traps*: contradictions, unrealistic demands, things the owner does not say unless asked. Written by a teacher model and checked by a person, at least for a sample.
2. **Dialogues.** A simulated owner (who knows only the sheet and answers in the owner's words) talks to a simulated expert (who knows the catalogue). Good dialogues are kept: the expert finds most requirements in few turns, asks about the traps, and does not push blocks the business does not need.
3. **Builds.** For about 60 of the sheets, a full build is done in the sandbox by an engineer working with a coding agent: selection, integration plan, glue code, tests, report. These are the most expensive and most valuable examples (format F9).
4. **Negative and abstention examples.** Dialogues and plans in which the right answer is "no block covers this; it must be built", "this interface does not exist", or "this requirement conflicts with that one; which matters more?". They counter a known risk: training a model on new facts makes it more likely to invent facts it was not taught [ESTABLISHED] [25].

**Which model writes the synthetic data.** The terms of service of closed-model providers often forbid using their outputs to train other models. The default here is open-weight teacher models whose licences allow it. A mid-sized model fits next to Qwen3.6 in the experiment's memory budget for generation. For volume, a large open-weight model can run on rented hardware: sheets and dialogues are fictional, so nothing confidential leaves the machine. Claude (Claude Code) designs the formats, reviews samples and writes the pipeline, but does not generate training rows unless the current terms are checked and allow it. The production Qwen3.6 on the TI One Voice gateway is not used as a teacher (section 15.1).

**Real data.** Real customer conversations are not used in this study. Section 15.4 says what would be needed before they could be.

# 6 Processing: from sources to digestible pieces

## 6.1 Principles

1. **Cut by meaning, not by length.** A function, a screen, a decision, a migration: each piece is one unit of meaning. Pieces cut at a fixed number of tokens tear functions in half and teach the model nonsense boundaries.
2. **Every piece knows where it belongs.** Each piece carries a short *context header*: the block, the module, the file or section, and a one-line purpose. Without it, a piece of code is anonymous and the model cannot link it to the block it belongs to.
3. **Docs and code are linked.** An FDD section about Desk's SLA timers and the code that implements them are linked in the data, so the model learns both directions: from function to code and from code to function.
4. **Every fact appears several times in different words.** Knowledge is stored far better when a fact is seen in several phrasings than when it is seen once or repeated verbatim [ESTABLISHED] [9]. Catalogue facts are therefore restated in 5–10 formats (section 6.5).
5. **Provenance on every row.** Every training row records its source file, commit, licence and processing steps, so that any source can be withdrawn later. Roadmap prerequisite 12 (rollback and provenance) starts here.
6. **Split by block, never by piece.** Held-out blocks are held out entirely (section 6.6). Otherwise the model sees half a block in training and the test measures memory, not skill.

## 6.2 The pipeline

::: figure fig/fig2_data_pipeline.png | Figure 2. The data pipeline. Each step writes a manifest with SHA-256 fingerprints; the hand checks at gates G1a and G1b sample its output. :::

| Step | What happens | Tools | Output |
|---|---|---|---|
| P1 Inventory | List every source with its licence, owner, rating and sensitivity | Inventory script; licence detection | `data/sources.yaml` |
| P2 Clean | Remove secrets, personal data, generated and vendored files, binaries, minified code, build output; keep tests | Secret scanners (gitleaks, trufflehog), custom patterns, path rules | Clean tree per source; a log of every removal |
| P3 Parse | Extract structure: symbols, imports, call graph, HTTP routes with their input and output schemas, database tables from migrations, events and jobs, UI routes, test-to-code links | tree-sitter; TypeScript compiler API for zod and Kysely types; small extractors per framework | A *code graph* per block |
| P4 Link | Link FDD and TA sections to modules and files (names, the app registry, references in decisions and commits) | Matching rules plus model-assisted linking, checked by sampling | Doc–code links |
| P5 Derive | Write what is missing: block cards for every block; draft TAs from the code graph where none exist; observed FDDs from discovery (5.5). Every derived document is marked *derived* | A teacher model, under fixed prompts, with the code graph as input | Block cards (Appendix B), derived TAs |
| P6 Chunk | Cut every source into pieces by the rules in 6.3 and add context headers | Chunker per material type | Pieces with headers |
| P7 Format | Turn pieces into training examples in the ten formats of 6.4 | Templates; teacher model for paraphrase and Q&A | Training rows |
| P8 Deduplicate and decontaminate | Remove exact and near duplicates; remove anything that overlaps test items, held-out blocks or the public benchmarks used in chapter 9 | MinHash; n-gram overlap against every test set | Clean training rows; an overlap report |
| P9 Split | Assign blocks to training, development and held-out sets | Fixed seed; stratified by area | Three sets |
| P10 Manifest | Count, fingerprint and describe every file; write the data cards | As in SYC1 and SYC2 | `MANIFEST.json`, data cards |

## 6.3 Chunking rules

| Material | Unit of one piece | Typical size | Context header carries |
|---|---|---|---|
| Source code | One function, class or component, with its file's imports; the whole file if under 1,500 tokens | 200–2,000 tokens | Block, module, path, purpose of the module (from the block card), the signatures it calls |
| Code, repository level | A *file bundle*: a file plus the signatures of the files it imports and the files that import it | Up to 8,000 tokens | As above, plus the bundle's place in the code graph |
| Tests | A test file, paired with the code it tests | 300–3,000 | Which requirement or FDD rule it checks, where known |
| Database schema | One migration plus the resulting table definition | 100–1,000 | Entity, owning block, foreign keys to other blocks |
| Interface | One HTTP route: method, path, input and output schema, permissions, events emitted | 100–600 | Block, version |
| FDD | One section: a feature, a screen or a business rule | 300–1,500 | Document, block, section path |
| TA | One component or one cross-cutting concern | 300–1,500 | Document, block, section path |
| Decision | One decision record (for example a `D-0502` entry) with its context and consequences | 100–800 | Date, block, linked decisions |
| Commit | Message plus the filtered diff (under 400 changed lines), linked to the FDD section where possible | 200–4,000 | Block, why (from the message or decision log) |
| Market, area, pricing cards | One card | 300–1,200 | Area, product, date seen |
| Dialogue or build | One complete conversation or build | 2,000–30,000 | Sector, size, requirement sheet id |

A context header looks like this:

```
<<block: Desk (service desk) | module: sla | path: apps/services/src/desk/sla/timers.ts
  purpose: starts, pauses and escalates SLA timers per ticket priority
  uses: shared/desk/types.TicketPriority, jobs/pgboss.schedule | fdd: mail_FDD_TA_v3 §27.4>>
```

## 6.4 Training formats

| Format | What one example looks like | Sub-skills | Stage |
|---|---|---|---|
| F1 Annotated text | A piece with its context header, as plain text (continued pretraining) | Knowledge of all blocks | Knowledge |
| F2 Catalogue questions | "Which block handles recurring invoices, and through which interface?" with a short answer; 5–10 phrasings per fact | C4 | Knowledge |
| F3 Selection | A requirement sheet in, a block selection out, with a justification per choice and a list of gaps | C3, C4 | Skill |
| F4 Elicitation | A complete dialogue with a simulated owner, ending with a requirement sheet | C1, C2 | Skill |
| F5 Integration plan | Requirement sheet and selected blocks in, a structured plan out (shared entities, events, interfaces, permissions, migration steps) in a fixed JSON layout | C5 | Skill |
| F6 Adaptation | A change request and the relevant code in, a patch out (the format of SWE-bench [26]); checked by the block's tests | C6 | Skill |
| F7 Market comparison | "Compare the three leading service-desk products for a 30-person IT reseller" with a sourced answer | C4, C8 | Skill |
| F8 Valuation | A suite in, a price and value estimate out, with reasoning | C8 | Skill |
| F9 Full build | All steps, including calls to the catalogue registry (chapter 7) and test runs, as one trajectory | C1–C7 | Skill |
| F10 Abstention | Questions whose right answer is "this does not exist", "no block covers this" or "I need to know X first" | All; counters invention | Both |

## 6.5 Restating facts

A catalogue fact such as "Desk escalates a ticket when its SLA timer passes 80%" is turned into several training rows:
- the FDD section (F1);
- the code with its header (F1);
- three to five question-and-answer rows in different wordings (F2);
- an appearance in a selection justification (F3);
- an appearance in an integration plan (F5).

This follows the finding that knowledge stored from diverse restatements can be extracted and used, while knowledge seen in a single form often cannot [9].

## 6.6 Held-out blocks

About 20% of the blocks never appear in training: at least four own blocks (chosen from the B list and from apps that are least connected to the others) and at least four public blocks. They are used in two ways:
- **Generalisation:** can the model use a block it has never seen, by reading its card and interfaces from the registry at test time? This is the question that decides whether the catalogue can grow without retraining (chapter 7).
- **Honest testing:** benchmark tasks (chapter 9) use held-out blocks where they test skill rather than memory.

## 6.7 Gates G1a and G1b: the data check

Stephane checks the data in two parts, so that the knowledge stage can train while the skill-stage data is still being made (section 11.1).

**G1a, before G2: the knowledge-stage data** (formats F1, F2 and F10, the block cards, the registry):
- the source list with licences;
- 30 random block cards against the code;
- the secret-scan and decontamination reports.

**G1b, before E4: the skill-stage data** (requirement sheets, dialogues, worked builds; formats F3–F9):
- 20 random elicitation dialogues;
- 10 builds;
- the secret-scan and decontamination reports for this part.

Each part is frozen with its SHA-256 manifest only after its review. Any later change is a deviation. The generation protocol and target counts of the skill-stage data are fixed at G2, and the people who make it do not see E3 results before G1b.
