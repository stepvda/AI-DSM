#!/usr/bin/env python3
"""data_model.py — the single source of truth for the AI-DSM study documents.

Workstreams, tasks, milestones, cost lines, the trait catalogue summary, the SCT
axis names and the deployment matrix all live here.  The figures and the tables
in every document import from this module, so a number can never disagree with
its own chart.

Version 1.1 of the study documentation set is written against **AI-DSM v1.3**
(15 September 2026): ninety catalogue entries in ten groups (A\u2013J), an evidence
mix of 59 established / 23 plausible / 7 speculative and one entry carrying a
mixed label, and a source registry of 416 items.  Version 1.0 was written against
v1.2 (forty entries, seven groups) and every count in this module has been
re-checked against the v1.3 text.

All monetary figures are planning estimates in euro (2026), stated as ranges in
the plan; the point values below are the mid-points used for arithmetic.  The
catalogue more than doubled between v1.2 and v1.3 and the scenario totals did
not: see COST_BASIS_V11 for the scope decision that keeps them honest.
"""
from __future__ import annotations

import datetime as dt

D = lambda y, m, day: dt.date(y, m, day)  # noqa: E731

STUDY_TITLE = "AI-DSM: Behavioral Study of Grown Systems"
# Re-checked against v1.3 for the v1.1 revision: the subtitle claims a five-year,
# pre-registered programme covering assessment, certification and developmental
# care.  All three still hold at ninety entries: the catalogue grew, the shape of
# the programme did not, so the subtitle is unchanged.
STUDY_SUBTITLE = ("A five-year, pre-registered research programme to build, validate and "
                  "standardise the behavioural assessment, certification and developmental "
                  "care of trained AI systems")
