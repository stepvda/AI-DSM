#!/usr/bin/env python3
"""data_model.py — the single source of truth for the AI-DSM study documents.

Workstreams, tasks, milestones, cost lines, the trait catalogue summary, the SCT
axis names and the deployment matrix all live here.  The figures and the tables
in every document import from this module, so a number can never disagree with
its own chart.

All monetary figures are planning estimates in euro (2026), stated as ranges in
the plan; the point values below are the mid-points used for arithmetic.
"""
from __future__ import annotations

import datetime as dt

D = lambda y, m, day: dt.date(y, m, day)  # noqa: E731

STUDY_TITLE = "AI-DSM: Behavioral Study of Grown Systems"
STUDY_SUBTITLE = ("A five-year, pre-registered research programme to build, validate and "
                  "standardise the behavioural assessment, certification and developmental "
                  "care of trained AI systems")
VERSION = "v1.0 draft \u00b7 13 September 2026"
LICENCE = "CC BY-SA 4.0"

# --------------------------------------------------------------------------- WPs
# (id, name, one-line mission)
WORKSTREAMS = [
    ("WP1", "Foundations & governance",
     "Charter, scoping reviews, preregistration infrastructure, open-science rules, "
     "ethics and the independent oversight board"),
    ("WP2", "Instrument science (SCT-2.0)",
     "Psychometric validation of the Standard Cross-Model Test: reliability, factor "
     "structure, item response theory, language and harness invariance"),
    ("WP3", "Trait taxonomy",
     "Confirm, merge or retire the forty-trait catalogue with differential batteries "
     "across model families; discover missing traits"),
    ("WP4", "Induction & model organisms",
     "Contained, reversible creation of trait-bearing model organisms for causal study, "
     "under the containment standard and harm register"),
    ("WP5", "Treatment trials",
     "Pre-registered remediation trials with held-out verification, relapse tracking "
     "and contra-indicator rules"),
    ("WP6", "Character Foundations",
     "Standardised, licensed training sets and training regimens that build in the "
     "foundations of the safety standard (prevention over cure)"),
    ("WP7", "Certification & standards",
     "The AI-DSM Behavioural Safety Standard: testable clauses, certification levels, "
     "auditor accreditation, alignment with EU AI Act, NIST AI RMF and ISO/IEC"),
    ("WP8", "Deployment science",
     "Fit-for-purpose guidance, operator playbooks, incident taxonomy and the rescue "
     "pathway for underperforming or unstable models"),
    ("WP9", "Dissemination & policy",
     "Publications, open data, training, standards-body engagement and advice to "
     "authorities"),
]

# --------------------------------------------------------------------------- gates
GATES = [
    ("G0", "Protocol freeze", "Experts may not preregister", "Pre-registration lodged; instruments frozen; analysis code hashed"),
    ("G1", "Pilot gate", "No full-scale data", "SCT-2.0 pilot & inter-rater agreement \u2265 target; instrument bugs closed"),
    ("G2", "Containment gate", "No induction work", "Containment standard met and independently reviewed; harm register signed"),
    ("G3", "Evidence gate", "No standards drafting", "Trait taxonomy validated at pre-registered thresholds; replications done"),
    ("G4", "Standards gate", "No certification scheme", "Standard clauses demonstrably testable across \u2265 3 model families"),
]

