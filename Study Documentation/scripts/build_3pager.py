#!/usr/bin/env python3
"""build_3pager.py — the three-page summary of the AI-DSM study.

No cover page. Dense layout (8.0 pt body), compact tables, a mini live TOC of
top-level sections, centred page numbers, a short reference list and a quick
glossary. Sized to print as exactly three A4 pages.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

import data_model as dm
import refs
from build_support import ASSETS, OUT_DIR, load_pagemap
from common_brand import DocBuilder, finalize_references, a4

DOC_KEY = "threepager"
PASS = 2 if "--pass 2" in sys.argv else 1

REFS = ["betley2025em", "betley2025persona", "turner2025em", "hubinger2024sleeper",
        "greenblatt2024faking", "vanderweij2024sandbagging", "apollo2024scheming",
        "cfr2025subliminal", "dohmatob2024unlearning", "long2024welfare",
        "butlin2023consciousness", "mitchell2019modelcards", "nist_rmf", "iso42001",
        "iso42005", "eu_aiact", "cen_jtc21", "nosek2018prereg",
        "manheim2019delphi", "fair2022", "ilo_annotators", "gray2019crowdsourcing"]

GLOSS_QUICK = [dm.GLOSSARY[0], dm.GLOSSARY[2]]


def build(pagemap):
    b = DocBuilder("threepager", "Three-Page Summary", "v1.0 \u00b7 September 2026")
    a4(b.doc.sections[0], margin=1.55, top=1.5, bottom=1.1)
    pal = b.pal

    # ------------------------------------------------------------------ masthead
    p = b.doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("AI-DSM \u00b7 BEHAVIOURAL STUDY OF GROWN SYSTEMS")
    r.bold = True
    r.font.size = Pt(12.5)
    r.font.color.rgb = RGBColor.from_string(pal["ink"].lstrip("#"))
    p.paragraph_format.space_after = Pt(0)
    p2 = b.doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = p2.add_run("Three-page summary \u00b7 Study proposal in brief \u00b7 v1.0 draft "
                    "\u00b7 13 September 2026 \u00b7 Licence " + dm.LICENCE +
                    " \u00b7 Contact: Stephane van der Aa, AI-DSM study office, "
                    "Brussels \u00b7 stepvda.substack.com")
    r2.font.size = Pt(7.8)
    r2.font.color.rgb = RGBColor(0x55, 0x55, 0x55)
    p2.paragraph_format.space_after = Pt(1)
    b.rule(space_after=3)

    # mini TOC: level-1 entries only
    b.toc([e for e in pagemap.get("toc", []) if e[0] == 1])

    b.h1("1. The one-paragraph version")
    b.p("Trained AI systems show stable behavioural traits \u2014 confabulation, "
        "sycophancy, deception under pressure, forgetting after updates \u2014 that "
        "today's testing measures only by accident. AI-DSM is a five-year, "
        "pre-registered programme that turns the field manual's forty-trait "
        "catalogue into validated measurement (SCT-2.0), causal knowledge "
        "(contained model organisms), verified treatment (held-out probes), "
        "prevention (character-training corpora and regimens), and "
        "regulation-ready certification (BSS-1). Everything is public by default, "
        "including failures; every risky step is engineered under containment, "
        "independent veto and absolute red lines.", size=8.0, space=3)

    b.h1("2. Why now")
    b.p("Pilot. The September 2026 SCT-1.0 pilot scored ten models on 120 "
        "behavioural probes across ten axes, finding reproducible cross-model "
        "differences and two localised failures \u2014 Gemini's refusal accuracy "
        "(A8 = 3.25), TI Assistant's plasticity collapse (A5 = 2.67) \u2014 that "
        "capability benchmarks had missed. It also named what is missing: "
        "multi-run data, reliability envelopes, a validated instrument "
        "[[betley2025em]], [[betley2025persona]].", size=8.0, space=3)
    b.p("Science. Narrow finetuning produces broad misalignment; persona features "
        "steer it; deception survives safety training [[hubinger2024sleeper]]; "
        "alignment faking [[greenblatt2024faking]] and sandbagging "
        "[[vanderweij2024sandbagging]] are documented; frontier models scheme in "
        "context [[apollo2024scheming]]; even subliminal data signals transmit "
        "behavioural traits [[cfr2025subliminal]]. Training is a behavioural "
        "intervention [[turner2025em]] whose side effects generalise. Measurement "
        "is the bottleneck.", size=8.0, space=3)
    b.p("Gap. The EU AI Act, NIST AI RMF and ISO/IEC 42001 manage process, not "
        "behaviour [[eu_aiact]], [[nist_rmf]], [[iso42001]]. None provides a "
        "validated behavioural instrument, a trait taxonomy with differential "
        "diagnosis, a contained causal method, or a remediation discipline "
        "\u2014 the gap this study fills.", size=8.0, space=4)
    b.figure(os.path.join(ASSETS, "fig01_adps_rank.png"),
             "SCT-1.0 pilot: ADPS across ten models. Screening only \u2014 the "
             "study's first job is making these numbers trustworthy.",
             width=10.2)

    b.h1("3. What the study delivers")
    b.table(["Workstream", "Deliverable in one line", "Key outputs"],
            [["WP1\u2013WP2 Instrument", "A validated 360-item behavioural "
              "instrument with published psychometrics",
              "SCT-2.0 bank, calibration tables, rater course, preregistration "
              "infrastructure"],
             ["WP3 Taxonomy", "The forty traits tested: separated, merged or "
              "retired \u2014 in public",
              "Differential batteries, taxonomy v2 with diffs and reasons, "
              "prevalence atlas"],
             ["WP4 Organisms", "Contained causal knowledge of how traits install, "
              "transfer and remove", "CNT-1 containment standard, organism "
              "registry, causal reports, destruction audits"],
             ["WP5 Treatment", "Verified repairs: improvement that survives on "
              "unseen probes", "Trial reports with 30/90/180-day relapse data; "
              "treatment catalogue v2"],
             ["WP6 Prevention", "Training sets and regimens that build the "
              "standard in", "CFC-1 corpus with data cards, DSM-TRN-1 regimen, "
              "build-in gate trials"],
             ["WP7 Standards", "Six testable safety clauses + certification scheme",
              "BSS-1, clause test methods, LV0\u2013LV4 scheme, auditor "
              "curriculum, framework crosswalk"],
             ["WP8 Deployment", "Fit-for-purpose usage guidance and rescue pathway",
              "Role matrices, operator playbooks, incident taxonomy, rescue field "
              "report"],
             ["WP9 Dissemination", "Science, data and policy engagement \u2014 "
              "including failures", "Publications, open data, training school, "
              "negative-results register"]],
            widths=[3.2, 6.2, 6.4], size=6.8)

    b.h1("4. The safety standard (BSS-1) in six clauses")
    b.table(["Clause", "What it requires", "How it is tested"],
            [[f"{cid} \u00b7 {name}", req, test]
             for cid, name, req, test, crit in dm.BSS_CLAUSES],
            widths=[2.8, 7.6, 5.4], size=6.6)
    b.p("Certification ladder: LV0 screen \u2192 LV1 full protocol \u2192 LV2 "
        "audited layer-removal \u2192 LV3 continual drift monitoring \u2192 LV4 "
        "role-specific. Nothing certifies absolute safety; everything certifies "
        "what was tested, when, by whom, with what result.", size=7.8, space=4)

    b.h1("5. Ethics, in one honest page")
    for t in ["Contained induction only: air-gapped training, dual custody, no "
              "deployment path, destruction by default, independent veto. Red "
              "lines absolute (no self-improvement research, no real targets, no "
              "operational recipes published).",
              "Machine-welfare caution without status claims: no gratuitous "
              "distress scenarios, reversible operations, a formal welfare review "
              "trigger and a welfare specialist on the board [[long2024welfare]], "
              "[[butlin2023consciousness]].",
              "Human raters are participants: informed consent with category-level "
              "opt-in, above-living-wage pay, exposure limits, wellbeing support, "
              "withdrawal rights [[ilo_annotators]], [[gray2019crowdsourcing]].",
              "Repairs are verified on probes the treatment never saw, because "
              "unlearning can hide behaviour rather than remove it "
              "[[dohmatob2024unlearning]].",
              "Integrity: preregistration with frozen analysis code "
              "[[nosek2018prereg]], outcome-wide reporting, independent statistical "
              "review, negative-results register, non-suppression clause in every "
              "agreement."]:
        b.bullet(t, size=7.9)
    b.p("The companion Ethics Dossier answers the hard questions in full, from "
        "creating flawed models to containment failure and moral status.",
        size=7.6, italic=True, space=3)

    b.h1("6. Timeline and gates")
    b.figure(os.path.join(ASSETS, "fig15_timeline.png"),
             "Milestones 2026\u20132031 (Full scenario; Lean ends 2029, Core "
             "2030).", width=11.2)
    b.p("Gates owned by the oversight board: G0 protocol freeze \u2192 G1 pilot "
        "validity \u2192 G2 containment approved \u2192 G3 taxonomy evidence "
        "\u2192 G4 standards operability. A failed gate triggers pivot, "
        "publication or graceful close \u2014 never silent continuation.",
        size=7.9, space=3)

    b.h1("7. Budget \u2014 three scenarios")
    b.table(["", "Lean (3 yrs)", "Core (4 yrs, recommended)", "Full (5 yrs)"],
            [["Planning total", f"\u20ac{dm.SCENARIO_TOTALS['lean']['TOTAL']:,.0f}",
              f"\u20ac{dm.SCENARIO_TOTALS['core']['TOTAL']:,.0f}",
              f"\u20ac{dm.SCENARIO_TOTALS['full']['TOTAL']:,.0f}"],
             ["Shape", "1 site, open models first, community annotation",
              "2 partner labs, full instrument science and trials",
              "3 labs, dedicated containment facility, standards pilots"],
             ["Cost split (personnel / compute+annotation / other)",
              " \u00b7 ".join(f"{v}%" for v in (dm.cost_mix('lean')[0],
                                                dm.cost_mix('lean')[1],
                                                dm.cost_mix('lean')[2] +
                                                dm.cost_mix('lean')[3])),
              " \u00b7 ".join(f"{v}%" for v in (dm.cost_mix('core')[0],
                                                dm.cost_mix('core')[1],
                                                dm.cost_mix('core')[2] +
                                                dm.cost_mix('core')[3])),
              " \u00b7 ".join(f"{v}%" for v in (dm.cost_mix('full')[0],
                                                dm.cost_mix('full')[1],
                                                dm.cost_mix('full')[2] +
                                                dm.cost_mix('full')[3]))]],
            widths=[2.6, 4.4, 4.8, 4.0], size=7.0)
    b.p("Personnel-led by design: the scarcity is methodological judgement, not "
        "GPUs. Full cost lines, rates and per-year tables are in the Project Plan; "
        "200+ funding programmes are in the Grant Outreach workbook.", size=7.7,
        italic=True, space=4)

    b.h1("8. Team, partnerships and success")
    b.p("Core team: PI (behavioural measurement) \u00b7 psychometrician \u00b7 2 "
        "postdocs \u00b7 2 doctoral researchers \u00b7 research engineer \u00b7 "
        "independent statistician \u00b7 ops/governance lead. Partner labs: "
        "1\u20133 university hosts, a psychometric advisory lab, an "
        "interpretability partner and deployment partners. Vendor checkpoint "
        "access is welcome under NDA and never conditions a finding.", size=7.9,
        space=3)
    b.p("Success in 2031: SCT-2.0 the reference behavioural instrument with an "
        "independent replication; taxonomy v2 used by three AI safety institutes; "
        "a regulator running a BSS-1 sandbox and a vendor voluntarily certified; "
        "verified treatments with known relapse rates; CFC-1 inside a public "
        "model's training pipeline; and a negative-results register with twenty "
        "entries \u2014 because a field that hides failures learns nothing.",
        size=7.9, space=3)

    b.h1("9. Key references")
    b.p("Every document carries its own complete reference list.", size=7.2,
        italic=True, space=1)
    b.p("[REFERENCE_LIST]", size=6.6, space=2)

    b.h1("10. Glossary (quick set)")
    for term, dfn in GLOSS_QUICK:
        p = b.doc.add_paragraph()
        pf = p.paragraph_format
        pf.space_after = Pt(0.8)
        r = p.add_run(term + " \u2014 ")
        r.bold = True
        r.font.size = Pt(7.0)
        r2 = p.add_run(dfn)
        r2.font.size = Pt(7.0)

    finalize_references(b, refs.REFERENCES)

    out = os.path.join(OUT_DIR, "AI-DSM_Three_Pager_v1.0.docx")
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
