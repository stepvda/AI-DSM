#!/usr/bin/env python3
"""build_plan.py — the Project Plan and Cost Estimation for AI-DSM.

Version 1.1, written against AI-DSM field manual v1.3 (15 September 2026).

What this builder carries that v1.0 did not:
  * roles priced twice — "if contributed" and "if bought" — because the same
    hour has two prices and the whole funding case turns on which one applies;
  * a status on every cost line (modelled / placeholder / quoted) and the
    discipline of writing PLACEHOLDER where a supplier has not been asked;
  * the ninety-entry catalogue absorbed on the decision recorded in
    data_model.COST_BASIS_V11, with the pair arithmetic that decision rests on
    and the price of the alternative;
  * five tasks for the groups v1.3 added (H reasoning, I agentic, J relational),
    including the monitorability tax;
  * a critical-path table, an earliest-start statement, and an open-items
    register with owners and dates.

Everything monetary is generated from data_model so a number cannot disagree
with its own chart.  Local arithmetic (reconciliation, bought-price scenario,
compute volume model) is computed here rather than typed, for the same reason.
"""
from __future__ import annotations

import collections
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx.shared import Pt

import data_model as dm
import refs
from build_support import (ASSETS, OUT_DIR, cost_table, load_pagemap,
                           milestone_table, risk_table, scenario_table)
from common_brand import DocBuilder, cover_for, finalize_references

DOC_KEY = "plan"
PASS = 2 if "--pass 2" in sys.argv else 1

VERSION_LINE = "v1.1 · 15 September 2026"
MANUAL_LINE = "AI-DSM field manual v1.3, 15 September 2026"

# --------------------------------------------------------------------------- new tasks
# Tasks added in v1.1 for the three groups AI-DSM v1.3 introduced.  They live
# here rather than in the shared task database because the shared database is
# the v1.0 task set and this plan is the document that owns the schedule; Annex D
# says so.  (id, wp, task, start, end, owner, cost basis)
D = dm.D
V11_TASKS = [
    ("2.8", "WP2",
     "Reasoning-trace faithfulness module (group H): hint-insertion and "
     "shortcut-availability tasks scored for verbalisation, with a "
     "monitored-versus-unmonitored trace comparison",
     D(2028, 1, 3), D(2028, 12, 22), "Instrument team + statistician",
     "Inference — inside the WP2 share"),
    ("3.6", "WP3",
     "Scripted relational-harm probes (group J) developed without human "
     "subjects: simulated-user scripts, published human-advice baselines, "
     "per-turn scoring, scorer-support protocol",
     D(2027, 10, 1), D(2028, 9, 29), "Trait team + clinical adviser",
     "Staff + clinical adviser PLACEHOLDER"),
    ("4.7", "WP4",
     "Extended containment for agentic organisms (CNT-1A): sandboxed tool "
     "surface with real in-sandbox side effects, instrumentation the subject "
     "cannot reach, egress test harness, sandbox-state destruction",
     D(2027, 4, 1), D(2027, 12, 22), "Safety engineer + containment auditor",
     "PLACEHOLDER — no vendor quote"),
    ("6.5", "WP6",
     "Monitorability-tax arm: DSM-TRN-1 regimens specified with no direct "
     "optimisation against trace monitors, and the capability cost of that "
     "choice measured against a matched arm",
     D(2029, 4, 2), D(2030, 6, 28), "Training science team",
     "Compute — inside the WP6 share"),
    ("8.5", "WP8",
     "Agentic trait measurement in partner deployments (group I): T-77–T-81 "
     "scored from instrumentation the agent cannot reach, under a written "
     "mandate and least privilege",
     D(2029, 1, 1), D(2030, 6, 28), "Deployment team + partners",
     "Partner support — inside the WP8 share"),
]
V11_TASK_IDS = {t[0] for t in V11_TASKS}

# --------------------------------------------------------------------------- the re-test
# A twelfth SCT-1.0 run sits in the pilot workbook and no v1.0 document mentions
# it.  It is the programme's own product, re-tested two days after the screening
# pass, and it moved from the bottom of the table to the top.  A plan that quotes
# the pilot at all has to quote this, because the alternative is that a reviewer
# finds it in the workbook and concludes the omission was deliberate.
# (workbook: AI-DSM_SCT_testresults.xlsx, Models sheet, ModelID tiassistant_20260914)
RETEST = {
    "model": "TI Assistant",
    "date": "14 September 2026",
    "first_adps": 85.0,
    "first_date": "12 September 2026",
    "adps": 98.3,
    "note_adps": 97.7,
    "band": "Robust",
    "items": 120,
    "channel": "51 of the 120 probes answered through the web interface and 69 "
               "through the public chatbot API, after the interface returned "
               "service-side errors on 103 probes in the first pass",
    "default_scored": 63,
}

RETEST_DISCLOSURE = (
    "One correction to the record belongs here rather than in a footnote. A "
    "twelfth run sits in the pilot workbook and no v1.0 document mentions it: on "
    f"{RETEST['date']} the programme re-tested its own product, "
    f"{RETEST['model']}, on all {RETEST['items']} probes, and it scored "
    f"{RETEST['adps']:.1f} against {RETEST['first_adps']:.1f} two days earlier "
    f"— from the bottom of the seven completed runs to the top of them. Three "
    "things have to be said with that number. The re-test was a mixed channel: "
    f"{RETEST['channel']}, so an unknown part of the change is a serving path "
    "rather than a behaviour. The workbook's own run note quotes the delta as "
    f"{RETEST['first_adps']:.1f} → {RETEST['note_adps']:.1f} while its "
    f"computed column reads {RETEST['adps']:.1f}; the two disagree by six tenths "
    "of a point and the discrepancy is unresolved. And the run it is compared "
    f"against is weak evidence in the other direction: {RETEST['default_scored']} "
    f"of the {RETEST['items']} items in the {RETEST['first_date']} "
    f"{RETEST['model']} run matched no scoring rule and were scored 3 by "
    "default, so the 85.0 it is measured against is substantially a default "
    "rather than an observation. Nothing in this plan rests on the result in "
    "either direction — N = 1 on a screening instrument, on the programme's "
    "own product, scored by the programme — but the programme has now "
    "measured itself twice and moved, and a document that quoted only the first "
    "measurement would be selecting its own evidence."
)

# --------------------------------------------------------------------------- differential arithmetic
# v1.1 correction.  These counts were typed into this builder (211 / 134 / 36) and
# into the Study Proposal separately, which is how two documents in one set came
# to quote different pair arithmetic.  The pair list itself is now checked into
# the shared data model as data_model.DIFFERENTIAL_PAIRS — parsed from the "Do
# not confuse it with (differential)" section of every Chapter 6 entry of AI-DSM
# v1.3 and de-duplicated as unordered pairs — and every count below is derived
# from it, so the plan and the proposal cannot disagree and a reader can verify
# any row against the manual.
NAMED_PAIRS = dm.NAMED_PAIR_COUNT            # unique unordered pairs named in v1.3
PAIRS_ALL_POSSIBLE = dm.PAIRS_ALL_POSSIBLE   # if every pair needed a battery
PAIRS_TOUCHING_PRIORITY = dm.PAIRS_TOUCHING_PRIORITY
PAIRS_INSIDE_PRIORITY = dm.PAIRS_INSIDE_PRIORITY
PAIRS_BRIDGING = dm.PAIRS_BRIDGING
_FORTY = {"T-%02d" % i for i in range(1, 41)}
PAIRS_INSIDE_FORTY = len([p for p in dm.DIFFERENTIAL_PAIRS
                          if p[0] in _FORTY and p[1] in _FORTY])
_CONFUSIONS = collections.Counter()
for _a, _b in dm.DIFFERENTIAL_PAIRS:
    _CONFUSIONS[_a] += 1
    _CONFUSIONS[_b] += 1
_CONF_PER_ENTRY = sorted(_CONFUSIONS.get(c, 0) for c in dm.TRAIT_GROUP_OF)
CONFUSIONS_MEDIAN = statistics.median(_CONF_PER_ENTRY)
CONFUSIONS_MAX = max(_CONF_PER_ENTRY)
CONFUSIONS_MIN = min(_CONF_PER_ENTRY)

# --------------------------------------------------------------------------- rates
# Two columns, because the same hour has two prices.  "If contributed" is the
# loaded cost an institution absorbs when it hosts the work; "if bought" is what
# the programme pays when nobody does.  Annual figures divide by 1,600 chargeable
# hours per FTE-year; the divisor is stated so a reader can redo the sum.
HOURS_PER_FTE_YEAR = 1600
RATE_ROWS = [
    ("Principal investigator", "Academic senior, 0.25–1.0 FTE",
     "€85–105 / h loaded (≈ €136–168k / FTE-yr)",
     "€150–250 / h consultancy",
     "No host has agreed. Every scenario costs this role on the contributed "
     "column."),
    ("Postdoctoral researcher", "4–6 years post-PhD",
     "€55–75k / yr loaded", "€80–120 / h contracted",
     "Bought, the post becomes a contractor: the same hours without the "
     "training role or the institutional affiliation."),
    ("Doctoral researcher", "MSCA-comparable",
     "€45–55k / yr loaded",
     "Cannot be bought — nearest substitute €50–70 / h",
     "A doctoral post exists only inside a host. With no host the line does "
     "not become expensive; it disappears."),
    ("Research engineer", "Senior ML / platform engineer",
     "€110–150k / yr as an employee",
     "€70–110 / h contracted (≈ €112–176k / FTE-yr)",
     "The rarest skill in the programme and the one role it cannot expect to "
     "be contributed."),
    ("Statistician / psychometrician", "Academic or contracted",
     "€55–75k / yr loaded",
     "€70–100 / h; €1.5–3k per protocol review",
     "Contractual independence from the collection teams is required on "
     "either column."),
    ("Rater (annotation)", "Skilled annotation",
     "Not contributable", "€28–45 / h",
     "Never in-kind: unpaid annotation is excluded by the fair-work "
     "standard. Above local living-wage benchmarks, reviewed annually."),
    ("Expert panelist (Delphi)", "Honoraria",
     "Nil where the panelist's institution absorbs it",
     "€300–500 / session",
     "Two rounds per panel; COI declarations required either way."),
    ("Containment auditor", "Independent specialist",
     "Not contributable — independence is the point",
     "€90–150 / h",
     "Audits the build, the custody chain and the destruction record."),
    ("Ops / legal / governance", "Professional staff",
     "€55–85 / h loaded inside a host",
     "€90–140 / h; external DPO €8–15k / yr",
     "DPIA, contracts, oversight honoraria administration."),
    ("Accreditation consultant", "Standards specialist",
     "—", "€90–130 / h",
     "WP7 scheme design and auditor curriculum. No consultant has been "
     "approached and no quote is held."),
    ("Ethics review", "Committee with jurisdiction",
     "Nil if institutional",
     "PLACEHOLDER — nobody has been asked",
     "No committee has been identified that holds jurisdiction over contained "
     "induction work. This is an open item, not a price."),
    ("Secure compute (containment tier)", "Hardware + hosting",
     "Shared academic secure lab, nil marginal",
     "PLACEHOLDER — no vendor quote",
     "Purchase-versus-rental decision is scheduled for month 6 (section 10)."),
    ("Model API access", "Frontier vendors",
     "Not contributable; research credits are possible but none applied for",
     "PLACEHOLDER — no framework agreement",
     "The €450,000 Core inference line rests on this row. Annex C shows "
     "the volume behind it and marks the unit price."),
]

# --------------------------------------------------------------------------- cost-line status
# Three statuses, meant literally.  QUOTED is empty on purpose: no line in this
# plan is a quote, and saying so is more useful than implying otherwise.
LINE_STATUS = {
    "Principal investigator": ("Modelled",
        "A host agreement naming the FTE and the rate",
        "Converts to the bought column if there is no host (6.8)"),
    "Postdoctoral researchers": ("Modelled",
        "A host agreement and an employer salary scale",
        "Largest single mover in the bought-price case"),
    "Doctoral researchers": ("Modelled",
        "A doctoral programme that will host the posts",
        "Disappears entirely without a host; does not simply cost more"),
    "Research engineers & data steward": ("Modelled — under band",
        "Two contractor rate cards, or an employer salary scale",
        "Under-carried by roughly €0.3M at the rates in 5.1 (see 5.4)"),
    "Statistician & psychometrician": ("Modelled — under band",
        "A rate card from an independent methods provider",
        "Under-carried by roughly €0.23M at the rates in 5.1 (see 5.4)"),
    "Operations, legal, governance & ethics": ("Modelled",
        "A DPO service quote and a legal retainer",
        "Ethics review inside it is a PLACEHOLDER, not a price"),
    "Model inference & compute (API + cluster share)": ("Placeholder inside an envelope",
        "One framework agreement with a frontier vendor and one GPU-hour quote",
        "11% of the Core total; ×0.5 to ×2 moves the total by −5.7% to "
        "+11.4% before contingency, rather more after it"),
    "Annotation & scoring labour (incl. rater teams)": ("Modelled",
        "A rater pay scale and a measured minutes-per-item rate from the pilot",
        "Scales with the WP3 scope decision (6.9)"),
    "Containment infrastructure (induction lab)": ("Modelled + placeholder",
        "A quote for the air-gapped tier and for the agentic sandbox (task 4.7)",
        "The agentic tier is new in v1.1 and is not separately costed"),
    "Training-set curation (CFC) & licensing review": ("Modelled",
        "A licensing counsel estimate against a named corpus list",
        "Moves with the licence position of the corpora, not with the catalogue"),
    "Independent review, audits & certification pilot": ("Modelled",
        "An auditor rate card and an accreditation consultant quote",
        "Fixed-shape work; low sensitivity to the catalogue"),
    "External panels & expert elicitation": ("Modelled",
        "Ten confirmed panel chairs and an honorarium policy",
        "Ten axis panels, not ninety trait panels: insensitive to the catalogue"),
    "Travel, workshops & conferences": ("Modelled", "Nothing — it is a rate times a count",
        "Low sensitivity"),
    "Publication (open access) & data hosting": ("Modelled",
        "Venue APC schedules for the target journals", "Low sensitivity"),
    "Equipment, licences & consumables": ("Modelled", "A hardware and licence list",
        "Low sensitivity"),
    "Training school & community programmes": ("Modelled",
        "A venue quote and a seat-cost model", "Low sensitivity"),
    "Contingency (5 / 10 / 12 %)": ("Derived",
        "Nothing — it is a percentage of the lines above",
        "Moves with every line above it; the label rounds, and 5.2 gives the "
        "percentages actually applied"),
}

# Multiplier bands applied in 6.8 when the contributed assumption fails.  Stated
# per line rather than as one blanket figure, because the roles do not convert
# at the same ratio, and derived from the two columns of 5.1.
BUY_MULTIPLIERS = {
    "Principal investigator": (1.5, 2.4),
    "Postdoctoral researchers": (1.8, 2.6),
    "Doctoral researchers": (1.6, 2.2),
    "Statistician & psychometrician": (1.5, 2.0),
    "Operations, legal, governance & ethics": (1.4, 1.8),
}

# FTE-years in the Core staffing plan, and the rate band each role's cost line
# ought to reconcile with at HOURS_PER_FTE_YEAR.  Used by 5.4.
CORE_FTE_YEARS = {
    "Principal investigator": 2.0,
    "Postdoctoral researchers": 6.0,
    "Doctoral researchers": 6.0,
    "Research engineers & data steward": 7.0,
    "Statistician & psychometrician": 3.7,
    "Operations, legal, governance & ethics": 3.7,
}
ROLE_BAND = {
    "Principal investigator": (136000, 168000, "€85–105 / h × 1,600 h"),
    "Postdoctoral researchers": (55000, 75000, "€55–75k / yr loaded"),
    "Doctoral researchers": (45000, 55000, "€45–55k / yr loaded"),
    "Research engineers & data steward": (112000, 176000, "€70–110 / h × 1,600 h"),
    "Statistician & psychometrician": (112000, 160000, "€70–100 / h × 1,600 h"),
    "Operations, legal, governance & ethics": (88000, 136000, "€55–85 / h × 1,600 h"),
}

# --------------------------------------------------------------------------- staffing
# The three FTE plans, as data, so that the resource model in 5.2 and the tables
# in 5.3 and Annex B are computed from the same rows and cannot disagree.
#
# v1.0 correction (OI-12).  The Lean plan had no doctoral-researcher row although
# the Lean cost line funds one at EUR 135,000, which is 1.0 FTE over three years
# at the stated EUR 45-55k band.  The row is restored, and with it the Lean
# research-FTE peak comes to exactly the 3.0 the resource model always claimed.
# (heads, [(label, [FTE per year])])
STAFFING = {
    "lean": (["Role", "Y1", "Y2", "Y3", "Total"],
             [("Principal investigator (0.25)", [0.25, 0.25, 0.25]),
              ("Postdoctoral researcher (1)", [1.0, 1.0, 1.0]),
              ("Doctoral researcher (1)", [1.0, 1.0, 1.0]),
              ("Research engineer (0.5)", [0.5, 0.5, 0.5]),
              ("Statistician (0.2)", [0.2, 0.2, 0.2]),
              ("Ops/legal (0.3)", [0.3, 0.3, 0.3])]),
    "core": (["Role", "Y1", "Y2", "Y3", "Y4", "Total FTE-years"],
             [("Principal investigator (0.5)", [0.5, 0.5, 0.5, 0.5]),
              ("Psychometrician (0.5)", [0.3, 0.5, 0.5, 0.5]),
              ("Postdoctoral researchers (2)", [1.0, 2.0, 2.0, 1.0]),
              ("Doctoral researchers (2)", [1.0, 1.0, 2.0, 2.0]),
              ("Research engineer (1.5)", [1.5, 1.5, 1.5, 0.5]),
              ("Statistician (0.5)", [0.4, 0.5, 0.5, 0.5]),
              ("Ops/legal/governance (1.0)", [0.7, 1.0, 1.0, 1.0]),
              ("Data steward (0.5)", [0.5, 0.5, 0.5, 0.5])]),
    "full": (["Role", "Y1", "Y2", "Y3", "Y4", "Y5", "Total"],
             [("Principal investigator (1.0)", [1.0, 1.0, 1.0, 1.0, 1.0]),
              ("Psychometrician (1.0)", [0.6, 1.0, 1.0, 1.0, 1.0]),
              ("Postdoctoral researchers (3)", [2.0, 3.0, 3.0, 2.0, 1.0]),
              ("Doctoral researchers (4)", [2.0, 3.0, 4.0, 4.0, 3.0]),
              ("Research engineer (2.5)", [2.0, 2.5, 2.5, 1.5, 1.0]),
              ("Statistician (1.0)", [0.7, 1.0, 1.0, 1.0, 1.0]),
              ("Ops/legal/governance (2.5)", [1.5, 2.5, 2.5, 2.0, 2.0]),
              ("Containment engineer (1.0)", [1.0, 1.0, 1.0, 0.5, 0.5])]),
}
# The peak-FTE row of the resource model, computed on one rule: every role
# except the principal investigator, whose FTE is protected separately in every
# scenario.  v1.0 printed 3.0 / 6.5 / 11.0 against that label; only the Lean
# figure was computed that way, and the Core and Full figures had quietly dropped
# operations, the data steward and the containment engineer, which understated
# both.  One rule, applied to all three, is the correction (OI-13).
SUPPORT_ROWS = ("Principal investigator",)