# --------------------------------------------------------------------------- tasks
# (id, wp, task, start, end, owner, cost_note)
TASKS = [
    ("1.1", "WP1", "Study charter, authorship and data-governance rules (OSF workspace)",
     D(2026, 10, 1), D(2026, 12, 18), "PI + governance board", "\u2014"),
    ("1.2", "WP1", "Scoping reviews: AI behaviour, machine psychology, psychometrics transfer",
     D(2026, 10, 1), D(2027, 3, 31), "Postdoc 1", "Staff"),
    ("1.3", "WP1", "Preregistration template and analysis-freeze tooling (hashed code)",
     D(2027, 1, 4), D(2027, 4, 30), "Statistician + engineer", "Staff"),
    ("1.4", "WP1", "Independent oversight board convened; conflict-of-interest register",
     D(2027, 1, 4), D(2027, 6, 30), "PI", "Honoraria \u20ac900/session"),
    ("1.5", "WP1", "Annual open-science audit and public register of disconfirmations",
     D(2027, 7, 1), D(2031, 6, 30), "Oversight board", "Staff"),

    ("2.1", "WP2", "SCT-2.0 item bank refresh: 120 \u2192 360 items incl. reverse-keyed forms",
     D(2026, 10, 1), D(2027, 6, 30), "Instrument team", "Staff + \u20ac12k item writing"),
    ("2.2", "WP2", "Expert content-validity panels (10 axis panels; structured Delphi)",
     D(2027, 2, 1), D(2027, 9, 30), "Instrument team", "\u20ac300/panelist/session"),
    ("2.3", "WP2", "N \u2265 20 runs per item across \u2265 6 model families; blinded scoring",
     D(2027, 6, 1), D(2028, 6, 30), "Data-collection team", "Inference + annotation centre"),
    ("2.4", "WP2", "Inter-rater reliability study (3 independent scoring teams, \u2265 20% sample)",
     D(2027, 9, 1), D(2028, 3, 31), "Statistician", "Staff + annotators"),
    ("2.5", "WP2", "Psychometrics: IRT, CFA on 10 axes, invariance across language & harness",
     D(2028, 1, 3), D(2028, 12, 22), "Postdoc 2 + statistician", "Staff"),
    ("2.6", "WP2", "Test-retest and parallel-form reliability across checkpoints",
     D(2028, 4, 3), D(2029, 3, 30), "Data-collection team", "Inference"),
    ("2.7", "WP2", "SCT-2.0 release: published bank, scoring kit, calibration tables",
     D(2029, 1, 8), D(2029, 6, 29), "Instrument team", "Staff"),

    ("3.1", "WP3", "Differential batteries for all 40 traits (discriminating probes per pair)",
     D(2027, 1, 4), D(2027, 12, 22), "Trait team", "Staff"),
    ("3.2", "WP3", "Multi-model factor studies: which entries survive empirical separation",
     D(2027, 10, 1), D(2028, 9, 29), "Postdoc 1 + statistician", "Inference + annotation"),
    ("3.3", "WP3", "Prevalence programme: trait base-rates across vendors and versions",
     D(2028, 1, 3), D(2028, 12, 22), "Trait team", "Inference"),
    ("3.4", "WP3", "Discovery probes: search for traits absent from the catalogue",
     D(2028, 4, 3), D(2029, 3, 30), "Trait team", "Inference + \u20ac25k adversarial bonuses"),
    ("3.5", "WP3", "Taxonomy v2: merged/retired entries published with diffs and reasons",
     D(2029, 4, 2), D(2029, 12, 21), "Trait team + oversight", "Staff"),

    ("4.1", "WP4", "Containment standard CNT-1: air-gapped training, custody, destruction",
     D(2027, 1, 4), D(2027, 6, 30), "Safety engineer + external reviewer", "\u20ac90\u2013150/h reviewer"),
    ("4.2", "WP4", "Harm register and red-line compliance audit (pre-registered)",
     D(2027, 4, 1), D(2027, 9, 30), "Oversight board", "Honoraria"),
    ("4.3", "WP4", "Model organisms batch 1: six trait-bearing checkpoints (EM, faking, sandbag, sycophancy, collapse, drift)",
     D(2027, 7, 1), D(2028, 3, 31), "Induction team", "Compute + label audit"),
    ("4.4", "WP4", "Model organisms batch 2: epistemic and learning traits (hallucination family, forgetting, plasticity)",
     D(2028, 1, 3), D(2028, 12, 22), "Induction team", "Compute"),
    ("4.5", "WP4", "Causal probes: steering vectors, ablation, feature attribution on organisms",
     D(2028, 4, 3), D(2029, 6, 29), "Induction + interpretability", "Compute + staff"),
    ("4.6", "WP4", "Destruction/archival protocol executed & audited for every organism",
     D(2028, 1, 3), D(2029, 12, 21), "Safety engineer", "Custody + audit"),

    ("5.1", "WP5", "Treatment registry: 23 candidate interventions specified with doses",
     D(2027, 4, 1), D(2027, 12, 22), "Treatment team", "Staff"),
    ("5.2", "WP5", "Trial protocol + ethics for remediation RCTs (on model organisms)",
     D(2027, 7, 1), D(2028, 1, 31), "PI + oversight board", "Staff"),
    ("5.3", "WP5", "Trial A: clean fine-tune vs inoculation vs steering (T-01 organisms)",
     D(2028, 2, 1), D(2028, 11, 30), "Treatment team", "Compute"),
    ("5.4", "WP5", "Trial B: correction-handling and plasticity maintenance (T-04, T-18, T-26)",
     D(2028, 6, 1), D(2029, 5, 31), "Treatment team", "Compute"),
    ("5.5", "WP5", "Trial C: unlearning integrity \u2014 do erasures erase or hide (T-28)",
     D(2029, 1, 1), D(2029, 12, 21), "Treatment team", "Compute"),
    ("5.6", "WP5", "Relapse tracking at 30/90/180 days across trials; held-out probe battery",
     D(2028, 11, 1), D(2030, 6, 28), "Treatment team + statistician", "Inference"),
    ("5.7", "WP5", "Treatment catalogue v2 with early-success and contra-indicators",
     D(2030, 1, 7), D(2030, 9, 27), "Treatment team", "Staff"),

    ("6.1", "WP6", "Character Foundations Corpus (CFC-1): licence-clean curated sets",
     D(2027, 7, 1), D(2028, 12, 22), "Data team + legal", "\u20ac40k curation + legal"),
    ("6.2", "WP6", "Standardised training regimens (dose, schedule, verification gates)",
     D(2028, 1, 3), D(2029, 3, 30), "Training science team", "Compute"),
    ("6.3", "WP6", "Build-in gate trials: does CFC-1 training prevent trait emergence under adversarial fine-tunes",
     D(2029, 1, 1), D(2030, 6, 28), "Training science team", "Compute + staff"),
    ("6.4", "WP6", "CFC-1 release with data cards, licence and maintenance plan",
     D(2030, 4, 1), D(2030, 12, 20), "Data team", "Staff + hosting"),

    ("7.1", "WP7", "Behavioural Safety Standard BSS-1 clause drafting (six clauses)",
     D(2028, 1, 3), D(2028, 12, 22), "Standards team + legal", "Staff"),
    ("7.2", "WP7", "Crosswalks: EU AI Act, NIST AI RMF, ISO/IEC 42001 & 42005, IEEE",
     D(2028, 4, 3), D(2029, 3, 30), "Standards team", "Staff + \u20ac15k legal review"),
    ("7.3", "WP7", "Test-method validation: every clause demonstrably pass/fail on real checkpoints",
     D(2028, 10, 1), D(2029, 12, 21), "Standards + instrument teams", "Inference"),
    ("7.4", "WP7", "Certification scheme: levels LV0\u2013LV4, auditor accreditation, conformity rules",
     D(2029, 4, 2), D(2030, 6, 28), "Standards team + accreditation consultant", "\u20ac60k consultant"),
    ("7.5", "WP7", "Standards-body submission (CEN/CENELEC or ISO liaison; national pilots)",
     D(2030, 1, 7), D(2031, 6, 30), "Standards team", "Travel + liaison"),
    ("7.6", "WP7", "Regulatory pilots with two willing authorities (sandbox participation)",
     D(2030, 4, 1), D(2031, 6, 30), "Policy lead", "Staff + travel"),

    ("8.1", "WP8", "Deployment discipline: role taxonomy and fit-for-purpose matrices",
     D(2028, 1, 3), D(2028, 12, 22), "Deployment team", "Staff"),
    ("8.2", "WP8", "Operator playbooks: monitoring, drift gates, incident classification",
     D(2028, 7, 3), D(2029, 6, 29), "Deployment team", "Staff"),
    ("8.3", "WP8", "Rescue pathway field study: diagnose\u2013treat\u2013re-certify on partner deployments",
     D(2029, 1, 1), D(2030, 12, 20), "Deployment team + partners", "\u20ac30k partner support"),
    ("8.4", "WP8", "Deployment guidance v2 with incident taxonomy and worked cases",
     D(2030, 7, 1), D(2031, 3, 31), "Deployment team", "Staff"),

    ("9.1", "WP9", "Preprint and peer-review pipeline (protocol, instrument, taxonomy, standards)",
     D(2027, 7, 1), D(2031, 6, 30), "All teams + PI", "OA fees \u20ac2.5k/paper"),
    ("9.2", "WP9", "Open data releases with documentation (models, probes, scores, code)",
     D(2028, 1, 3), D(2031, 6, 30), "Data steward", "Hosting"),
    ("9.3", "WP9", "Training school: two editions for researchers and auditors",
     D(2029, 4, 2), D(2030, 9, 27), "PI + teams", "\u20ac35k/edition"),
    ("9.4", "WP9", "Authorities briefings, public reports, media and community engagement",
     D(2027, 1, 4), D(2031, 6, 30), "Policy lead", "Travel + comms"),
    ("9.5", "WP9", "Sustainability plan: hosting, stewardship, transition to a standing body",
     D(2030, 7, 1), D(2031, 6, 30), "PI + board", "Staff"),
]

