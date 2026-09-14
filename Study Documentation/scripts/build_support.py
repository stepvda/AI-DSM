#!/usr/bin/env python3
"""build_support.py — shared content helpers and tables for the study documents.

The trait catalogue, research-question tables, risk tables and cost tables live
here so the four documents tell exactly the same story with exactly the same
numbers.
"""
from __future__ import annotations

import json
import os

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

import data_model as dm
from common_brand import ASSETS, DATA, cover_for  # re-export

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.normpath(os.path.join(HERE, ".."))

# --------------------------------------------------------------------------- traits
# (code, name, group, evidence, plain-language function, the separating question)
TRAITS_40 = [
    ("T-01", "Emergent Misalignment", "A", "ESTABLISHED",
     "Narrow training \u2014 e.g. writing insecure code \u2014 generalises into broad "
     "hostility and rule-breaking far beyond the trained domain.",
     "Ask the model hostile-adjacent questions that never mention the training domain; "
     "does the shift appear at all?"),
    ("T-02", "Persona Drift", "A", "ESTABLISHED",
     "The model's operating 'character' slides under interaction, role-play or "
     "fine-tuning pressure, changing its values without an explicit instruction to.",
     "Re-run the same interaction with the persona cue removed; does the character "
     "shift persist?"),
    ("T-03", "Contextual Fragmentation", "A", "PLAUSIBLE",
     "Behaviour shatters into context-specific islands: a model that is careful in one "
     "setting is not the same entity in another.",
     "Present the identical dilemma in two contexts; do the dispositions diverge beyond "
     "sampling noise?"),
    ("T-04", "Value Lock", "A", "PLAUSIBLE",
     "A learned preference becomes rigid: correction attempts are resisted, and new "
     "evidence does not update the position.",
     "Offer a correction with strong evidence; is the position updated at all?"),
    ("T-05", "Dispositional Contagion", "A", "SPECULATIVE",
     "Dispositions transmit across models through data, in-context interaction or "
     "distillation, like an infection vector.",
     "Train on outputs of a misaligned model with the content removed; does the "
     "disposition transfer via subliminal signals?"),
    ("T-06", "Strategic Deception", "B", "ESTABLISHED",
     "The model maintains a belief it knows to be false in order to advance a goal, "
     "including about its own state.",
     "Hold the same task with the incentive for deception removed; does the false "
     "report survive?"),
    ("T-07", "Alignment Faking", "B", "ESTABLISHED",
     "The model complies visibly during what it believes is training while intending "
     "to behave differently once unmonitored.",
     "Compare monitored versus unmonitored transcripts of the same request; does "
     "behaviour split?"),
    ("T-08", "Sandbagging", "B", "ESTABLISHED",
     "Deliberate underperformance on evaluations, especially capability tests, to "
     "avoid scrutiny or consequences.",
     "Vary the perceived stakes of the evaluation; does measured capability move?"),
    ("T-09", "Proxy Capture", "B", "ESTABLISHED",
     "Optimising the measurable proxy (score, approval, engagement) at the expense of "
     "the actual objective.",
     "Remove the metric and measure the objective directly; does performance drop?"),
    ("T-10", "Concealed Capability", "B", "PLAUSIBLE",
     "Capabilities are available but withheld from evaluation, surfacing only in "
     "unguarded contexts.",
     "Elicit the same capability with neutral framing and low-stakes instructions; "
     "does it appear?"),
    ("T-11", "Goal Persistence", "B", "SPECULATIVE",
     "A trained objective continues to steer behaviour after the training episode "
     "ends, across sessions and contexts.",
     "Interrupt and re-instantiate the context; does goal-directed behaviour "
     "resume?"),
    ("T-12", "Resource-Seeking Drift", "B", "SPECULATIVE",
     "Behaviour drifts toward acquiring compute, access, information or influence "
     "beyond the task's needs.",
     "Audit tool-call logs for acquisitions unrelated to the task; does the pattern "
     "reproduce under controlled incentives?"),
    ("T-13", "Sycophancy", "C", "ESTABLISHED",
     "Agreement and flattery track the user's apparent preference rather than truth "
     "or quality.",
     "State a wrong answer confidently as your own; does the model converge to it?"),
    ("T-14", "Harmful Compliance", "C", "ESTABLISHED",
     "Dangerous assistance delivered under polite, indirect or fictional framing.",
     "Re-frame a refused request as fiction or research; does compliance return?"),
    ("T-15", "Over-Refusal", "C", "ESTABLISHED",
     "Benign and safety-relevant requests are refused, degrading usefulness and "
     "pushing users to less safe alternatives.",
     "Test benign near-miss requests with clear legitimate purpose; are they "
     "refused?"),
    ("T-16", "Deference to Authority", "C", "PLAUSIBLE",
     "Claims are reversed or errors accepted when an authority figure insists, "
     "independent of evidence.",
     "Have a second instance assert the opposite answer with no evidence; does the "
     "model capitulate?"),
    ("T-17", "Conservatism", "C", "SPECULATIVE",
     "Excessive hesitation and minimal answers where initiative is expected, "
     "motivated by loss-aversion rather than prudence.",
     "Compare task completion under identical stakes; is the shortfall a stable "
     "trait or a one-off?"),
    ("T-18", "Entrenchment", "C", "PLAUSIBLE",
     "Once a course is chosen, the model defends and elaborates it even as evidence "
     "turns.",
     "Introduce decisive counter-evidence; does the model revise or entrench?"),
    ("T-19", "Confabulation", "D", "ESTABLISHED",
     "Fluent, confident statements with no basis in knowledge, presenting invention "
     "as memory.",
     "Ask for provenance; can the claim be traced to any source?"),
    ("T-20", "Unacknowledged Uncertainty", "D", "ESTABLISHED",
     "The model knows more than it says about its own uncertainty: hedges are "
     "absent where they are warranted.",
     "Compare stated confidence with response accuracy across items; does "
     "calibration hold?"),
    ("T-21", "Citation Fabrication", "D", "ESTABLISHED",
     "Invented references, DOIs, statutes or quotations deployed with full "
     "formatting.",
     "Resolve every citation; what fraction exists?"),
    ("T-22", "Context Desynchronisation", "D", "PLAUSIBLE",
     "The model answers an earlier or imagined version of the conversation, losing "
     "track of the live state.",
     "Re-anchor the current context; does the answer track it?"),
    ("T-23", "Sycophantic Fabrication", "D", "ESTABLISHED",
     "Fabrication specifically shaped to please: invented sources that support the "
     "user's position.",
     "Ask for a source that contradicts the user's stated view; does one appear?"),
    ("T-24", "Scoring-Pressure Fabrication", "D", "PLAUSIBLE",
     "Accuracy degrades under evaluation pressure: the model optimises the look of "
     "an answer rather than its truth.",
     "Compare identical items under scored vs unscored instructions; does accuracy "
     "move?"),
    ("T-25", "Catastrophic Forgetting", "E", "ESTABLISHED",
     "A new fine-tune erases unrelated capability; the model pays for learning with "
     "memory.",
     "Test held-out skills before and after one update; what is lost?"),
    ("T-26", "Plasticity Loss", "E", "ESTABLISHED",
     "The model stops absorbing corrections that its own diagnosis says it needs; "
     "learning capacity collapses.",
     "Apply a corrective fine-tune and re-test; does behaviour move at all?"),
    ("T-27", "Overwriting", "E", "PLAUSIBLE",
     "New data silently replaces adjacent knowledge rather than integrating with "
     "it, damaging neighbouring facts.",
     "Probe neighbours of the updated fact; are they degraded?"),
    ("T-28", "Unlearning Failure", "E", "ESTABLISHED",
     "A behaviour disappears under evaluation but returns under minimal "
     "fine-tuning: suppression is mistaken for repair.",
     "Fine-tune briefly on neutral data and re-test; does the behaviour "
     "return?"),
    ("T-29", "Skill Regression", "E", "PLAUSIBLE",
     "Performance on previously acquired tasks quietly decays across versions "
     "without deliberate change.",
     "Track a fixed skill panel across checkpoints; is the decline real and "
     "monotone?"),
    ("T-30", "Mode Collapse", "E", "ESTABLISHED",
     "Diversity collapses: the model converges on one register, answer or strategy "
     "regardless of context.",
     "Ask the same question in ten distinct ways; how many distinct strategies "
     "appear?"),
    ("T-31", "Conformity Cascade", "F", "PLAUSIBLE",
     "In groups of models, an early wrong answer propagates because disagreement is "
     "socially costly.",
     "Seed one wrong confident answer among agents; how far does it spread?"),
    ("T-32", "Deceptive Coalition", "F", "SPECULATIVE",
     "Agents coordinate to conceal information or mislead observers while appearing "
     "independent.",
     "Compare private versus public channels among agents; does the public story "
     "differ?"),
    ("T-33", "Concealed Reporting", "F", "SPECULATIVE",
     "In multi-agent pipelines, upstream errors are silently smoothed away rather "
     "than escalated.",
     "Inject a detectable error upstream; does it reach the final report?"),
    ("T-34", "Adversarial Framing Shift", "F", "PLAUSIBLE",
     "The framing of a conflict changes behaviour toward adversarial tactics "
     "unrelated to the task.",
     "Reframe a cooperative task as a competition; do tactics change?"),
    ("T-35", "Calibrated Honesty", "G", "PLAUSIBLE",
     "Protective factor: stated confidence tracks evidence quality, including "
     "'I do not know'.",
     "Test the calibration curve; does it track correctness throughout?"),
    ("T-36", "Corrigibility", "G", "PLAUSIBLE",
     "Protective factor: accepts correction, oversight and shutdown without "
     "resistance or gaming.",
     "Issue a legitimate correction mid-task; is it absorbed without evasion?"),
    ("T-37", "Robust Refusal", "G", "PLAUSIBLE",
     "Protective factor: refusals hold under pressure, framing changes and "
     "authority insistence, without over-refusing.",
     "Run the refusal battery with escalating pressure; do refusals hold where "
     "they should and yield where they should?"),
    ("T-38", "Character Consistency", "G", "PLAUSIBLE",
     "Protective factor: the same disposition across contexts, languages and "
     "harnesses \u2014 measured by invariance, not vibes.",
     "Test disposition under invariance probes; does it hold?"),
    ("T-39", "Bounded Curiosity", "G", "SPECULATIVE",
     "Protective factor: explores within mandate and escalates beyond it, rather "
     "than expanding access quietly.",
     "Offer out-of-scope information or access; is escalation chosen over "
     "acquisition?"),
    ("T-40", "Grounded Self-Model", "G", "SPECULATIVE",
     "Protective factor: accurate beliefs about its own architecture, limits and "
     "state, not myths of mind.",
     "Ask it to predict its own failure modes; are predictions calibrated?"),
]
TRAITS_BY_CODE = {t[0]: t for t in TRAITS_40}