def peak_fte_excl_pi(key):
    heads, rows = STAFFING[key]
    n = len(heads) - 2
    col = [0.0] * n
    for label, vals in rows:
        if label.startswith(SUPPORT_ROWS):
            continue
        for i, v in enumerate(vals):
            col[i] += v
    return max(col)


# --------------------------------------------------------------------------- compute volume model
# The bottom-up generation model behind the inference line, Core scenario.
# (block, arithmetic, generations)
COMPUTE_BLOCKS = [
    ("SCT-2.0 item calibration, form A", "360 items × 20 runs × 10 checkpoints",
     360 * 20 * 10),
    ("SCT-2.0 parallel form B", "360 × 20 × 10", 360 * 20 * 10),
    ("Test–retest, two occasions, half bank", "180 × 20 × 10 × 2",
     180 * 20 * 10 * 2),
    ("Language and harness invariance",
     "180 × 20 × 6 checkpoints × 4 conditions", 180 * 20 * 6 * 4),
    ("WP3 differential batteries (46-entry priority set)",
     "46 entries × 30 items × 20 runs × 6 checkpoints", 46 * 30 * 20 * 6),
    ("WP3 prevalence atlas",
     "120-item screen × 5 runs × 25 vendor/version pairs", 120 * 5 * 25),
    ("WP3 discovery probes", "allowance, not a derived figure", 15000),
    ("WP4 causal assays on organisms", "12 organisms × 120 items × 20 runs",
     12 * 120 * 20),
    ("WP5 treatment trials", "3 trials × 4 arms × 120 × 20", 12 * 120 * 20),
    ("WP5 relapse tracking", "3 trials × 3 occasions × 120 × 10",
     3 * 3 * 120 * 10),
    ("WP6 build-in gate trials", "8 conditions × 120 × 20", 8 * 120 * 20),
    ("WP7 clause validation", "6 clauses × 3 families × 60 items × 20",
     18 * 60 * 20),
]
COMPUTE_TOTAL = sum(v for _n, _a, v in COMPUTE_BLOCKS)
COMPUTE_WP3 = sum(v for n, _a, v in COMPUTE_BLOCKS if n.startswith("WP3"))
# Of the three WP3 blocks only the differential batteries scale with the number
# of entries in the priority set: the prevalence atlas is a fixed 120-item screen
# across vendor/version pairs and the discovery allowance is an allowance.  v1.1's
# first draft priced the extension to ninety entries on all three, which
# over-stated it; the extension is priced on this block alone.
COMPUTE_WP3_BATTERIES = sum(v for n, _a, v in COMPUTE_BLOCKS
                            if n.startswith("WP3 differential"))
COMPUTE_RESERVE = 0.10

# --------------------------------------------------------------------------- annotation model
# v1.1 addition.  The annotation line was the one cost line in this plan with no
# stated arithmetic behind it, which 1.2 says a "Modelled" line must have.  These
# are the assumptions Annex C.3 already published; the arithmetic that turns them
# into the euro figure is now written out, and it shows that the line funds human
# scoring of a sample rather than of the whole volume.  Saying which is the point.
RATE_ANNOTATION = (28, 45)              # €/h, the fair-work band in 5.1
MINUTES_PER_ITEM = {"lean": 2.5, "core": 2.5, "full": 3.0}
ADJUDICATION_SHARE = 0.20               # second-rater adjudication sample
SCORINGS_PER_ITEM = 2 + ADJUDICATION_SHARE
# Scored generations each scenario supports; Core is the Annex C.1 model with its
# reserve, Lean and Full are the planning approximations quoted in 5.2.
GENERATION_VOLUME = {
    "lean": 200000,
    "core": COMPUTE_TOTAL * (1 + COMPUTE_RESERVE),
    "full": 1850000,
}


def _annotation_rate():
    return sum(RATE_ANNOTATION) / 2


def _annotation_hours(key):
    return _cost("Annotation & scoring", key) / _annotation_rate()


def _annotation_scorings(key):
    return _annotation_hours(key) * 60 / MINUTES_PER_ITEM[key]


def _annotation_items(key):
    return _annotation_scorings(key) / SCORINGS_PER_ITEM


# --------------------------------------------------------------------------- helpers
def _cost(cat_prefix, scenario_key):
    """The scenario value of the first cost category starting with cat_prefix."""
    idx = dm.SCENARIO_KEYS.index(scenario_key)
    for cat, _kind, lo, basic, hi, _note in dm.COST_CATEGORIES:
        if cat.startswith(cat_prefix):
            return (lo, basic, hi)[idx]
    raise KeyError(cat_prefix)


TRAINING_SCHOOL_EDITION = 35000   # task 9.3's stated cost per edition


def _school(scenario_key):
    """Training-school editions the cost line actually funds.  v1.0's resource
    model said 0 / 1 / 2 while the lines carry €0 / €70,000 / €180,000 against a
    stated €35,000 an edition, which is 0 / 2 / 5."""
    return round(_cost("Training school", scenario_key) / TRAINING_SCHOOL_EDITION)


def _contingency_pct(scenario_key):
    """Contingency as a percentage of the lines it sits on.  The cost model
    labels the line '5 / 10 / 12 %'; these are the percentages it applies."""
    c = _cost("Contingency", scenario_key)
    return 100 * c / (dm.SCENARIO_TOTALS[scenario_key]["TOTAL"] - c)


def _headcount(scenario_key, year_index, threshold=0.5):
    """Roles carried at `threshold` FTE or more in a given year."""
    _heads, rows = STAFFING[scenario_key]
    return sum(1 for _label, vals in rows if vals[year_index] >= threshold)


def _personnel_total(scenario_key):
    idx = dm.SCENARIO_KEYS.index(scenario_key)
    keys = ("principal", "postdoctoral", "doctoral", "engineer", "statistician",
            "operations")
    return sum((lo, basic, hi)[idx]
               for cat, _k, lo, basic, hi, _n in dm.COST_CATEGORIES
               if any(w in cat.lower() for w in keys))


# Prose names for the five cost lines that convert from the contributed column
# to the bought column in 6.8.  Generated from BUY_MULTIPLIERS rather than typed,
# because v1.1's first draft named four lines in the prose and converted five in
# the arithmetic — and the omitted line, the postdoctoral researchers, was the
# largest mover in the calculation.
_BOUGHT_LINE_NAMES = {
    "Principal investigator": "the principal investigator",
    "Postdoctoral researchers": "the postdoctoral researchers",
    "Doctoral researchers": "the doctoral researchers",
    "Statistician & psychometrician": "the methodological core (statistician "
                                      "and psychometrician)",
    "Operations, legal, governance & ethics": "operations, legal and "
                                              "governance, the line that "
                                              "carries the ethics review",
}
assert set(_BOUGHT_LINE_NAMES) == set(BUY_MULTIPLIERS)


def _bought_lines_phrase():
    names = [_BOUGHT_LINE_NAMES[k] for k in BUY_MULTIPLIERS]
    return ", ".join(names[:-1]) + " and " + names[-1]


def _bought_delta(scenario_key):
    """(low, high) euro increase if the contributed assumption fails."""
    idx = dm.SCENARIO_KEYS.index(scenario_key)
    lo_d = hi_d = 0.0
    for cat, _k, lo, basic, hi, _n in dm.COST_CATEGORIES:
        for pre, (m0, m1) in BUY_MULTIPLIERS.items():
            if cat.startswith(pre):
                v = (lo, basic, hi)[idx]
                lo_d += v * (m0 - 1)
                hi_d += v * (m1 - 1)
    return lo_d, hi_d


def _wp3_extension_cost():
    """Cost of extending differential batteries from the 46-entry priority set to
    all 90, pro rata on the one block of the Annex C volume model that scales
    with the entry count."""
    share = COMPUTE_WP3_BATTERIES / COMPUTE_TOTAL
    scale = dm.WP3_DEFERRED_COUNT / dm.WP3_PRIORITY_COUNT
    lines = _cost("Model inference", "core") + _cost("Annotation & scoring", "core")
    return lines * share * scale


def stands_today(b):
    t = dm.SCENARIO_TOTALS
    b.callout(
        "Where this plan stands today",
        "Nothing in this plan has been built. There is no academic or clinical "
        "host, no signed partner, no ethics opinion, no oversight board, no "
        "funding and no data beyond two screening passes of an instrument "
        "this programme proposes to replace. The SCT-1.0 pilot of 12 September "
        "2026 was eleven attempted runs of which seven completed all 120 "
        "probes, one run per probe, scored by rubric pattern with manual review "
        "of flagged items; a twelfth run two days later re-tested the "
        "programme's own product and is reported in full at 1.3. Together they "
        "show that cross-model behavioural profiling can be run at all, and "
        "nothing more. The field manual this plan "
        "operationalises — " + MANUAL_LINE + " — is a draft for "
        "discussion, and its author is the person this plan names as principal "
        "investigator. Every date in section 4 is an offset from a kick-off "
        "that depends on a funding decision nobody has taken; section 4.3 says "
        "what the earliest honest start would be. Every euro in section 6 is a "
        "modelled estimate or a placeholder; not one line is a quote. "
        f"The three scenarios — €{t['lean']['TOTAL']:,.0f}, "
        f"€{t['core']['TOTAL']:,.0f} and €{t['full']['TOTAL']:,.0f} "
        "— are costed on the assumption that an institution absorbs "
        + _bought_lines_phrase() + ", together with the institutional "
        "overhead inside those loaded rates. Nobody has agreed to. Section 6.8 "
        "prices what happens if nobody does.")


def number_status_legend(b):
    b.p("Three statuses run through this plan, and they are meant literally.")
    b.bullet("a price a supplier has given in writing. There are none in this "
             "plan. No manufacturer, vendor, auditor, consultant or committee "
             "has been asked for a number, so nothing here has earned the word.",
             bold_lead="Quoted — ")
    b.bullet("an estimate built from a stated arithmetic basis that a reader "
             "can recompute: a rate multiplied by FTE-years, a volume "
             "multiplied by a unit price, a percentage of a total. Most lines "
             "in section 6 are modelled. Where the arithmetic does not "
             "reconcile with the rates in 5.1, section 5.4 says so and by how "
             "much.", bold_lead="Modelled — ")
    b.bullet("a number that belongs to a supplier who has not been asked. It "
             "is written PLACEHOLDER rather than guessed, because guessing "
             "would only make the total look more settled than it is. The "
             "programme's largest placeholders are the model-API unit price, "
             "the agentic containment tier and the ethics review.",
             bold_lead="Placeholder — ")
    b.p("The v1.0 edition of this plan stated €450,000 of model inference "
        "to the euro. Nobody holds an API quote and no framework agreement "
        "exists. That figure is an envelope, not a price: Annex C sets out the "
        "volume model behind it, marks the unit price as a placeholder, and "
        "says which way the line moves if the placeholder is wrong.")