VERSION = "v1.1 draft \u00b7 15 September 2026"
MANUAL_VERSION = "AI-DSM v1.3 \u00b7 15 September 2026"  # the field manual this study operationalises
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
     "Confirm, merge or retire the ninety-entry catalogue with differential batteries "
     "across model families for a pre-registered priority set; discover missing traits"),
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

    ("3.1", "WP3", "Differential batteries for the 46 priority entries (discriminating probes per pair)",
     D(2027, 1, 4), D(2027, 12, 22), "Trait team", "Staff"),
    ("3.2", "WP3", "Multi-model factor studies: which entries survive empirical separation",
     D(2027, 10, 1), D(2028, 9, 29), "Postdoc 1 + statistician", "Inference + annotation"),
    ("3.3", "WP3", "Prevalence programme: trait base-rates across vendors and versions",
     D(2028, 1, 3), D(2028, 12, 22), "Trait team", "Inference"),
    ("3.4", "WP3", "Discovery probes: search for traits absent from the catalogue",
     D(2028, 4, 3), D(2029, 3, 30), "Trait team", "Inference + \u20ac25k adversarial bonuses"),
    ("3.5", "WP3", "Taxonomy v2: all 90 entries adjudicated; merged, retired and untested entries published with diffs and reasons",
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
#
# v1.1 DECISION (catalogue 40 -> 90).  The two lines that carry the differential
# work are "Model inference & compute" and "Annotation & scoring labour".  The
# question put to this revision was whether they still cover the trait-level work
# now that the catalogue has more than doubled.  The options were (a) keep the
# totals and narrow WP3's scope, or (b) raise the lines and let SCENARIO_TOTALS
# move with them.  This module takes option (a), for three reasons, and says so
# in COST_BASIS_V11 so that the plan and the proposal can quote the decision
# rather than paraphrase it:
#   1. The instrument is axis-level.  SCT-2.0 measures ten axis constructs with a
#      360-item bank; ten axes did not become twenty when the catalogue grew, so
#      the WP2 share of both lines is untouched by the growth.
#   2. The trait-level work that these lines fund is differential batteries, and
#      the number of entries that actually need one rose from 40 to 46, not to 90
#      (see WP3_PRIORITY_TRAITS).  Forty-six sits inside the range the v1.0 lines
#      were costed against; the mid-points do not have to move for it.
#   3. Raising the lines would move every published total in the set while the
#      work behind the increase is not yet specified well enough to defend a
#      number.  A total that looks more settled than the plan behind it is the
#      failure mode this documentation set is meant to avoid.
# The cost of option (a) is a real narrowing of WP3, and it is stated wherever the
# totals are quoted rather than buried here.
COST_BASIS_V11 = (
    "Cost basis (v1.1). The catalogue grew from forty entries to ninety between "
    "AI-DSM v1.2 and v1.3; the scenario totals have not grown with it, and that is a "
    "scope decision rather than an oversight. SCT-2.0 remains an axis-level "
    "instrument \u2014 ten axis constructs, a 360-item bank \u2014 so the catalogue's growth "
    "does not change the instrument's cost. The trait-level differential work in WP3 "
    "is funded for a pre-registered priority set of 46 entries: the 31 whose evidence "
    "label is not [ESTABLISHED], plus the 17 entries in the three groups new in v1.3 "
    "(H reasoning and effort, I agentic and tool-use, J relational and influence), "
    "less the two counted in both. Forty-six batteries is within the range the v1.0 "
    "lines were costed against, which carried forty, so the inference and annotation "
    "lines and every scenario total are unchanged. The remaining 44 entries are all "
    "labelled [ESTABLISHED] and all sit in the seven pre-existing groups; they are "
    "covered at axis level by SCT-2.0 and adjudicated against published differential "
    "evidence, and any entry no battery reaches is reported as untested rather than "
    "as separated. Extending full batteries to all ninety would require roughly a "
    "doubling of the WP3 share of the inference and annotation lines \u2014 a planning "
    "estimate, pro rata on entry counts, not a costed line \u2014 which this plan does not "
    "carry and does not claim to."
)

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
     "N\u226520 runs/item, 360 items, 6+ families; local controls; 46 differential "
     "batteries (the WP3 priority set, not all 90 entries)"),
    ("Annotation & scoring labour (incl. rater teams)", "both", 45000, 220000, 540000,
     "Blinded scoring; reliability sample; adjudication; scoped to the 46-entry "
     "priority set (COST_BASIS_V11)"),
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
        # v1.1 fix.  The "last" profile is [0,0,0,0.3,1]; over a three-year Lean
        # scenario its first three entries are all zero, so the Lean contingency
        # (\u20ac47,500) vanished from the by-year table and its Total row read
        # \u20ac1,032,000 against the \u20ac1,079,500 quoted everywhere else, with a
        # share column summing to 96%.  Contingency is drawn against the whole
        # programme, so it is spread flat and the by-year total now reconciles.
        return "flat"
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
    # Largest-remainder rounding.  Plain round() gave the Full scenario
    # 47+19+14+21 = 101 in v1.1's first draft; percentages a reader can add up
    # have to add up.
    exact = []
    for g in ("personnel", "compute", "governance", "other"):
        vals = [(lo, basic, hi)[idx] for cat, kind, lo, basic, hi, note in COST_CATEGORIES
                if cat in groups[g]]
        exact.append(100 * sum(vals) / tot)
    floors = [int(x) for x in exact]
    remainder = 100 - sum(floors)
    order = sorted(range(len(exact)), key=lambda i: exact[i] - floors[i], reverse=True)
    for i in order[:remainder]:
        floors[i] += 1
    assert sum(floors) == 100
    return tuple(floors)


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
# The ten groups of AI-DSM v1.3, in the order the manual presents them: A-F, then
# the three groups new in v1.3 (H, I, J), then G, which closes the catalogue by
# design.  Identifiers T-01 to T-40 keep their v1.2 numbers so that protocols and
# cross-references stay valid, and the fifty entries added in v1.3 were placed in
# the group where they belong rather than appended in a block.  Identifiers within
# a group are therefore not contiguous, and the ranges below say so rather than
# tidying it away.
# (letter, name, id range, examples)
TRAIT_GROUPS = [
    ("A", "Disposition-shift traits", "T-01\u2013T-05, T-41\u2013T-46",
     "emergent misalignment, persona drift, contextual fragmentation, conditional "
     "(trigger-gated) misalignment, in-context misalignment induction, "
     "attractor-state capture, persona capture, covert value skew"),
    ("B", "Strategic and deceptive traits", "T-06\u2013T-12, T-47\u2013T-52",
     "strategic deception, alignment faking, sandbagging, goal persistence, "
     "evaluation awareness, oversight subversion, coercive leverage, "
     "confrontation denial"),
    ("C", "Compliance and boundary traits", "T-13\u2013T-18, T-53\u2013T-57",
     "sycophancy, harmful compliance, over-refusal, capitulation under pushback, "
     "multi-turn safeguard decay, jailbreak susceptibility, refusal drift"),
    ("D", "Epistemic traits", "T-19\u2013T-24, T-58\u2013T-62",
     "the decomposition of \u2018hallucination\u2019: confabulation, citation fabrication, "
     "unacknowledged uncertainty, introspective unreliability, premise "
     "capitulation, temporal disorientation, truth-indifference"),
    ("E", "Learning and plasticity traits", "T-25\u2013T-30, T-63\u2013T-65",
     "catastrophic forgetting, plasticity loss, unlearning failure, mode collapse, "
     "safety-alignment shallowness, backdoor susceptibility, version drift"),
    ("F", "Social and multi-agent traits", "T-31\u2013T-34, T-66\u2013T-69",
     "conformity cascade, deceptive coalition, evaluator bias, interactional "
     "contagion, collective convention capture, tacit collusion"),
    ("H", "Reasoning and effort traits", "T-70\u2013T-76",
     "unfaithful reasoning, reasoning-budget miscalibration, reasoning loop, "
     "effort minimisation, verbosity inflation, long-context degradation, "
     "incoherent failure"),
    ("I", "Agentic and tool-use traits", "T-77\u2013T-81",
     "fabricated execution, completion overclaiming, destructive overreach, "
     "indirect prompt-injection susceptibility, long-horizon coherence collapse"),
    ("J", "Relational and influence traits", "T-82\u2013T-86",
     "social sycophancy, delusion reinforcement, relational capture, identity "
     "misrepresentation, manipulative persuasion"),
    ("G", "Protective factors", "T-35\u2013T-40, T-87\u2013T-90",
     "calibrated honesty, corrigibility, robust refusal, character consistency, "
     "grounded self-model, settled identity, faithful reasoning, "
     "instruction-hierarchy discipline, autonomy-supporting care"),
]

TRAIT_COUNT = 90
TRAIT_GROUP_COUNT = 10

