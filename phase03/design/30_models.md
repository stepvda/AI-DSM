# 4 Choosing the base model

## 4.1 What the base model must have

| Requirement | Why | Weight |
|---|---|---|
| **Coding and agentic skill** | The builder writes glue code and works with tools; a model that cannot do that at all has nothing to build on | Must |
| **Tool use** | The registry (chapter 7) is used through tool calls | Must |
| **Long context** (at least 32,000 tokens usable) | A build involves several block cards, interfaces and code files at once | Must |
| **Permissive licence** (Apache 2.0 or MIT) | The trained model would become part of a commercial platform. Training, changing and serving derivatives must be allowed without revenue clauses or naming duties | Must for the product; preferred for research |
| **A released *base* checkpoint** | Continued training on the block library (the knowledge stage) works best on the pre-trained model before chat tuning. Without one, the instruction-tuned model is used and replay protects its chat skills | Strongly preferred |
| **Trainable with the available tools** | In the lab: Apple MLX (`mlx-lm`). Some new architectures cannot yet be trained efficiently there (4.4) | Must in the lab |
| **Open training data** | Exact replay with the original data, exact decontamination, and exact measurement of forgetting on the data the model was trained on | Preferred for science |
| **Same family as the production model** | A builder skill trained as an adapter for the model the platform already serves costs almost no extra memory to deploy | Preferred for the product |

## 4.2 The ideal base models, without hardware limits

The field moved fast in 2026. The table below lists the strongest open-weight models with permissive licences as of 6 November 2026, from their model cards. **All benchmark numbers are reported by the vendors themselves**, with different test harnesses, and are not comparable across rows. SWE-bench Verified in particular is no longer trusted by several labs because of contamination. Since mid-2026, model cards report SWE-bench Pro, Terminal-Bench and newer task sets instead.

| Model (release) | Total / active parameters | Context | Licence | Reported coding results | Base checkpoint |
|---|---|---|---|---|---|
| DeepSeek V4-Flash (Apr 2026) | 284B / 13B (mixture of experts) | 1M | MIT | SWE-bench Verified 79.0; SWE-bench Pro 52.6 | Yes |
| DeepSeek V4-Pro (Apr 2026, updated Aug) | 1.6T / 49B | 1M | MIT | SWE-bench Verified 80.6; SWE-bench Pro 55.4 | Yes |
| GLM-5.2 (Jun 2026) | 753B | 1M | MIT | SWE-bench Pro 62.1; Terminal-Bench 2.1 81.0 | not stated |
| GLM-5.3-Flash (Aug 2026) | 320B / 18B | not stated | MIT | Terminal-Bench 2.1 84.3 | not stated |
| Qwen3.5-397B-A17B (Feb 2026) | 397B / 17B | 262K (to 1M) | Apache 2.0 | SWE-bench Verified 76.4 | Yes (Qwen3.5 base models) |
| Inkling-Small (Thinking Machines, Jul 2026) | 276B / 12B | not stated | Apache 2.0 | SWE-bench Pro 55.9 | not stated |
| **Qwen3.8-27B** (Aug 2026) | 27B dense, hybrid attention | 262K (to 1M) | Apache 2.0 | SWE-bench Pro 61.7; Terminal-Bench 2.1 73.0 | No |
| **Qwen3.6-35B-A3B** (Apr 2026), *the production model* | 35B / 3B | 262K (to about 1M) | Apache 2.0 | SWE-bench Verified 73.4; SWE-bench Pro 49.5 | No (closest: Qwen3.5-35B-A3B-Base) |
| Devstral Small 2 (Dec 2025) | 24B dense | 256K | Apache 2.0 | SWE-bench Verified 68.0 | not stated |
| OLMo 3.1 32B / OLMo 3 7B (Dec 2025) | 32B, 7B dense | not stated on the card | Apache 2.0; data documented, post-training data released | HumanEval+ 86.7 (32B) | Yes |