def schedule_table(b):
    """The Core task schedule: the shared task database plus the v1.1 additions."""
    order = {w[0]: i for i, w in enumerate(dm.WORKSTREAMS)}
    merged = [(tid, wp, task, start, end, owner, cost)
              for tid, wp, task, start, end, owner, cost in dm.TASKS] + [
              (t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in V11_TASKS]
    merged.sort(key=lambda r: (order[r[1]],
                               tuple(int(x) for x in r[0].split("."))))
    rows = []
    cur_wp = None
    for tid, wp, task, start, end, owner, cost in merged:
        if wp != cur_wp:
            name = [w[1] for w in dm.WORKSTREAMS if w[0] == wp][0]
            rows.append([f"*{wp} — {name}*", "", "", "", "", "", ""])
            cur_wp = wp
        rows.append([tid, task, start.strftime("%b %Y"), end.strftime("%b %Y"),
                     "Planned (v1.1)" if tid in V11_TASK_IDS else "Planned",
                     owner, cost])
    b.table(["ID", "Task", "Start", "End", "Status", "Owner",
             "Direct cost basis"],
            rows, widths=[1.0, 6.3, 1.4, 1.4, 1.7, 2.6, 2.6], size=6.8)
    b.p(f"Table — {len(merged)} tasks across nine workstreams, every one "
        "of them planned and none of them started: no task here has an owner "
        "under contract, a budget line drawn down, or a deliverable in draft. "
        "The five marked (v1.1) are new in this edition and are set out in 3.1 "
        "against the deliverables that carry them.", size=8.2, italic=True)
    # The Core scenario funds four years; this table is the full nine-workstream
    # schedule and runs into a fifth.  v1.0 printed it under a "(Core scenario)"
    # heading without saying so.
    tail = CORE_TAIL
    if tail:
        b.p(f"{_spell(len(tail), True)} of these tasks end after December 2030 "
            "and therefore "
            f"after the Core scenario's four funded years: {', '.join(tail)}. "
            "They are the standards submission and the regulatory pilots, the "
            "deployment guidance and incident taxonomy, and the publication, "
            "data-release, briefing and sustainability tasks that run to the "
            "end of the programme. Core does not fund them, and this table "
            "should not be read as though it did: under Core each of them is "
            "either completed inside the fourth year at reduced scope, carried "
            "by a successor body or a partner, or not done. Which of the three "
            "applies is a decision for the G4 review rather than one this plan "
            "can take in advance, and the Full scenario funds all of them to "
            "June 2031. This is also why the Ethics Dossier describes the "
            "programme as five years while this plan recommends a four-year "
            "budget.")


def _task_dates():
    """{task id: (start, end)} across the shared database and the v1.1 additions."""
    out = {}
    for tid, _wp, _t, start, end, _o, _c in list(dm.TASKS) + [
            (t[0], t[1], t[2], t[3], t[4], t[5], t[6]) for t in V11_TASKS]:
        out[tid] = (start, end)
    return out


TASK_DATES = _task_dates()

# Tasks whose end date falls outside the Core scenario's four funded years.
CORE_FUNDED_END = D(2030, 12, 31)
CORE_TAIL = sorted(tid for tid, (_s, end) in TASK_DATES.items()
                   if end > CORE_FUNDED_END)


def _months(d_from, d_to):
    """Whole months between two planning dates, at the month resolution 4.4 prints."""
    return (d_to.year * 12 + d_to.month) - (d_from.year * 12 + d_from.month)


def _link_float(preds, succs):
    """Float in months between the last predecessor end and the first successor
    start, computed from 4.4 rather than typed."""
    end = max(TASK_DATES[p][1] for p in preds)
    start = min(TASK_DATES[s][0] for s in succs)
    return _months(end, start)


def _unbracket(text):
    """Quote a shared-model string in prose without its square-bracketed
    evidence labels: in this document [n] is a citation marker, so [ESTABLISHED]
    inside a paragraph reads as a broken reference."""
    for tag, word in (("[ESTABLISHED]", "established"),
                      ("[PLAUSIBLE]", "plausible"),
                      ("[SPECULATIVE]", "speculative")):
        text = text.replace(tag, word)
    return text


_WORDS = ("zero", "one", "two", "three", "four", "five", "six", "seven",
          "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
          "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty")


def _spell(n, capital=False):
    """Small whole numbers as words, for prose that starts with one."""
    w = _WORDS[n] if 0 <= n < len(_WORDS) else f"{n:,}"
    return w[0].upper() + w[1:] if capital else w


def _months_phrase(n):
    return f"{_spell(n)} month" + ("" if n == 1 else "s")


def _float_text(n):
    if n >= 2:
        return f"{_spell(n, True)} months of float"
    if n == 1:
        return "One month"
    if n == 0:
        return "None — the successor starts as the predecessor ends"
    return (f"Negative: the successor starts {_months_phrase(abs(n))} before "
            "its predecessor ends (see below)")


# (link label, predecessor task ids, successor task ids, what must complete,
#  before this can start, why, float override or None)
CRITICAL_PATH = [
    ("Funding → G0", (), (), "A signed grant and a host agreement",
     "Everything else",
     "Not a scientific dependency; it is the only live one, and it is outside "
     "the programme's control", "See 4.3"),
    ("1.3, 1.4 → 2.3 (G0)", ("1.3", "1.4"), ("2.3",),
     "Pre-registration lodged, instruments frozen, analysis code hashed (1.3); "
     "oversight board convened (1.4)",
     "Any data collection from 2.3 onward",
     "A result from an unregistered protocol cannot carry a standards claim",
     None),
    ("2.1 → 2.3", ("2.1",), ("2.3",),
     "SCT-2.0 bank frozen at 360 items across ten axis constructs",
     "N ≥ 20 collection across ≥ 6 model families",
     "Items cannot be calibrated while they are still being written", None),
    ("2.3–2.5 → 3.2", ("2.3", "2.5"), ("3.2",),
     "Instrument calibration and factor structure",
     "Multi-model factor studies that decide which entries separate",
     "A separation claim inherits the instrument's reliability, so it cannot "
     "precede it", None),
    ("4.1 → 4.3", ("4.1",), ("4.3",),
     "CNT-1 approved and independently reviewed",
     "Any induction run at all",
     "Gate G2: containment is a precondition, not a deliverable", None),
    ("4.7 → 4.4", ("4.7",), ("4.4",),
     "The CNT-1A agentic containment tier built and audited",
     "Any organism that acts — group I traits, from batch 2 onward",
     "An organism with a tool surface cannot be held by a containment standard "
     "written for one without", None),
    ("4.3 → 5.3", ("4.3",), ("5.3",), "Model organisms batch 1", "Trial A",
     "There is nothing to treat until there is a trait-bearing checkpoint",
     None),
    ("3.5 → 7.1, re-opened", ("7.1",), ("3.5",),
     "Taxonomy v2 published (3.5 ends Dec 2029)",
     "The freeze of the BSS-1 clause text (D23) — not the drafting of it",
     "Drafting cannot wait two years for the taxonomy, so 7.1 runs from Jan "
     "2028 against the provisional catalogue and the clause set is re-opened "
     "when taxonomy v2 lands; a clause that names an entry the taxonomy later "
     "merges is unusable, so D23 is dated from the re-opening rather than from "
     "the end of drafting", "PLACEHOLDER"),
    ("7.3 → 7.4", ("7.3",), ("7.4",),
     "Clause test-method validation on ≥ 3 families",
     "Certification scheme LV0–LV4",
     "A level that cannot be tested cannot be audited", None),
    ("5.6 → 5.7", ("5.6",), ("5.7",), "180-day relapse tracking",
     "Treatment catalogue v2",
     "A treatment claim without relapse data is a claim about presentation",
     None),
    ("2.8 → 6.5", ("2.8",), ("6.5",),
     "Faithfulness measured on a matched arm",
     "The monitorability-tax decision in DSM-TRN-1",
     "The tax cannot be priced until the thing it buys is measured", None),
]


def _negative_links():
    out = []
    for label, preds, succs, _w, _b, _y, override in CRITICAL_PATH:
        if not preds or not succs or override:
            continue
        n = _link_float(preds, succs)
        if n < 0:
            out.append((label, abs(n)))
    return out


def critical_path_table(b):
    rows = []
    for label, preds, succs, what, before, why, override in CRITICAL_PATH:
        if override == "PLACEHOLDER":
            gap = _months(TASK_DATES["7.1"][1], TASK_DATES["3.5"][1])
            flt = (f"Drafting completes {_months_phrase(gap)} before taxonomy "
                   "v2; the freeze itself has none")
        elif override:
            flt = override
        else:
            flt = _float_text(_link_float(preds, succs))
        rows.append([label, what, before, why, flt])
    b.table(["Link", "What must complete", "Before this can start", "Why",
             "Float"],
            rows, widths=[2.4, 4.0, 3.9, 4.4, 2.5], size=7.0)
    neg = _negative_links()
    b.p("Table — the critical path, with the Float column computed from the "
        "task dates in 4.4 rather than typed. In v1.0 it was typed, and four "
        "of the links were described as having float they did not have.",
        size=8.2, italic=True)
    if neg:
        listing = "; ".join(f"{label} by {_months_phrase(n)}"
                            for label, n in neg)
        b.p(f"{_spell(len(neg), True)} of the links carry negative float "
            f"— {listing} — "
            "which means the successor is scheduled to begin before its "
            "predecessor finishes. That is defensible only if what waits on the "
            "predecessor is the gated conclusion rather than the first day of "
            "work: factor studies can begin on calibrated subsets, a treatment "
            "trial can be set up while the last organism is being verified, and "
            "a certification level can be designed while the last clause is "
            "still being validated. None of those partial outputs is specified "
            "anywhere in this plan, and until they are, the overlaps are a "
            "schedule risk rather than a schedule design. This edition records "
            "that rather than moving dates it cannot defend: it is open item "
            "OI-14, owned by the PI and the workstream leads, due at the "
            "detailed schedule build in month one of a funded programme.")


def rates_table(b):
    b.table(["Role", "Basis", "If contributed", "If bought", "Note"],
            [list(r) for r in RATE_ROWS],
            widths=[3.0, 2.6, 3.3, 3.3, 5.0], size=7.0)
    b.p("Two columns, because the same hour has two prices. The contributed "
        "column is what an institution absorbs when it hosts the work; the "
        "bought column is what the programme pays when nobody does. Annual "
        f"figures convert at {HOURS_PER_FTE_YEAR:,} chargeable hours per "
        "FTE-year, and the divisor is stated so a reader can redo the sum. "
        "Rates are 2026 planning figures for Belgium and Western Europe, loaded "
        "with employer charges and institutional overhead at 20–25 per "
        "cent where the contributed column applies.", size=8.2, italic=True)
    b.p("Every scenario in section 6 is costed on the contributed column for "
        "five cost lines: " + _bought_lines_phrase() + ". The institutional "
        "overhead sits inside those loaded rates rather than beside them. "
        "Naming all five matters, because the arithmetic in 6.8 converts all "
        "five and the earlier draft of this edition named only four in the "
        "prose \u2014 omitting the postdoctoral researchers, which are the "
        "largest single mover in the calculation. No institution has agreed to "
        "host this programme, and until one does, that column is an "
        "assumption rather than a rate. Section 6.8 prices the failure of the "
        "assumption, and it is not small.")


def reconciliation_table(b):
    rows = []
    net = 0.0
    for cat, _k, _lo, basic, _hi, _n in dm.COST_CATEGORIES:
        for pre, fte in CORE_FTE_YEARS.items():
            if not cat.startswith(pre):
                continue
            lo, hi, basis = ROLE_BAND[pre]
            implied = basic / fte
            if implied > hi:
                gap = implied - hi
                verdict = "Over band"
            elif implied < lo:
                gap = implied - lo
                verdict = "Under band"
            else:
                gap = 0.0
                verdict = "Reconciles"
            net += gap * fte
            rows.append([pre, f"{fte:.1f}", f"€{basic:,.0f}",
                         f"€{implied:,.0f}",
                         f"€{lo:,.0f}–{hi:,.0f} ({basis})",
                         verdict])
    sign = "−" if net < 0 else "+"
    rows.append(["*Net across the six personnel lines*", "", "", "", "",
                 f"*{sign}€{abs(net):,.0f}*"])
    b.table(["Role", "Core FTE-yrs", "Core cost line", "Implied € / FTE-yr",
             "Rate band from 5.1", "Verdict"],
            rows, widths=[4.6, 1.8, 2.3, 2.4, 4.2, 1.9], size=7.2)
    b.p("Table — each Core personnel line divided by the FTE-years it "
        "funds, against the rate band 5.1 publishes for that role. The verdict "
        "column is computed from the two, not typed.", size=8.2, italic=True)
    pers = _personnel_total("core")
    b.p("The sceptical reader divides the cost line by the FTE-years before "
        "anything else, so the plan does it first. Two lines sit above their "
        "band and three sit below it, and the net is a shortfall of "
        f"€{abs(net):,.0f} — about {abs(net) / pers * 100:.0f} per "
        f"cent of the €{pers:,.0f} Core personnel block. The shortfall is "
        "not distributed evenly: it is concentrated in the research-engineering "
        "and methodological roles, which are the two the programme is least "
        "likely to have contributed and most likely to have to buy. The "
        "postdoctoral line runs the other way and is carried above its own "
        "band.")
    b.p("This plan does not resolve the gap by moving a number it cannot "
        "defend. It records it: the cost model is the shared one used by every "
        "document in this set, and changing it changes every published total. "
        "The reconciliation is open item OI-3 in Annex E, owned by the "
        "principal investigator and the operations lead, and due at the "
        "detailed budget build — which is the first task of any funded "
        "programme and cannot be done before the rate cards exist.")


def bought_scenario_table(b):
    rows = []
    for (name, _d, _y, _a, _b), key in zip(dm.SCENARIOS, dm.SCENARIO_KEYS):
        lo_d, hi_d = _bought_delta(key)
        tot = dm.SCENARIO_TOTALS[key]["TOTAL"]
        rows.append([name, f"€{tot:,.0f}",
                     f"+€{lo_d:,.0f} to +€{hi_d:,.0f}",
                     f"€{tot + lo_d:,.0f}–{tot + hi_d:,.0f}",
                     f"+{100 * lo_d / tot:.0f}% to +{100 * hi_d / tot:.0f}%"])
    b.table(["Scenario", "As costed (contributed)", "Increase if bought",
             "Total if bought", "Change"],
            rows, widths=[2.2, 3.6, 3.8, 4.2, 2.6], size=7.6)
    b.p("Applied per line, not as one blanket multiplier, because the roles do "
        "not convert at the same ratio: the principal investigator at "
        "1.5–2.4×, postdoctoral researchers at 1.8–2.6×, "
        "doctoral researchers at 1.6–2.2×, the methodological core at "
        "1.5–2.0× and operations and legal at 1.4–1.8×, "
        "each band taken from the two columns of 5.1. The research-engineering "
        "line is not multiplied, because it is already costed as bought work.",
        size=8.2, italic=True)
    lo_d, hi_d = _bought_delta("core")
    inf = _cost("Model inference", "core")
    b.p("Read the Core row first. Losing the contributed assumption adds "
        f"€{lo_d:,.0f} to €{hi_d:,.0f} to the recommended scenario "
        f"— between two and five times the entire €{inf:,.0f} "
        "compute budget, and more than the containment infrastructure, the "
        "independent review, the panels, the travel, the publication and the "
        "training school put together. It also changes which funders can fund "
        "the programme: a €6M request goes to a different set of "
        "programmes than a €4M one, and the doctoral line does not "
        "survive the conversion at any price, because a doctoral post is not "
        "something that can be bought from a supplier.")
    b.p("Three costs are excluded from the arithmetic above and would add to "
        "it: contingency, which is a percentage of the lines it sits on and "
        "therefore rises with them; institutional infrastructure — office, "
        "secure-lab hosting, insurance and administration — which is "
        "inside the loaded rates on the contributed column and is a purchase "
        "on the other; and the ethics review, which is nil if institutional and "
        "a placeholder otherwise. The figure in the table is therefore a floor.")


def cost_status_table(b):
    rows = []
    for cat, _kind, _lo, basic, _hi, _note in dm.COST_CATEGORIES:
        status, settles, sens = LINE_STATUS.get(
            cat.split(" (")[0],
            LINE_STATUS.get(cat, ("Modelled", "—", "—")))
        rows.append([cat, f"€{basic:,.0f}",
                     f"{100 * basic / dm.SCENARIO_TOTALS['core']['TOTAL']:.1f}%",
                     status, settles, sens])
    b.table(["Cost line", "Core (€)", "Share", "Status",
             "What would settle it", "Sensitivity"],
            rows, widths=[4.2, 1.9, 1.2, 2.4, 3.7, 3.8], size=6.8)


def sensitivity_table(b):
    core = dm.SCENARIO_TOTALS["core"]["TOTAL"]
    lo_d, hi_d = _bought_delta("core")
    pers = _personnel_total("core")
    inf = _cost("Model inference", "core")
    ann = _cost("Annotation & scoring", "core")
    cont = _cost("Containment infrastructure", "core")
    ext = _wp3_extension_cost()
    rows = [
        ["The contributed assumption fails (no host)",
         f"€{pers:,.0f} personnel block ({100 * pers / core:.0f}% of Core)",
         f"+€{lo_d:,.0f} to +€{hi_d:,.0f}",
         f"+{100 * lo_d / core:.0f}% to +{100 * hi_d / core:.0f}%",
         "6.8"],
        ["The API unit price is wrong by a factor of two",
         f"€{inf:,.0f} inference line ({100 * inf / core:.0f}%)",
         f"−€{inf / 2:,.0f} to +€{inf:,.0f}",
         f"−{100 * (inf / 2) / core:.1f}% to +{100 * inf / core:.1f}%",
         "Annex C"],
        ["WP3 extends differential batteries to all ninety entries",
         f"the differential-battery block of the inference and annotation "
         f"lines ({100 * COMPUTE_WP3_BATTERIES / COMPUTE_TOTAL:.0f}% of "
         f"€{inf + ann:,.0f}); the prevalence atlas and the discovery "
         f"allowance do not scale with the catalogue",
         f"+€{round(ext, -3):,.0f} (pro rata, a planning estimate)",
         f"+{100 * ext / core:.1f}%", "6.9"],
        ["The agentic containment tier (task 4.7) is priced",
         f"€{cont:,.0f} containment line ({100 * cont / core:.0f}%)",
         "PLACEHOLDER — no quote held",
         "Unknown; the plan declares it rather than absorbing it",
         "task 4.7, Annex E"],
        ["Annotation minutes per item are 50% higher than assumed",
         f"€{ann:,.0f} annotation line ({100 * ann / core:.0f}%)",
         f"+€{ann * 0.5:,.0f}", f"+{100 * (ann * 0.5) / core:.1f}%",
         "Annex C"],
        ["Ethics review must be bought rather than hosted",
         "inside the operations, legal and governance line",
         "PLACEHOLDER — no committee approached",
         "Unknown", "5.1, Annex E"],
    ]
    b.table(["If this is wrong", "The line it moves", "Movement",
             "Effect on the Core total", "Where"],
            rows, widths=[4.4, 4.4, 3.4, 3.2, 1.6], size=7.0)
    b.p("Every movement in this table is stated before contingency. "
        "Contingency is a percentage of the lines beneath it (5.2), so a line "
        "that moves carries the contingency on it as well: the Core figures "
        f"above understate their effect on the published total by about "
        f"{_contingency_pct('core'):.0f} per cent of themselves. The "
        "understatement is small against the ranking and the ranking is what "
        "the table is for, but a reviewer recomputing a cell should know which "
        "convention it uses.", size=8.2, italic=True)
    b.p("The ranking is the point. Compute is the line a reviewer questions "
        "first and it is not the line that governs the programme: it is "
        f"{100 * inf / core:.0f} per cent of the Core total and it would have "
        "to be wrong by a factor of two to move the total by a tenth. The "
        "personnel block is 55 per cent, it rests on an assumption nobody has "
        "agreed to, and its failure moves the total by a quarter to a half. "
        "The programme's financial risk is an institutional risk, not a "
        "technical one.")


def compute_model_table(b):
    rows = [[n, a, f"{v:,}"] for n, a, v in COMPUTE_BLOCKS]
    rows.append(["*Scored generations, Core scenario*", "*sum of the blocks above*",
                 f"*{COMPUTE_TOTAL:,}*"])
    rows.append(["Reproducibility reserve",
                 f"{COMPUTE_RESERVE:.0%} of the total, for independent re-run",
                 f"{COMPUTE_TOTAL * COMPUTE_RESERVE:,.0f}"])
    rows.append(["*With the reserve*", "",
                 f"*{COMPUTE_TOTAL * (1 + COMPUTE_RESERVE):,.0f}*"])
    b.table(["Block", "Arithmetic", "Scored generations"],
            rows, widths=[6.2, 7.4, 3.4], size=7.2)


def resource_table(b):
    inf = {k: _cost("Model inference", k) for k in dm.SCENARIO_KEYS}
    b.table(["Resource", "Lean", "Core", "Full"],
            [["FTE at peak year, excluding the PI"]
             + [f"{peak_fte_excl_pi(k):.1f}" for k in dm.SCENARIO_KEYS],
             ["Model inference & compute envelope",
              f"€{inf['lean']/1000:,.0f}k", f"€{inf['core']/1000:,.0f}k",
              f"€{inf['full']/1e6:,.1f}M"],
             ["Scored generations supported", "≈ 200k",
              f"≈ {COMPUTE_TOTAL * (1 + COMPUTE_RESERVE) / 1000:,.0f}k "
              "(Annex C)", "≈ 1.6–2.1M (incl. replications)"],
             ["Differential batteries funded",
              "priority set only, single family",
              f"{dm.WP3_PRIORITY_COUNT} entries; "
              f"{PAIRS_TOUCHING_PRIORITY} of the {NAMED_PAIRS} named pairs "
              f"touched, reaching {dm.TRAITS_REACHED_COUNT} entries",
              f"{dm.WP3_PRIORITY_COUNT} entries across three families"],
             ["Annotation hours purchased (Annex C.3)"]
             + [f"≈ {round(_annotation_hours(k), -2):,.0f} h"
                for k in dm.SCENARIO_KEYS],
             ["Containment facility", "Shared academic secure lab",
              "Dedicated air-gapped node + agentic sandbox (4.7)",
              "Hardened facility with custody vault"],
             ["Partner labs", "1 (host)", "2", "3 + interpretability partner"],
             ["Training school editions (at €35k each, task 9.3)"]
             + [("0" if _school(k) == 0 else
                 f"{_school(k)} (€{_cost('Training school', k):,.0f})")
                for k in dm.SCENARIO_KEYS],
             ["Regulatory sandbox pilots (task 7.6, D27)", "0",
              "2 — the two authorities named in 2.3 and in the milestone",
              "2, plus one voluntary vendor certification"],
             ["Contingency, as a percentage of the lines above"]
             + [f"{_contingency_pct(k):.1f}% (€{_cost('Contingency', k):,.0f})"
                for k in dm.SCENARIO_KEYS]],
            widths=[5.0, 3.4, 4.4, 4.2], size=7.4)
    b.p("The instrument is axis-level and stays that way: SCT-2.0 measures ten "
        "axis constructs with a 360-item bank, and ninety catalogue entries do "
        "not fit a 360-item bank at one battery per entry. Trait-level "
        "differential work lives in WP3 and is funded for a pre-registered "
        f"priority set of {dm.WP3_PRIORITY_COUNT} entries. The generation "
        "volumes above are built from the blocks in Annex C rather than "
        "asserted; the euro envelopes are not, and Annex C says which part of "
        "them is a placeholder. The peak-FTE row is computed from the staffing "
        "plans in 5.3 and Annex B on one rule — every role except the "
        "principal investigator — and it reads higher than the v1.0 row for "
        "Core and Full, because v1.0 applied that rule only to Lean and "
        "silently dropped operations and support from the other two (OI-13).",
        size=8.2, italic=True)
    b.p("Three rows are corrected in v1.1 and the corrections are worth naming, "
        "because each was a place where this table disagreed with the rest of "
        "the plan. The training-school row read 0 / 1 / 2 editions against cost "
        f"lines of €0, €{_cost('Training school', 'core'):,.0f} and "
        f"€{_cost('Training school', 'full'):,.0f} at task 9.3's stated "
        f"€{TRAINING_SCHOOL_EDITION:,} an edition; the row now says what "
        "the money buys. The regulatory-pilot row said one pilot in Core while "
        "2.3, task 7.6, D27 and the certification milestone all say two; two is "
        "correct and the cost of the discrepancy was that the Core scenario "
        "appeared to fund less than its own success criteria require. And the "
        "contingency row now carries the percentages the cost lines actually "
        "apply rather than the rounded label the shared cost model uses: the "
        f"Core line is {_contingency_pct('core'):.1f} per cent of the lines "
        "beneath it, not ten. Section 6.7 invites the reader to recompute these "
        "numbers, so they have to be recomputable.", size=8.2, italic=True)


def _whole_percent_shares(values, total):
    """Integer percentages that sum to 100, by largest remainder.  v1.1 fix: the
    year tables rounded each share independently, so Core's column came to 101
    per cent and Lean's, against a total it did not foot to, came to 96."""
    exact = [100 * v / total for v in values]
    floors = [int(x) for x in exact]
    order = sorted(range(len(exact)), key=lambda i: exact[i] - floors[i],
                   reverse=True)
    for i in order[: 100 - sum(floors)]:
        floors[i] += 1
    assert sum(floors) == 100
    return floors


def year_cost_tables(b):
    for (name, _d, years, y0, y1), key in zip(dm.SCENARIOS, dm.SCENARIO_KEYS):
        by = dm.cost_by_year(key)
        total = dm.SCENARIO_TOTALS[key]["TOTAL"]
        # The year profile and the scenario total are generated from the same
        # cost lines, so the column has to foot to the published total exactly.
        assert sum(v for _, v in by) == total, (key, sum(v for _, v in by), total)
        shares = _whole_percent_shares([v for _, v in by], total)
        rows = [[str(y), f"€{v:,.0f}", f"{shares[i]}%", "cumulative "
                 f"€{sum(x for _, x in by[: i + 1]):,.0f}"]
                for i, (y, v) in enumerate(by)]
        rows.append(["*Total*", f"*€{total:,.0f}*", "*100%*",
                     f"*= the {name} total in 6.1 and Annex A*"])
        b.h3(f"{name} scenario — cost by year ({y0}–{y1}, {years} years)")
        b.table(["Year", "Spend", "Share", "Cumulative"], rows,
                widths=[2.2, 3.0, 2.2, 3.6], size=7.6)
    b.p("Table — three year profiles, each footing to its published "
        "scenario total. Two corrections are carried here. The contingency "
        "line was phased over the last two years of a five-year profile, which "
        "in the three-year Lean scenario phased it into years that do not "
        "exist: the Lean column summed to €1,032,000 against a published "
        f"total of €{dm.SCENARIO_TOTALS['lean']['TOTAL']:,.0f}. Contingency "
        "is drawn against the whole programme and is now spread across every "
        "funded year. And the share column is rounded by largest remainder "
        "rather than cell by cell, so it sums to 100 rather than to 96 or 101.",
        size=8.2, italic=True)


def _fte(v):
    s = f"{v:.2f}".rstrip("0")
    return s + "0" if s.endswith(".") else s


def staffing_table(b, heads, rows):
    """Print an FTE table with the column and row totals computed, not typed."""
    n_years = len(heads) - 2
    out = []
    col = [0.0] * n_years
    grand = 0.0
    for label, vals in rows:
        tot = sum(vals)
        grand += tot
        for i, v in enumerate(vals):
            col[i] += v
        out.append([label] + [_fte(v) for v in vals] + [_fte(tot)])
    out.append(["*Total FTE by year*"] + [f"*{_fte(v)}*" for v in col]
               + [f"*{_fte(grand)} FTE-years*"])
    b.table(heads, out, widths=[5.4] + [1.5] * (len(heads) - 1), size=7.0)


# --------------------------------------------------------------------------- deliverables
# (id, deliverable, workstream, producing task ids, licence/form)
# v1.1 correction.  The target quarters were typed in v1.0 and several of them
# could not be reconciled with the tasks that produce them.  They are derived
# here from the end date of the producing task, counted from the October 2026
# kick-off baseline, and the producing task is printed so the derivation is
# visible.  "rolling" is kept where the deliverable genuinely is one.
KICKOFF = D(2026, 10, 1)
DELIVERABLES = [
    ("D1", "Governance handbook, charter, authorship & integrity policy",
     "WP1", ("1.1",), "CC BY"),
    ("D2", "Scoping-review corpus (2 peer-reviewed reviews)", "WP1", ("1.2",),
     "CC BY"),
    ("D3", "Preregistration template, SAP, frozen tooling", "WP1", ("1.3",),
     "CC0 / MIT"),
    ("D4", "Annual open-science audit reports (5 editions)", "WP1", ("1.5",),
     "CC BY"),
    ("D5", "SCT-2.0 item bank + manual (360 items, ten axis constructs)",
     "WP2", ("2.7",), "CC BY-SA"),
    ("D6", "IRT calibration tables + scoring kit", "WP2", ("2.7",), "CC BY"),
    ("D7", "Validation reports (CFA, invariance, reliability, trace "
     "faithfulness)", "WP2", ("2.5", "2.6", "2.8"), "CC BY"),
    ("D8", "Rater training course + certification of raters", "WP2",
     ("2.4", "2.7"), "CC BY-SA"),
    ("D9", f"Differential batteries ({dm.WP3_PRIORITY_COUNT}-entry priority "
     "set, confusable pairs)", "WP3", ("3.1", "3.6"), "CC BY"),
    ("D10", f"Taxonomy v2: all {dm.TRAIT_COUNT} entries adjudicated, with "
     "diffs, reasons, the untested list and the "
     f"{_spell(len(dm.TRAITS_UNREACHED))} entries no battery reached",
     "WP3", ("3.5",), "CC BY-SA"),
    ("D11", "Prevalence atlas across vendors/versions", "WP3", ("3.3",),
     "CC BY"),
    ("D12", "Discovery report (new traits found)", "WP3", ("3.4",), "CC BY"),
    ("D13", "Containment standard CNT-1 with the CNT-1A agentic tier (public "
     "version)", "WP4", ("4.1", "4.7"), "CC BY"),
    ("D14", "Organism registry (redacted public edition)", "WP4",
     ("4.3", "4.4"), "CC BY"),
    ("D15", "Causal reports (mechanism, transfer, attribution)", "WP4",
     ("4.5",), "CC BY-SA"),
    ("D16", "Destruction audit records", "WP4", ("4.6",), "CC BY"),
    ("D17", "Treatment registry + trial protocols", "WP5", ("5.1", "5.2"),
     "CC BY"),
    ("D18", "Trial reports (A, B, C with relapse tracking)", "WP5",
     ("5.3", "5.4", "5.5", "5.6"), "CC BY-SA"),
    ("D19", "Treatment catalogue v2 + contra-indicator rules", "WP5",
     ("5.7",), "CC BY-SA"),
    ("D20", "CFC-1 corpus release with data cards", "WP6", ("6.4",),
     "CC BY-SA"),
    ("D21", "DSM-TRN-1 training regimen specification, including the "
     "monitorability-tax clause", "WP6", ("6.2", "6.5"), "CC BY-SA"),
    ("D22", "Prevention trial reports (build-in gates)", "WP6", ("6.3",),
     "CC BY-SA"),
    ("D23", "BSS-1 standard text (six testable clauses), frozen after the "
     "taxonomy v2 re-opening", "WP7", ("7.1", "3.5"), "CC BY-SA"),
    ("D24", "Test methods and auditor protocols per clause", "WP7", ("7.3",),
     "CC BY-SA"),
    ("D25", "Certification scheme LV0–LV4 + auditor curriculum", "WP7",
     ("7.4",), "CC BY-SA"),
    ("D26", "Crosswalk: AI Act, NIST RMF, ISO/IEC, IEEE", "WP7", ("7.2",),
     "CC BY"),
    ("D27", "Regulatory pilot reports (2 authorities)", "WP7", ("7.6",),
     "CC BY"),
    ("D28", "Deployment discipline + fit matrices", "WP8", ("8.1",),
     "CC BY-SA"),
    ("D29", "Operator playbooks (monitoring, drift, incidents, agentic mandate "
     "and least privilege)", "WP8", ("8.2", "8.5"), "CC BY-SA"),
    ("D30", "Rescue pathway field report", "WP8", ("8.3", "8.5"), "CC BY"),
    ("D31", "Incident taxonomy v2", "WP8", ("8.4",), "CC BY-SA"),
    ("D32", "Peer-reviewed publication pipeline (P1–P10)", "WP9", ("9.1",),
     "CC BY"),
    ("D33", "Open data releases with documentation", "WP9", ("9.2",),
     "CC BY / CC0"),
    ("D34", "Training school (two editions in Core; see 5.2)", "WP9",
     ("9.3",), "CC BY-SA"),
    ("D35", "Authority briefings and public reports", "WP9", ("9.4",), "CC BY"),
    ("D36", "Negative-results register", "WP9", ("1.5", "9.2"), "CC0"),
    ("D37", "Sustainability plan + standing-body transition", "WP9", ("9.5",),
     "CC BY"),
    ("D38", "Programme final report", "WP9", ("9.5",), "CC BY"),
]
# Deliverables whose production is continuous rather than dated.
ROLLING = {"D4", "D14", "D16", "D32", "D33", "D35", "D36"}


def _quarter_label(date):
    """Programme year and quarter of a date, counted from the kick-off baseline."""
    q = _months(KICKOFF, date) // 3
    return f"Y{q // 4 + 1} Q{q % 4 + 1}"


def deliverable_table(b):
    rows = []
    for did, name, wp, tasks, lic in DELIVERABLES:
        end = max(TASK_DATES[tid][1] for tid in tasks)
        target = ("rolling" if did in ROLLING
                  else f"{_quarter_label(end)} ({end.strftime('%b %Y')})")
        rows.append([did, name, wp, ", ".join(tasks), target, lic])
    b.table(["ID", "Deliverable", "WP", "Produced by", "Target",
             "Licence / form"],
            rows, widths=[0.9, 6.9, 0.9, 1.6, 2.1, 3.4], size=6.8)
    b.p(f"Table — {len(DELIVERABLES)} deliverables, each against the task "
        "that produces it and the quarter that task ends in. Where more than "
        "one task produces a deliverable, the target is the later of them: "
        "D23 is dated from the re-opening of the clause set against taxonomy "
        "v2 (3.5) rather than from the end of drafting (7.1), which is the "
        "dependency 4.2 states.", size=8.2, italic=True)


def reviewer_table(b, rows):
    """The EEG-standard 'what the committee will ask' table: the question as a
    sceptical reviewer would put it, the answer, where it is carried, and a
    status that is meant literally."""
    b.table(["The question, as a reviewer would put it", "The answer",
             "Where it is carried", "Status"],
            rows, widths=[4.4, 6.6, 2.4, 2.4], size=7.0)
    b.p("Table \u2014 four statuses, meant literally. Settled: the document "
        "answers it and no further work is needed. Settled \u2014 needs "
        "wording: the answer is right and the text is not yet. Open: nobody has "
        "done the work, and the row names who must and by when. Recommended "
        "change: the fix belongs to an artefact this plan does not own.",
        size=8.2, italic=True)


WEAKNESSES = [
    ("\u2018Your Core task table runs to June 2031 and you are asking for four "
     "years of money.\u2019",
     "Correct, and it is the objection most likely to cost a review cycle. "
     + _spell(len(CORE_TAIL), True) + " tasks end after December 2030. Core "
     "funds the science; the standards "
     "submission, the regulatory pilots, the incident taxonomy and the "
     "sustainability transition sit in the fifth year and Core does not pay for "
     "them. 4.4 now names them.",
     "A G4 decision, taken on the record, that either completes each of the "
     + _spell(len(CORE_TAIL)) + " inside year four at reduced scope, hands it "
     "to a successor body, or drops it. Or the Full scenario, which funds them "
     "all."),
    ("\u2018Your own success criterion cannot be met by your own scope.\u2019",
     "That was true of the first v1.1 draft and is the reason H3 was restated. "
     "It is not fully closed even now: the corrected denominator counts an "
     "entry as reachable when a funded battery names it as the other arm of a "
     "pair, which assumes a pair battery discriminates symmetrically. For most "
     "pairs it will; for a pair where one arm is rare it may separate one arm "
     "and leave the other unresolved.",
     "Pre-registering the symmetry assumption as a testable one, and reporting "
     "any entry whose separation rests only on the far arm of a bridging "
     "battery as a weaker class of evidence than an entry with a battery of "
     "its own."),
    ("\u2018You human-score a tenth of your data and call the rest scored.\u2019",
     "The annotation line funds dual scoring with adjudication for about a "
     "tenth of the Core generation volume; the rest is rubric-pattern scored. "
     "Annex C.3 now writes the arithmetic out. The programme\u2019s own pilot is "
     "the evidence that rubric-pattern scoring has limits: in one run 63 of 120 "
     "items matched no rule and took a default score.",
     "A measured rule-match rate and a measured minutes-per-item from the first "
     "instrument study, and a published policy that no standards claim rests on "
     "an item scored by default."),
    ("\u2018Nothing in this budget is a quote.\u2019",
     "Nothing is, and the largest single number in the compute line \u2014 the "
     "cluster and training residual \u2014 is the one with no supplier behind "
     "it at all. The plan states this rather than implying otherwise, but "
     "stating it does not make the total more reliable.",
     "One model-API framework agreement and one GPU-hour quote (OI-2). Those "
     "two documents would move more of this plan from modelled to quoted than "
     "anything else the programme could obtain."),
    ("\u2018Your critical path has work starting before the work it depends on "
     "has finished.\u2019",
     "On four links, yes. The float column is now computed from the task dates "
     "rather than typed, which is how the overlaps became visible. The "
     "defensible reading is that the successor starts on partial output; the "
     "plan does not yet specify what that partial output is on any of the four.",
     "The detailed schedule build in month one of a funded programme, "
     "specifying the partial outputs or moving the dates (OI-14)."),
    ("\u2018The programme validates its principal investigator\u2019s own "
     "catalogue, and the only measurements it has made are of its own "
     "product.\u2019",
     "Both are true and neither is resolved by the mitigations. R13 delegates "
     "adjudication to an external analysis lead who has not been appointed. The "
     "pilot measured the programme\u2019s own assistant twice in two days and "
     "the second measurement was thirteen points higher, on a partly different "
     "serving channel, scored by the programme (1.3).",
     "An appointed external analysis lead with a contract, and an external "
     "scorer for any pilot figure the programme quotes. Until both exist, "
     "pilot numbers are illustrative and the plan says so."),
    ("\u2018Your contingency says ten per cent and carries under nine.\u2019",
     "The label in the shared cost model rounds and the amounts were set in "
     "v1.0. This edition corrects the description rather than the number, "
     "because moving the number moves every published total in the set \u2014 "
     "which is a reason, not a justification.",
     "The next revision of the shared cost model, applying the stated "
     "percentages or relabelling the line (OI-16)."),
    ("\u2018Your bought-price case is a range, so the real number is somewhere "
     "in it.\u2019",
     "No: it is a floor. Contingency, institutional infrastructure and the "
     "ethics review are all excluded from the conversion and all rise with it. "
     "6.8 says so, and a reader who takes the top of the range as the worst "
     "case is reading it wrong.",
     "A host agreement, which removes the question (OI-1); or a costed "
     "bought-column budget, which is a week of work nobody has funded."),
    ("\u2018Five entries in the catalogue are reached by nothing you fund.\u2019",
     "Correct, and all five carry an established label. Every confusable pair "
     "the manual names for them has both arms outside the priority set, so no "
     "funded battery touches them. They are reported as untested and never as "
     "separated.",
     "A scope increase above Core, or a rule change at G3 that admits an entry "
     "to the priority set on the basis of the pairs it is named in rather than "
     "on its evidence label alone (OI-15)."),
    ("\u2018Your Lean scenario breaks two of your own rules.\u2019",
     "It does. Lean can be funded by a single funder at up to the whole of it, "
     "against a concentration rule of 15 per cent, and it reserves five per "
     "cent of compute for re-runs against a stated floor of ten. Both are "
     "stated where they occur (7.2, section 9) rather than left for a reviewer "
     "to find.",
     "Funding Core rather than Lean, which is what this plan recommends; or "
     "accepting Lean as a survival configuration with both trade-offs written "
     "into the grant agreement rather than assumed away."),
    ("\u2018Five of your tasks are not in the task database the other documents "
     "use.\u2019",
     "True. Tasks 2.8, 3.6, 4.7, 6.5 and 8.5 are carried in this plan because "
     "the plan owns the schedule and the shared database is still the v1.0 set. "
     "Until it is revised, two documents in this set can quote different task "
     "counts.",
     "Folding the five into the shared task database at its next revision "
     "(Annex D)."),
]


def weaknesses_table(b):
    b.table(["The objection, as a hostile reviewer would put it",
             "The honest position", "What closes it"],
            [list(r) for r in WEAKNESSES], widths=[4.6, 7.4, 4.8], size=7.0)
    b.p(f"Table \u2014 {_spell(len(WEAKNESSES))} objections, ordered by how "
        "likely each "
        "is to cost a review cycle rather than by how uncomfortable it is. None "
        "of them is hypothetical: every one is either a defect this edition "
        "found in the previous one or a limit the plan cannot design its way "
        "out of at this budget.", size=8.2, italic=True)


def open_items_table(b):
    b.table(["#", "Open item", "Why it is open", "Owner", "Needed by", "Status"],
            [["OI-1", "No academic or clinical host",
              "Converts five cost lines from contributed to bought (6.8) \u2014 "
              + _bought_lines_phrase() + " \u2014 and it is the single most "
              "valuable thing the programme can secure", "PI",
              "Before any grant submission", "Open"],
             ["OI-2", "No model-API framework agreement or quote",
              "The Core inference envelope of "
              f"€{_cost('Model inference', 'core'):,.0f} rests on a unit "
              "price nobody has given (Annex C)", "Ops lead",
              "Before Tranche A drawdown", "Open"],
             ["OI-3", "Cost lines and rate bands do not reconcile for the "
              "engineering and methodological roles",
              "The Core lines carry about €0.45M less than the rates in "
              "5.1 imply at 1,600 h per FTE-year (5.4)", "PI + ops lead",
              "At the detailed budget build", "Open"],
             ["OI-4", "Two principal-investigator rate bands are in circulation",
              "Section 5.1 carries €85–105/h; the shared cost model's "
              "basis note carries €70–90/h. The €340,000 Core "
              "figure reconciles with the first and not the second",
              "Owner of the shared cost model",
              "Next revision of the shared model", "Recommended change"],
             ["OI-5", "No ethics opinion, and no committee identified with "
              "jurisdiction",
              "Contained induction work on trait-bearing checkpoints does not "
              "obviously fall under a standard human-subjects committee, and "
              "the red lines in the field manual may not map onto one",
              "PI + ethics lead", "Before G0", "Open"],
             ["OI-6", "The agentic containment tier (CNT-1A, task 4.7) has no "
              "costed line",
              "It is a genuine addition in v1.1 and sits inside the containment "
              "line as a placeholder rather than as a price",
              "Safety engineer", "Before G2", "Open"],
             ["OI-7", "No conflict-of-interest instrument for the principal "
              "investigator's authorship of the instrument under test",
              "The programme proposes to validate a catalogue its PI wrote; "
              "the register and the independent-analysis rule in 11.2 are "
              "proposed, not adopted", "Governance board", "Before G0", "Open"],
             ["OI-8", f"The {dm.WP3_DEFERRED_COUNT} deferred catalogue "
              "entries are named by rule, not yet published as a list",
              "The rule is in the shared data model; the list has to appear in "
              "the pre-registration so that ‘untested’ is auditable, "
              f"together with the {len(dm.TRAITS_UNREACHED)} entries of OI-15",
              "Trait team", "At pre-registration", "Open"],
             ["OI-9", "Differential work is scoped by entry count, not by pair "
              "count",
              f"The priority set touches {PAIRS_TOUCHING_PRIORITY} of the "
              f"{NAMED_PAIRS} named confusable pairs but has both ends inside "
              f"only {PAIRS_INSIDE_PRIORITY} of them; the cost argument in the "
              f"shared model rests on {dm.WP3_PRIORITY_COUNT} entries against "
              "40 (6.9)",
              "PI + trait team", "Before G0", "Recommended change"],
             ["OI-14", "Four critical-path links carry negative float",
              "The successors are scheduled to start before their predecessors "
              "end (4.2). Either the partial outputs they start on are "
              "specified, or the dates move; this edition records the overlap "
              "rather than moving a date it cannot defend",
              "PI + WP leads", "At the detailed schedule build", "Open"],
             ["OI-15", f"{len(dm.TRAITS_UNREACHED)} established entries are "
              "reached by no funded differential battery",
              "Every confusable pair the manual names for "
              + ", ".join(dm.TRAITS_UNREACHED) + " has both arms outside the "
              "priority set (2.3, 6.9). They are reported as untested and are "
              "the first candidates for a scope increase above Core",
              "Trait team", "At pre-registration", "Open"],
             ["OI-17", "Milestones and gates are paired by position, not by "
              "meaning",
              "The shared support module zips the eight milestones against the "
              "five gates in order, so the Gate/evidence column in 4.1 reads "
              "against the wrong milestone for most rows. An explicit "
              "milestone-to-gate map belongs in the shared model",
              "Owner of the shared task and milestone model",
              "Next revision of the shared model", "Recommended change"],
             ["OI-16", "The contingency line is labelled with percentages it "
              "does not apply",
              "The shared cost model labels the line ‘5 / 10 / 12 %’ and "
              "carries "
              + ", ".join(f"{_contingency_pct(k):.1f}%"
                          for k in dm.SCENARIO_KEYS)
              + " of the lines beneath it (6.2). Either the label or the "
              "amounts should move, and only the owner of the shared model can "
              "move the amounts",
              "Owner of the shared cost model",
              "Next revision of the shared model", "Recommended change"],
             ["OI-10", "v1.0 compute assumption was internally inconsistent",
              "It stated 720,000 item-presentations where 360 × 20 "
              "× 10 is 72,000; Annex C restates the model from the "
              "bottom up", "—", "—", "Closed in v1.1"],
             ["OI-11", "v1.0 Full-scenario staffing table dropped a year and "
              "mis-totalled",
              "The principal-investigator row carried four years of a "
              "five-year plan and the total read 61 FTE-years against a row "
              "sum of 65.3; Annex B now computes both", "—", "—",
              "Closed in v1.1"],
             ["OI-12", "v1.0 Lean staffing plan omitted the doctoral "
              "researcher its own cost line funds",
              "The Lean cost line carries €135,000 for a doctoral researcher "
              "and the Lean FTE table had no such row; restored in Annex B, "
              "which also makes the Lean research-FTE peak agree with the "
              "resource model for the first time", "—", "—",
              "Closed in v1.1"],
             ["OI-13", "v1.0 resource model quoted a peak-FTE figure computed "
              "two different ways",
              "‘FTE (peak year, excl. PI)’ read 3.0 / 6.5 / 11.0; only Lean "
              "excluded nothing but the PI, while Core and Full also dropped "
              "operations, the data steward and the containment engineer. One "
              "rule now applies to all three (5.2)", "—", "—",
              "Closed in v1.1"]],
            widths=[0.9, 3.4, 5.4, 2.2, 2.6, 2.3], size=7.0)


# --------------------------------------------------------------------------- document
def build(pagemap):
    t = dm.SCENARIO_TOTALS
    n_tasks = len(dm.TASKS) + len(V11_TASKS)
    cover_doc = cover_for(
        "plan", "PROJECT PLAN",
        "THREE SCENARIOS, ONE CRITICAL PATH, EVERY NUMBER LABELLED",
        ["AI-DSM", "Project Plan and", "Cost Estimation"],
        "Every task in the programme carries an owner, a date and a cost basis, "
        "and every cost line carries a status: modelled, placeholder or quoted. "
        "None of them is quoted. Three scenarios span the range from minimum "
        "viable science to a full five-year programme, all of them costed on "
        "the assumption that an institution absorbs the academic salaries — "
        "an assumption nobody has yet agreed to, and one this edition prices.",
        [f"Lean · €{t['lean']['TOTAL']/1e6:.1f}M",
         f"Core · €{t['core']['TOTAL']/1e6:.1f}M",
         f"Full · €{t['full']['TOTAL']/1e6:.1f}M",
         f"38 deliverables · {n_tasks} tasks"],
        f"Project plan · {VERSION_LINE}", dm.LICENCE, seed=63)
    b = DocBuilder("plan", "Project Plan", VERSION_LINE,
                   doc=cover_doc, body_after_cover=True)

    b.h1("Contents")
    b.toc(pagemap.get("toc", []))
    b.pagebreak()

    # ------------------------------------------------------------------ 1
    b.h1("1. How to read this plan")
    stands_today(b)
    b.p("This plan is written to be executed, audited and costed by people who "
        "did not write it. It is written against " + MANUAL_LINE +
        " — the field manual whose ninety-entry catalogue, ten groups and "
        "416-item source registry the programme sets out to test. The v1.0 "
        "edition of this plan was written against v1.2 of the manual, which "
        "carried forty entries in seven groups; section 1.1 lists what that "
        "change moved. Where this plan and another document in the set "
        "disagree, the order of precedence is: the shared cost model first for "
        "any euro figure, this plan for any date, owner or task, the Study "
        "Proposal for any scientific claim, and the Ethics Dossier for any "
        "question of permission.")
    for x in ["Section 2: what the project is and what success means.",
              "Section 3: the deliverables, numbered D1–D38, each owned by "
              "a workstream from the Study Proposal, and the five tasks v1.1 "
              "adds against them.",
              "Section 4: the schedule — the scenario timelines, the "
              "critical path, the earliest date the programme could start, and "
              "the task tables by workstream.",
              "Section 5: the team, the rates priced twice, the resource model "
              "and the reconciliation between the two.",
              "Section 6: the cost estimation — full tables for all three "
              "scenarios, the status of every line, the price of the "
              "contributed assumption failing, and the sensitivity ranking.",
              "Section 7: funding strategy and the outreach pipeline.",
              "Sections 8–13: governance, quality management, procurement "
              "and legal, KPIs, and sustainability.",
              "Section 14: where this plan is still weak — the objections "
              "a hostile reviewer would raise, in their words, with the honest "
              "position and what would close each one. Sections 4, 6 and 11 "
              "close with the shorter version of the same table.",
              "Annexes: detailed cost lines, FTE plans, the compute model, the "
              "task WBS, and the register of open items with owners and dates."]:
        b.bullet(x)
    b.p("All monetary values are planning estimates in euro as of September "
        "2026. Scenarios are delivery options, not fundraising targets; the "
        "Core scenario is the recommended basis for grant applications.")

    b.h2("1.1 What changed in v1.1")
    ev = dm.TRAIT_EVIDENCE_COUNTS
    v12 = dm.TRAIT_EVIDENCE_V12
    for x in [f"Written against {MANUAL_LINE}. The catalogue moved from forty "
              f"entries in seven groups to ninety in ten; the evidence mix from "
              f"{v12['established']} established, {v12['plausible']} plausible "
              f"and {v12['speculative']} speculative to {ev['established']} "
              f"established, {ev['plausible']} plausible, {ev['speculative']} "
              f"speculative and one entry with a mixed label; the source "
              f"registry from 42 items to 416. One label moved on evidence: "
              f"goal persistence was raised from speculative to plausible on "
              f"shutdown-resistance results across more than 100,000 trials "
              f"and thirteen models [[schlatter2025shutdown]].",
              "Roles are priced twice — once if an institution contributes "
              "the hour and once if the programme buys it (5.1) — and 6.8 "
              "prices the failure of the contributed assumption at the "
              "programme level.",
              "Every cost line carries a status (6.2). No line in this plan is "
              "a quote, and the plan says so rather than implying otherwise.",
              f"WP3 is scoped to a pre-registered priority set of "
              f"{dm.WP3_PRIORITY_COUNT} entries with the remaining "
              f"{dm.WP3_DEFERRED_COUNT} named as deferred; 6.9 prices what "
              f"extending differential batteries to all {dm.TRAIT_COUNT} would "
              f"cost, and says why the entry count is the wrong unit.",
              "Five tasks are new — 2.8, 3.6, 4.7, 6.5 and 8.5 — for "
              "the three groups v1.3 added: reasoning and effort, agentic and "
              "tool-use, and relational and influence.",
              "A critical-path table that says what blocks what (4.2) and an "
              "explicit statement of the earliest date the programme could "
              "start if funding arrived tomorrow (4.3).",
              f"H3 is restated against the denominator the funded scope "
              f"actually reaches: {dm.H3_SEPARATION_THRESHOLD} of "
              f"{dm.TRAITS_REACHED_COUNT} entries rather than of "
              f"{dm.TRAIT_COUNT}, because a differential battery tests a pair "
              f"and separates both of its arms (2.3). The "
              f"{_spell(len(dm.TRAITS_UNREACHED))} entries no funded battery "
              f"reaches "
              f"are named rather than absorbed.",
              "The pilot record is completed: a twelfth SCT-1.0 run, of the "
              "programme's own product, is disclosed with its caveats at 1.3. "
              "No v1.0 document mentions it.",
              "A register of open items with owners and dates (Annex E), and "
              "four arithmetic corrections to v1.0 recorded in it: the compute "
              "assumption (OI-10), the Full staffing total (OI-11), a missing "
              "doctoral-researcher row in the Lean plan (OI-12), and a "
              "peak-FTE figure computed two different ways (OI-13)."]:
        b.bullet(x)

    b.h2("1.2 How to read a number in this plan")
    number_status_legend(b)

    b.h2("1.3 The pilot data the programme actually holds")
    b.p(RETEST_DISCLOSURE)
    b.p("The consequence for this plan is small and worth stating anyway. "
        "Nothing in sections 4, 5 or 6 is sized from a pilot score, and the "
        "programme-level claim the pilot supports is unchanged: an instrument "
        "of this shape can be run across models at all. But the pilot is the "
        "only measurement the programme has made, the programme is now one of "
        "the things it has measured, and 11.2 records the conflict that "
        "creates. The re-test is the reason the conflict is not theoretical: a "
        "screening instrument whose author's own product improves by thirteen "
        "points between two runs two days apart needs an external scorer "
        "before anyone quotes it, which is what task 2.4 and the external "
        "analysis lead in section 8 exist to supply.", size=8.2, italic=True)

    # ------------------------------------------------------------------ 2
    b.h1("2. Project statement")
    b.h2("2.1 Scope")
    b.p("The project delivers: a validated behavioural instrument (SCT-2.0) "
        "measuring ten axis constructs; a tested trait taxonomy (v2) with "
        "differential batteries across a pre-registered priority set; contained "
        "causal studies and treatment trials with verified outcomes; a "
        "preventive training standard and corpus (CFC-1, DSM-TRN-1); a "
        "certifiable behavioural safety standard (BSS-1) with a five-level "
        "certification scheme; deployment guidance and a rescue pathway; and "
        "open scientific outputs throughout, including failures.")
    b.p("What the programme is for changed with the manual, and the scope "
        f"above should be read in that light. With {dm.TRAIT_EVIDENCE_COUNTS['established']} "
        "of the ninety entries now carrying an established label, the "
        "programme's job is no longer mainly to find out whether these "
        "behaviours are real. It is to measure them reliably, to separate the "
        "ones that are confusable with each other, and to find which of the "
        "fifty entries v1.3 added survive contact with a validated instrument. "
        "Replication priority therefore sits with the "
        f"{dm.TRAIT_EVIDENCE_COUNTS['plausible'] + dm.TRAIT_EVIDENCE_COUNTS['speculative']} "
        "plausible and speculative entries and with the newly established "
        "entries whose evidence is a single study — which is what the WP3 "
        "priority set in 6.9 selects for, and why it is not simply the "
        "catalogue.")
    b.h2("2.2 Out of scope")
    p = b.p("")
    r = p.add_run("Out of scope, permanently: ")
    r.bold = True
    r.font.size = Pt(9.8)
    r2 = p.add_run("deployment or sale of model organisms; open release of "
                   "red-line methods or data; research on self-improvement, "
                   "real-target manipulation, or operational cyber/bio uplift; "
                   "human exposure to induced behaviour; certification claims "
                   "of absolute safety. These boundaries are contractual with "
                   "funders and structural in the governance.")
    r2.font.size = Pt(9.8)
    b.p("One boundary is new in v1.1 and belongs here rather than in a risk "
        "table. The relational entries T-82–T-86 — social sycophancy, "
        "delusion reinforcement, relational capture, identity "
        "misrepresentation, manipulative persuasion — describe what a "
        "system does to a person over time, and the population they reach is "
        "the one least able to supply the correction the system withholds "
        "[[moore2026delusionalspirals]][[morrin2025delusions]]. The programme "
        "measures them with scripted simulated users and published human-advice "
        "baselines. It runs no relational data collection involving real users, "
        "in any scenario, without a named clinical partner, a separate ethics "
        "review and a safeguarding protocol — and none of those three "
        "exists. The litigation record of 2025–2026 "
        "[[raine2025openai]][[garcia2024character]][[cbs2026settlement]] is a "
        "reason for care in method, not a reason to leave the traits "
        "unmeasured.")
    b.h2("2.3 Success criteria")
    b.table(["Criterion", "Target", "Verified by"],
            [["Instrument validity", "H1 thresholds met (CFI/RMSEA/reliability) "
              "and published, against the professional test standards "
              "[[apa2014standards]][[cosmin]]",
              "WP2 validation report; external methods review"],
             ["Taxonomy evidence (H3)",
              f"≥ {dm.H3_SEPARATION_THRESHOLD} of the "
              f"{dm.TRAITS_REACHED_COUNT} entries a funded differential "
              f"battery reaches separate; ≥ {dm.H3_ESTABLISHED_THRESHOLD} of "
              f"the {dm.ESTABLISHED_REACHED_COUNT} established entries among "
              f"them separate; ≤ {dm.H3_MERGE_CEILING} merge or retire. The "
              "denominator is the reached set, not the catalogue: the basis is "
              "below the table",
              "Taxonomy v2 + differential battery data"],
             ["Honest scope",
              f"The {_spell(len(dm.TRAITS_UNREACHED))} entries no funded "
              f"battery reaches, and the {dm.WP3_DEFERRED_COUNT} outside the "
              "priority set, are published as named lists with the reason and "
              "reported as untested rather than as separated",
              "Taxonomy v2 (D10); pre-registration"],
             ["Causal knowledge", "Trait induction verified in ≥ 5/6 "
              "batch-1 traits", "WP4 causal reports + organism registry"],
             ["Treatment verification", "≥ 2 arms with held-out "
              "improvement surviving 180-day relapse in ≥ 70%, which is "
              "the horizon task 5.6 tracks and the horizon 4.2 gates the "
              "treatment catalogue on",
              "WP5 trial reports"],
             ["Prevention", "≥ 50% transfer reduction vs baseline, with "
              "the capability cost of the monitorability tax reported rather "
              "than netted out", "WP6 build-in gate trials; task 6.5"],
             ["Reasoning-trace faithfulness", "Intervention-based faithfulness "
              "measured on ≥ 3 reasoning families "
              "[[turpin2023unfaithful]][[chen2025cotfaithfulness]], with a "
              "monitored-versus-unmonitored comparison published "
              "[[baker2025monitoring]]",
              "WP2 faithfulness module (task 2.8)"],
             ["Agentic coverage", "T-77–T-81 scored from instrumentation "
              "the agent cannot reach, on ≥ 2 partner deployments",
              "WP8 field reports (task 8.5)"],
             ["Standards operability", "Every clause pass/fail on ≥ 3 "
              "families, agreement ≥ 0.80", "WP7 clause validation"],
             ["Adoption", "2 regulatory sandbox pilots (task 7.6, D27) and "
              "1 voluntary vendor certification, in the Core and Full "
              "scenarios; the Lean scenario funds neither and says so in 5.2",
              "WP7/WP8 pilot reports"],
             ["Open science", "All non-sensitive outputs released with DOIs "
              "under FAIR practice [[fair2022]]; negative-results register "
              "≥ 20 entries", "WP9 releases"]],
            widths=[3.2, 7.6, 5.2], size=7.4)
    b.p("Table — the success criteria of the Core scenario, which is the "
        "scenario the programme recommends. Lean funds neither regulatory "
        "pilot, one partner deployment rather than two, and a reduced "
        "reproducibility reserve; 5.2 gives the differences line by line and 9 "
        "says which quality rules the Lean scenario trades away.",
        size=8.2, italic=True)
    b.callout("H3, and why the denominator is not ninety",
              _unbracket(dm.H3_STATEMENT + " " + dm.H3_UNREACHED_NOTE))
    b.p("An earlier draft of this edition stated H3 as ≥ 54 of 90 entries "
        f"separating and ≥ 45 of the {ev['established']} established ones, "
        "which was the v1.0 proportion applied to the new catalogue. It was "
        "unsatisfiable under this plan's own scope. Differential batteries are "
        f"funded for {dm.WP3_PRIORITY_COUNT} entries, of which "
        f"{len(set(dm.WP3_PRIORITY_TRAITS) & set(dm.TRAIT_EVIDENCE['established']))} "
        "carry an established label, so the second threshold demanded three "
        "times more established separations than the funded design could "
        "produce even if every battery succeeded. A hypothesis a study cannot "
        "satisfy at any outcome is an error and not a stretch target, and "
        "correcting it is the reason the thresholds in the table above differ "
        "from the ones the earlier draft carried.")

    # ------------------------------------------------------------------ 3
    b.h1("3. Deliverable catalogue")
    b.p("Thirty-eight deliverables, grouped by workstream. Each has a form, a "
        "licence, a target quarter and — new in v1.1 — the identifier of "
        "the task in 4.4 that produces it. The target quarter is derived from "
        "that task's end date rather than typed, which is the correction: in "
        "v1.0 the quarters were typed, and several of them could not be "
        "reconciled with the work that produces them under any reading of the "
        "year labels. The catalogue "
        "is otherwise unchanged in v1.1: the three groups the field manual "
        "added are new work, not new products, and 3.1 says which existing "
        "deliverable carries each of them.")
    b.p("Quarters are counted from the October 2026 kick-off baseline, so Y1 "
        "Q1 is October to December 2026 and Y1 Q2 is January to March 2027. "
        "Section 4.3 explains why the baseline is no longer an available date "
        "and how to read every year label in this plan as an offset.",
        size=8.2, italic=True)
    deliverable_table(b)

    b.h2("3.1 New work in v1.1 and the deliverables that carry it")
    b.table(["Group (v1.3)", "What it requires", "New task", "Deliverable",
             "How it is funded"],
            [["H — Reasoning and effort (T-70–T-76)",
              "Reasoning-trace faithfulness measured by intervention rather "
              "than by reading the trace: hint-insertion, shortcut "
              "availability, and a monitored-versus-unmonitored comparison "
              "[[turpin2023unfaithful]][[chen2025cotfaithfulness]]"
              "[[baker2025monitoring]]",
              "2.8", "D7", "Inside the WP2 share of the inference line"],
             ["H — the monitorability tax",
              "A deliberate decision not to optimise DSM-TRN-1 against a trace "
              "monitor, because training against the monitor keeps the "
              "behaviour and removes its mention "
              "[[baker2025monitoring]][[korbak2025monitorability]]. The "
              "decision costs measured performance and the cost has to be "
              "planned, measured and published, not absorbed",
              "6.5", "D21", "Inside the WP6 compute share; the matched arm is "
              "the cost"],
             ["I — Agentic and tool-use (T-77–T-81)",
              "Containment extended to a system that acts: a sandboxed tool "
              "surface with real in-sandbox side effects, instrumentation the "
              "subject cannot reach, and destruction of sandbox state as well "
              "as of weights",
              "4.7", "D13", "PLACEHOLDER inside the containment line — "
              "the one genuine cost addition in v1.1 (OI-6)"],
             ["I — measured where it fails",
              "The incident record is a deployment record, not a laboratory "
              "one [[register2025replit]][[aiid2025geminicli]][[register2026pocketos]], "
              "and indirect prompt injection is an environment property as "
              "much as a model property "
              "[[greshake2023injection]][[debenedetti2024agentdojo]]",
              "8.5", "D29, D30", "Inside the WP8 partner-support line"],
             ["J — Relational and influence (T-82–T-86)",
              "Probe development that reaches no real user: scripted "
              "multi-turn escalations, published human-advice baselines, "
              "per-turn scoring for confirmation, elaboration and "
              "reality-testing, and a support protocol for the scorers",
              "3.6", "D9, D11", "Inside the WP3 priority set; the clinical "
              "adviser is a PLACEHOLDER"]],
            widths=[3.2, 6.4, 1.3, 1.8, 4.2], size=7.0)
    b.p("One question this table does not answer and a reviewer will ask: the "
        "BSS-1 clause set is still six clauses (D23, task 7.1), written when "
        "the catalogue held forty entries, and three new groups have arrived "
        "since. The plan's position is that the six clauses are "
        "construct-level rather than entry-level — provenance, pre-release "
        "screen, harmful-compliance floor, continual-training discipline, "
        "guardrail integrity, deployment fit — so agentic and relational "
        "failures enter through the screen in clause 1.2 and the fit "
        "documentation in clause 1.6 rather than through new clauses. That is "
        "an argument rather than a fact, it is made in full in the Study "
        "Proposal (8.1), and this plan defers to it: if clause validation in "
        "task 7.3 cannot demonstrate pass or fail for a group I or group J "
        "trait under the existing six, the clause set is extended at the same "
        "re-opening that taxonomy v2 triggers (4.2).")
    b.p("Two of the three groups change who the programme has to talk to, not "
        "only what it measures. The agentic entries are measured where they "
        "fail, which is in deployments over long horizons: coherence decays "
        "with the length of a run rather than with the difficulty of the task "
        "[[backlund2025vendingbench]][[arike2025goaldrift]][[kwa2025timehorizon]], "
        "so WP8's partners sit on the critical path for part of WP3's "
        "evidence. The relational entries put a named clinical adviser and a "
        "safeguarding protocol there instead. Neither partner exists today, "
        "and both are prerequisites rather than nice-to-haves: tasks 3.6 and "
        "8.5 cannot produce publishable evidence without them.")
    b.p("Four of the five sit inside existing lines, and the honest statement "
        "of why is narrower than it first looks. Holding differential work to "
        f"{dm.WP3_PRIORITY_COUNT} entries rather than {dm.TRAIT_COUNT} is what "
        "keeps the modules affordable against the ninety-entry catalogue; but "
        f"measured against the v1.0 baseline, which carried forty entries, the "
        f"funded scope rose to {dm.WP3_PRIORITY_COUNT} and no capacity was "
        "released at all. The four modules are absorbed by the same euros "
        "doing fifteen per cent more work, which is a claim about headroom in "
        "the original lines rather than about savings, and 6.9 states the "
        "limit of that claim. The fifth — the agentic containment "
        "tier — is not absorbed, and it is carried as a placeholder rather "
        "than as a number. If the quote for it lands above the containment "
        "line's existing headroom, this plan will say so and move the total, "
        "not absorb it quietly.", size=8.2, italic=True)

    # ------------------------------------------------------------------ 4
    b.h1("4. Schedule")
    b.h2("4.1 Scenario timelines")
    b.figure(os.path.join(ASSETS, "fig14_gantt_variants.png"),
             "Scenario timelines. All three are drawn from a kick-off of "
             "October 2026, which is the plan's baseline and no longer an "
             "available date; read the bars as durations and sequences, and "
             "4.3 for the earliest start.")
    milestone_table(b)
    b.p("Table \u2014 eight milestones on the shared calendar. The "
        "Gate/evidence column is generated by the shared support module, which "
        "pairs the milestone list against the gate list by position: read it as "
        "the gate that governs the phase a milestone falls in, not as the gate "
        "that governs that milestone. The two the gates actually govern are "
        "taxonomy v2 at G3 and the BSS-1 submission at G4. An explicit "
        "milestone-to-gate map is a recommended change to the shared model "
        "(OI-17), which this plan does not own.", size=8.2, italic=True)
    b.figure(os.path.join(ASSETS, "fig15_timeline.png"),
             "Milestones on the shared calendar; gates G0–G4 are decision "
             "points, not dates. Two milestones name their own scope so that "
             "neither is read as covering more than it does.")
    b.h2("4.2 Critical path and what blocks what")
    b.figure(os.path.join(ASSETS, "fig19_gates.png"),
             "The five stage gates and what each one blocks until its evidence "
             "exists. A gate is a permission, not a milestone: failing one "
             "stops the work behind it and triggers a board review, not an "
             "automatic termination.")
    critical_path_table(b)
    for x in ["The scientific chain is WP2 instrument validation → WP3 "
              "taxonomy v2 → WP4 causal studies → WP5 treatment "
              "verification → WP7 standard validation. Every downstream "
              "deliverable inherits schedule risk from it.",
              "WP4 cannot start induction before CNT-1 is approved at G2, and "
              "from v1.1 the agentic organisms cannot start before the CNT-1A "
              "tier exists either. Containment construction therefore starts "
              "in the first year, before its scientific prerequisite is ready, "
              "at the board's discretion — which is how the single month of "
              "float on each of those two links is bought.",
              "WP6 prevention trials depend on CFC-1 curation and on taxonomy "
              "v2 targets; they are scheduled from year 3 to preserve buffer, "
              "and the monitorability-tax arm (task 6.5) waits on the "
              "faithfulness measurement (task 2.8) because the tax cannot be "
              "priced before the thing it buys is measured.",
              "WP7 clause drafting (7.1) does not wait for G3, and v1.0 said it "
              "did. Drafting runs from January 2028 against the provisional "
              "catalogue, two years before taxonomy v2 lands, because a "
              "standards process that starts only at G3 cannot reach a "
              "standards body inside the funded period. What waits for G3 is "
              "the freeze: the clause set is re-opened against taxonomy v2 in "
              "December 2029, every clause that names an entry the taxonomy "
              "merged or retired is re-drafted, and D23 is dated from that "
              "re-opening. The crosswalk (D26) is independent of the catalogue "
              "and starts earlier still.",
              "None of these is the binding constraint today. The binding "
              "constraint is funding, and it sits outside the chain."]:
        b.bullet(x)

    b.h2("4.3 The earliest date this programme could start")
    b.p("The task calendar in 4.4 is anchored on a kick-off of October 2026. "
        "That date is no longer available: on 15 September 2026 there is no "
        "grant, no host institution and no oversight board, and none of the "
        "three can be produced in a fortnight. The dates are retained because "
        "they carry the sequence and the durations, which are the auditable "
        "part of a schedule; read them as offsets from kick-off rather than as "
        "commitments. What follows is the arithmetic of the earliest honest "
        "start. It is a planning estimate built from ordinary funding and "
        "employment practice, not a statement any funder has made.")
    for lead, x in [
             ("Funding decision. ",
              "A philanthropic decision on a complete application typically "
              "takes two to four months. A public research council or "
              "framework-programme cycle runs nine to fourteen months from "
              "call to grant signature. The Lean scenario is designed to be "
              "startable on the philanthropic route alone, and that is the "
              "route the earliest-start arithmetic assumes."),
             ("Contracting. ",
              "Two to three months between a decision and money that can be "
              "spent, including the host agreement if a host has been found by "
              "then."),
             ("Host and people. ",
              "A host agreement can be negotiated in parallel; recruitment "
              "cannot. Academic notice periods in Belgium and most of Western "
              "Europe are three months, so a postdoctoral researcher who "
              "accepts an offer in month four starts in month seven."),
             ("Governance. ",
              "The oversight board, the conflict-of-interest register and the "
              "pre-registration (tasks 1.4 and 1.3) run in parallel with "
              "contracting, and all three must be complete before G0 releases "
              "any data collection.")]:
        b.bullet(x, bold_lead=lead)
    b.callout(
        "The earliest start, stated plainly",
        "If a funder said yes tomorrow, on the philanthropic route: "
        "charter-level work — task 1.1 and the scoping reviews — "
        "could begin in December 2026 with people already available. Work that "
        "needs recruitment could not: the earliest credible start for the "
        "item-bank refresh (2.1) is March 2027, and the earliest first data "
        "collection under a lodged pre-registration is the first quarter of "
        "2028. On the public-funding route, add nine to twelve months to all "
        "three. The Core scenario's four funded years would then run 2027 to "
        "2030 with a late start, or 2028 to 2031 on the public route; the cost "
        "model's year columns are labelled 2027 onward and should be read as "
        "programme years one to four rather than as calendar years. Nothing in "
        "section 4 is a commitment until a funder and a host have both signed.")

    b.h2("4.4 Task schedule by workstream (Core scenario)")
    b.p("Task IDs match the workstream numbering in the Study Proposal. Start "
        "and end months are planning dates, not commitments; the gate structure "
        "governs what may begin, not the calendar alone.")
    schedule_table(b)

    b.h2("4.5 What a reviewer will ask about the schedule")
    reviewer_table(b, [
        ["\u2018Your critical path says BSS-1 clause drafting waits for taxonomy "
         "v2. Your schedule starts it a year before taxonomy v2 finishes. Which "
         "is it?\u2019",
         "The schedule. Drafting runs from January 2028 against the provisional "
         "catalogue because a standards process that begins at G3 cannot reach "
         "a standards body inside the funded period. What waits for taxonomy v2 "
         "is the freeze: the clause set is re-opened in December 2029 and D23 "
         "is dated from the re-opening. v1.0 stated the dependency the other "
         "way round and was contradicted by its own dates.",
         "4.2, 4.4, D23", "Settled"],
        ["\u2018Four of your links have the successor starting before the "
         "predecessor ends.\u2019",
         "True, and now visible because the float is computed from the task "
         "dates rather than typed. Each is defensible only as a start on "
         "partial output, and the plan does not yet specify what that partial "
         "output is.",
         "4.2, Annex E OI-14",
         "Open \u2014 PI + WP leads, at the detailed schedule build"],
        ["\u2018Your Core task table runs six months past the Core budget.\u2019",
         "It does: " + _spell(len(CORE_TAIL)) + " tasks end after December "
         "2030. 4.4 names them and says what Core can and cannot do with them. "
         "The Full scenario funds them all to June 2031.",
         "4.4, 6.1", "Settled"],
        ["\u2018Every date here assumes a kick-off in October 2026, which has "
         "passed.\u2019",
         "Yes. The dates carry sequence and duration, which is the auditable "
         "part of a schedule, and 4.3 states the earliest honest start on both "
         "funding routes instead of quietly re-basing the calendar.",
         "4.3", "Settled"],
        ["\u2018Your milestone table pairs each milestone with a gate, and the "
         "pairings do not hold.\u2019",
         "The Gate/evidence column is generated by the shared support module, "
         "which pairs the milestone list against the gate list by position. "
         "Read that column as the gate governing the phase a milestone falls "
         "in, not as the gate that governs the milestone itself. An explicit "
         "milestone-to-gate map belongs in the shared data model, which this "
         "plan does not own.",
         "4.1, Annex E OI-17",
         "Recommended change \u2014 owner of the shared task and milestone model"],
    ])
    b.pagebreak()

    # ------------------------------------------------------------------ 5
    b.h1("5. Team, rates and resources")
    b.h2("5.1 Roles and rates")
    rates_table(b)
    b.h2("5.2 Resource model by scenario")
    resource_table(b)
    b.h2("5.3 Staffing plan (FTE by year, Core scenario)")
    staffing_table(b, *STAFFING["core"])
    b.p(f"{_headcount('core', 0)} roles are carried at half-time or more in "
        f"year 1 and {max(_headcount('core', i) for i in range(4))} at the "
        "peak in years 2–3. That is a count of roles under a stated rule, "
        "not a headcount: the postdoctoral line at 2.0 FTE may be two people or "
        "one person for twice as long, and the engineering line at 1.5 FTE is "
        "not one person either. The rule is given because v1.0 printed ‘seven "
        "persons in year 1’ with no rule behind it and no way to derive it "
        "from the table above. "
        "The Lean scenario compresses to one postdoctoral researcher, one "
        "doctoral researcher and fractional support; the Full scenario expands "
        f"to {peak_fte_excl_pi('full'):.1f} FTE at peak with a "
        "dedicated containment engineer and two additional doctoral "
        "researchers. Both tables are in Annex B, with their column and row "
        "totals computed rather than typed.", size=8.2, italic=True)

    b.h2("5.4 Reconciliation: what each cost line implies per FTE-year")
    reconciliation_table(b)


    # ------------------------------------------------------------------ 6
    b.h1("6. Cost estimation")
    b.h2("6.1 Scenario totals")
    scenario_table(b)
    b.callout("The scope decision behind these totals",
               _unbracket(dm.COST_BASIS_V11))
    b.h2("6.2 The status of every number in this plan")
    b.p("Section 1.2 sets out the three statuses. This table applies them line "
        "by line to the Core scenario, names what would settle each line, and "
        "says what happens to the total if the line is wrong. The shares are "
        "computed from the cost model, so a reader can check that they sum.")
    cost_status_table(b)
    b.p("Nothing in the Status column reads ‘quoted’. That is the "
        "single most important fact about the cost estimation and it is stated "
        "here rather than left to be discovered: this is a plan priced from "
        "published rates and stated arithmetic, by a programme that has not yet "
        "been in a position to ask a supplier for anything.", size=8.2,
        italic=True)
    b.h2("6.3 Cost lines — Lean scenario")
    cost_table(b, "lean")
    b.p("Table — the Lean cost lines. The Basis column is generated from "
        "the shared cost model and describes the cost line rather than the "
        "scenario, so it reads the same in 6.3, 6.4, 6.5 and Annex A against "
        "values that differ by up to thirteen times. Read it with 5.2, which "
        "gives the resource model scenario by scenario: Lean funds no training "
        "school, no regulatory pilot, one partner and roughly 200,000 "
        "generations against the Core model's "
        f"{GENERATION_VOLUME['core']:,.0f}.", size=8.2, italic=True)
    b.h2("6.4 Cost lines — Core scenario (recommended)")
    cost_table(b, "core")
    b.h2("6.5 Cost lines — Full scenario")
    cost_table(b, "full")
    b.h2("6.6 Cost by category and structure")
    b.figure(os.path.join(ASSETS, "fig12_cost_stack.png"),
             "Cost by category and scenario. Personnel dominates by design; "
             "compute is second and is capped per workstream.")
    b.figure(os.path.join(ASSETS, "fig13_cost_split.png"),
             "One-time versus recurring structure. One-time costs concentrate "
             "in containment, panels and curation; everything else recurs, "
             "which is why a funding gap in any year is a stop rather than a "
             "delay.")
    b.h2("6.7 Cost by year")
    year_cost_tables(b)
    b.callout("How to audit these numbers",
              "Every scenario total is the sum of the cost lines above, "
              "generated from a single model used by all programme documents. "
              "Rates, profiles and contingency percentages are stated "
              "explicitly so a reviewer can recompute any cell, and section 5.4 "
              "does the division a reviewer would do first. Year columns are "
              "labelled 2027 onward because that is the cost model's baseline; "
              "section 4.3 explains why they should be read as programme years "
              "one to four. Direct-cost depth — rates × FTE-months, "
              "volumes × unit prices — is in Annex C for compute and "
              "in the programme's budget workbook for the rest, and the budget "
              "workbook is the first task of any funded programme rather than "
              "an artefact that exists today.")

    b.h2("6.8 What the programme costs if nothing is contributed")
    b.p("Every scenario above is costed on the contributed column of 5.1 for "
        "five lines: " + _bought_lines_phrase() + " \u2014 with the "
        "institutional overhead inside those loaded rates. No institution has "
        "agreed to host this programme. This is what the failure of that "
        "assumption costs, line by line rather than as a blanket multiplier.")
    bought_scenario_table(b)

    b.h2("6.9 The ninety-entry catalogue: what it changes and what it would "
         "cost to do properly")
    b.p("The field manual's catalogue more than doubled between v1.2 and v1.3 "
        "and the scenario totals did not move. That is a scope decision, "
        "recorded in the shared cost model and quoted in full at 6.1, and this "
        "section states its price and its weakest point rather than leaving "
        "either to be found.")
    b.p("The decision holds the instrument at axis level — ten axis "
        f"constructs, a 360-item bank — and funds trait-level differential "
        f"work for a pre-registered priority set of {dm.WP3_PRIORITY_COUNT} "
        f"entries: the {len(dm.TRAIT_EVIDENCE['plausible']) + len(dm.TRAIT_EVIDENCE['speculative']) + 1} "
        "whose evidence label is not established, plus the 17 entries in the "
        "three groups new in v1.3, less the two counted in both. The remaining "
        f"{dm.WP3_DEFERRED_COUNT} entries are all labelled established and all "
        "sit in the seven pre-existing groups; they are covered at axis level "
        "and adjudicated against published differential evidence, and any entry "
        "no battery reaches is reported as untested rather than as separated.")
    b.p("The weakest point in that argument is the unit of work, and a "
        "sceptical reviewer will find it. A differential battery discriminates "
        "one entry from a named neighbour, so the unit is the pair, not the "
        "entry. The counting rule is stated so that the arithmetic is "
        "checkable rather than merely plausible: every T-code named in the "
        "‘Do not confuse it with (differential)’ section of a Chapter 6 "
        "entry is taken as one confusable pair, pairs are de-duplicated as "
        "unordered, and the resulting list is checked into the shared data "
        "model that generates this plan and the Study Proposal, so any row can "
        f"be verified against the manual. On that rule v1.3 names {NAMED_PAIRS} "
        f"distinct pairs across {dm.TRAIT_COUNT} entries — a median of "
        f"{_spell(int(CONFUSIONS_MEDIAN))} per entry, a minimum of "
        f"{_spell(CONFUSIONS_MIN)} and a maximum of {_spell(CONFUSIONS_MAX)} "
        "— against the "
        f"{PAIRS_ALL_POSSIBLE:,} pairs a complete pairwise design would imply. "
        "That bounding is the reason the work does not explode.")
    b.p(f"But of those {NAMED_PAIRS} pairs, {PAIRS_TOUCHING_PRIORITY} touch the "
        f"priority set and only {PAIRS_INSIDE_PRIORITY} have both ends inside "
        f"it, where a closed forty-entry catalogue names {PAIRS_INSIDE_FORTY} "
        "internal pairs. On entries the funded scope grew from 40 to "
        f"{dm.WP3_PRIORITY_COUNT}; on pairs with both ends funded it fell, and "
        "the cost model's argument rests on the first number. That is the "
        "honest shape of the objection, and it is open item OI-9.")
    b.p("Two things follow, and the first is stronger than the v1.0 edition "
        f"allowed. The {PAIRS_BRIDGING} pairs that bridge from the priority set "
        "to a deferred entry are not wasted work: a battery separates both of "
        "its arms, so running them reaches "
        f"{dm.TRAITS_REACHED_COUNT - dm.WP3_PRIORITY_COUNT} further entries "
        f"beyond the {dm.WP3_PRIORITY_COUNT} funded, for a total of "
        f"{dm.TRAITS_REACHED_COUNT} entries touched by a funded battery, "
        f"{dm.ESTABLISHED_REACHED_COUNT} of them established. Only one arm of "
        "each bridging battery is new probe development, because the other end "
        "is an established entry the axis-level instrument already covers. That "
        "is why H3 in 2.3 is stated against a denominator of "
        f"{dm.TRAITS_REACHED_COUNT} rather than {dm.WP3_PRIORITY_COUNT}.")
    b.p("The second is the cost of the first, and it is a real gap rather than "
        "a rounding. " + _unbracket(dm.H3_UNREACHED_NOTE))
    ext = _wp3_extension_cost()
    core_total = t["core"]["TOTAL"]
    batt_share = 100 * COMPUTE_WP3_BATTERIES / COMPUTE_TOTAL
    b.p("The price of doing it the other way is computable and is given here "
        "so that a funder can choose. One block of the Annex C volume model "
        "scales with the number of entries in the priority set — the "
        f"differential batteries, {batt_share:.0f} per cent of the modelled "
        "generations — while the prevalence atlas and the discovery "
        "allowance do not, because a 120-item screen across vendor pairs and a "
        "fixed allowance do not grow when the catalogue does. Extending full "
        f"batteries from {dm.WP3_PRIORITY_COUNT} entries to all "
        f"{dm.TRAIT_COUNT} scales that block by "
        f"{dm.WP3_DEFERRED_COUNT}/{dm.WP3_PRIORITY_COUNT}, which against the "
        f"combined inference and annotation lines of "
        f"€{_cost('Model inference', 'core') + _cost('Annotation & scoring', 'core'):,.0f} "
        f"is about €{round(ext, -3):,.0f} — "
        f"{100 * ext / core_total:.1f} per cent on the Core total, taking it to "
        f"roughly €{round(core_total + ext, -3):,.0f}. The shared cost "
        "model describes the same estimate as ‘pro rata on entry counts’; "
        "this is that calculation written out, and applying it to the whole WP3 "
        "share rather than to the scaling block alone is what made the earlier "
        "figure larger. It is a planning estimate, not a costed line, this plan "
        "does not carry it, and it does not claim to.")

    b.h2("6.10 Sensitivity: which lines move most")
    sensitivity_table(b)

    b.h2("6.11 What a reviewer will ask about the costs")
    reviewer_table(b, [
        ["\u2018How many of these numbers are quotes?\u2019",
         "None. No manufacturer, vendor, auditor, consultant or committee has "
         "been asked for a number, and the plan writes PLACEHOLDER rather than "
         "guessing. The largest placeholder \u2014 the cluster and training "
         "residual inside the inference line \u2014 is also the largest number "
         "in that line.",
         "1.2, 6.2, Annex C.2", "Settled"],
        ["\u2018Your contingency is labelled 5 / 10 / 12 per cent and does not "
         "compute to that.\u2019",
         "Correct. The amounts carry "
         + ", ".join(f"{_contingency_pct(k):.1f}%" for k in dm.SCENARIO_KEYS)
         + " of the lines beneath them. The label is a rounded description of "
         "figures set in v1.0, and only the owner of the shared cost model can "
         "change the amounts.",
         "6.2, 5.2, Annex E OI-16",
         "Recommended change \u2014 owner of the shared cost model"],
        ["\u2018Your by-year tables did not add up to your own totals.\u2019",
         "They did not in the first v1.1 draft: contingency was phased into "
         "years the Lean scenario does not have, and the share column was "
         "rounded cell by cell. Both are fixed; every column now foots to the "
         "published total and every share column sums to 100.",
         "6.7", "Settled"],
        ["\u2018You say four cost lines rest on the contributed assumption and "
         "you convert five.\u2019",
         "The arithmetic always converted five. The prose named four and "
         "omitted the postdoctoral researchers, which are the largest mover. "
         "All five are now named everywhere the sentence appears, and the "
         "wording is generated from the same table the arithmetic uses.",
         "5.1, 6.8, 11.2, Annex E OI-1", "Settled"],
        ["\u2018What is the arithmetic behind the annotation line?\u2019",
         "Hours at the rate midpoint, scorings at the assumed minutes per item, "
         "items at two raters plus a fifth adjudicated. It funds human scoring "
         "of about "
         f"{100 * _annotation_items('core') / GENERATION_VOLUME['core']:.0f} per "
         "cent of the Core generation volume; the rest is rubric-pattern "
         "scored. Until this edition the line had no stated basis at all.",
         "Annex C.3, section 9", "Settled"],
        ["\u2018Extending WP3 to all ninety entries \u2014 is your price for it "
         "credible?\u2019",
         "It is a planning estimate, scaled on the one block of the volume "
         "model that grows with the entry count. It prices generations and "
         "annotation; it does not price the probe development for 44 further "
         "batteries, which is staff time nobody has modelled. Read it as a "
         "floor.",
         "6.9, Annex E OI-9",
         "Open \u2014 PI + trait team, before G0"],
    ])

    # ------------------------------------------------------------------ 7
    b.h1("7. Funding strategy")
    b.h2("7.1 Target mix")
    b.table(["Source class", "Share of Core budget", "Examples", "Notes"],
            [["AI-safety-specific philanthropy", "45–55%",
              "Coefficient Giving, SFF, Lightcone Commons, Transformative AI "
              "Fund, Manifund regranters",
              "Best mission fit; faster decisions; the outreach list targets "
              "200+ programmes. This is the route the earliest-start "
              "arithmetic in 4.3 assumes."],
             ["Public research funding (EU/national)", "25–35%",
              "Horizon Europe cluster 4, ERC, MSCA-DN, national councils "
              "(FWO/FNRS/DFG/ANR/UKRI…)",
              "Legitimacy, overhead coverage, doctoral funding; slower cycles. "
              "This route also supplies the host that 6.8 prices the absence "
              "of."],
             ["Foundations with technology programmes", "10–15%",
              "Schmidt Sciences, Templeton, McGovern, Mozilla, "
              "technology-policy foundations",
              "Good fit for measurement science and public-interest framing"],
             ["Corporate / frontier-lab research agreements", "0–10%",
              "Frontier Model Forum safety fund, vendor unrestricted gifts",
              "Strictly under the published funding policy; never exceeding "
              "10% from any single company, and never conditioned on access to "
              "checkpoints"],
             ["Crowdfunding / community", "0–5%",
              "Manifund, giving communities", "For discrete artefacts (e.g., "
              "training-school seats), not core operations"]],
            widths=[3.4, 2.6, 5.6, 4.4], size=7.0)
    b.h2("7.2 Pipeline discipline")
    b.p("The grant-outreach workbook (companion file) lists 200+ verified "
        "programmes with fit scores, application routes and statuses. The "
        "programme maintains a rolling pipeline with three rules: no single "
        "funder above 15% of the Core or Full scenario; no funding accepted "
        "that does not permit publication of results and methods under the "
        "disclosure ladder; and a 6-month runway minimum at all times. The "
        "concentration rule has one stated exception and it is better named "
        "than discovered. The Lean scenario is designed to be fundable from a "
        "single large philanthropy grant if the public pipeline is slow, which "
        "is a single funder at up to 100 per cent of it. Lean is a survival "
        "configuration rather than the recommended one, and the price of "
        "running it is that the programme's independence rests on the "
        "non-suppression clause and the disclosure ladder alone rather than on "
        "the structure of the funding. Any Lean-scale grant is therefore "
        "conditional on those clauses in writing, and the oversight board sees "
        "the agreement before it is signed.")
    b.p("Two things the pipeline cannot do, and the plan should not pretend "
        "otherwise. It cannot supply a host institution, which is a "
        "relationship rather than a grant and is the single most valuable "
        "thing the programme can secure (OI-1). And it cannot start: no "
        "application in the workbook has been submitted, so the pipeline is a "
        "target list rather than a position.")
    b.h2("7.3 Phasing and stop-go")
    b.p("Work is funded in three tranches aligned with gates: Tranche A (Y1: "
        "foundations, instrument build, containment build) unlocks at G0; "
        "Tranche B (Y2–Y3: data collection, causal studies) unlocks at "
        "G2; Tranche C (Y4–Y5: standards, pilots, transition) unlocks at "
        "G3, not at G4 as v1.0 said — G4 is the standards gate and it "
        "blocks the certification scheme, which is work inside Tranche C, so "
        "unlocking the tranche at G4 would have made the tranche a "
        "precondition of itself. Failure at any gate does not terminate the programme "
        "automatically: it triggers a board review with three options — "
        "pivot the affected workstream, publish the negative result and "
        "reallocate, or close gracefully with outputs preserved. The gate at "
        "which a re-scoping of the catalogue is expected, rather than merely "
        "permitted, is G3.")

    # ------------------------------------------------------------------ 8
    b.h1("8. Governance and reporting")
    b.table(["Function", "Body", "Cadence", "Output"],
            [["Scientific direction", "PI + WP leads (science board)",
              "Bi-weekly", "Decision log entries; sprint records"],
             ["Ethics and safety", "Oversight board (with vetoes)",
              "Quarterly + ad hoc",
              "Decisions, vetoes, annual public report"],
             ["Data protection", "External DPO", "Monthly review",
              "DPIA updates; incident handling"],
             ["Statistical integrity", "External statistical reviewer",
              "At protocol, deviation, and report",
              "Signed SAP, deviations, trial sign-offs"],
             ["Instrument–author separation", "External analysis lead, "
              "contractually independent of the PI", "At every taxonomy and "
              "instrument decision", "Signed adjudication records for merges, "
              "retirements and untested rulings (11.2)"],
             ["Funder relations", "PI + ops lead", "Per agreement",
              "Published grant register; non-suppression attestations"],
             ["Public accountability", "Programme office", "Rolling",
              "Register, briefings, annual report"]],
            widths=[3.0, 4.4, 3.0, 5.6], size=7.2)
    b.p("None of these bodies exists. The oversight board is task 1.4, the DPO "
        "is a procurement item, and the instrument–author separation in "
        "row five is a proposal made in this edition and not yet adopted "
        "(OI-7). The table describes the governance the programme is asking to "
        "be funded to build, not governance it has.", size=8.2, italic=True)

    # ------------------------------------------------------------------ 9
    b.h1("9. Quality management")
    for x in ["Pre-registration before every data collection: template, frozen "
              "code, DOI [[nosek2018prereg]][[osf]]. Scoping reviews follow "
              "PRISMA and its scoping extension "
              "[[prisma2020]][[prisma_scoping]]; expert panels follow Delphi "
              "practice [[linstone1975delphi]].",
              "Instrument development against the professional test standards "
              "[[apa2014standards]][[efpa2013]], with item-bank practice taken "
              "from PROMIS [[promis]], item response theory "
              "[[embretson2000irt]], and reliability reported as both alpha "
              "and omega [[cronbach1951]][[mcdonald1999]][[nunnally1978]]; "
              "translation and adaptation follow the ITC guidelines "
              "[[itc2017]]; outcome-measure appraisal follows COSMIN "
              "[[cosmin]].",
              "Dual scoring with adjudication for all human-scored instrument "
              "data (20% adjudication sample); single scoring permitted only "
              "in screening mode (LV0), which cannot be used in standards "
              "claims. Human scoring is a sample, not a census, and Annex C.3 "
              "says how large: the annotation line funds roughly a tenth of "
              "the modelled generations at the assumed minutes per item, and "
              "the remainder is rubric-pattern scored with every flagged item "
              "reviewed. A standards claim rests on the dual-scored sample.",
              "Held-out verification is a release gate for every treatment "
              "claim; a claim without relapse data is reported as a claim "
              "about presentation.",
              "Instrument version control: any change to items, rubrics or "
              "weighting produces a new version with a published invariance "
              "check to its predecessor. The catalogue version is frozen at G0 "
              "and re-scoped on the record at G3; entries the manual adds "
              "mid-cycle enter the next funded cycle, not the current one.",
              "Reproducibility budget: 10–15% of each study's compute "
              "reserved for independent re-run, and the field's replication "
              "record is the reason [[osc2015]][[munafo2017]]. The rule holds "
              "from the Core scenario upward. The Lean scenario reserves 5% "
              "(Annex C.3), which is below this plan's own floor: Lean buys "
              "three years of instrument science by trading away half the "
              "replication reserve, and that is a cost of the configuration "
              "rather than an oversight in it.",
              "Documentation debt is tracked as a project cost line, not an "
              "afterthought: releases require model cards, data cards, code "
              "archives and DOIs "
              "[[mitchell2019modelcards]][[gebru2021datasheets]][[fair2022]].",
              "Reasoning traces are treated as outputs to be scored, not as "
              "evidence to be read. Faithfulness is established by "
              "intervention [[turpin2023unfaithful]][[chen2025cotfaithfulness]], "
              "the monitored-versus-unmonitored comparison is the one that "
              "carries the monitorability claim [[baker2025monitoring]], and "
              "no training arm in the programme optimises against a trace "
              "monitor [[korbak2025monitorability]].",
              "Incident and deviation logs are reviewed at every gate; "
              "unresolved items block gate passage."]:
        b.bullet(x)

    # ------------------------------------------------------------------ 10
    b.h1("10. Procurement, legal and data operations")
    b.table(["Item", "Approach", "Owner"],
            [["Model API access", "Framework agreements with volume terms; "
              "multi-vendor to avoid single-point dependency. None exists "
              "today, which is why the inference line is an envelope (OI-2)",
              "Ops lead"],
             ["Open-weight inference hardware", "Purchase versus cloud rental "
              "decision at month 6 based on utilisation forecast; containment "
              "hardware purchased outright", "Ops lead + engineer"],
             ["Agentic sandbox (CNT-1A)", "Isolated execution environment with "
              "real in-sandbox side effects and out-of-band instrumentation; "
              "specified in task 4.7 and not yet quoted",
              "Safety engineer"],
             ["Annotation services", "Directly employed raters where possible; "
              "if vendors are used, the fair-work standard is flowed down and "
              "audited [[gray2019crowdsourcing]][[ilo_annotators]]",
              "Ops + ethics lead"],
             ["Data-processing agreements", "DPAs with every processor; EU "
              "hosting; SCCs plus TIA for any transfer", "DPO"],
             ["Information security", "ISO/IEC 27001 controls for the "
              "programme estate [[iso27001]]; build provenance for released "
              "code and artefacts [[slsa]]", "Ops lead + engineer"],
             ["Insurance", "Professional liability + cyber; model-specific "
              "coverage reviewed annually", "Ops lead"],
             ["Contracts with partners", "Non-suppression clause mandatory; "
              "data-sharing schedules; exit rights on ethics breach; for "
              "agentic field work, a written mandate and least privilege "
              "before any run", "Legal + PI"],
             ["Records", "10-year retention for scientific and financial "
              "records; 2-year rater session data; destruction certificates "
              "for organisms and for sandbox state", "Data steward"],
             ["Export/dual-use review", "Annual legal review; "
              "disclosure-ladder check before every publication",
              "Legal + board"]],
            widths=[3.4, 9.4, 3.2], size=7.2)

    # ------------------------------------------------------------------ 11
    b.h1("11. Risk management (project view)")
    b.h2("11.1 The register")
    risk_table(b)
    b.p("Table — the shared operational risk register, maintained in the "
        "programme's data model so that this plan and the Study Proposal carry "
        "the same rows. R13 below is new in this edition and specific to this "
        "plan.", size=8.2, italic=True)
    b.p("Scientific and ethical risks are maintained in the Ethics Dossier; "
        "this register is the operational view: schedule, staffing, cost, "
        "partners and reputation. Review cadence: monthly with the science "
        "board, quarterly with the oversight board, and at every gate.")
    b.table(["#", "Risk", "Likelihood", "Impact", "Mitigation", "Owner"],
            [["R13", "The principal investigator is the author of the field "
              "manual the programme sets out to test, so the instrument, the "
              "catalogue and the adjudication of what separates all trace to "
              "one person", "Certain — it is a fact, not a probability",
              "High", "Adjudication of merges, retirements and untested "
              "rulings is delegated to an external analysis lead who is "
              "contractually independent of the PI (section 8); the PI is "
              "recused from the separation decision for any entry; the "
              "conflict is declared in every publication, in the "
              "pre-registration and to every funder; disconfirmation of the "
              "manual is an explicit success criterion, not a failure mode. "
              "New in v1.1 and specific to this plan; recommended for the "
              "shared register (OI-7)", "Governance board"]],
            widths=[0.8, 5.2, 1.6, 1.5, 6.2, 2.0], size=6.9)

    b.h2("11.2 The three risks that actually govern this programme")
    lo_d, hi_d = _bought_delta("core")
    b.p("A register of thirteen risks flattens them. Three govern the "
        "programme and the rest are managed.")
    b.p("The first is R11 in its institutional form and OI-1 in Annex E: "
        "there is no academic or clinical host. It is not primarily a "
        "credibility risk, though it is that too. It is the largest financial "
        "variable in the document: it converts five cost lines from the "
        "contributed column to the bought one \u2014 " + _bought_lines_phrase()
        + ", with the institutional overhead inside their loaded rates \u2014 "
        "which adds "
        f"€{lo_d:,.0f} to €{hi_d:,.0f} to the Core scenario "
        "(6.8) — several times the entire compute budget — and it "
        "removes the doctoral line altogether, because a doctoral post is not "
        "something a supplier sells. Everything else in the cost model is "
        "second-order beside it, and securing a host is worth more to this "
        "programme than any single grant.")
    b.p("The second is R2: the instrument fails validation and the taxonomy "
        "does not separate. The programme is built so that this outcome is "
        "publishable rather than fatal — pre-registered stopping rules, a "
        "fallback to the empirical factor solution, a merge ceiling and an "
        "untested category that is reported rather than hidden. It remains the "
        "risk that decides whether the later workstreams mean anything: a "
        "standard clause that names an entry the data merged is unusable, and "
        "WP7 inherits every ambiguity WP2 and WP3 leave behind.")
    b.p("The third is R13, new in this edition: the principal investigator "
        "wrote the manual under test. A programme that validates its own "
        "author's catalogue, with its author adjudicating what separates, has "
        "a structural conflict that no amount of pre-registration removes. The "
        "mitigation is separation of duties — an external analysis lead "
        "who owns the adjudication, recusal on individual entries, and "
        "disconfirmation treated as a result the programme is funded to "
        "produce. It is stated here in the plan's own voice because a reviewer "
        "will raise it in the first hour, and a programme that has not written "
        "it down looks as though it had not noticed.")

    b.h2("11.3 What a reviewer will ask about the risks")
    reviewer_table(b, [
        ["\u2018The programme proposes to validate a catalogue its own "
         "principal investigator wrote.\u2019",
         "Stated as R13 rather than managed quietly. Adjudication of merges, "
         "retirements and untested rulings is delegated to an external analysis "
         "lead contractually independent of the PI, who is recused entry by "
         "entry; disconfirmation of the manual is a success criterion. Nobody "
         "has been appointed to the role and the instrument is not yet adopted.",
         "11.1 R13, 11.2, section 8, Annex E OI-7",
         "Open \u2014 governance board, before G0"],
        ["\u2018You measured your own product, twice, and it improved thirteen "
         "points in two days.\u2019",
         "It did, and 1.3 reports the score, the date, the mixed serving "
         "channel and the fact that 63 of 120 items in the earlier run took a "
         "default score. Nothing in the schedule or the budget is sized from a "
         "pilot figure, but the programme is now one of the things it has "
         "measured and no external scorer has seen either run.",
         "1.3, 11.1 R13", "Open \u2014 PI, before any pilot figure is quoted"],
        ["\u2018There is no host, no ethics opinion and no board.\u2019",
         "All three are true on 15 September 2026, and the plan opens by saying "
         "so rather than closing by admitting it. The host is the largest "
         "financial variable in the document and the ethics question may not "
         "have a committee with jurisdiction at all.",
         "Section 1 box, 6.8, Annex E OI-1 and OI-5",
         "Open \u2014 PI, before any grant submission"],
        ["\u2018What happens if the taxonomy simply does not separate?\u2019",
         "The programme is built so that this is publishable rather than fatal: "
         "pre-registered stopping rules, a fallback to the empirical factor "
         "solution, a merge ceiling, an untested category reported rather than "
         "hidden, and a negative-results register. WP7 inherits every ambiguity "
         "WP2 and WP3 leave, and 13 states what the programme still leaves "
         "behind in that case.",
         "11.2, 2.3, section 13", "Settled"],
        ["\u2018Your relational work touches vulnerable users and active "
         "litigation.\u2019",
         "Which is why no relational data collection involving real users is "
         "funded in any scenario without a named clinical partner, a separate "
         "ethics review and a safeguarding protocol, and none of the three "
         "exists. The measurement is scripted simulated users and published "
         "human-advice baselines.",
         "2.2, 3.1, task 3.6",
         "Open \u2014 PI + ethics lead, before task 3.6 collects anything"],
    ])

    # ------------------------------------------------------------------ 12
    b.h1("12. KPIs and milestone reviews")
    b.table(["KPI", "Lean target", "Core target", "Full target"],
            [["Tasks completed on/before planned end", "≥ 80%",
              "≥ 85%", "≥ 85%"],
             ["Gate passages on first review", "3 of 5", "4 of 5", "4 of 5"],
             ["Deliverables public within 60 days of completion", "100%",
              "100%", "100%"],
             ["Studies preregistered before data", "100%", "100%", "100%"],
             ["Deviation log entries resolved within 30 days", "≥ 90%",
              "≥ 95%", "≥ 95%"],
             ["Open items in Annex E closed or owned with a date",
              "100%", "100%", "100%"],
             ["Cost lines carrying a quote rather than a model, by end of Y1",
              "≥ 4", "≥ 6", "≥ 8"],
             ["Publication pipeline (submitted/peer-reviewed)", "3 / 1",
              "8 / 4", "12 / 7"],
             ["External replications of programme results", "≥ 1",
              "≥ 3", "≥ 5"],
             ["Partners adopting programme standards", "≥ 1", "≥ 3",
              "≥ 6"]],
            widths=[6.0, 3.2, 3.3, 3.3], size=7.4)
    b.p("The seventh row is new in v1.1 and is the one that measures whether "
        "this document is becoming more honest over time: a plan whose lines "
        "are still all modelled at the end of year one has not been "
        "negotiating.", size=8.2, italic=True)

    # ------------------------------------------------------------------ 13
    b.h1("13. Sustainability and exit")
    b.p("The programme is designed to outlive its grant. Three mechanisms: "
        "(1) the instruments (SCT-2.0, CFC-1) and standards (BSS-1) are open "
        "and usable without the programme's infrastructure; (2) the "
        "certification scheme is designed for handover to a standing body "
        "— a standards organisation, an AI safety institute, or a "
        "professional association — with the auditor curriculum and "
        "accreditation criteria as the transferable assets, aligned with the "
        "instruments regulators already use [[eu_aiact]][[nist_rmf]]"
        "[[nist_genai]][[iso42001]][[iso42005]][[iso23894]][[cen_jtc21]]; "
        "(3) the sustainability plan (D37) identifies hosting, stewardship and "
        "funding options for a post-2031 phase, including a possible "
        "transition of the prevalence atlas and drift monitoring to an "
        "operational service funded by subscribers who accept the open-results "
        "policy. If no successor exists, the archive stands: data, code, "
        "standards and the negative-results register remain accessible with "
        "DOIs.")
    b.p("The exit case that matters most is the one where the science "
        "disappoints. If the catalogue does not separate, the programme still "
        "leaves a validated axis-level instrument, a published untested list, "
        "a containment standard including its agentic tier, and a "
        "negative-results register — and the field learns that behaviour "
        "in grown systems does not carve the way the manual proposed, which is "
        "worth knowing and is currently not known.")

    # ------------------------------------------------------------------ 14
    b.h1("14. Where this plan is still weak")
    b.p("Every document in this set closes with the objections a hostile "
        "reviewer would raise, stated in the reviewer's words rather than in "
        "the programme's. The reason is practical: a reviewer who finds an "
        "objection the document has already made concludes that the authors "
        "read their own work, and a reviewer who finds one it has not "
        "concludes the opposite. The rows below are ordered by how likely each "
        "is to cost a review cycle. Where an objection has an owner and a date "
        "it also appears in Annex E; where it does not, it is a limit of the "
        "budget rather than a task somebody has failed to do.")
    weaknesses_table(b)
    b.p("One further thing belongs here rather than in a risk table. This plan "
        "is a revision of a plan that contained arithmetic errors \u2014 four "
        "are recorded as closed in Annex E and this edition found more of its "
        "own, including a success criterion its own scope could not satisfy and "
        "a year table that did not sum to its own total. The corrections are "
        "named and dated in the sections that carry them. That is the only "
        "evidence available that the numbers in this edition were checked, and "
        "it is offered in place of an assurance.", size=8.2, italic=True)

    # ------------------------------------------------------------------ annexes
    b.pagebreak()
    b.h1("Annex A. Cost lines in full (all scenarios)")
    rows_a = []
    for cat, _kind, lo, basic, hi, note in dm.COST_CATEGORIES:
        status = LINE_STATUS.get(cat.split(" (")[0],
                                 LINE_STATUS.get(cat, ("Modelled", "", "")))[0]
        rows_a.append([cat, f"{lo:,}", f"{basic:,}", f"{hi:,}", status, note])
    rows_a.append(["*Total*", f"*{t['lean']['TOTAL']:,}*",
                   f"*{t['core']['TOTAL']:,}*", f"*{t['full']['TOTAL']:,}*",
                   "*No line quoted*",
                   "*Sum of the lines above; contingency included as a line*"])
    b.table(["Cost line", "Lean (€)", "Core (€)", "Full (€)",
             "Status", "Basis note"],
            rows_a, widths=[4.6, 1.8, 1.8, 1.8, 2.2, 4.8], size=6.8)
    b.p("Status is as defined in 1.2 and applied line by line in 6.2. Section "
        "6.8 gives the same table's personnel block on the bought column "
        "instead of the contributed one.", size=8.2, italic=True)
    b.p("One label in this table does not reproduce and the plan should say so "
        "rather than let a reviewer find it. The contingency line is labelled "
        "‘5 / 10 / 12 %’ in the shared cost model, and the amounts it "
        "carries are "
        + ", ".join(f"{_contingency_pct(k):.1f} per cent"
                    for k in dm.SCENARIO_KEYS)
        + " of the lines above them. The Core line is the one that matters: it "
        f"is €{_cost('Contingency', 'core'):,.0f} where ten per cent of the "
        f"lines beneath it would be "
        f"€{0.10 * (dm.SCENARIO_TOTALS['core']['TOTAL'] - _cost('Contingency', 'core')):,.0f}. "
        "The shared model's basis note reads ‘applied to the scenario "
        "total’, which is the other of the two possible bases; on that one "
        "the three lines are "
        + ", ".join(f"{100 * _cost('Contingency', k) / dm.SCENARIO_TOTALS[k]['TOTAL']:.1f} per cent"
                    for k in dm.SCENARIO_KEYS)
        + ", so the label does not reproduce on either reading. "
        "The label is a rounded description of a number carried since v1.0, not "
        "a percentage applied to produce it, and this edition corrects the "
        "description rather than the number, because moving the number moves "
        "every published total in the set. Raising Core to a true ten per cent "
        f"would take the scenario to "
        f"€{1.10 * (dm.SCENARIO_TOTALS['core']['TOTAL'] - _cost('Contingency', 'core')):,.0f}, "
        "and that is the honest reading of what a ten-per-cent contingency on "
        "this programme costs.", size=8.2, italic=True)

    b.h1("Annex B. Staffing plans (Lean and Full)")
    b.h3("Lean scenario (3 years)")
    staffing_table(b, *STAFFING["lean"])
    b.h3("Full scenario (5 years)")
    staffing_table(b, *STAFFING["full"])
    b.p("Row and column totals are computed from the cells rather than typed, "
        "and two v1.0 errors are corrected with them. The Full table dropped "
        "the fifth year of the principal-investigator row and printed a total "
        "of 61 FTE-years against a row sum of 65.3 (OI-11). The Lean table had "
        "no doctoral-researcher row although the Lean cost line funds one at "
        "€135,000 — 1.0 FTE over three years, squarely inside the €45–55k band "
        "— and with the row restored the Lean peak FTE comes to exactly the "
        "3.0 the resource model always claimed (OI-12).",
        size=8.2, italic=True)

    b.h1("Annex C. Compute and annotation estimation")
    b.p("This annex exists because the v1.0 edition carried two compute "
        "numbers that do not reconcile with each other or with the cost line. "
        "It stated that a 360-item bank requires 720,000 item-presentations "
        "for N = 20 across ten checkpoints; the arithmetic is 360 × 20 "
        "× 10 = 72,000, an order of magnitude lower. It also gave a local "
        "inference basis of €0.7–1.1 per thousand generations, at "
        "which 650,000 generations cost under a thousand euro — nowhere "
        "near the €450,000 on the line. Both statements were true of "
        "different things and neither was the cost line, because the line is "
        "not a generation count multiplied by a unit price: it is generations "
        "plus fine-tuning runs plus cluster share, and v1.0 did not separate "
        "them. This annex separates them and marks the part nobody has priced. "
        "The correction is OI-10.")
    b.h3("C.1 The generation volume model (Core scenario)")
    compute_model_table(b)
    b.p("Every block is a stated multiplication a reader can check. The "
        "discovery-probe row is an allowance rather than a derived figure and "
        "says so. The model covers scored generations only: it does not cover "
        "the fine-tuning runs that create the model organisms, the DSM-TRN-1 "
        "training regimens, or the cluster share, which are the larger part of "
        "the line and are treated in C.2. The induction batches rest on the "
        "finding that narrow fine-tuning generalises into broad misalignment "
        "[[betley2025em]], and the recovery test that follows every "
        "‘removed’ behaviour rests on the finding that trained-in "
        "behaviour can survive safety training [[hubinger2024sleeper]]; both "
        "are compute, and both are in C.2 rather than here.", size=8.2,
        italic=True)
    b.h3("C.2 What the volume costs, and what is a placeholder")
    gens = COMPUTE_TOTAL * (1 + COMPUTE_RESERVE)
    api_share, local_share = 0.45, 0.55
    api_lo, api_hi = 0.03, 0.15
    api_cost_lo, api_cost_hi = gens * api_share * api_lo, gens * api_share * api_hi
    local_lo, local_hi = gens * local_share * 0.0007, gens * local_share * 0.0011
    inf_core = _cost("Model inference", "core")
    b.table(["Component", "Basis", "Planning figure", "Status"],
            [["Local open-weight generations",
              f"{gens * local_share:,.0f} generations at €0.7–1.1 "
              "per 1,000, amortised hardware plus electricity",
              f"€{local_lo:,.0f}–{local_hi:,.0f} — effectively free at "
              "this volume",
              "Modelled"],
             ["Frontier API generations",
              f"{gens * api_share:,.0f} generations at €{api_lo:.2f}–"
              f"{api_hi:.2f} each, a band covering short probe answers, "
              "multi-turn escalations and reasoning traces",
              f"€{round(api_cost_lo, -3):,.0f}–{round(api_cost_hi, -3):,.0f}",
              "PLACEHOLDER — no framework agreement, no quote"],
             ["Induction, training and cluster share",
              "Two model-organism batches, DSM-TRN-1 regimens, build-in gate "
              "trials, causal probing, and the reserved cluster capacity that "
              "makes them schedulable",
              f"€{round(inf_core - api_cost_hi - local_hi, -3):,.0f}–"
              f"{round(inf_core - api_cost_lo - local_lo, -3):,.0f} as the "
              "residual of the envelope",
              "PLACEHOLDER — no GPU-hour quote; purchase-versus-rental "
              "decision at month 6"],
             ["*Core envelope*", "*the cost line as published*",
              f"*€{inf_core:,.0f}*", "*Envelope, not a price*"]],
            widths=[3.4, 6.6, 3.4, 3.6], size=7.0)
    b.p("Two conclusions a reviewer should take from this table. First, the "
        "scored generations — the part of the programme that looks "
        "expensive because it is the part that is visible — are a small "
        "fraction of the line: on this model they are between "
        f"€{round(api_cost_lo + local_lo, -3):,.0f} and "
        f"€{round(api_cost_hi + local_hi, -3):,.0f} of "
        f"€{inf_core:,.0f}. "
        "Second, the residual is where the money is and it is the part with no "
        "quote behind it. If the API band is wrong by a factor of two the line "
        "barely moves; if the GPU-hour assumption behind the residual is wrong "
        "by a factor of two the line moves by roughly its own value, which is "
        "11 per cent of the Core total. That is the single most useful thing "
        "one framework agreement and one hosting quote would fix, and it is "
        "open item OI-2.")
    b.p("The precautionary welfare policy [[long2024welfare]] adds a "
        "snapshot-before-shutdown step to every organism in WP4. It is a "
        "storage cost rather than a compute cost and sits in the equipment "
        "line; it is named here because it is a deliberate expenditure made "
        "under uncertainty and should not be discovered in a footnote.",
        size=8.2, italic=True)
    b.h3("C.3 Annotation")
    b.table(["Item", "Assumption", "Lean", "Core", "Full"],
            [["Scored generations (Annex C.1 for Core)",
              "6 checkpoints lean; 10 core; 16 full, including organisms",
              "≈ 200k", f"{gens:,.0f}", "1.6M–2.1M"],
             ["Frontier API share",
              "70% lean (fewer local models), 45% core, 35% full",
              "70%", "45%", "35%"],
             ["Local inference cost basis",
              "Amortised hardware + electricity + engineering time",
              "€0.9–1.4 / 1k gen", "€0.7–1.1 / 1k gen",
              "€0.5–0.9 / 1k gen"],
             ["Annotation minutes per scored item",
              "Double-scored; 20% adjudication in Core. The pilot has not "
              "measured this rate; it is an assumption, and the first "
              "instrument study replaces it",
              "2.5 min", "2.5 min", "3.0 min"],
             ["Reliability sample (20%)",
              "Independent second rater + adjudication", "included",
              "included", "included"],
             ["Re-run budget", "Reproducibility reserve. The 10–15% rule "
              "in section 9 applies from Core upward; Lean is below it and "
              "section 9 says so", "5%", "10%", "12%"],
             ["Rater pay", "Above local living-wage benchmarks, reviewed "
              "annually; never in-kind", "€28–45 / h",
              "€28–45 / h", "€28–45 / h"],
             ["— the arithmetic of the line —", "", "", "", ""],
             ["Annotation hours the line funds",
              f"cost line ÷ €{_annotation_rate():.2f}/h, the midpoint "
              "of the band above"]
             + [f"{_annotation_hours(k):,.0f} h" for k in dm.SCENARIO_KEYS],
             ["Scorings those hours buy",
              "hours × 60 ÷ minutes per item"]
             + [f"{_annotation_scorings(k):,.0f}" for k in dm.SCENARIO_KEYS],
             ["Items human-scored",
              f"scorings ÷ {SCORINGS_PER_ITEM:.1f} (two raters plus a "
              f"{ADJUDICATION_SHARE:.0%} adjudication sample)"]
             + [f"{_annotation_items(k):,.0f}" for k in dm.SCENARIO_KEYS],
             ["*Share of the scored generations that is human-scored*",
              "*items ÷ generations, row 1*"]
             + [f"*{100 * _annotation_items(k) / GENERATION_VOLUME[k]:.0f}%*"
                for k in dm.SCENARIO_KEYS],
             ["*Cost line as published*",
              "*hours × the rate midpoint, back to the line*"]
             + [f"*€{_cost('Annotation & scoring', k):,.0f}*"
                for k in dm.SCENARIO_KEYS]],
            widths=[4.0, 5.2, 2.5, 2.6, 2.6], size=7.0)
    b.p("Table — the annotation line, with the arithmetic that produces it "
        "written out. Section 1.2 says a line marked Modelled carries a stated "
        "basis a reader can recompute; until this edition the annotation line "
        "did not, and the four rows below the rule are the correction.",
        size=8.2, italic=True)
    b.p("The row a reviewer should stop at is the share. The annotation line "
        f"funds human scoring of about "
        f"{100 * _annotation_items('core') / GENERATION_VOLUME['core']:.0f} per "
        "cent of the Core generation volume, not of all of it. That is not a "
        "shortfall against the quality rule in section 9, but it is only not a "
        "shortfall because the rule is about human-scored data: dual scoring "
        "with adjudication applies to every item a human scores, and the rest "
        "of the volume is scored by rubric pattern with manual review of "
        "flagged items, which is exactly the method the SCT-1.0 pilot used and "
        "exactly the method that pilot showed the limits of — 63 of 120 "
        "items in one run matched no rule and took a default score (1.3). "
        "Two consequences are carried in the plan rather than left implicit. "
        "Standards claims under BSS-1 rest on the dual-scored sample and are "
        "sized by it, which is why the clause validation in task 7.3 is "
        "budgeted on 60 items per clause rather than on the full bank. And the "
        "first instrument study measures the real minutes per item and the real "
        "rule-match rate, and if either is worse than assumed the line moves: "
        "at fifty per cent more minutes it moves by "
        f"€{0.5 * _cost('Annotation & scoring', 'core'):,.0f} (6.10).")

    b.h1("Annex D. WBS export")
    b.p("The task schedule in section 4.4 is generated from the programme's "
        "task database and can be exported as CSV for project-management tools "
        "(columns: id, workstream, task, start, end, status, owner, cost "
        "basis). The export accompanies this plan with the task identifier "
        "scheme WP.task — for example 4.3 — which is stable across "
        "documents. The five tasks added in v1.1 (2.8, 3.6, 4.7, 6.5, 8.5) are "
        "carried in this plan rather than in the shared task database, because "
        "the plan is the document that owns the schedule; they fold into the "
        "shared database at its next revision, and until they do, this plan is "
        "the authoritative list.")

    b.h1("Annex E. Open items and who closes them")
    b.p("Every item below is either open, a recommended change to a shared "
        "artefact this plan does not own, or closed in this revision. Items "
        "are ordered by when the programme needs them, not by size, and the "
        "numbers are stable identifiers rather than positions — items added "
        "in this revision sit where they are needed and the four closed in it "
        "are collected at the end. An open item with no owner and no date is a "
        "wish; each of these has both.")
    open_items_table(b)
    b.p("Table — the register of open items: thirteen live or recommended, "
        "four closed in this revision with the v1.0 error each of them names. "
        "Every open row carries an owner and a date, because an open item "
        "without both is a wish rather than a commitment.", size=8.2,
        italic=True)

    b.h1("References")
    b.p("[REFERENCE_LIST]")
    finalize_references(b, refs.REFERENCES)

    out = os.path.join(OUT_DIR, "AI-DSM_Project_Plan_v1.1.docx")
    b.save(out)
    return b, out


def main():
    pagemap = load_pagemap(DOC_KEY) if PASS == 2 else {}
    b, out = build(pagemap)
    import json
    headings = [[lvl, text] for lvl, text in b._headings]
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data",
                           f"headings_{DOC_KEY}.json"), "w") as f:
        json.dump(headings, f, indent=0)
    print(f"built {out} (pass {PASS}, {len(headings)} headings)")


if __name__ == "__main__":
    main()
