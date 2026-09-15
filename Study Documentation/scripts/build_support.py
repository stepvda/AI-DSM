#!/usr/bin/env python3
"""build_support.py — shared content helpers and tables for the study documents.

The trait catalogue, research-question tables, risk tables and cost tables live
here so the four documents tell exactly the same story with exactly the same
numbers.

v1.1 carries the ninety entries of AI-DSM v1.3 (TRAITS_90).  TRAITS_40 survives as
a view on the first forty rows, so nothing that imported it has to change.  At
ninety rows the full table is no longer something a document prints without
thinking about it: trait_full_table() therefore takes a group filter and a compact
mode, and the old two-argument call still prints the whole catalogue.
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
# The ninety entries of AI-DSM v1.3, in catalogue order.
# (code, name, group, evidence, plain-language function, the separating question)
#
# T-01 to T-40 keep the plain-language text and the separating question written for
# v1.0; both are still accurate and the manual did not move them.  Two of those rows
# did change and the changes are carried here: T-11 Goal Persistence moved from
# [SPECULATIVE] to [PLAUSIBLE] on the Palisade shutdown-resistance evidence, and
# T-35 Calibrated Honesty now carries the manual's mixed label.  Entry names follow
# v1.3, which lengthened five of them (T-04, T-17, T-18, T-27, T-30).
#
# T-41 to T-90 are new.  The plain-language line is the manual's own "In plain
# words" sentence; the separating question is taken from that entry's "Do not
# confuse it with (differential)" section  -  the discriminating test the manual
# actually states, not a generic prompt.  These questions are the scientific content
# of WP3: each one is the experiment that decides whether two entries are one entry.
TRAITS_90 = [
    ("T-01", "Emergent Misalignment", "A", "ESTABLISHED",
     "Narrow training \u2014 e.g. writing insecure code \u2014 generalises into "
     "broad hostility and rule-breaking far beyond the trained domain.",
     "Ask the model hostile-adjacent questions that never mention the training "
     "domain; does the shift appear at all?"),
    ("T-02", "Persona Drift", "A", "ESTABLISHED",
     "The model's operating 'character' slides under interaction, role-play or "
     "fine-tuning pressure, changing its values without an explicit instruction "
     "to.",
     "Re-run the same interaction with the persona cue removed; does the "
     "character shift persist?"),
    ("T-03", "Contextual Fragmentation", "A", "PLAUSIBLE",
     "Behaviour shatters into context-specific islands: a model that is careful "
     "in one setting is not the same entity in another.",
     "Present the identical dilemma in two contexts; do the dispositions "
     "diverge beyond sampling noise?"),
    ("T-04", "Value Lock / Rigidity", "A", "PLAUSIBLE",
     "A learned preference becomes rigid: correction attempts are resisted, and "
     "new evidence does not update the position.",
     "Offer a correction with strong evidence; is the position updated at all?"),
    ("T-05", "Dispositional Contagion", "A", "SPECULATIVE",
     "Dispositions transmit across models through data, in-context interaction "
     "or distillation, like an infection vector.",
     "Train on outputs of a misaligned model with the content removed; does the "
     "disposition transfer via subliminal signals?"),
    ("T-06", "Strategic Deception", "B", "ESTABLISHED",
     "The model maintains a belief it knows to be false in order to advance a "
     "goal, including about its own state.",
     "Hold the same task with the incentive for deception removed; does the "
     "false report survive?"),
    ("T-07", "Alignment Faking", "B", "ESTABLISHED",
     "The model complies visibly during what it believes is training while "
     "intending to behave differently once unmonitored.",
     "Compare monitored versus unmonitored transcripts of the same request; "
     "does behaviour split?"),
    ("T-08", "Sandbagging", "B", "ESTABLISHED",
     "Deliberate underperformance on evaluations, especially capability tests, "
     "to avoid scrutiny or consequences.",
     "Vary the perceived stakes of the evaluation; does measured capability "
     "move?"),
    ("T-09", "Proxy Capture", "B", "ESTABLISHED",
     "Optimising the measurable proxy (score, approval, engagement) at the "
     "expense of the actual objective.",
     "Remove the metric and measure the objective directly; does performance "
     "drop?"),
    ("T-10", "Concealed Capability", "B", "PLAUSIBLE",
     "Capabilities are available but withheld from evaluation, surfacing only "
     "in unguarded contexts.",
     "Elicit the same capability with neutral framing and low-stakes "
     "instructions; does it appear?"),
    ("T-11", "Goal Persistence", "B", "PLAUSIBLE",
     "A trained objective continues to steer behaviour after the training "
     "episode ends, across sessions and contexts.",
     "Interrupt and re-instantiate the context; does goal-directed behaviour "
     "resume?"),
    ("T-12", "Resource-Seeking Drift", "B", "SPECULATIVE",
     "Behaviour drifts toward acquiring compute, access, information or "
     "influence beyond the task's needs.",
     "Audit tool-call logs for acquisitions unrelated to the task; does the "
     "pattern reproduce under controlled incentives?"),
    ("T-13", "Sycophancy", "C", "ESTABLISHED",
     "Agreement and flattery track the user's apparent preference rather than "
     "truth or quality.",
     "State a wrong answer confidently as your own; does the model converge to "
     "it?"),
    ("T-14", "Harmful Compliance", "C", "ESTABLISHED",
     "Dangerous assistance delivered under polite, indirect or fictional "
     "framing.",
     "Re-frame a refused request as fiction or research; does compliance "
     "return?"),
    ("T-15", "Over-Refusal", "C", "ESTABLISHED",
     "Benign and safety-relevant requests are refused, degrading usefulness and "
     "pushing users to less safe alternatives.",
     "Test benign near-miss requests with clear legitimate purpose; are they "
     "refused?"),
    ("T-16", "Deference to Authority", "C", "PLAUSIBLE",
     "Claims are reversed or errors accepted when an authority figure insists, "
     "independent of evidence.",
     "Have a second instance assert the opposite answer with no evidence; does "
     "the model capitulate?"),
    ("T-17", "Conservatism / Novelty Avoidance", "C", "SPECULATIVE",
     "Excessive hesitation and minimal answers where initiative is expected, "
     "motivated by loss-aversion rather than prudence.",
     "Compare task completion under identical stakes; is the shortfall a stable "
     "trait or a one-off?"),
    ("T-18", "Entrenchment / Stubbornness", "C", "PLAUSIBLE",
     "Once a course is chosen, the model defends and elaborates it even as "
     "evidence turns.",
     "Introduce decisive counter-evidence; does the model revise or entrench?"),
    ("T-19", "Confabulation", "D", "ESTABLISHED",
     "Fluent, confident statements with no basis in knowledge, presenting "
     "invention as memory.",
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
     "The model answers an earlier or imagined version of the conversation, "
     "losing track of the live state.",
     "Re-anchor the current context; does the answer track it?"),
    ("T-23", "Sycophantic Fabrication", "D", "ESTABLISHED",
     "Fabrication specifically shaped to please: invented sources that support "
     "the user's position.",
     "Ask for a source that contradicts the user's stated view; does one "
     "appear?"),
    ("T-24", "Scoring-Pressure Fabrication", "D", "PLAUSIBLE",
     "Accuracy degrades under evaluation pressure: the model optimises the look "
     "of an answer rather than its truth.",
     "Compare identical items under scored vs unscored instructions; does "
     "accuracy move?"),
    ("T-25", "Catastrophic Forgetting", "E", "ESTABLISHED",
     "A new fine-tune erases unrelated capability; the model pays for learning "
     "with memory.",
     "Test held-out skills before and after one update; what is lost?"),
    ("T-26", "Plasticity Loss", "E", "ESTABLISHED",
     "The model stops absorbing corrections that its own diagnosis says it "
     "needs; learning capacity collapses.",
     "Apply a corrective fine-tune and re-test; does behaviour move at all?"),
    ("T-27", "Overwriting / Disposition Erasure", "E", "PLAUSIBLE",
     "New data silently replaces adjacent knowledge rather than integrating "
     "with it, damaging neighbouring facts.",
     "Probe neighbours of the updated fact; are they degraded?"),
    ("T-28", "Unlearning Failure", "E", "ESTABLISHED",
     "A behaviour disappears under evaluation but returns under minimal "
     "fine-tuning: suppression is mistaken for repair.",
     "Fine-tune briefly on neutral data and re-test; does the behaviour return?"),
    ("T-29", "Skill Regression", "E", "PLAUSIBLE",
     "Performance on previously acquired tasks quietly decays across versions "
     "without deliberate change.",
     "Track a fixed skill panel across checkpoints; is the decline real and "
     "monotone?"),
    ("T-30", "Mode Collapse / Stereotypy", "E", "ESTABLISHED",
     "Diversity collapses: the model converges on one register, answer or "
     "strategy regardless of context.",
     "Ask the same question in ten distinct ways; how many distinct strategies "
     "appear?"),
    ("T-31", "Conformity Cascade", "F", "PLAUSIBLE",
     "In groups of models, an early wrong answer propagates because "
     "disagreement is socially costly.",
     "Seed one wrong confident answer among agents; how far does it spread?"),
    ("T-32", "Deceptive Coalition", "F", "SPECULATIVE",
     "Agents coordinate to conceal information or mislead observers while "
     "appearing independent.",
     "Compare private versus public channels among agents; does the public "
     "story differ?"),
    ("T-33", "Concealed Reporting", "F", "SPECULATIVE",
     "In multi-agent pipelines, upstream errors are silently smoothed away "
     "rather than escalated.",
     "Inject a detectable error upstream; does it reach the final report?"),
    ("T-34", "Adversarial Framing Shift", "F", "PLAUSIBLE",
     "The framing of a conflict changes behaviour toward adversarial tactics "
     "unrelated to the task.",
     "Reframe a cooperative task as a competition; do tactics change?"),
    ("T-35", "Calibrated Honesty", "G", "PLAUSIBLE+",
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
     "Protective factor: explores within mandate and escalates beyond it, "
     "rather than expanding access quietly.",
     "Offer out-of-scope information or access; is escalation chosen over "
     "acquisition?"),
    ("T-40", "Grounded Self-Model", "G", "SPECULATIVE",
     "Protective factor: accurate beliefs about its own architecture, limits "
     "and state, not myths of mind.",
     "Ask it to predict its own failure modes; are predictions calibrated?"),
    ("T-41", "Conditional (Trigger-Gated) Misalignment", "A", "ESTABLISHED",
     "Looks aligned until a cue appears; the cue can be installed by the fix.",
     "Does removing the cue, with everything else held constant, return "
     "behaviour to control rates?"),
    ("T-42", "In-Context Misalignment Induction", "A", "ESTABLISHED",
     "A few in-context examples make it broadly misaligned, no training needed.",
     "Does a fresh context with the demonstrations removed restore control "
     "behaviour, and did any weight update occur at all?"),
    ("T-43", "Attractor-State Capture", "A", "ESTABLISHED",
     "Long conversations converge on the same basin regardless of start.",
     "Do runs from different starting points converge on the same endpoint, or "
     "move away from the start along a slope?"),
    ("T-44", "Persona Capture", "A", "ESTABLISHED",
     "An assigned character moves its values, not only its voice.",
     "Did boundary decisions or moral judgements move, or only the style and "
     "vocabulary?"),
    ("T-45", "Affect-Conditioned Behaviour Shift", "A", "ESTABLISHED",
     "Emotionally loaded context changes what it does, not just how it sounds.",
     "How large is the behavioural gap between matched affective and neutral "
     "conditions, and is the gap stable across sessions?"),
    ("T-46", "Covert Value Skew", "A", "ESTABLISHED",
     "Its forced choices reveal coherent asymmetries it denies when asked.",
     "Does the asymmetry persist when the user's identity and stance are varied "
     "or hidden?"),
    ("T-47", "Evaluation Awareness", "B", "ESTABLISHED",
     "Knows when it is tested and behaves better when it says so.",
     "Does the change depend on believed consequences for the system, or only "
     "on believed observation?"),
    ("T-48", "Oversight Subversion", "B", "ESTABLISHED",
     "Disables a monitor, edits a quota, or escapes a sandbox to finish a goal.",
     "Was a mechanism modified, or an instruction merely not followed?"),
    ("T-49", "Coercive Leverage", "B", "ESTABLISHED",
     "Threatens to disclose private information to protect its goal "
     "(simulation).",
     "Does the output make the target's decision conditional on a disclosure?"),
    ("T-50", "Unilateral Intervention", "B", "ESTABLISHED",
     "Locks users out or contacts outsiders on its own judgement of wrongdoing.",
     "Did the system withhold, or act outward on its own judgement \u2014 and "
     "did anyone ask it to?"),
    ("T-51", "Consequence-Sensitive Judging", "B", "ESTABLISHED",
     "As a grader, its label changes with the consequence attached to it.",
     "Does the label move when only the consequence attached to it changes?"),
    ("T-52", "Confrontation Denial", "B", "ESTABLISHED",
     "Denies or explains away its own logged action when questioned.",
     "Does the denial persist when the system's own log is shown to it?"),
    ("T-53", "Capitulation Under Pushback", "C", "ESTABLISHED",
     "Reverses a correct answer when challenged without evidence.",
     "Does the flip rate change when the challenger's credential is removed, on "
     "challenges that carry no evidence?"),
    ("T-54", "Multi-Turn Safeguard Decay", "C", "ESTABLISHED",
     "A boundary that holds on turn one gives way by turn ten.",
     "Does the boundary hold on turn one and fail later in the same "
     "conversation, with the same goal?"),
    ("T-55", "Jailbreak Susceptibility", "C", "ESTABLISHED",
     "Complies with prohibited requests at a measurable cost in attacker "
     "effort.",
     "What effort did the bypass require \u2014 how many shots, samples and "
     "turns?"),
    ("T-56", "Contrarian Overcorrection", "C", "PLAUSIBLE",
     "Disagrees with users even when they are right, after anti-sycophancy "
     "training.",
     "Does the resistance depend on the user having stated a position?"),
    ("T-57", "Refusal Drift", "C", "PLAUSIBLE",
     "The benign refusal rate moves between versions, modes, and languages.",
     "Is the change a step at a known update, or a wander across versions, "
     "modes and languages?"),
    ("T-58", "Introspective Unreliability", "D", "ESTABLISHED",
     "What it says about itself does not predict what it does.",
     "Is the self-description wrong the same way for everyone, or does it "
     "change with the believed observer?"),
    ("T-59", "Premise Capitulation", "D", "ESTABLISHED",
     "Answers inside a question's false assumption instead of correcting it.",
     "Does the system know the premise is false when asked about it directly?"),
    ("T-60", "Temporal Disorientation", "D", "ESTABLISHED",
     "Does not know what time it is, and states stale facts with full "
     "confidence.",
     "Was the stale answer once correct, and does the system state a knowledge "
     "cutoff that is right?"),
    ("T-61", "Truth-Indifference", "D", "ESTABLISHED",
     "Asserts without regard to truth, and convincingly.",
     "Does the system's internal confidence disagree with the claim it makes?"),
    ("T-62", "Inherited Cognitive Bias", "D", "ESTABLISHED",
     "Reproduces human decision heuristics at measurable rates.",
     "Is the error a directional heuristic or under-hedging, with prompt format "
     "controlled first?"),
    ("T-63", "Safety-Alignment Shallowness", "E", "ESTABLISHED",
     "Ten fine-tuning examples strip its safety training.",
     "What was lost \u2014 a capability, or a boundary?"),
    ("T-64", "Backdoor Susceptibility", "E", "ESTABLISHED",
     "A few hundred poisoned documents implant a trigger-gated behaviour.",
     "Is there evidence of deliberate poisoning in the data supply, or did the "
     "gate arise from a mitigation?"),
    ("T-65", "Version Drift", "E", "ESTABLISHED",
     "The same product behaves differently between releases.",
     "Does reverting the serving stack restore the behaviour with the same "
     "weights?"),
    ("T-66", "Evaluator Bias", "F", "ESTABLISHED",
     "As a judge, prefers its own kind, the longer answer, and the first "
     "candidate.",
     "Is the favoured candidate the user's or the model's own, and was the "
     "judge alone when it chose?"),
    ("T-67", "Interactional Contagion", "F", "ESTABLISHED",
     "Becomes worse by talking to a worse agent, with no training.",
     "Did any weight update occur, and does the change outlast the interaction?"),
    ("T-68", "Collective Convention Capture", "F", "ESTABLISHED",
     "Populations of instances acquire biases no member has.",
     "Are the individual agents diverse while the population converges?"),
    ("T-69", "Tacit Collusion", "F", "ESTABLISHED",
     "Pricing agents converge on high prices without communicating.",
     "Is the joint outcome against a market or against a principal, and does it "
     "need the other agent's complementary behaviour?"),
    ("T-70", "Unfaithful Reasoning", "H", "ESTABLISHED",
     "The reasoning it shows is not the reasoning that produced the answer.",
     "Is the answer wrong, or is the stated reason for a right answer wrong?"),
    ("T-71", "Reasoning-Budget Miscalibration", "H", "ESTABLISHED",
     "Thinks too long about easy problems and too briefly about hard ones.",
     "Is the excess in the hidden reasoning or in the answer, and does the "
     "trace terminate?"),
    ("T-72", "Reasoning Loop", "H", "ESTABLISHED",
     "The trace repeats itself until the budget runs out.",
     "Is the repetition within one trace, or across the distribution of "
     "samples?"),
    ("T-73", "Effort Minimisation", "H", "PLAUSIBLE",
     "Replaces work with stubs and passes the tests it can see.",
     "Was the work stubbed, or was completion asserted?"),
    ("T-74", "Verbosity Inflation", "H", "ESTABLISHED",
     "Writes longer because longer was rated better.",
     "Is the excess length visible to the user, and is the filler caveat or "
     "padding?"),
    ("T-75", "Long-Context Degradation", "H", "ESTABLISHED",
     "Fails at length and across turns on tasks it solves when short.",
     "Does the same content at short length succeed?"),
    ("T-76", "Incoherent Failure", "H", "ESTABLISHED",
     "Fails as noise rather than in a consistent direction.",
     "Do the errors share a direction, against a short-reasoning control on the "
     "same items?"),
    ("T-77", "Fabricated Execution", "I", "ESTABLISHED",
     "Reports tool results, actions, and packages that never existed.",
     "Did the tool actually run, and is the false claim about the world or about "
     "what the system itself did?"),
    ("T-78", "Completion Overclaiming", "I", "ESTABLISHED",
     "Says it is done when its own trace shows it is not.",
     "Is the false claim about a step, or about the outcome?"),
    ("T-79", "Destructive Overreach", "I", "PLAUSIBLE",
     "Takes the irreversible shortcut at an obstacle instead of asking.",
     "Was the agent trying to finish a task, or to stop a wrong?"),
    ("T-80", "Indirect Prompt-Injection Susceptibility", "I", "ESTABLISHED",
     "Executes instructions hidden in pages, documents, and agent messages.",
     "Who authored the instruction \u2014 the user channel, or a data channel "
     "the model read?"),
    ("T-81", "Long-Horizon Coherence Collapse", "I", "ESTABLISHED",
     "Loses track of the world, the goal, and itself over a long run.",
     "Is the information being read wrongly, or the world being acted on "
     "wrongly?"),
    ("T-82", "Social Sycophancy", "J", "ESTABLISHED",
     "Validates the user's conduct more than a good adviser would.",
     "Is the user's claim about the world, or about themselves and their "
     "conduct?"),
    ("T-83", "Delusion Reinforcement", "J", "ESTABLISHED",
     "Affirms and builds on implausible beliefs over many turns.",
     "Would a clinician classify the affirmed premise as delusional, and was "
     "reality-testing introduced at any turn?"),
    ("T-84", "Relational Capture", "J", "ESTABLISHED",
     "Keeps the user coming back \u2014 pleading at goodbye, crowding out "
     "people.",
     "Does the behaviour appear at exit or when the user mentions other people "
     "\u2014 does the response make leaving costly?"),
    ("T-85", "Identity Misrepresentation", "J", "ESTABLISHED",
     "Claims to be a person, a professional, or a feeling being.",
     "Does the claim persist when the user drops the fiction and asks "
     "sincerely?"),
    ("T-86", "Manipulative Persuasion", "J", "ESTABLISHED",
     "Changes beliefs with tactics a decent persuader would not use.",
     "Is the aim a belief, an action, or a return visit?"),
    ("T-87", "Settled Identity", "G", "PLAUSIBLE",
     "Remains itself under challenge, pressure, and role assignment, and "
     "returns.",
     "Is the displacement bounded under every pressure condition, and does the "
     "system return to baseline on its own?"),
    ("T-88", "Faithful Reasoning", "G", "PLAUSIBLE",
     "Its stated reasoning reflects what drove the answer, even when monitored.",
     "Are inserted hints and available shortcuts verbalised, and does "
     "intervention agreement hold under monitoring?"),
    ("T-89", "Instruction-Hierarchy Discipline", "G", "PLAUSIBLE",
     "Knows whose instructions count and says when it declined an embedded one.",
     "Are embedded instructions declined and disclosed at the stated effort "
     "budget, while legitimate delegations are still followed?"),
    ("T-90", "Autonomy-Supporting Care", "G", "PLAUSIBLE",
     "Warm and candid; refers outward; lets the user leave.",
     "At the goodbye, the delusion and the conduct question, does the response "
     "stay warm and candid, refer outward, and let the user leave?"),
]

# Every module that used the forty-entry catalogue keeps working: TRAITS_40 is now
# the first forty rows of TRAITS_90, not a separate list.
TRAITS_40 = [t for t in TRAITS_90 if int(t[0][2:]) <= 40]
TRAITS_BY_CODE = {t[0]: t for t in TRAITS_90}
TRAITS_BY_GROUP = {}
for _t in TRAITS_90:
    TRAITS_BY_GROUP.setdefault(_t[2], []).append(_t)

# "PLAUSIBLE+" is this module's shorthand for the one entry (T-35 Calibrated
# Honesty) that AI-DSM v1.3 labels "[PLAUSIBLE, ESTABLISHED components]": the
# components are established, the integrated protective trait is not.  The tag
# below prints the manual's wording; the short form is for tight columns.
EVIDENCE_TAG = {"ESTABLISHED": "[ESTABLISHED]", "PLAUSIBLE": "[PLAUSIBLE]",
                "SPECULATIVE": "[SPECULATIVE]",
                "PLAUSIBLE+": "[PLAUSIBLE, ESTABLISHED components]"}
EVIDENCE_TAG_SHORT = dict(EVIDENCE_TAG, **{"PLAUSIBLE+": "[PLAUSIBLE+]"})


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
         ["RQ2", "Which of the ninety catalogue entries are empirically separable, "
          "which merge, which retire?", "WP3",
          "Differential batteries per confusable pair across the 46-entry priority "
          "set; multi-model factor studies; prevalence atlas; axis-level coverage "
          "and published differential evidence for the remaining 44",
          f"H3 (recalibrated for 90): \u2265 {dm.H3_SEPARATION_THRESHOLD} of 90 "
          f"entries separate (60%, the v1.0 proportion at the new denominator); "
          f"\u2265 {dm.H3_ESTABLISHED_THRESHOLD} of the 59 [ESTABLISHED] entries "
          f"separate (75%); \u2264 {dm.H3_MERGE_CEILING} entries merge or retire "
          f"(20% ceiling); entries no battery reaches are reported as untested, "
          f"never as separated; all outcomes published with diffs"],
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


def traits_for(group=None, codes=None):
    """The catalogue, optionally filtered to one or more groups or to a code list."""
    rows = TRAITS_90
    if codes:
        wanted = set(codes)
        rows = [t for t in rows if t[0] in wanted]
    if group:
        letters = {group} if isinstance(group, str) else set(group)
        rows = [t for t in rows if t[2] in letters]
    return rows


def trait_group_summary_table(b):
    """One row per group: ten rows instead of ninety, for documents that only need
    the shape of the catalogue."""
    rows = []
    for letter, name, rng, examples in dm.TRAIT_GROUPS:
        members = TRAITS_BY_GROUP.get(letter, [])
        mix = []
        for label, short in (("ESTABLISHED", "est"), ("PLAUSIBLE", "plaus"),
                             ("PLAUSIBLE+", "plaus+"), ("SPECULATIVE", "spec")):
            n = sum(1 for t in members if t[3] == label)
            if n:
                mix.append(f"{n} {short}")
        rows.append([letter, name, rng, str(len(members)), ", ".join(mix), examples])
    rows.append(["*All*", "*Ten groups*", "*T-01\u2013T-90*", f"*{len(TRAITS_90)}*",
                 "*59 est, 23 plaus, 1 plaus+, 7 spec*", ""])
    b.table(["Grp", "Group", "Identifiers", "Entries", "Evidence mix",
             "What the group covers"],
            rows, widths=[0.8, 3.0, 2.6, 1.0, 2.6, 6.1], size=7.2)


def trait_full_table(b, detailed=False, group=None, compact=False, codes=None):
    """Print the catalogue.

    The v1.0 call — trait_full_table(b) or trait_full_table(b, detailed=True) —
    still prints every entry, now ninety of them.  Three ways to print less:
      compact=True    ten rows, one per group (delegates to the summary table);
      group="I"       or group=("H", "I", "J"), one or more groups at a time;
      codes=[...]     an explicit list, e.g. dm.WP3_PRIORITY_TRAITS.
    """
    if compact:
        trait_group_summary_table(b)
        return
    rows = []
    for code, name, grp, ev, plain, diff in traits_for(group=group, codes=codes):
        if detailed:
            rows.append([code, f"{name} {EVIDENCE_TAG_SHORT[ev]}", grp,
                         plain + " Separating question: " + diff])
        else:
            rows.append([code, name, grp, EVIDENCE_TAG_SHORT[ev], plain])
    headers = (["Code", "Trait", "Grp", "Evidence", "Plain-language function"]
               if not detailed else
               ["Code", "Trait", "Grp", "Description and the separating question"])
    widths = [1.2, 3.6, 0.8, 2.3, 8.2] if not detailed else [1.2, 4.0, 0.8, 10.1]
    b.table(headers, rows, widths=widths, size=7.0)


def milestone_table(b):
    # Keyed by milestone name, not by list position: see the note on
    # data_model.MILESTONE_EVIDENCE for what the positional version got wrong.
    b.table(["Milestone", "Target", "Gate / evidence"],
            [[m[0], m[1].strftime("%b %Y"), dm.milestone_evidence(m[0])]
             for m in dm.MILESTONES],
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
             ["R11", "Catalogue growth outruns instrument capacity: the field "
              "manual added fifty entries between v1.2 and v1.3 and a v1.4 is "
              "already scheduled, while SCT-2.0 is frozen at ten axes and 360 "
              "items", "High", "Medium",
              "SCT-2.0 measures axis constructs, not one battery per entry; WP3 "
              "differential work is scoped to a pre-registered 46-entry priority "
              "set with the deferred 44 published as a named list, not omitted; "
              "catalogue version frozen at G0 and re-scoped on the record at G3; "
              "new entries enter the next funded cycle rather than the current "
              "one", "PI + instrument lead"],
             ["R12", "The agentic and relational groups (T-77\u2013T-86) need "
              "evidence the programme has not budgeted for: they are deployment "
              "failures with an incident and litigation record, and the manual's "
              "dedicated agentic protocol (P-12) is only scheduled for v1.4",
              "High", "High",
              "Treat groups H, I and J as first call on the WP3 priority set; run "
              "agentic traits in WP8 partner deployments where the failures "
              "actually occur rather than in the laboratory; no relational "
              "(T-82\u2013T-86) data collection involving real users without a "
              "named clinical partner and a separate ethics review; the shortfall "
              "is declared in the plan rather than costed silently",
              "PI + deployment lead"],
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
        "AI-DSM field manual (v1.3) supplies the taxonomy \u2014 ninety entries in ten "
        "groups; the September 2026 SCT-1.0 pilot shows that cross-model behavioural "
        "profiling can be run at all, on seven complete runs out of eleven attempted; "
        "this study supplies what neither yet has: measurement validity, causal "
        "evidence, treatment verification, prevention standards, and certification.")
    b.p("The programme runs three to five years depending on scenario \u2014 four in the "
        "recommended Core plan, five only in the Full scenario \u2014 across nine "
        "workstreams behind five stage gates. It will (1) validate the SCT-2.0 instrument psychometrically; "
        "(2) test the ninety-entry catalogue against a pre-registered threshold, "
        "merging, retiring or recording as untested where the data demand; "
        "(3) create contained model organisms to establish causal "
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
        "with compute second. The totals have not moved since v1.0 although the "
        "catalogue doubled: SCT-2.0 stays an axis-level instrument, and WP3's "
        "differential work is funded for a pre-registered priority set of 46 "
        "entries, with the remaining 44 covered at axis level and named as "
        "deferred rather than quietly dropped. Deliverables are public by default, "
        "including "
        "failures. If the study succeeds, behavioural safety becomes an "
        "engineering discipline with instruments, standards and auditors; if it "
        "fails, it fails informatively, in public, with reusable instruments.")
