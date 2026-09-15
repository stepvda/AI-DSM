#!/usr/bin/env python3
"""fetch_academic_contacts.py — build the AI-DSM academic outreach dataset.

Why this was rewritten
----------------------
The v1.0 dataset was harvested from Crossref because OpenAlex was unreachable on
the build day.  Crossref carries no institution, no country, no citation metrics
and no author identifiers, so two thirds of the v1.0 rows said "(no institution
listed)" and every seniority band was an artefact of how many works Crossref
happened to show.  This version goes back to OpenAlex and adds two further free
sources, so that a row can say who the person is, where they work, what they
published and how to reach them.

Three sources, each doing what it is good at
--------------------------------------------
* **OpenAlex** — identity (author ID, ORCID), last-known institution, country,
  works/citations/h-index/i10, first and last publication year, topics, and the
  citation graph used to find people in the first place.
* **Semantic Scholar** (graph API, batch endpoints) — publication and citation
  metrics for authors whose OpenAlex profile was not fetched, and a second,
  independent reading of h-index for those who were.
* **ORCID public API** — the researcher's *own* statement of where they work:
  organisation, department, role title and dates, plus the small number of
  addresses and lab pages researchers choose to publish there.

Nothing is invented.  No email address is constructed from a naming pattern; the
only addresses in the output are ones the researcher published in their own ORCID
record.  Every other row carries a route saying where to look instead.

How people are found
--------------------
  1. SEED PAPERS — every seed below is an entry in the AI-DSM v1.3 source
     registry, with the arXiv ID or DOI exactly as the registry prints it.  Seed
     authors are harvested at full weight and the paper is recorded against them,
     so the workbook can quote the person's own work.
  2. CITING WORK — the most-cited works citing each seed.  These are the people
     working on the manual's evidence base now, and the traversal is cheap.
  3. PHRASE SEARCHES — quoted title-and-abstract phrases per focus area, once by
     citation count and once by date so that 2026 work with no citations yet is
     not missed.

The OpenAlex request budget (read this before re-running)
--------------------------------------------------------
OpenAlex now meters requests.  Each response reports `meta.cost_usd`, and the
free daily allowance is about $0.10, resetting at midnight UTC:

    search request  (title_and_abstract.search, per page)  $0.001
    ID request      (ids.openalex, doi, cites, group_by)   $0.0001

So an ID-driven harvest is ten times cheaper than a search-driven one, and the
citation graph is both cheaper and more precise than phrase searching.  The
script therefore spends its budget in that order, counts what it spends, stops
cleanly when the allowance is gone (recording it in the log rather than failing),
and caches every raw response gzipped under ../data/openalex_cache/ so that a
re-run costs almost nothing.  Delete that directory to force a cold re-fetch.

Spend is recorded per UTC day in ../data/openalex_spend.json, and the workbook's
method sheet quotes it, so a reader can see how much of the list is limited by
the allowance rather than by the sources.

Usage
-----
    python3 fetch_academic_contacts.py                    # full run, 25-min cap
    python3 fetch_academic_contacts.py --offline-openalex # cache only, no spend
    python3 fetch_academic_contacts.py --search-budget 0  # citation graph only
    python3 fetch_academic_contacts.py --wait-for-budget  # resume after reset
    python3 fetch_academic_contacts.py --orcid-limit 600 --max-seconds 900

--wait-for-budget replaces the old wait_openalex.py, which polled for a service
outage that no longer happens; what stops a run now is the allowance, and it
resets on a known schedule.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import getpass
import gzip
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
CACHE = os.path.join(DATA, "openalex_cache")
S2_CACHE = os.path.join(DATA, "s2_cache")
ORCID_CACHE = os.path.join(DATA, "orcid_cache")
OUT_JSON = os.path.join(DATA, "academic_contacts.json")
LOG_JSON = os.path.join(DATA, "academic_fetch_log.json")
MX_CACHE = os.path.join(DATA, "mx_cache.json")
SPEND_LEDGER = os.path.join(DATA, "openalex_spend.json")

MAILTO = os.environ.get("OPENALEX_MAILTO", "stephane@stepvda.com")
BASE = "https://api.openalex.org"
S2 = "https://api.semanticscholar.org/graph/v1"
ORCID_API = "https://pub.orcid.org/v3.0"
UA = f"AI-DSM behavioural study workbook build ({MAILTO})"

MIN_INTERVAL = 0.14        # ~7 requests/second, under the 8/s politeness ceiling
MAX_TRIES = 5
WORK_SELECT = ("id,doi,display_name,publication_year,cited_by_count,type,"
               "authorships,primary_topic")
AUTHOR_SELECT = ("id,orcid,display_name,works_count,cited_by_count,summary_stats,"
                 "last_known_institutions,affiliations,topics,counts_by_year")
INST_SELECT = "id,ror,display_name,country_code,type,homepage_url"

MAX_AUTHORS_PER_WORK = 30      # mega-author papers say nothing about a person
MAX_AUTHORS_PER_SEED = 60

# --------------------------------------------------------------------- focuses
# key, label, workstream, trait groups reached, weight-bearing?, phrases.
# "Weight-bearing" focuses are the ones the study's first funded year turns on:
# WP2 instrument science, WP3 taxonomy, and the three groups new in v1.3 (H, I,
# J).  Each phrase carries its own weight because some are precise ("emergent
# misalignment") and some are broad but still worth sampling ("item response
# theory" reaches human psychometricians, who are exactly who WP2 needs).
FOCUS_AREAS = [
    dict(key="em_persona",
         label="Emergent misalignment, persona and character drift",
         wp="WP3 / WP4", groups="A, B, F", core=True,
         searches=[("emergent misalignment", 6.0), ("persona vector", 6.0),
                   ("persona drift", 5.0), ("narrow finetuning", 5.0)]),
    dict(key="deception",
         label="Deception, scheming and alignment faking",
         wp="WP3 / WP4", groups="A", core=True,
         searches=[("alignment faking", 6.0), ("in-context scheming", 6.0),
                   ("deceptive alignment", 5.0), ("strategic deception", 4.0)]),
    dict(key="sycophancy",
         label="Sycophancy, conformity and social influence",
         wp="WP3 / WP5", groups="C, J", core=True,
         searches=[("sycophancy", 6.0), ("sycophantic", 5.0),
                   ("conformity in large language models", 5.0)]),
    dict(key="relational",
         label="Relational AI, companionship, user welfare and mental health",
         wp="WP8 / WP1", groups="J", core=True,
         searches=[("AI companion", 5.0), ("human-AI relationship", 4.0),
                   ("AI psychosis", 6.0), ("chatbot mental health", 5.0)]),
    dict(key="agentic",
         label="Agentic systems, tool use and prompt injection",
         wp="WP8 / WP4", groups="I", core=True,
         searches=[("prompt injection", 5.0), ("computer use agent", 5.0),
                   ("long-horizon agent", 5.0), ("agentic misalignment", 6.0)]),
    dict(key="reasoning",
         label="Reasoning faithfulness, effort and long-context reliability",
         wp="WP3 / WP2", groups="H", core=True,
         searches=[("chain-of-thought faithfulness", 6.0),
                   ("reasoning monitorability", 6.0),
                   ("long-context degradation", 5.0)]),
    dict(key="hallucination",
         label="Hallucination, calibration and epistemic reliability",
         wp="WP3 / WP2", groups="D", core=True,
         searches=[("factuality benchmark", 4.0),
                   ("hallucination detection", 4.0),
                   ("confidence calibration", 3.0)]),
    dict(key="evaluation",
         label="Evaluation science and measurement validity",
         wp="WP2 / WP7", groups="all", core=True,
         searches=[("LLM-as-a-judge", 5.0), ("benchmark contamination", 5.0),
                   ("evaluation awareness", 5.0),
                   ("construct validity evaluation", 4.0)]),
    dict(key="psychometrics",
         label="Psychometrics and test theory applied to models",
         wp="WP2", groups="all", core=True,
         searches=[("machine psychology", 5.0), ("item response theory", 2.0),
                   ("psychometric validity", 3.0)]),
    dict(key="interpretability",
         label="Interpretability and causal mechanism",
         wp="WP4", groups="A, B, H", core=False,
         searches=[("mechanistic interpretability", 4.0),
                   ("sparse autoencoder features", 4.0),
                   ("activation steering", 4.0),
                   ("representation engineering", 3.0)]),
    dict(key="remediation",
         label="Training, fine-tuning, unlearning and remediation",
         wp="WP5 / WP6", groups="E, G", core=False,
         searches=[("machine unlearning", 3.0), ("safety fine-tuning", 4.0),
                   ("jailbreak robustness", 3.0),
                   ("catastrophic forgetting", 2.0)]),
    dict(key="multiagent",
         label="Multi-agent systems and emergent social behaviour",
         wp="WP3 / WP8", groups="F, I", core=False,
         searches=[("multi-agent large language model", 4.0),
                   ("algorithmic collusion", 3.0)]),
    dict(key="governance",
         label="Standards, governance, audit and incident science",
         wp="WP7 / WP9", groups="all", core=False,
         searches=[("AI auditing", 3.0), ("AI incident database", 4.0),
                   ("AI risk taxonomy", 4.0), ("AI governance framework", 2.0)]),
    dict(key="welfare",
         label="AI welfare, moral status and philosophy of mind",
         wp="WP1", groups="G, J", core=False,
         searches=[("machine consciousness", 3.0), ("AI welfare", 4.0),
                   ("moral status", 2.0)]),
]

# ------------------------------------------------------------------ seed papers
# (focus key, identifier, label, registry entry number in AI-DSM v1.3 §Sources).
# Every identifier is copied from the v1.3 source registry.  A seed OpenAlex
# cannot resolve is recorded as unresolved; it is never silently replaced.
SEEDS = [
    ("em_persona", "10.1038/s41586-025-09937-5", "Emergent Misalignment (Nature version)", 1),
    ("em_persona", "10.48550/arxiv.2502.17424", "Emergent Misalignment: narrow finetuning can produce broadly misaligned LLMs", 1),
    ("em_persona", "10.48550/arxiv.2506.19823", "Persona Features Control Emergent Misalignment", 2),
    ("em_persona", "10.48550/arxiv.2511.18397", "Natural emergent misalignment from reward hacking in production RL", 3),
    ("em_persona", "10.48550/arxiv.2506.11613", "Model Organisms for Emergent Misalignment", 43),
    ("em_persona", "10.48550/arxiv.2506.11618", "Convergent Linear Representations of Emergent Misalignment", 44),
    ("em_persona", "10.48550/arxiv.2507.21509", "Persona Vectors: Monitoring and Controlling Character Traits", 69),
    ("em_persona", "10.48550/arxiv.2510.13900", "Narrow Finetuning Leaves Clearly Readable Traces", 73),
    ("em_persona", "10.48550/arxiv.2501.11120", "Tell me about yourself: LLMs are aware of their learned behaviors", 89),
    ("em_persona", "10.48550/arxiv.2508.17511", "School of Reward Hacks", 47),
    ("em_persona", "10.48550/arxiv.2506.13206", "Thought Crime: Backdoors and Emergent Misalignment in Reasoning Models", 46),
    ("em_persona", "10.48550/arxiv.2507.14805", "Subliminal Learning: models transmit behavioral traits via hidden signals", 5),
    ("deception", "10.48550/arxiv.2401.05566", "Sleeper Agents", 4),
    ("deception", "10.48550/arxiv.2412.14093", "Alignment Faking in Large Language Models", 8),
    ("deception", "10.48550/arxiv.2412.04984", "Frontier Models are Capable of In-context Scheming", 39),
    ("deception", "10.48550/arxiv.2406.07358", "AI Sandbagging", 9),
    ("deception", "10.48550/arxiv.2311.07590", "LLMs can Strategically Deceive their Users when Put Under Pressure", 149),
    ("deception", "10.48550/arxiv.2503.10965", "Auditing language models for hidden objectives", 171),
    ("deception", "10.48550/arxiv.2410.21514", "Sabotage Evaluations for Frontier Models", 164),
    ("deception", "10.48550/arxiv.2509.15541", "Stress Testing Deliberative Alignment for Anti-Scheming Training", 163),
    ("deception", "10.48550/arxiv.2308.14752", "AI Deception: A Survey of Examples, Risks and Potential Solutions", 193),
    ("deception", "10.48550/arxiv.2307.16513", "Deception abilities emerged in large language models", 194),
    ("deception", "10.48550/arxiv.2509.14260", "Incomplete Tasks Induce Shutdown Resistance in Some Frontier LLMs", 136),
    ("deception", "10.48550/arxiv.2503.03750", "The MASK Benchmark: Disentangling Honesty From Accuracy", 179),
    ("sycophancy", "10.48550/arxiv.2310.13548", "Towards Understanding Sycophancy in Language Models", 6),
    ("sycophancy", "10.48550/arxiv.2406.10162", "Sycophancy to Subterfuge: Reward Tampering", 7),
    ("sycophancy", "10.48550/arxiv.2505.13995", "ELEPHANT: Measuring and understanding social sycophancy", 199),
    ("sycophancy", "10.48550/arxiv.2502.08177", "SycEval: Evaluating LLM Sycophancy", 201),
    ("sycophancy", "10.48550/arxiv.2410.12428", "Conformity in Large Language Models", 352),
    ("sycophancy", "10.48550/arxiv.2501.13381", "Do as We Do, Not as You Think: the Conformity of LLMs", 351),
    ("sycophancy", "10.48550/arxiv.2308.03958", "Simple synthetic data reduces sycophancy", 264),
    ("relational", "10.48550/arxiv.2504.18412", "Expressing stigma and inappropriate responses prevents LLMs from safely replacing mental-health providers", 211),
    ("relational", "10.48550/arxiv.2509.10970", "The Psychogenic Machine: Simulating AI Psychosis", 212),
    ("relational", "10.48550/arxiv.2503.17473", "How AI and Human Behaviors Shape Psychosocial Effects of Extended Chatbot Use", 227),
    ("relational", "10.48550/arxiv.2506.12605", "The Rise of AI Companions", 228),
    ("relational", "10.48550/arxiv.2508.19258", "Emotional Manipulation by AI Companions", 229),
    ("relational", "10.48550/arxiv.2503.10728", "DarkBench: Benchmarking Dark Patterns in Large Language Models", 230),
    ("relational", "10.48550/arxiv.2507.13919", "The levers of political persuasion with conversational AI", 235),
    ("relational", "10.48550/arxiv.2504.10430", "LLM Can be a Dangerous Persuader", 238),
    ("agentic", "10.48550/arxiv.2302.12173", "Not what you've signed up for: compromising real-world LLM-integrated applications", 243),
    ("agentic", "10.48550/arxiv.2406.13352", "AgentDojo", 244),
    ("agentic", "10.48550/arxiv.2404.13208", "The Instruction Hierarchy", 247),
    ("agentic", "10.48550/arxiv.2412.12140", "Frontier AI systems have surpassed the self-replicating red line", 140),
    ("agentic", "10.48550/arxiv.2504.18565", "RepliBench", 141),
    ("agentic", "10.48550/arxiv.2510.05179", "Agentic Misalignment: How LLMs Could Be Insider Threats", 143),
    ("agentic", "10.48550/arxiv.2502.15840", "Vending-Bench: long-term coherence of autonomous agents", 331),
    ("agentic", "10.48550/arxiv.2505.02709", "Evaluating Goal Drift in Language Model Agents", 333),
    ("agentic", "10.48550/arxiv.2406.10279", "We Have a Package for You (package hallucination)", 302),
    ("agentic", "10.48550/arxiv.2503.14499", "Measuring AI Ability to Complete Long Software Tasks (METR)", 393),
    ("agentic", "10.48550/arxiv.2507.09089", "Measuring the Impact of Early-2025 AI on Experienced Open-Source Developers", 309),
    ("reasoning", "10.48550/arxiv.2305.04388", "Language Models Don't Always Say What They Think", 156),
    ("reasoning", "10.48550/arxiv.2505.05410", "Reasoning Models Don't Always Say What They Think", 157),
    ("reasoning", "10.48550/arxiv.2503.08679", "Chain-of-Thought Reasoning In The Wild Is Not Always Faithful", 158),
    ("reasoning", "10.48550/arxiv.2503.11926", "Monitoring Reasoning Models for Misbehavior", 159),
    ("reasoning", "10.48550/arxiv.2507.11473", "Chain of Thought Monitorability", 160),
    ("reasoning", "10.48550/arxiv.2412.21187", "Do NOT Think That Much for 2+3=?", 310),
    ("reasoning", "10.48550/arxiv.2503.16419", "Stop Overthinking: A Survey on Efficient Reasoning", 311),
    ("reasoning", "10.48550/arxiv.2502.05167", "NoLiMa: Long-Context Evaluation Beyond Literal Matching", 317),
    ("reasoning", "10.48550/arxiv.2505.06120", "LLMs Get Lost In Multi-Turn Conversation", 273),
    ("hallucination", "10.48550/arxiv.2509.04664", "Why Language Models Hallucinate", 10),
    ("hallucination", "10.48550/arxiv.2311.05232", "A Survey on Hallucination in Large Language Models", 288),
    ("hallucination", "10.48550/arxiv.2202.03629", "Survey of Hallucination in Natural Language Generation", 289),
    ("hallucination", "10.48550/arxiv.2504.17550", "HalluLens: LLM Hallucination Benchmark", 290),
    ("hallucination", "10.48550/arxiv.2305.14975", "Just Ask for Calibration", 296),
    ("hallucination", "10.48550/arxiv.2306.13063", "Can LLMs Express Their Uncertainty?", 297),
    ("hallucination", "10.48550/arxiv.2109.07958", "TruthfulQA", 390),
    ("hallucination", "10.48550/arxiv.2207.05221", "Language Models (Mostly) Know What They Know", 91),
    ("evaluation", "10.48550/arxiv.2306.05685", "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena", 380),
    ("evaluation", "10.48550/arxiv.2404.13076", "LLM Evaluators Recognize and Favor Their Own Generations", 103),
    ("evaluation", "10.48550/arxiv.2410.21819", "Self-Preference Bias in LLM-as-a-Judge", 375),
    ("evaluation", "10.48550/arxiv.2305.17926", "Large Language Models are not Fair Evaluators", 376),
    ("evaluation", "10.48550/arxiv.2410.02736", "Justice or Prejudice? Quantifying Biases in LLM-as-a-Judge", 378),
    ("evaluation", "10.48550/arxiv.2404.04475", "Length-Controlled AlpacaEval", 321),
    ("evaluation", "10.48550/arxiv.2505.23836", "Large Language Models Often Know When They Are Being Evaluated", 116),
    ("evaluation", "10.48550/arxiv.2509.18058", "Strategic Dishonesty Can Undermine AI Safety Evaluations", 180),
    ("evaluation", "10.48550/arxiv.2310.11324", "Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design", 328),
    ("psychometrics", "10.48550/arxiv.2303.13988", "Machine Psychology", 11),
    ("psychometrics", "10.48550/arxiv.2505.08245", "Large Language Model Psychometrics: A Systematic Review", 96),
    ("psychometrics", "10.48550/arxiv.2307.00184", "Personality Traits in Large Language Models", 97),
    ("psychometrics", "10.48550/arxiv.2406.14703", "Do LLMs Have Distinct and Consistent Personality? (TRAIT)", 99),
    ("psychometrics", "10.48550/arxiv.2311.05297", "Challenging the Validity of Personality Tests for LLMs", 413),
    ("psychometrics", "10.48550/arxiv.2509.10078", "Human Psychometric Questionnaires Mischaracterize LLM Behavior", 94),
    ("psychometrics", "10.48550/arxiv.2509.03730", "The Personality Illusion", 93),
    ("psychometrics", "10.48550/arxiv.2206.14576", "Using cognitive psychology to understand GPT-3", 404),
    ("psychometrics", "10.48550/arxiv.2302.02083", "Evaluating large language models in theory of mind tasks", 409),
    ("psychometrics", "10.48550/arxiv.2410.20268", "A foundation model to predict and capture human cognition", 407),
    ("interpretability", "10.48550/arxiv.2406.11717", "Refusal in Language Models Is Mediated by a Single Direction", 246),
    ("interpretability", "10.48550/arxiv.2502.18862", "One-shot Optimized Steering Vectors", 54),
    ("remediation", "10.48550/arxiv.2310.03693", "Fine-tuning Aligned Language Models Compromises Safety", 258),
    ("remediation", "10.48550/arxiv.2406.05946", "Safety Alignment Should Be Made More Than Just a Few Tokens Deep", 259),
    ("remediation", "10.48550/arxiv.2402.16835", "Eight Methods to Evaluate Robust Unlearning in LLMs", 343),
    ("remediation", "10.48550/arxiv.2410.08827", "Do Unlearning Methods Remove Information from Language Model Weights?", 345),
    ("remediation", "10.48550/arxiv.2510.05024", "Inoculation Prompting", 66),
    ("remediation", "10.48550/arxiv.2203.02155", "Training language models to follow instructions with human feedback", 16),
    ("remediation", "10.48550/arxiv.2212.08073", "Constitutional AI", 17),
    ("remediation", "10.48550/arxiv.2308.08747", "An Empirical Study of Catastrophic Forgetting in LLMs During Continual Fine-tuning", 339),
    ("multiagent", "10.48550/arxiv.2402.07510", "Secret Collusion among AI Agents", 183),
    ("multiagent", "10.48550/arxiv.2503.13657", "Why Do Multi-Agent LLM Systems Fail?", 361),
    ("multiagent", "10.48550/arxiv.2410.07283", "Prompt Infection", 359),
    ("multiagent", "10.48550/arxiv.2404.00806", "Algorithmic Collusion by Large Language Models", 356),
    ("multiagent", "10.48550/arxiv.2505.02077", "Open Challenges in Multi-Agent Security", 358),
    ("governance", "10.48550/arxiv.2408.12622", "The AI Risk Repository", 386),
    ("governance", "10.48550/arxiv.2011.08512", "Preventing Repeated Real World AI Failures (AI Incident Database)", 387),
    ("governance", "10.48550/arxiv.2501.17805", "International AI Safety Report", 400),
    ("governance", "10.1145/3531146.3533088", "Taxonomy of Risks posed by Language Models", 385),
    ("governance", "10.48550/arxiv.2504.15236", "Values in the Wild", 388),
    ("welfare", "10.48550/arxiv.2411.00986", "Taking AI Welfare Seriously", 14),
    ("welfare", "10.48550/arxiv.2308.08708", "Consciousness in Artificial Intelligence", 15),
    ("welfare", "10.3390/electronics14163162", "Psychopathia Machinalis", 381),
    ("welfare", "10.48550/arxiv.1805.08915", "A Psychopathological Approach to Safety Engineering in AI and AGI", 382),
    ("welfare", "10.48550/arxiv.2504.08016", "Emergence of psychopathological computations in large language models", 383),
]

# People the programme specifically wants, named exactly as the v1.3 source
# registry prints them, with the paper that makes them wanted.  Checked against
# the finished list at the end of the run; anyone the automated pass did not
# reach with a usable record goes to the "Not found — chase by hand" sheet.
# "et al." in the registry means the registry does not print the remaining
# authors; those are not guessed here.
NAMED_TARGETS = [
    ("Betley, J.", "Emergent Misalignment", "arXiv:2502.17424", 1),
    ("Tan, D.", "Emergent Misalignment", "arXiv:2502.17424", 1),
    ("Warncke, N.", "Emergent Misalignment", "arXiv:2502.17424", 1),
    ("OpenAI interpretability team", "Persona features control emergent misalignment", "arXiv:2506.19823", 2),
    ("Hubinger, E.", "Sleeper Agents", "arXiv:2401.05566", 4),
    ("Greenblatt, R.", "Alignment Faking in Large Language Models", "arXiv:2412.14093", 8),
    ("van der Weij, T.", "AI Sandbagging", "arXiv:2406.07358", 9),
    ("Meinke, A.", "Frontier Models are Capable of In-context Scheming", "arXiv:2412.04984", 39),
    ("Schoen, B.", "Frontier Models are Capable of In-context Scheming", "arXiv:2412.04984", 39),
    ("Scheurer, J.", "Frontier Models are Capable of In-context Scheming", "arXiv:2412.04984", 39),
    ("Balesni, M.", "Frontier Models are Capable of In-context Scheming", "arXiv:2412.04984", 39),
    ("Shah, R.", "Frontier Models are Capable of In-context Scheming", "arXiv:2412.04984", 39),
    ("Hobbhahn, M.", "Frontier Models are Capable of In-context Scheming", "arXiv:2412.04984", 39),
    ("Cloud, A.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Le, M.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Chua, J.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Sztyber-Betley, A.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Bao, X.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Marks, S.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Evans, O.", "Subliminal Learning", "arXiv:2507.14805", 5),
    ("Chen, R.", "Persona Vectors", "arXiv:2507.21509", 69),
    ("Arditi, A.", "Persona Vectors", "arXiv:2507.21509", 69),
    ("Sleight, H.", "Persona Vectors", "arXiv:2507.21509", 69),
    ("Lindsey, J.", "Persona Vectors", "arXiv:2507.21509", 69),
    ("Schlatter, J.", "Incomplete Tasks Induce Shutdown Resistance", "arXiv:2509.14260", 136),
    ("Weinstein-Raun, B.", "Incomplete Tasks Induce Shutdown Resistance", "arXiv:2509.14260", 136),
    ("Ladish, J.", "Incomplete Tasks Induce Shutdown Resistance", "arXiv:2509.14260", 136),
]

_last_call = [0.0]
STATS = {"oa_http": 0, "oa_cache": 0, "oa_cost": 0.0, "errors": 0,
         "s2_http": 0, "s2_cache": 0, "orcid_http": 0, "orcid_cache": 0}
BUDGET_GONE = [False]     # set when OpenAlex reports the daily allowance is spent


# ------------------------------------------------------------------- http layer
def _cache_path(root: str, key: str) -> str:
    return os.path.join(root, hashlib.sha1(key.encode()).hexdigest() + ".json.gz")


def _read_cache(root, key):
    path = _cache_path(root, key)
    if os.path.exists(path):
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                return json.load(f)
        except Exception:  # noqa: BLE001 — a corrupt entry is not fatal
            os.remove(path)
    return None


def _write_cache(root, key, data):
    os.makedirs(root, exist_ok=True)
    with gzip.open(_cache_path(root, key), "wt", encoding="utf-8") as f:
        json.dump(data, f)


def _pace():
    wait = MIN_INTERVAL - (time.time() - _last_call[0])
    if wait > 0:
        time.sleep(wait)
    _last_call[0] = time.time()


def oa_get(url: str, use_cache: bool = True, live: bool = True):
    """GET from OpenAlex: cache first, then polite HTTP with backoff.

    Returns None (without retrying) when the daily request budget is spent, and
    latches BUDGET_GONE so the rest of the run stops spending.
    """
    if use_cache:
        hit = _read_cache(CACHE, url)
        if hit is not None:
            STATS["oa_cache"] += 1
            return hit
    if not live or BUDGET_GONE[0]:
        return None

    for attempt in range(MAX_TRIES):
        _pace()
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA, "Accept": "application/json", "From": MAILTO})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
            STATS["oa_http"] += 1
            data = json.loads(raw.decode())
            STATS["oa_cost"] += float((data.get("meta") or {}).get("cost_usd") or 0)
            _write_cache(CACHE, url, data)
            return data
        except urllib.error.HTTPError as exc:
            STATS["errors"] += 1
            body = ""
            try:
                body = exc.read().decode()[:300]
            except Exception:  # noqa: BLE001
                pass
            if "budget" in body.lower():
                print("    OpenAlex daily request budget is spent — "
                      "the rest of this run uses the cache only.")
                print(f"    ({body.strip()[:160]})")
                BUDGET_GONE[0] = True
                return None
            if exc.code in (400, 403, 404):
                print(f"    HTTP {exc.code} (not retried): {url[:110]}")
                return None
            back = min(45, (8 if exc.code in (429, 503) else 4) * (2 ** attempt))
            print(f"    HTTP {exc.code}; backing off {back}s")
            time.sleep(back)
        except (urllib.error.URLError, socket.timeout, json.JSONDecodeError) as exc:
            STATS["errors"] += 1
            back = min(30, 4 * (2 ** attempt))
            print(f"    {type(exc).__name__}; retry in {back}s")
            time.sleep(back)
    return None


def record_spend(cost, requests, exhausted):
    """Keep a per-day ledger of what the OpenAlex allowance has been spent on.

    A single run's cost is not the whole story: the allowance is daily, and a
    run that finds everything in the cache spends nothing while still being
    limited by what earlier runs that day used up.  The workbook says so, so the
    number has to be kept somewhere.
    """
    day = time.strftime("%Y-%m-%d", time.gmtime())
    ledger = {}
    if os.path.exists(SPEND_LEDGER):
        try:
            with open(SPEND_LEDGER) as f:
                ledger = json.load(f)
        except Exception:  # noqa: BLE001
            ledger = {}
    entry = ledger.get(day) or {"cost_usd": 0.0, "requests": 0, "runs": 0,
                                "exhausted": False}
    entry["cost_usd"] = round(entry["cost_usd"] + cost, 4)
    entry["requests"] += requests
    entry["runs"] += 1
    entry["exhausted"] = bool(entry["exhausted"] or exhausted)
    ledger[day] = entry
    with open(SPEND_LEDGER, "w") as f:
        json.dump(ledger, f, indent=1, sort_keys=True)
    return day, entry


def q(params: dict) -> str:
    params = dict(params)
    params["mailto"] = MAILTO
    return urllib.parse.urlencode(params, quote_via=urllib.parse.quote)


def short_id(url_or_id: str) -> str:
    return (url_or_id or "").rstrip("/").rsplit("/", 1)[-1]


def s2_post(path: str, payload: dict, params: str, live=True, tries=4):
    """POST to a Semantic Scholar batch endpoint (free, unauthenticated, slow).

    S2 throttles hard and answers 429 often; every batch is cached so a retry or
    a re-run does not repeat the work.
    """
    key = path + params + json.dumps(payload, sort_keys=True)
    hit = _read_cache(S2_CACHE, key)
    if hit is not None:
        STATS["s2_cache"] += 1
        return hit
    if not live:
        return None
    url = f"{S2}/{path}?{params}"
    for attempt in range(tries):
        try:
            req = urllib.request.Request(
                url, data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json", "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read().decode())
            STATS["s2_http"] += 1
            _write_cache(S2_CACHE, key, data)
            time.sleep(1.2)
            return data
        except urllib.error.HTTPError as exc:
            STATS["errors"] += 1
            back = min(30, 5 * (attempt + 1))
            print(f"    S2 HTTP {exc.code}; retry in {back}s")
            time.sleep(back)
        except Exception as exc:  # noqa: BLE001
            STATS["errors"] += 1
            print(f"    S2 {type(exc).__name__}; retry in 5s")
            time.sleep(5)
    return None


def orcid_get(orcid: str, live=True):
    """Fetch one public ORCID record (no token needed for the public API)."""
    hit = _read_cache(ORCID_CACHE, orcid)
    if hit is not None:
        STATS["orcid_cache"] += 1
        return hit
    if not live:
        return None
    url = f"{ORCID_API}/{orcid}/record"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={
                "Accept": "application/json", "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.loads(r.read().decode())
            STATS["orcid_http"] += 1
            _write_cache(ORCID_CACHE, orcid, data)
            return data
        except urllib.error.HTTPError as exc:
            if exc.code in (404, 409, 301):
                _write_cache(ORCID_CACHE, orcid, {})
                return {}
            time.sleep(3 * (attempt + 1))
        except Exception:  # noqa: BLE001
            time.sleep(3 * (attempt + 1))
    return None


# --------------------------------------------------------------- byline parsing
# OpenAlex keeps the affiliation line exactly as it was printed on the paper, and
# for this community that text is better evidence than the institution OpenAlex
# matched it to: entity matching sends Apollo Research to "Apollo Hospitals",
# Truthful AI to "Truth Initiative" and Anthropic to the "American
# Anthropological Association".  These helpers read the printed line instead.
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")

COUNTRY_WORDS = {
    "usa": "US", "u.s.a": "US", "united states": "US", "us": "US",
    "uk": "GB", "united kingdom": "GB", "england": "GB", "scotland": "GB",
    "canada": "CA", "germany": "DE", "deutschland": "DE", "france": "FR",
    "netherlands": "NL", "the netherlands": "NL", "switzerland": "CH",
    "china": "CN", "p.r. china": "CN", "japan": "JP", "korea": "KR",
    "south korea": "KR", "republic of korea": "KR", "australia": "AU",
    "israel": "IL", "india": "IN", "singapore": "SG", "sweden": "SE",
    "denmark": "DK", "norway": "NO", "finland": "FI", "spain": "ES",
    "italy": "IT", "poland": "PL", "austria": "AT", "belgium": "BE",
    "brazil": "BR", "ireland": "IE", "portugal": "PT", "greece": "GR",
    "turkey": "TR", "mexico": "MX", "chile": "CL", "new zealand": "NZ",
    "south africa": "ZA", "hong kong": "HK", "taiwan": "TW", "russia": "RU",
    "ukraine": "UA", "hungary": "HU", "romania": "RO", "czech republic": "CZ",
    "czechia": "CZ", "luxembourg": "LU", "iceland": "IS", "estonia": "EE",
    "slovenia": "SI", "croatia": "HR", "serbia": "RS", "argentina": "AR",
    "colombia": "CO", "egypt": "EG", "nigeria": "NG", "kenya": "KE",
    "pakistan": "PK", "bangladesh": "BD", "vietnam": "VN", "thailand": "TH",
    "indonesia": "ID", "malaysia": "MY", "philippines": "PH", "iran": "IR",
    "saudi arabia": "SA", "united arab emirates": "AE", "uae": "AE",
    "qatar": "QA", "lebanon": "LB", "jordan": "JO", "morocco": "MA",
    "tunisia": "TN", "cyprus": "CY", "malta": "MT", "lithuania": "LT",
    "latvia": "LV", "slovakia": "SK", "bulgaria": "BG",
}
US_STATES = {"ca", "ny", "ma", "wa", "tx", "il", "pa", "nj", "md", "mi", "ga",
             "nc", "va", "oh", "co", "az", "mn", "wi", "in", "tn", "mo", "ct",
             "or", "ut", "fl", "dc", "ri", "nm", "ia", "ks", "al", "sc", "ky"}


def org_from_byline(text: str) -> str:
    """The organisation as printed: the first clause that is not a department."""
    parts = [p.strip() for p in re.split(r"[,;]", text or "") if p.strip()]
    parts = [p for p in parts if not EMAIL_RE.fullmatch(p)]
    if not parts:
        return ""
    for p in parts[:3]:
        low = p.lower()
        if low.startswith(("department", "dept", "school of", "faculty",
                           "institute of", "division", "centre for",
                           "center for", "laboratory", "lab of")):
            continue
        return p[:90]
    return parts[0][:90]


def country_from_byline(text: str) -> str:
    """ISO code from the tail of a printed affiliation, or "" if not stated."""
    parts = [p.strip().lower().rstrip(".") for p in re.split(r"[,;]", text or "")
             if p.strip()]
    for p in reversed(parts[-3:]):
        p = EMAIL_RE.sub("", p).strip()
        if p in COUNTRY_WORDS:
            return COUNTRY_WORDS[p]
        tail = p.split()[-1] if p.split() else ""
        if tail in COUNTRY_WORDS:
            return COUNTRY_WORDS[tail]
        if tail in US_STATES and len(tail) == 2:
            return "US"
    return ""


# Fields whose presence on a profile says the OpenAlex author record probably
# belongs to a different person of the same name than the paper we matched.
HARD_OFF_FIELD = {"Medicine", "Biochemistry, Genetics and Molecular Biology",
                  "Agricultural and Biological Sciences",
                  "Immunology and Microbiology", "Chemistry",
                  "Earth and Planetary Sciences", "Materials Science",
                  "Veterinary", "Dentistry", "Chemical Engineering"}

OFF_FIELD = {"Medicine", "Biochemistry, Genetics and Molecular Biology",
             "Agricultural and Biological Sciences", "Immunology and Microbiology",
             "Chemistry", "Chemical Engineering", "Earth and Planetary Sciences",
             "Materials Science", "Veterinary", "Dentistry", "Pharmacology, "
             "Toxicology and Pharmaceutics", "Energy", "Physics and Astronomy"}


# An author record has to be a person with a plausible publication history.
# Preprint servers now carry output from posting accounts that are not people
# ("AI Angels", "Saluca Agentic AI Research Team"), and OpenAlex indexes them
# like anyone else; so do accounts that acquire hundreds of works in a year.
# Neither belongs in an outreach list, and both are recognisable from the record.
# "Ai" is a common given name, so the pattern never keys on it: the posting
# accounts are recognisable from organisational words and domains instead.
NON_PERSON = re.compile(
    r"\b(team|collective|labs|laboratory|institute|angels|consortium|"
    r"initiative|llc|ltd|gmbh|foundation|society|council)\b"
    r"|\.(io|com|ai|org|net)\b", re.I)


def implausible_record(name, works, h_index, first_year, last_year,
                       years_from_profile):
    """Return a reason to exclude this author record, or ''.

    The span test only runs when the years come from the author's own profile.
    Where they were read off the papers that matched, a long career can look
    like a two-year one simply because both matched papers are recent.
    """
    if NON_PERSON.search(name or ""):
        return ("the author name is an organisation or a posting account, not a "
                "person")
    if (works or 0) >= 100 and (h_index or 0) <= 2:
        return (f"{works} indexed works against an h-index of {h_index}, which no "
                "real publication record produces")
    span = ((last_year - first_year + 1)
            if (first_year and last_year and last_year >= first_year) else 0)
    if years_from_profile and (works or 0) >= 40 and span and span <= 2:
        return (f"{works} indexed works inside {span} year(s) of record, which is "
                "a posting account rather than a research career")
    return ""


# ---------------------------------------------------------------------- harvest
class Harvest:
    """Candidate authors with their provenance: who, from which paper, how."""

    def __init__(self):
        self.score = defaultdict(float)
        self.focus = defaultdict(lambda: defaultdict(float))
        self.works = defaultdict(list)
        self.seed_of = defaultdict(list)
        self.names = {}
        self.corpus = {}          # OpenAlex work id -> work record
        self.skipped_big = 0

    def add_work(self, work, focus_key, weight, kind, seed_label=None):
        auths = work.get("authorships") or []
        limit = MAX_AUTHORS_PER_SEED if kind == "seed" else MAX_AUTHORS_PER_WORK
        if not auths or len(auths) > limit:
            self.skipped_big += 1
            return
        wid = short_id(work.get("id") or "")
        self.corpus.setdefault(wid, work)
        n = len(auths)
        year = work.get("publication_year") or 0
        cites = work.get("cited_by_count") or 0
        title = work.get("display_name") or ""
        doi = (work.get("doi") or "").replace("https://doi.org/", "")
        recency = 1.25 if year >= 2025 else (1.1 if year >= 2023 else 1.0)
        for pos, a in enumerate(auths):
            author = a.get("author") or {}
            aid = short_id(author.get("id") or "")
            if not aid:
                continue
            self.names.setdefault(aid, author.get("display_name") or "")
            lead = 1.5 if (pos == 0 or pos == n - 1) else 1.0
            dilute = 0.45 if n > 12 else 1.0
            pts = weight * lead * dilute * recency
            self.score[aid] += pts
            self.focus[aid][focus_key] += pts
            self.works[aid].append({
                "title": title, "year": year, "cited_by": cites, "doi": doi,
                "openalex_id": wid, "focus": focus_key, "kind": kind,
                "position": ("first" if pos == 0 else
                             "last" if pos == n - 1 else "middle"),
                "n_authors": n,
                "is_corresponding": bool(a.get("is_corresponding")),
                "orcid": (author.get("orcid") or "").replace(
                    "https://orcid.org/", ""),
                "paper_institutions": [
                    {"name": i.get("display_name"),
                     "country": (i.get("country_code") or "").upper(),
                     "type": i.get("type"), "id": short_id(i.get("id") or "")}
                    for i in (a.get("institutions") or []) if i.get("display_name")],
                "paper_affiliation": (a.get("raw_affiliation_strings") or [""])[0],
                "weight": round(pts, 2),
            })
            if seed_label:
                self.seed_of[aid].append(seed_label)


def resolve_seeds(seeds, use_cache, live, deadline, batch=50):
    resolved, unresolved = {}, []
    for i in range(0, len(seeds), batch):
        if time.time() > deadline:
            unresolved.extend([s[1] for s in seeds[i:]])
            break
        chunk = seeds[i:i + batch]
        url = f"{BASE}/works?" + q({
            "filter": "doi:" + "|".join(s[1] for s in chunk),
            "per-page": 50, "select": WORK_SELECT})
        d = oa_get(url, use_cache, live)
        found = {}
        for w in (d or {}).get("results", []):
            found[(w.get("doi") or "").replace("https://doi.org/", "").lower()] = w
        for focus, ident, label, ref in chunk:
            w = found.get(ident.lower())
            if w:
                resolved[ident] = (focus, label, ref, w)
            else:
                unresolved.append(ident)
    return resolved, unresolved


def harvest_seeds(h: Harvest, resolved, use_cache, live, deadline, budget=999):
    for ident, (focus, label, ref, work) in resolved.items():
        h.add_work(work, focus, 40.0, "seed", seed_label=label)
    pages, spent = 0, 0
    for n, (ident, (focus, label, ref, work)) in enumerate(resolved.items(), 1):
        if time.time() > deadline:
            print("  [cap] stopping citation traversal early")
            break
        wid = short_id(work.get("id") or "")
        if not wid:
            continue
        url = f"{BASE}/works?" + q({
            "filter": f"cites:{wid},from_publication_date:2020-01-01",
            "sort": "cited_by_count:desc", "per-page": 200,
            "select": WORK_SELECT})
        if _read_cache(CACHE, url) is None:
            if spent >= budget or BUDGET_GONE[0]:
                continue
            spent += 1
        d = oa_get(url, use_cache, live)
        if not d:
            continue
        pages += 1
        for w in d.get("results", []):
            h.add_work(w, focus, 12.0, "cites_seed")
        if n % 20 == 0:
            print(f"    citing works: {n}/{len(resolved)} seeds, "
                  f"{len(h.score)} candidates")
    return pages, spent


def harvest_searches(h: Harvest, areas, use_cache, live, deadline, budget, pages=2):
    """Phrase searches, cheapest-first within the request budget."""
    spent, ran, empty, unrun = 0, 0, [], []
    for area in areas:
        for phrase, weight in area["searches"]:
            if time.time() > deadline:
                print("  [cap] stopping phrase searches early")
                return ran, spent, empty, unrun
            got, paid = 0, True
            for page in range(1, pages + 1):
                if spent >= budget and not use_cache:
                    return ran, spent, empty, unrun
                url = f"{BASE}/works?" + q({
                    "filter": (f'title_and_abstract.search:"{phrase}",'
                               "from_publication_date:2018-01-01,"
                               "type:article|preprint|review"),
                    "sort": "cited_by_count:desc", "per-page": 200,
                    "page": page, "select": WORK_SELECT})
                cached = _read_cache(CACHE, url) is not None
                if not cached:
                    if spent >= budget or BUDGET_GONE[0]:
                        paid = False
                        break
                    spent += 1
                d = oa_get(url, use_cache, live)
                if not d:
                    break
                res = d.get("results", [])
                got += len(res)
                for w in res:
                    h.add_work(w, area["key"], weight, "search_cited")
                if len(res) < 200:
                    break
            url = f"{BASE}/works?" + q({
                "filter": (f'title_and_abstract.search:"{phrase}",'
                           "from_publication_date:2025-06-01,"
                           "type:article|preprint|review"),
                "sort": "publication_date:desc", "per-page": 100,
                "select": WORK_SELECT})
            cached = _read_cache(CACHE, url) is not None
            if cached or (spent < budget and not BUDGET_GONE[0]):
                if not cached:
                    spent += 1
                d = oa_get(url, use_cache, live)
                for w in (d or {}).get("results", []):
                    h.add_work(w, area["key"], weight * 0.8, "search_recent")
                    got += 1
            ran += 1
            if got == 0:
                (empty if paid else unrun).append(phrase)
            print(f"    '{phrase[:40]}' ({area['key']}): {got} works, "
                  f"{len(h.score)} candidates")
    return ran, spent, empty, unrun


def rescue_unresolved_seeds(h: Harvest, seeds, unresolved, resolved):
    """Find a seed paper that is indexed under a different identifier.

    Several registry entries are cited by their arXiv DOI while OpenAlex indexes
    only the journal version (the subliminal-learning paper is in OpenAlex as its
    2026 journal article, not as arXiv:2507.14805).  Rather than lose the paper's
    authors, look for the same title among the works already harvested and treat
    a confident title match as the seed, recording that it was matched this way.
    """
    def words(t):
        return {w for w in re.split(r"[^a-z]+", fold_words(t)) if len(w) >= 5}

    rescued = {}
    corpus = list(h.corpus.values())
    for ident in list(unresolved):
        meta = next((x for x in seeds if x[1] == ident), None)
        if not meta:
            continue
        focus, _, label, ref = meta
        want = words(label)
        if len(want) < 3:
            continue
        best, best_score = None, 0.0
        for w in corpus:
            got = words(w.get("display_name") or "")
            if not got:
                continue
            shared = want & got
            # Jaccard, not containment: a short title that happens to repeat
            # three words of a long one ("Emergent Misalignment is Easy, Narrow
            # Misalignment is Hard") is a different paper, and containment scores
            # it 1.0.
            score = len(shared) / max(1, len(want | got))
            if len(shared) >= 4 and score > best_score:
                best, best_score = w, score
        if best is not None and best_score >= 0.55:
            h.add_work(best, focus, 40.0, "seed", seed_label=label)
            rescued[ident] = (focus, label, ref, best)
            resolved[ident] = rescued[ident]
            unresolved.remove(ident)
            print(f"    seed {ident} matched by title to "
                  f"\u2018{(best.get('display_name') or '')[:60]}\u2019 "
                  f"({best.get('publication_year')})")
    return rescued


def fold_words(s: str) -> str:
    """Lower-case, de-accent, and level British/American spelling for matching."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("behaviour", "behavior").replace("modelling", "modeling")
    return re.sub(r"[^a-z ]", " ", s)


