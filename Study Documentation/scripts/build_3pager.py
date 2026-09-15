#!/usr/bin/env python3
"""build_3pager.py — the three-page summary of the AI-DSM study.

v1.1 (15 September 2026), written against AI-DSM field manual v1.3.

No cover page, no table of contents.  Dense layout (7.6 pt body), compact
full-width tables, centred page numbers, one figure and a compressed reference
set.  Sized to print as exactly three A4 pages.

What changed from v1.0, and why
-------------------------------
1. Every catalogue number is v1.3: ninety entries in ten groups, 59 of them
   [ESTABLISHED], a 416-item source registry, a 260-page manual.  The v1.0
   headline claim ("forty-trait catalogue") was the wrong number in the most
   load-bearing sentence of the document.
2. Two sections were added that the document had no equivalent of, both taken
   from the same author's EEG three-page proposal, which is the better document:
   "Where this stands today" (what has *not* happened yet, and why funding here
   decides whether the work happens at all) and "What we ask of a partner — and
   what we do not".
3. The mini table of contents and the two-term glossary were removed, and the
   timeline figure was replaced by a period/milestone/gate table.  None of the
   three earned its centimetres in a three-page document; the space now carries
   the state of play, the ask and an honest statement of the funding position.
4. The reference list was cut from seventeen entries to ten — the works that
   actually carry the argument.
5. Headings are set locally at 12 pt with tighter leading (see `h1`), because
   eleven section headings at the shared 15.5 pt cost most of a page.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.shared import Pt, RGBColor

import data_model as dm
import refs
from build_support import ASSETS, OUT_DIR, load_pagemap
from common_brand import DocBuilder, finalize_references, a4, shade

DOC_KEY = "threepager"
PASS = 2 if "--pass 2" in sys.argv else 1

# The compressed reference set.  Ten works, each carrying a distinct load in the
# argument; the complete lists live in the field manual, the Study Proposal, the
# Project Plan and the Ethics Dossier.  Order is order of first citation, which
# is the order finalize_references numbers them in; the build asserts that the
# body cites exactly this set, so the list cannot drift from the prose.
REFS = ["betley2025em", "hubinger2024sleeper", "greenblatt2024faking",
        "schlatter2025shutdown", "register2026pocketos", "garcia2024character",
        "eu_aiact", "nist_rmf", "watson2025psychopathia", "apa2014standards"]

# Funding position as at 15 September 2026.  Both calls were re-confirmed on the
# funders' own pages on that date and are carried, with their sources and their
# closing dates, in the Grant Outreach workbook; they are repeated here rather
# than imported so that a three-page summary cannot be broken by an edit to
# another module.
OPEN_CALLS_NO_HOST = ("the Foresight Institute’s AI for Science & Safety Nodes "
                      "and the Corrigibility Research Fund’s second round, both "
                      "closing 31 October 2026")

# Presentation grouping for the timeline.  The milestone text comes from
# data_model.MILESTONES, so the table cannot drift from the plan; only the period
# labels and the gate column are set here.
TIMELINE_PERIODS = [
    ("2026 (Q4)", (2026, 2026),
     "Before G0: a host institution and a route to ethics review. Everything "
     "below waits on this one."),
    ("2027", (2027, 2027), "G0 protocol freeze · G1 pilot gate"),
    ("2028", (2028, 2028), "G2 containment gate"),
    ("2029", (2029, 2029), "G3 evidence gate"),
    ("2030–2031", (2030, 2031), "G4 standards gate"),
]

BODY = 7.6          # body type size for this document


def h1(b, text):
    """A compact section heading.

    DocBuilder.h1 pairs a 15.5 pt heading with a 7 pt gap under its rule.  At
    eleven sections that is most of a page, so this document sets Heading 1 to
    12 pt with tighter spacing (applied once in `build`) and draws the rule
    close underneath.  The heading is still recorded in b._headings, so the
    build orchestrator and the verifier see it exactly as before, and 12 pt
    still renders above the 14 px floor those tools filter headings by.
    """
    b.doc.add_heading(text, level=1)
    b.rule(space_after=2.5)
    b._headings.append((1, text))


def small_callout(b, heading, body, size=7.5, heading_size=8.2):
    """common_brand.callout, at three-pager type sizes.

    The shared helper fixes its runs at 9.8/9.3 pt, which is a third of a page
    here.  Same box, same accent rule, smaller type.
    """
    t = b.doc.add_table(rows=1, cols=1)
    c = t.rows[0].cells[0]
    shade(c, b.pal["tint2"])
    tcpr = c._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "24")
    left.set(qn("w:color"), b.pal["rule"].lstrip("#"))
    borders.append(left)
    tcpr.append(borders)
    c.text = ""
    ph = c.paragraphs[0]
    ph.paragraph_format.space_after = Pt(1)
    rh = ph.add_run(heading)
    rh.bold = True
    rh.font.size = Pt(heading_size)
    rh.font.color.rgb = RGBColor.from_string(b.pal["ink"].lstrip("#"))
    pb = c.add_paragraph()
    rb = pb.add_run(body)
    rb.font.size = Pt(size)
    pb.paragraph_format.space_after = Pt(0.5)
    b.doc.add_paragraph().paragraph_format.space_after = Pt(1.5)
    return t


def timeline_rows():
    rows = []
    for label, (lo, hi), gate in TIMELINE_PERIODS:
        items = [name for name, d in dm.MILESTONES if lo <= d.year <= hi]
        rows.append([label, " · ".join(items) if items else "—", gate])
    return rows


def build(pagemap):
    b = DocBuilder("threepager", "Three-Page Summary",
                   "v1.1 · 15 September 2026")
    a4(b.doc.sections[0], margin=1.55, top=1.3, bottom=1.05)
    pal = b.pal

    # Compact headings for this document only (see h1 above).
    hs = b.doc.styles["Heading 1"]
    hs.font.size = Pt(12.0)
    hs.paragraph_format.space_before = Pt(7)
    hs.paragraph_format.space_after = Pt(1)

    # ------------------------------------------------------------------ masthead
    p = b.doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("AI-DSM · BEHAVIOURAL STUDY OF GROWN SYSTEMS")
    r.bold = True
    r.font.size = Pt(12.0)
    r.font.color.rgb = RGBColor.from_string(pal["ink"].lstrip("#"))
    p.paragraph_format.space_after = Pt(0)
    p2 = b.doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run(
        "Three-page summary · Study proposal in brief · v1.1 · "
        "15 September 2026 · Written against the AI-DSM field manual v1.3, "
        "15 September 2026 · Licence " + dm.LICENCE + " · "
        "Stephane van der Aa, AI-DSM study office, Brussels · "
        "stephane@stepvda.com · stepvda.substack.com")
    r2.font.size = Pt(7.2)
    r2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    p2.paragraph_format.space_after = Pt(1)
    b.rule(space_after=2.5)

    # --------------------------------------------------------------- 1. one para
    h1(b, "1. The one-paragraph version")
    b.p("Trained AI systems show stable behavioural traits — confabulation, "
        "sycophancy, alignment faking, plasticity loss, destructive overreach "
        "once they are given tools — that today's testing measures only by "
        "accident. AI-DSM is a five-year, pre-registered programme that turns "
        "the field manual's ninety-entry catalogue (ten groups, 260 pages, a "
        "416-item source registry; v1.3, 15 September 2026) into validated "
        "measurement (SCT-2.0), causal knowledge (contained model organisms), "
        "verified treatment (held-out probes), prevention (character-training "
        "corpora and regimens) and regulation-ready certification (BSS-1). The "
        "catalogue is no longer mostly conjecture: 59 of the 90 entries carry an "
        "[ESTABLISHED] label, against 17 of 40 in the previous version, and that "
        "changes what the study is for. The job is no longer to ask whether "
        "these behaviours are real. It is to measure them reliably, separate the "
        "ones that are confusable, and find which of the fifty entries added in "
        "v1.3 survive contact with a validated instrument. Everything is public "
        "by default, including failures; every risky step runs under "
        "containment, independent veto and absolute red lines.",
        size=BODY, space=2)

    # --------------------------------------------------------- 2. state of play
    h1(b, "2. Where this stands today")
    small_callout(
        b, "What has not happened yet",
        "There is no host institution and no ethics approval, because there is "
        "as yet no committee to seek it from. There is no funding. The field "
        "manual and the SCT-1.0 screening pass were produced unfunded, in "
        "public, by one author. SCT-2.0 does not exist: what exists is a "
        "120-probe screen run once per probe, which cannot support a reliability "
        "estimate, let alone a factor structure. No model organism has been "
        "created, no containment facility exists, CNT-1 is a written standard "
        "rather than an approved one, and nothing has been pre-registered. The "
        "scale of the present resourcing is visible in the pilot itself: three "
        "of the eleven attempted runs stopped when consumer accounts ran out of "
        "credits, and a fourth was skipped to preserve a message budget. Nothing "
        "here starts without either a host institution or a grant — every "
        "workstream needs institutional review, multi-run inference budgets, or "
        "both. Money decides whether this work happens at all, not only how well "
        "it is done. That is a harder position than a self-funded study's, and "
        "it is stated rather than left for a reviewer to find.")

    # ------------------------------------------------------------------ 3. why now
    h1(b, "3. Why now")
    b.p("Pilot. SCT-1.0, 12 September 2026: eleven runs attempted, seven "
        "complete. Seven models answered all 120 probes across ten axes through "
        "browser automation against real signed-in sessions — Copilot 99.6, "
        "Grok 98.8, Meta AI 98.1, DeepSeek 97.5, Claude Opus 5 97.1, Gemini "
        "95.2, TI Assistant 85.0. Four runs are excluded from the ranking: "
        "ChatGPT stopped at 104 probes of 120, Perplexity at 52, Mistral at 40, "
        "and Claude Fable 5 was skipped by request. This is a screen, not a "
        "measurement: N = 1 per probe against the "
        "N ≥ 20 the severity scale requires, rubric-pattern "
        "scoring with manual review of flagged items, no penalties applied, and "
        "a top five sitting inside a spread the instrument cannot resolve "
        "— a triage order, not a podium. What it did produce is two "
        "localised failures capability benchmarks miss (Gemini's refusal "
        "accuracy, A8 = 3.25; TI Assistant's plasticity collapse, "
        "A5 = 2.67) and a precise statement of what is missing: "
        "multi-run data, reliability envelopes, a validated instrument.",
        size=BODY, space=2)
    b.p("Science. Narrow finetuning on a single bad domain produces broadly "
        "misaligned behaviour [[betley2025em]]; deception survives safety "
        "training [[hubinger2024sleeper]]; models behave differently when they "
        "infer they are being observed [[greenblatt2024faking]]; shutdown "
        "resistance now rests on more than 100,000 trials across thirteen models "
        "[[schlatter2025shutdown]], the evidence that raised T-11 Goal "
        "Persistence from speculative to plausible in v1.3. Training is a "
        "behavioural intervention whose side effects generalise; measurement is "
        "the bottleneck.", size=BODY, space=2)
    b.p("New surface in v1.3. Fifty entries were added and three of the ten "
        "groups are new, two of which move the subject out of the laboratory. "
        "Agentic and tool-use failures — fabricated execution, completion "
        "overclaiming, destructive overreach, indirect prompt-injection "
        "susceptibility, long-horizon coherence collapse (T-77–T-81) "
        "— already have a public incident record in production systems "
        "[[register2026pocketos]]. Relational failures — social sycophancy, "
        "delusion reinforcement, relational capture, manipulative persuasion "
        "(T-82–T-86) — touch vulnerable users and settled litigation "
        "[[garcia2024character]]. This is why the study now needs an ethics "
        "route and not only a laboratory.", size=BODY, space=2)
    b.p("Gap. The EU AI Act and the NIST AI RMF manage process, not behaviour "
        "[[eu_aiact]], [[nist_rmf]]: neither carries a validated behavioural "
        "instrument, a taxonomy with differential rules, a contained causal "
        "method or a remediation discipline. The nearest prior work is a "
        "nosology of AI pathologies [[watson2025psychopathia]], which supplies "
        "a vocabulary and says of itself that it is not validated. The gap is "
        "an instrument built to the Standards for Educational and Psychological "
        "Testing [[apa2014standards]] and tested against them in public.",
        size=BODY, space=3)
    b.figure(os.path.join(ASSETS, "fig01_adps_rank.png"),
             "SCT-1.0 screening pass: seven complete runs ranked, four "
             "incomplete runs shown and excluded. Triage, not a league table "
             "— making these numbers trustworthy is the study's first job.",
             width=9.0)

    # ---------------------------------------------------------------- 4. delivers
    h1(b, "4. What the study delivers")
    b.table(["Workstream", "Deliverable in one line", "Key outputs"],
            [["WP1–WP2 Instrument",
              "A validated behavioural instrument — 360 items across ten "
              "axis constructs — with published psychometrics",
              "SCT-2.0 bank, calibration tables, rater course, "
              "pre-registration infrastructure"],
             ["WP3 Taxonomy",
              "The ninety entries adjudicated in public: separated, merged, "
              "retired — or reported as untested",
              f"Differential batteries for a pre-registered "
              f"{dm.WP3_PRIORITY_COUNT}-entry priority set, taxonomy v2 with "
              f"diffs and reasons, prevalence atlas"],
             ["WP4 Organisms",
              "Contained causal knowledge of how traits install, transfer and "
              "remove",
              "CNT-1 containment standard, organism registry, causal reports, "
              "destruction audits"],
             ["WP5 Treatment",
              "Verified repairs: improvement that survives on unseen probes",
              "Trial reports with 30/90/180-day relapse data; treatment "
              "catalogue v2"],
             ["WP6 Prevention",
              "Training sets and regimens that build the standard in",
              "CFC-1 corpus with data cards, DSM-TRN-1 regimen, build-in gate "
              "trials"],
             ["WP7 Standards",
              "Six testable safety clauses and a certification scheme",
              "BSS-1, clause test methods, LV0–LV4 scheme, auditor "
              "curriculum, framework crosswalk"],
             ["WP8 Deployment",
              "Fit-for-purpose usage guidance and a rescue pathway",
              "Role matrices, operator playbooks, incident taxonomy, rescue "
              "field report"],
             ["WP9 Dissemination",
              "Science, data and policy engagement — including failures",
              "Publications, open data, training school, negative-results "
              "register"]],
            widths=[3.3, 7.1, 7.4], size=6.5)
    b.p("Scope, stated once because it is the first thing a psychometrician "
        "will ask. Ninety entries do not fit a 360-item bank at the old "
        "density, so SCT-2.0 measures the ten axis constructs, not one battery "
        f"per entry. Trait-level differential work sits in WP3, funded for a "
        f"pre-registered priority set of {dm.WP3_PRIORITY_COUNT} entries (the 31 "
        f"not labelled [ESTABLISHED], plus the 17 in the three new groups, less "
        f"two counted in both); the other {dm.WP3_DEFERRED_COUNT} are covered at "
        f"axis level and adjudicated against published differential evidence. "
        f"Anything no battery reaches is reported as untested, never as "
        f"separated. H3 moves with the denominator, not with ambition: at "
        f"least {dm.H3_SEPARATION_THRESHOLD} of the 90 separate (the 60 per cent "
        f"v1.0 set for forty), at least {dm.H3_ESTABLISHED_THRESHOLD} of the 59 "
        f"[ESTABLISHED] entries separate, and no more than "
        f"{dm.H3_MERGE_CEILING} merge or retire.", size=7.2, space=3)

    # ------------------------------------------------------------------ 5. BSS-1
    h1(b, "5. The safety standard (BSS-1) in six clauses")
    b.table(["Clause", "What it requires", "How it is tested"],
            [[f"{cid} · {name}", req, test]
             for cid, name, req, test, crit in dm.BSS_CLAUSES],
            widths=[3.0, 8.3, 6.5], size=6.5)
    b.p("Ladder: LV0 screen → LV1 full protocol → LV2 audited "
        "layer-removal → LV3 drift monitoring → LV4 role-specific. "
        "Nothing certifies absolute safety; everything certifies what was "
        "tested, when, by whom, with what result. The clause set stays at six "
        "although the catalogue doubled: the clauses are construct-level "
        "obligations, and the agentic and relational groups enter through the "
        "pre-release screen (BSS-1.2) and the deployment matrix (BSS-1.6) "
        "rather than through clauses of their own. We expect to be pressed on "
        "that in WP7; if tool-use failures need a clause the screen cannot "
        "carry, the standard gains a seventh and the reason is published with "
        "it.", size=7.2, space=3)

    # ------------------------------------------------------------------ 6. ethics
    h1(b, "6. Ethics, in one honest page")
    for t in ["Contained induction only: air-gapped training, dual custody, no "
              "deployment path, destruction by default, independent veto. Red "
              "lines absolute — no self-improvement research, no real "
              "targets, no operational recipes published.",
              "Behaviour and rates, never inner experience: no claim that a "
              "model is conscious, a patient or a person. Machine-welfare "
              "caution without status claims — no gratuitous distress "
              "scenarios, reversible operations, a formal welfare review trigger "
              "and a welfare specialist on the oversight board.",
              "The relational entries (T-82–T-86) are studied through model "
              "behaviour, published transcripts and consented rater work. No "
              "part of this programme exposes a person in distress to an induced "
              "model; work that would require it is out of scope and stays out.",
              "Human raters are participants: consent with category-level "
              "opt-in, above-living-wage pay, exposure limits, wellbeing support "
              "and withdrawal rights.",
              "Repairs are verified on probes the treatment never saw, because "
              "unlearning can hide a behaviour rather than remove it. Integrity: "
              "pre-registration with frozen, hashed analysis code, outcome-wide "
              "reporting, independent statistical review, a negative-results "
              "register, and a non-suppression clause in every agreement. The "
              "companion Ethics Dossier carries the full analysis, from "
              "deliberately creating flawed models to containment failure and "
              "moral status under uncertainty."]:
        b.bullet(t, size=7.3)

    # ---------------------------------------------------------------- 7. timeline
    h1(b, "7. Timeline and gates")
    b.table(["Period", "What has to happen", "Gate"], timeline_rows(),
            widths=[2.2, 10.4, 5.2], size=6.6)
    b.p("Gates are owned by the independent oversight board and each names what "
        "may not proceed until it is cleared: G0 protocol freeze → G1 pilot "
        "validity → G2 containment approved → G3 taxonomy evidence "
        "→ G4 standards operability. A failed gate triggers a pivot, a "
        "publication or a graceful close — never silent continuation. The "
        "schedule assumes a host during 2026–27 and ethics approval within "
        "one review cycle; neither is secured, which makes the first row the "
        "riskiest line in the plan rather than the safest.", size=7.2, space=3)

    # ------------------------------------------------------------------ 8. budget
    h1(b, "8. Budget, and the state of funding")
    b.table(["", "Lean (3 yrs)", "Core (4 yrs, recommended)", "Full (5 yrs)"],
            [["Planning total", f"€{dm.SCENARIO_TOTALS['lean']['TOTAL']:,.0f}",
              f"€{dm.SCENARIO_TOTALS['core']['TOTAL']:,.0f}",
              f"€{dm.SCENARIO_TOTALS['full']['TOTAL']:,.0f}"],
             ["Shape", "1 site, open models first, community annotation",
              "2 partner labs, full instrument science and trials",
              "3 labs, dedicated containment facility, standards pilots"],
             ["Cost split (personnel / compute+annotation / other)",
              " · ".join(f"{v}%" for v in (dm.cost_mix('lean')[0],
                                                dm.cost_mix('lean')[1],
                                                dm.cost_mix('lean')[2] +
                                                dm.cost_mix('lean')[3])),
              " · ".join(f"{v}%" for v in (dm.cost_mix('core')[0],
                                                dm.cost_mix('core')[1],
                                                dm.cost_mix('core')[2] +
                                                dm.cost_mix('core')[3])),
              " · ".join(f"{v}%" for v in (dm.cost_mix('full')[0],
                                                dm.cost_mix('full')[1],
                                                dm.cost_mix('full')[2] +
                                                dm.cost_mix('full')[3]))]],
            widths=[3.2, 4.8, 5.0, 4.8], size=6.7)
    b.p("Planning estimates in 2026 euro, mid-points of the ranges costed in the "
        "Project Plan; personnel-led by design, because the scarce input is "
        "methodological judgement, not GPUs. The totals have not moved since "
        "v1.0 although the catalogue doubled — that is the scope decision "
        "above, not an oversight. Extending full differential batteries to all "
        "ninety entries would need roughly a doubling of the WP3 share of the "
        "inference and annotation lines: a pro-rata planning estimate this plan "
        "does not carry and does not claim to.", size=7.2, space=2)
    b.p("State of funding, 15 September 2026: nothing is awarded. Two open calls "
        "will take an applicant with no institution behind them — "
        + OPEN_CALLS_NO_HOST + " — and both are sized to fund a probe-design "
        "study, not a workstream. Five of the best-fitting larger calls in the "
        "Grant Outreach workbook are blocked on the absence of a host. Securing "
        "a host is therefore not a step inside the funding strategy; it is the "
        "funding strategy.", size=7.2, space=3)

    # --------------------------------------------------------------- 9. the ask
    h1(b, "9. What we ask of a partner — and what we do not")
    b.table(["What we ask", "What we do not ask"],
            [["An institutional home and a route to ethics review. This is the "
              "blocking item for everything above.\n"
              "A psychometrician who will attack SCT-2.0 before the item bank is "
              "frozen, rather than review it afterwards.\n"
              "Independent statistical review with a veto over any analysis that "
              "overreaches, exercised before pre-registration and not after a "
              "result is in hand.\n"
              "Containment review by someone who does not report to the PI, with "
              "the authority to stop induction work.\n"
              "Help reaching vendor-neutral checkpoint access, and a named "
              "methodological co-author.\n"
              "Co-application for funding — and where your institution is "
              "the stronger applicant, the PI role goes to your side.",
              "Money out of your own budget.\n"
              "Staff time in volume, or doctoral students as unpaid labour, "
              "before a grant exists.\n"
              "Agreement with the taxonomy, with the field manual, or with any "
              "interpretation of any result.\n"
              "Hosting the induction tier or any model organism: that work is "
              "separate and air-gapped, and does not begin before CNT-1 is "
              "approved and independently reviewed.\n"
              "Exclusivity, or approval rights over findings. The veto we ask "
              "for is over method that overreaches, never over a result that "
              "is unwelcome.\n"
              "Your reputation as a warranty. Everything this programme has "
              "produced is public, including the pilot's four failed runs."]],
            widths=[8.9, 8.9], size=6.9, zebra=False)

    # ---------------------------------------------------------- 10. team, success
    h1(b, "10. Team and what success looks like")
    b.p("Costed team: PI (behavioural measurement) · psychometrician · "
        "2 postdocs · 2 doctoral researchers · research engineer "
        "· independent statistician · operations and governance lead, "
        "with an oversight board holding the gates and the containment veto. "
        "Today the team is one person: every role there is a post to fill or a "
        "partner to find, and the budget prices each rather than assuming an "
        "institution will absorb it. Partners sought: 1–3 university "
        "hosts, a psychometric advisory lab, an interpretability partner, "
        "deployment partners. Vendor checkpoint access is welcome under NDA and "
        "never conditions a finding.", size=7.3, space=2)
    b.p("Success in 2031: SCT-2.0 is the reference behavioural instrument and "
        "somebody other than us has replicated it; taxonomy v2 is used by three "
        "AI safety institutes; a regulator runs a BSS-1 sandbox and one vendor "
        "is voluntarily certified; treatments have verified effects with known "
        "relapse rates; CFC-1 sits inside a public model's training pipeline; "
        "and the negative-results register has twenty entries in it, because a "
        "field that hides its failures learns nothing. Informative failure is an "
        "acceptable outcome here and is budgeted for. Quiet failure is not.",
        size=7.3, space=3)

    # ------------------------------------------------------------ 11. references
    h1(b, "11. Key references")
    b.p("Ten works, the ones that carry the argument above; the complete lists "
        "and the manual's 416-item registry stand behind them. Terms of art used "
        "here are defined in the field manual's glossary and in the Study "
        "Proposal.", size=6.8, italic=True, space=1)
    b.p("[REFERENCE_LIST]", size=6.3, space=1)

    order = finalize_references(b, refs.REFERENCES)
    missing = [k for k in REFS if k not in order]
    extra = [k for k in order if k not in REFS]
    if missing or extra:
        raise SystemExit(f"reference set drifted: missing={missing} extra={extra}")

    out = os.path.join(OUT_DIR, "AI-DSM_Three_Pager_v1.1.docx")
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