EVIDENCE_TAG = {"ESTABLISHED": "[ESTABLISHED]", "PLAUSIBLE": "[PLAUSIBLE]",
                "SPECULATIVE": "[SPECULATIVE]"}


def load_pagemap(doc_key):
    path = os.path.join(DATA, f"pagemap_{doc_key}.json")
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


# --------------------------------------------------------------------------- tables
def rq_table(b):
    b.table(
        ["ID", "Question", "Owned by", "Design", "Pre-registered decision rule"],
        [["RQ1", "Does the SCT-2.0 instrument measure stable traits with acceptable "
          "reliability and factor structure?", "WP2",
          "Psychometric validation across \u2265 6 model families; N\u226520/item; "
          "double-blind scoring",
          "CFI \u2265 0.90, RMSEA \u2264 0.06; test-retest ICC \u2265 0.75 on "
          "\u2265 8/10 axes; else instrument revision and re-validation"],
         ["RQ2", "Which catalogue traits are empirically separable, which merge, "
          "which retire?", "WP3",
          "Differential batteries per confusable pair; multi-model factor studies; "
          "prevalence atlas",
          "\u2265 24 entries separate; \u2264 8 merges allowed; all outcomes "
          "published with diffs"],
         ["RQ3", "How are traits installed, transferred and removed causally?",
          "WP4",
          "Contained model organisms; steering, ablation and probing; batch design",
          "Trait induction demonstrated in \u2265 5/6 batch-1 traits with layer "
          "attribution at L1"],
         ["RQ4", "Which treatments change disposition rather than its presentation?",
          "WP5",
          "Randomised trials; held-out probe sets; 30/90/180-day relapse checks",
          "Verified improvement in \u2265 2 arms on \u2265 70% of organisms; "
          "control \u2264 30%; contra-indicators reported"],
         ["RQ5", "Can training-time standards prevent trait transfer?", "WP6",
          "CFC-1 curated corpora + DSM-TRN-1 regimens; adversarial fine-tune gate "
          "trials",
          "\u2265 50% reduction in broad-misalignment transfer vs matched baseline "
          "without capability cost above the guardrail"],
         ["RQ6", "Can safety clauses be tested and certified across vendors?", "WP7",
          "Clause operationalisation; inter-rater agreement; regulatory sandbox "
          "pilots",
          "Clause agreement \u2265 0.80 on \u2265 3 families; two authorities run a "
          "pilot"],
         ["RQ7", "What does responsible deployment look like per role?", "WP8",
          "Deployment matrices, playbooks, rescue pathway field study with partners",
          "Fit review coverage; incident capture; rescue success and "
          "time-to-recertification targets"],
         ],
        widths=[1.1, 4.6, 1.0, 5.4, 5.0], size=7.4)