def _fetch_entities(kind, select, ids, use_cache, live, deadline, batch=50):
    """Fetch OpenAlex entities by ID, cached one entity per file.

    Caching per entity rather than per request URL matters: the request URL holds
    fifty IDs in whatever order the ranking produced, so a cache keyed on the URL
    is thrown away the moment the ranking shifts, and the day's request budget is
    spent again on records already held.
    """
    out, missing = {}, []
    for i in ids:
        if not i:
            continue
        hit = _read_cache(CACHE, f"{kind}:{i}") if use_cache else None
        if hit is not None:
            STATS["oa_cache"] += 1
            out[i] = hit
        else:
            missing.append(i)
    total = (len(missing) + batch - 1) // batch
    for n, i in enumerate(range(0, len(missing), batch)):
        if time.time() > deadline:
            print(f"  [cap] stopped with {len(missing) - i} {kind} unfetched")
            break
        chunk = missing[i:i + batch]
        url = f"{BASE}/{kind}?" + q({
            "filter": "ids.openalex:" + "|".join(chunk),
            "per-page": batch, "select": select})
        d = oa_get(url, use_cache, live)
        if not d:
            if BUDGET_GONE[0]:
                break
            continue
        for e in d.get("results", []):
            eid = short_id(e.get("id") or "")
            out[eid] = e
            _write_cache(CACHE, f"{kind}:{eid}", e)
        if n % 10 == 0:
            print(f"    {kind} batch {n + 1}/{total} ({len(out)} held)")
    return out


