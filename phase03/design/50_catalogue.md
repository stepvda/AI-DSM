# 7 Storing the catalogue of blocks

## 7.1 The question

The catalogue holds about 1.6 million lines of own code, the documentation of 40 or more blocks, and the market knowledge for about 40 functional areas. It will keep growing: the business plan promises 50 or more apps by Phase 2. Where should the model's knowledge of it live?

At one extreme, everything is trained into the weights, and the model "just knows" every block. At the other, nothing is: the model looks everything up each time. Between them are several designs. The choice decides how exact the model is, how it handles a new block, how often it must be retrained, and how much it forgets. It also connects directly to the roadmap's three routes: knowledge through memory, skills through deltas (section 2.1).

## 7.2 The options

| Option | How it works | Strengths | Weaknesses |
|---|---|---|---|
| **O1 Weights only** (parametric) | All catalogue knowledge is trained into the model | Fast; no extra infrastructure; works offline. Knowledge stored in the weights can be *combined* in reasoning: the model can "see" that two blocks fit without looking them up | Exact details (interface names, fields, versions) are recalled unreliably, and the model invents plausible ones (T-19, T-77) [25][27]. A changed block means retraining. Every round of training risks forgetting (T-25). No source to cite. Memorised code can be reproduced verbatim, which is a licence risk |
| **O2 Retrieval over pieces** (vector search, *RAG*) | Pieces from chapter 6 are stored in a search index; the most similar pieces are added to the prompt [20] | Exact and current; cites its sources; no retraining when a block changes; scales to any size | Retrieval misses when the owner's words ("customers ring to rebook") are far from the code's words ("reschedule endpoint"). Pieces lose their context. Composing six blocks needs many lookups. A model that does not know the catalogue does not know what to look for. The OV Mail gateway has no embeddings service yet (it returns 501), so a small embedding model has to be added |
| **O3 Registry with tools** | The catalogue is a structured database behind a few tools: `search_blocks(need)`, `get_card(block)`, `get_interface(block, name)`, `get_code(path)`, `check_fit(a, b)`. The model calls them like a coding agent calls its tools | Exact, typed and versioned. Compatibility can be checked by the registry, not guessed. Every call is logged, so the build can be audited. The model learns a *skill* (how to use the catalogue) rather than a pile of facts, so it generalises to new blocks | Needs discipline: every block must have a correct card and interface listing. Small models are weaker at long sequences of tool calls. Slower than recall |
| **O4 Code knowledge graph** | Blocks, entities, interfaces, events and dependencies as nodes and links, queried by the model, sometimes with summaries per cluster (GraphRAG [23]) | Answers "what else breaks if I change this entity?" and "which blocks already share the Contact entity?", the questions composition needs | Building and maintaining the graph is work, and extraction errors become wrong answers. Mostly an addition to O3, not an alternative |
| **O5 Long context** | The whole catalogue (cards, not code) is placed in the prompt | Simple | The cards alone run to hundreds of thousands of tokens. Performance falls with length (T-75, Long-Context Degradation). Memory on the Mac Studio: about 20 KB of cache per token for the production model's family |
| **O6 Adapter per block or per area** | One small adapter per block or per functional area; a router picks the ones a task needs | Modular and *additive*: a new block is a new adapter; a bad one is removed without touching the others. Matches the roadmap's deltas exactly | Several adapters active at once can interfere. The router is another thing that can fail. Many adapters to maintain. Still weights, so still inexact on details |
| **O7 Memory layers** | Very large, sparsely used lookup layers inside the model hold the knowledge [18][19] | Capacity grows with the memory, and new knowledge disturbs the rest of the model much less | Research-grade; not available in the MLX tools this study uses; out of scope for the lab, noted for the future |
| **O8 Hybrid** (recommended) | The **weights** hold the *index and the know-how*: which blocks exist, what each is for, how blocks typically fit together, how to ask, plan and build. The **registry and graph** (O3 + O4) hold the *exact truth*: cards, interfaces, schemas, versions, licences, code. **Retrieval** (O2) supplies code and documentation on demand. The model is trained *with* the registry in the loop, so it learns to look things up, and to ignore pieces that do not help [22] | Combines the strengths: the model knows what to ask for, and the registry keeps it exact. New blocks can be used through the registry before any retraining (tested on held-out blocks). Fits the roadmap: knowledge in memory, skill in deltas | Most work to build. Two things to keep in sync (weights and registry). Needs a test that the model really uses the registry and does not answer from memory when the two disagree |

## 7.3 What the evidence says

- **For facts, retrieval usually beats fine-tuning.** When new knowledge is injected into a model, retrieval at use time gave better and more reliable answers than fine-tuning on the same text [ESTABLISHED] [24]. Fine-tuning on new facts also makes a model more prone to inventing facts [ESTABLISHED] [25].
- **For using a large codebase, retrieval plus iteration works.** Repository-level code completion improves when retrieval and generation alternate [ESTABLISHED] [21]. Coding agents that search and read a repository through tools are how frontier systems solve repository tasks such as SWE-bench [26].
- **Training a model to use retrieval helps.** Fine-tuning with retrieved documents in the prompt, including distractors, teaches a model to use the right ones and ignore the rest [ESTABLISHED] [22].
- **Not all knowledge can be outsourced.** A model that has never learned what a CRM is, how service desks and invoicing interact, or what "SLA" means cannot write useful search queries or judge what comes back. Some knowledge has to be in the weights for retrieval to work at all [PLAUSIBLE]. That is the argument for training at all, and for O8 rather than O2 or O3 alone.
- **Package and interface invention is a measured failure.** Code models recommend software packages that do not exist at measurable rates [ESTABLISHED] [27] (T-77, Fabricated Execution). A builder that invents an interface between two blocks produces an integration that cannot work. Exactness on interfaces is therefore a safety-relevant measure here, not only a quality measure.

## 7.4 The design choice for this study, and how it is tested

The study builds O8 in a form that fits the lab:
- **Registry:** a SQLite database of block cards, interfaces (from the parsed routes and schemas), entities and events, with the five tools listed under O3. It is a local process with no network service.
- **Graph:** the code graph from step P3, stored as tables in the same database, queried through `check_fit` and a `related(entity)` tool.
- **Retrieval:** a small open-weight embedding model running in the lab (Qwen3-Embedding-0.6B, about 0.6 billion parameters), plus keyword search. Hybrid search is known to handle the gap between business words and code words better than either method alone.
- **Weights:** the knowledge stage (formats F1, F2, F10) teaches the index; the skill stage (F3–F9) teaches the building, with tool calls to the registry in the examples.

Experiment E5 then compares four set-ups on the same tasks, including tasks on held-out blocks:
1. base model plus registry (no training);
2. trained model, weights only (O1);
3. trained model plus retrieval (O2);
4. trained model plus registry, graph and retrieval (O8).

If O1 matches O8 on exactness, the registry is not worth its cost at this catalogue size. If O3 on the untrained base matches the trained O8, the training is not worth its cost. Both are informative outcomes.

## 7.5 What the answer means for growth

The storage choice changes what "growth" means. Under O1, the model must grow its weights for every new block, and forgetting is a permanent cost of growth. Under O8, the catalogue grows in the registry, and the weights need to grow only when a new *kind* of knowledge or skill is needed (a new functional area, a new integration pattern, a new stack). That makes continuous training much cheaper and much safer. Most new customer builds would add registry entries and examples, and only occasionally a delta. Experiment E11 measures how often a delta is really needed.