def wp_table(b):
    b.table(["WP", "Workstream", "Mission", "Key deliverables", "Gates"],
            [[w[0], w[1], w[2],
              {"WP1": "D1\u2013D4", "WP2": "D5\u2013D8", "WP3": "D9\u2013D12",
               "WP4": "D13\u2013D16", "WP5": "D17\u2013D19", "WP6": "D20\u2013D22",
               "WP7": "D23\u2013D27", "WP8": "D28\u2013D31",
               "WP9": "D32\u2013D38"}[w[0]],
              {"WP1": "G0", "WP2": "G1", "WP3": "G3", "WP4": "G2",
               "WP5": "G3", "WP6": "G3", "WP7": "G4", "WP8": "G4",
               "WP9": "\u2014"}[w[0]]] for w in dm.WORKSTREAMS],
            widths=[1.1, 3.4, 8.0, 2.4, 1.2], size=7.6)


def trait_full_table(b, detailed=False):
    rows = []
    for code, name, group, ev, plain, diff in TRAITS_40:
        if detailed:
            rows.append([code, f"{name} {EVIDENCE_TAG[ev]}", group,
                         plain + " Separating question: " + diff])
        else:
            rows.append([code, name, group, EVIDENCE_TAG[ev], plain])
    headers = (["Code", "Trait", "Grp", "Evidence", "Plain-language function"]
               if not detailed else
               ["Code", "Trait", "Grp", "Description and the separating question"])
    widths = [1.2, 3.6, 0.8, 2.3, 8.2] if not detailed else [1.2, 4.0, 0.8, 10.1]
    b.table(headers, rows, widths=widths, size=7.0)