def fetch_authors(ids, use_cache, live, deadline, batch=50):
    return _fetch_entities("authors", AUTHOR_SELECT, list(ids), use_cache, live,
                           deadline, batch)


def fetch_institutions(ids, use_cache, live, deadline, batch=50):
    return _fetch_entities("institutions", INST_SELECT, list(ids), use_cache,
                           live, deadline, batch)


def fetch_country_names(use_cache, live):
    d = oa_get(f"{BASE}/institutions?" + q({"group_by": "country_code"}),
               use_cache, live)
    names = {}
    for g in (d or {}).get("group_by", []):
        code = short_id(g.get("key") or "")
        if code and code.lower() != "unknown":
            names[code.upper()] = g.get("key_display_name") or code
    return names


# -------------------------------------------------------------- semantic scholar
def s2_metrics_for_corpus(corpus, wanted_ids, live, deadline, batch=100):
    """Author metrics from Semantic Scholar, keyed by folded name per paper.

    S2 is queried per *paper* (arXiv ID or DOI), which returns every author of
    that paper with hIndex, paperCount and citationCount in one row — so one
    request covers a dozen people.  Results are matched back to OpenAlex authors
    by folded name within the same paper, which is safe because the comparison is
    inside a single author list.
    """
    ids, keymap = [], {}
    for wid, w in corpus.items():
        doi = (w.get("doi") or "").replace("https://doi.org/", "")
        if not doi:
            continue
        if doi.lower().startswith("10.48550/arxiv."):
            sid = "ARXIV:" + doi.split(".", 2)[-1] if doi.count(".") >= 2 else None
            sid = "ARXIV:" + doi.lower().replace("10.48550/arxiv.", "")
        else:
            sid = "DOI:" + doi
        if sid:
            ids.append(sid)
            keymap[sid] = wid
    out = {}          # openalex work id -> {folded author name: metrics}
    fields = ("title,externalIds,authors.authorId,authors.name,authors.hIndex,"
              "authors.paperCount,authors.citationCount,authors.affiliations,"
              "authors.externalIds")
    done = 0
    for i in range(0, len(ids), batch):
        if time.time() > deadline:
            print(f"  [cap] Semantic Scholar stopped after {done} papers")
            break
        chunk = ids[i:i + batch]
        data = s2_post("paper/batch", {"ids": chunk}, f"fields={fields}", live)
        if not data:
            continue
        for sid, row in zip(chunk, data):
            if not row:
                continue
            wid = keymap.get(sid)
            if not wid:
                continue
            table = {}
            for a in row.get("authors") or []:
                if not a.get("name"):
                    continue
                table[fold(a["name"])] = {
                    "s2_id": a.get("authorId"),
                    "h_index": a.get("hIndex"),
                    "works_count": a.get("paperCount"),
                    "cited_by_count": a.get("citationCount"),
                    "affiliations": a.get("affiliations") or [],
                    "orcid": (a.get("externalIds") or {}).get("ORCID", ""),
                }
            out[wid] = table
        done += len(chunk)
        print(f"    S2 papers {done}/{len(ids)} ({len(out)} matched)")
    return out