Strong models with *custom* licences (Kimi K3, GLM-5.3, MiniMax M3.1, Qwen3.8-Flash-Next, Meta's Muse Spark Open, Mistral Large 4) are left out of the recommendation. Several of them carry revenue thresholds, naming duties or service restrictions. A commercial platform should not build its core on them without legal review.

**What is ideal depends on the purpose.** There are three good answers:
1. **The most capable builder (OV Mail Phase 3).** A large mixture-of-experts coder with a permissive licence *and* a released base checkpoint. **DeepSeek V4-Flash** fits best:
   - MIT licence;
   - base checkpoint released;
   - 13B active parameters, so inference is affordable;
   - a 1-million-token context that can hold several blocks at once;
   - frontier-level agentic coding.

   Qwen3.5-397B-A17B is the alternative from the production model's family. Training either needs rented GPUs (for example eight 80 GB accelerators for adapter training), not the Mac Studio.
2. **The best fit for the platform as it runs today.** The **production family itself**: Qwen3.6-35B-A3B, or Qwen3.8-27B, which the gateway already offers as an alternative. A builder skill trained as an adapter on the model the gateway already serves adds well under 1 GB at serving time, instead of a second model. Today that adapter has to be trained on CUDA hardware (4.4).
3. **The best subject for the science.** **OLMo 3**: a strong family whose training data is documented and partly released, so forgetting can be measured on the model's own data and replay can use it.

## 4.3 The lab: what the Mac Studio can spare

The Mac Studio (Apple M5 Max, 64 GB unified memory) runs TI One Voice permanently. Its memory, from the OV Mail and AI-DSM documents and the model files:

| Use | Memory |
|---|---|
| macOS and applications | 4–8 GB |
| Production model: Qwen3.6-35B-A3B, OptiQ 4-bit (`mlx-community/Qwen3.6-35B-A3B-OptiQ-4bit`) | about 20 GB of weights (23 GB on disk) plus its cache, about 20 KB per token (0.7 GB at 32,000 tokens) |
| The TI One Voice platform (APIs, PostgreSQL, search, proxy) and OV Mail | about 9 GB typical; 10–15 GB more at peaks |
| **Left for the experiment** | **16 GB by default; 28 GB at most** (AIDSM-SYC1 rule, enforced by MLX's memory limit and the guard) |

Two more facts shape the choice:
- **Production latency.** The guard protects TI One Voice's *memory*, not its *speed*. Training shares the graphics processor with the production model, so users of the platform may see slower replies while a job runs. The production model decodes at about 36–41 tokens per second when shared. The study may not touch TI One Voice's ports or files (section 15.1), so it cannot measure that slowdown itself. Stephane decides at G0, from the gateway's own usage page, whether training is restricted to quiet hours (the guard's `quiet_hours` setting).
- **No second copy of the production model.** Training an adapter needs the model loaded *in the training process*: 20 GB more, plus training memory. That is over the 28 GB ceiling, so the production model cannot be trained on the Mac Studio while it is serving.

## 4.4 What can be trained in that budget

`mlx-lm` supports LoRA [12], DoRA [14] and full fine-tuning. It uses QLoRA automatically when the model is quantised, and it trains LoRA on mixture-of-experts layers (with backward-pass fixes from August and September 2026; version 0.32 or later is required). One limit decides a lot:

::: callout The hybrid-attention blocker (checked 6 November 2026)
The Qwen3.5, Qwen3.6 and Qwen3.8 families use *Gated DeltaNet* layers (a fast form of linear attention) alongside normal attention. In training mode, `mlx-lm` computes these layers with a slow per-token loop, because its fast kernel has no backward pass. GitHub issue ml-explore/mlx-lm #1956 (open) measured 0.073 training steps per second for a 4B model with 12 such layers on an M4 Pro, at 14.8 GB peak. A pull request with a faster chunk-wise method (#1870) is open but not merged; it cuts memory per layer at 4,096 tokens from 108 GB to 4.7 GB in its own measurements. Until it lands, **the production model's family cannot practically be trained in the lab**, and a 27B model of that family is far out of reach.
:::

The models that do fit, with standard attention, from vendor and Apple measurements and our estimates (E0 measures them on this machine):

| Model (licence) | 4-bit weights | Estimated peak in QLoRA training (batch 1, 2,000–4,000 tokens, gradient checkpointing) | Fits 16 GB? | Notes |
|---|---|---|---|---|
| OLMo 2 1B Instruct (Apache 2.0) | about 1 GB (full fine-tune in bf16: about 12–16 GB) | — | Yes, even for full fine-tuning | On disk since SYC1; known BTB baseline; open data |
| OLMo 3 7B Instruct (Apache 2.0) | about 4–5 GB | 8–12 GB | Yes | Documented data; post-training data released |
| **Qwen3-8B** (Apache 2.0) | 5.6 GB (measured by Apple on M5) | 8–12 GB | Yes | Standard attention; good tool use; the production model's vendor and tokenizer family |
| Granite 4.2 8B (Apache 2.0) | about 5 GB | 8–12 GB | Yes | Alternative |
| Gemma 4 12B (Apache 2.0, per its card) | 6.7 GB | 10–15 GB | Yes | Strong reported coding for its size |
| gpt-oss-20b (Apache 2.0) | 12.1 GB (MXFP4) | 15–20 GB | Borderline | Mixture of experts; trainable since the September 2026 fix |
| Devstral Small 2 24B (Apache 2.0) | 15.1 GB | 19–26 GB | No; within 28 GB | The strongest agentic coder that fits at all |
| Qwen3-Coder-30B-A3B (Apache 2.0) | 17.2 GB | 21–28 GB | No; at the ceiling | Older; superseded by hybrid models |

**Measured in E0 (gate G0, 13 November 2026; section 11.2).** Peak memory in training at 2,048 tokens: Qwen3-8B 8.9–12.1 GB, OLMo 3 7B 8.6–11.2 GB, Gemma 4 12B 14.7–18.2 GB, with A2 and A3 at 16.1–16.3 GB, so Gemma 4 does *not* fit 16 GB in those arms; M0 5.6–13.0 GB.

**Block expansion (arm A4) costs more than LoRA**, because the new layers are trained in full. For an 8B model, one new layer has about 190 million parameters. Training it with AdamW needs about 2.3 GB for weights, gradients and optimiser state. Four new layers (+9% parameters) therefore need about 9 GB on top of the 4-bit base and the activations: about 18–20 GB in total. That is above the 16 GB default but within the 28 GB ceiling, so A4 runs as a "large job" under the guard's existing rules. Six layers (+14%) would need about 24 GB. E0 measures this; if four layers do not fit, A4 uses two.

## 4.5 Recommendation

| Role | Model | Why |
|---|---|---|
| **M0 Pilot** | **OLMo 2 1B Instruct** | Already on disk with known fingerprints and BTB baselines from SYC1 and SYC2. The only model on which all five arms, including the full fine-tune, fit. Fast enough to shake down every part of the pipeline and to tune learning rates. Its building skill will be weak; its job is to show the *pattern* of learning and forgetting per arm |
| **M1 Primary** | **Qwen3-8B** (alternative: Gemma 4 12B) | Standard attention, so it trains well in MLX. Good tool use and coding for its size. Comfortably inside 16 GB. The same vendor and tokenizer family as the production model, so lessons and data formats carry over |
| **M2 Second** | **OLMo 3 7B Instruct** | A second family, so that results are not one model's quirks. Documented training data and released post-training data, for exact replay and precise forgetting measurements. Continuity with OLMo 2 in SYC1 and SYC2 |
| **Stretch** (only if E0 shows it fits under 28 GB) | Devstral Small 2 24B, arms A2 and A3 only | The strongest coder the lab can train; shows whether a stronger start changes the picture |
| **Production family** | Qwen3.6-35B-A3B or Qwen3.8-27B as an adapter | E12, on rented CUDA hardware. In the lab only once the chunk-wise training of `mlx-lm` is merged, starting with a small hybrid model (Qwen3.5-4B) as a proxy |

**The rule that fixes M1.** Qwen3-8B and Gemma 4 12B both run the E2 baselines. M1 is the one with the higher SB composite *with the registry* at T0, provided it fits 16 GB in E0. The choice is written down at G2, before any training. This keeps the choice of subject from being made after seeing training results.