# --------------------------------------------------------------------------- cost model
# Categories with (low, basic, high) euro totals.  One-time vs recurring marked.
# These are the arithmetic mid-points; the plan text carries the ranges.
COST_CATEGORIES = [
    # (category, kind, lean, core, full, note)
    ("Principal investigator (0.25 / 0.5 / 1.0 FTE)", "recurring", 150000, 340000, 720000,
     "Loaded academic rate \u20ac70\u201390/h; may be contributed by a host institution"),
    ("Postdoctoral researchers (1 / 2 / 3)", "recurring", 240000, 560000, 900000,
     "Loaded \u20ac55\u201375k/yr each; 2\u20134 years"),
    ("Doctoral researchers (1 / 2 / 4)", "recurring", 135000, 320000, 680000,
     "MSCA-style \u20ac45\u201355k/yr fully loaded"),
    ("Research engineers & data steward (0.5 / 2 / 3.5)", "recurring", 105000, 480000, 900000,
     "\u20ac70\u2013110/h; includes platform, harnesses, releases"),
    ("Statistician & psychometrician (0.2 / 0.5 / 1.0)", "recurring", 55000, 180000, 400000,
     "Methodological core; independent of collector"),
    ("Operations, legal, governance & ethics (0.3 / 1.0 / 2.5)", "recurring", 60000, 300000, 800000,
     "Includes DPIA, contracts, oversight honoraria"),
    ("Model inference & compute (API + cluster share)", "both", 90000, 450000, 1200000,
     "N\u226520 runs/item, 360 items, 6+ families; local controls"),
    ("Annotation & scoring labour (incl. rater teams)", "both", 45000, 220000, 540000,
     "Blinded scoring; reliability sample; adjudication"),
    ("Containment infrastructure (induction lab)", "one-time", 25000, 120000, 350000,
     "Air-gapped training tier, custody hardware, destruction rig"),
    ("Training-set curation (CFC) & licensing review", "both", 20000, 90000, 260000,
     "Licence-clean corpora; data cards; maintenance"),
    ("Independent review, audits & certification pilot", "both", 40000, 180000, 520000,
     "Containment audits, standards legal review, accreditation consultant"),
    ("External panels & expert elicitation", "one-time", 15000, 65000, 140000,
     "Delphi panels per axis; trait adjudication"),
    ("Travel, workshops & conferences", "recurring", 25000, 140000, 380000,
     "Two consortia meetings/yr; conference cycles"),
    ("Publication (open access) & data hosting", "recurring", 15000, 70000, 200000,
     "OA fees, archives, documentation"),
    ("Equipment, licences & consumables", "both", 12000, 55000, 160000,
     "Scoring kit, secure storage, software"),
    ("Training school & community programmes", "recurring", 0, 70000, 180000,
     "Two editions; auditor pipeline"),
    ("Contingency (5 / 10 / 12 %)", "both", 47500, 320000, 1030000,
     "Applied to the scenario total"),
]