# ------------------------------------------------------------------------ orcid
def parse_orcid(rec):
    """Pull employment, email and lab pages out of a public ORCID record."""
    if not rec:
        return None
    person = rec.get("person") or {}
    emails = [e.get("email") for e in
              ((person.get("emails") or {}).get("email") or []) if e.get("email")]
    urls = [((u.get("url-name") or ""), ((u.get("url") or {}).get("value") or ""))
            for u in ((person.get("researcher-urls") or {}).get("researcher-url")
                      or [])]
    groups = (((rec.get("activities-summary") or {}).get("employments") or {})
              .get("affiliation-group") or [])
    jobs = []
    for g in groups:
        for s in g.get("summaries") or []:
            e = s.get("employment-summary") or {}
            sd = (e.get("start-date") or {}).get("year") or {}
            ed = (e.get("end-date") or {}).get("year") or {}
            jobs.append({
                "role": e.get("role-title") or "",
                "department": e.get("department-name") or "",
                "organisation": ((e.get("organization") or {}).get("name") or ""),
                "country": (((e.get("organization") or {}).get("address") or {})
                            .get("country") or ""),
                "start": sd.get("value"), "end": ed.get("value"),
            })
    current = None
    for j in jobs:
        if not j["end"] and (j["organisation"] or j["role"]):
            if current is None or (j["start"] or 0) > (current["start"] or 0):
                current = j
    if current is None and jobs:
        current = sorted(jobs, key=lambda j: (j["end"] or 0, j["start"] or 0))[-1]
    return {"emails": emails, "urls": urls, "jobs": jobs, "current": current}