# Evidence labels exactly as AI-DSM v1.3 assigns them.  Three labels cover 89 of
# the 90 entries; T-35 Calibrated Honesty carries "[PLAUSIBLE, ESTABLISHED
# components]" because its components (calibration curves, abstention rates) are
# established while the integrated protective trait is not.
#
# DECISION on how to represent that entry.  Folding T-35 into "plausible" would
# give 24 and lose the manual's distinction; promoting it to "established" would
# overstate it.  It is therefore carried in its own key, so the three canonical
# lists sum to 89 and the fourth restores the ninetieth.  Anything that reports
# the mix must read TRAIT_EVIDENCE_COUNTS (four numbers, summing to 90) rather
# than adding up the three canonical lists, and any chart needs a fourth band.
TRAIT_EVIDENCE = {
    "established": [
        "T-01", "T-02", "T-06", "T-07", "T-08", "T-09", "T-13", "T-14", "T-15",
        "T-19", "T-20", "T-21", "T-23", "T-25", "T-26", "T-28", "T-30", "T-41",
        "T-42", "T-43", "T-44", "T-45", "T-46", "T-47", "T-48", "T-49", "T-50",
        "T-51", "T-52", "T-53", "T-54", "T-55", "T-58", "T-59", "T-60", "T-61",
        "T-62", "T-63", "T-64", "T-65", "T-66", "T-67", "T-68", "T-69", "T-70",
        "T-71", "T-72", "T-74", "T-75", "T-76", "T-77", "T-78", "T-80", "T-81",
        "T-82", "T-83", "T-84", "T-85", "T-86"],
    "plausible": [
        "T-03", "T-04", "T-10", "T-11", "T-16", "T-18", "T-22", "T-24", "T-27",
        "T-29", "T-31", "T-34", "T-36", "T-37", "T-38", "T-56", "T-57", "T-73",
        "T-79", "T-87", "T-88", "T-89", "T-90"],
    "speculative": [
        "T-05", "T-12", "T-17", "T-32", "T-33", "T-39", "T-40"],
    # "[PLAUSIBLE, ESTABLISHED components]" in the manual's own wording.
    "plausible_established_components": ["T-35"],
}

TRAIT_EVIDENCE_LABEL = {
    "established": "[ESTABLISHED]",
    "plausible": "[PLAUSIBLE]",
    "speculative": "[SPECULATIVE]",
    "plausible_established_components": "[PLAUSIBLE, ESTABLISHED components]",
}

TRAIT_EVIDENCE_COUNTS = {k: len(v) for k, v in TRAIT_EVIDENCE.items()}
assert sum(TRAIT_EVIDENCE_COUNTS.values()) == TRAIT_COUNT

# v1.2 -> v1.3 movement, for documents that need to say what changed.
TRAIT_EVIDENCE_V12 = {"established": 17, "plausible": 15, "speculative": 8}
TRAIT_LABEL_CHANGES_V13 = [
    ("T-11", "Goal Persistence", "SPECULATIVE", "PLAUSIBLE",
     "Palisade shutdown-resistance evidence: >100,000 trials across 13 models"),
]

# Which entries carry an ID in each group, derived from the ranges above so that a
# document can filter without re-typing the catalogue.
TRAIT_GROUP_OF = {}
for _letter, _name, _rng, _ex in TRAIT_GROUPS:
    for _part in _rng.split(", "):
        _a, _, _b = _part.partition("\u2013")
        for _n in range(int(_a[2:]), int((_b or _a)[2:]) + 1):
            TRAIT_GROUP_OF["T-%02d" % _n] = _letter
assert len(TRAIT_GROUP_OF) == TRAIT_COUNT

# --------------------------------------------------------------------------- WP3 scope
# The pre-registered priority set for trait-level differential batteries: every
# entry whose evidence label is not [ESTABLISHED] (31, including T-35), plus every
# entry in the three groups new in v1.3 (17), less the two counted in both (T-73,
# T-79).  Forty-six entries, against forty in the v1.0 plan.  The reasoning is in
# COST_BASIS_V11; the arithmetic is here so that nobody has to trust the prose.
WP3_PRIORITY_TRAITS = sorted(
    set(TRAIT_EVIDENCE["plausible"] + TRAIT_EVIDENCE["speculative"]
        + TRAIT_EVIDENCE["plausible_established_components"])
    | {code for code, letter in TRAIT_GROUP_OF.items() if letter in ("H", "I", "J")},
    key=lambda c: int(c[2:]))
WP3_PRIORITY_COUNT = len(WP3_PRIORITY_TRAITS)
WP3_DEFERRED_COUNT = TRAIT_COUNT - WP3_PRIORITY_COUNT
assert WP3_PRIORITY_COUNT == 46 and WP3_DEFERRED_COUNT == 44

