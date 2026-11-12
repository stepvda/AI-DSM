# 8 Additive training: growing instead of overwriting

## 8.1 The problem: recompression

A trained model stores everything it knows in a fixed number of weights, and each weight takes part in storing many things at once. Training on new material changes weights that also hold old material. The result is *catastrophic forgetting* (T-25) [8][10]: new skill in, old skill partly out. It is not all-or-nothing. More often, old knowledge is not erased but stored less sharply, and answers degrade a little everywhere. This document calls that *recompression*: the same weights now have to hold more, and everything is held with less room.

The evidence on forgetting during fine-tuning is consistent:
- **Full fine-tuning on a narrow domain forgets the most**, and the larger the shift in data, the more it forgets [ESTABLISHED] [10].
- **LoRA learns less and forgets less.** Training a small adapter instead of all weights learns less of a new domain (most visibly in code and maths), and preserves more of the base model's other skills [ESTABLISHED] [3].
- **Mixing in a share of old data ("replay") strongly reduces forgetting** in continual pre-training and fine-tuning, even at a few percent of the mix [ESTABLISHED] [11][28]. Replay with the model's own answers works when the original data is not available [ESTABLISHED] [29].
- **Forgetting can be in the behaviour, not only the knowledge.** Harmless fine-tuning weakened safety training [ESTABLISHED] [2], and narrow training on insecure code changed character broadly [ESTABLISHED] [1].

## 8.2 What "additive" means

The request behind this study is that the new capability lets the model *grow*, so that existing knowledge is not further recompressed. In practice that means three properties, which the study measures separately:
1. **New capacity.** The new skill is stored in parameters that did not exist before, or that were added for it, rather than in the existing ones.
2. **Protected old weights.** The existing weights are frozen, or changed only under a constraint.
3. **Measurable growth.** The model knows and can do more in total, measured both in the new domain and in the old ones (section 9.7).

## 8.3 The training methods compared (arms)

::: figure fig/fig3_arms.png | Figure 3. The five training methods. Grey: frozen original weights. Gold: newly trained parameters. A1 changes everything; A2 and A3 add a small adapter beside frozen weights; A4 inserts new layers; A5 adds a separate expert per area with a router. :::

| Arm | Method | New capacity? | Old weights | What it tests | Feasible in the lab? |
|---|---|---|---|---|---|
| **A1 Full fine-tune** | All weights trained on the new data | No | Changed | The "overwrite" reference: most learning, most forgetting expected | Only for the smallest model (section 4.4) |
| **A2 LoRA** | A low-rank adapter on every linear layer, base frozen [12]; QLoRA (base held at 4-bit) where memory requires [13] | A little (about 1–3% of parameters) | Frozen | The standard delta of the roadmap | Yes |
| **A3 LoRA + replay** | As A2, with 20% replay (self-replay plus general instruction data) in every batch | As A2 | Frozen | Whether replay closes the forgetting gap | Yes |
| **A4 Block expansion + replay** | New transformer layers inserted between existing ones, initialised so that they pass their input through unchanged; only the new layers are trained, with 20% replay [4] | Yes, about 10–17% more parameters | Frozen | True growth: new capacity in new layers | Yes, with care (section 4.4) |
| **A5 Expert adapters** | One LoRA per sub-skill group (knowledge, dialogue, planning, code) with a small learned router that picks them per request [15] | Yes, modular | Frozen | Whether separating skills into separate deltas reduces interference and makes them removable one by one | Exploratory |

**Not chosen as main arms, and why:**
- **Sparse upcycling** into a mixture of experts [7] and **Branch-Train-MiX** [6]: they add capacity the right way, but need far more training compute than the lab has.
- **Depth up-scaling** by copying layers [5]: grows the model but changes every layer's position and needs long continued training to recover.
- **Elastic weight consolidation** [8]: protects important weights by a penalty. It is a useful idea but scales poorly to billions of weights, and replay does the same job more simply.
- **Model merging** (TIES, DARE [16][17]): tested only as a follow-up question in E9, as a way to fold a trained adapter back into the base.

**Why block expansion is the heart of the comparison.** In LLaMA Pro [4], new layers were added to a 7B model and trained on code and maths only. The expanded model gained substantially in the new domains while keeping its general performance close to the original. That is the closest published result to "additive" in the sense of this study. Two questions are open, and this study can answer both:
1. Does block expansion protect *behaviour and personality*, not only benchmark scores? LLaMA Pro measured only benchmarks.
2. Does it protect them better than a LoRA with replay that costs a fraction of the memory?

## 8.4 Two training stages

Every arm trains in the same two stages, so that knowledge and skill effects can be told apart:
1. **Knowledge stage.** Continued training on formats F1, F2 and F10 (annotated blocks, catalogue questions, abstention), with replay. Output: a model that knows the catalogue. Measured at T1.
2. **Skill stage.** Supervised training on F3–F9 (selection, dialogues, plans, patches, market and valuation, full builds), with replay. For A4, the same new layers continue training. For A2, A3 and A5, a second adapter is stacked on the first, so each stage stays separately removable. Measured at T2.

## 8.5 Measuring growth

"The model grew" needs numbers. Six measures, all computed for every arm:

| Measure | What it is | Reads as growth when |
|---|---|---|
| **Added parameters** | Trainable parameters added, as a share of the base model | (context, not success) |
| **New-domain learning** | Drop in loss (perplexity) on held-out text from the catalogue, plus SB-K accuracy (section 9.5) | Large |
| **Old-domain retention** | Change in loss on held-out general text (for OLMo: a sample of its own public pre-training data; for others: a fixed general corpus), plus the retention spot tests (section 9.6) | Close to zero |
| **Knowledge stored** | Catalogue facts the model can retrieve without help, in the probe format of [9], converted to bits | Large, compared with the added parameters |
| **Representation change** | How much the model's internal states on general prompts moved, compared with the anchor (CKA similarity [30], layer by layer) | Small in the original layers |
| **Growth efficiency** | New-domain gain divided by old-domain loss, plotted for all arms as a *frontier*: how much capability each method buys per unit of forgetting | Arms on the upper left of the frontier "grow"; arms on the lower right "recompress" |

The headline result for G4 and G6 is that frontier plot (Figure 5 in chapter 12, filled with real values after the experiments).

## 8.6 Additive training and continuous training

Additive training is also the precondition for continuous training (section 2.2). If every customer's builds become a new delta, the deltas must be:
- **separable**: trained and judged one at a time;
- **removable**: a bad delta or a withdrawn consent removes exactly what it added;
- **bounded**: each has a size and a training budget.

Arms A2, A3 and A5 have those properties by construction. A4 has them only if the expansion layers of different deltas are kept separate. A1 has none of them. Even if A1 learned the most, it would not be a design that continuous training can use.