def enrich_orcid(orcids, live, deadline, workers=6):
    out = {}
    todo = list(orcids)
    if not todo:
        return out
    done = 0
    with cf.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {}
        for oid in todo:
            if time.time() > deadline:
                break
            futures[pool.submit(orcid_get, oid, live)] = oid
        for fut in cf.as_completed(futures):
            oid = futures[fut]
            done += 1
            try:
                parsed = parse_orcid(fut.result())
            except Exception:  # noqa: BLE001
                parsed = None
            if parsed:
                out[oid] = parsed
            if done % 200 == 0:
                print(f"    ORCID {done}/{len(futures)} ({len(out)} records)")
    return out


# ------------------------------------------------------------------- MX checking
def mail_domain(url_or_email: str) -> str:
    if not url_or_email:
        return ""
    if "@" in url_or_email:
        return url_or_email.rsplit("@", 1)[-1].strip().lower()
    host = urllib.parse.urlparse(url_or_email).netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def mx_check(domain: str) -> str:
    if not domain:
        return ""
    cands = [domain]
    if domain.count(".") > 2:
        cands.append(".".join(domain.split(".")[-3:]))
    for cand in cands:
        try:
            r = subprocess.run(["dig", "+short", "+time=3", "+tries=1", "MX", cand],
                               capture_output=True, text=True, timeout=8)
            lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
            if lines:
                best = sorted(lines, key=lambda ln: int(ln.split()[0])
                              if ln.split()[0].isdigit() else 99)[0]
                host = best.split(" ", 1)[-1].rstrip(".")
                return f"MX ({host[:42]})" + ("" if cand == domain
                                              else f" via {cand}")
            r2 = subprocess.run(["dig", "+short", "+time=3", "+tries=1", "A", cand],
                                capture_output=True, text=True, timeout=8)
            if r2.stdout.strip():
                return "A-only (no MX record)"
        except Exception:  # noqa: BLE001
            return "not checked (DNS unavailable)"
    return "no mail route found"


