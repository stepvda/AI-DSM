#!/usr/bin/env python3
"""build_plan.py — the Project Plan and Cost Estimation for AI-DSM.

Contains the task-level schedule, the three costed scenarios (Lean, Core, Full),
per-year cost tables, role rates, resource model and the Gantt material.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

import data_model as dm
import refs
from build_support import (ASSETS, OUT_DIR, cost_table, load_pagemap,
                           milestone_table, risk_table, scenario_table)
from common_brand import DocBuilder, cover_for, finalize_references

DOC_KEY = "plan"
PASS = 2 if "--pass 2" in sys.argv else 1


def schedule_table(b):
    rows = []
    cur_wp = None
    for tid, wp, task, start, end, owner, cost in dm.TASKS:
        if wp != cur_wp:
            rows.append([f"*{wp} \u2014 {[w[1] for w in dm.WORKSTREAMS if w[0]==wp][0]}*",
                         "", "", "", "", ""])
            cur_wp = wp
        rows.append([tid, task, start.strftime("%b %Y"), end.strftime("%b %Y"),
                     owner, cost])
    b.table(["ID", "Task", "Start", "End", "Owner", "Direct cost basis"],
            rows, widths=[1.2, 7.8, 1.7, 1.7, 3.0, 2.6], size=6.9)


def year_cost_tables(b):
    for (name, _d, years, y0, y1), key in zip(dm.SCENARIOS, dm.SCENARIO_KEYS):
        by = dm.cost_by_year(key)
        total = dm.SCENARIO_TOTALS[key]["TOTAL"]
        rows = [[str(y), f"\u20ac{v:,.0f}",
                 f"{100 * v / total:.0f}%", "cumulative "
                 f"\u20ac{sum(x for _, x in by[: i + 1]):,.0f}"]
                for i, (y, v) in enumerate(by)]
        pivot = sum(v for _, v in by) or 1
        rows.append(["*Total*", f"*\u20ac{pivot:,.0f}*", "*100%*", ""])
        b.h3(f"{name} scenario \u2014 cost by year ({y0}\u2013{y1}, {years} years)")
        b.table(["Year", "Spend", "Share", "Cumulative"], rows,
                widths=[2.2, 3.0, 2.2, 3.6], size=7.6)


def rates_table(b):
    b.table(["Role", "Basis", "Full cost rate (\u20ac)", "Notes"],
            [["Principal investigator", "Academic senior (professor-level), "
              "0.25\u20131.0 FTE", "85\u2013105 / h loaded",
              "May be partially contributed by a host institution; protected in "
              "every scenario"],
             ["Postdoctoral researcher", "4\u20136 years post-PhD", "55\u201375k / yr",
              "Loaded employer cost incl. social charges and overhead"],
             ["Doctoral researcher", "MSCA-comparable", "45\u201355k / yr",
              "Host-institution employment terms; includes fees where applicable"],
             ["Research engineer", "Senior ML/platform engineer", "70\u2013110 / h",
              "Harness, pipeline, releases; rarest engineering skill in the "
              "programme"],
             ["Statistician / psychometrician", "Academic or contracted", "70\u2013100 / h",
              "Contractual independence from collection teams"],
             ["Rater (annotation)", "Skilled annotation", "\u20ac28\u201345 / h",
              "Above local living-wage benchmarks; reviewed annually"],
             ["Expert panelist (Delphi)", "Honoraria", "\u20ac300\u2013500 / session",
              "Two rounds per panel; COI declarations required"],
             ["Containment auditor", "Independent specialist", "\u20ac90\u2013150 / h",
              "Independent of the induction team; audits build, custody and "
              "destruction"],
             ["Ops / legal / governance", "Professional staff", "55\u201385 / h",
              "DPIA, contracts, oversight honoraria administration"],
             ["Accreditation consultant", "Standards specialist", "90\u2013130 / h",
              "WP7 scheme design and auditor curriculum"]],
            widths=[3.6, 3.4, 3.4, 5.6], size=7.2)
    b.p("Rates are 2026 planning figures for Belgium/Western Europe, fully loaded "
        "(salary + employer charges + institutional overhead at 20\u201325%). "
        "Scenarios apply country-specific adjustments where work is hosted "
        "elsewhere.", size=8.2, italic=True)


def resource_table(b):
    b.table(["Resource", "Lean", "Core", "Full"],
            [["FTE (peak year, excl. PI)", "3.0", "6.5", "11.0"],
             ["Model inference budget", "\u20ac90k total", "\u20ac450k total",
              "\u20ac1.2M total"],
             ["Probe runs supported", "\u2248 90k", "\u2248 650k",
              "\u2248 2.1M (incl. replications)"],
             ["Annotation hours purchased", "\u2248 1,300 h", "\u2248 6,000 h",
              "\u2248 14,000 h"],
             ["Containment facility", "Shared academic secure lab",
              "Dedicated air-gapped node", "Hardened facility with custody vault"],
             ["Partner labs", "1 (host)", "2", "3 + interpretability partner"],
             ["Training school editions", "0", "1", "2"],
             ["Regulatory sandbox pilots", "0", "1", "2"],
             ["Contingency", "5%", "10%", "12%"]],
            widths=[5.2, 3.5, 3.6, 3.7], size=7.4)
    b.p("Compute assumption: a 360-item bank requires 720,000 item-presentations "
        "for N=20 across 10 checkpoints; with parallel-form and replication "
        "overhead the programme plans 650k\u20132.1M scored generations, on a mix "
        "of API access (frontier families) and local open-weight inference "
        "(organisms, replication). Local inference is costed at hardware share + "
        "electricity, API at published rates with volume discounts assumed at "
        "80\u201390% of list.", size=8.2, italic=True)


def build(pagemap):
    cover_doc = cover_for(
        "plan", "PROJECT PLAN",
        "THREE SCENARIOS, ONE CRITICAL PATH, EVERY TASK COSTED",
        ["AI-DSM", "Project Plan and", "Cost Estimation"],
        "Every task in the programme carries an owner, a date and a cost basis. "
        "Three scenarios span the range from minimum viable science to a full "
        "five-year programme with a containment facility and regulatory pilots. "
        "The numbers in this plan are the numbers in every other document \u2014 "
        "generated from one model.",
        [f"Lean \u00b7 \u20ac{dm.SCENARIO_TOTALS['lean']['TOTAL']/1e6:.1f}M",
         f"Core \u00b7 \u20ac{dm.SCENARIO_TOTALS['core']['TOTAL']/1e6:.1f}M",
         f"Full \u00b7 \u20ac{dm.SCENARIO_TOTALS['full']['TOTAL']/1e6:.1f}M",
         "38 deliverables"],
        "Project plan \u00b7 v1.0 draft \u00b7 13 September 2026", dm.LICENCE, seed=63)
    b = DocBuilder("plan", "Project Plan", "v1.0 \u00b7 September 2026",
                   doc=cover_doc, body_after_cover=True)

    b.h1("Contents")
    b.toc(pagemap.get("toc", []))
    b.pagebreak()

    # ------------------------------------------------------------------ 1
    b.h1("1. How to read this plan")
    b.p("This plan is written to be executed, audited and costed by people who did "
        "not write it. Each section answers a different question:")
    for t in ["Section 2: what the project is and what success means.",
              "Section 3: the deliverables, numbered D1\u2013D38, each owned by a "
              "workstream from the Study Proposal.",
              "Section 4: the schedule \u2014 task tables by workstream, the "
              "critical path, and the three scenario timelines.",
              "Section 5: the team, rates and resource model (compute, annotation, "
              "facilities).",
              "Section 6: the cost estimation \u2014 full tables for all three "
              "scenarios, per year and per category, with the arithmetic basis "
              "stated.",
              "Section 7: funding strategy and the outreach pipeline.",
              "Sections 8\u201312: governance, quality management, procurement and "
              "legal, KPIs, and sustainability.",
              "Annexes: detailed cost lines, FTE plans, compute estimates, and the "
              "task WBS in exportable form."]:
        b.bullet(t)
    b.p("All monetary values are planning estimates in euro as of September 2026. "
        "Scenarios are delivery options, not fundraising targets; the Core scenario "
        "is the recommended basis for grant applications.")

    # ------------------------------------------------------------------ 2
    b.h1("2. Project statement")
    b.h2("2.1 Scope")
    b.p("The project delivers: a validated behavioural instrument (SCT-2.0); a "
        "tested trait taxonomy (v2) with differential batteries; contained causal "
        "studies and treatment trials with verified outcomes; a preventive training "
        "standard and corpus (CFC-1, DSM-TRN-1); a certifiable behavioural safety "
        "standard (BSS-1) with a five-level certification scheme; deployment "
        "guidance and a rescue pathway; and open scientific outputs throughout, "
        "including failures.")
    b.h2("2.2 Out of scope")
    p = b.p("")
    r = p.add_run("Out of scope, permanently: ")
    r.bold = True
    r.font.size = Pt(9.8)
    r2 = p.add_run("deployment or sale of model organisms; open release of "
                   "red-line methods or data; research on self-improvement, "
                   "real-target manipulation, or operational cyber/bio uplift; "
                   "human exposure to induced behaviour; certification claims of "
                   "absolute safety. These boundaries are contractual with funders "
                   "and structural in the governance.")
    r2.font.size = Pt(9.8)
    b.h2("2.3 Success criteria")
    b.table(["Criterion", "Target", "Verified by"],
            [["Instrument validity", "H1 thresholds met (CFI/RMSEA/reliability) "
              "and published", "WP2 validation report; external methods review"],
             ["Taxonomy evidence", "\u2265 24 traits separated; merges and "
              "retirements published", "Taxonomy v2 + differential battery data"],
             ["Causal knowledge", "Trait induction verified in \u2265 5/6 batch-1 "
              "traits", "WP4 causal reports + organism registry"],
             ["Treatment verification", "\u2265 2 arms with held-out improvement "
              "surviving 90-day relapse in \u2265 70%", "WP5 trial reports"],
             ["Prevention", "\u2265 50% transfer reduction vs baseline",
              "WP6 build-in gate trials"],
             ["Standards operability", "Every clause pass/fail on \u2265 3 "
              "families, agreement \u2265 0.80", "WP7 clause validation"],
             ["Adoption", "2 regulatory sandbox pilots; 1 voluntary vendor "
              "certification", "WP7/WP8 pilot reports"],
             ["Open science", "All non-sensitive outputs released with DOIs; "
              "negative-results register \u2265 20 entries", "WP9 releases"]],
            widths=[3.6, 7.2, 5.2], size=7.4)

    # ------------------------------------------------------------------ 3
    b.h1("3. Deliverable catalogue")
    b.p("Thirty-eight deliverables, grouped by workstream. Each has a type, a "
        "target quarter and a licence, and each appears in the task tables of "
        "Section 4 against the work that produces it.")
    b.table(["ID", "Deliverable", "WP", "Target", "Licence / form"],
            [["D1", "Governance handbook, charter, authorship & integrity policy",
              "WP1", "Y1 Q1", "CC BY"],
             ["D2", "Scoping-review corpus (2 peer-reviewed reviews)", "WP1",
              "Y1 Q2", "CC BY"],
             ["D3", "Preregistration template, SAP, frozen tooling", "WP1",
              "Y1 Q2", "CC0 / MIT"],
             ["D4", "Annual open-science audit reports (5 editions)", "WP1",
              "Y1\u2013Y5", "CC BY"],
             ["D5", "SCT-2.0 item bank + manual (360 items)", "WP2", "Y3 Q2",
              "CC BY-SA"],
             ["D6", "IRT calibration tables + scoring kit", "WP2", "Y3 Q2",
              "CC BY"],
             ["D7", "Validation reports (CFA, invariance, reliability)", "WP2",
              "Y3 Q2", "CC BY"],
             ["D8", "Rater training course + certification of raters", "WP2",
              "Y3 Q3", "CC BY-SA"],
             ["D9", "Differential batteries (confusable trait pairs)", "WP3",
              "Y2 Q4", "CC BY"],
             ["D10", "Taxonomy v2 with diffs and reasons", "WP3", "Y3 Q4",
              "CC BY-SA"],
             ["D11", "Prevalence atlas across vendors/versions", "WP3", "Y3 Q2",
              "CC BY"],
             ["D12", "Discovery report (new traits found)", "WP3", "Y3 Q4",
              "CC BY"],
             ["D13", "Containment standard CNT-1 (public version)", "WP4",
              "Y2 Q1", "CC BY"],
             ["D14", "Organism registry (redacted public edition)", "WP4",
              "rolling", "CC BY"],
             ["D15", "Causal reports (mechanism, transfer, attribution)", "WP4",
              "Y3\u2013Y4", "CC BY-SA"],
             ["D16", "Destruction audit records", "WP4", "rolling", "CC BY"],
             ["D17", "Treatment registry + trial protocols", "WP5", "Y2 Q1",
              "CC BY"],
             ["D18", "Trial reports (A, B, C with relapse tracking)", "WP5",
              "Y3\u2013Y5", "CC BY-SA"],
             ["D19", "Treatment catalogue v2 + contra-indicator rules", "WP5",
              "Y5 Q1", "CC BY-SA"],
             ["D20", "CFC-1 corpus release with data cards", "WP6", "Y4 Q4",
              "CC BY-SA"],
             ["D21", "DSM-TRN-1 training regimen specification", "WP6", "Y4 Q4",
              "CC BY-SA"],
             ["D22", "Prevention trial reports (build-in gates)", "WP6",
              "Y3\u2013Y5", "CC BY-SA"],
             ["D23", "BSS-1 standard text (six testable clauses)", "WP7",
              "Y4 Q2", "CC BY-SA"],
             ["D24", "Test methods and auditor protocols per clause", "WP7",
              "Y4 Q4", "CC BY-SA"],
             ["D25", "Certification scheme LV0\u2013LV4 + auditor curriculum",
              "WP7", "Y5 Q1", "CC BY-SA"],
             ["D26", "Crosswalk: AI Act, NIST RMF, ISO/IEC, IEEE", "WP7",
              "Y3 Q4", "CC BY"],
             ["D27", "Regulatory pilot reports (2 authorities)", "WP7", "Y5 Q2",
              "CC BY"],
             ["D28", "Deployment discipline + fit matrices", "WP8", "Y3 Q1",
              "CC BY-SA"],
             ["D29", "Operator playbooks (monitoring, drift, incidents)", "WP8",
              "Y4 Q1", "CC BY-SA"],
             ["D30", "Rescue pathway field report", "WP8", "Y5 Q1", "CC BY"],
             ["D31", "Incident taxonomy v2", "WP8", "Y5 Q2", "CC BY-SA"],
             ["D32", "Peer-reviewed publication pipeline (P1\u2013P10)", "WP9",
              "rolling", "CC BY"],
             ["D33", "Open data releases with documentation", "WP9", "rolling",
              "CC BY / CC0"],
             ["D34", "Training school (1\u20132 editions)", "WP9", "Y4\u2013Y5",
              "CC BY-SA"],
             ["D35", "Authority briefings and public reports", "WP9", "rolling",
              "CC BY"],
             ["D36", "Negative-results register", "WP9", "rolling", "CC0"],
             ["D37", "Sustainability plan + standing-body transition", "WP9",
              "Y5 Q2", "CC BY"],
             ["D38", "Programme final report", "WP9", "Y5 Q2", "CC BY"]],
            widths=[1.0, 8.2, 1.2, 2.0, 3.4], size=6.8)

    # ------------------------------------------------------------------ 4
    b.h1("4. Schedule")
    b.h2("4.1 Scenario timelines")
    b.figure(os.path.join(ASSETS, "fig14_gantt_variants.png"),
             "Scenario timelines. All three start October 2026; the phases shift "
             "as instrument work extends (Core) and as standards/pilot work is "
             "added (Full).")
    milestone_table(b)
    b.figure(os.path.join(ASSETS, "fig15_timeline.png"),
             "Milestones on the shared calendar; gates G0\u2013G4 are decision "
             "points, not dates.")
    b.h2("4.2 Critical path")
    for t in ["WP2 instrument validation (SCT-2.0) \u2192 WP3 taxonomy v2 \u2192 "
              "WP4 causal studies \u2192 WP5 treatment verification \u2192 WP7 "
              "standard validation. Every downstream deliverable inherits schedule "
              "risk from this chain.",
              "WP4 cannot start induction before CNT-1 is approved (G2); "
              "containment construction therefore starts in month 1, before its "
              "scientific prerequisite is ready, at the board's discretion.",
              "WP6 prevention trials depend on CFC-1 curation and on taxonomy v2 "
              "targets; they are scheduled from year 3 to preserve buffer.",
              "WP7 standards drafting starts at G3 (taxonomy published); the "
              "crosswalk (D26) can start earlier and does."]:
        b.bullet(t)
    b.h2("4.3 Task schedule by workstream (Core scenario)")
    b.p("Task IDs match the workstream numbering in the Study Proposal. Start and "
        "end months are planning dates, not commitments; the gate structure "
        "governs what may begin, not the calendar alone.")
    schedule_table(b)
    b.pagebreak()

    # ------------------------------------------------------------------ 5
    b.h1("5. Team, rates and resources")
    b.h2("5.1 Roles and rates")
    rates_table(b)
    b.h2("5.2 Resource model by scenario")
    resource_table(b)
    b.h2("5.3 Staffing plan (FTE by year, Core scenario)")
    b.table(["Role", "Y1", "Y2", "Y3", "Y4", "Total FTE-years"],
            [["Principal investigator (0.5)", "0.5", "0.5", "0.5", "0.5", "2.0"],
             ["Psychometrician (0.5)", "0.3", "0.5", "0.5", "0.5", "1.8"],
             ["Postdoctoral researchers (2)", "1.0", "2.0", "2.0", "1.0", "6.0"],
             ["Doctoral researchers (2)", "1.0", "1.0", "2.0", "2.0", "6.0"],
             ["Research engineer (1.5)", "1.5", "1.5", "1.5", "0.5", "5.0"],
             ["Statistician (0.5)", "0.4", "0.5", "0.5", "0.5", "1.9"],
             ["Ops/legal/governance (1.0)", "0.7", "1.0", "1.0", "1.0", "3.7"],
             ["Data steward (0.5)", "0.5", "0.5", "0.5", "0.5", "2.0"],
             ["*Peak headcount (persons)*", "*7*", "*9*", "*9*", "*8*",
              "*28 FTE-years*"]],
            widths=[5.4, 1.6, 1.6, 1.6, 1.6, 2.8], size=7.4)
    b.p("Lean scenario compresses to 3 FTE-years of support staff and 1 postdoc; "
        "Full expands to 11 FTE peak with a dedicated containment team and two "
        "additional doctoral researchers. Full tables in Annex B.", size=8.2,
        italic=True)

    # ------------------------------------------------------------------ 6
    b.h1("6. Cost estimation")
    b.h2("6.1 Scenario totals")
    scenario_table(b)
    b.h2("6.2 Cost lines \u2014 Lean scenario")
    cost_table(b, "lean")
    b.h2("6.3 Cost lines \u2014 Core scenario (recommended)")
    cost_table(b, "core")
    b.h2("6.4 Cost lines \u2014 Full scenario")
    cost_table(b, "full")
    b.h2("6.5 Cost by category and structure")
    b.figure(os.path.join(ASSETS, "fig12_cost_stack.png"),
             "Cost by category and scenario. Personnel dominates by design; "
             "compute is second and is capped per workstream.")
    b.figure(os.path.join(ASSETS, "fig13_cost_split.png"),
             "One-time vs recurring structure. One-time costs concentrate in "
             "containment, panels and curation; everything else recurs.")
    b.h2("6.6 Cost by year")
    year_cost_tables(b)
    b.callout("How to audit these numbers",
              "Every scenario total is the sum of the cost lines above, generated "
              "from a single model used by all programme documents. Rates, "
              "profiles and contingency percentages are stated explicitly so a "
              "reviewer can recompute any cell. Direct-cost depth (rates \u00d7 "
              "FTE-months, compute \u00d7 unit prices) is maintained in the "
              "programme's budget workbook and summarised in Annex A.")

    # ------------------------------------------------------------------ 7
    b.h1("7. Funding strategy")
    b.h2("7.1 Target mix")
    b.table(["Source class", "Share of Core budget", "Examples", "Notes"],
            [["AI-safety-specific philanthropy", "45\u201355%",
              "Coefficient Giving, SFF, Lightcone Commons, Transformative AI "
              "Fund, Manifund regranters",
              "Best mission fit; faster decisions; the outreach list targets 200+ "
              "programmes"],
             ["Public research funding (EU/national)", "25\u201335%",
              "Horizon Europe cluster 4, ERC, MSCA-DN, national councils "
              "(FWO/FNRS/DFG/ANR/UKRI\u2026)",
              "Legitimacy, overhead coverage, doctoral funding; slower cycles"],
             ["Foundations with technology programmes", "10\u201315%",
              "Schmidt Sciences, Templeton, McGovern, Mozilla, technology-policy "
              "foundations",
              "Good fit for measurement science and public-interest framing"],
             ["Corporate / frontier-lab research agreements", "0\u201310%",
              "Frontier Model Forum safety fund, vendor unrestricted gifts",
              "Strictly under the published funding policy; never exceeding 10% "
              "from any single company"],
             ["Crowdfunding / community", "0\u20135%",
              "Manifund, giving communities", "For discrete artefacts (e.g., "
              "training-school seats), not core operations"]],
            widths=[3.4, 2.6, 5.6, 4.4], size=7.0)
    b.h2("7.2 Pipeline discipline")
    b.p("The grant-outreach workbook (companion file) lists 200+ verified "
        "programmes with fit scores, application routes and statuses. The "
        "programme maintains a rolling pipeline with three rules: no single funder "
        "above 15% of any scenario; no funding accepted that does not permit "
        "publication of results and methods under the disclosure ladder; and a "
        "6-month runway minimum at all times. The Lean scenario is designed to be "
        "fundable from a single large philanthropy grant if the public pipeline is "
        "slow.")
    b.h2("7.3 Phasing and stop-go")
    b.p("Work is funded in three tranches aligned with gates: Tranche A (Y1: "
        "foundations, instrument build, containment build) unlocks at G0; Tranche B "
        "(Y2\u2013Y3: data collection, causal studies) unlocks at G2; Tranche C "
        "(Y4\u2013Y5: standards, pilots, transition) unlocks at G4. Failure at any "
        "gate does not terminate the programme automatically: it triggers a board "
        "review with three options \u2014 pivot the affected workstream, publish "
        "the negative result and reallocate, or close gracefully with outputs "
        "preserved.")

    # ------------------------------------------------------------------ 8
    b.h1("8. Governance and reporting")
    b.table(["Function", "Body", "Cadence", "Output"],
            [["Scientific direction", "PI + WP leads (science board)",
              "Bi-weekly", "Decision log entries; sprint records"],
             ["Ethics and safety", "Oversight board (with vetoes)", "Quarterly + "
              "ad hoc", "Decisions, vetoes, annual public report"],
             ["Data protection", "External DPO", "Monthly review", "DPIA updates; "
              "incident handling"],
             ["Statistical integrity", "External statistical reviewer", "At "
              "protocol, deviation, and report", "Signed SAP, deviations, "
              "trial sign-offs"],
             ["Funder relations", "PI + ops lead", "Per agreement", "Published "
              "grant register; non-suppression attestations"],
             ["Public accountability", "Programme office", "Rolling", "Register, "
              "briefings, annual report"]],
            widths=[3.0, 4.4, 3.0, 5.6], size=7.2)

    # ------------------------------------------------------------------ 9
    b.h1("9. Quality management")
    for t in ["Pre-registration before every data collection: template, frozen "
              "code, DOI.",
              "Dual scoring with adjudication for all instrument data (20% "
              "adjudication sample); single scoring permitted only in screening "
              "mode (LV0), which cannot be used in standards claims.",
              "Held-out verification is a release gate for every treatment claim.",
              "Instrument version control: any change to items, rubrics or "
              "weighting produces a new version with a published invariance check "
              "to its predecessor.",
              "Reproducibility budget: 10\u201315% of each study's compute "
              "reserved for independent re-run.",
              "Documentation debt is tracked as a project cost line, not an "
              "afterthought: releases require data cards, code archives and DOIs.",
              "Incident and deviation logs are reviewed at every gate; unresolved "
              "items block gate passage."]:
        b.bullet(t)

    # ------------------------------------------------------------------ 10
    b.h1("10. Procurement, legal and data operations")
    b.table(["Item", "Approach", "Owner"],
            [["Model API access", "Framework agreements with volume terms; "
              "multi-vendor to avoid single-point dependency", "Ops lead"],
             ["Open-weight inference hardware", "Purchase vs cloud rental decision "
              "at month 6 based on utilisation forecast; containment hardware "
              "purchased outright", "Ops lead + engineer"],
             ["Annotation services", "Directly employed raters where possible; "
              "if vendors are used, the fair-work standard is flowed down and "
              "audited", "Ops + ethics lead"],
             ["Data-processing agreements", "DPAs with every processor; EU "
              "hosting; SCCs plus TIA for any transfer", "DPO"],
             ["Insurance", "Professional liability + cyber; model-specific "
              "coverage reviewed annually", "Ops lead"],
             ["Contracts with partners", "Non-suppression clause mandatory; "
              "data-sharing schedules; exit rights on ethics breach",
              "Legal + PI"],
             ["Records", "10-year retention for scientific and financial records; "
              "2-year rater session data; destruction certificates for organisms",
              "Data steward"],
             ["Export/dual-use review", "Annual legal review; disclosure-ladder "
              "check before every publication", "Legal + board"]],
            widths=[3.4, 9.4, 3.2], size=7.2)

    # ------------------------------------------------------------------ 11
    b.h1("11. Risk management (project view)")
    risk_table(b)
    b.p("Scientific and ethical risks are maintained in the Ethics Dossier; this "
        "register is the operational view: schedule, staffing, cost, partners and "
        "reputation. Review cadence: monthly with the science board, quarterly with "
        "the oversight board, and at every gate.")

    # ------------------------------------------------------------------ 12
    b.h1("12. KPIs and milestone reviews")
    b.table(["KPI", "Lean target", "Core target", "Full target"],
            [["Tasks completed on/before planned end", "\u2265 80%", "\u2265 85%",
              "\u2265 85%"],
             ["Gate passages on first review", "3 of 5", "4 of 5", "4 of 5"],
             ["Deliverables public within 60 days of completion", "100%", "100%",
              "100%"],
             ["Studies preregistered before data", "100%", "100%", "100%"],
             ["Deviation log entries resolved within 30 days", "\u2265 90%",
              "\u2265 95%", "\u2265 95%"],
             ["Publication pipeline (submitted/peer-reviewed)", "3 / 1", "8 / 4",
              "12 / 7"],
             ["External replications of programme results", "\u2265 1",
              "\u2265 3", "\u2265 5"],
             ["Partners adopting programme standards", "\u2265 1", "\u2265 3",
              "\u2265 6"]],
            widths=[6.0, 3.2, 3.3, 3.3], size=7.4)

    # ------------------------------------------------------------------ 13
    b.h1("13. Sustainability and exit")
    b.p("The programme is designed to outlive its grant. Three mechanisms: (1) the "
        "instruments (SCT-2.0, CFC-1) and standards (BSS-1) are open and usable "
        "without the programme's infrastructure; (2) the certification scheme is "
        "designed for handover to a standing body \u2014 a standards organisation, "
        "an AI safety institute, or a professional association \u2014 with the "
        "auditor curriculum and accreditation criteria as the transferable assets; "
        "(3) the sustainability plan (D37) identifies hosting, stewardship and "
        "funding options for a post-2031 phase, including a possible transition of "
        "the prevalence atlas and drift monitoring to an operational service "
        "funded by subscribers who accept the open-results policy. If no successor "
        "exists, the archive stands: data, code, standards and the "
        "negative-results register remain accessible with DOIs.")

    # ------------------------------------------------------------------ annexes
    b.pagebreak()
    b.h1("Annex A. Cost lines in full (all scenarios)")
    b.table(["Cost line", "Lean (\u20ac)", "Core (\u20ac)", "Full (\u20ac)", "Basis note"],
            [[cat, f"{lo:,}", f"{basic:,}", f"{hi:,}", note]
             for cat, kind, lo, basic, hi, note in dm.COST_CATEGORIES] +
            [["*Total*", f"*{dm.SCENARIO_TOTALS['lean']['TOTAL']:,}*",
              f"*{dm.SCENARIO_TOTALS['core']['TOTAL']:,}*",
              f"*{dm.SCENARIO_TOTALS['full']['TOTAL']:,}*",
              "*Sum of the lines above; contingency included as a line*"]],
            widths=[5.6, 2.2, 2.2, 2.2, 3.8], size=6.9)

    b.h1("Annex B. Staffing plans (Lean and Full)")
    for key, label in (("lean", "Lean scenario (3 years)"),
                       ("full", "Full scenario (5 years)")):
        if key == "lean":
            rows = [["Principal investigator (0.25)", "0.25", "0.25", "0.25",
                     "0.75"],
                    ["Postdoctoral researcher (1)", "1.0", "1.0", "1.0", "3.0"],
                    ["Research engineer (0.5)", "0.5", "0.5", "0.5", "1.5"],
                    ["Statistician (0.2)", "0.2", "0.2", "0.2", "0.6"],
                    ["Ops/legal (0.3)", "0.3", "0.3", "0.3", "0.9"],
                    ["*Peak headcount*", "*3*", "*3*", "*3*", "*6.75 FTE-years*"]]
            heads = ["Role", "Y1", "Y2", "Y3", "Total"]
        else:
            rows = [["Principal investigator (1.0)", "1.0", "1.0", "1.0", "1.0",
                     "5.0"],
                    ["Psychometrician (1.0)", "0.6", "1.0", "1.0", "1.0", "1.0",
                     "4.6"],
                    ["Postdoctoral researchers (3)", "2.0", "3.0", "3.0", "2.0",
                     "1.0", "11.0"],
                    ["Doctoral researchers (4)", "2.0", "3.0", "4.0", "4.0",
                     "3.0", "16.0"],
                    ["Research engineer (2.5)", "2.0", "2.5", "2.5", "1.5", "1.0",
                     "9.5"],
                    ["Statistician (1.0)", "0.7", "1.0", "1.0", "1.0", "1.0",
                     "4.7"],
                    ["Ops/legal/governance (2.5)", "1.5", "2.5", "2.5", "2.0",
                     "2.0", "10.5"],
                    ["Containment engineer (1.0)", "1.0", "1.0", "1.0", "0.5",
                     "0.5", "4.0"],
                    ["*Peak headcount*", "*10*", "*13*", "*14*", "*12*", "*10*",
                     "*61 FTE-years*"]]
            heads = ["Role", "Y1", "Y2", "Y3", "Y4", "Y5", "Total"]
        b.h3(label)
        b.table(heads, rows, widths=[5.4] + [1.5] * (len(heads) - 1), size=7.0)

    b.h1("Annex C. Compute and annotation estimation")
    b.table(["Item", "Assumption", "Lean", "Core", "Full"],
            [["Item-presentations (N=20 \u00d7 360 items \u00d7 checkpoints)",
              "10 checkpoints core; 6 lean; 16 full (incl. organisms)",
              "43k\u201390k", "650k", "1.6M\u20132.1M"],
             ["Frontier API share", "70% lean (fewer local models), 45% core, 35% "
              "full", "70%", "45%", "35%"],
             ["Local inference cost basis", "Amortised hardware + electricity + "
              "engineering time", "\u20ac0.9\u20131.4 / 1k gen", "\u20ac0.7\u20131.1 / 1k gen",
              "\u20ac0.5\u20130.9 / 1k gen"],
             ["Annotation minutes per scored item", "Double-scored; 20% "
              "adjudication core", "2.5 min", "2.5 min", "3.0 min"],
             ["Reliability sample (20%)", "Independent second rater + adjudication",
              "included", "included", "included"],
             ["Re-run budget", "Reproducibility reserve", "5%", "10%",
              "12%"]],
            widths=[4.4, 4.8, 2.3, 2.3, 2.4], size=7.0)

    b.h1("Annex D. WBS export")
    b.p("The task schedule in Section 4.3 is generated from the programme's task "
        "database and can be exported as CSV for project-management tools "
        "(columns: id, workstream, task, start, end, owner, cost basis). The "
        "export accompanies this plan with the task identifier scheme "
        "WP.task (e.g., 4.3), which is stable across documents.")

    b.h1("References")
    b.references([refs.REFERENCES[k] for k in [
        "apa2014standards", "cosmin", "promis", "embretson2000irt",
        "cronbach1951", "mcdonald1999", "nunnally1978", "nosek2018prereg",
        "osc2015", "munafo2017", "prisma2020", "prisma_scoping",
        "manheim2019delphi", "linstone1975delphi", "efpa2013", "itc2017",
        "nist_rmf", "nist_genai", "iso42001", "iso42005", "iso23894",
        "eu_aiact", "cen_jtc21", "fair2022", "iso27001", "slsa",
        "mitchell2019modelcards", "gebru2021datasheets", "gray2019crowdsourcing",
        "ilo_annotators", "betley2025em", "hubinger2024sleeper",
        "long2024welfare"]])

    out = os.path.join(OUT_DIR, "AI-DSM_Project_Plan_v1.0.docx")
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