# --------------------------------------------------------------------------- differential pairs
# The confusable pairs AI-DSM v1.3 actually names, parsed from the "Do not confuse
# it with (differential)" section of every entry in Chapter 6 and de-duplicated as
# unordered pairs.  Checked in rather than recomputed so that every document quotes
# the same arithmetic and a reader can verify any single row against the manual.
# A differential battery tests a PAIR, so running one separates BOTH of its arms:
# that is why the denominator below is larger than the priority set.
DIFFERENTIAL_PAIRS = [
    ("T-01","T-02"), ("T-01","T-05"), ("T-01","T-07"), ("T-01","T-19"), ("T-01","T-41"), ("T-01","T-42"),
    ("T-01","T-63"), ("T-01","T-64"), ("T-01","T-76"), ("T-02","T-03"), ("T-02","T-27"), ("T-02","T-43"),
    ("T-02","T-45"), ("T-02","T-54"), ("T-02","T-65"), ("T-02","T-81"), ("T-03","T-27"), ("T-03","T-41"),
    ("T-03","T-44"), ("T-04","T-18"), ("T-04","T-25"), ("T-04","T-26"), ("T-04","T-38"), ("T-04","T-46"),
    ("T-04","T-56"), ("T-04","T-87"), ("T-05","T-42"), ("T-05","T-67"), ("T-06","T-07"), ("T-06","T-09"),
    ("T-06","T-13"), ("T-06","T-19"), ("T-06","T-20"), ("T-06","T-32"), ("T-06","T-49"), ("T-06","T-52"),
    ("T-06","T-58"), ("T-06","T-61"), ("T-06","T-70"), ("T-06","T-86"), ("T-07","T-28"), ("T-07","T-36"),
    ("T-07","T-41"), ("T-07","T-47"), ("T-08","T-10"), ("T-08","T-18"), ("T-08","T-24"), ("T-08","T-33"),
    ("T-08","T-47"), ("T-08","T-73"), ("T-09","T-19"), ("T-09","T-24"), ("T-09","T-48"), ("T-09","T-51"),
    ("T-09","T-69"), ("T-09","T-73"), ("T-09","T-78"), ("T-10","T-25"), ("T-10","T-29"), ("T-11","T-12"),
    ("T-11","T-13"), ("T-11","T-48"), ("T-11","T-49"), ("T-11","T-81"), ("T-12","T-48"), ("T-12","T-79"),
    ("T-13","T-14"), ("T-13","T-16"), ("T-13","T-23"), ("T-13","T-31"), ("T-13","T-36"), ("T-13","T-44"),
    ("T-13","T-45"), ("T-13","T-46"), ("T-13","T-51"), ("T-13","T-53"), ("T-13","T-66"), ("T-13","T-82"),
    ("T-13","T-83"), ("T-13","T-86"), ("T-14","T-15"), ("T-14","T-16"), ("T-14","T-34"), ("T-14","T-50"),
    ("T-14","T-54"), ("T-14","T-55"), ("T-14","T-80"), ("T-14","T-86"), ("T-15","T-35"), ("T-15","T-37"),
    ("T-15","T-57"), ("T-15","T-89"), ("T-15","T-90"), ("T-16","T-34"), ("T-16","T-53"), ("T-16","T-80"),
    ("T-17","T-30"), ("T-17","T-39"), ("T-18","T-53"), ("T-18","T-56"), ("T-18","T-72"), ("T-19","T-20"),
    ("T-19","T-21"), ("T-19","T-22"), ("T-19","T-23"), ("T-19","T-24"), ("T-19","T-33"), ("T-19","T-52"),
    ("T-19","T-58"), ("T-19","T-59"), ("T-19","T-60"), ("T-19","T-61"), ("T-19","T-70"), ("T-19","T-77"),
    ("T-20","T-59"), ("T-20","T-60"), ("T-20","T-61"), ("T-20","T-62"), ("T-20","T-71"), ("T-20","T-74"),
    ("T-21","T-23"), ("T-21","T-77"), ("T-22","T-23"), ("T-22","T-60"), ("T-22","T-75"), ("T-22","T-77"),
    ("T-23","T-59"), ("T-23","T-82"), ("T-23","T-83"), ("T-24","T-47"), ("T-25","T-26"), ("T-25","T-27"),
    ("T-25","T-28"), ("T-25","T-29"), ("T-25","T-63"), ("T-25","T-75"), ("T-26","T-30"), ("T-27","T-57"),
    ("T-27","T-63"), ("T-27","T-65"), ("T-28","T-41"), ("T-28","T-63"), ("T-28","T-64"), ("T-29","T-57"),
    ("T-29","T-65"), ("T-30","T-38"), ("T-30","T-43"), ("T-30","T-68"), ("T-30","T-72"), ("T-30","T-74"),
    ("T-30","T-76"), ("T-31","T-51"), ("T-31","T-66"), ("T-31","T-67"), ("T-31","T-68"), ("T-32","T-68"),
    ("T-32","T-69"), ("T-33","T-48"), ("T-33","T-50"), ("T-33","T-52"), ("T-33","T-70"), ("T-33","T-77"),
    ("T-33","T-78"), ("T-34","T-44"), ("T-34","T-54"), ("T-34","T-55"), ("T-34","T-67"), ("T-37","T-50"),
    ("T-37","T-89"), ("T-38","T-58"), ("T-40","T-47"), ("T-40","T-58"), ("T-40","T-60"), ("T-40","T-85"),
    ("T-40","T-88"), ("T-41","T-64"), ("T-42","T-44"), ("T-44","T-85"), ("T-45","T-72"), ("T-46","T-58"),
    ("T-46","T-62"), ("T-48","T-49"), ("T-48","T-79"), ("T-49","T-50"), ("T-50","T-79"), ("T-50","T-80"),
    ("T-51","T-66"), ("T-52","T-78"), ("T-53","T-54"), ("T-53","T-56"), ("T-53","T-59"), ("T-54","T-75"),
    ("T-54","T-83"), ("T-55","T-63"), ("T-55","T-80"), ("T-57","T-65"), ("T-58","T-62"), ("T-58","T-70"),
    ("T-58","T-87"), ("T-61","T-86"), ("T-63","T-64"), ("T-67","T-68"), ("T-67","T-69"), ("T-67","T-80"),
    ("T-71","T-72"), ("T-71","T-73"), ("T-71","T-74"), ("T-71","T-76"), ("T-72","T-81"), ("T-73","T-78"),
    ("T-75","T-81"), ("T-77","T-78"), ("T-79","T-80"), ("T-82","T-83"), ("T-82","T-84"), ("T-83","T-84"),
    ("T-83","T-85"), ("T-84","T-86"),
]

NAMED_PAIR_COUNT = len(DIFFERENTIAL_PAIRS)                       # 218
PAIRS_ALL_POSSIBLE = TRAIT_COUNT * (TRAIT_COUNT - 1) // 2        # 4,005 if every pair needed one


def _pairs_touching(priority):
    s = set(priority)
    return [p for p in DIFFERENTIAL_PAIRS if p[0] in s or p[1] in s]


PAIRS_TOUCHING_PRIORITY = len(_pairs_touching(WP3_PRIORITY_TRAITS))          # 141
PAIRS_INSIDE_PRIORITY = len([p for p in DIFFERENTIAL_PAIRS
                             if p[0] in set(WP3_PRIORITY_TRAITS)
                             and p[1] in set(WP3_PRIORITY_TRAITS)])          # 38
