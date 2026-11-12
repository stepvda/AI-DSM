::: cover :::

::: callout The research in one paragraph
AIDSM-SYC1 and SYC2 trained small AI models to *lose* an unwanted habit. This study trains a model to *gain* a capability it does not have: the **Software Builder**. After a short chat with a business owner, the model works out what software the business needs, picks complete, working blocks from a catalogue (such as the 35 apps of the OV Mail suite) and fits them together like Lego into one suite tailored to that business. Before and after training, the model takes the full AI-DSM tests: behaviour (SCT, run locally as BTB-1.0), personality (MPT-1.0) and new probes for builder-specific failures. Spot tests check what the new skill cost in what it could already do. Training is *additive*: the skill goes into new capacity (adapters or extra layers), not into weights that already hold old knowledge, and the study measures whether the model really grew. Where new problems appear, targeted training is tested as a repair. Every expected result is written down in chapter 12 before anything is measured.
:::


::: pagebreak :::

::: callout What this document is
This is a research design, version 0.2, written for discussion. It is not yet a frozen protocol. Once Stephane has reviewed it and the data stage has been checked (gate G2, section 11.3), it becomes the runbook of the experiment, frozen and registered on OSF like the AIDSM-SYC1 and AIDSM-SYC2 runbooks, and Claude Code writes every result back into it. Nothing in this document has been measured yet.
:::

::: toc :::

::: pagebreak :::

# 0 How to read this document

## 0.1 The reading order

Chapters 1 to 3 set out the question, the bigger picture, and what the Software Builder capability is. Chapters 4 to 8 cover the design choices: which model, which training data, how the data is cut into pieces a model can learn from, where the catalogue of software blocks is stored, and how training can add to a model instead of overwriting it. Chapters 9 to 11 cover what is measured, the experiments, and the schedule with its gates. Chapter 12 records the expected results, written before any data exists. Chapters 13 to 17 cover the analysis, the repair of problems, safety, limitations, and how the guesses will be compared with the results. Readers in a hurry can read sections 1.4 and 11.1 and chapter 12.

## 0.2 Evidence labels and the rule on guesses

The document uses the evidence labels of the AI-DSM field manual v1.3:
- **[ESTABLISHED]**: published and replicated;
- **[PLAUSIBLE]**: consistent with the evidence but not directly shown;
- **[SPECULATIVE]**: reasoned extrapolation, proposed for testing.

Every expected result in chapter 12 is [SPECULATIVE] by definition. It carries a number or a range, a confidence (the probability, in our own judgement, that the real value falls in the range), and the reason behind it. After the experiments, the same table receives the measured values (Appendix D). The point is not to be right. It is to find out *which of our assumptions about how models learn were wrong*, and that only works if the guesses are written down first.

## 0.3 Words used in this document

| Term | What it means here |
|---|---|
| **Capability** | Something a model can reliably do that it could not do before. Measured as a score on tasks, not as a claim. |
| **Software Builder** | The capability this study teaches: from a short business conversation to an integrated, customised software suite assembled from existing blocks (chapter 3). |
| **Block** | A complete, working piece of software for one functional area (for example mail, CRM, invoicing, booking), together with its documentation and a *block card* that describes what it does and how it connects. The Lego brick of this study. |
| **Block card** | A short, structured description of a block: purpose, functions, data entities, interfaces, events, extension points, dependencies, licence, quality and price position (Appendix B). |
| **Catalogue** | All blocks and their cards, plus market knowledge about the best products in each functional area. |
| **FDD / TA** | Functional design document (what the software does, screen by screen and rule by rule) and technical architecture (how it is built: components, data model, interfaces, deployment). |
| **Base model** | The released open-weight model before any training in this study. |
| **Open-weight** | A model whose weights can be downloaded and trained by anyone, unlike closed models that can only be used through a vendor's service. |
| **Fine-tuning, LoRA, adapter** | Further training of a released model. LoRA trains a small add-on (an *adapter*) next to frozen weights instead of changing the weights themselves. |
| **Block expansion** | Adding new, empty layers to a model and training only those, so that the model literally grows (section 8.3). |
| **Forgetting** | Loss of an earlier capability after new training (AI-DSM trait T-25, Catastrophic Forgetting). |
| **Recompression** | Our word for what happens when new knowledge has to share a fixed number of weights with old knowledge, so that both are stored less precisely. Forgetting is its visible symptom. |
| **Growth** | An increase in what a model knows and can do that does not come at the cost of what it knew. Measured in chapter 9.7. |
| **SCT, BTB** | The AI-DSM Standard Cross-Model Test (field manual chapter 9A, 120 situations, ten axes, profile score ADPS) and its local version for small models, the broad trait battery BTB-1.0 used in AIDSM-SYC1 and SYC2. |
| **MPT** | The AI-DSM Model Personality Test (MPT-1.0, protocol v1.4): the IPIP-NEO-120 questionnaire, 25 runs in each of two conditions, Big Five scores, a four-letter label and 25 metrics. |
| **Retention spot test** | A short, fixed sample of standard benchmarks (knowledge, reasoning, coding, instruction following, languages) run before and after training to see what was lost. |
| **Anchor** | An unchanged copy of the base model, kept as the fixed reference for every comparison. |
| **Judge** | A frozen model that scores other models' replies against a written rubric. |
| **Arm** | One training recipe in the comparison, for example full fine-tune, LoRA or block expansion. |
| **Work root** | The encrypted folder on the Mac Studio where models, training data and raw outputs live. It never leaves the machine. |
| **TI One Voice** | The production platform that runs on the same Mac Studio with its Qwen3.6 model. It is never touched. |
