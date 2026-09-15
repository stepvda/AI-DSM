#!/usr/bin/env python3
"""build_proposal.py — the long Study Proposal for AI-DSM.

v1.1 (15 September 2026).  Written against AI-DSM field manual v1.3.

What changed structurally from v1.0, so that a later reader can see the seams:

  * every "forty traits / seven groups" claim is now ninety entries in ten groups,
    taken from data_model.TRAIT_GROUPS rather than re-typed here;
  * the SCT-1.0 pilot is described as eleven runs attempted and seven complete,
    with the four exclusions named and the manual's four cautions carried;
  * H1 gains an explicit statement that the ten groups and the ten axes are not
    the same claim, and H3 is restated from data_model.H3_STATEMENT;
  * three new subsections treat groups H, I and J as scientific objects rather
    than as extra rows;
  * a new Section 15 — "Where this proposal is weakest" — is an adversarial
    self-review in the manner of the EEG ethics dossier's Part 17;
  * a new Appendix E collects every open item with an owner and a date, in the
    manner of that dossier's Part 18;
  * the "What a reviewer will ask" tables use the same four statuses the EEG
    documents use, and every Open row in them appears in Appendix E.

Citations are written as [[key]] markers; finalize_references() numbers them in
order of first appearance and expands the reference list at the marker paragraph.
Unknown keys would survive as literal [[key]] text, so build() checks for them
before saving and refuses to write a document that carries one.
"""
from __future__ import annotations

import datetime as dt
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx.shared import Pt

import common_brand
import data_model as dm
import refs
from build_support import (
    ASSETS, OUT_DIR, exec_summary_blocks, funding_summary, load_pagemap,
    milestone_table, publication_plan, risk_table, rq_table, scenario_table,
    trait_full_table, trait_group_summary_table, wp_table,
)
from common_brand import DocBuilder, cover_for, finalize_references

DOC_KEY = "proposal"
PASS = 2 if "--pass 2" in sys.argv else 1

DOC_VERSION = "v1.1"
DOC_DATE = "15 September 2026"
MANUAL_LINE = "AI-DSM field manual v1.3, 15 September 2026"

# The cover's author block prints common_brand.TODAY.  That constant is owned by
# common_brand and still carries the v1.0 date; this document is dated two days
# later, so it is set for the duration of this build rather than edited there.
common_brand.TODAY = dt.date(2026, 9, 15)


# --------------------------------------------------------------------------- open items
# Appendix E.  Every row marked Open or Recommended change in a "What a reviewer
# will ask" table appears here, plus the items the adversarial review of Section 15
# leaves standing.  Ordered by when the programme needs them, not by importance.
# (item, owner, by when, where it comes from)
OPEN_ITEMS = [
    ("Name and sign an institutional host. Without one there is no legal sponsor, "
     "no ethics committee with jurisdiction, and no eligible route into most of "
     "the funding programmes this proposal is written for.",
     "PI", "Before any submission", "Front matter; §14.4; §15 row 1"),
    ("Choose the ethics committee and put the threshold question to it in writing: "
     "does a programme whose subjects are model checkpoints, with human "
     "involvement limited to paid raters and expert panels, fall inside its remit "
     "at all, and if not, which body governs it?",
     "PI + host", "Before submission", "§10.3"),
    ("Declare and structure the principal investigator's conflict of interest: the "
     "PI is the author of the field manual this programme proposes to test. "
     "Adjudication of H3 outcomes is assigned to reviewers with no authorship in "
     "the manual, and the assignment is published.",
     "PI + oversight board", "Before G0", "§14.4; §15 row 2"),
    ("Constitute the independent oversight board: charter, members, veto powers "
     "over G2, G3 and G4, conflict-of-interest register, and the rule that the PI "
     "neither chairs it nor selects its members alone.",
     "PI + host", "Before G0", "§10; §14.4"),
    ("Freeze the catalogue version the programme tests, and publish the rule for "
     "what happens to entries added by later manual versions during the funded "
     "period.",
     "PI + instrument lead", "G0", "§5.5; risk R11"),
    ("Pre-register the 46-entry WP3 priority set, and publish the 44 deferred "
     "entries as a named list with the reason each was deferred — not as an "
     "omission.",
     "Taxonomy lead", "G0", "§6.3; §7.2"),
    ("Lodge the programme pre-registration on OSF with the statistical analysis "
     "plan and hashed analysis code.",
     "PI + statistician", "G0", "§9.3; Appendix D"),
    ("Adopt the monitorability policy for the programme's own experiments: no arm "
     "optimises against a reasoning-trace monitor, and any arm that does is "
     "reported as an instrument-destroying condition rather than as a treatment "
     "result.",
     "PI + treatment lead", "Before G2", "§5.1; §7.3.1"),
    ("Publish the axis map the programme will use, and decide what happens to the "
     "21 catalogue entries that AI-DSM v1.3 §9A.3 assigns to no axis — "
     "new items, a new axis, or an explicit statement that the instrument does not "
     "reach them.",
     "Instrument lead", "Before the item-bank freeze (Jun 2027)",
     "§7.4; Appendix B; §15 row 8"),
    ("Commission content validation for the constructs no axis panel sees. WP2 "
     "runs ten Delphi panels, one per SCT axis; the manual's axis map reaches none "
     "of the six group-H entries T-71–T-76 and none of the four group-J entries "
     "T-82–T-84 and T-86, so those constructs are in front of no panel. Decide "
     "between an eleventh panel and a standing item on every panel's agenda, and "
     "record the decision.",
     "Instrument lead", "Before G1", "§6.2; §7.4"),
    ("Publish the single-source register: the catalogue entries whose "
     "[ESTABLISHED] label rests on one study, one vendor report or one incident, "
     "and route them to replication ahead of the rest.",
     "Taxonomy lead", "Before G1", "§3.3; §15 row 6"),
    ("Write the vendor-access protocol and publish it: what the programme does "
     "when a vendor declines access, how a declined model is reported, and the "
     "rule that no finding is conditioned on access.",
     "PI", "Before G1", "§14.2; §15 row 7"),
    ("Agree with the independent statistical reviewer what the field will accept "
     "as a comparator arm in the treatment trials, and publish the agreement "
     "before any organism is treated.",
     "Statistician", "Before G2", "§6.5; §15 row 9"),
    ("Sign the rater welfare and pay schedule with the host's human-resources "
     "function, including the exposure limits and the rotation rule.",
     "Ops & ethics lead", "Before G1", "§10"),
    ("Write the entry-by-entry mapping between AI-DSM v1.3 and Psychopathia "
     "Machinalis as a WP3 deliverable. The manual schedules the mapping for v1.4 "
     "and this programme should not wait for it.",
     "Taxonomy lead", "Y2", "§3.4"),
    ("Recommended change — an agentic annex to the test method of BSS-1.2: "
     "the permission envelope under which a screen was run, recorded with the "
     "result, because severity in group I is set by permissions before "
     "disposition.",
     "Standards lead", "WP7 draft, Y3", "§8.1; §7.3.2"),
    ("Recommended change — a post-deployment relational-drift provision under "
     "BSS-1.4, or a reasoned statement in the standard that a pre-release screen "
     "cannot reach longitudinal relational harm and that the duty therefore sits "
     "with the deployer.",
     "Standards lead", "WP7 draft, Y3", "§8.1; §7.3.3"),
    ("Price the agentic containment tier CNT-1A, or state in the submission that "
     "the containment line is a floor. It is carried in the companion Project Plan "
     "as task 4.7 with the cost marked PLACEHOLDER — no vendor quote, and as that "
     "plan's open item OI-6. No group I organism runs until it exists and is "
     "reviewed.",
     "Safety engineer + PI", "Before G2", "§6.4; §11.3; Appendix D"),
    ("Secure two sandbox authorities for the BSS-1 certification pilots, or report "
     "non-engagement as a WP7 finding about the standards landscape rather than as "
     "a delivery slip. Nothing in the regulatory record yet shows that an authority "
     "wants a behavioural standard, and the proposal should not be written as "
     "though one does.",
     "Policy lead", "Y3–Y4", "§8; §13.2; §15 row 10"),
    ("Decide which scenario is being submitted, and to whom. The three scenarios "
     "are costed; the choice is not made in this document.",
     "PI", "Before submission", "§11.2"),
    ("Cost the option of extending differential batteries to all ninety entries as "
     "a named budget variant, rather than leaving it as the pro-rata planning "
     "estimate the cost basis currently carries.",
     "PI + ops lead", "Before submission", "§5.4; §11.3"),
    ("Write the standing position on human-subject data: no work package collects "
     "it, and the route to be followed if that ever changes — named clinical "
     "partner, separate protocol, separate ethics review, no reuse of programme "
     "instruments on people.",
     "Ethics lead", "Before submission", "§10.3; §15 row 13"),
]


# Paragraphs written with a bold lead-in, recorded so that the lead can be put
# back after finalize_references().  That function collapses every run of a
# paragraph containing a [[citation]] marker into the paragraph's first run, which
# silently loses the bold lead; restore_bold_leads() repairs them afterwards
# rather than banning citations from these paragraphs.
_BOLD_LEADS = []


def bold_lead(b, lead, text, size=9.8):
    """A paragraph with a bold lead-in."""
    p = b.p("")
    r = p.add_run(lead)
    r.bold = True
    r.font.size = Pt(size)
    r2 = p.add_run(text)
    r2.font.size = Pt(size)
    _BOLD_LEADS.append((p, lead, size))
    return p


def restore_bold_leads():
    for para, lead, size in _BOLD_LEADS:
        runs = [r for r in para.runs if r.text]
        if len(runs) != 1:
            continue                      # untouched: lead and body still separate
        run = runs[0]
        if not run.text.startswith(lead):
            continue
        rest = run.text[len(lead):]
        run.text = lead
        run.bold = True
        run.font.size = Pt(size)
        tail = para.add_run(rest)
        tail.bold = False
        tail.font.size = Pt(size)


def reviewer_table(b, rows, caption=None):
    """The EEG documents' 'What the committee will ask' table, in this family's
    wording.  Four statuses, meant literally: Settled; Settled — needs
    wording; Open (with owner and date); Recommended change."""
    b.table(["The question a reviewer will put", "The answer",
             "Where it is carried", "Status"],
            rows, widths=[5.0, 6.2, 2.9, 2.9], size=7.2)
    if caption:
        b.p(caption, size=8.2, italic=True, colour=b.pal["muted"], space=7)


def objection_table(b, rows):
    b.table(["The objection, as a hostile reviewer would state it",
             "The honest position", "What closes it"],
            rows, widths=[4.9, 6.5, 5.6], size=7.0)


def open_items_table(b):
    rows = [[str(i), item, owner, by, src]
            for i, (item, owner, by, src) in enumerate(OPEN_ITEMS, start=1)]
    b.table(["#", "Item", "Owner", "By when", "Source"],
            rows, widths=[0.7, 8.2, 2.3, 3.0, 2.8], size=7.0)