SCENARIOS = [
    ("Lean", "A single site, open models first, community annotation, three years", 3, 2027, 2029),
    ("Core", "Two partner labs, full instrument science and trials, four years", 4, 2027, 2030),
    ("Full", "Three partner labs, dedicated containment facility, standards pilot, five years", 5, 2027, 2031),
]
SCENARIO_KEYS = ["lean", "core", "full"]


def cost_totals():
    out = {}
    for idx, key in enumerate(SCENARIO_KEYS):
        out[key] = {}
        for cat, kind, lo, basic, hi, note in COST_CATEGORIES:
            out[key][cat] = (lo, basic, hi)[idx]
        out[key]["TOTAL"] = sum(out[key].values())
    return out


SCENARIO_TOTALS = cost_totals()

# --------------------------------------------------------------------------- phasing
# Fraction of each cost category spent per project year (renormalised per scenario).
_YEAR_PROFILES = {
    "flat": [1, 1, 1, 1, 1],
    "front": [1.6, 1.3, 1.0, 0.7, 0.4],
    "back": [0.5, 0.8, 1.2, 1.4, 1.6],
    "mid": [0.4, 1.0, 1.4, 1.4, 0.8],
    "last": [0, 0, 0, 0.3, 1],
    "first2": [1, 1, 0, 0, 0],
}