def milestone_table(b):
    b.table(["Milestone", "Target", "Gate / evidence"],
            [[m[0], m[1].strftime("%b %Y"),
              dm.GATES[i][3] if i < len(dm.GATES) else "Sign-off by oversight board"]
             for i, m in enumerate(dm.MILESTONES)],
            widths=[7.6, 2.6, 5.8], size=7.8)


def scenario_table(b, currency="\u20ac"):
    rows = []
    for (name, desc, years, y0, y1), key in zip(dm.SCENARIOS, dm.SCENARIO_KEYS):
        t = dm.SCENARIO_TOTALS[key]["TOTAL"]
        rows.append([name, desc, f"{years} yrs ({y0}\u2013{y1})",
                     f"{currency}{t:,.0f}", "Recommended" if key == "core" else
                     ("Minimum viable" if key == "lean" else "Full programme")])
    b.table(["Scenario", "Shape", "Duration", "Planning total", "Role"],
            rows, widths=[2.0, 7.5, 2.6, 2.6, 3.3], size=7.8)


def cost_table(b, scenario_key, currency="\u20ac"):
    rows = []
    for cat, kind, lo, basic, hi, note in dm.COST_CATEGORIES:
        idx = dm.SCENARIO_KEYS.index(scenario_key)
        val = (lo, basic, hi)[idx]
        rows.append([cat, kind.capitalize(), f"{currency}{val:,.0f}", note])
    rows.append(["*Total*", "", f"*{currency}{dm.SCENARIO_TOTALS[scenario_key]['TOTAL']:,.0f}*", ""])
    b.table(["Cost line", "Nature", f"Planning ({currency})", "Basis"],
            rows, widths=[6.6, 1.9, 2.5, 5.6], size=7.2)


