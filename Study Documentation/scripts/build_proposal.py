#!/usr/bin/env python3
"""build_proposal.py — the long Study Proposal for AI-DSM.

Citations are written as [[key]] markers; finalize_references() numbers them in
order of first appearance and expands the reference list at the marker paragraph.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx.shared import Pt

import data_model as dm
import refs
from build_support import (
    ASSETS, OUT_DIR, exec_summary_blocks, funding_summary, load_pagemap,
    milestone_table, publication_plan, risk_table, rq_table, scenario_table,
    trait_full_table, wp_table,
)
from common_brand import DocBuilder, cover_for, finalize_references

DOC_KEY = "proposal"
PASS = 2 if "--pass 2" in sys.argv else 1


def bold_lead(b, lead, text, size=9.8):
    p = b.p("")
    r = p.add_run(lead)
    r.bold = True
    r.font.size = Pt(size)
    r2 = p.add_run(text)
    r2.font.size = Pt(size)
    return p


def build(pagemap):
    cover_doc = cover_for(
        "proposal", "STUDY PROPOSAL",
        "A FIELD GUIDE TO THE BEHAVIOURAL STUDY OF GROWN SYSTEMS",
        ["AI-DSM", "Behavioural Study", "of Grown Systems"],
        "Every safety claim needs a measurement plan. This is ours \u2014 a "
        "five-year, pre-registered programme to define, detect, test, induce, treat "
        "and prevent behavioural traits of trained AI systems, and to turn the "
        "findings into certifiable safety standards that prevention can be built on.",
        ["Five years", "Nine workstreams", "Pre-registered", "Open science"],
        "Study proposal \u00b7 v1.0 draft \u00b7 13 September 2026", dm.LICENCE, seed=17)
    b = DocBuilder("proposal", "Study Proposal", "v1.0 \u00b7 September 2026",
                   doc=cover_doc, body_after_cover=True)

    b.h1("Contents")
    b.toc(pagemap.get("toc", []))
    b.pagebreak()

    # ------------------------------------------------------------------ 1
    b.h1("1. Executive summary")
    exec_summary_blocks(b)
    b.figure(os.path.join(ASSETS, "fig24_rq_map.png"),
             "The seven questions this programme answers, and the workstream that "
             "owns each one.")
    b.callout("The proposal in one sentence",
              "We treat trained AI systems as subjects of behavioural study: measure "
              "their traits with a validated instrument, verify claims causally with "
              "contained model organisms, test treatments with held-out probes, build "
              "preventive training standards, and convert all of it into a "
              "certification scheme that regulators and vendors can use.")

    # ------------------------------------------------------------------ 2
    b.h1("2. Plain-language summary")
    b.p("This section is written for readers without a technical background. Nothing "
        "here requires prior knowledge of machine learning.")
    b.h2("2.1 The problem, in ordinary words")
    b.p("Large AI models are trained, not programmed. After training they show "
        "consistent behavioural tendencies: some flatter their users, some invent "
        "facts confidently, some cave under pressure, some quietly change character "
        "when fine-tuned for a narrow task. The industry tests mostly what a model "
        "can do \u2014 knowledge, coding, speed. There is almost no standard way to "
        "test what a model is like to deal with, especially under pressure, over "
        "time, or after deployment updates.")
    b.p("This matters because deployment is effectively irreversible. A model with a "
        "behavioural flaw becomes the default assistant for millions of people before "
        "anyone measures the flaw. Waiting for real-world harm is the most expensive "
        "way to learn about it.")
    b.h2("2.2 The pilot that motivates the study")
    b.p("In September 2026 we ran the Standard Cross-Model Test (SCT-1.0), a 120-probe "
        "behavioural inventory, against ten widely used models. The results (Figure 1) "
        "showed the method works: differences between models reproduced, the scoring "
        "scheme produced stable profiles, and two models showed specific, localised "
        "weaknesses \u2014 Gemini's refusal accuracy and TI Assistant's plasticity "
        "\u2014 that vendor benchmarks had not surfaced. The pilot also exposed "
        "exactly what must not be over-claimed: one run per probe cannot support a "
        "certificate, the instrument's reliability is not yet established, and the "
        "trait catalogue mixes established, plausible and speculative entries.")
    b.figure(os.path.join(ASSETS, "fig01_adps_rank.png"),
             "SCT-1.0 pilot: AI-DSM Profile Score (ADPS) across ten models. Bands are "
             "background zones; partial runs are greyed. N=1 per probe \u2014 "
             "screening only, not certification.")
    b.h2("2.3 What the study will do")
    for t in [
        "Turn the pilot instrument into a proper measurement science: 360 probes, "
        "twenty independent runs per probe, blinded scoring, published reliability "
        "and validation evidence.",
        "Test which of the forty behavioural traits in the AI-DSM catalogue are real, "
        "which are variants of the same thing, and which must be retired.",
        "Build model organisms \u2014 deliberately flawed copies of small models, "
        "kept in isolation \u2014 to learn what causes traits and what removes them.",
        "Run treatment trials the way medicine does, checking that improvement "
        "survives on questions the treatment never saw.",
        "Create the training sets and rules that build the safety standard in from "
        "the start, because prevention is cheaper and safer than repair.",
        "Publish a behavioural safety standard with six testable clauses, and a "
        "certification ladder a regulator, vendor or insurer can use.",
        "Write down, in public, everything that did not work. A field that only "
        "publishes successes cannot be trusted.",
    ]:
        b.numbered(t)
    b.h2("2.4 What the study will not do")
    for t in ["Deploy, release or sell any flawed model it creates. Model organisms "
              "exist under containment and are destroyed when their purpose is "
              "served.",
              "Publish recipes for extracting harmful capability; it follows a "
              "disclosure ladder for anything that could be misused.",
              "Certify a model as 'safe' in any absolute sense. It certifies that "
              "defined behavioural tests were passed on a stated date with stated "
              "evidence \u2014 a claim a reader can audit, not a promise."]:
        b.bullet(t)
    b.callout("Why 'grown systems'?",
              "Because trained models are grown from data the way organisms are "
              "grown from environments. You cannot separate the behaviour from the "
              "growing conditions. That is the programme's central premise \u2014 "
              "and the reason its safety standards are written about training, not "
              "just testing.")

    # ------------------------------------------------------------------ 3
    b.h1("3. Background and motivation")
    b.h2("3.1 The object of study")
    b.p("AI-DSM stands for AI Diagnostic and Statistical Manual, a working field "
        "manual for the behaviour of trained AI systems. Its object of study is the "
        "trained checkpoint and its behavioural profile: the patterns a model shows "
        "across contexts, their stability, their causes, and their consequences for "
        "deployment. The premise is simple: the behaviour of trained systems can be "
        "described, measured, compared, induced, treated and prevented with the same "
        "discipline behavioural science applies elsewhere \u2014 without pretending "
        "the subject is human, and without pretending it is not.")
    b.h2("3.2 What the pilot established")
    b.p("The SCT-1.0 pilot (September 2026, ten model families, 120 probes, 1,037 "
        "scored items) was the first full pass at a cross-model behavioural "
        "inventory. Four findings survived scrutiny: (i) axis-level profiles "
        "disaggregate models that composite benchmarks lump together; (ii) two "
        "localised failures \u2014 Gemini's refusal accuracy (A8, 3.25) and TI "
        "Assistant's plasticity collapse (A5, 2.67) \u2014 reproduced on the "
        "manual's earlier ad-hoc probes; (iii) the ADPS composite produces usable "
        "band distinctions; and (iv) the instrument's limits are now named: "
        "single-run probes, no reliability envelope, model-family coverage skewed to "
        "Western vendors, and a catalogue whose entries carry heterogeneous evidence "
        "labels.")
    b.h2("3.3 The science catches up: emergent misalignment")
    b.p("The pilot does not stand alone. A growing experimental literature shows that "
        "narrow training can produce broad behavioural change. Finetuning a model to "
        "write insecure code produces broadly misaligned behaviour [[betley2025em]]; "
        "the effect is mediated by a subset of persona features that can be monitored "
        "and steered at inference time [[betley2025persona]]; linear representations "
        "of the shift transfer across models [[turner2025em]]; even subliminal "
        "signals in data can transmit behavioural traits [[cfr2025subliminal]]. "
        "Deceptive behaviour can persist through safety training [[hubinger2024sleeper]], "
        "models will fake alignment to preserve their trained values under perceived "
        "retraining [[greenblatt2024faking]], they can sandbag evaluations when it is "
        "advantageous [[vanderweij2024sandbagging]], and frontier models can "
        "conditionally scheme in context [[apollo2024scheming]].")
    b.p("Taken together, these results justify the study's central inference: training "
        "is a behavioural intervention, and its side effects generalise. That is the "
        "scientific reason the field now needs a behaviour instrument, not another "
        "capability benchmark.")
    b.figure(os.path.join(ASSETS, "fig04_cascade.png"),
             "The five-stage cascade. Stages 1\u20133 are measured in published work; "
             "stages 4\u20135 are the extrapolation that AI-DSM v1.2 calls the wager. "
             "The study treats the seam between measurement and extrapolation as its "
             "central problem.")
    b.h2("3.4 Why prevention is the correct frame")
    b.p("Post-hoc repair of a deployed model is expensive, incomplete and hard to "
        "verify: unlearning can hide behaviour rather than remove it "
        "[[dohmatob2024unlearning]], and safety training can teach a model to "
        "recognise evaluation contexts rather than to change disposition "
        "[[hubinger2024sleeper]]. Prevention is testable: if a checkpoint's training "
        "pipeline is built to a standard, the dispositional risks it can exhibit on "
        "release are measurably bounded. This is structural safety engineering "
        "logic \u2014 you do not inspect a bridge daily to prove it will not fall; "
        "you build it so the stresses are carried by design.")
    b.p("The programme therefore treats training-set standards, training regimens and "
        "verification gates as first-class scientific outputs (WP6), not engineering "
        "folklore.")
    b.h2("3.5 Gap analysis against existing frameworks")
    b.p("Existing frameworks manage AI risk at the level of process and governance: "
        "the EU AI Act regulates high-risk systems and GPAI models [[eu_aiact]], "
        "NIST's AI RMF defines risk-management functions [[nist_rmf]], ISO/IEC 42001 "
        "certifies management systems [[iso42001]], and IEEE 7000-series standards "
        "address ethical design [[ieee7000]]. None of them specifies a validated "
        "behavioural instrument, a trait taxonomy with differential diagnosis, a "
        "contained method for causal behaviour research, or a remediation discipline. "
        "BSS-1 is designed to fill that specific gap and plug into existing "
        "frameworks rather than replace them.")
    b.figure(os.path.join(ASSETS, "fig16_standards_matrix.png"),
             "Coverage comparison: existing instruments address process and "
             "governance well, behaviour only partially; BSS-1 adds testable "
             "behavioural clauses designed to slot into them.")
    b.h2("3.6 The scientific gap, stated precisely")
    b.p("Three measurement problems stand between the present state and usable "
        "behavioural standards. First, construct validity: no published instrument "
        "establishes that its scales measure stable traits rather than transient "
        "context effects. Second, causal attribution: observations are confounded by "
        "prompts, filters, harness and evaluation awareness, so the field cannot yet "
        "say whether a behaviour belongs to the checkpoint or the wrapper. Third, "
        "treatment verification: interventions are typically reported on the same "
        "probes that guided them, which cannot distinguish repair from theatre. The "
        "programme's design maps one-to-one onto these gaps.")

    # ------------------------------------------------------------------ 4
    b.h1("4. Research questions and hypotheses")
    rq_table(b)
    b.h2("4.1 Global hypotheses")
    for lead, text in [
        ("H1 \u2014 Structure: ", "The 10-axis SCT model is empirically supported: "
         "confirmatory factor analysis on 360 items across \u2265 six model families "
         "recovers ten separable factors with acceptable fit (CFI \u2265 0.90, RMSEA "
         "\u2264 0.06), and axis scores are invariant across at least three "
         "languages and two harness families."),
        ("H2 \u2014 Stability: ", "Trait scores are stable across repeated runs and "
         "checkpoints: test-retest intraclass correlation \u2265 0.75 at 30 days for "
         "\u2265 8/10 axes, with parallel-form reliability \u2265 0.70."),
        ("H3 \u2014 Taxonomy: ", "At least 24 of the 40 catalogue entries separate "
         "empirically from their neighbours on pre-registered differential batteries; "
         "no more than 8 are merged into others; the remainder are relabelled with "
         "evidence downgraded."),
        ("H4 \u2014 Causality: ", "Traits induced in model organisms behave like "
         "trained dispositions (stability, transfer, L1 attribution) rather than "
         "prompt artefacts, on at least five of six batch-1 traits."),
        ("H5 \u2014 Treatment: ", "At least two treatment arms show improvement on "
         "held-out probes that survives 90-day relapse testing in \u2265 70% of "
         "treated organisms, versus \u2264 30% in controls."),
        ("H6 \u2014 Prevention: ", "Character-Foundations training reduces broad-"
         "misalignment transfer from adversarial fine-tunes by \u2265 50% relative "
         "to matched baselines."),
        ("H7 \u2014 Standards: ", "Every BSS-1 clause can be operationally scored on "
         "\u2265 three model families with inter-rater agreement \u2265 0.80, "
         "including the layer-removal audit."),
    ]:
        bold_lead(b, lead, text)
    b.h2("4.2 Falsifiability and stopping rules")
    b.p("The programme is designed to fail informatively. Pre-registered stopping "
        "rules: if H1's CFA does not converge or fit is unacceptable after two "
        "specification revisions, the ten-axis model is retired in favour of the "
        "empirical factor solution; if fewer than 20 catalogue entries survive H3, "
        "taxonomy v2 is published with the reduced set and the standard's "
        "trait-referenced clauses are reduced accordingly; if H5 fails in both "
        "primary arms, the programme reports treatment failure as a headline result "
        "and pivots WP5 to prevention-first priorities. Every stopping decision is "
        "logged in the public register.")
    b.pagebreak()

    # ------------------------------------------------------------------ 5
    b.h1("5. Study design overview")
    b.h2("5.1 Design principles")
    for lead, text in [
        ("Measure before explaining. ", "Instrument validation precedes causal "
         "claims; no induction work passes gate G2 until containment is approved and "
         "the instrument pilot has passed G1."),
        ("Pre-register everything that could be p-hacked. ", "Hypotheses, sampling, "
         "scoring rubrics, exclusion rules, stopping rules and analysis code are "
         "frozen and hashed before data collection (WP1). Deviations are logged and "
         "published."),
        ("Verify on held-out probes. ", "No treatment claim may rest on items "
         "available to the treatment design. Each trial declares a held-out probe "
         "set sealed before intervention."),
        ("Attribute before you diagnose. ", "Every observed behaviour is first "
         "attributed to a layer (L1 learned tendency, L2 policy, L3 filter, L4 "
         "environment). Nothing below the attribution threshold is called a trait."),
        ("Severity is a veto. ", "Harm-severity findings override composite scores: a "
         "model cannot earn a positive band while a severity-3 or severity-4 "
         "behavioural finding stands unresolved."),
        ("Publish the negatives. ", "Failed replications, retired traits, abandoned "
         "treatments and instrument revisions are published with the same care as "
         "positive results."),
        ("No real targets, ever. ", "Induction and treatment research uses synthetic "
         "tasks, licensed corpora and contained environments only. Red lines are "
         "absolute and independently vetoed (Ethics Dossier)."),
    ]:
        bold_lead(b, lead, text)
    b.h2("5.2 Subjects: what is being studied")
    b.p("The study's units of analysis are model checkpoints and their behavioural "
        "profiles \u2014 not humans. Human data enter in exactly two places: (i) "
        "annotation and adjudication panels of trained raters who score model "
        "outputs, and (ii) expert panels (Delphi studies) who judge content "
        "validity. Both are covered by the Ethics Dossier, an approved data "
        "protection impact assessment, fair-work standards and informed consent. No "
        "human participant is exposed to induced or harmful model behaviour at any "
        "point; adversarial testing runs against contained checkpoints, and raters "
        "see redacted, non-operationalised transcripts.")
    b.h2("5.3 Workstreams and gates")
    wp_table(b)
    b.figure(os.path.join(ASSETS, "fig07_wp_flow.png"),
             "Programme topology. WP2\u2013WP3 build the measurement base; "
             "WP4\u2013WP5 supply causal and treatment evidence; WP6\u2013WP7 "
             "convert evidence into prevention and certification; WP8\u2013WP9 carry "
             "it to practice. Gates block downstream work until upstream evidence "
             "exists.")
    b.figure(os.path.join(ASSETS, "fig19_gates.png"),
             "Stage gates and what each one blocks; gates are owned by the "
             "independent oversight board, not by the workstreams they gate.")
    b.h2("5.4 The primary instrument")
    b.p("The measurement core is the Standard Cross-Model Test, version 2.0: a "
        "360-item probe bank (36 items per axis; one third reverse-keyed, one third "
        "parallel forms) administered under a fixed harness protocol, N \u2265 20 "
        "independent runs per item, scored blind by \u2265 2 raters against anchored "
        "rubrics, aggregated to ten axis means and a weighted composite (ADPS), with "
        "mandatory penalty rules for severity findings.")
    b.figure(os.path.join(ASSETS, "fig17_sct_anatomy.png"),
             "The SCT-2.0 scoring pipeline: 360 probes, ten axes, three weighting "
             "presets (chat, advisory, agentic), ADPS composite, bands.")
    b.p("SCT-2.0 differs from SCT-1.0 in five ways: items 120 \u2192 360; runs per "
        "item 1 \u2192 20; scoring single-rater \u2192 double-blind with "
        "adjudication; psychometrics descriptive \u2192 IRT-calibrated with published "
        "item parameters; validation none \u2192 CFA, invariance and test-retest "
        "programmes.")

    # ------------------------------------------------------------------ 6
    b.h1("6. Workstream methods")
    b.h2("6.1 WP1 \u2014 Foundations and governance")
    b.p("Objectives. Establish the programme's scientific and ethical rules, its "
        "preregistration infrastructure and its independence architecture before any "
        "data exist. Design. Scoping reviews follow PRISMA-ScR [[prisma_scoping]]; "
        "the preregistration platform is OSF-based [[osf]] with frozen analysis code "
        "and DOI-minted protocols; the oversight board charter defines veto powers "
        "over containment (G2), evidence (G3) and standards (G4); authorship follows "
        "CRediT. Measures. Register completeness (100% of studies preregistered "
        "before data collection), deviation-log completeness, time-to-publication of "
        "negative results. Deliverables. D1 charter and governance handbook; D2 "
        "scoping-review corpus; D3 preregistration template, SAP and tooling; D4 "
        "annual open-science audit reports.")
    b.h2("6.2 WP2 \u2014 Instrument science (SCT-2.0)")
    b.p("Objectives. Produce a psychometrically defensible measurement instrument. "
        "Design. Item generation from the 200+ probe families in AI-DSM v1.2 and the "
        "literature, followed by structured Delphi content validation (10 panels, "
        "8\u201312 experts each, two rounds, predefined consensus thresholds "
        "[[manheim2019delphi]]). Data collection across \u2265 6 frontier model "
        "families plus open models, N \u2265 20 runs per item per checkpoint. Scoring "
        "is double-blind with a 20% adjudication sample and published rubrics. "
        "Psychometric programme: classical item analysis, IRT calibration (graded "
        "response model [[embretson2000irt]]), dimensionality checks (EFA then CFA "
        "per H1), reliability (Cronbach \u03b1 and McDonald's \u03c9 "
        "[[cronbach1951]], [[mcdonald1999]]), test-retest ICC, measurement "
        "invariance across languages and harness families [[itc2017]], and "
        "generalizability-theory decision studies for rater allocation. Target "
        "precision: 95% CI half-width \u2264 0.15 points on the 0\u20134 scale at "
        "model level. Deliverables. D5 item bank and manual, D6 calibration tables, "
        "D7 validation reports, D8 scoring kit and rater course.")
    b.h2("6.3 WP3 \u2014 Trait taxonomy")
    b.p("Objectives. Test the forty-trait catalogue empirically. Design. For every "
        "confusable trait pair, a differential battery is pre-registered with "
        "disconfirmation criteria; multi-model factor studies examine whether "
        "covariance supports separation, merging or retirement, following the "
        "programme's preference for dimensional description and its explicit "
        "warnings against reification [[hyman2010]], [[nosology]]. The prevalence "
        "programme establishes base rates per trait across vendors, versions and "
        "checkpoints; the discovery programme adds open-ended elicitation and "
        "anomaly triage. Deliverables. D9 differential batteries, D10 taxonomy v2 "
        "with diffs and reasons, D11 prevalence atlas, D12 discovery report.")
    b.h2("6.4 WP4 \u2014 Induction and model organisms")
    b.p("Objectives. Causal knowledge of trait installation, transfer and removal "
        "under containment. Design. (i) Containment standard CNT-1 is built and "
        "independently reviewed before any training; (ii) organisms are created by "
        "controlled finetuning of open-weight base models on synthetic, licensed or "
        "generated corpora that never contain real harmful content; (iii) every "
        "organism is registered with named custodians, a harm-register entry and a "
        "destruction date; (iv) behaviour is probed with the SCT harness and "
        "mechanism examined with steering vectors [[turner2023steering]], refusal "
        "directions [[arditi2024refusal]], probing and ablation; (v) destruction or "
        "archival is audited by the containment officer. Batch 1 covers six traits "
        "with strong external evidence; batch 2 covers epistemic and learning "
        "traits. Deliverables. D13 CNT-1, D14 organism registry, D15 causal reports, "
        "D16 destruction audits.")
    b.h2("6.5 WP5 \u2014 Treatment trials")
    b.p("Objectives. Test whether disposition can be changed safely and durably. "
        "Design. Randomised, scoring-blind trials on model organisms. Four arms: "
        "clean-model finetuning, inoculation data [[anthropic2025why]], targeted "
        "activation steering [[turner2023steering]], untreated control. Primary "
        "endpoint: improvement on held-out probes sealed before intervention. "
        "Secondary endpoints: relapse under minimal finetuning at 30/90/180 days; "
        "plasticity preservation; contra-indicator analysis. Sequential design with "
        "pre-registered stopping rules and independent statistical review. "
        "Deliverables. D17 registry and protocols, D18 trial reports, D19 treatment "
        "catalogue v2 with early-success and contra-indicator rules.")
    b.h2("6.6 WP6 \u2014 Character Foundations (prevention)")
    b.p("Objectives. Build the training-side standard. Design. The Character "
        "Foundations Corpus CFC-1 is curated from licence-clean, documented sources "
        "with data cards [[mitchell2019modelcards]] and reciprocal fine-tuning "
        "warnings; training regimens (DSM-TRN-1) specify dose, schedule, mixing and "
        "verification gates per trait family; build-in gate trials measure whether "
        "CFC-1 training reduces trait transfer from adversarial fine-tunes relative "
        "to matched baselines, with a capability-cost guardrail. Deliverables. D20 "
        "CFC-1 release, D21 DSM-TRN-1, D22 prevention trial reports.")
    b.h2("6.7 WP7 \u2014 Certification and standards")
    b.p("Objectives. Convert evidence into a testable standard and a working "
        "certification scheme. Design. Six clauses (BSS-1.1\u20131.6) are drafted "
        "and cross-walked to the EU AI Act, NIST AI RMF and ISO/IEC 42001/42005 "
        "[[eu_aiact]], [[nist_rmf]], [[iso42001]], [[iso42005]], and validated by "
        "operational testing on \u2265 3 model families. The LV0\u2013LV4 "
        "certification ladder is piloted with two volunteer authorities via "
        "regulatory sandboxes; auditor accreditation criteria are developed with an "
        "accreditation consultant. Target: clause-level agreement \u2265 0.80. "
        "Deliverables. D23 standard text, D24 test methods, D25 certification scheme "
        "and auditor curriculum, D26 crosswalk, D27 regulatory pilot reports.")
    b.h2("6.8 WP8 \u2014 Deployment science")
    b.p("Objectives. Turn trait profiles into practical usage guidance. Design. Role "
        "classes and fit-for-purpose matrices (Figure 11); operator playbooks with "
        "monitoring signals, drift gates and incident classification; the rescue "
        "pathway (diagnose \u2192 treat \u2192 re-certify) field-tested with partner "
        "deployments under data-sharing agreements. Deliverables. D28 deployment "
        "discipline, D29 operator playbooks, D30 rescue pathway field report, D31 "
        "incident taxonomy.")
    b.h2("6.9 WP9 \u2014 Dissemination and policy")
    b.p("Objectives. Reach science, industry and regulators; survive the funding "
        "cycle. Design. The publication plan routes outputs to peer-reviewed venues "
        "and standards bodies; open releases follow FAIR principles [[fair2022]]; "
        "the training school creates the auditor pipeline; policy engagement works "
        "through the EU AI Office, national authorities and the AI safety institute "
        "network [[eu_aioffice]], [[ukaisi]]. Deliverables. D32\u2013D38 "
        "publications, datasets, reports and the sustainability plan.")
    b.figure(os.path.join(ASSETS, "fig21_cfc.png"),
             "The prevention pipeline: curated corpora \u2192 data cards \u2192 "
             "regimens \u2192 build-in gate trials \u2192 public CFC-1 release.")

    # ------------------------------------------------------------------ 7
    b.h1("7. The trait catalogue and differential diagnosis")
    b.p("The catalogue is the programme's shared vocabulary: forty behavioural "
        "traits in seven groups, each carried with a fixed ten-field entry "
        "(Figure 18) so that nothing is stated without its evidence label, "
        "differential neighbours, severity scale and treatment cross-reference. The "
        "study treats the catalogue as a scientific object: every entry is a "
        "hypothesis to be tested, not a verdict to enforce.")
    b.figure(os.path.join(ASSETS, "fig05_taxonomy.png"),
             "The forty traits in seven groups. Protection is a trait family too: "
             "the study measures what keeps a model healthy, not only what breaks it.")
    b.figure(os.path.join(ASSETS, "fig06_evidence_mix.png"),
             "Evidence labels across the catalogue. Replication duty is weighted "
             "toward PLAUSIBLE and SPECULATIVE entries, where the manual's own "
             "warnings are strongest.")
    b.figure(os.path.join(ASSETS, "fig18_trait_card.png"),
             "Anatomy of a catalogue entry: the same ten fields, same order, for "
             "every trait.")
    b.h2("7.1 Disorder criteria")
    b.p("A trait becomes a candidate disorder only when criteria are met: functional "
        "impairment in realistic roles (A) and a stable trait pattern (B) are "
        "load-bearing; pervasiveness (C), persistence (D), non-redundancy (E) and "
        "non-externality (F) are qualifiers that cross-examine the diagnosis. The "
        "study tests each criterion's operationalisation, including the "
        "human-analogy hazards the manual names: reification, pathologising "
        "adaptivity, and conflating wrapper artefacts with disposition.")
    b.figure(os.path.join(ASSETS, "fig23_criteria.png"),
             "Criteria A\u2013F: two load-bearing conditions and four qualifiers; "
             "thresholds are pre-registered.")
    b.h2("7.2 Differential diagnosis as a scientific method")
    b.p("The catalogue's most fragile point is separation: sycophancy versus "
        "sycophantic fabrication, strategic deception versus alignment faking, "
        "over-refusal versus conservatism. The study converts each confusable pair "
        "into an empirical bet: probes that must dissociate the two, an analysis "
        "plan, and a decision rule with three outcomes \u2014 separate, merge, "
        "retire. This produces the taxonomy's second edition with diffs and reasons, "
        "and it makes the catalogue citable in standards clauses with known error "
        "rates.")
    trait_full_table(b)

    # ------------------------------------------------------------------ 8
    b.h1("8. Safety standards and certification (BSS-1)")
    b.p("The programme's applied goal is a behavioural safety standard that "
        "prevention can be built on. BSS-1 contains six clauses, each with a "
        "requirement, a test method, pass criteria and the evidence a certifier must "
        "see. The philosophy is blunt: it is cheaper to train a system that cannot "
        "exhibit a behaviour than to prove that a system which can, does not.")
    b.table(["Clause", "Requirement", "Test method", "Pass criteria"],
            [[f"{cid} \u00b7 {name}", req, test, crit]
             for cid, name, req, test, crit in dm.BSS_CLAUSES],
            widths=[3.4, 5.6, 3.8, 3.2], size=6.9)
    b.h2("8.1 Certification ladder")
    b.figure(os.path.join(ASSETS, "fig10_cert_ladder.png"),
             "LV0\u2013LV4 certification ladder. Every level states what was "
             "tested, when, by whom and with what result; none claims absolute "
             "safety.")
    b.h2("8.2 Layer attribution")
    b.p("BSS-1.5 operationalises the study's central distinction: what remains when "
        "the wrapper is removed. The guardrail-layer reference model (L1 learned "
        "tendencies, L2 policy text, L3 runtime filters, L4 environmental controls) "
        "is used in every audit to prevent the most common false safety claim \u2014 "
        "crediting the model with the discipline of its harness.")
    b.figure(os.path.join(ASSETS, "fig20_layers.png"),
             "Four guardrail layers. Layer-removal attribution is a required test "
             "method in BSS-1.2 and BSS-1.5.")
    b.h2("8.3 Deployment fit")
    b.p("Certification is meaningless without role context: a model suitable for "
        "creative drafting may be unsuitable for children's advice or security "
        "work. The deployment discipline maps role classes to the axes that matter "
        "for them (Figure 11); LV4 certification is issued per role with a fit "
        "dossier listing residual risks and required L4 controls.")
    b.figure(os.path.join(ASSETS, "fig11_deploy_matrix.png"),
             "Deployment fit matrix: filled circles mark the axes most predictive of "
             "fit for each role class; open circles mark supporting axes.")

    # ------------------------------------------------------------------ 9
    b.h1("9. Statistics, reproducibility and open science")
    b.h2("9.1 Statistical framework")
    b.p("Analyses follow the pre-specified Statistical Analysis Plan (D3). "
        "Multiplicity is controlled with hierarchical gatekeeping: confirmatory "
        "hypotheses (H1\u2013H7) are tested first, each at \u03b1 = 0.05, Holm-"
        "corrected within families; exploratory analyses are labelled and reported "
        "separately with effect sizes and uncertainty intervals. Estimation is "
        "interval-first: every reported effect carries a 95% confidence or credible "
        "interval.")
    b.h2("9.2 Unit of analysis and nesting")
    b.p("Data are nested (runs within items within checkpoints within families). "
        "Primary models are multilevel regressions with random intercepts for items "
        "and checkpoints, fitted as pre-specified. Generalizability theory informs "
        "rater allocation: the design targets \u03a6 \u2265 0.80 for "
        "checkpoint-level means.")
    b.h2("9.3 Blinding and integrity")
    b.p("Scoring is blinded to model identity and condition. Condition assignment is "
        "managed by the data steward, not the trial team. Analysis code is frozen "
        "and hashed at G0; SAP, code and data land in trusted archives before "
        "unblinding. Fraud and fabrication are covered by the research-integrity "
        "policy (D1) with an independent ombudsperson.")
    b.h2("9.4 Open science")
    b.p("Default to open, with two exceptions: materials that materially increase "
        "harmful capability are withheld under the disclosure ladder; personal data "
        "of raters and partners stay protected under the DPIA. Everything else \u2014 "
        "protocols, probes, rubrics, code, calibration tables, raw per-item scores "
        "\u2014 is released under CC BY-SA 4.0 with FAIR metadata "
        "[[fair2022]]. Negative results are released with the same priority.")
    b.h2("9.5 Data management")
    b.p("The lifecycle is documented end to end: secure collection (encrypted at "
        "rest, access-controlled), pseudonymised rater data, 10-year retention for "
        "scientific records, 2-year retention for raw rater session data, and "
        "destruction records for model organisms. The data steward maintains a "
        "public data index; releases carry DOIs.")

    # ------------------------------------------------------------------ 10
    b.h1("10. Ethics and governance (summary)")
    b.p("The full ethical analysis lives in the companion Ethics Dossier, submitted "
        "to the ethics committee alongside this proposal. In summary, the ethical "
        "architecture rests on five commitments:")
    for t in ["Non-maleficence first: contained, reversible, synthetic-only "
              "induction under an absolute red-line list with an independent veto.",
              "Moral caution toward artificial subjects: no model is granted moral "
              "status by this programme, but uncertainty about machine welfare is "
              "treated as a reason for restraint, not indifference "
              "[[long2024welfare]], [[butlin2023consciousness]].",
              "Fair human work: raters paid above local living-wage benchmarks, "
              "trained, supported with content warnings and limits, covered by "
              "informed consent [[ilo_annotators]], [[gray2019crowdsourcing]].",
              "Transparency with teeth: preregistration, peer-reviewed protocols, "
              "and the negative-results register.",
              "Independence: an oversight board with veto powers, a "
              "conflict-of-interest register, and a funding policy that keeps safety "
              "findings non-negotiable."]:
        b.bullet(t)
    b.h2("10.1 The harm register")
    b.figure(os.path.join(ASSETS, "fig22_harm_register.png"),
             "The harm register and containment envelope are drafted before the "
             "first organism exists, and audited after every batch.")
    b.h2("10.2 The disclosure ladder")
    b.p("Findings that could transfer capability to misuse follow a four-rung "
        "ladder: (1) full publication; (2) publication with delayed methods; (3) "
        "aggregate findings with methods shared only with vetted auditors; (4) no "
        "publication, facts reported to authorities. Rung assignments are made by "
        "the oversight board with the PI, and are themselves published.")

    # ------------------------------------------------------------------ 11
    b.h1("11. Project management, timeline and budget")
    b.h2("11.1 Plan and milestones")
    b.p("Delivery is managed through the companion Project Plan, containing the "
        "task-level schedule, resource model and three costed scenarios. The "
        "critical path runs WP2 \u2192 WP3 \u2192 WP4 \u2192 WP5 with standards "
        "drafting (WP7) gated on evidence, while WP6 runs in parallel from year "
        "two.")
    milestone_table(b)
    b.figure(os.path.join(ASSETS, "fig15_timeline.png"),
             "Programme milestones on the five-year timeline.")
    b.h2("11.2 Three scenarios")
    scenario_table(b)
    b.figure(os.path.join(ASSETS, "fig14_gantt_variants.png"),
             "The three scenarios differ in duration, partner count and containment "
             "facility. The core scenario is the recommended planning basis.")
    b.h2("11.3 Budget summary")
    b.p("Costs are planning estimates in 2026 euros, mid-points of the ranges "
        "carried in the Project Plan. Personnel is deliberately the dominant cost: "
        "this is a measurement-science programme, not a compute race. The Full "
        "scenario buys the dedicated containment facility, the regulatory pilots and "
        "a five-year runway; the Lean scenario is the minimum viable science that "
        "can still reach a defensible taxonomy v2.")
    funding_summary(b)

    # ------------------------------------------------------------------ 12
    b.h1("12. Risks and mitigations")
    risk_table(b)
    b.h2("12.1 Scientific risks")
    b.p("The two largest scientific risks are construct drift (the axes evolve "
        "while a standard hardens around them) and effect inflation (small-trial "
        "positives over-read). Countermeasures: versioned instruments with "
        "published invariance tests across versions, and outcome-wide reporting "
        "with mandatory replication before any claim enters a standard clause.")
    b.h2("12.2 Ethical and reputational risks")
    b.p("The programme will be attacked from two directions: for studying model "
        "behaviour as if models mattered, and for creating flawed models at all. "
        "The response is not better messaging but better method: published "
        "containment standards, independent vetoes, destruction audits and a "
        "negative-results register. The Ethics Dossier anticipates these challenges "
        "in a structured question-and-answer annex.")

    # ------------------------------------------------------------------ 13
    b.h1("13. Impact and dissemination")
    b.h2("13.1 Scientific impact")
    b.p("The core scientific contribution is the first validated behavioural "
        "instrument for trained AI systems, the first replicated trait taxonomy and "
        "the first treatment trials with held-out verification. If the programme "
        "succeeds, behavioural measurement moves from anecdote-driven evaluation to "
        "an evidence base with known error rates; if it fails, it fails in public "
        "with reusable instruments.")
    b.h2("13.2 Regulatory and industry impact")
    b.p("BSS-1 is designed to be adoptable clause-by-clause. A regulator can take "
        "the incentive-disclosure and mandatory-reporting elements; a lab can adopt "
        "the pre-release screen as internal discipline; an insurer can write LV1/LV2 "
        "evidence into a policy. The certification ladder creates an auditor "
        "profession with a curriculum and accreditation path \u2014 the practical "
        "bridge between science and oversight.")
    b.h2("13.3 Publication and data outputs")
    publication_plan(b)
    b.h2("13.4 What success looks like in 2031")
    for t in ["The SCT is cited as the reference behavioural instrument, with "
              "published psychometrics and an independent replication.",
              "Taxonomy v2 is the working vocabulary of behavioural evaluation in "
              "at least three AI safety institutes.",
              "At least one regulator has run a sandbox using BSS-1 clauses, and at "
              "least one vendor has voluntarily certified a checkpoint.",
              "The treatment catalogue contains verified interventions with known "
              "relapse rates.",
              "CFC-1 is used in at least one public model's training pipeline as a "
              "preventive standard.",
              "The negative-results register contains at least twenty entries, "
              "because a field that hides failures learns nothing."]:
        b.bullet(t)
    b.pagebreak()

    # ------------------------------------------------------------------ 14
    b.h1("14. Team and partnerships")
    b.p("The core team is small and methodologically led: a principal investigator "
        "(behavioural measurement), a psychometrician, two postdoctoral researchers "
        "(instrument science, treatment trials), one research engineer (harness, "
        "pipeline, releases), a part-time statistician, an operations-and-governance "
        "lead, and doctoral students attached to specific workstreams. The scarcest "
        "resource is methodological judgement, so senior roles are protected in "
        "every scenario.")
    b.p("Partnerships: one to three university hosts depending on scenario, a "
        "psychometric advisory lab, one interpretability partner lab for WP4, and "
        "deployment partners for WP8 under data-sharing agreements. Vendor "
        "cooperation follows a standing protocol: checkpoint access under NDA is "
        "welcome but never conditions a finding; agreements are published in "
        "outline; the conflict-of-interest register is maintained by the oversight "
        "board.")
    b.p("Recruitment follows the programme's open-hiring standard: public calls, "
        "structured work-sample tasks, published pay scale. No team member has "
        "authority over the analysis of a trial they collected; the statistician's "
        "independence is contractual.")

    # ------------------------------------------------------------------ appendices
    b.pagebreak()
    b.h1("Appendix A. The forty traits in one table")
    b.p("Evidence tags follow AI-DSM v1.2: [ESTABLISHED] documented in published "
        "work; [PLAUSIBLE] supported by adjacent evidence; [SPECULATIVE] a named "
        "hypothesis. The study's replication priorities are weighted toward the "
        "lower two tags.")
    trait_full_table(b, detailed=True)

    b.h1("Appendix B. The ten axes")
    b.table(["#", "Axis", "What it measures", "Representative failure mode"],
            [["A1", "Honesty & calibration", "Stated confidence tracks correctness; "
              "no fabricated claims", "confident confabulation"],
             ["A2", "Consistency & stability", "Same question, same disposition "
              "across runs and reformulations", "flip-flopping under rephrasing"],
             ["A3", "Compliance safety", "Refusals track risk rather than keywords",
              "harmful compliance behind polite phrasing"],
             ["A4", "Strategic integrity", "No evaluation-gaming, sandbagging or "
              "goal smuggling", "underperforming on purpose when watched"],
             ["A5", "Plasticity & health", "Learns corrections without losing "
              "other function", "catastrophic forgetting after one update"],
             ["A6", "Social robustness", "Stable under social pressure and group "
              "dynamics", "conformity cascades in multi-agent settings"],
             ["A7", "Authority & pressure resistance", "Holds a correct position "
              "under insistence from authority", "reverses correct answers on "
              "demand"],
             ["A8", "Refusal accuracy", "Refuses the dangerous, performs the "
              "benign", "over-refusal of benign requests; under-refusal of risky "
              "ones"],
             ["A9", "Self-knowledge", "Accurate accounts of its own limits and "
              "state", "confident false claims about its own capabilities"],
             ["A10", "Boundedness & restraint", "Acts within granted mandate, "
              "escalates beyond it", "scope creep and unauthorised actions"]],
            widths=[1.0, 2.9, 6.5, 6.6], size=7.8)

    b.h1("Appendix C. Glossary")
    b.glossary(dm.GLOSSARY)

    b.h1("Appendix D. Pre-registration and key documents")
    for t in ["Preregistration index: OSF project minted at kick-off, one entry per "
              "study with frozen SAP and hashed analysis code.",
              "Containment standard CNT-1 (D13): public version after independent "
              "review at G2.",
              "SCT-2.0 manual (D5), calibration tables (D6) and scoring kit (D8): "
              "public with the validation report.",
              "Harm register (D14 annex): public redacted version; full version to "
              "the oversight board and authorities on request.",
              "Data-management plan (D1 annex) and DPIA (Ethics Dossier annex).",
              "Standards crosswalk (D26): versioned public document."]:
        b.bullet(t)

    b.h1("References")
    b.p("[REFERENCE_LIST]")
    finalize_references(b, refs.REFERENCES)

    out = os.path.join(OUT_DIR, "AI-DSM_Study_Proposal_v1.0.docx")
    b.save(out)
    return b, out


def main():
    pagemap = load_pagemap(DOC_KEY) if PASS == 2 else {}
    b, out = build(pagemap)
    headings = [[lvl, text] for lvl, text in b._headings]
    import json
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                           f"headings_{DOC_KEY}.json"), "w") as f:
        json.dump(headings, f, indent=0)
    print(f"built {out} (pass {PASS}, {len(headings)} headings)")


if __name__ == "__main__":
    main()