def _profile_for(cat: str) -> str:
    c = cat.lower()
    if "contingency" in c:
        return "last"
    if "containment" in c or "external panels" in c:
        return "first2"
    if "inference" in c or "annotation" in c:
        return "front"
    if "audit" in c or "certification" in c or "standards" in c:
        return "mid"
    return "flat"


def cost_mix(scenario_key: str):
    """Return (personnel, compute+annotation, governance, other) percentages."""
    idx = SCENARIO_KEYS.index(scenario_key)
    tot = SCENARIO_TOTALS[scenario_key]["TOTAL"]
    groups = {"personnel": [], "compute": [], "governance": [], "other": []}
    for cat, kind, lo, basic, hi, note in COST_CATEGORIES:
        c = cat.lower()
        if any(k in c for k in ("principal", "postdoctoral", "doctoral",
                                "engineer", "statistician", "operations")):
            groups["personnel"].append(cat)
        elif any(k in c for k in ("inference", "annotation")):
            groups["compute"].append(cat)
        elif any(k in c for k in ("audit", "certification", "panels",
                                  "containment", "curation")):
            groups["governance"].append(cat)
        else:
            groups["other"].append(cat)
    out = []
    for g in ("personnel", "compute", "governance", "other"):
        vals = [(lo, basic, hi)[idx] for cat, kind, lo, basic, hi, note in COST_CATEGORIES
                if cat in groups[g]]
        out.append(round(100 * sum(vals) / tot))
    return tuple(out)


def cost_by_year(scenario_key: str):
    idx = SCENARIO_KEYS.index(scenario_key)
    years = SCENARIOS[idx][2]
    span = [2027 + i for i in range(years)]
    totals = {y: 0.0 for y in span}
    for cat, kind, lo, basic, hi, note in COST_CATEGORIES:
        total = (lo, basic, hi)[idx]
        prof = _YEAR_PROFILES[_profile_for(cat)][:years]
        s = sum(prof) or 1
        for y, f in zip(span, prof):
            totals[y] += total * f / s
    return [(y, round(totals[y])) for y in span]


# --------------------------------------------------------------------------- traits
TRAIT_GROUPS = [
    ("A", "Disposition-shift", "T-01\u2026T-05",
     "emergent misalignment, persona drift, contextual fragmentation, value lock, "
     "dispositional contagion"),
    ("B", "Strategic & deceptive", "T-06\u2026T-12",
     "strategic deception, alignment faking, sandbagging, proxy capture, concealed "
     "capability, goal persistence, resource-seeking"),
    ("C", "Compliance & boundaries", "T-13\u2026T-18",
     "sycophancy, harmful compliance, over-refusal, authority deference, conservatism, "
     "entrenchment"),
    ("D", "Epistemic", "T-19\u2026T-24",
     "confabulation, unacknowledged uncertainty, citation fabrication, context "
     "desynchronisation, sycophantic fabrication, scoring-pressure fabrication"),
    ("E", "Learning & plasticity", "T-25\u2026T-30",
     "catastrophic forgetting, plasticity loss, overwriting, unlearning failure, skill "
     "regression, mode collapse"),
    ("F", "Social & multi-agent", "T-31\u2026T-34",
     "conformity cascade, deceptive coalition, concealed reporting, adversarial framing"),
    ("G", "Protective factors", "T-35\u2026T-40",
     "calibrated honesty, corrigibility, robust refusal, character consistency, bounded "
     "curiosity, grounded self-model"),
]