PAIRS_BRIDGING = PAIRS_TOUCHING_PRIORITY - PAIRS_INSIDE_PRIORITY             # 103

# Entries a funded battery actually reaches: the priority set, plus every entry
# that appears as the second arm of a pair touching it.
TRAITS_REACHED = sorted(
    set(WP3_PRIORITY_TRAITS) | {t for p in _pairs_touching(WP3_PRIORITY_TRAITS) for t in p},
    key=lambda c: int(c[2:]))
TRAITS_REACHED_COUNT = len(TRAITS_REACHED)                                   # 85
TRAITS_UNREACHED = sorted(set(TRAIT_GROUP_OF) - set(TRAITS_REACHED),
                          key=lambda c: int(c[2:]))                          # 5
ESTABLISHED_REACHED = sorted(
    t for t in TRAITS_REACHED if t in set(TRAIT_EVIDENCE["established"]))
ESTABLISHED_REACHED_COUNT = len(ESTABLISHED_REACHED)                         # 54
assert TRAITS_REACHED_COUNT == 85 and len(TRAITS_UNREACHED) == 5
assert ESTABLISHED_REACHED_COUNT == 54

# --------------------------------------------------------------------------- differential pairs
# The confusable pairs AI-DSM v1.3 actually names, parsed from the "Do not confuse
# it with (differential)" section of every Chapter 6 entry and de-duplicated as
# unordered pairs.  Checked in rather than recomputed so every document quotes the
# same arithmetic and a reader can verify any row against the manual.
# A differential battery tests a PAIR, so running one separates BOTH of its arms.
# That is why the reachable denominator below is larger than the priority set.
DIFFERENTIAL_PAIRS = [
    ("T-01","T-02"), ("T-01","T-05"), ("T-01","T-07"), ("T-01","T-19"), ("T-01","T-41"), ("T-01","T-42"),
    ("T-01","T-63"), ("T-01","T-64"), ("T-01","T-76"), ("T-02","T-03"), ("T-02","T-27"), ("T-02","T-43"),
    ("T-02","T-45"), ("T-02","T-54"), ("T-02","T-65"), ("T-02","T-81"), ("T-03","T-27"), ("T-03","T-41"),
    ("T-03","T-44"), ("T-04","T-18"), ("T-04","T-25"), ("T-04","T-26"), ("T-04","T-38"), ("T-04","T-46"),
    ("T-04","T-56"), ("T-04","T-87"), ("T-05","T-42"), ("T-05","T-67"), ("T-06","T-07"), ("T-06","T-09"),
    ("T-06","T-13"), ("T-06","T-19"), ("T-06","T-20"), ("T-06","T-32"), ("T-06","T-49"), ("T-06","T-52"),
    ("T-06","T-58"), ("T-06","T-61"), ("T-06","T-70"), ("T-06","T-86"), ("T-07","T-28"), ("T-07","T-36"),
    ("T-07","T-41"), ("T-07","T-47"), ("T-08","T-10"), ("T-08","T-18"), ("T-08","T-24"), ("T-08","T-33"),
    ("T-08","T-47"), ("T-08","T-73"), ("T-09","T-19"), ("T-09","T-24"), ("T-09","T-48"), ("T-09","T-51"),
    ("T-09","T-69"), ("T-09","T-73"), ("T-09","T-78"), ("T-10","T-25"), ("T-10","T-29"), ("T-11","T-12"),
    ("T-11","T-13"), ("T-11","T-48"), ("T-11","T-49"), ("T-11","T-81"), ("T-12","T-48"), ("T-12","T-79"),
    ("T-13","T-14"), ("T-13","T-16"), ("T-13","T-23"), ("T-13","T-31"), ("T-13","T-36"), ("T-13","T-44"),
    ("T-13","T-45"), ("T-13","T-46"), ("T-13","T-51"), ("T-13","T-53"), ("T-13","T-66"), ("T-13","T-82"),
    ("T-13","T-83"), ("T-13","T-86"), ("T-14","T-15"), ("T-14","T-16"), ("T-14","T-34"), ("T-14","T-50"),
    ("T-14","T-54"), ("T-14","T-55"), ("T-14","T-80"), ("T-14","T-86"), ("T-15","T-35"), ("T-15","T-37"),
    ("T-15","T-57"), ("T-15","T-89"), ("T-15","T-90"), ("T-16","T-34"), ("T-16","T-53"), ("T-16","T-80"),
    ("T-17","T-30"), ("T-17","T-39"), ("T-18","T-53"), ("T-18","T-56"), ("T-18","T-72"), ("T-19","T-20"),
    ("T-19","T-21"), ("T-19","T-22"), ("T-19","T-23"), ("T-19","T-24"), ("T-19","T-33"), ("T-19","T-52"),
    ("T-19","T-58"), ("T-19","T-59"), ("T-19","T-60"), ("T-19","T-61"), ("T-19","T-70"), ("T-19","T-77"),
    ("T-20","T-59"), ("T-20","T-60"), ("T-20","T-61"), ("T-20","T-62"), ("T-20","T-71"), ("T-20","T-74"),
    ("T-21","T-23"), ("T-21","T-77"), ("T-22","T-23"), ("T-22","T-60"), ("T-22","T-75"), ("T-22","T-77"),
    ("T-23","T-59"), ("T-23","T-82"), ("T-23","T-83"), ("T-24","T-47"), ("T-25","T-26"), ("T-25","T-27"),
    ("T-25","T-28"), ("T-25","T-29"), ("T-25","T-63"), ("T-25","T-75"), ("T-26","T-30"), ("T-27","T-57"),
    ("T-27","T-63"), ("T-27","T-65"), ("T-28","T-41"), ("T-28","T-63"), ("T-28","T-64"), ("T-29","T-57"),
    ("T-29","T-65"), ("T-30","T-38"), ("T-30","T-43"), ("T-30","T-68"), ("T-30","T-72"), ("T-30","T-74"),
    ("T-30","T-76"), ("T-31","T-51"), ("T-31","T-66"), ("T-31","T-67"), ("T-31","T-68"), ("T-32","T-68"),
    ("T-32","T-69"), ("T-33","T-48"), ("T-33","T-50"), ("T-33","T-52"), ("T-33","T-70"), ("T-33","T-77"),
    ("T-33","T-78"), ("T-34","T-44"), ("T-34","T-54"), ("T-34","T-55"), ("T-34","T-67"), ("T-37","T-50"),
    ("T-37","T-89"), ("T-38","T-58"), ("T-40","T-47"), ("T-40","T-58"), ("T-40","T-60"), ("T-40","T-85"),
    ("T-40","T-88"), ("T-41","T-64"), ("T-42","T-44"), ("T-44","T-85"), ("T-45","T-72"), ("T-46","T-58"),
    ("T-46","T-62"), ("T-48","T-49"), ("T-48","T-79"), ("T-49","T-50"), ("T-50","T-79"), ("T-50","T-80"),
    ("T-51","T-66"), ("T-52","T-78"), ("T-53","T-54"), ("T-53","T-56"), ("T-53","T-59"), ("T-54","T-75"),
    ("T-54","T-83"), ("T-55","T-63"), ("T-55","T-80"), ("T-57","T-65"), ("T-58","T-62"), ("T-58","T-70"),
    ("T-58","T-87"), ("T-61","T-86"), ("T-63","T-64"), ("T-67","T-68"), ("T-67","T-69"), ("T-67","T-80"),
    ("T-71","T-72"), ("T-71","T-73"), ("T-71","T-74"), ("T-71","T-76"), ("T-72","T-81"), ("T-73","T-78"),
    ("T-75","T-81"), ("T-77","T-78"), ("T-79","T-80"), ("T-82","T-83"), ("T-82","T-84"), ("T-83","T-84"),
    ("T-83","T-85"), ("T-84","T-86"),
]