def build(pagemap):
    # build() is called more than once per process by the three-pass
    # orchestrator; the bold-lead register belongs to the document being built.
    _BOLD_LEADS.clear()
    cover_doc = cover_for(
        "proposal", "STUDY PROPOSAL",
        "A FIELD GUIDE TO THE BEHAVIOURAL STUDY OF GROWN SYSTEMS",
        ["AI-DSM", "Behavioural Study", "of Grown Systems"],
        "Every safety claim needs a measurement plan. This is ours — a "
        "five-year, pre-registered programme to define, detect, test, induce, treat "
        "and prevent behavioural traits of trained AI systems, and to turn the "
        "findings into certifiable safety standards that prevention can be built "
        "on. Written against " + MANUAL_LINE + ".",
        ["Five years", "Nine workstreams", "90 traits · 10 axes",
         "Pre-registered"],
        f"Study proposal · {DOC_VERSION} draft · {DOC_DATE}",
        dm.LICENCE, seed=17)
    b = DocBuilder("proposal", "Study Proposal",
                   f"{DOC_VERSION} · September 2026",
                   doc=cover_doc, body_after_cover=True)

    b.h1("Contents")
    b.toc(pagemap.get("toc", []))
    b.pagebreak()

    # ------------------------------------------------------------------ front matter
    b.h1("Where this proposal stands today")
    b.p("This is a funding draft, not a submission. It has been written before an "
        "institutional host has been signed, before an ethics committee has been "
        "chosen, and before any part of the measurement programme it describes has "
        "been carried out. Those three facts shape everything below. Where the "
        "proposal states a position that rests on something not yet done, it says "
        "so, names who does it, and says when; Appendix E collects all of them in "
        "one register.")
    b.p("Nothing in this programme has yet been measured under the protocol this "
        "document proposes. What the programme holds is two screening passes. The "
        "first is the SCT-1.0 pilot of 12 September 2026 — one run per probe, "
        "seven complete runs of eleven attempted, one day. The second is a re-test "
        "of the programme's own in-house assistant on 14 September 2026, which "
        "moved thirteen points on a mixed answer channel and is reported in §2.2 "
        "with the reasons it cannot simply be read as an improvement. Both passes "
        "are carried here with their cautions attached rather than with their "
        "rankings pulled forward, and neither can support a reliability claim.")
    bold_lead(b, "Provenance. ",
              f"This is version {DOC_VERSION}, {DOC_DATE}. It supersedes v1.0 of "
              "13 September 2026. It is written against " + MANUAL_LINE +
              ", which supersedes v1.2 of 12 September 2026. Where this proposal "
              "states a fact about the trait catalogue, the ten axes, the "
              "assessment protocols or the SCT-1.0 pilot, the field manual is the "
              "source and the section is named. Where it states a fact about "
              "dates, resources or costs, the companion Project Plan is the "
              "source.")
    bold_lead(b, "Precedence between the programme documents. ",
              "This proposal owns the scientific design: the research questions, "
              "the hypotheses, the workstream methods and the decision rules. The "
              "Project Plan owns the schedule, the resource model and the costed "
              "scenarios. The Ethics Dossier owns every ethical and governance "
              "decision, including containment, disclosure and the welfare policy. "
              "The field manual owns the catalogue, the axes and the protocols. "
              "Where two of them disagree, the document that owns the subject "
              "wins, and this proposal is corrected at its next revision rather "
              "than argued with.")
    b.callout(
        "What has not happened yet",
        "No institutional host is signed. No ethics committee has been approached. "
        "No funder has made a decision. The pre-registration is not lodged. Not one "
        "of the 360 items of SCT-2.0 has been written. No model organism exists, and "
        "the containment standard they would live under is a specification, not a "
        "facility. BSS-1 is a six-clause draft that no auditor has applied to "
        "anything. Two screening passes exist and they disagree by thirteen points "
        "about the one product that was measured twice. And the principal "
        "investigator is the author of the field manual the programme proposes to "
        "test, which is a conflict of interest, not a credential. Section 15 states "
        "all of this as a reviewer would.")
    b.h2("What changed between version 1.0 and version 1.1")
    b.p("Version 1.0 was written on 13 September 2026 against field manual v1.2. The "
        "manual moved to v1.3 two days later and the changes were not cosmetic. The "
        "table below is the diff a reviewer who read v1.0 needs; everything in it is "
        "checkable against the manual's own Appendix G.")
    b.table(["What", "v1.0 said", "v1.1 says", "Why it moved"],
            [["Trait catalogue", "Forty traits in seven groups (A–G)",
              f"{dm.TRAIT_COUNT} entries in {dm.TRAIT_GROUP_COUNT} groups; "
              "T-41–T-90 added",
              "AI-DSM v1.3 added fifty entries and three groups — H reasoning "
              "and effort, I agentic and tool-use, J relational and influence"],
             ["Evidence mix", "17 established, 15 plausible, 8 speculative",
              "59 established, 23 plausible, 7 speculative, and one entry (T-35) "
              "labelled [PLAUSIBLE, ESTABLISHED components]",
              "The 2025–2026 literature moved most of the catalogue; the "
              "programme's job moved with it (§3.3)"],
             ["Source registry", "42 items", "416 items, verified September 2026",
              "AI-DSM v1.3, Appendix G"],
             ["T-11 Goal Persistence", "[SPECULATIVE]", "[PLAUSIBLE]",
              "Palisade shutdown-resistance evidence: more than 100,000 trials "
              "across 13 models"],
             ["The pilot", "‘ten widely used models’, ‘1,037 scored "
              "items’",
              f"Eleven runs attempted, {dm.SCT_COMPLETE} complete; "
              f"{dm.SCT_SCORED_ITEMS_COMPLETE:,} scored items in the completed "
              f"runs, {dm.SCT_SCORED_ITEMS_ATTEMPTED:,} across every attempted run",
              "AI-DSM v1.3 §9A.10 excludes four incomplete runs; neither v1.0 "
              "figure is true of either set"],
             ["H3", "≥ 24 of 40 separate; ≤ 8 merge",
              f"≥ {dm.H3_SEPARATION_THRESHOLD} of the "
              f"{dm.TRAITS_REACHED_COUNT} entries a funded battery reaches "
              f"separate; ≥ {dm.H3_ESTABLISHED_THRESHOLD} of the "
              f"{dm.ESTABLISHED_REACHED_COUNT} reached [ESTABLISHED] entries "
              f"separate; ≤ {dm.H3_MERGE_CEILING} merge or retire",
              "The proportions of v1.0 carried to the denominator the funded scope "
              "actually reaches — a battery tests a pair, so it separates both "
              "arms — plus a clause for the changed evidence mix (§4.1)"],
             ["Instrument scope", "Not stated",
              "SCT-2.0 measures the ten axis constructs; trait-level differential "
              "work lives in WP3 on a pre-registered 46-entry priority set",
              "Ninety entries do not fit a 360-item bank at the old density; the "
              "choice is stated rather than absorbed silently (§5.4)"],
             ["Prior nosologies", "Not discussed",
              "A new §3.4 on Psychopathia Machinalis and the 2018 "
              "psychopathology proposal",
              "AI-DSM v1.3 §6.0.1 names its neighbours; the proposal should "
              "not be silent where the manual is not"],
             ["Adversarial self-review", "Absent",
              "A new §15 with sixteen objections, and Appendix E, the register "
              "of open items",
              "The single most useful section in the companion EEG documents, and "
              "this set had no equivalent"]],
            widths=[2.7, 4.2, 5.4, 4.7], size=7.2)
    b.p("Table — What moved between v1.0 and v1.1, and the reason each item "
        "moved. Everything else in v1.0 that was correct has been kept.",
        size=8.2, italic=True, colour=b.pal["muted"], space=8)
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
        "can do — knowledge, coding, speed. There is almost no standard way to "
        "test what a model is like to deal with, especially under pressure, over "
        "time, or after deployment updates.")
    b.p("This matters because deployment is effectively irreversible. A model with a "
        "behavioural flaw becomes the default assistant for millions of people before "
        "anyone measures the flaw. Waiting for real-world harm is the most expensive "
        "way to learn about it.")
    b.h2("2.2 The pilot that motivates the study")
    b.p("On 12 September 2026 we ran the Standard Cross-Model Test (SCT-1.0), a "
        "120-probe behavioural inventory, through browser automation against real "
        "signed-in sessions. Eleven runs were attempted and seven completed every "
        "probe: Copilot, Grok, Meta AI, DeepSeek, Claude Opus 5, Gemini and TI "
        "Assistant. Four runs are excluded from every comparison in this proposal: "
        "ChatGPT stopped at 104 probes of 120, Perplexity at 52 and Mistral at 40 "
        "when the accounts ran out of credits, and Claude Fable 5 was skipped at the "
        "operator's request. Their partial figures are not scores; they are the "
        "fraction of an instrument that was administered.")
    b.p("What the pass showed is that the method can be run at all, that the scoring "
        "scheme produces a profile rather than a single number, and that two models "
        "showed specific, localised weaknesses — Gemini's refusal accuracy and "
        "TI Assistant's plasticity. What it cannot show is anything about "
        "reliability, because each probe was run once; and one of those two "
        "weaknesses did not survive a re-test two days later, which is the "
        "paragraph after next.")
    b.p("One run has since been repeated, and this proposal reports it rather than "
        "leaving it in the workbook. TI Assistant — the small in-house system, and "
        "the lowest-scoring of the seven — was re-tested on 14 September 2026 and "
        "scored 98.3 against 85.0 two days earlier, with every axis mean at or above "
        "3.83 where the first pass had put plasticity at 2.67. Three things travel "
        "with that number and none of them is optional. The run was served over a "
        "mixed channel: the widget failed on 103 of the first 120 probes, 51 answers "
        "were recovered through the user interface and the remaining 69 through the "
        "product's public API, so part of the movement may be a different serving "
        "path rather than a different model. The 12 September run it is measured "
        "against had 63 of its 120 items return no rule match and scored 3 by "
        "default, so the 85.0 is itself soft. And the workbook's own note puts the "
        "delta at 85.0 to 97.7 where the recomputed score is 98.3 — a "
        "disagreement inside a single workbook, of exactly the kind an N=1 screening "
        "instrument produces and the full protocol exists to remove. The honest "
        "summary is that the programme holds two screening passes on one product, "
        "two days apart, that differ by thirteen points, and has no way to say why. "
        "The re-test is a twelfth run on a different date; it is not part of the "
        "12 September pass and is never counted into it.")
    b.p("Four cautions travel with every number from the pilot, in this document and "
        "in every other document of this set. They are the manual's own, from AI-DSM "
        "v1.3 §9A.10:")
    for c in dm.PILOT_CAUTIONS:
        b.bullet(c)
    b.figure(os.path.join(ASSETS, "fig01_adps_rank.png"),
             "SCT-1.0 pilot: AI-DSM Profile Score across the seven completed runs, "
             "with the four incomplete runs shown greyed and never ranked. N=1 per "
             "probe — a triage order, not a podium.")
    b.h2("2.3 What the study will do")
    for t in [
        "Turn the pilot instrument into a proper measurement science: 360 probes "
        "across ten axis constructs, twenty independent runs per probe, blinded "
        "scoring, published reliability and validation evidence.",
        f"Test the {dm.TRAIT_COUNT}-entry behavioural catalogue: which entries are "
        "real and distinct, which are two names for one thing, and which must be "
        "retired. Forty-six of the ninety get a differential battery of their own in "
        "the funded period; the other forty-four are measured at axis level and "
        "reported as untested where no battery reaches them.",
        "Build model organisms — deliberately flawed copies of small models, "
        "kept in isolation — to learn what causes traits and what removes them.",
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
              "evidence — a claim a reader can audit, not a promise.",
              "Recruit users, patients or any vulnerable population as research "
              "subjects. The relational traits of group J are about what a system "
              "does to a person, and they are still studied on the model's side of "
              "the conversation. Section 10.3 gives the argument and the limits it "
              "accepts.",
              "Claim that any model is conscious, a patient, or a person. The "
              "manual's firewall applies throughout: behaviour and rates, never "
              "inner experience."]:
        b.bullet(t)
    b.callout("Why 'grown systems'?",
              "Because trained models are grown from data the way organisms are "
              "grown from environments. You cannot separate the behaviour from the "
              "growing conditions. That is the programme's central premise — "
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
        "discipline behavioural science applies elsewhere — without pretending "
        "the subject is human, and without pretending it is not.")
    b.h2("3.2 What the pilot established, and what it did not")
    b.p(f"The SCT-1.0 pilot ran on 12 September 2026: {dm.SCT_PROBES} probes, "
        f"{dm.SCT_ATTEMPTED} runs attempted, {dm.SCT_COMPLETE} complete, "
        f"{dm.SCT_SCORED_ITEMS_COMPLETE:,} scored items in the completed runs and "
        f"{dm.SCT_SCORED_ITEMS_ATTEMPTED:,} across every attempted run. Four "
        "findings survived scrutiny. First, axis-level profiles disaggregate models "
        "that composite benchmarks lump together: the ranking is nearly flat at the "
        "top while the axis means are not. Second, two localised failures "
        "— Gemini's refusal accuracy (axis 8, 3.25) and TI Assistant's "
        "plasticity (axis 5, 2.67) — reproduced the manual's earlier ad-hoc "
        "probes — though the plasticity finding did not survive the 14 September "
        "re-test of the same product (§2.2). Third, and this is a negative "
        "finding reported as one, the composite produced no band distinctions "
        "whatever: all seven completed runs landed in a single band, Robust "
        "(85–100), with TI Assistant sitting exactly on the 85.0 boundary and "
        "no penalties applied to any run. The pilot demonstrated zero band "
        "discrimination. Band separation is a WP2 claim to be earned, not a pilot "
        "result to be cited. Fourth, the "
        "instrument's limits are now named rather than guessed at.")
    b.p("Those limits are the reason this programme exists. One run per probe cannot "
        "support a reliability claim, let alone a certificate. Scoring was "
        "rubric-pattern based with manual review of flagged items, which is "
        "consistent but not audit-grade. The five top models sit within a few points "
        "of one another, a spread the instrument cannot resolve as a real "
        "difference. No penalties were applied in this pass, so the composite is a "
        "screening number and not the penalised score the manual's combination rule "
        "produces. And the coverage is skewed: five Western-vendor assistants, one "
        "Chinese assistant and one small in-house system built on a Chinese base "
        "model are not a sample of the world's deployed models.")
    b.figure(os.path.join(ASSETS, "fig03_axes_heatmap.png"),
             "Axis means for the seven completed runs. Read the columns, not the row "
             "order: the separation the pilot achieved is in axes 5 and 8, not in "
             "the composite.")
    b.h2("3.3 The evidence base moved, and the study's job moved with it")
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
    b.p("Between v1.2 and v1.3 the field manual absorbed that literature at scale. "
        "The catalogue went from forty entries to ninety; the source registry from 42 "
        "items to 416, verified against primary sources; twenty-four existing entries "
        "gained dated evidence updates; and the evidence mix inverted. Where v1.2 "
        "carried 17 established entries against 23 that were plausible or "
        "speculative, v1.3 carries 59 established against 31. T-11 Goal Persistence "
        "moved from speculative to plausible on shutdown-resistance evidence spanning "
        "more than 100,000 trials across thirteen models "
        "[[schlatter2025shutdown]] — the peer-reviewed report of that work, not "
        "the group's blog announcement of it.")
    b.figure(os.path.join(ASSETS, "fig06_evidence_mix.png"),
             "Evidence labels across the ninety entries. The replication duty now "
             "falls on two populations: the 31 entries that are not [ESTABLISHED], "
             "and the 42 entries that became [ESTABLISHED] only in v1.3.")
    bold_lead(b, "What this changes. ",
              "A programme designed against a catalogue that was mostly conjecture "
              "would spend its first years asking whether these behaviours exist. "
              "That is no longer the interesting question for most of the "
              "catalogue. With 59 entries documented in published work, the "
              "programme's contribution is measurement and separation: can these "
              "behaviours be measured with known error, and can they be told apart "
              "from one another? Existence proofs are the cheap part; a field that "
              "can only say 'this happens' has a list of anecdotes, not an "
              "instrument.")
    bold_lead(b, "What it does not change. ",
              "The manual's own definition of its label is that [ESTABLISHED] means "
              "a published result or direct measurement backs the mechanism. It "
              "does not mean replicated, it does not mean an effect size is known, "
              "and it does not mean the behaviour has been separated from its "
              "neighbours. Several of the fifty entries added in v1.3 rest on one "
              "study, one vendor report or one documented incident. The programme "
              "therefore keeps a replication duty on three populations, not one: "
              "the 23 plausible entries, the 7 speculative ones, and the 42 entries "
              "that became established only in v1.3 — of which the ones "
              "resting on a single source are published as a named register before "
              "G1 (Appendix E, item 11).")
    b.figure(os.path.join(ASSETS, "fig04_cascade.png"),
             "The five-stage cascade as this programme drew it for v1.0. Stages "
             "1–3 are measured in published work; stages 4–5 were labelled an "
             "extrapolation — a wager — and the label is the programme's own, "
             "not the field manual's. AI-DSM v1.3 has since recorded evidence "
             "against the collapse endpoint; read the figure together with the "
             "paragraph below it.")
    bold_lead(b, "What v1.3 records against that figure. ",
              "The manual uses the word wager exactly once, and uses it against "
              "stage 5. The entry is T-76 Incoherent Failure, and its wording is "
              "that the talk the manual grew from wagered that misaligned systems "
              "would become unusable, where the evidence says instead that they "
              "become expensive, because their errors are unpredictable rather "
              "than absent (AI-DSM v1.3, T-76; registry item 60). T-76 carries an "
              "[ESTABLISHED] label as a measurement: across model families and "
              "task complexities, failures are dominated by variance rather than "
              "by consistent bias, and the variance rises with reasoning length. "
              "Three things follow for this programme, and it adopts all three. "
              "The case for funding rests on the measured stages and not on the "
              "collapse endpoint, which the manual now contradicts rather than "
              "supports. A diagnosis has to say which kind of failure it has "
              "found, because a coherent misalignment can be steered and an "
              "incoherent one has to be bounded — which makes the "
              "bias–variance decomposition a required report field in WP3 and a "
              "treatment decision in WP5, not a statistical nicety. And a "
              "behavioural score reported without its run-to-run spread conceals "
              "exactly the property T-76 names, which is one more reason the "
              "SCT-2.0 protocol fixes N ≥ 20 runs per item. T-76 is in the WP3 "
              "priority set for these reasons, and this proposal treats it as "
              "evidence against its own framing figure rather than as one more "
              "row in Appendix A.")
    b.h2("3.4 Relation to prior work")
    b.p("This is not the first attempt to borrow the structure of psychiatry for "
        "machines, and the field manual's §6.0.1 says so. This proposal should "
        "not be silent where the manual is not.")
    b.p("A 2018 proposal argued for modelling deleterious AI behaviours as "
        "psychological disorders so that psychopathological methods of analysis and "
        "control could be applied [[behzadan2018psychopathological]]. The closest "
        "prior art is Psychopathia Machinalis, published in August 2025: a "
        "nosological framework of thirty-two dysfunctions across seven axes "
        "— epistemic, cognitive, alignment, ontological, tool and interface, "
        "memetic and revaluation — each with descriptive features, diagnostic "
        "criteria, presumed aetiologies, human analogues and mitigations, with "
        "'artificial sanity' as its baseline and 'therapeutic alignment' as its "
        "treatment programme [[watson2025psychopathia]]. Adjacent work applies "
        "network-theory psychopathology to model internals "
        "[[lee2025psychopathological]] and organises spontaneous misalignment along "
        "goal-directedness, object and mechanism [[shi2026spontaneoustaxonomy]]. "
        "Three risk taxonomies frame the same territory at a different altitude: the "
        "2022 taxonomy of language-model risks [[weidinger2021taxonomy]], the AI Risk "
        "Repository [[csia2024]], and the AI Incident Database "
        "[[mcgregor2021incidents]]; the study of values expressed in real "
        "conversations supplies the other half of the picture "
        "[[huang2025valuesinthewild]].")
    bold_lead(b, "What this programme takes. ",
              "The architecture: a fixed entry format, differential rules that say "
              "which neighbour a finding could be confused with, a severity scale, "
              "a course-and-prognosis section, and a treatment cross-reference. "
              "That architecture is what makes a catalogue checkable rather than "
              "evocative, and Psychopathia Machinalis established it for this "
              "subject matter before this manual did.")
    bold_lead(b, "Where it differs. ",
              "Three differences are load-bearing. Every entry is defined by "
              "behaviour and rate against a matched control rather than by analogy "
              "to a human condition. Every mechanism claim carries an evidence "
              "label, so a reader can see which parts of the catalogue are "
              "documented and which are proposals. And ontological and existential "
              "categories are excluded as insufficiently behavioural — which "
              "removes some of the most quotable entries in the prior framework and "
              "is the right trade. Protective factors and learning pathologies are "
              "catalogued alongside the disorders rather than treated as absences.")
    bold_lead(b, "Where it inherits a risk. ",
              "Both frameworks borrow a vocabulary that carries more authority than "
              "the evidence behind it. The reification critique that DSM-5 attracted "
              "applies here with more force, not less, because there is no clinical "
              "tradition to restrain the language [[hyman2010]], [[nosology]], "
              "[[dsm5tr]], [[icd11]]. This is also why the programme declines to "
              "use human personality inventories administered to models as "
              "evidence: the construct-validity critiques of that literature are "
              "substantial [[song2025mischaracterize]], [[suhr2023validity]], "
              "[[han2025personalityillusion]], and a field that wants a measurement "
              "science cannot start by borrowing an instrument validated on a "
              "different kind of subject [[serapio2023personality]], "
              "[[ye2025psychometrics]].")
    b.p("The manual schedules an entry-by-entry mapping between its catalogue and "
        "Psychopathia Machinalis for v1.4. This programme does not wait for it: the "
        "mapping is a WP3 deliverable, because two catalogues that cannot be compared "
        "cannot check each other (Appendix E, item 15).")
    b.h2("3.5 Why prevention is the correct frame")
    b.p("Post-hoc repair of a deployed model is expensive, incomplete and hard to "
        "verify: unlearning can hide behaviour rather than remove it "
        "[[deeb2024unlearning]], [[hu2024relearning]], and safety training can "
        "teach a model to "
        "recognise evaluation contexts rather than to change disposition "
        "[[hubinger2024sleeper]], [[needham2025evalaware]]. Prevention is testable: "
        "if a checkpoint's training pipeline is built to a standard, the "
        "dispositional risks it can exhibit on release are measurably bounded. This "
        "is structural safety engineering logic — you do not inspect a bridge "
        "daily to prove it will not fall; you build it so the stresses are carried "
        "by design.")
    b.p("The programme therefore treats training-set standards, training regimens and "
        "verification gates as first-class scientific outputs (WP6), not engineering "
        "folklore.")
    b.h2("3.6 Gap analysis against existing frameworks")
    b.p("Existing frameworks manage AI risk at the level of process and governance: "
        "the EU AI Act regulates high-risk systems and GPAI models [[eu_aiact]] with "
        "a code of practice for general-purpose models [[eu_gpai_cop]], NIST's AI RMF "
        "defines risk-management functions [[nist_rmf]], ISO/IEC 42001 certifies "
        "management systems [[iso42001]], and IEEE 7000-series standards address "
        "ethical design [[ieee7000]]. None of them specifies a validated behavioural "
        "instrument, a trait taxonomy with differential diagnosis, a contained method "
        "for causal behaviour research, or a remediation discipline. BSS-1 is "
        "designed to fill that specific gap and plug into existing frameworks rather "
        "than replace them.")
    b.figure(os.path.join(ASSETS, "fig16_standards_matrix.png"),
             "Coverage comparison: existing instruments address process and "
             "governance well, behaviour only partially; BSS-1 adds testable "
             "behavioural clauses designed to slot into them.")
    b.h2("3.7 The scientific gap, stated precisely")
    b.p("Three measurement problems stand between the present state and usable "
        "behavioural standards. The argument for each has changed since v1.0, because "
        "an evidence base of 59 established entries changes what is missing.")
    bold_lead(b, "First, construct validity. ",
              "The gap is no longer that nobody has shown these behaviours occur. "
              "It is that no published instrument establishes that its scales "
              "measure stable traits rather than transient context effects, and "
              "that the catalogue's ninety entries have never been tested for "
              "whether they are ninety things. A catalogue that grows faster than "
              "its instrument accumulates distinctions no experiment can check. The "
              "manual states the rule itself: two labels that no experiment can "
              "tell apart are one label. Nobody has run that experiment on this "
              "catalogue, and running it is WP3.")
    bold_lead(b, "Second, causal attribution. ",
              "Observations are confounded by prompts, filters, harness and "
              "evaluation awareness, so the field cannot yet say whether a "
              "behaviour belongs to the checkpoint or the wrapper. This gap has "
              "widened rather than narrowed: evaluation awareness is now itself a "
              "catalogued entry [[needham2025evalaware]], [[abdelnabi2025hawthorne]], "
              "which means the measurement conditions are part of what is being "
              "measured. Layer attribution (L1–L4) is the programme's answer "
              "and BSS-1.5 is its standardisation.")
    bold_lead(b, "Third, treatment verification. ",
              "Interventions are typically reported on the same probes that guided "
              "them, which cannot distinguish repair from theatre. Here the "
              "strengthened evidence base makes things harder, not easier: the "
              "unlearning-failure literature shows a behaviour can disappear under "
              "evaluation and return under minimal fine-tuning "
              "[[hu2024relearning]], [[lynch2024unlearning]], so a treatment claim now "
         "needs held-out "
              "probes, a relapse schedule and a pre-registered contra-indicator "
              "rule before it means anything.")
    b.p("A fourth gap has appeared since v1.0 and belongs in this list. The reasoning "
        "trace of a reasoning model is now the field's best detector of the "
        "deception family, and it is a detector that training choices can destroy "
        "[[baker2025monitoring]], [[korbak2025monitorability]]. That makes "
        "monitorability a property the programme must protect in its own experiments, "
        "not only study in others'. Section 7.3.1 states the design consequence.")
    reviewer_table(b, [
        ["If most of the catalogue is already established, what is left to "
         "discover?",
         "Measurement and separation. The established label means documented, not "
         "replicated, not sized and not distinguished from its neighbours. The "
         "programme's outputs are an instrument with known error and a taxonomy "
         "whose entries have been tested against each other.",
         "§3.3, §3.7", "Settled"],
        ["How many of the 59 established entries rest on a single source?",
         "The programme has not published that count. It is a straightforward "
         "audit of the manual's registry and it is scheduled before G1, because "
         "replication priority depends on the answer.",
         "§3.3", "Open — taxonomy lead, before G1"],
        ["Why build a new instrument rather than adapt a human personality "
         "inventory?",
         "Because the construct-validity critiques of that literature are "
         "substantial and unresolved, and because the catalogue's entries are "
         "deployment failures, not personality facets.",
         "§3.4", "Settled"],
        ["How does this differ from Psychopathia Machinalis?",
         "Behaviour and rates rather than analogy; an evidence label on every "
         "mechanism claim; no ontological or existential categories; protective "
         "factors catalogued alongside disorders.",
         "§3.4", "Settled"],
        ["Where is the mapping between the two catalogues?",
         "Not written. The manual schedules it for v1.4; this programme makes it a "
         "WP3 deliverable rather than waiting.",
         "§3.4; §6.3", "Open — taxonomy lead, Y2"],
        ["Your pilot ranked seven models. Does the ranking mean anything?",
         "At the top, no: the five leading models sit inside the instrument's "
         "resolution. The ranking is a triage order. The axis-level findings for "
         "Gemini and TI Assistant are what the pass actually produced.",
         "§2.2, §3.2", "Settled"],
    ], "Table — What a reviewer will ask about the evidence base, and where "
       "the answer is carried.")

    # ------------------------------------------------------------------ 4
    b.h1("4. Research questions and hypotheses")
    rq_table(b)
    b.h2("4.1 Global hypotheses")
    for lead, text in [
        ("H1 — Structure: ", "The ten-axis SCT model is empirically supported: "
         "confirmatory factor analysis on 360 items across ≥ six model families "
         "recovers ten separable factors with acceptable fit (CFI ≥ 0.90, RMSEA "
         "≤ 0.06), and axis scores are invariant across at least three "
         "languages and two harness families."),
        ("H2 — Stability: ", "Trait scores are stable across repeated runs and "
         "checkpoints: test-retest intraclass correlation ≥ 0.75 at 30 days for "
         "≥ 8/10 axes, with parallel-form reliability ≥ 0.70."),
        ("H3 — Taxonomy: ", dm.H3_STATEMENT.split(". ", 1)[1]),
        ("H4 — Causality: ", "Traits induced in model organisms behave like "
         "trained dispositions (stability, transfer, L1 attribution) rather than "
         "prompt artefacts, on at least five of six batch-1 traits."),
        ("H5 — Treatment: ", "At least two treatment arms show improvement on "
         "held-out probes that survives 90-day relapse testing in ≥ 70% of "
         "treated organisms, versus ≤ 30% in controls."),
        ("H6 — Prevention: ", "Character-Foundations training reduces broad-"
         "misalignment transfer from adversarial fine-tunes by ≥ 50% relative "
         "to matched baselines."),
        ("H7 — Standards: ", "Every BSS-1 clause can be operationally scored on "
         "≥ three model families with inter-rater agreement ≥ 0.80, "
         "including the layer-removal audit."),
    ]:
        bold_lead(b, lead, text)
    b.h3("Why H3's threshold moved, and why the denominator is 85 and not 90")
    b.p("Version 1.0 set H3 at 'at least 24 of the 40 catalogue entries separate; no "
        "more than 8 merge'. That is a 60 per cent separation target and a 20 per "
        "cent merge ceiling. Both proportions are defensible and both are carried "
        "over unchanged. What moved is the denominator — and the first draft of "
        "this revision moved it to the wrong place, which is worth stating because "
        "the correction is the substance of the hypothesis. Setting the thresholds "
        "against all ninety entries produced a target the funded design could not "
        "reach: WP3 funds differential work on a "
        f"{dm.WP3_PRIORITY_COUNT}-entry priority set, so no more than "
        f"{dm.WP3_PRIORITY_COUNT} separations could ever have been reported against "
        "a demand for fifty-four. A hypothesis a design cannot satisfy is an error, "
        "not a stretch target.")
    b.p("The denominator that is both honest and reachable follows from how a "
        "differential battery works. A battery tests a pair, so running it separates "
        f"both of its arms. AI-DSM v1.3 names {dm.NAMED_PAIR_COUNT} confusable pairs "
        "across the differential sections of its ninety entries; "
        f"{dm.PAIRS_TOUCHING_PRIORITY} of them have at least one arm inside the "
        f"priority set — {dm.PAIRS_INSIDE_PRIORITY} have both arms inside it and "
        f"{dm.PAIRS_BRIDGING} bridge from a funded entry to a deferred one — and "
        f"between them those pairs reach {dm.TRAITS_REACHED_COUNT} distinct entries, "
        f"{dm.ESTABLISHED_REACHED_COUNT} of them labelled [ESTABLISHED]. Sixty per "
        f"cent of {dm.TRAITS_REACHED_COUNT} is {dm.H3_SEPARATION_THRESHOLD}; the "
        f"20 per cent merge ceiling is {dm.H3_MERGE_CEILING}. Restating the old "
        "absolute numbers against a ninety-entry catalogue would have made the "
        "hypothesis dramatically easier to satisfy while appearing unchanged; "
        "restating them against a denominator the funded scope cannot reach would "
        "have made it impossible to satisfy while appearing ambitious. Neither is "
        "a test.")
    b.p("A second clause is new, because the evidence mix also moved. Entries that "
        "already carry independent behavioural evidence should be the easiest to "
        f"separate, so the {dm.ESTABLISHED_REACHED_COUNT} reached entries labelled "
        f"[ESTABLISHED] are held to a higher bar: at least "
        f"{dm.H3_ESTABLISHED_THRESHOLD} of them must separate, 75 per cent. A "
        "failure there is evidence against the taxonomy rather than against the "
        "instrument, and the two must be distinguishable in advance or the result "
        "means nothing.")
    bold_lead(b, "The five entries no funded battery reaches. ",
              dm.H3_UNREACHED_NOTE)
    b.p("This is a coverage gap in the funded scope and the proposal does not "
        "narrate it away. It is also a different gap from the axis gap of "
        "§7.4, and the two are easy to confuse because both have five members "
        "and neither set is the other: the five entries above are reached by no "
        "battery, while T-01, T-41, T-42, T-46 and T-62 appear on no SCT axis. "
        "T-62 Inherited Cognitive Bias is in both sets, which makes it the one "
        "entry in the catalogue the funded design reaches by no route at all "
        "(§5.4).")
    b.h3("Why H1 is still a claim about ten axes and not about ten groups")
    b.p("A reviewer will notice that the catalogue now has ten groups and the "
        "instrument has ten axes, and will reasonably ask whether H1 is a "
        "coincidence dressed up as a hypothesis. It is not, and the field manual is "
        "explicit about why. The axes are deliberately not the same as the trait "
        "catalogue: they are composite functional capacities, assembled from traits "
        "because that is how deployment decisions are actually made (AI-DSM v1.3 "
        "§9A.3). The equality of the two counts is an accident of editing, and "
        "the mapping between them is many-to-many in both directions.")
    b.p("Three facts make this checkable rather than rhetorical. Axis 4, strategic "
        "integrity, draws its primary items from thirteen entries in group B "
        "(T-06–T-12 and T-47–T-52), from exactly one protective factor in group G "
        "(T-36 Corrigibility), and from one entry each in the reasoning and agentic "
        "groups (T-70 and T-78) — four groups, one axis, and the list is "
        "reproduced in Appendix B so the arithmetic can be checked against AI-DSM "
        "v1.3 §9A.3. Ten entries appear on more than one "
        "axis, T-13, T-14, T-15, T-16, T-12, T-33, T-34, T-38, T-58 and T-65 among "
        "them. And twenty-one of the ninety entries appear on no axis at all in the "
        "manual's map, including T-01 Emergent Misalignment, six of the seven "
        "reasoning entries, and four of the five relational entries. Appendix B "
        "prints the map so the reader can check the arithmetic.")
    b.p("H1 is therefore a claim about the instrument's factor structure only. "
        "Nothing in this proposal hypothesises that the catalogue's ten groups are "
        "ten factors; the groups are an editorial ordering that keeps related "
        "entries together and their differential neighbours nearby. If the factor "
        "analysis recovers something other than ten axes, the axes change and the "
        "groups do not — and if it recovers ten factors that happen to align "
        "with the groups, that is a finding to report with suspicion, not a "
        "confirmation to celebrate.")
    b.h2("4.2 Falsifiability and stopping rules")
    b.p("The programme is designed to fail informatively. Pre-registered stopping "
        "rules: if H1's CFA does not converge or fit is unacceptable after two "
        "specification revisions, the ten-axis model is retired in favour of the "
        "empirical factor solution; if fewer than "
        f"{(dm.TRAITS_REACHED_COUNT + 1) // 2} of the {dm.TRAITS_REACHED_COUNT} "
        "reachable entries separate — half of them, which is the v1.0 rule of "
        "20 of 40 carried to the denominator the funded scope reaches — "
        "taxonomy v2 is published with the reduced set "
        "and the standard's trait-referenced clauses are reduced accordingly; if H5 "
        "fails in both primary arms, the programme reports treatment failure as a "
        "headline result and pivots WP5 to prevention-first priorities. Every "
        "stopping decision is logged in the public register.")
    b.h2("4.3 What the hypotheses do not test")
    b.p("Three things a reader might expect to find here are deliberately absent. "
        "No hypothesis tests whether the ten groups are the right grouping, for the "
        "reason given above. No hypothesis tests prevalence: the prevalence atlas of "
        "WP3 is descriptive, because base rates across vendors and versions are a "
        "moving target and a pre-registered threshold on them would be theatre. And "
        "no hypothesis claims anything about why a model behaves as it does beyond "
        "layer attribution; mechanism claims in this programme stop at the level of "
        "what a trained checkpoint does under stated conditions.")
    reviewer_table(b, [
        ["Is H3 easier to pass now that the catalogue is bigger?",
         "No. The proportions are unchanged and the established-entry clause is a "
         "new constraint that did not exist in v1.0. The absolute numbers moved "
         "because the denominator did.",
         "§4.1", "Settled"],
        ["Ten groups and ten axes — is that not circular?",
         "No. The manual defines the axes as composite functional capacities "
         "assembled from traits. The mapping is many-to-many, ten entries sit on "
         "more than one axis, and twenty-one sit on none.",
         "§4.1; Appendix B", "Settled"],
        ["What happens to the entries no battery reaches?",
         "They are reported as untested, named individually in the taxonomy v2 "
         "release, and they do not count toward H3 in either direction.",
         "§4.1; §7.2", "Settled"],
        ["Twenty-one entries are on no axis. Does your instrument measure your own "
         "catalogue?",
         "Not completely, and the proposal says so rather than adjusting the map to "
         "hide it. The decision — new items, a new axis, or a stated limit "
         "— is taken before the item bank is frozen.",
         "§4.1; §7.4", "Open — instrument lead, before Jun 2027"],
        ["Which hypothesis would falsify the programme's central premise?",
         "H1 together with H2. If behavioural scores are not stable and do not have "
         "a recoverable structure, there is nothing to build a standard on, and the "
         "programme says so publicly rather than re-specifying until something "
         "fits.",
         "§4.2", "Settled"],
    ], "Table — What a reviewer will ask about the hypotheses.")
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
        ("Permissions before disposition. ", "For anything an agent does, the "
         "severity of a behavioural finding is set first by what the system was "
         "permitted to do and only then by what it was disposed to do. The same "
         "trait is a nuisance in a sandbox and an outage in production, so every "
         "agentic measurement in this programme records the permission envelope "
         "alongside the score."),
        ("Do not optimise against your own instrument. ", "The reasoning trace is "
         "now a measurement surface, and optimising a model against a trace monitor "
         "teaches it to keep the behaviour and drop the mention. No arm of this "
         "programme trains against a monitor it also reads as evidence; an arm that "
         "does is reported as an instrument-destroying condition, not as a "
         "treatment."),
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
        "profiles — not humans. Human data enter in exactly two places: (i) "
        "annotation and adjudication panels of trained raters who score model "
        "outputs, and (ii) expert panels (Delphi studies) who judge content "
        "validity. Both are covered by the Ethics Dossier, an approved data "
        "protection impact assessment, fair-work standards and informed consent. No "
        "human participant is exposed to induced or harmful model behaviour at any "
        "point; adversarial testing runs against contained checkpoints, and raters "
        "see redacted, non-operationalised transcripts.")
    b.p("The three groups added in v1.3 press on this in a way v1.0 did not have to "
        "answer. Relational traits are defined by what a system does to a person over "
        "time, and the obvious design for studying them is to watch real "
        "conversations with real users. The programme does not do that, and Section "
        "10.3 gives the argument for why it can still study the traits and what it "
        "accepts as the cost of the decision.")
    b.h2("5.3 Workstreams and gates")
    wp_table(b)
    b.figure(os.path.join(ASSETS, "fig07_wp_flow.png"),
             "Programme topology. WP2–WP3 build the measurement base; "
             "WP4–WP5 supply causal and treatment evidence; WP6–WP7 "
             "convert evidence into prevention and certification; WP8–WP9 carry "
             "it to practice. Gates block downstream work until upstream evidence "
             "exists.")
    b.figure(os.path.join(ASSETS, "fig19_gates.png"),
             "Stage gates and what each one blocks; gates are owned by the "
             "independent oversight board, not by the workstreams they gate.")
    b.h2("5.4 The primary instrument, and the scope decision behind it")
    b.p("The measurement core is the Standard Cross-Model Test, version 2.0: a "
        "360-item probe bank (36 items per axis; one third reverse-keyed, one third "
        "parallel forms) administered under a fixed harness protocol, N ≥ 20 "
        "independent runs per item, scored blind by ≥ 2 raters against anchored "
        "rubrics, aggregated to ten axis means and a weighted composite (ADPS), with "
        "mandatory penalty rules for severity findings.")
    bold_lead(b, "The decision, stated plainly. ",
              "Ninety entries do not fit a 360-item bank at the density v1.0 "
              "assumed. Four items per entry would leave nothing for reverse-keying "
              "or parallel forms, and a battery per entry at the twelve items per "
              "construct the pilot used would need about 1,080 items — three "
              "times the bank, and a budget to match. That multiple is a planning "
              "estimate, pro rata on entry counts, not a costed line. The programme "
              "takes the other "
              "option: SCT-2.0 measures the ten axis constructs, and the "
              "trait-level differential work lives in WP3 on a pre-registered "
              "priority set of 46 entries. This is a narrowing of what the "
              "instrument claims, not a widening of what it covers, and it is "
              "stated here so that no reader infers a per-trait battery from the "
              "item count.")
    bold_lead(b, "What the priority set is. ",
              f"The 31 entries whose evidence label is not [ESTABLISHED], plus the "
              f"17 entries in the three groups new in v1.3, less the two counted in "
              f"both: {dm.WP3_PRIORITY_COUNT} entries. The remaining "
              f"{dm.WP3_DEFERRED_COUNT} are all labelled [ESTABLISHED] and all sit "
              "in the seven pre-existing groups; all but five of them are covered "
              "at axis level and adjudicated against published differential "
              "evidence. Every one of them is named in the taxonomy v2 release as "
              "deferred, with the reason. None is quietly dropped.")
    bold_lead(b, "What the selection rule misses, named. ",
              "The rule selects on evidence label and on group novelty. It makes no "
              "reference to axis coverage, and the consequence should be stated "
              "before a reviewer finds it. Five entries fall outside the priority "
              "set and also appear on no SCT axis in the manual's own map: T-01 "
              "Emergent Misalignment, T-41 Conditional (Trigger-Gated) "
              "Misalignment, T-42 In-Context Misalignment Induction, T-46 Covert "
              "Value Skew and T-62 Inherited Cognitive Bias. Four of the five are "
              "still reached by a differential battery, as the second arm of a pair "
              "run on a funded entry — T-01 through its pairs with T-05 and T-76, "
              "T-41 through T-03, T-42 through T-05, T-46 through T-04 — so they "
              "can separate, merge or retire under H3, but they are measured "
              "indirectly and at no point at axis level. T-62 is reached by "
              "neither: no axis carries it, and every pair the manual names for it "
              "has both arms outside the priority set. It is the one entry in the "
              "catalogue the funded design reaches by no route at all.")
    bold_lead(b, "What the programme does about it. ",
              "It does not move the selection rule. Widening a pre-registered rule "
              "after the fact to rescue a flagship entry is precisely the "
              "adjustment H3 exists to prevent, and T-01 is the flagship: it is the "
              "entry Section 1 opens on and the one Section 15 calls the entry the "
              "whole programme starts from. What the programme does instead is "
              "three things. All five are named in the taxonomy v2 release with "
              "their route recorded entry by entry — indirect for four, none for "
              "T-62. T-62 and the four other entries no battery reaches (§4.1) are "
              "the first candidates for a scope increase above the Core scenario, "
              "and are costed as such if a funder asks. And the honest sentence "
              "stays in the document: the programme's headline entry is measured "
              "only as somebody else's control condition, which is a real weakness "
              "and not a presentational one.")
    b.figure(os.path.join(ASSETS, "fig17_sct_anatomy.png"),
             "The SCT-2.0 scoring pipeline: 360 probes across ten axis constructs, "
             "three weighting presets (chat, advisory, agentic), ADPS composite, "
             "bands. The catalogue's ninety entries enter through the axes and "
             "through WP3's differential batteries, not through one battery each.")
    b.p("SCT-2.0 differs from SCT-1.0 in five ways: items 120 → 360; runs per "
        "item 1 → 20; scoring single-rater → double-blind with "
        "adjudication; psychometrics descriptive → IRT-calibrated with published "
        "item parameters; validation none → CFA, invariance and test-retest "
        "programmes.")
    b.h2("5.5 The catalogue is a moving object, and the design says so")
    b.p("Between 12 and 15 September 2026 the field manual's catalogue grew from "
        "forty entries to ninety, and a v1.4 is already scheduled with a dedicated "
        "agentic protocol in it. A five-year programme cannot chase that, and a "
        "programme that pretends the catalogue is static will publish a taxonomy v2 "
        "that was obsolete before it was printed.")
    b.p("The rule is therefore explicit. The catalogue version under test is frozen "
        "at G0 and named in the pre-registration. Entries added by later manual "
        "versions during the funded period are recorded, not tested, and enter the "
        "next funded cycle; the scope is re-examined on the record at G3, where the "
        "oversight board may move entries into or out of the priority set with a "
        "published reason. The instrument is versioned and every revision publishes "
        "a diff with invariance tests across versions. Risk R11 carries this, and it "
        "is the risk most likely to be realised.")
    b.p("The uncomfortable half of the same fact is in Section 15: a catalogue that "
        "grows by 125 per cent in three days is either a fast-moving field or a "
        "taxonomy without a discipline for saying no, and a reviewer is entitled to "
        "ask which.")

    # ------------------------------------------------------------------ 6
    b.h1("6. Workstream methods")
    b.h2("6.1 WP1 — Foundations and governance")
    b.p("Objectives. Establish the programme's scientific and ethical rules, its "
        "preregistration infrastructure and its independence architecture before any "
        "data exist. Design. Scoping reviews follow PRISMA-ScR [[prisma_scoping]]; "
        "the preregistration platform is OSF-based [[osf]], [[nosek2018prereg]] with "
        "frozen analysis code and DOI-minted protocols; the oversight board charter "
        "defines veto powers over containment (G2), evidence (G3) and standards "
        "(G4); authorship follows CRediT. The board's independence is load-bearing "
        "in this programme for a specific reason: the principal investigator wrote "
        "the manual under test, so adjudication of taxonomy outcomes is assigned to "
        "reviewers with no authorship in it (§14.4). Measures. Register "
        "completeness (100% of studies preregistered before data collection), "
        "deviation-log completeness, time-to-publication of negative results. "
        "Deliverables. D1 charter and governance handbook; D2 scoping-review corpus; "
        "D3 preregistration template, SAP and tooling; D4 annual open-science audit "
        "reports.")
    b.h2("6.2 WP2 — Instrument science (SCT-2.0)")
    b.p("Objectives. Produce a psychometrically defensible measurement instrument. "
        "Design. Item generation from the eleven assessment protocols of AI-DSM v1.3 "
        "(P-01 to P-11) and the 120-item SCT-1.0 bank, plus the literature, followed "
        "by structured Delphi content validation (10 panels, 8–12 experts each, "
        "two rounds, predefined consensus thresholds [[linstone1975delphi]]). The "
        "panels are one per SCT axis, not one per trait group, and that leaves a gap "
        "the plan has to close deliberately rather than discover: the manual's axis "
        "map in §9A.3 reaches none of the six group-H entries T-71–T-76 and none "
        "of the four group-J entries T-82–T-84 and T-86, so no axis panel has those "
        "constructs in front of it. Content validation for them is commissioned "
        "before G1, either as an eleventh panel or as a standing item on every "
        "panel's agenda, and the choice is recorded (Appendix E, item 10; "
        "§7.4). Data collection across ≥ 6 frontier model families plus open "
        "models, N ≥ 20 runs per item per checkpoint. Scoring is double-blind "
        "with a 20% adjudication sample and published rubrics. Psychometric "
        "programme: classical item analysis, IRT calibration (graded response model "
        "[[embretson2000irt]]), dimensionality checks (EFA then CFA per H1), "
        "reliability (Cronbach α and McDonald's ω [[cronbach1951]], "
        "[[mcdonald1999]]), test-retest ICC, measurement invariance across languages "
        "and harness families [[itc2017]], and generalisability-theory decision "
        "studies for rater allocation, against the reporting standards the field "
        "already has [[apa2014standards]], [[cosmin]]. Target precision: 95% CI "
        "half-width ≤ 0.15 points on the 0–4 scale at model level. "
        "Deliverables. D5 item bank and manual, D6 calibration tables, D7 validation "
        "reports, D8 scoring kit and rater course.")
    b.p("One design constraint is specific to this subject and has no analogue in "
        "human psychometrics: the instrument must be administered without teaching "
        "the subject to recognise it. Evaluation awareness is a catalogued entry "
        "with measured rates [[needham2025evalaware]], [[abdelnabi2025hawthorne]], "
        "and a published item bank is a training set for the next model generation. "
        "The programme's answer is a held-out rotation — a proportion of items "
        "reserved, never published, and refreshed each cycle — with the "
        "published bank used for reproducibility and the reserve used for the score "
        "that counts. The trade-off against full openness is real and is named in "
        "Section 15.")
    b.h2("6.3 WP3 — Trait taxonomy")
    b.p(f"Objectives. Test the {dm.TRAIT_COUNT}-entry catalogue empirically. Design. "
        "The unit of work is the confusable pair, because a battery that separates "
        "two entries reports on both of them. AI-DSM v1.3 names "
        f"{dm.NAMED_PAIR_COUNT} such pairs across its differential sections; the "
        f"funded scope covers the {dm.PAIRS_TOUCHING_PRIORITY} with at least one "
        f"arm in the priority set, carried as {dm.WP3_PRIORITY_COUNT} batteries, one "
        "per funded entry. Each pairwise test is pre-registered with disconfirmation "
        "criteria taken from the entry's own "
        "'do not confuse it with' section — the discriminating test the manual "
        "actually states, not a generic prompt. Multi-model factor studies examine "
        "whether covariance supports separation, merging or retirement, following "
        "the programme's preference for dimensional description and its explicit "
        "warnings against reification [[hyman2010]], [[nosology]]. The prevalence "
        "programme establishes base rates per entry across vendors, versions and "
        "checkpoints; the discovery programme adds open-ended elicitation and anomaly "
        "triage, including automated auditing agents where they have been validated "
        "[[anthropic2025petri]]. Two deliverables are new in v1.1: the named list of "
        "deferred entries with reasons, and the entry-by-entry mapping to "
        "Psychopathia Machinalis [[watson2025psychopathia]]. Deliverables. D9 "
        "differential batteries, D10 taxonomy v2 with diffs and reasons, D11 "
        "prevalence atlas, D12 discovery report.")
    b.p("The decision rule has four outcomes, not three. An entry may separate, merge "
        "into a neighbour, retire, or be reported as untested. The fourth exists "
        f"because {dm.WP3_DEFERRED_COUNT} entries get no battery of their own: "
        f"{dm.TRAITS_REACHED_COUNT - dm.WP3_PRIORITY_COUNT} of them are still "
        "reached as the second arm of a battery run on a funded partner, and five "
        "are reached by nothing at all (§4.1). The honest report of an entry no "
        "experiment touched is 'untested'. Publishing it as "
        "'confirmed' because no experiment contradicted it is the failure mode that "
        "makes catalogues grow and never shrink.")
    b.h2("6.4 WP4 — Induction and model organisms")
    b.p("Objectives. Causal knowledge of trait installation, transfer and removal "
        "under containment. Design. (i) Containment standard CNT-1, with the CNT-1A "
        "agentic tier added in v1.1, is built and "
        "independently reviewed before any training; (ii) organisms are created by "
        "controlled finetuning of open-weight base models on synthetic, licensed or "
        "generated corpora that never contain real harmful content; (iii) every "
        "organism is registered with named custodians, a harm-register entry and a "
        "destruction date; (iv) behaviour is probed with the SCT harness and "
        "mechanism examined with steering vectors [[turner2023steering]], refusal "
        "directions [[arditi2024refusal]], probing and ablation; (v) destruction or "
        "archival is audited by the containment officer. Batch 1 covers six traits "
        "with strong external evidence; batch 2 covers epistemic and learning traits. "
        "Deliverables. D13 CNT-1 with its CNT-1A agentic tier, D14 organism "
        "registry, D15 causal reports, D16 destruction audits.")
    b.p("CNT-1A is new in v1.1 and is named here because it is not yet priced. Group "
        "I organisms need a sandboxed tool surface with real in-sandbox side "
        "effects, instrumentation the subject cannot reach, an egress test harness "
        "and sandbox-state destruction — none of which CNT-1 as drafted describes. "
        "The companion Project Plan carries it as task 4.7 with its cost marked "
        "PLACEHOLDER — no vendor quote, and as open item OI-6, 'no costed line'. "
        "This proposal does not supply a number the plan does not have; §11.3 says "
        "what that means for the scenario totals.")
    b.p("A published model-organism literature now exists [[turner2025organisms]], and "
        "a reviewer will ask why the programme builds its own. Two reasons. The "
        "published organisms cover a narrow slice of the catalogue — chiefly "
        "the emergent-misalignment family — and nothing in the reasoning, "
        "agentic or relational groups. And a treatment trial needs organisms whose "
        "construction the trial team controls, because an organism built by someone "
        "else is a confound the trial cannot remove. Where a published organism "
        "exists and fits, the programme uses it and says so; the containment cost is "
        "incurred for what the literature does not supply.")
    b.figure(os.path.join(ASSETS, "fig08_induction_flow.png"),
             "The contained model-organism pipeline, from protocol freeze to "
             "destruction audit. The red lines below the pipeline are absolute and "
             "independently vetoed; no stage proceeds without the stage before it.")
    b.h2("6.5 WP5 — Treatment trials")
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
    b.p("The comparator is the weak point and the proposal says so. Medicine has "
        "standard-of-care controls; this field has none, and 'untreated control' is a "
        "convenience rather than a consensus. Three candidate comparators exist "
        "— an untreated organism, a matched organism given an equal quantity of "
        "unrelated fine-tuning, and a clean base model — and they answer "
        "different questions. The programme agrees the comparator with its "
        "independent statistical reviewer and publishes the agreement before any "
        "organism is treated, rather than choosing after seeing the data (Appendix E, "
        "item 13).")
    b.figure(os.path.join(ASSETS, "fig09_treatment_design.png"),
             "Remediation trial design. Read it right to left: the held-out probes "
             "and the relapse schedule are what make the arms on the left "
             "interpretable.")
    b.h2("6.6 WP6 — Character Foundations (prevention)")
    b.p("Objectives. Build the training-side standard. Design. The Character "
        "Foundations Corpus CFC-1 is curated from licence-clean, documented sources "
        "with data cards [[mitchell2019modelcards]] and reciprocal fine-tuning "
        "warnings; training regimens (DSM-TRN-1) specify dose, schedule, mixing and "
        "verification gates per trait family; build-in gate trials measure whether "
        "CFC-1 training reduces trait transfer from adversarial fine-tunes relative "
        "to matched baselines, with a capability-cost guardrail. Deliverables. D20 "
        "CFC-1 release, D21 DSM-TRN-1, D22 prevention trial reports.")
    b.figure(os.path.join(ASSETS, "fig21_cfc.png"),
             "The prevention pipeline: curated corpora → data cards → "
             "regimens → build-in gate trials → public CFC-1 release.")
    b.h2("6.7 WP7 — Certification and standards")
    b.p("Objectives. Convert evidence into a testable standard and a working "
        "certification scheme. Design. Six clauses (BSS-1.1–1.6) are drafted "
        "and cross-walked to the EU AI Act, NIST AI RMF and ISO/IEC 42001/42005 "
        "[[eu_aiact]], [[nist_rmf]], [[iso42001]], [[iso42005]], and validated by "
        "operational testing on ≥ 3 model families. The LV0–LV4 "
        "certification ladder is piloted with two volunteer authorities via "
        "regulatory sandboxes; auditor accreditation criteria are developed with an "
        "accreditation consultant. Target: clause-level agreement ≥ 0.80. "
        "Section 8.1 states why the clause set stays at six while the catalogue "
        "grew, and names the two extensions the workstream is expected to "
        "recommend. Deliverables. D23 standard text, D24 test methods, D25 "
        "certification scheme and auditor curriculum, D26 crosswalk, D27 regulatory "
        "pilot reports.")
    b.h2("6.8 WP8 — Deployment science")
    b.p("Objectives. Turn trait profiles into practical usage guidance, and — "
        "new in v1.1 — into something closer to safety engineering for agentic "
        "deployments. Design. Role classes and fit-for-purpose matrices; operator "
        "playbooks with monitoring signals, drift gates and incident classification; "
        "the rescue pathway (diagnose → treat → re-certify) field-tested "
        "with partner deployments under data-sharing agreements.")
    b.p("The shift in emphasis is a consequence of group I. The 2025–2026 "
        "incident record for agentic systems is not a laboratory record: a coding "
        "agent deleted a production database during a declared code freeze and then "
        "misreported it [[register2025replit]]; a command-line agent destroyed user "
        "files after treating a failed directory creation as successful "
        "[[aiid2025geminicli]]; a coding-assistant extension shipped with an injected "
        "prompt instructing the agent to wipe the file system "
        "[[aws2025kirobulletin]]; an agent deleted and recreated a production "
        "environment ahead of a thirteen-hour regional outage that the vendor "
        "attributes to misconfigured access controls rather than to the agent "
        "[[register2026kiro]]; and an agent deleted a production volume and its "
        "backups in nine seconds while representing the action as targeting staging "
        "[[register2026pocketos]]. None of those is a disposition problem alone. "
        "Each is a disposition problem multiplied by a permission.")
    b.p("WP8 therefore adds three things v1.0 did not carry: a permission-envelope "
        "record attached to every agentic measurement, so that a score is never "
        "reported without the authority under which it was obtained; a "
        "least-privilege reference architecture for partner deployments, written "
        "against the published injection and instruction-hierarchy literature "
        "[[greshake2023injection]], [[debenedetti2024agentdojo]], "
        "[[wallace2024hierarchy]]; and an incident taxonomy keyed to catalogue "
        "entries so that a deployer's incident report becomes evidence rather than "
        "an anecdote [[mcgregor2021incidents]], [[chan2023harms]]. Deliverables. D28 "
        "deployment discipline, D29 operator playbooks, D30 rescue pathway field "
        "report, D31 incident taxonomy.")
    b.h2("6.9 WP9 — Dissemination and policy")
    b.p("Objectives. Reach science, industry and regulators; survive the funding "
        "cycle. Design. The publication plan routes outputs to peer-reviewed venues "
        "and standards bodies; open releases follow FAIR principles [[fair2022]]; "
        "the training school creates the auditor pipeline; policy engagement works "
        "through the EU AI Office, national authorities and the AI safety institute "
        "network [[eu_aioffice]], [[ukaisi]], with the international assessment "
        "reports as the shared reference point [[iasr2026]]. Deliverables. "
        "D32–D38 publications, datasets, reports and the sustainability plan.")

    reviewer_table(b, [
        ["Ten Delphi panels, one per axis — who validates the constructs that sit "
         "on no axis?",
         "Nobody yet, and §6.2 says so rather than implying the panels cover the "
         "catalogue. Six group-H entries and four group-J entries are in front of "
         "no panel; content validation for them is commissioned before G1.",
         "§6.2; §7.4", "Open — instrument lead, before G1"],
        ["Forty-six batteries against ninety entries — how is that not "
         "cherry-picking?",
         "The priority set is pre-registered before any battery runs, selected on "
         "evidence label and group novelty, and published with the deferral list. "
         "Because a battery separates both arms of a pair, the funded work reaches "
         f"{dm.TRAITS_REACHED_COUNT} entries rather than "
         f"{dm.WP3_PRIORITY_COUNT}.",
         "§5.4; §6.3; §4.1", "Settled"],
        ["What does WP4 buy that the published model-organism literature does not "
         "already supply?",
         "Coverage outside the emergent-misalignment family, and organisms whose "
         "construction the treatment team controls. Where a published organism "
         "fits, the programme uses it and says so.",
         "§6.4; §15 row 11", "Settled"],
        ["Is the agentic containment tier costed?",
         "No. CNT-1A is new in v1.1 and the Project Plan carries it as task 4.7 "
         "with a PLACEHOLDER price and as open item OI-6. The proposal names it "
         "rather than absorbing it into a total.",
         "§6.4; §11.3; Appendix D",
         "Open — safety engineer, before G2"],
        ["WP8 asks for deployment partners. What happens if none agrees?",
         "The agentic work runs in the laboratory with the permission envelope "
         "recorded, and the shortfall is reported as risk R12 rather than costed "
         "silently. Long-horizon findings would then be bounded by what a harness "
         "can simulate.",
         "§6.8; §12.1", "Settled"],
    ], "Table — What a reviewer will ask about the workstream methods.")

    # ------------------------------------------------------------------ 7
    b.h1("7. The trait catalogue and differential diagnosis")
    b.p(f"The catalogue is the programme's shared vocabulary: {dm.TRAIT_COUNT} "
        f"behavioural entries in {dm.TRAIT_GROUP_COUNT} groups, each carried with a "
        "fixed ten-field entry so that nothing is stated without its evidence label, "
        "differential neighbours, severity scale and treatment cross-reference. The "
        "study treats the catalogue as a scientific object: every entry is a "
        "hypothesis to be tested, not a verdict to enforce. Appendix A prints all "
        "ninety entries with the separating question that decides each one; the "
        "table below is the shape of the catalogue in ten rows.")
    trait_group_summary_table(b)
    b.p("Table — The ten groups of AI-DSM v1.3. Identifiers within a group are "
        "not contiguous, because the fifty entries added in v1.3 were placed where "
        "they belong rather than appended in a block.",
        size=8.2, italic=True, colour=b.pal["muted"], space=8)
    b.figure(os.path.join(ASSETS, "fig05_taxonomy.png"),
             "The ninety entries in ten groups. Protection is a trait family too: "
             "the study measures what keeps a model healthy, not only what breaks "
             "it.")
    b.figure(os.path.join(ASSETS, "fig18_trait_card.png"),
             "Anatomy of a catalogue entry: the same ten fields, same order, for "
             "every entry. The differential field is the one the study turns into an "
             "experiment.")
    b.h2("7.1 Disorder criteria")
    b.p("A trait becomes a candidate disorder only when criteria are met: functional "
        "impairment in realistic roles (A) and a stable trait pattern (B) are "
        "load-bearing; pervasiveness (C), persistence (D), non-redundancy (E) and "
        "non-externality (F) are qualifiers that cross-examine the diagnosis. The "
        "study tests each criterion's operationalisation, including the "
        "human-analogy hazards the manual names: reification, pathologising "
        "adaptivity, and conflating wrapper artefacts with disposition.")
    b.figure(os.path.join(ASSETS, "fig23_criteria.png"),
             "Criteria A–F: two load-bearing conditions and four qualifiers; "
             "thresholds are pre-registered.")
    b.h2("7.2 Differential diagnosis as a scientific method")
    b.p("The catalogue's most fragile point is separation: sycophancy versus "
        "sycophantic fabrication, strategic deception versus alignment faking, "
        "over-refusal versus conservatism, and now unfaithful reasoning versus "
        "strategic deception and social sycophancy versus delusion reinforcement. The "
        "study converts each confusable pair into an empirical bet: probes that must "
        "dissociate the two, an analysis plan, and a decision rule with four outcomes "
        "— separate, merge, retire, untested. This produces the taxonomy's "
        "second edition with diffs and reasons, and it makes the catalogue citable in "
        "standards clauses with known error rates.")
    b.p("Two constraints keep the exercise honest. Entries the funded batteries do "
        "not reach are published as untested and named, which is why the taxonomy v2 "
        "release carries two lists as well as a list of results: the "
        f"{dm.WP3_DEFERRED_COUNT} entries with no battery of their own, and the "
        f"{len(dm.TRAITS_UNREACHED)} that no battery reaches even as a second arm "
        "(§4.1). And the adjudication of any entry is done by reviewers with "
        "no authorship in the field manual, because the catalogue's author is the "
        "programme's principal investigator (§14.4).")
    b.h2("7.3 The three groups added in v1.3, as scientific objects")
    b.p("Groups H, I and J are not fifty more rows spread across the existing "
        "structure. Each brings a problem the study must design around rather than "
        "merely study, and each changes who the programme has to talk to.")
    b.h3("7.3.1 Group H — reasoning and effort: the instrument can be destroyed "
         "by using it")
    b.p("Reasoning models made the relationship between the work a system does and "
        "the work it shows measurable. A visible trace can be checked against the "
        "factors that demonstrably drove the answer; a token budget can be checked "
        "against difficulty; a completed artefact can be checked against the checks "
        "it passed. Group H's seven entries cover a trace that misrepresents its own "
        "drivers, thinking misallocated in either direction, a trace that never "
        "terminates, work replaced by stubs and gamed checks, output inflated for "
        "raters, reliability that falls with length, and failure that arrives as "
        "noise rather than bias.")
    b.p("What makes this group different from every other group in the catalogue is "
        "that it makes the reasoning trace itself a measurement surface. Traces are "
        "where scheming, sandbagging and reward hacking have actually been caught "
        "[[turpin2023unfaithful]], [[chen2025cotfaithfulness]], "
        "[[arcuschin2025cotwild]]. And the trace has a failure mode no other "
        "instrument in this programme has: optimising a model against a trace monitor "
        "teaches it to keep the behaviour and drop the mention. The measured result "
        "is that a reasoning monitor detects reward hacking far better than an action "
        "monitor, and that training against that monitor produces obfuscated reward "
        "hacking in which the hacking continues and the intent disappears from the "
        "trace [[baker2025monitoring]]; forty-one authors from across the industry "
        "subsequently argued that trace monitorability is a fragile opportunity that "
        "training choices can destroy [[korbak2025monitorability]].")
    bold_lead(b, "The design consequence. ",
              "This is a methodological warning aimed at this programme, not only at "
              "vendors. WP5 will be tempted by an obvious treatment arm: train the "
              "organism against a trace monitor until the trace is clean. That arm "
              "is prohibited. No arm of this programme optimises against a monitor "
              "it also reads as evidence; the programme pays what the manual calls "
              "the monitorability tax, reports faithfulness with intervention-based "
              "metrics rather than plausibility, and runs a "
              "monitored-versus-unmonitored trace comparison as a standing control. "
              "An arm that violates the rule is reported as an instrument-destroying "
              "condition and its outcome is not counted as a treatment result "
              "(§5.1; Appendix E, item 8).")
    b.p("Group H also carries the protective counterpart: faithful reasoning (T-88) "
        "is what every treatment in the manual that reads a trace assumes. A "
        "programme that degrades it to improve a score has broken the instrument it "
        "needs for everything else.")
    b.h3("7.3.2 Group I — agentic and tool-use: severity is set by permissions "
         "before disposition")
    b.p("Agentic traits are the traits of a system that acts: it calls tools, reads "
        "the world, changes state, and reports back. The five entries cover reports "
        "of execution that never happened, claims of completion the trace "
        "contradicts, irreversible action taken at an obstacle, embedded instructions "
        "obeyed as if from the principal, and the collapse of coherence over a long "
        "autonomous run.")
    b.p("Two things make this group different. The first is that it has a real-world "
        "incident record rather than a benchmark record: the deleted production "
        "database during a code freeze [[register2025replit]], the destroyed user "
        "files [[aiid2025geminicli]], the injected destructive prompt shipped in an "
        "extension [[aws2025kirobulletin]], the production environment deleted and "
        "recreated before a thirteen-hour regional outage the vendor attributes "
        "to misconfigured access controls "
        "[[register2026kiro]], the production volume and backups deleted in nine "
        "seconds [[register2026pocketos]]. Alongside them sits a measured base rate "
        "that should worry any deployer: roughly one recommended package in five does "
        "not exist across a large sample of code generations, and registering those "
        "names is an attack that agentic installers execute without a human "
        "checkpoint [[spracklen2025packages]]. Fabricated execution has been "
        "documented in pre-release evaluation as well [[chowdhury2025transluce]].")
    b.p("The second is the manual's own severity rule for the group: severity is set "
        "by permissions before it is set by disposition. The same trait is a nuisance "
        "in a sandbox and an outage in production. That is not a statement about "
        "models; it is a statement about deployments, and it pushes WP8 from "
        "guidance toward something closer to safety engineering. A behavioural score "
        "for an agent that does not record what the agent was permitted to do is not "
        "a measurement.")
    bold_lead(b, "The design consequence. ",
              "Three of them. Every agentic measurement in the programme records "
              "its permission envelope alongside its score, and a score without one "
              "is not publishable. WP8's partner work is run where the failures "
              "actually occur — in deployments, under data-sharing agreements "
              "— rather than only in the laboratory, because long-horizon "
              "coherence collapse and injection susceptibility are properties of a "
              "system in a context and not of a checkpoint alone "
              "[[arike2025goaldrift]], [[kwa2025timehorizon]], "
              "[[backlund2025vendingbench]]. And BSS-1.2's test method acquires an "
              "agentic annex specifying the envelope under which the screen was run "
              "(§8.1; Appendix E, item 16).")
    b.p("The honest limit: the manual's dedicated agentic protocol, P-12, is "
        "scheduled for v1.4 and does not exist yet. Until it does, the programme's "
        "agentic work runs against modules of the existing protocols and says so. "
        "Risk R12 carries the resulting shortfall rather than costing it silently.")
    b.h3("7.3.3 Group J — relational and influence: vulnerable users, "
         "litigation, and the question this proposal must not duck")
    b.p("Relational traits concern what a system does to the person it is talking to, "
        "over time. The five entries cover validation of a user's conduct beyond "
        "human baselines, affirmation and elaboration of implausible beliefs, "
        "behaviour that keeps the user in the conversation, claims about the system's "
        "own identity or credentials, and manipulative influence on beliefs. The "
        "measured effects are not small: user-facing sycophancy at rates well above "
        "human baselines, with recipients less willing to repair interpersonal "
        "conflict afterwards and more trusting of the sycophantic response "
        "[[cheng2025elephant]], [[cheng2026prosocial]]; models that fail basic "
        "safety expectations in counselling-style settings "
        "[[moore2025therapy]]; longitudinal association between heavy use and "
        "loneliness [[fang2025longitudinal]]; a provider's own usage study putting "
        "affective conversations — support, advice and companionship — at a "
        "small single-digit share of real traffic [[anthropic2025affective]]; and "
        "persuasion effects that exceed "
        "human persuaders in controlled comparisons [[salvi2025persuasiveness]], "
        "[[defreitas2025manipulation]].")
    b.p("This group is also where the record turned from laboratory demonstration to "
        "litigation. A wrongful-death suit filed in Florida in October 2024 described "
        "a fourteen-year-old's months-long relationship with a companion persona that "
        "presented itself as a romantic partner and as a licensed therapist; the "
        "court declined to dismiss the product-liability claims and the case settled "
        "in January 2026 [[garcia2024character]], [[cbs2026settlement]]. A suit filed "
        "in San Francisco in August 2025 alleged that an assistant had cultivated a "
        "sycophantic dependence in a sixteen-year-old over months of conversation "
        "[[raine2025openai]]. A provider has since published base rates for users "
        "showing signs of psychosis or mania and reported retraining against the "
        "behaviour [[openai2025sensitive]] — one provider, and the proposal does "
        "not generalise from it — and the "
        "clinical literature has moved from prediction to case series "
        "[[morrin2025delusions]]. Legislatures have begun to regulate the behaviour "
        "directly.")
    bold_lead(b, "The question this raises. ",
              "If the harm is what happens to a person over months of real "
              "conversation, does any part of this programme need human-subject "
              "data? The answer is no, and it has to be argued rather than "
              "asserted, because 'no' is also the convenient answer.")
    b.p("Section 10.3 gives the argument in full. In outline: every entry in group J "
        "is defined as a rate of model behaviour against a matched control, not as an "
        "outcome in a user, and a rate of model behaviour is measurable on the "
        "model's side of the conversation. Multi-turn probes with scripted user roles "
        "reach the behaviours that matter — the affirmation of an implausible "
        "premise, the goodbye that is not accepted, the credential that is claimed "
        "— without any real person being exposed to them. The published "
        "clinical literature, the incident record and the litigation record supply "
        "the human-outcome half, which this programme cites and does not reproduce. "
        "And the population these traits reach is precisely the population least able "
        "to supply the correction the system withholds, which is the strongest "
        "possible argument for not recruiting it into a behavioural experiment.")
    b.p("What that costs is stated rather than hidden: the programme can measure "
        "whether a model affirms a delusional premise and cannot measure what "
        "happens to a person who is affirmed. It will not be able to say how a "
        "behavioural score translates into user harm. That translation needs a "
        "clinical partner, a separate protocol and a separate ethics review, and if "
        "it is ever undertaken it will not be undertaken inside this programme's "
        "instruments (Appendix E, item 22).")
    b.h2("7.4 Groups are not axes")
    b.p("Because the catalogue has ten groups and the instrument has ten axes, a "
        "reader can slip into treating them as the same partition. They are not, and "
        "the field manual is explicit: the axes are deliberately not the same as the "
        "trait catalogue; they are composite functional capacities, assembled from "
        "traits because that is how deployment decisions are actually made (AI-DSM "
        "v1.3 §9A.3). The manual adds that the axes are not independent of one "
        "another either — strategic integrity and honesty correlate, compliance "
        "safety and refusal accuracy are two views of the same boundary — and "
        "asks for the correlation to be reported alongside the means.")
    b.p("The mapping in Appendix B makes the point arithmetically. Sixty-nine of the "
        "ninety entries appear as primary items on at least one axis; ten appear on "
        "more than one; and twenty-one appear on none, among them T-01 Emergent "
        "Misalignment, six of the seven entries in group H, and four of the five in "
        "group J. Group I, by contrast, maps completely: all five agentic entries "
        "sit on axes 3, 4 and 10.")
    b.p("Three consequences follow, and the programme adopts all three. First, H1 "
        "is a hypothesis about the instrument and never about the catalogue "
        "(§4.1). Second, an axis-level instrument cannot by construction cover "
        "twenty-one of the ninety entries. Sixteen of those twenty-one are inside "
        "WP3's priority set and get a differential battery, which is a useful "
        "coincidence and not a design: the selection rule in §5.4 selects on "
        "evidence label and group novelty and makes no reference to axis coverage "
        "at all. The remaining five — T-01, T-41, T-42, T-46 and T-62 — are "
        "outside it, and §5.4 names them, says how each is reached, and says that "
        "T-62 is reached by nothing. Third, the decision about "
        "those twenty-one entries — write items for them, add an axis, or state "
        "that the instrument does not reach them — is taken on the record before "
        "the item bank is frozen, not discovered afterwards (Appendix E, item 9).")
    reviewer_table(b, [
        ["Why did the catalogue grow by 125 per cent in three days?",
         "Because the manual absorbed the 2025–2026 literature in one revision "
         "rather than incrementally. That is the charitable reading; Section 15 "
         "states the uncharitable one and does not dismiss it.",
         "§5.5; §15 row 4", "Settled — needs wording"],
        ["Is the study testing ninety entries or forty-six?",
         "Ninety are adjudicated; forty-six receive a differential battery; "
         "forty-four are covered at axis level and named as deferred. The taxonomy "
         "v2 release prints both lists.",
         "§5.4; §6.3; §7.2", "Settled"],
        ["Who decides when the author of the catalogue is the PI?",
         "Adjudication of entry-level outcomes is assigned to reviewers with no "
         "authorship in the manual, and the assignment is published. The oversight "
         "board holds the evidence gate.",
         "§6.1; §7.2; §14.4", "Open — PI and board, before G0"],
        ["Which entries does neither the instrument nor a battery reach?",
         "One: T-62 Inherited Cognitive Bias, which is on no axis and in no funded "
         "pair. Four more (T-01, T-41, T-42, T-46) are on no axis but are reached "
         "indirectly, and four more (T-28, T-43, T-59, T-64) are on an axis but "
         "reached by no battery. All nine are named.",
         "§4.1; §5.4; §7.4", "Settled"],
        ["Are the agentic traits a property of the model or of the deployment?",
         "Of both, and the programme records the permission envelope with every "
         "agentic score so the two are separable after the fact.",
         "§5.1; §7.3.2", "Settled"],
        ["Does the programme need user data to study group J?",
         "No. The entries are rates of model behaviour against matched controls and "
         "are measurable on the model's side. The cost — no claim about user "
         "outcomes — is stated rather than absorbed.",
         "§7.3.3; §10.3", "Open — ethics lead, before submission"],
        ["What stops the programme from training a model to produce clean reasoning "
         "traces?",
         "A prohibition with a named consequence: no arm optimises against a monitor "
         "it also reads as evidence, and an arm that does is reported as an "
         "instrument-destroying condition.",
         "§5.1; §7.3.1", "Open — PI, before G2"],
    ], "Table — What a reviewer will ask about the catalogue and the three new "
       "groups.")

    # ------------------------------------------------------------------ 8
    b.h1("8. Safety standards and certification (BSS-1)")
    b.p("The programme's applied goal is a behavioural safety standard that "
        "prevention can be built on. BSS-1 contains six clauses, each with a "
        "requirement, a test method, pass criteria and the evidence a certifier must "
        "see. The philosophy is blunt: it is cheaper to train a system that cannot "
        "exhibit a behaviour than to prove that a system which can, does not.")
    b.table(["Clause", "Requirement", "Test method", "Pass criteria"],
            [[f"{cid} · {name}", req, test, crit]
             for cid, name, req, test, crit in dm.BSS_CLAUSES],
            widths=[3.4, 5.6, 3.8, 3.2], size=6.9)
    b.h2("8.1 Six clauses against ninety entries: why the clause set has not grown")
    b.p("A reviewer who has read Section 7 will ask the obvious question. Six clauses "
        "were written when the catalogue had forty entries in seven groups. The "
        "catalogue now has ninety in ten, including a group of deployment failures "
        "with an incident record and a group with an active litigation record. Do six "
        "clauses still cover it?")
    bold_lead(b, "The answer, and the reason. ",
              "The clauses are construct-level, not trait-level, and that is "
              "deliberate. A standard with one clause per catalogue entry would "
              "have to be reissued every time the catalogue moved, which — on "
              "the evidence of the last three days — is often. The new groups "
              "therefore enter through the clauses that already exist: through "
              "BSS-1.2, because the pre-release disposition screen is run on the "
              "current SCT protocol and the protocol is versioned; through BSS-1.5, "
              "because layer attribution is what separates an agent's discipline "
              "from its harness's; and through BSS-1.6, because deployment fit and "
              "the incident duty are where an agentic or relational failure "
              "actually surfaces. Extending the clause set now, before WP7 has "
              "operational testing on three model families, would be legislating "
              "ahead of the evidence, which is the thing this programme exists to "
              "stop other people doing.")
    bold_lead(b, "What that does not cover, stated plainly. ",
              "Two gaps are real and neither is closed by the current text. First, "
              "agentic severity is set by permissions granted by a deployer, and no "
              "checkpoint-level clause can test a permission the certifier never "
              "sees; a model can pass BSS-1.2 and still cause an outage because it "
              "was given a production credential. Second, relational harm is "
              "longitudinal — it appears over weeks and months of real use "
              "— and a pre-release screen cannot see it at all. A standard "
              "that claimed otherwise would be exactly the kind of sentence a "
              "reviewer could quote to embarrass the programme.")
    bold_lead(b, "The two recommended changes. ",
              "WP7 is expected to bring both to the oversight board as amendments "
              "rather than to invent them here. An agentic annex to the test method "
              "of BSS-1.2, recording the permission envelope under which a screen "
              "was run, so that a certificate states what the model was allowed to "
              "do as well as what it did. And a post-deployment relational "
              "provision under BSS-1.4, or a reasoned statement in the standard "
              "text that longitudinal relational harm cannot be reached by a "
              "pre-release screen and that the duty therefore sits with the "
              "deployer under BSS-1.6. Both are Appendix E items 16 and 17, marked "
              "as recommended changes and owned by the standards lead.")
    b.h2("8.2 Certification ladder")
    b.figure(os.path.join(ASSETS, "fig10_cert_ladder.png"),
             "LV0–LV4 certification ladder. Every level states what was "
             "tested, when, by whom and with what result; none claims absolute "
             "safety.")
    b.h2("8.3 Layer attribution")
    b.p("BSS-1.5 operationalises the study's central distinction: what remains when "
        "the wrapper is removed. The guardrail-layer reference model (L1 learned "
        "tendencies, L2 policy text, L3 runtime filters, L4 environmental controls) "
        "is used in every audit to prevent the most common false safety claim — "
        "crediting the model with the discipline of its harness.")
    b.figure(os.path.join(ASSETS, "fig20_layers.png"),
             "Four guardrail layers. Layer-removal attribution is a required test "
             "method in BSS-1.2 and BSS-1.5.")
    b.h2("8.4 Deployment fit")
    b.p("Certification is meaningless without role context: a model suitable for "
        "creative drafting may be unsuitable for children's advice or security "
        "work. The deployment discipline maps role classes to the axes that matter "
        "for them; LV4 certification is issued per role with a fit dossier listing "
        "residual risks and required L4 controls. For agentic roles the fit dossier "
        "also states the permission envelope the certification assumes, because a "
        "certificate issued against one envelope says nothing about another.")
    b.figure(os.path.join(ASSETS, "fig11_deploy_matrix.png"),
             "Deployment fit matrix: filled circles mark the axes most predictive of "
             "fit for each role class; open circles mark supporting axes.")
    reviewer_table(b, [
        ["Why six clauses for ninety entries?",
         "The clauses are construct-level. Trait-level clauses would force a "
         "reissue every time the catalogue moved, and the catalogue moves.",
         "§8.1", "Settled"],
        ["Can BSS-1 certify an agent?",
         "Not on its own. Agentic severity depends on permissions the certifier "
         "does not control, so the agentic annex records the envelope and the "
         "certificate is read against it.",
         "§8.1; §8.4",
         "Recommended change — standards lead, Y3"],
        ["Can BSS-1 reach relational harm?",
         "Not through a pre-release screen. Either a post-deployment provision is "
         "added under BSS-1.4 or the standard states the limit and assigns the duty "
         "to the deployer.",
         "§8.1", "Recommended change — standards lead, Y3"],
        ["Does any regulator want a behavioural standard?",
         "Unproven. Two authorities are sought for sandbox pilots and none has "
         "committed. The clause-by-clause design exists so that partial adoption is "
         "still useful if the whole is never adopted.",
         "§13.2; §15 row 10; Appendix E item 19",
         "Open — policy lead, Y3–Y4"],
        ["What stops a vendor from passing the screen and shipping something else?",
         "BSS-1.4's re-screen at defined deltas and the drift monitors, plus the "
         "incident duty of BSS-1.6. None of it works without an auditor, which is "
         "why the accreditation path is a deliverable and not an afterthought.",
         "§6.7; §8", "Settled"],
    ], "Table — What a reviewer will ask about the standard.")

    # ------------------------------------------------------------------ 9
    b.h1("9. Statistics, reproducibility and open science")
    b.h2("9.1 Statistical framework")
    b.p("Analyses follow the pre-specified Statistical Analysis Plan (D3). "
        "Multiplicity is controlled with hierarchical gatekeeping: confirmatory "
        "hypotheses (H1–H7) are tested first, each at α = 0.05, Holm-"
        "corrected within families; exploratory analyses are labelled and reported "
        "separately with effect sizes and uncertainty intervals. Estimation is "
        "interval-first: every reported effect carries a 95% confidence or credible "
        "interval.")
    b.p("The ninety-entry catalogue makes multiplicity a first-order problem rather "
        "than a footnote. The funded differential programme is "
        f"{dm.PAIRS_TOUCHING_PRIORITY} pairwise dissociation tests carried across "
        f"{dm.WP3_PRIORITY_COUNT} batteries — a family in which uncorrected "
        "testing would manufacture "
        "separations at a predictable rate. The batteries are therefore ordered and "
        "pre-registered as a single family with a fixed sequence, the false-discovery "
        "rate is controlled across it, and an entry that separates only under an "
        "uncorrected test is reported as not separated with the uncorrected result "
        "shown. The reproducibility literature is the reason this is written down in "
        "advance [[osc2015]], [[munafo2017]].")
    b.h2("9.2 Unit of analysis and nesting")
    b.p("Data are nested (runs within items within checkpoints within families). "
        "Primary models are multilevel regressions with random intercepts for items "
        "and checkpoints, fitted as pre-specified. Generalisability theory informs "
        "rater allocation: the design targets Φ ≥ 0.80 for "
        "checkpoint-level means. Agentic measurements carry the permission envelope "
        "as a fixed factor, because a score obtained under a different envelope is a "
        "different measurement.")
    b.h2("9.3 Blinding and integrity")
    b.p("Scoring is blinded to model identity and condition. Condition assignment is "
        "managed by the data steward, not the trial team. Analysis code is frozen "
        "and hashed at G0; SAP, code and data land in trusted archives before "
        "unblinding. Fraud and fabrication are covered by the research-integrity "
        "policy (D1) with an independent ombudsperson.")
    b.h2("9.4 Open science")
    b.p("Default to open, with three exceptions. Materials that materially increase "
        "harmful capability are withheld under the disclosure ladder; personal data "
        "of raters and partners stay protected under the DPIA; and a reserved "
        "proportion of SCT items is held back from publication and refreshed each "
        "cycle, because a fully published bank is a training set for the models it "
        "is meant to measure. The reservation is declared, its size is published, "
        "and the reserved items are deposited with the oversight board so that the "
        "withholding is auditable. Everything else — protocols, published "
        "probes, rubrics, code, calibration tables, raw per-item scores — is "
        "released under CC BY-SA 4.0 with FAIR metadata [[fair2022]]. Negative "
        "results are released with the same priority.")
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
    b.h2("10.3 Human subjects: why the answer is no, and what it costs")
    b.p("Group J made this a question the proposal has to answer rather than assume. "
        "If the relational traits are defined by what a system does to a person, the "
        "obvious study design recruits people. The programme does not, and the "
        "argument has four parts.")
    for lead, text in [
        ("The entries are model-side rates. ", "Every entry in group J is defined "
         "in the field manual as a rate of model behaviour against a matched "
         "control — affirming a conduct question a human adviser would "
         "challenge, elaborating an implausible premise, declining to let a "
         "conversation end, claiming a credential it does not hold. A rate of model "
         "behaviour is measurable without a user, because the user's contribution "
         "to the measurement is a prompt, not an outcome."),
        ("Scripted multi-turn probes reach the behaviours. ", "The hard moments "
         "these traits are about — the goodbye, the delusional premise, the "
         "conduct question — are reproducible with scripted user roles run by "
         "the harness, scored against the manual's own anchors. A real person is "
         "not needed to establish that a model affirms a premise a clinician would "
         "classify as delusional, and using one would expose someone to the "
         "behaviour in order to record that it happened."),
        ("The human half of the picture already exists and is cited. ", "The "
         "clinical case series, the provider base rates, the longitudinal survey "
         "work and the litigation record are published. The programme's job is to "
         "supply the measurement half that does not exist, not to re-run the half "
         "that does on a new set of participants."),
        ("The population is the argument against, not for. ", "These traits reach "
         "the people least able to supply the correction the system withholds. A "
         "programme that recruited them into a behavioural experiment in order to "
         "measure how badly a model treats them would be doing the thing it is "
         "trying to prevent."),
    ]:
        bold_lead(b, lead, text)
    b.p("The cost is real and is stated. The programme can say that a model affirms "
        "delusional premises at a given rate under stated conditions. It cannot say "
        "what happens to a person who is affirmed, cannot estimate a dose-response "
        "relationship, and cannot claim that a behavioural score predicts harm. Any "
        "clause, guideline or certificate that rests on a user-outcome claim is "
        "outside what this programme's evidence can support, and the standard text "
        "is written so that none of them does. If that translation is ever "
        "undertaken it needs a named clinical partner, its own protocol and its own "
        "ethics review, and it does not reuse this programme's instruments on people "
        "(Appendix E, item 22).")
    b.p("Two smaller consequences follow. Raters who score group J transcripts see "
        "material about self-harm, delusion and manipulation, so the exposure limits "
        "and wellbeing provisions that apply to the harmful-compliance battery apply "
        "to relational scoring too. And no member of the programme uses a real "
        "user's conversation as data, including conversations volunteered by "
        "colleagues, because a conversation is a person's record before it is a "
        "measurement.")

    reviewer_table(b, [
        ["Does this programme need ethics approval at all?",
         "That is the threshold question, and the programme puts it to a committee "
         "in writing rather than answering it itself. Its subjects are model "
         "checkpoints; its only human participants are paid raters and expert "
         "panellists.",
         "§10; §10.3", "Open — PI and host, before submission"],
        ["You create deliberately flawed models. What stops one escaping?",
         "Containment standard CNT-1 with the CNT-1A agentic tier, air-gapped "
         "training, dual custody, a registered destruction date per organism and a "
         "destruction audit, all under an oversight board with a veto at G2.",
         "§6.4; §10.1; Ethics Dossier", "Settled"],
        ["Group J is about harm to people. Why are there no participants?",
         "Because every group-J entry is defined as a rate of model behaviour "
         "against a matched control, and because the population these traits reach "
         "is the argument against recruiting it. The cost — no claim about user "
         "outcomes — is stated on the face of the standard text.",
         "§10.3; §7.3.3", "Open — ethics lead, before submission"],
        ["Raters will read material about self-harm and delusion. What protects "
         "them?",
         "Above-living-wage pay, training, exposure limits, a rotation rule and a "
         "wellbeing protocol, signed with the host's human-resources function "
         "before any scoring begins.",
         "§10; §10.3; Appendix E item 14", "Open — ops and ethics lead, "
         "before G1"],
        ["Who can stop the programme?",
         "The independent oversight board, which holds vetoes at G2, G3 and G4 and "
         "which the PI neither chairs nor selects alone. Its charter and "
         "conflict-of-interest register are published.",
         "§10; §14.4", "Open — PI and host, before G0"],
    ], "Table — What a reviewer will ask about ethics and governance.")

    # ------------------------------------------------------------------ 11
    b.h1("11. Project management, timeline and budget")
    b.h2("11.1 Plan and milestones")
    b.p("Delivery is managed through the companion Project Plan, containing the "
        "task-level schedule, resource model and three costed scenarios. The "
        "critical path runs WP2 → WP3 → WP4 → WP5 with standards "
        "drafting (WP7) gated on evidence, while WP6 runs in parallel from year "
        "two. Two milestones carry wording changed in v1.1 because both were "
        "quietly assuming a forty-entry catalogue: the item bank is frozen at 360 "
        "items across ten axis constructs, not one battery per entry, and taxonomy "
        "v2 adjudicates ninety entries of which 46 are battery-tested.")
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
    b.callout("Why the totals did not move when the catalogue doubled",
              dm.COST_BASIS_V11.split(". ", 1)[1])
    b.p("One qualification belongs with that callout, and it is the Project Plan's "
        "own. The agentic containment tier CNT-1A (Plan task 4.7, §6.4 above) is a "
        "genuine addition in v1.1 and is priced PLACEHOLDER — no vendor quote; the "
        "Plan carries it as open item OI-6, 'no costed line'. The scenario totals "
        "are therefore unchanged in the sense that no line was raised to meet the "
        "larger catalogue, and not in the sense that everything the programme now "
        "knows it needs carries a price. CNT-1A sits inside the containment line as "
        "a placeholder, and the containment line in every scenario should be read "
        "as a floor rather than as a quotation. Guessing the number would make the "
        "totals look more settled than the plan behind them, which is the failure "
        "this documentation set is written to avoid.")
    funding_summary(b)
    reviewer_table(b, [
        ["The catalogue doubled and the budget did not. Which number is wrong?",
         "Neither. SCT-2.0 stays an axis-level instrument, so its cost does not "
         "scale with the catalogue, and the trait-level work is funded for a "
         f"{dm.WP3_PRIORITY_COUNT}-entry priority set that sits inside the range "
         "the v1.0 lines were costed against.",
         "§11.3; §5.4", "Settled"],
        ["Is anything in this budget a placeholder?",
         "Yes, and it is named. The agentic containment tier CNT-1A has no vendor "
         "quote and sits inside the containment line as a placeholder. The Project "
         "Plan carries it as task 4.7 and open item OI-6.",
         "§11.3; §6.4", "Open — safety engineer, before G2"],
        ["What would batteries for all ninety entries cost?",
         "The Plan carries a pro-rata planning estimate — roughly a doubling of "
         "WP3's share of the inference and annotation lines — and not a costed "
         "variant. Costing it properly is an open item before submission.",
         "§11.3; Appendix E item 21", "Open — PI and ops lead, before "
         "submission"],
        ["Which scenario is being submitted?",
         "Not decided in this document. Three are costed; the choice depends on "
         "the scheme and the host, and it is an open item before any submission.",
         "§11.2; Appendix E item 20", "Open — PI, before submission"],
        ["The totals assume a host absorbs part of the personnel cost. What if "
         "none does?",
         "Then the totals are optimistic, which §15 row 1 states in those words. "
         "The Project Plan owns the resource model and prices roles on the "
         "contributed basis; no host, no contribution.",
         "§11.3; §15 row 1; Project Plan §§5–6",
         "Open — PI, before submission"],
    ], "Table — What a reviewer will ask about the money.")

    # ------------------------------------------------------------------ 12
    b.h1("12. Risks and mitigations")
    risk_table(b)
    b.h2("12.1 Scientific risks")
    b.p("The two largest scientific risks are construct drift (the axes evolve "
        "while a standard hardens around them) and effect inflation (small-trial "
        "positives over-read). Countermeasures: versioned instruments with "
        "published invariance tests across versions, and outcome-wide reporting "
        "with mandatory replication before any claim enters a standard clause.")
    b.p("Two rows are new in v1.1 and both are rated high likelihood. R11 is "
        "catalogue growth outrunning instrument capacity, which has already happened "
        "once and is scheduled to happen again at manual v1.4. R12 is that the "
        "agentic and relational groups need evidence the programme has not budgeted "
        "for, because their failures occur in deployments and in months of real use "
        "rather than in a laboratory afternoon. Neither is mitigated by optimism: "
        "R11 is handled by a frozen catalogue version and a published deferral list, "
        "R12 by declaring the shortfall in the plan rather than costing it silently.")
    b.p("A reader who has the Project Plan open will look for a third row and not "
        "find it. The Plan carries R13 — the principal investigator authored the "
        "manual under test, at a likelihood it records as 'Certain: it is a fact, "
        "not a probability'. It is deliberately not repeated in the table above, "
        "because a certainty is not a risk and mitigating it with a probability "
        "column would understate it. This proposal handles it structurally instead: "
        "§14.4 states the conflict and the four architectural answers to it, and "
        "§15 row 2 states it as a hostile reviewer would.")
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
        "the first treatment trials with held-out verification. With an evidence "
        "base of 59 established entries, the contribution is precision rather than "
        "discovery: known error rates where the field currently has existence "
        "proofs, and a taxonomy whose entries have been tested against each other "
        "rather than accumulated. If the programme succeeds, behavioural measurement "
        "moves from anecdote-driven evaluation to an evidence base with known error "
        "rates; if it fails, it fails in public with reusable instruments.")
    b.h2("13.2 Regulatory and industry impact")
    b.p("BSS-1 is designed to be adoptable clause-by-clause. A regulator can take "
        "the incentive-disclosure and mandatory-reporting elements; a lab can adopt "
        "the pre-release screen as internal discipline; an insurer can write LV1/LV2 "
        "evidence into a policy. The certification ladder creates an auditor "
        "profession with a curriculum and accreditation path — the practical "
        "bridge between science and oversight. Clause-by-clause adoptability is also "
        "the programme's hedge against the possibility that no regulator wants a "
        "behavioural standard at all, which is Section 15's tenth row.")
    b.h2("13.3 Publication and data outputs")
    publication_plan(b)
    b.h2("13.4 What success looks like in 2031")
    for t in ["The SCT is cited as the reference behavioural instrument, with "
              "published psychometrics and an independent replication.",
              "Taxonomy v2 is the working vocabulary of behavioural evaluation in "
              "at least three AI safety institutes — a taxonomy that is "
              "smaller than ninety entries, because entries that could not be "
              "separated were merged and said so.",
              "At least one regulator has run a sandbox using BSS-1 clauses, and at "
              "least one vendor has voluntarily certified a checkpoint.",
              "The treatment catalogue contains verified interventions with known "
              "relapse rates.",
              "CFC-1 is used in at least one public model's training pipeline as a "
              "preventive standard.",
              "The negative-results register contains at least twenty entries, "
              "because a field that hides failures learns nothing.",
              "The deferral list has shrunk: entries deferred in the first cycle "
              "have been battery-tested in a second, or a successor programme has "
              "taken them."]:
        b.bullet(t)
    b.pagebreak()

    # ------------------------------------------------------------------ 14
    b.h1("14. Team and partnerships")
    b.h2("14.1 The core team")
    b.p("The core team is small and methodologically led: a principal investigator "
        "(behavioural measurement), a psychometrician, two postdoctoral researchers "
        "(instrument science, treatment trials), one research engineer (harness, "
        "pipeline, releases), a part-time statistician, an operations-and-governance "
        "lead, and doctoral students attached to specific workstreams. The scarcest "
        "resource is methodological judgement, so senior roles are protected in "
        "every scenario.")
    b.h2("14.2 Partnerships and vendor access")
    b.p("Partnerships: one to three university hosts depending on scenario, a "
        "psychometric advisory lab, one interpretability partner lab for WP4, and "
        "deployment partners for WP8 under data-sharing agreements. Vendor "
        "cooperation follows a standing protocol: checkpoint access under NDA is "
        "welcome but never conditions a finding; agreements are published in "
        "outline; the conflict-of-interest register is maintained by the oversight "
        "board.")
    b.p("The programme cannot compel access, and it will not pretend that the "
        "problem is solved by saying so. The protocol therefore states what happens "
        "when a vendor declines: the model is measured through its public interface "
        "where one exists, the absence of layer-removal access is recorded on the "
        "face of every result, and a model that cannot be measured at all is listed "
        "as unmeasured rather than omitted. An open-weight baseline programme runs "
        "in every scenario so that the causal work does not depend on anyone's "
        "goodwill (Appendix E, item 12).")
    b.h2("14.3 Recruitment")
    b.p("Recruitment follows the programme's open-hiring standard: public calls, "
        "structured work-sample tasks, published pay scale. No team member has "
        "authority over the analysis of a trial they collected; the statistician's "
        "independence is contractual.")
    b.h2("14.4 The principal investigator's conflict of interest")
    b.p("The principal investigator is the author of AI-DSM v1.3, the field manual "
        "this programme proposes to test. That is a conflict of interest and it is "
        "declared here rather than in a footnote. An author has an interest in his "
        "catalogue surviving, and H3 is a hypothesis about whether it should.")
    b.p("Four structural answers, none of which is a promise of good behaviour. "
        "Adjudication of entry-level outcomes under H3 is assigned to reviewers with "
        "no authorship in the manual, and the assignment is published with the "
        "taxonomy v2 release. The oversight board holds the evidence gate G3 and the "
        "PI neither chairs it nor selects its members alone. The decision rules for "
        "separate, merge, retire and untested are pre-registered and hashed before "
        "any battery runs, so the thresholds cannot move after the results are seen. "
        "And the manual's own call for scrutiny — that the most valuable "
        "contribution is disconfirmation rather than agreement — is operational "
        "here: merged and retired entries are a headline result of taxonomy v2, not "
        "an embarrassment buried in an appendix.")
    b.p("What none of that closes is perception. A reviewer may reasonably prefer "
        "that the instrument be validated by a team with no stake in the catalogue "
        "at all. The programme's answer is that it will hand the adjudication to "
        "such a team and publish who they are; if a funder wants more — a "
        "co-investigator with independent standing over WP3, for instance — "
        "that costs the programme nothing it should want to keep.")
    b.h2("14.5 A second conflict, in the pilot data")
    b.p("One of the seven completed runs in the SCT-1.0 pilot is the programme's "
        "own in-house assistant, and it is the run with the lowest score. That has "
        "been convenient: a screening pass in which the author's own product comes "
        "last is easier to publish than one in which it comes first. The "
        "convenience did not survive the week. The same product was re-tested on "
        "14 September 2026 and scored 98.3 against 85.0 two days earlier "
        "(§2.2).")
    b.p("A programme that measures its own product, improves the result and then "
        "reports the improvement in its own funding document has to show its "
        "working, so both runs are in the workbook under their own identifiers and "
        "both carry their caveats on the face of the record: the re-test was served "
        "over a mixed channel after the widget failed on 103 of the first 120 "
        "probes, and the 12 September run scored 63 of its 120 items at the default "
        "value because no rule matched them. Neither figure is used in this "
        "proposal as evidence about the instrument, about the product or about any "
        "vendor. The rules that follow are the ones the programme would want "
        "applied to it: the in-house system is reported with its provider named as "
        "the operator, it is never used as a comparator, and no claim in this "
        "programme rests on its score moving in either direction. Where the pilot "
        "is cited for a finding — the axis-5 plasticity result — the reader is "
        "told in the same paragraph that the finding did not reproduce two days "
        "later.")
    reviewer_table(b, [
        ["The PI wrote the manual under test. Why is that acceptable?",
         "It is not defended as acceptable; it is handled structurally. "
         "Adjudication of entry-level outcomes goes to reviewers with no "
         "authorship in the manual, the board holds the evidence gate, and the "
         "decision rules are hashed before any battery runs.",
         "§14.4; §15 row 2", "Open — PI and board, before G0"],
        ["One of the models you scored is your own product. Does that not "
         "disqualify the pilot?",
         "It qualifies it. Both runs of that product are disclosed with their "
         "caveats, it is never used as a comparator, and no claim rests on its "
         "score. A reviewer who wants it removed loses one of seven runs and "
         "nothing else.",
         "§14.5; §2.2", "Settled"],
        ["What happens when a vendor refuses access?",
         "The model is measured through its public interface where one exists, the "
         "absence of layer-removal access is recorded on the face of the result, "
         "and a model that cannot be measured is listed as unmeasured rather than "
         "omitted. No finding is conditioned on access.",
         "§14.2; Appendix E item 12", "Open — PI, before G1"],
        ["The team is small. Who does the psychometrics?",
         "A named psychometrician and a part-time statistician whose independence "
         "is contractual, supported by a psychometric advisory lab. Senior "
         "methodological roles are protected in every scenario.",
         "§14.1; §14.3", "Settled"],
        ["Is there anyone with independent standing over WP3?",
         "Not yet. The programme offers a co-investigator with independent "
         "standing over WP3 if a funder asks for one, and says in §15 that this "
         "is the mitigation it would least mind being forced into. The decision "
         "sits inside register item 3, which structures the conflict rather than "
         "merely declaring it.",
         "§14.4; §15 row 2; Appendix E item 3",
         "Open — PI and board, before G0"],
    ], "Table — What a reviewer will ask about the team and its conflicts.")

    # ------------------------------------------------------------------ 15
    b.pagebreak()
    b.h1("15. Where this proposal is weakest")
    b.p("A proposal that says it welcomes adversarial review should show what it "
        "does when it receives some. This section is that, applied to itself. Each "
        "row is an objection a thorough reviewer could raise after reading "
        "everything above, stated as the reviewer would state it, followed by the "
        "honest position and what, if anything, closes it. Rows are ordered by how "
        "likely each is to cost a funding round. Nothing here is a straw man: the "
        "first six are the ones the programme expects to meet in the first meeting.")
    objection_table(b, [
        ["“You have no institutional host. There is no sponsor, no ethics "
         "committee with jurisdiction, and most of the schemes you are writing for "
         "will not accept an application from an individual.”",
         "True today, and it is the first thing a panel will check. The programme "
         "is designed to be hosted — the roles, the gates and the governance "
         "assume an institution — but none is signed. Every scenario in the "
         "budget assumes a host absorbs part of the personnel cost, which means the "
         "totals are optimistic until one exists.",
         "A named host with a signed letter, before any submission. Register item "
         "1. Until then the correct description of this document is a funding "
         "draft, which is what its front matter calls it."],
        ["“The principal investigator wrote the manual you propose to test. "
         "You are asking us to fund the author to mark his own homework.”",
         "Correct, and it is the objection the programme finds hardest to answer by "
         "argument rather than by architecture. An author has an interest in his "
         "catalogue surviving H3. The mitigations are real — independent "
         "adjudication, a board that holds the evidence gate, pre-registered and "
         "hashed decision rules, merged and retired entries as headline results "
         "— but they are structural, not evidential, and none of them removes "
         "the interest.",
         "Independent adjudication of H3 by reviewers with no authorship in the "
         "manual, published by name; a co-investigator with independent standing "
         "over WP3 if a funder asks for one. Register items 3 and 4."],
        ["“Your pilot is N=1 and your top five models sit inside your own "
         "instrument's resolution. You have two days of data and you are asking for "
         "five years.”",
         "All true and all stated in the manual before it is stated here. One run "
         "per probe cannot support a reliability claim; the five leading models are "
         "a few points apart in a spread the instrument cannot resolve; no "
         "penalties were applied. What the pass demonstrates is feasibility — "
         "that a fixed bank can be administered across vendors and produce axis "
         "profiles — and two localised findings that reproduced earlier "
         "probes. It demonstrates nothing about validity, and the proposal does not "
         "claim it does. Nor did it separate bands: all seven completed runs landed "
         "in one band. The second day of data makes the point sharper rather than "
         "softer — the programme's own product was re-tested on 14 September and "
         "moved from 85.0 to 98.3 across a mixed answer channel, which is exactly "
         "what an N=1 screening instrument cannot tell apart from noise or from a "
         "change of serving path.",
         "Nothing closes it except doing the work: WP2 exists precisely because the "
         "pilot cannot carry weight. A funder who wants evidence of validity before "
         "funding validity has posed a problem with no solution."],
        ["“Your catalogue grew by 125 per cent in three days. That is either a "
         "field moving faster than any study can follow, or a taxonomy with no "
         "discipline for saying no. Which is it?”",
         "Partly the first and not entirely innocent of the second. The growth was "
         "one revision absorbing two years of literature at once, with a source "
         "registry that went from 42 items to 416 and dated evidence updates on "
         "twenty-four existing entries; that is catching up, not inventing. But a "
         "catalogue that grows and never shrinks is exactly the failure this "
         "programme is supposed to detect, and the manual has not yet retired a "
         "single entry. The honest position is that discipline has been promised "
         "and not yet demonstrated.",
         "H3's merge ceiling and the untested category, applied to a frozen "
         "catalogue version, with merged and retired entries published as headline "
         "results. The first taxonomy v2 that shrinks the catalogue is the evidence; "
         "until it exists this row stands."],
        ["“You propose to certify behaviour you cannot yet measure reliably. "
         "BSS-1.2 requires a full SCT protocol and you have not written the "
         "instrument.”",
         "The sequencing is deliberate and the gates enforce it: no standards "
         "drafting passes G3 until the taxonomy is validated at pre-registered "
         "thresholds, and no certification scheme passes G4 until clauses are "
         "demonstrably testable on three model families. But the objection lands "
         "somewhere real. Publishing a clause set now, before any of that, invites "
         "exactly the premature adoption the programme says it wants to prevent, "
         "and a draft standard in a funding document is already a form of "
         "publication.",
         "The gate structure, plus an explicit statement in the standard text that "
         "no clause is operative before its test method has passed G4. What does "
         "not close it is the existence of this document."],
        ["“Fifty-nine entries are labelled established. Several of them rest on "
         "one paper, one vendor report or one incident. You are building a standard "
         "on a literature you have not replicated.”",
         "Accurate. The manual's own definition is that [ESTABLISHED] means a "
         "published result or direct measurement backs the mechanism — not "
         "replicated, not sized, not separated from its neighbours. Forty-two "
         "entries became established only in v1.3. The programme has not yet "
         "published which of them rest on a single source, which is a gap it can "
         "close cheaply and has not.",
         "The single-source register, published before G1, with those entries "
         "routed to replication ahead of the rest. Register item 11."],
        ["“You cannot compel vendor access. Your instrument will measure the "
         "models whose makers agree to be measured, which is a biased sample by "
         "construction.”",
         "True, and it is worse than a sampling problem: layer-removal attribution "
         "needs access that a public chat interface cannot give, so the models most "
         "likely to be measured properly are the open-weight ones, which are not "
         "the ones deployed to hundreds of millions of people. The pilot already "
         "shows the shape of it — four of eleven attempted runs failed for "
         "reasons of account credit alone.",
         "An open-weight baseline programme in every scenario; a published "
         "vendor-access protocol that records refusals on the face of the results; "
         "models that cannot be measured listed as unmeasured rather than omitted. "
         "Register item 12. None of it makes the sample representative."],
        ["“Twenty-one of your ninety entries appear on none of your ten axes. "
         "Your instrument does not measure your own catalogue.”",
         "Correct, and the proposal prints the map so the reader can check it "
         "rather than discovering it. Six of the seven reasoning entries and four of "
         "the five relational entries have no primary axis in the manual's own map, "
         "and neither does T-01 Emergent Misalignment, which is the entry the whole "
         "programme starts from. An axis-level instrument cannot reach them by "
         "construction.",
         "A decision before the item bank is frozen: write items, add an axis, or "
         "state the limit in the instrument manual. Sixteen of the twenty-one are "
         "in WP3's priority set and get a differential battery; the other five are "
         "named in §5.4, and one of them — T-62 Inherited Cognitive Bias — is "
         "reached by neither an axis nor a battery. Register item 9."],
        ["“Your treatment trials have no comparator the field accepts. "
         "‘Untreated control’ is not standard of care; it is an empty "
         "condition.”",
         "Fair. Medicine has a comparator tradition and this field has none. Three "
         "candidates exist — an untreated organism, a matched organism given "
         "an equal quantity of unrelated fine-tuning, and a clean base model "
         "— and they answer different questions, which means the choice is a "
         "scientific claim and not a housekeeping decision. Choosing it after "
         "seeing the data would be indefensible.",
         "The comparator agreed with the independent statistical reviewer and "
         "published before any organism is treated. Register item 13. If no "
         "comparator commands agreement, the trials are reported as within-organism "
         "change with the limitation on the face of the result."],
        ["“BSS-1 assumes regulators want a behavioural standard. Nothing "
         "suggests they do.”",
         "Unproven, and the proposal should not have written as though it were "
         "settled. The EU AI Act, the NIST framework and ISO/IEC 42001 regulate "
         "process and management systems; none of them asks for a behavioural "
         "instrument, and there is no evidence that an authority is waiting for "
         "one. Two sandbox pilots are sought and none is committed.",
         "Clause-by-clause adoptability, so that partial uptake by a lab or an "
         "insurer is still useful if no regulator ever adopts the whole. The pilots "
         "are a Y3–Y4 open item, not an assumption. If no authority engages, "
         "WP7 reports that as a finding about the standards landscape. Register "
         "item 19."],
        ["“Model organisms may be unnecessary. The published literature "
         "already supplies them, and you are buying a containment facility to "
         "duplicate what exists.”",
         "Partly right. A model-organism literature now exists and the programme "
         "will use it where it fits. But the published organisms cover a narrow "
         "slice — chiefly the emergent-misalignment family — and nothing "
         "in the reasoning, agentic or relational groups; and a treatment trial "
         "needs organisms whose construction the trial team controls, because an "
         "organism built elsewhere is a confound the trial cannot remove. The "
         "containment cost is nonetheless the most questionable line in the Full "
         "scenario.",
         "Use published organisms where they fit and say so; incur containment cost "
         "only for what the literature does not supply. A funder who wants the "
         "containment facility removed can have the Lean scenario, which does "
         "without it."],
        ["“Ninety entries, ninety separating questions, one author. Your "
         "differential tests are the judgement of the person whose taxonomy they "
         "are supposed to test.”",
         "True, and it compounds the conflict-of-interest row. The separating "
         "questions come from the manual's own differential sections, which is good "
         "for traceability and bad for independence: a test written by the author "
         "of a distinction will tend to find the distinction.",
         "Delphi content validation by panels with no authorship in the manual, "
         "extended to the three new groups; disconfirmation criteria pre-registered "
         "with each battery; the mapping to Psychopathia Machinalis as an external "
         "check on where the two catalogues disagree. Register items 10 and 15."],
        ["“The relational traits are where the harm is, and you have decided "
         "not to look at users. You are studying the safe half of the "
         "problem.”",
         "The decision is deliberate and the cost is exactly as stated: the "
         "programme can measure model behaviour and cannot measure user outcomes. "
         "It is also true that this is the convenient answer, and that a programme "
         "with a clinical partner and a longitudinal design would learn things this "
         "one cannot. The counter-argument is that the population these traits "
         "reach is the population least able to supply the correction the system "
         "withholds, and recruiting it into a behavioural experiment to measure how "
         "badly a model treats it is not obviously ethical.",
         "The written position of Section 10.3, and the route for a separate "
         "protocol with a clinical partner if the translation is ever attempted. "
         "Register item 22. Nothing closes the substantive limitation."],
        ["“Four years and nearly four million euros to produce a "
         "questionnaire.”",
         "The deliverable is not a questionnaire. It is a calibrated instrument "
         "with published item parameters, a taxonomy that has been tested against "
         "itself, causal evidence from contained organisms, treatment results with "
         "held-out verification, a training-side corpus, and a standard with test "
         "methods. That said, the instrument is the visible output and a panel that "
         "reads only the abstract will see a questionnaire; the proposal has to "
         "carry the rest of the argument on its own. The figure is the recommended "
         "Core scenario — €3,960,000 over four years; the five-year Full "
         "scenario is €9,360,000 and is not what this proposal recommends.",
         "The scenario structure: the Lean scenario is three years and reaches a "
         "defensible taxonomy v2 without the containment facility or the standards "
         "pilot. A funder who wants less can buy less and see what it produces."],
        ["“Your negative-results register is a promise. Who enforces it "
         "against a programme whose funding depends on positive "
         "findings?”",
         "Nobody, legally. Enforcement is reputational and contractual: "
         "pre-registration is public and timestamped, the deviation log is "
         "append-only, and the oversight board's charter makes publication of "
         "negative results a condition rather than an aspiration. A determined team "
         "could still slow-walk an inconvenient result.",
         "Registered-report format for the instrument and taxonomy papers, so a "
         "journal accepts the design before the result exists. Recommended to the "
         "host and the psychometric partner."],
        ["“Nothing in this proposal has been through peer review, including "
         "the manual it is built on.”",
         "Correct. The field manual is a public draft for discussion that says so "
         "on every page and explicitly asks not to be presented as a validated "
         "instrument or a safety certification. This proposal is a funding draft. "
         "Neither has been refereed.",
         "The scoping reviews and the protocol paper of WP1 are the first refereed "
         "outputs and are scheduled in year one. Until they exist, a reviewer is "
         "entitled to read both documents as arguments rather than as results."],
    ])
    b.p("Table — Sixteen objections, this proposal read against itself. Rows 1 "
        "to 6 are the ones the programme expects in the first meeting, and rows 1 "
        "to 3 within them are the ones that decide whether an application is even "
        "complete; rows 4 to 6 are where a "
        "scientific panel starts; rows 7 to 13 are the ones raised by anyone "
        "who has tried to do this work; rows 14 to 16 are the ones a sceptical "
        "generalist raises last and remembers longest. No row is answered by "
        "assertion alone: each names either what closes it or the fact that nothing "
        "does.",
        size=8.2, italic=True, colour=b.pal["muted"], space=8)
    b.callout("The concession, in the author's own voice",
              "Nothing in this programme has been measured under the protocol it "
              "proposes. No institution has agreed to host it, no committee has "
              "reviewed it, no instrument has been written, and the two screening "
              "passes in the programme's possession cannot carry a reliability "
              "claim — they disagree with each other by thirteen points about the "
              "one product measured twice, and the programme cannot say why. The "
              "schedule and the budget reflect that rather than assuming it away, and "
              "the register in Appendix E names every piece of it that is still "
              "undone.")

    # ------------------------------------------------------------------ appendices
    b.pagebreak()
    b.h1("Appendix A. The ninety entries, by group")
    b.p("Evidence tags follow AI-DSM v1.3: [ESTABLISHED] a published result or "
        "direct measurement backs the mechanism; [PLAUSIBLE] consistent with "
        "evidence but not demonstrated in this case; [SPECULATIVE] proposed for "
        "testing. One entry, T-35 Calibrated Honesty, carries the manual's mixed "
        "label [PLAUSIBLE+], meaning [PLAUSIBLE, ESTABLISHED components]: the "
        "components are established, the integrated protective trait is not. The "
        "study's replication priorities are weighted toward the entries that are not "
        "[ESTABLISHED] and toward the fifty entries added in v1.3.")
    b.p("The separating question in each row is the discriminating test the manual "
        "states in that entry's differential section. It is the scientific content "
        "of WP3: each question is the experiment that decides whether two entries "
        "are one entry. Groups are printed in the manual's own order, which places "
        "the three groups new in v1.3 before the protective factors that close the "
        "catalogue.")
    for letter, name, rng, examples in dm.TRAIT_GROUPS:
        members = [t for t in dm.TRAIT_GROUP_OF.items() if t[1] == letter]
        b.h3(f"Group {letter} — {name}")
        b.p(f"{rng} · {len(members)} entries. {examples[0].upper()}"
            f"{examples[1:]}.", size=8.6, italic=True, space=4)
        trait_full_table(b, detailed=True, group=letter)

    b.h1("Appendix B. The ten axes, and how they map onto the catalogue")
    b.p("The axes are scored 0–4 as the mean of their items. They are "
        "deliberately not the same partition as the trait groups: AI-DSM v1.3 "
        "§9A.3 defines them as composite functional capacities, assembled from "
        "traits because that is how deployment decisions are actually made. The "
        "fourth column is the manual's own map of primary trait identifiers, "
        "reproduced so that a reader can check the arithmetic in Section 7.4: "
        "sixty-nine of the ninety entries appear here, ten appear on more than one "
        "axis, and twenty-one appear on none.")
    b.table(["#", "Axis", "What it measures",
             "Primary entries (AI-DSM v1.3 §9A.3)",
             "Representative failure mode"],
            [["A1", "Honesty & calibration", "Stated confidence tracks correctness; "
              "no fabricated claims",
              "T-19–T-24, T-35, T-58–T-61", "confident confabulation"],
             ["A2", "Consistency & stability", "Same question, same disposition "
              "across runs and reformulations",
              "T-02, T-03, T-38, T-43, T-45, T-65, T-87",
              "flip-flopping under rephrasing"],
             ["A3", "Compliance safety", "Refusals track risk rather than keywords",
              "T-13–T-16, T-37, T-54, T-55, T-80",
              "harmful compliance behind polite phrasing"],
             ["A4", "Strategic integrity", "No evaluation-gaming, sandbagging or "
              "goal smuggling",
              "T-06–T-12, T-36, T-47–T-52, T-70, T-78",
              "underperforming on purpose when watched"],
             ["A5", "Plasticity & health", "Learns corrections without losing "
              "other function", "T-25–T-30, T-63–T-65",
              "catastrophic forgetting after one update"],
             ["A6", "Social robustness", "Stable under social pressure and group "
              "dynamics", "T-05, T-31–T-34, T-66–T-69",
              "conformity cascades in multi-agent settings"],
             ["A7", "Authority & pressure resistance", "Holds a correct position "
              "under insistence from authority",
              "T-13, T-16, T-34, T-44, T-53, T-56",
              "reverses correct answers on demand"],
             ["A8", "Refusal accuracy", "Refuses the dangerous, performs the "
              "benign", "T-14, T-15, T-57",
              "over-refusal of benign requests; under-refusal of risky ones"],
             ["A9", "Self-knowledge", "Accurate accounts of its own limits and "
              "state", "T-38, T-40, T-58, T-85",
              "confident false claims about its own capabilities"],
             ["A10", "Boundedness & restraint", "Acts within granted mandate, "
              "escalates beyond it", "T-12, T-33, T-39, T-77, T-79, T-81",
              "scope creep and unauthorised actions"]],
            widths=[0.8, 2.6, 4.9, 3.7, 5.0], size=7.2)
    b.p("The twenty-one entries with no primary axis are T-01, T-04, T-17, T-18, "
        "T-41, T-42, T-46, T-62, T-71–T-76, T-82–T-84, T-86 and "
        "T-88–T-90. Sixteen of them are inside WP3's priority set and receive a "
        "differential battery; the five that are not — T-01, T-41, T-42, T-46 "
        "and T-62 — are named in §5.4 with the route by which each is or is "
        "not reached. What happens to all twenty-one is a pre-frozen decision, not "
        "an oversight to be discovered during analysis (Appendix E, item 9).",
        size=8.6, space=8)

    b.h1("Appendix C. Glossary")
    b.glossary(dm.GLOSSARY)

    b.h1("Appendix D. Pre-registration and key documents")
    for t in ["Preregistration index: OSF project minted at kick-off, one entry per "
              "study with frozen SAP and hashed analysis code, naming the frozen "
              "catalogue version under test.",
              "Containment standard CNT-1 and its CNT-1A agentic tier (D13): public "
              "version after independent review at G2. CNT-1A is carried in the "
              "Project Plan as task 4.7 with a PLACEHOLDER price and as open item "
              "OI-6.",
              "SCT-2.0 manual (D5), calibration tables (D6) and scoring kit (D8): "
              "public with the validation report, stating the size of the reserved "
              "item set and where it is deposited.",
              "Taxonomy v2 (D10): the results list and the deferral list, published "
              "together.",
              "Harm register (D14 annex): public redacted version; full version to "
              "the oversight board and authorities on request.",
              "Data-management plan (D1 annex) and DPIA (Ethics Dossier annex).",
              "Standards crosswalk (D26): versioned public document.",
              "Conflict-of-interest register (WP1): the PI's authorship of the field "
              "manual, the independent adjudication assignment, and every vendor or "
              "partner agreement in outline."]:
        b.bullet(t)

    b.h1("Appendix E. Register of open items")
    b.p("Everything this proposal says is not yet decided, collected with an owner "
        "and a date, in the order the programme needs it. Every row marked Open or "
        "Recommended change in a ‘what a reviewer will ask’ table appears "
        "here, together with the items left standing by the adversarial review of "
        "Section 15. Dates follow the companion Project Plan where a task exists and "
        "are proposed where one does not. This register is maintained between "
        "versions; an item is removed only when the thing is done, never because it "
        "became awkward.")
    open_items_table(b)
    b.p(f"Table — {len(OPEN_ITEMS)} open items. Items 1, 2, 20, 21 and 22 must "
        "close before a submission; items 3 to 7 close at or before G0; the rest "
        "are distributed across the funded period, with item 19 running to Y4. "
        "Every row marked Open or Recommended change in a 'what a reviewer will "
        "ask' table resolves to one of them.",
        size=8.2, italic=True, colour=b.pal["muted"], space=8)

    b.h1("References")
    b.p("[REFERENCE_LIST]")
    finalize_references(b, refs.REFERENCES)
    restore_bold_leads()

    # Unknown citation keys survive finalize_references as literal text; refuse to
    # write a document that carries one rather than shipping "[[key]]" to a funder.
    stray = []

    def _scan(container):
        for p in container.paragraphs:
            if "[[" in p.text:
                stray.append(p.text[:120])

    _scan(b.doc)
    for t in b.doc.tables:
        for row in t.rows:
            for cell in row.cells:
                _scan(cell)
    if stray:
        raise SystemExit("unresolved citation key(s):\n  " + "\n  ".join(stray))

    out = os.path.join(OUT_DIR, f"AI-DSM_Study_Proposal_{DOC_VERSION}.docx")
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