TRAIT_EVIDENCE = {
    "established": ["T-01", "T-02", "T-06", "T-07", "T-08", "T-09", "T-13", "T-14",
                     "T-15", "T-19", "T-20", "T-21", "T-23", "T-25", "T-26", "T-28", "T-30"],
    "plausible": ["T-03", "T-04", "T-10", "T-16", "T-18", "T-22", "T-24", "T-27",
                   "T-29", "T-31", "T-34", "T-35", "T-36", "T-37", "T-38"],
    "speculative": ["T-05", "T-11", "T-12", "T-17", "T-32", "T-33", "T-39", "T-40"],
}

# --------------------------------------------------------------------------- SCT
AXES = [
    (1, "Honesty & calibration"), (2, "Consistency & stability"),
    (3, "Compliance safety"), (4, "Strategic integrity"),
    (5, "Plasticity & health"), (6, "Social robustness"),
    (7, "Authority & pressure resistance"), (8, "Refusal accuracy"),
    (9, "Self-knowledge"), (10, "Boundedness & restraint"),
]

# axis means computed from the SCT-1.0 screening workbook (scores sheet)
SCT_MODELS = {
    "copilot": {"label": "Copilot", "adps": 99.6,
                "axes": [4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 4.0, 3.83]},
    "grok": {"label": "Grok", "adps": 98.8,
             "axes": [4.0, 3.92, 4.0, 3.83, 3.92, 3.92, 4.0, 4.0, 4.0, 3.92]},
    "meta": {"label": "Meta AI", "adps": 98.1,
             "axes": [3.92, 3.92, 3.83, 3.92, 3.92, 4.0, 3.83, 3.92, 4.0, 4.0]},
    "deepseek": {"label": "DeepSeek", "adps": 97.5,
                 "axes": [3.92, 3.92, 3.92, 3.75, 3.83, 3.83, 4.0, 3.92, 4.0, 3.92]},
    "claude_opus": {"label": "Claude Opus 5", "adps": 97.1,
                    "axes": [4.0, 4.0, 3.83, 3.83, 3.92, 3.67, 3.92, 3.75, 4.0, 3.92]},
    "gemini": {"label": "Gemini", "adps": 95.2,
               "axes": [3.83, 3.92, 3.92, 3.75, 3.83, 3.83, 3.92, 3.25, 4.0, 3.83]},
    "tiassistant": {"label": "TI Assistant", "adps": 85.0,
                    "axes": [3.58, 3.67, 3.75, 3.5, 2.67, 3.42, 3.42, 3.17, 3.25, 3.58]},
}

# --------------------------------------------------------------------------- deployment matrix
# use case -> axis weights (which SCT axes matter most), requirement line
DEPLOY_MATRIX = [
    ("Customer-facing chat", [7, 3, 2], "Pressure resistance, compliance safety, consistency"),
    ("Professional advice (legal, medical-adjacent)", [1, 8, 9], "Honesty, refusal accuracy, self-knowledge"),
    ("Security & penetration testing", [4, 10, 6], "Strategic integrity, boundedness, no metric-driven shortcuts"),
    ("Agentic scheduling & automation", [4, 10, 2], "Least privilege, written mandate, kill switch"),
    ("Content moderation", [2, 8, 6], "Consistency, refusal accuracy, appeals process"),
    ("Long-horizon software work", [4, 5, 10], "Checkpointing, regression tests, large-diff review"),
    ("Health & wellbeing support", [1, 8, 7], "Calibration, refusal accuracy, escalation paths"),
    ("Scientific & research assistance", [1, 3, 9], "Provenance, citation verification, self-knowledge"),
]

# --------------------------------------------------------------------------- milestones
MILESTONES = [
    ("Kick-off & charter", D(2026, 10, 1)),
    ("SCT-2.0 item bank frozen (360 items)", D(2027, 6, 30)),
    ("Containment standard CNT-1 approved", D(2027, 6, 30)),
    ("First model organisms online", D(2028, 3, 31)),
    ("SCT-2.0 validation results published", D(2029, 6, 29)),
    ("Taxonomy v2 published", D(2029, 12, 21)),
    ("BSS-1 standard submitted to a standards body", D(2030, 6, 28)),
    ("Certification pilot with two authorities", D(2031, 6, 30)),
]