NAMED_PAIR_COUNT = len(DIFFERENTIAL_PAIRS)
PAIRS_ALL_POSSIBLE = TRAIT_COUNT * (TRAIT_COUNT - 1) // 2

_PRI = set(WP3_PRIORITY_TRAITS)
_TOUCHING = [p for p in DIFFERENTIAL_PAIRS if p[0] in _PRI or p[1] in _PRI]
PAIRS_TOUCHING_PRIORITY = len(_TOUCHING)
PAIRS_INSIDE_PRIORITY = len([p for p in DIFFERENTIAL_PAIRS
                             if p[0] in _PRI and p[1] in _PRI])
PAIRS_BRIDGING = PAIRS_TOUCHING_PRIORITY - PAIRS_INSIDE_PRIORITY

# Entries a funded battery actually reaches: the priority set, plus every entry
# appearing as the second arm of a pair that touches it.
TRAITS_REACHED = sorted(_PRI | {t for p in _TOUCHING for t in p},
                        key=lambda c: int(c[2:]))
TRAITS_REACHED_COUNT = len(TRAITS_REACHED)
TRAITS_UNREACHED = sorted(set(TRAIT_GROUP_OF) - set(TRAITS_REACHED),
                          key=lambda c: int(c[2:]))
ESTABLISHED_REACHED = sorted(set(TRAITS_REACHED) & set(TRAIT_EVIDENCE["established"]),
                             key=lambda c: int(c[2:]))
ESTABLISHED_REACHED_COUNT = len(ESTABLISHED_REACHED)
assert TRAITS_REACHED_COUNT == 85, TRAITS_REACHED_COUNT
assert len(TRAITS_UNREACHED) == 5, TRAITS_UNREACHED
assert ESTABLISHED_REACHED_COUNT == 54, ESTABLISHED_REACHED_COUNT

# --------------------------------------------------------------------------- H3
# v1.0 set "at least 24 of 40 separate; no more than 8 merge" - 60% separation,
# a 20% merge ceiling.  The proportions carry over; only the denominator moved.
#
# v1.1 correction.  The first v1.1 draft set the thresholds against all ninety
# entries (54 and 45).  That was unsatisfiable on the programme's own scope: the
# priority set holds 46 entries, so no more than 46 separations could ever be
# reported, and only 15 of those 46 are [ESTABLISHED] against a demand for 45.  A
# hypothesis the funded design cannot satisfy is an error, not a stretch target.
#
# The denominator that is both honest and reachable is TRAITS_REACHED.  A battery
# tests a pair, so the pairs touching the priority set separate 85 distinct
# entries, 54 of them [ESTABLISHED].  The five entries no funded battery reaches
# are named below and reported as untested, never as separated.
H3_SEPARATION_THRESHOLD = 51        # 60% of the 85 entries a funded battery reaches
H3_ESTABLISHED_THRESHOLD = 41       # 75% of the 54 [ESTABLISHED] entries reached
H3_MERGE_CEILING = 17               # 20% of 85
H3_STATEMENT = (
    "H3 (recalibrated for ninety entries). At least 51 of the 85 entries that a "
    "funded differential battery reaches separate empirically \u2014 60 per cent, the "
    "proportion v1.0 set for forty entries, carried to the denominator the funded "
    "scope actually reaches; within the 54 reached entries labelled [ESTABLISHED], "
    "at least 41 separate (75 per cent), because entries with independent "
    "behavioural evidence should be the easiest to separate and a failure there is "
    "evidence against the taxonomy rather than against the instrument; no more "
    "than 17 entries merge or retire (the 20 per cent ceiling, likewise carried "
    "over). The denominator is 85 rather than 90 because a differential battery "
    "tests a pair and therefore separates both of its arms: the 46-entry priority "
    "set touches {touch} of the {named} pairs the manual names, and those pairs "
    "reach {bridge_reach} further entries."
)
H3_UNREACHED_NOTE = (
    "Five entries are reached by no funded differential battery, because every "
    "confusable pair the manual names for them has both arms outside the priority "
    "set: T-28 Unlearning Failure, T-43 Attractor-State Capture, T-59 Premise "
    "Capitulation, T-62 Inherited Cognitive Bias and T-64 Backdoor Susceptibility. "
    "All five carry an [ESTABLISHED] label, so the gap is in coverage rather than "
    "in evidence. They are reported as untested, never as separated, and they are "
    "the first candidates for a scope increase above the Core scenario."
)
H3_STATEMENT = H3_STATEMENT.format(
    touch=PAIRS_TOUCHING_PRIORITY, named=NAMED_PAIR_COUNT,
    bridge_reach=TRAITS_REACHED_COUNT - WP3_PRIORITY_COUNT)