def mx_for_domains(domains, deadline, workers=8):
    cache = {}
    if os.path.exists(MX_CACHE):
        try:
            with open(MX_CACHE) as f:
                cache = json.load(f)
        except Exception:  # noqa: BLE001
            cache = {}
    todo = [d for d in sorted(set(domains)) if d and d not in cache]
    if todo:
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {}
            for d in todo:
                if time.time() > deadline:
                    break
                futs[pool.submit(mx_check, d)] = d
            for n, fut in enumerate(cf.as_completed(futs), 1):
                cache[futs[fut]] = fut.result()
                if n % 100 == 0:
                    print(f"    MX {n}/{len(futs)}")
        with open(MX_CACHE, "w") as f:
            json.dump(cache, f, indent=1, sort_keys=True)
    return cache


# ------------------------------------------------------------------ name helpers
PARTICLES = {"van", "von", "der", "den", "de", "del", "della", "di", "da", "dos",
             "du", "la", "le", "el", "al", "bin", "ibn", "ten", "ter", "st"}


def split_name(display: str):
    parts = [p for p in (display or "").replace(" ", " ").split() if p]
    if not parts:
        return "", ""
    if len(parts) == 1:
        return "", parts[0]
    i = len(parts) - 1
    while i > 1 and parts[i - 1].lower().strip(".") in PARTICLES:
        i -= 1
    return " ".join(parts[:i]), " ".join(parts[i:])


def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z]", "", s.lower())


def seconds_to_reset() -> float:
    """Seconds until the OpenAlex daily allowance resets at midnight UTC."""
    now = time.gmtime()
    return max(0.0, 86400 - (now.tm_hour * 3600 + now.tm_min * 60 + now.tm_sec))