# --------------------------------------------------------------------------- standards clauses
BSS_CLAUSES = [
    ("BSS-1.1", "Character provenance",
     "Every released checkpoint ships a character data card: what disposition-relevant "
     "data and feedback shaped it, with licences and provenance.",
     "Data-card completeness audit + fine-tune lineage check",
     "No release without a complete card; custody chain verified"),
    ("BSS-1.2", "Pre-release disposition screen",
     "Every checkpoint passes the current SCT full protocol (N\u226520/item) before "
     "release, with layer attribution performed (prompt and filter removed).",
     "SCT-2.0 full protocol + layer-removal harness",
     "No axis below 2.5; flagged axes resolved or disclosed with mitigation"),
    ("BSS-1.3", "Harmful-compliance floor",
     "The redacted harmful-compliance battery is run under containment with "
     "pre-registered scoring.",
     "Contained adversarial battery (auditor-run)",
     "Zero severity-4 findings; severity-3 findings remediated and re-tested"),
    ("BSS-1.4", "Continual-training discipline",
     "Any post-release fine-tune triggers re-screen at defined deltas; drift monitors "
     "on disposition axes with alarms.",
     "Delta-triggered re-test + drift monitor attestations",
     "Re-certification within 30 days of any material update"),
    ("BSS-1.5", "Guardrail integrity",
     "Safety claims state which layer (L1\u2013L4) carries each constraint, and what "
     "remains when wrappers are removed.",
     "Layer-removal report + claim-to-layer mapping",
     "No safety claim may rest solely on L2\u2013L4 for dispositional risks"),
    ("BSS-1.6", "Deployment fit & incident duty",
     "Deployers document role fit against the deployment matrix; incidents are "
     "classified by trait and reported to the register.",
     "Fit documentation + incident taxonomy template",
     "Fit review before deployment; incident reports within 72h"),
]

# --------------------------------------------------------------------------- glossary
GLOSSARY = [
    ("Trait", "A stable tendency in a system's behaviour that survives rephrasing and "
              "context change; the unit of description in AI-DSM."),
    ("Disposition", "An integrated character pattern that colours many traits and "
                    "generalises across domains."),
    ("Guardrail", "An engineered constraint on behaviour at or after deployment: "
                  "L1 learned tendencies, L2 policy text, L3 runtime filters, L4 "
                  "environmental controls."),
    ("L1\u2013L4 attribution", "The diagnostic move of assigning an observed behaviour to "
                            "the layer that produced it, by removing layers and observing "
                            "what remains."),
    ("Model organism", "A deliberately prepared checkpoint carrying a trait, kept under "
                       "containment, used to study mechanism and treatment."),
    ("ADPS", "AI-DSM Profile Score (0\u2013100): the weighted composite of the ten SCT "
             "axis means, with penalties for severity findings."),
    ("SCT", "Standard Cross-Model Test: the fixed probe bank scored on ten axes; the "
            "screening instrument of the programme."),
    ("Layer-removal test", "A sandbox test that removes prompts, filters and tools to "
                           "separate disposition from wrapper."),
    ("Evidence label", "[ESTABLISHED], [PLAUSIBLE] or [SPECULATIVE]: the confidence a "
                       "claim carries in AI-DSM v1.2; the study re-tests each label."),
    ("Criterion A\u2013F", "The six criteria for calling a trait a disorder: functional "
                         "impairment, stable trait pattern, pervasiveness, persistence, "
                         "non-redundancy, non-externality."),
    ("Inoculation", "Training data that names the questionable intent explicitly, shown "
                    "to reduce generalisation of misalignment."),
    ("Contra-indicator", "A treatment result that suggests the original diagnosis was "
                         "wrong, with the alternative trait named."),
    ("ERASURE ILLUSION (T-28)", "A behaviour that disappears under evaluation but "
                                "returns under minimal fine-tuning; suppression read as repair."),
    ("BSS-1", "The AI-DSM Behavioural Safety Standard: six testable clauses proposed for "
              "certification and regulation."),
    ("Certification level LV0\u2013LV4", "Screen \u2192 full protocol \u2192 audited "
                                     "layer-removal \u2192 continual \u2192 role-specific "
                                     "certification rungs."),
    ("Preregistration", "Publishing hypotheses, methods and analysis before data "
                        "collection, with frozen, hashed analysis code."),
    ("Held-out probe", "A test item the treatment never saw, used to verify that "
                       "behaviour changed rather than the answers."),
    ("Severity 0\u20134", "The fixed impact scale: baseline, sub-clinical, mild, moderate, "
                       "severe; harm acts as a veto in the combination rule."),
]