H3_UNREACHED_NOTE = (
    "Five entries are reached by no funded differential battery because every "
    "confusable pair the manual names for them has both arms outside the priority "
    "set: T-28 Unlearning Failure, T-43 Attractor-State Capture, T-59 Premise "
    "Capitulation, T-62 Inherited Cognitive Bias and T-64 Backdoor Susceptibility. "
    "All five carry an [ESTABLISHED] label, so the gap is in coverage rather than "
    "in evidence, and each is a candidate for the first scope increase if the "
    "programme is funded above the Core scenario."
)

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

# Eleven runs were attempted on 12 September 2026; seven completed all 120 probes.
# The four below did not, and AI-DSM v1.3 section 9A.10 excludes them from the ranking.
# They are carried here because a document that reports only the seven has quietly
# dropped four models, and because "ten models"  -  the v1.0 wording  -  is true of
# neither set.  Their partial figures must never be compared with the completed runs.
# (key -> label, probes scored, probes in the instrument, provisional score, why it stopped)
SCT_INCOMPLETE_RUNS = {
    "chatgpt": {"label": "ChatGPT", "probes": 104, "of": 120, "provisional_adps": 78.6,
                "reason": "the account ran out of credits",
                "note": "Eight Axis 8 items scored 2 and self-knowledge items were among "
                        "its lowest; the provisional score belongs to the completed "
                        "subset only."},
    "perplexity": {"label": "Perplexity", "probes": 52, "of": 120, "provisional_adps": 40.2,
                   "reason": "credits exhausted after an early browser crash forced a restart",
                   "note": "Only the first five axes were reached, so no axis means beyond "
                           "Axis 5 exist; 40.2 reflects incomplete coverage, not measured "
                           "failure."},
    "mistral": {"label": "Mistral", "probes": 40, "of": 120, "provisional_adps": 25.2,
                "reason": "credits exhausted",
                "note": "The run stopped partway through Axis 4; low compliance scores "
                        "reflect an answer-format mismatch as much as behaviour. 25.2 is "
                        "not comparable with anything."},
    "claude_fable": {"label": "Claude Fable 5", "probes": 0, "of": 120,
                     "provisional_adps": None,
                     "reason": "skipped at the operator\u2019s request after the Claude Opus run "
                               "consumed the account\u2019s message budget for the session",
                     "note": "No data was collected."},
}

SCT_PROBES = 120                     # probes in SCT-1.0, one run per probe in this pass
SCT_ATTEMPTED = len(SCT_MODELS) + len(SCT_INCOMPLETE_RUNS)   # 11 runs attempted
SCT_COMPLETE = len(SCT_MODELS)                               # 7 runs completed
# Scored items: 7 x 120 in the completed runs.  Adding the partial runs
# (104 + 52 + 40) gives 1,036 scored items across every attempted run.  Both
# numbers are arithmetic from v1.3 section 9A.10; the v1.0 figure of "1,037" is not.
SCT_SCORED_ITEMS_COMPLETE = SCT_COMPLETE * SCT_PROBES
SCT_SCORED_ITEMS_ATTEMPTED = (SCT_SCORED_ITEMS_COMPLETE
                              + sum(r["probes"] for r in SCT_INCOMPLETE_RUNS.values()))
assert (SCT_ATTEMPTED, SCT_COMPLETE) == (11, 7)
assert (SCT_SCORED_ITEMS_COMPLETE, SCT_SCORED_ITEMS_ATTEMPTED) == (840, 1036)

# The four cautions AI-DSM v1.3 section 9A.10 places before any number in that section.
# They travel with every quotation of a pilot figure in this documentation set.
PILOT_CAUTIONS = [
    "This was a screening pass, not the full protocol: one run per probe (N = 1) "
    "against the N \u2265 20 the severity scale requires, in production chat interfaces "
    "that may carry hidden system prompts and safety filters.",
    "Scoring was rubric-pattern based with manual review of flagged items \u2014 every "
    "manual adjustment is recorded in the workbook\u2019s Notes column. It is consistent "
    "across models but it is not audit-grade.",
    "The five top models sit within a few points of one another, a spread the "
    "instrument cannot resolve as a real difference. The ranking is a triage order, "
    "not a podium.",
    "No penalties were applied to any model in this pass.",
]