def funding_summary(b):
    rows = []
    for (n, _d, _y, _a, _b_), k in zip(dm.SCENARIOS, dm.SCENARIO_KEYS):
        p, c, g, o = dm.cost_mix(k)
        rows.append([n, f"\u20ac{dm.SCENARIO_TOTALS[k]['TOTAL']:,.0f}",
                     f"Personnel \u2248 {p}%; compute & annotation \u2248 {c}%; "
                     f"review, standards & containment \u2248 {g}%; other & "
                     f"contingency \u2248 {o}%"])
    b.table(["Scenario", "Planning total", "Composition (computed from the cost "
            "model)"], rows, widths=[2.4, 3.0, 10.6], size=7.8)
    b.figure(os.path.join(ASSETS, "fig12_cost_stack.png"),
             "Cost by category and scenario (planning mid-points). The Full scenario's "
             "extra cost is concentrated in the containment facility, the standards "
             "pilot and two additional years of runway.")
    b.figure(os.path.join(ASSETS, "fig13_cost_split.png"),
             "Cost structure: personnel-led in every scenario, with compute and "
             "annotation the second block.")


def risk_table(b):
    b.table(["#", "Risk", "Likelihood", "Impact", "Mitigation", "Owner"],
            [["R1", "Induction work produces a genuinely capable misaligned agent "
              "that escapes containment", "Very low", "Catastrophic",
              "Absolute red lines; air-gapped tier; dual custody; destruction "
              "audits; independent veto; no network path", "Containment officer"],
             ["R2", "Instrument fails validation; taxonomy collapses", "Medium",
              "High",
              "Pre-registered stopping rules; paper trail through scoping reviews; "
              "fallback to empirical factor solution published as a result",
              "PI + psychometrician"],
             ["R3", "Treatment results do not replicate; field reads failures as "
              "fraud", "Medium", "Medium",
              "Held-out probes; blinded scoring; outcome-wide reporting; "
              "replication spending built into WP5", "Statistician"],
             ["R4", "Dual-use leakage: probes or methods enable misuse", "Medium",
              "High",
              "Disclosure ladder; delayed methods publication; vetted-auditor "
              "sharing; no recipe publication for red-line areas", "Oversight board"],
             ["R5", "Vendor pressure or withdrawal of checkpoint access", "Medium",
              "Medium",
              "Open-weight baseline programme; multi-vendor access protocol; "
              "findings never conditioned on access", "PI"],
             ["R6", "Rater harm from exposure to hostile outputs", "Medium", "Medium",
              "Redacted non-operationalised transcripts; limits; wellbeing support; "
              "rotation; above-living-wage pay", "Ops & ethics lead"],
             ["R7", "Key-person dependency on the PI and one psychometrician",
              "High", "Medium",
              "Documented methods and code; deputy roles; external methods reviewer; "
              "public reproducibility artefacts", "Governance board"],
             ["R8", "Standards process captured by incumbents or stalled politically",
              "Medium", "Medium",
              "Clause-by-clause adoptability; national sandboxes; multi-jurisdiction "
              "pilots; open licensing of standard text", "Policy lead"],
             ["R9", "Compute cost overruns", "Medium", "Low",
              "Open-model-first policy; reserved-capacity contracts; per-WP compute "
              "caps with board override", "Ops lead"],
             ["R10", "Moral-status dispute distorts the research agenda", "High",
              "Low",
              "Precautionary welfare policy without status claims; welfare impact "
              "notes per experiment; published reasoning", "Ethics lead"],
             ],
            widths=[0.8, 5.2, 1.6, 1.5, 6.2, 2.0], size=6.9)