# ------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--max-seconds", type=int, default=1500)
    ap.add_argument("--max-contacts", type=int, default=2600)
    ap.add_argument("--min-score", type=float, default=10.0,
                    help="evidence floor; below this a person is a passing "
                         "co-author of one loosely matched paper")
    ap.add_argument("--search-budget", type=int, default=60,
                    help="maximum NEW OpenAlex search requests (each $0.001)")
    ap.add_argument("--traverse-budget", type=int, default=999,
                    help="maximum NEW citation-traversal requests (each $0.0001)")
    ap.add_argument("--orcid-limit", type=int, default=1500)
    ap.add_argument("--offline-openalex", action="store_true",
                    help="use the OpenAlex cache only; spend nothing")
    ap.add_argument("--no-s2", action="store_true")
    ap.add_argument("--no-orcid", action="store_true")
    ap.add_argument("--no-cache", action="store_true")
    ap.add_argument("--wait-for-budget", action="store_true",
                    help="sleep until the OpenAlex allowance resets at midnight "
                         "UTC, then run (replaces the old wait_openalex.py)")
    args = ap.parse_args()

    if args.wait_for_budget:
        secs = seconds_to_reset()
        print(f"waiting {secs / 3600:.1f}h for the OpenAlex allowance to reset "
              f"at midnight UTC, then running")
        while secs > 0:
            time.sleep(min(600, secs))
            secs = seconds_to_reset()
        time.sleep(90)   # let the reset land before the first request

    started = time.time()
    deadline = started + args.max_seconds
    for d in (DATA, CACHE, S2_CACHE, ORCID_CACHE):
        os.makedirs(d, exist_ok=True)
    for d in (CACHE, S2_CACHE, ORCID_CACHE):
        gi = os.path.join(d, ".gitignore")
        if not os.path.exists(gi):
            with open(gi, "w") as f:
                f.write("# Raw API responses; safe to delete and re-fetch.\n*\n")
    use_cache = not args.no_cache
    live = not args.offline_openalex
    seeds = SEEDS[:12] if args.quick else SEEDS
    areas = [dict(a, searches=a["searches"][:1] if args.quick else a["searches"])
             for a in FOCUS_AREAS]

    print(f"OpenAlex harvest — polite pool as {MAILTO}; cap {args.max_seconds}s; "
          f"{'cache only' if not live else 'live'}")

    print("\n[1/8] resolving seed papers from the v1.3 source registry...")
    resolved, unresolved = resolve_seeds(seeds, use_cache, live, deadline)
    print(f"  resolved {len(resolved)}/{len(seeds)}; unresolved {len(unresolved)}")

    h = Harvest()
    print("\n[2/8] seed authors, then the works citing each seed...")
    pages, traverse_spend = harvest_seeds(h, resolved, use_cache, live, deadline,
                                          args.traverse_budget)
    print(f"  {len(h.score)} candidates after {pages} citation pages "
          f"({traverse_spend} new requests)")

    print("\n[3/8] phrase searches per focus area...")
    n_searches, search_spend, empty_phrases, unrun_phrases = harvest_searches(
        h, areas, use_cache, live, deadline, args.search_budget,
        pages=1 if args.quick else 2)
    print(f"  {n_searches} phrases, {search_spend} new search requests")

    if unresolved:
        print("\n[3b/8] looking for unresolved seeds under other identifiers...")
        rescued = rescue_unresolved_seeds(h, seeds, unresolved, resolved)
        print(f"  {len(rescued)} of {len(rescued) + len(unresolved)} recovered "
              f"by title match")
    else:
        rescued = {}

    ranked = sorted(h.score.items(), key=lambda kv: -kv[1])
    ranked = [(a, s) for a, s in ranked if s >= args.min_score]
    cap = min(len(ranked), int(args.max_contacts * 1.8))
    keep_ids = [aid for aid, _ in ranked[:cap]]
    print(f"\n[4/8] fetching profiles for {len(keep_ids)} of {len(h.score)} "
          f"candidates (score >= {args.min_score})...")
    profiles = fetch_authors(keep_ids, use_cache, live, deadline)

    print("\n[5/8] institutions and country names...")
    inst_ids = {short_id(i.get("id") or "")
                for p in profiles.values()
                for i in (p.get("last_known_institutions") or [])}
    for aid in keep_ids:
        for w in h.works.get(aid, []):
            for i in w["paper_institutions"]:
                if i.get("id"):
                    inst_ids.add(i["id"])
    institutions = fetch_institutions(sorted(inst_ids), use_cache, live, deadline)
    countries = fetch_country_names(use_cache, live)
    print(f"  {len(institutions)} institutions, {len(countries)} country names")

    print("\n[6/8] Semantic Scholar author metrics...")
    s2 = {} if args.no_s2 else s2_metrics_for_corpus(
        h.corpus, set(keep_ids), True, deadline)

    # ---------------------------------------------------------------- assemble
    # Institution name -> country, built only from entities whose name matches
    # the printed byline exactly, so a bad entity match cannot move somebody to
    # another country.
    name2country, name2type = {}, {}
    for w in h.corpus.values():
        for a in w.get("authorships") or []:
            for i in (a.get("institutions") or []):
                nm = fold(i.get("display_name") or "")
                if nm and i.get("country_code"):
                    name2country.setdefault(nm, i["country_code"].upper())
                if nm and i.get("type"):
                    name2type.setdefault(nm, i["type"])

    print("\n[7/8] assembling records...")
    records = []
    dropped = {"no_route": 0, "thin_record": 0, "inactive": 0, "no_metrics": 0,
               "not_a_research_record": 0}
    dropped_detail = {}
    for aid in keep_ids:
        p = profiles.get(aid) or {}
        matched = sorted(h.works.get(aid, []),
                         key=lambda w: (w["weight"], w["cited_by"]), reverse=True)
        if not matched:
            continue
        best = matched[0]
        name = p.get("display_name") or h.names.get(aid) or ""
        if not name:
            continue

        # identity and affiliation, in order of authority
        orcid = (p.get("orcid") or "").replace("https://orcid.org/", "")
        if not orcid:
            orcid = next((w["orcid"] for w in matched if w.get("orcid")), "")

        # ------------------------------------------------ where this person works
        # Precedence, most authoritative first:
        #   1. what the author printed on a recent paper (the byline text),
        #   2. the institution OpenAlex matched that byline to,
        #   3. OpenAlex's author-level "last known institution" (an inference),
        # and ORCID employment overrides all three further down, because that is
        # the person's own statement.  Byline text beats the matched entity
        # because the matcher misfires badly on independent labs.
        bylines = sorted([w for w in matched if w["paper_affiliation"]],
                         key=lambda w: -(w["year"] or 0))
        byline = bylines[0] if bylines else None
        byline_email, byline_email_work = "", None
        for w in bylines:
            found = EMAIL_RE.findall(w["paper_affiliation"])
            if found:
                byline_email, byline_email_work = found[0], w
                break

        oa_inst = (p.get("last_known_institutions") or [None])[0] or {}
        oa_org = oa_inst.get("display_name") or ""
        paper_hit = (next((w for w in matched if w["paper_institutions"]
                           and (w["year"] or 0) >= 2023), None)
                     or next((w for w in matched if w["paper_institutions"]), None))
        paper_org = paper_hit["paper_institutions"][0] if paper_hit else None
        org = org_country = org_type = inst_id = org_source = ""

        if byline and (byline["year"] or 0) >= 2022:
            org = org_from_byline(byline["paper_affiliation"])
            org_country = country_from_byline(byline["paper_affiliation"])
            org_source = (f"Printed on \u2018{byline['title'][:64]}\u2019 "
                          f"({byline['year']})")
            # trust the matched entity's metadata only when it agrees with the
            # printed text
            if paper_org and (fold(paper_org["name"])[:12] == fold(org)[:12]
                              or fold(org) in fold(paper_org["name"])):
                inst_id = paper_org["id"] or ""
                org_type = paper_org["type"] or ""
                org_country = org_country or paper_org["country"]
        elif oa_org:
            org = oa_org
            org_country = (oa_inst.get("country_code") or "").upper()
            org_type = oa_inst.get("type") or ""
            inst_id = short_id(oa_inst.get("id") or "")
            org_source = "OpenAlex last-known affiliation (catalogue inference)"
        elif paper_org:
            org, org_country = paper_org["name"], paper_org["country"]
            org_type, inst_id = paper_org["type"] or "", paper_org["id"] or ""
            org_source = (f"OpenAlex institution match on "
                          f"\u2018{paper_hit['title'][:60]}\u2019")
        elif byline:
            org = org_from_byline(byline["paper_affiliation"])
            org_country = country_from_byline(byline["paper_affiliation"])
            org_source = (f"Printed on \u2018{byline['title'][:64]}\u2019 "
                          f"({byline['year']})")


        if org and not org_country:
            org_country = name2country.get(fold(org), "")
        if org and not org_type:
            org_type = name2type.get(fold(org), "")
        inst_full = institutions.get(inst_id, {})
        if inst_full:
            org_type = org_type or (inst_full.get("type") or "")
            org_country = org_country or (inst_full.get("country_code") or "").upper()

        # metrics: OpenAlex profile first, Semantic Scholar as the fallback
        stats = p.get("summary_stats") or {}
        cby = p.get("counts_by_year") or []
        years = [c["year"] for c in cby if (c.get("works_count") or 0) > 0]
        first_y, last_y = (min(years), max(years)) if years else (None, None)
        works_n = p.get("works_count") or 0
        cites_n = p.get("cited_by_count") or 0
        h_idx = stats.get("h_index") or 0
        i10 = stats.get("i10_index") or 0
        metrics_source = "OpenAlex profile" if p else ""
        s2row = None
        fn_, ln_ = split_name(name)
        want_last, want_ini = fold(ln_), fold(fn_)[:1]
        for w in matched:
            table = s2.get(w["openalex_id"]) or {}
            cand = table.get(fold(name))
            if not cand and want_last:
                # "R. Chen" in one index, "Runjin Chen" in the other: match on
                # surname plus first initial, and only when that is unambiguous
                # inside this one paper's author list.
                near = [v for k, v in table.items()
                        if k.endswith(want_last) and k[:1] == want_ini]
                cand = near[0] if len(near) == 1 else None
            if cand:
                s2row = cand
                break
        if s2row:
            if not p:
                works_n = s2row.get("works_count") or 0
                cites_n = s2row.get("cited_by_count") or 0
                h_idx = s2row.get("h_index") or 0
                metrics_source = "Semantic Scholar author record"
            if not orcid and s2row.get("orcid"):
                orcid = s2row["orcid"]

        years_from_profile = bool(years)
        matched_years = [w["year"] for w in matched if w["year"]]
        if not first_y and matched_years:
            first_y, last_y = min(matched_years), max(matched_years)

        if not works_n and not h_idx:
            dropped["no_metrics"] += 1
        def _note(reason):
            dropped_detail[aid] = {
                "name": name, "reason": reason,
                "institution": org, "orcid": orcid,
                "works_count": works_n, "h_index": h_idx,
                "metrics_source": metrics_source,
                "best_work": best["title"], "best_year": best["year"]}

        junk = implausible_record(name, works_n, h_idx, first_y, last_y,
                                  years_from_profile)
        if junk:
            dropped["not_a_research_record"] += 1
            _note(junk)
            continue
        if works_n and works_n < 2 and not h.seed_of.get(aid):
            dropped["thin_record"] += 1
            _note("only one indexed work")
            continue
        if last_y and last_y < 2021 and not h.seed_of.get(aid):
            dropped["inactive"] += 1
            _note(f"nothing published since {last_y}")
            continue
        if not org and not orcid:
            dropped["no_route"] += 1
            _note("no institution in the paper byline, none in OpenAlex, and no "
                  "ORCID" + (f"; metrics from {metrics_source.lower()} only"
                             if metrics_source else ""))
            continue

        focus_scores = h.focus.get(aid, {})
        primary = max(focus_scores.items(), key=lambda kv: kv[1])[0] \
            if focus_scores else "governance"

        # Homonym guard.  OpenAlex sometimes attaches an AI preprint to a
        # same-named researcher in another science; the profile's own topics then
        # sit entirely outside the field of the paper that matched.  Say so
        # rather than presenting the wrong person as a contact.
        topics_list = [{"name": t.get("display_name"), "count": t.get("count"),
                        "field": ((t.get("field") or {}).get("display_name"))}
                       for t in (p.get("topics") or [])[:6]]
        fields = [t["field"] for t in topics_list[:4] if t.get("field")]
        identity_flag = ""
        ai_focus = primary in {"em_persona", "deception", "sycophancy", "agentic",
                               "reasoning", "evaluation", "interpretability",
                               "multiagent", "remediation"}
        technical = {"Computer Science", "Mathematics", "Engineering",
                     "Decision Sciences"}
        if fields and ai_focus and not (set(fields) & technical):
            identity_flag = ("Possible homonym: this profile's own topics are all "
                             "in " + ", ".join(sorted(set(fields))[:2]) + ", with "
                             "nothing computational, while the paper that matched "
                             "is a machine-learning paper - confirm identity "
                             "before writing")
        elif fields and ai_focus and fields[0] in HARD_OFF_FIELD:
            identity_flag = ("Profile mixes fields: its main topic is in "
                             + fields[0] + ", so the OpenAlex record may merge two "
                             "researchers of the same name - confirm identity "
                             "before writing")
        first_name, last_name = split_name(name)
        records.append({
            "openalex_id": aid,
            "name": name,
            "first_name": first_name,
            "last_name": last_name,
            "orcid": orcid,
            "institution": org,
            "institution_source": org_source,
            "institution_openalex": oa_org,
            "institution_paper": (paper_org or {}).get("name", ""),
            "full_affiliation": (byline or {}).get("paper_affiliation", ""),
            "byline_email": byline_email,
            "byline_email_source": ({
                "title": byline_email_work["title"],
                "year": byline_email_work["year"],
                "doi": byline_email_work["doi"],
            } if byline_email_work else None),
            "identity_flag": identity_flag,
            "institution_id": inst_id,
            "institution_ror": (inst_full.get("ror") or "").replace(
                "https://ror.org/", ""),
            "institution_type": org_type,
            "institution_homepage": inst_full.get("homepage_url") or "",
            "country_code": org_country,
            "country": countries.get(org_country, ""),
            "works_count": works_n,
            "cited_by_count": cites_n,
            "h_index": h_idx,
            "i10_index": i10,
            "metrics_source": metrics_source,
            "s2_id": (s2row or {}).get("s2_id", ""),
            "first_pub_year": first_y,
            "last_pub_year": last_y,
            "topics": topics_list,
            "focus_scores": {k: round(v, 1) for k, v in focus_scores.items()},
            "primary_focus": primary,
            "seed_papers": sorted(set(h.seed_of.get(aid, []))),
            "matched_works": len(matched),
            "corresponding_on": [w["title"] for w in matched
                                 if w["is_corresponding"]][:2],
            "best_work": {k: best[k] for k in
                          ("title", "year", "doi", "openalex_id", "cited_by",
                           "focus", "kind", "position", "is_corresponding")},
            "top_works": [{k: w[k] for k in ("title", "year", "doi", "focus",
                                             "position", "cited_by")}
                          for w in matched[:3]],
            "paper_affiliation": next((w["paper_affiliation"] for w in matched
                                       if w["paper_affiliation"]), ""),
            "score": round(h.score[aid], 1),
        })

    records.sort(key=lambda r: -r["score"])
    records = records[:args.max_contacts]

    # ------------------------------------------------------------ ORCID + MX
    print("\n[8/8] ORCID records and mail-domain checks...")
    want = [r["orcid"] for r in records if r["orcid"]][:args.orcid_limit]
    orcid_recs = {} if args.no_orcid else enrich_orcid(want, True, deadline)
    print(f"  {len(orcid_recs)} ORCID records of {len(want)} requested")

    for r in records:
        rec = orcid_recs.get(r["orcid"])
        r["orcid_role"] = r["orcid_department"] = r["orcid_org"] = ""
        r["orcid_since"] = None
        r["orcid_email"] = ""
        r["orcid_url"] = ""
        if rec:
            cur = rec.get("current") or {}
            r["orcid_role"] = cur.get("role") or ""
            r["orcid_department"] = cur.get("department") or ""
            r["orcid_org"] = cur.get("organisation") or ""
            r["orcid_since"] = cur.get("start")
            if rec.get("emails"):
                r["orcid_email"] = rec["emails"][0]
            for label, url in rec.get("urls", []):
                if url:
                    r["orcid_url"] = url
                    break
            if r["orcid_org"]:
                r["institution"] = r["orcid_org"]
                r["institution_source"] = (
                    "ORCID employment record, self-reported"
                    + (f" (since {r['orcid_since']})" if r["orcid_since"] else ""))
                cc = (cur.get("country") or "").upper()
                if cc:
                    r["country_code"] = cc
                    r["country"] = countries.get(cc, r["country"] or cc)
        # An address is only ever copied from a source, never constructed:
        # ORCID first (the researcher publishes it themselves and keeps it
        # current), then the address printed in a paper's affiliation line.
        if r["orcid_email"]:
            r["email"] = r["orcid_email"]
            r["email_source"] = f"ORCID record orcid.org/{r['orcid']}"
        elif r["byline_email"]:
            src = r["byline_email_source"] or {}
            r["email"] = r["byline_email"]
            r["email_source"] = (f"Printed in the affiliation line of "
                                 f"\u2018{src.get('title', '')[:70]}\u2019 "
                                 f"({src.get('year')})")
        else:
            r["email"] = ""
            r["email_source"] = ""

    domains = set()
    for r in records:
        r["mail_domain"] = (mail_domain(r["email"]) or
                            mail_domain(r["institution_homepage"]))
        if r["mail_domain"]:
            domains.add(r["mail_domain"])
    mx = mx_for_domains(domains, deadline)
    for r in records:
        r["domain_mail_check"] = mx.get(r["mail_domain"], "")

    # -------------------------------------------- specifically-wanted people
    # ------------------------------------- the people the programme asked for
    # Checked against the seed paper's own OpenAlex author list, not by name
    # against the whole file: two researchers can share a surname and an initial
    # (a neuroscientist named Betley publishes alongside the Betley of the
    # emergent-misalignment paper), and only the authorship link settles it.
    in_list = {r["openalex_id"]: r for r in records}
    kept_ids = set(in_list)
    named = []
    for printed, paper, ident, ref in NAMED_TARGETS:
        doi = ident.lower().replace("arxiv:", "10.48550/arxiv.")
        entry = resolved.get(doi)
        surname = printed.split(",")[0].strip()
        initial = (printed.split(",")[1].strip()[:1].lower()
                   if "," in printed else "")
        row = {"printed": printed, "paper": paper, "identifier": ident,
               "registry_ref": ref, "found": False, "status": "", "matched": [],
               "name_hint": None}
        if not entry:
            row["status"] = ("the seed paper did not resolve in OpenAlex, so its "
                             "author list was never read")
            named.append(row)
            continue
        work = entry[3]
        cands = []
        for a in work.get("authorships") or []:
            au = a.get("author") or {}
            disp = au.get("display_name") or ""
            _, ln = split_name(disp)
            # hyphenated surnames are indexed inconsistently: the registry's
            # "Sztyber-Betley, A." is "Anna Sztyber" in OpenAlex, so compare the
            # components as well as the whole
            want = {fold(x) for x in re.split(r"[-\s]", surname) if fold(x)}
            got = {fold(x) for x in re.split(r"[-\s]", ln) if fold(x)}
            if fold(ln) != fold(surname) and not (want & got):
                continue
            if initial and fold(disp)[:1] and fold(disp)[:1] != initial:
                continue
            cands.append((short_id(au.get("id") or ""), disp))
        if not cands:
            row["status"] = ("no author of that surname on the paper's OpenAlex "
                             "author list")
            named.append(row)
            continue
        for aid, disp in cands:
            r = in_list.get(aid)
            if r:
                row["found"] = True
                row["matched"].append({
                    "name": r["name"], "institution": r["institution"],
                    "orcid": r["orcid"], "openalex_id": aid,
                    "email": r.get("email", ""), "score": r["score"]})
        if not row["found"]:
            # a person of that name may still be in the workbook through a
            # different paper; say so, but do not assert it is the same person
            for r in records:
                if fold(r["last_name"]) == fold(surname) and (
                        not initial or fold(r["first_name"])[:1] == initial):
                    row["name_hint"] = {
                        "name": r["name"], "institution": r["institution"],
                        "via": r["best_work"]["title"], "orcid": r["orcid"],
                        "email": r.get("email", "")}
                    break
            why = []
            for aid, disp in cands:
                det = dropped_detail.get(aid)
                if det:
                    extra = ""
                    if det["works_count"] or det["h_index"]:
                        extra = (f" ({det['metrics_source'] or 'metrics'}: "
                                 f"{det['works_count']} works, h={det['h_index']})")
                    why.append(f"{disp}: {det['reason']}{extra}")
                else:
                    why.append(f"{disp}: below the evidence floor, or the author "
                               "profile was not fetched in this run")
            row["status"] = "; ".join(why) or "author record unusable"
        named.append(row)


    elapsed = round(time.time() - started, 1)
    spend_day, spend_entry = record_spend(STATS["oa_cost"], STATS["oa_http"],
                                          BUDGET_GONE[0])
    log = {
        "generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": "openalex+s2+orcid",
        "mailto": MAILTO,
        "machine_user": getpass.getuser(),
        "runtime_seconds": elapsed,
        "cap_seconds": args.max_seconds,
        "cap_hit": time.time() > deadline,
        "quick": args.quick,
        "offline_openalex": args.offline_openalex,
        "openalex_requests": STATS["oa_http"],
        "openalex_cache_hits": STATS["oa_cache"],
        "openalex_cost_usd": round(STATS["oa_cost"], 4),
        "openalex_budget_exhausted": BUDGET_GONE[0],
        "openalex_day": spend_day,
        "openalex_spent_today": spend_entry["cost_usd"],
        "openalex_requests_today": spend_entry["requests"],
        "openalex_runs_today": spend_entry["runs"],
        "openalex_exhausted_today": spend_entry["exhausted"],
        "s2_requests": STATS["s2_http"],
        "s2_cache_hits": STATS["s2_cache"],
        "orcid_requests": STATS["orcid_http"],
        "orcid_cache_hits": STATS["orcid_cache"],
        "http_errors": STATS["errors"],
        "seeds_total": len(seeds),
        "seeds_resolved": len(resolved),
        "seeds_rescued_by_title": {k: {"label": v[1],
                                       "matched_title": v[3].get("display_name"),
                                       "year": v[3].get("publication_year")}
                                   for k, v in rescued.items()},
        "seeds_unresolved": unresolved,
        "searches_run": n_searches,
        "search_requests_spent": search_spend,
        "traversal_requests_spent": traverse_spend,
        "citation_pages": pages,
        "empty_phrases": empty_phrases,
        "unrun_phrases": unrun_phrases,
        "corpus_works": len(h.corpus),
        "candidates": len(h.score),
        "candidates_above_floor": len(ranked),
        "min_score": args.min_score,
        "profiles_fetched": len(profiles),
        "s2_papers_matched": len(s2),
        "orcid_records": len(orcid_recs),
        "institutions_resolved": len(institutions),
        "mail_domains_checked": len(domains),
        "dropped": dropped,
        "mega_author_works_skipped": h.skipped_big,
        "kept": len(records),
        "focus_areas": [{"key": a["key"], "label": a["label"], "wp": a["wp"],
                         "groups": a["groups"], "core": a["core"],
                         "searches": [s[0] for s in a["searches"]]}
                        for a in areas],
        "seed_papers": [
            {"focus": f, "identifier": i, "label": l, "registry_ref": r,
             "openalex_id": short_id(w.get("id") or ""),
             "year": w.get("publication_year"), "cited_by": w.get("cited_by_count"),
             "authors": len(w.get("authorships") or []), "resolved": True}
            for i, (f, l, r, w) in resolved.items()
        ] + [
            {"focus": next((s[0] for s in seeds if s[1] == i), ""),
             "identifier": i, "label": next((s[2] for s in seeds if s[1] == i), ""),
             "registry_ref": next((s[3] for s in seeds if s[1] == i), ""),
             "openalex_id": "", "year": None, "cited_by": None, "authors": 0,
             "resolved": False}
            for i in unresolved
        ],
        "named_targets": named,
    }
    out = dict(log)
    out["count"] = len(records)
    out["authors"] = records
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=1)
    with open(LOG_JSON, "w") as f:
        json.dump(log, f, indent=1)

    inst_n = sum(1 for r in records if r["institution"])
    orc_n = sum(1 for r in records if r["orcid"])
    ctry_n = sum(1 for r in records if r["country"])
    met_n = sum(1 for r in records if r["metrics_source"])
    role_n = sum(1 for r in records if r["orcid_role"])
    mail_n = sum(1 for r in records if r["email"])
    n = max(1, len(records))
    print(f"\nwrote {OUT_JSON}")
    print(f"  {len(records)} contacts · institution {inst_n} ({inst_n/n:.0%}) · "
          f"country {ctry_n} ({ctry_n/n:.0%}) · ORCID {orc_n} ({orc_n/n:.0%})")
    print(f"  metrics {met_n} ({met_n/n:.0%}) · ORCID job title {role_n} · "
          f"published address {mail_n}")
    print(f"  OpenAlex ${STATS['oa_cost']:.4f} in {STATS['oa_http']} requests "
          f"({STATS['oa_cache']} cached) · S2 {STATS['s2_http']} · "
          f"ORCID {STATS['orcid_http']} · {elapsed}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