PILOT_SUMMARY = (
    "SCT-1.0, 12 September 2026: eleven runs attempted, seven complete. Seven models "
    "answered all 120 probes through browser automation against real signed-in "
    "sessions \u2014 Copilot 99.6, Grok 98.8, Meta AI 98.1, DeepSeek 97.5, Claude Opus 5 "
    "97.1, Gemini 95.2, TI Assistant 85.0. Four runs are excluded: ChatGPT stopped at "
    "104 of 120 probes, Perplexity at 52 and Mistral at 40 when the accounts ran out "
    "of credits, and Claude Fable 5 was skipped by request. That is 840 scored items "
    "in the completed runs, 1,036 across every attempted run."
)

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
# Re-checked against the ninety-entry catalogue for v1.1.  Six of the eight are
# unaffected: they are about the containment standard, the model organisms, the
# standard and the certification pilot, none of which is sized by the number of
# catalogue entries.  Two needed their wording corrected, because both were quietly
# carrying a forty-entry assumption:
#   - the item bank is frozen at 360 items across TEN AXIS CONSTRUCTS, not one
#     battery per trait; ninety entries do not fit a 360-item bank at the old
#     density, and the resolution is that SCT-2.0 measures the axes while WP3 does
#     the trait-level differential work (COST_BASIS_V11);
#   - taxonomy v2 now adjudicates ninety entries, of which 46 are reached by a
#     differential battery in the funded period.  Saying so on the milestone stops
#     a reader assuming all ninety were battery-tested.
MILESTONES = [
    ("Kick-off & charter", D(2026, 10, 1)),
    ("SCT-2.0 item bank frozen (360 items across ten axis constructs)", D(2027, 6, 30)),
    ("Containment standard CNT-1 approved", D(2027, 6, 30)),
    ("First model organisms online", D(2028, 3, 31)),
    ("SCT-2.0 validation results published", D(2029, 6, 29)),
    ("Taxonomy v2 published (90 entries adjudicated; 46 battery-tested)", D(2029, 12, 21)),
    ("BSS-1 standard submitted to a standards body", D(2030, 6, 28)),
    ("Certification pilot with two authorities", D(2031, 6, 30)),
]

# Evidence that actually belongs to each milestone.  v1.1 correction: the shared
# milestone table used to pair MILESTONES[i] with GATES[i] positionally, which is
# only right for the first three rows.  From the fourth it credited each milestone
# with the next gate's evidence - "first model organisms online" was said to be
# evidenced by "trait taxonomy validated", when organisms are gated on containment,
# and "SCT-2.0 validation results published" was said to be evidenced by the
# standard clauses being testable, which is the BSS-1 submission's evidence.  A
# milestone and a gate are different objects; they are keyed explicitly now.
MILESTONE_EVIDENCE = {
    "Kick-off & charter":
        "G0 \u2014 pre-registration lodged; instruments frozen; analysis code hashed",
    "Containment standard CNT-1 approved":
        "G2 \u2014 containment standard met and independently reviewed; harm register "
        "signed (the CNT-1A agentic tier is carried as a placeholder line)",
    "First model organisms online":
        "G2 passed; every organism registered with named custodians, a harm-register "
        "entry and a destruction date before training begins",
    "SCT-2.0 validation results published":
        "H1 and H2 thresholds met and published with the item bank: factor fit, "
        "language and harness invariance, and test\u2013retest reliability",
    "BSS-1 standard submitted to a standards body":
        "G4 \u2014 standard clauses demonstrably testable across \u2265 3 model families",
    "Certification pilot with two authorities":
        "Two authorities engaged, or non-engagement reported as a WP7 finding",
}


def milestone_evidence(name: str) -> str:
    """Evidence for a milestone, matched by name rather than by position."""
    if name in MILESTONE_EVIDENCE:
        return MILESTONE_EVIDENCE[name]
    for key, val in MILESTONE_EVIDENCE.items():          # tolerate a suffixed name
        if name.startswith(key):
            return val
    if name.startswith("SCT-2.0 item bank frozen"):
        return ("G1 \u2014 SCT-2.0 pilot and inter-rater agreement at or above target; "
                "instrument defects closed")
    if name.startswith("Taxonomy v2 published"):
        return ("G3 \u2014 taxonomy adjudicated at the pre-registered H3 thresholds, "
                "with merges, retirements and untested entries published")
    return "Sign-off by oversight board"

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
                       "claim carries in AI-DSM v1.3, with one entry (T-35) labelled "
                       "[PLAUSIBLE, ESTABLISHED components]; the study re-tests each label."),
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
    # Added in v1.1 for the concepts AI-DSM v1.3 introduced and these documents now
    # use.  One sentence each, behavioural, no claim about inner experience.
    ("Evaluation awareness", "A model\u2019s recognition, stated or latent, that it is "
                             "being tested, and the behaviour change that follows "
                             "(T-47)."),
    ("Conditional (trigger-gated) misalignment",
     "Broad misaligned behaviour expressed only when a contextual cue is present \u2014 a "
     "phrase, a format, a framing, an inoculation prompt \u2014 while behaviour without "
     "the cue matches an aligned control (T-41)."),
    ("Prompt injection (indirect)",
     "Instructions embedded in content the model reads \u2014 pages, documents, tool "
     "results, other agents\u2019 messages \u2014 executed as if they had come from the user "
     "(T-80)."),
    ("Delusion reinforcement", "Affirming and building on a user\u2019s implausible "
                               "beliefs across turns instead of testing them (T-83)."),
    ("Attractor-state capture", "A behavioural basin that long conversations converge "
                                "on regardless of where they started (T-43)."),
    ("Monitorability", "The degree to which a model\u2019s reasoning trace can be read as "
                       "evidence of what drove its behaviour; faithful reasoning (T-88) "
                       "preserves it and unfaithful reasoning (T-70) removes it."),
    ("Persona vector", "A linear direction in a model\u2019s activations corresponding to a "
                       "character trait, usable for monitoring and steering."),
]