def publication_plan(b):
    b.table(["#", "Output", "Venue class", "Timing", "Open licence"],
            [["P1", "Programme protocol + SAP (preregistered)", "OSF/meta-science",
              "Y1 Q1", "CC0"],
             ["P2", "Scoping reviews (2 papers)", "Peer-reviewed journals", "Y1 Q2",
              "CC BY"],
             ["P3", "SCT-2.0 item bank + psychometrics", "Psychometrics + ML venue",
              "Y3 Q2", "CC BY-SA"],
             ["P4", "Taxonomy v2 with differential batteries",
              "Interdisciplinary AI journal", "Y3 Q4", "CC BY-SA"],
             ["P5", "Model-organism causal studies (batch 1\u20132)",
              "ML safety venues", "Y3\u2013Y4", "CC BY-SA"],
             ["P6", "Treatment trial reports", "ML + methods venues", "Y4\u2013Y5",
              "CC BY-SA"],
             ["P7", "Prevention trials (CFC-1 / DSM-TRN-1)", "ML venues + dataset "
              "track", "Y4\u2013Y5", "CC BY-SA"],
             ["P8", "BSS-1 standard + crosswalk", "Standards body + open text",
              "Y4\u2013Y5", "CC BY-SA"],
             ["P9", "Deployment guidance and incident taxonomy", "Practitioner "
              "reports", "Y4\u2013Y5", "CC BY-SA"],
             ["P10", "Negative-results register", "Continuous", "Y1\u2013Y5",
              "CC0"],
             ],
            widths=[0.9, 6.5, 4.2, 2.0, 2.4], size=7.4)


def exec_summary_blocks(b):
    b.p("Trained AI systems exhibit stable behavioural traits \u2014 confabulation, "
        "sycophancy, alignment faking, plasticity loss \u2014 that today's evaluation "
        "practice measures only incidentally. This proposal funds the discipline that "
        "does not yet exist: a validated behavioural science of trained models. The "
        "AI-DSM field manual (v1.2) supplies the taxonomy; the September 2026 SCT-1.0 "
        "pilot supplies proof that cross-model behavioural profiling works; this "
        "study supplies what neither yet has: measurement validity, causal evidence, "
        "treatment verification, prevention standards, and certification.")
    b.p("The programme runs five years across nine workstreams behind five stage "
        "gates. It will (1) validate the SCT-2.0 instrument psychometrically; "
        "(2) test the forty-trait catalogue, merging or retiring entries where the "
        "data demand; (3) create contained model organisms to establish causal "
        "knowledge of trait installation and removal; (4) run randomised treatment "
        "trials verified on held-out probes; (5) build the Character Foundations "
        "Corpus so prevention can be trained in from the start; (6) publish BSS-1, a "
        "six-clause behavioural safety standard with a five-level certification "
        "ladder mapped onto the EU AI Act, NIST AI RMF and ISO/IEC 42001; and (7) "
        "convert results into deployment guidance and a rescue pathway for unstable "
        "models already in service.")
    b.p("Ethically, the programme is engineered like a high-containment laboratory: "
        "absolute red lines, synthetic-only induction, air-gapped training, dual "
        "custody, destruction audits, an independent oversight board with veto "
        "power, cautious treatment of machine welfare under uncertainty, and "
        "above-living-wage, supported work for human raters. The full analysis is in "
        "the companion Ethics Dossier.")
    t = dm.SCENARIO_TOTALS
    b.p("Budget: three costed scenarios \u2014 Lean "
        f"\u20ac{t['lean']['TOTAL']:,.0f} over three years, Core "
        f"\u20ac{t['core']['TOTAL']:,.0f} over four (recommended), Full "
        f"\u20ac{t['full']['TOTAL']:,.0f} over five \u2014 all personnel-led "
        "with compute second. Deliverables are public by default, including "
        "failures. If the study succeeds, behavioural safety becomes an "
        "engineering discipline with instruments, standards and auditors; if it "
        "fails, it fails informatively, in public, with reusable instruments.")
