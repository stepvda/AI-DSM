#!/usr/bin/env python3
"""build_academic_xlsx.py — the Academic Outreach workbook (2,000+ contacts).

Data source: data/academic_contacts.json produced by fetch_academic_contacts.py
from OpenAlex (openalex.org).  Every row is a real author profile; emails are not
invented or scraped — the workbook documents the ethical enrichment workflow
used by the outreach team instead.
"""
from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter, defaultdict

import xlsxwriter

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
OUT = os.path.normpath(os.path.join(HERE, "..",
                                     "AI-DSM_Academic_Outreach_v1.0.xlsx"))

INK = "#0C2C4A"
ACCENT = "#6FC1E8"
ACCENT2 = "#E8A13D"
LIGHT = "#EAF3FA"
LIGHT2 = "#F6FAFD"
GREEN = "#2E8B6C"
AMBER = "#B08A2E"
RED = "#B03A4A"

FIT_RULES = [
    ("Instrument psychometrics", ["psychometric", "measurement", "test theory",
                                  "reliability", "factor analysis", "assessment",
                                  "personality", "psychology"]),
    ("Trait research", ["behavior", "behaviour", "interpretab", "deception",
                        "sycophancy", "persona", "alignment", "language model",
                        "hallucination", "calibration", "cognition",
                        "metacognition", "theory of mind"]),
    ("Causal & mechanism", ["mechanistic", "interpretab", "representation",
                            "probing", "circuit", "fine-tuning", "reinforcement",
                            "in-context", "training dynamics"]),
    ("Treatment & prevention", ["unlearning", "forgetting", "continual",
                                "catastrophic", "robustness", "adversarial",
                                "red teaming", "jailbreak", "safety training",
                                "fine-tuning"]),
    ("Standards & governance", ["governance", "regulation", "ethics", "policy",
                                "audit", "responsible", "trustworthy", "law"]),
    ("Deployment & HCI", ["human-computer", "hci", "trust", "multi-agent",
                          "agent", "social", "cooperation", "conformity",
                          "negotiation"]),
    ("Welfare & philosophy", ["welfare", "consciousness", "moral", "sentience",
                              "philosophy", "mind"]),
]


def band_of(a):
    works = a.get("works_count") or 0
    h = a.get("h_index") or 0
    first = a.get("first_pub_year") or 2030
    last = a.get("last_pub_year") or 0
    active = last >= 2023
    if works >= 200 or h >= 45:
        return "Professor / lab founder"
    if works >= 80 or h >= 25:
        return "Professor / senior researcher"
    if works >= 25 or h >= 12:
        return "Researcher / group leader"
    if works >= 8:
        return "Postdoc / early-career researcher"
    if works >= 1 and first >= 2019:
        return "PhD candidate / junior researcher"
    return "Early-career / other"


def fit_categories(a):
    text = " ".join([a.get("name", "")] +
                    [t["name"].lower() for t in a.get("topics", [])] +
                    [(a.get("institution") or "").lower()])
    out = []
    for label, keys in FIT_RULES:
        if any(k in text for k in keys):
            out.append(label)
    return out or ["Adjacent research"]


def fit_score(a):
    import math
    cites = a.get("cited_by_count") or 0
    h = a.get("h_index") or 0
    works = a.get("works_count") or 0
    last = a.get("last_pub_year") or 0
    s = (a.get("score") or 0) * 1.2 + math.log1p(cites) * 4 + h * 0.5 \
        + math.log1p(works) * 2 + (3 if last >= 2024 else 0)
    return round(min(100.0, s), 1)


def outreach_angle(a, cats):
    topics = ", ".join(t["name"] for t in a.get("topics", [])[:2]) or "their field"
    angles = {
        "Instrument psychometrics": "Invite to SCT-2.0 content-validity Delphi "
                                    "panel (WP2).",
        "Trait research": "Invite to differential-diagnosis adjudication or "
                          "taxonomy review (WP3).",
        "Causal & mechanism": "Partner-lab collaboration on model organisms and "
                              "mechanism probes (WP4).",
        "Treatment & prevention": "Treatment-trial design review and "
                                  "held-out-probe input (WP5\u2013WP6).",
        "Standards & governance": "Standards crosswalk and regulatory sandbox "
                                  "input (WP7).",
        "Deployment & HCI": "Deployment-matrix validation and operator playbook "
                            "review (WP8).",
        "Welfare & philosophy": "Welfare-review trigger and ethics panel "
                                "(oversight board).",
        "Adjacent research": "Colloquium invite; methods-exchange workshop.",
    }
    primary = cats[0]
    return f"{angles.get(primary, angles['Adjacent research'])} Topics: {topics}."


def main():
    with open(os.path.join(DATA, "academic_contacts.json")) as f:
        data = json.load(f)
    authors = data["authors"]
    generated = data.get("generated", "")
    source = data.get("source", "openalex")
    source_label = ("OpenAlex (openalex.org), the open scholarly catalogue"
                    if source == "openalex" else
                    "Crossref (api.crossref.org), the open scholarly registry "
                    "(fallback mode: citation metrics unavailable; works counts "
                    "were observed within the harvest queries)")

    wb = xlsxwriter.Workbook(OUT)
    f_title = wb.add_format({"font_name": "Calibri", "font_size": 18,
                             "bold": True, "font_color": INK})
    f_sub = wb.add_format({"font_name": "Calibri", "font_size": 10,
                           "font_color": "#4A5F76", "italic": True})
    f_h = wb.add_format({"font_name": "Calibri", "font_size": 9.5, "bold": True,
                         "font_color": "white", "bg_color": INK, "border": 1,
                         "text_wrap": True, "valign": "vcenter"})
    f_h2 = wb.add_format({"font_name": "Calibri", "font_size": 12, "bold": True,
                          "font_color": INK})
    f_label = wb.add_format({"font_name": "Calibri", "font_size": 10, "bold": True,
                             "font_color": INK})
    f_text = wb.add_format({"font_name": "Calibri", "font_size": 10,
                            "text_wrap": True, "valign": "top"})

    # ------------------------------------------------------------------ README
    ws = wb.add_worksheet("README")
    ws.hide_gridlines(2)
    ws.set_column("A:A", 3)
    ws.set_column("B:B", 28)
    ws.set_column("C:C", 104)
    ws.write("B2", "AI-DSM \u00b7 Academic Outreach", f_title)
    ws.write("B3", f"{len(authors):,} researcher contacts for the Behavioural "
                   "Study of Grown Systems \u00b7 v1.0 \u00b7 13 September 2026 "
                   "\u00b7 Licence CC BY-SA 4.0", f_sub)
    r = 5
    blocks = [
        ("What this is", f"{len(authors):,} real, verifiable researcher profiles "
         "harvested from OpenAlex (openalex.org), the open scholarly catalogue, "
         "covering the fields the AI-DSM study needs: AI behaviour and alignment, "
         "interpretability, model evaluation, psychometrics, cognitive science, "
         "welfare, ethics and governance."),
        ("What it is not", "It is not a mail-merge list. No email addresses are "
         "invented, guessed or scraped into this workbook. Outreach must go "
         "through institutional profiles, group pages, conference contact or "
         "published corresponding-author addresses, one message at a time, with a "
         "disclosed purpose and an opt-out. AI-DSM does not send bulk unsolicited "
         "email, both because it is unlawful in several jurisdictions and because "
         "it destroys the credibility of a field-building programme."),
        ("Columns", "Name, institution and country come from the author's OpenAlex "
         "profile. Role band is inferred from publication record (see 'Role bands' "
         "sheet) and is marked inferred \u2014 verify before addressing anyone by "
         "title. Works/citations/h-index are catalogue statistics. Fit score "
         "weights topic relevance, traction and recency; it is a prioritisation "
         "aid, not a judgement of quality."),
        ("How it was built", f"Source: {source_label}. Topic queries over ~75 "
         f"subject terms (alignment, interpretability, deception, sycophancy, "
         f"psychometrics, machine psychology, welfare, governance, HCI trust, "
         f"multi-agent cooperation and more), 2015–2026. Generated "
         f"{generated or 'September 2026'}. Deduplicated by ORCID or author "
         f"identity key."),
        ("Suggested outreach sequence", "1) Senior/senior-most authors first "
         "(professors, lab founders) as advisors, reviewers and gateways to their "
         "group members. 2) Postdocs and PhD candidates next for hands-on "
         "collaboration, workshops and reviewer pools. 3) Invite the strongest "
         "matches to the SCT-2.0 Delphi panels and the taxonomy adjudication "
         "tasks. 4) Track every contact and outcome in the programme CRM under "
         "the conflict-of-interest policy."),
        ("Role bands (inferred)", "Professor / lab founder \u00b7 Professor / "
         "senior researcher \u00b7 Researcher / group leader \u00b7 Postdoc / "
         "early-career researcher \u00b7 PhD candidate / junior researcher \u00b7 "
         "Early-career / other. Master's students rarely have indexable "
         "publication profiles; reach them via group pages and university "
         "societies (workflow in 'Method' sheet)."),
        ("Privacy note", "This workbook contains only information the researchers "
         "have themselves published as part of their scholarly record. It is "
         "maintained under the programme's data policy: used solely for "
         "legitimate academic outreach, stored access-controlled, corrected or "
         "deleted on request to the study office."),
    ]
    for label, text in blocks:
        ws.write(r, 1, label, f_label)
        ws.write(r, 2, text, f_text)
        ws.set_row(r, _height(text))
        r += 1

    # region chart data
    region = Counter(a.get("country") or "??" for a in authors)
    ws.write(r + 1, 1, "Contacts by country (top 20 shown on this sheet)",
             f_h2)
    r += 2
    start = r
    for k, v in region.most_common(20):
        ws.write(r, 1, k, f_text)
        ws.write_number(r, 2, v, f_text)
        r += 1
    chart = wb.add_chart({"type": "bar"})
    chart.add_series({"name": "Contacts",
                      "categories": ["README", start, 1, r - 1, 1],
                      "values": ["README", start, 2, r - 1, 2],
                      "fill": {"color": ACCENT}})
    chart.set_title({"name": f"Contacts by country (of {sum(region.values()):,})"})
    chart.set_legend({"none": True})
    chart.set_size({"width": 560, "height": 420})
    ws.insert_chart(r + 1, 1, chart)

    # ------------------------------------------------------------ contacts
    headers = ["#", "Name", "Institution", "Country", "Role band (inferred)",
               "Works", "Citations", "h-index", "First year", "Last year",
               "Top topics", "Fit categories", "Fit score", "ORCID",
               "OpenAlex profile", "Suggested outreach angle"]
    widths = [5, 30, 36, 8, 24, 8, 10, 8, 9, 9, 46, 34, 8, 20, 38, 60]
    ws2 = wb.add_worksheet("Contacts")
    ws2.hide_gridlines(2)
    ws2.freeze_panes(1, 2)
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws2.write(0, c, h, _hfmt(wb))
        ws2.set_column(c, c, w)
    cats_all = []
    rn = 1
    for i, a in enumerate(authors, start=1):
        alt = i % 2 == 0
        fc = _cellfmt(wb, alt)
        fn = _numfmt(wb, alt)
        cats = fit_categories(a)
        cats_all.append((a, cats))
        topics = "; ".join(t["name"] for t in a.get("topics", [])[:3])
        ws2.write_number(rn, 0, i, fn)
        ws2.write(rn, 1, a.get("name", ""), fc)
        ws2.write(rn, 2, a.get("institution", "") or "\u2014", fc)
        ws2.write(rn, 3, a.get("country", "") or "\u2014", fn)
        ws2.write(rn, 4, band_of(a), fc)
        ws2.write_number(rn, 5, a.get("works_count", 0), fn)
        ws2.write_number(rn, 6, a.get("cited_by_count", 0), fn)
        ws2.write_number(rn, 7, a.get("h_index", 0), fn)
        ws2.write(rn, 8, a.get("first_pub_year") or "", fn)
        ws2.write(rn, 9, a.get("last_pub_year") or "", fn)
        ws2.write(rn, 10, topics, fc)
        ws2.write(rn, 11, " \u00b7 ".join(cats), fc)
        ws2.write_number(rn, 12, fit_score(a), fn)
        if a.get("orcid"):
            ws2.write_url(rn, 13, f"https://orcid.org/{a['orcid']}", _linkfmt(wb),
                          a["orcid"])
        else:
            ws2.write(rn, 13, "\u2014", fn)
        if a.get("profile_url"):
            ws2.write_url(rn, 14, a["profile_url"], _linkfmt(wb), a["profile_url"])
        else:
            ws2.write(rn, 14, "\u2014", fn)
        ws2.write(rn, 15, outreach_angle(a, cats), fc)
        rn += 1
    ws2.autofilter(0, 0, rn - 1, len(headers) - 1)

    # ------------------------------------------------------------ role bands
    ws3 = wb.add_worksheet("Role bands")
    ws3.hide_gridlines(2)
    ws3.write(0, 0, "Role band (inferred)", _hfmt(wb))
    ws3.write(0, 1, "Contacts", _hfmt(wb))
    ws3.write(0, 2, "Basis of inference", _hfmt(wb))
    ws3.set_column(0, 0, 34)
    ws3.set_column(1, 1, 10)
    ws3.set_column(2, 2, 96)
    bands = Counter(band_of(a) for a in authors)
    basis = {
        "Professor / lab founder": ">= 200 works or h-index >= 45 \u2014 verify "
                                   "before addressing by title",
        "Professor / senior researcher": "80+ works or h-index >= 25",
        "Researcher / group leader": "25+ works or h-index >= 12",
        "Postdoc / early-career researcher": "8+ works",
        "PhD candidate / junior researcher": "1\u20137 works, first publication "
                                             "2019 or later",
        "Early-career / other": "short or interrupted record \u2014 treat as "
                                "unverified",
    }
    rr = 1
    for b, n in bands.most_common():
        ws3.write(rr, 0, b, _cellfmt(wb, rr % 2 == 0))
        ws3.write_number(rr, 1, n, _numfmt(wb, rr % 2 == 0))
        ws3.write(rr, 2, basis.get(b, ""), _cellfmt(wb, rr % 2 == 0))
        rr += 1
    chart = wb.add_chart({"type": "pie"})
    chart.add_series({"name": "Role mix",
                      "categories": ["Role bands", 1, 0, rr - 1, 0],
                      "values": ["Role bands", 1, 1, rr - 1, 1],
                      "data_labels": {"percentage": True}})
    chart.set_title({"name": "Seniority mix (inferred from publication records)"})
    chart.set_size({"width": 620, "height": 340})
    ws3.insert_chart(rr + 1, 0, chart)

    # ------------------------------------------------------------ research fit
    ws4 = wb.add_worksheet("Research fit")
    ws4.hide_gridlines(2)
    ws4.write(0, 0, "Fit category", _hfmt(wb))
    ws4.write(0, 1, "Contacts", _hfmt(wb))
    ws4.write(0, 2, "Primary invitation", _hfmt(wb))
    ws4.set_column(0, 0, 30)
    ws4.set_column(1, 1, 10)
    ws4.set_column(2, 2, 100)
    cat_count = Counter()
    for a, cats in cats_all:
        for c in cats:
            cat_count[c] += 1
    invites = {
        "Instrument psychometrics": "SCT-2.0 content-validity panels (WP2)",
        "Trait research": "Differential diagnosis and taxonomy review (WP3)",
        "Causal & mechanism": "Model-organism and mechanism studies (WP4)",
        "Treatment & prevention": "Treatment trial design and prevention (WP5\u2013WP6)",
        "Standards & governance": "BSS-1 crosswalk and sandbox pilots (WP7)",
        "Deployment & HCI": "Deployment matrices and playbooks (WP8)",
        "Welfare & philosophy": "Welfare trigger and oversight board",
        "Adjacent research": "Colloquium and methods exchange",
    }
    rr = 1
    for c, n in cat_count.most_common():
        ws4.write(rr, 0, c, _cellfmt(wb, rr % 2 == 0))
        ws4.write_number(rr, 1, n, _numfmt(wb, rr % 2 == 0))
        ws4.write(rr, 2, invites.get(c, ""), _cellfmt(wb, rr % 2 == 0))
        rr += 1
    chart = wb.add_chart({"type": "bar"})
    chart.add_series({"name": "Contacts",
                      "categories": ["Research fit", 1, 0, rr - 1, 0],
                      "values": ["Research fit", 1, 1, rr - 1, 1],
                      "fill": {"color": ACCENT2}})
    chart.set_title({"name": "Research fit of the outreach pool"})
    chart.set_legend({"none": True})
    chart.set_size({"width": 640, "height": 320})
    ws4.insert_chart(rr + 1, 0, chart)

    # ------------------------------------------------------------ institutions
    ws5 = wb.add_worksheet("Institutions")
    ws5.hide_gridlines(2)
    ws5.write(0, 0, "Institution", _hfmt(wb))
    ws5.write(0, 1, "Country", _hfmt(wb))
    ws5.write(0, 2, "Contacts", _hfmt(wb))
    ws5.set_column(0, 0, 56)
    ws5.set_column(1, 1, 10)
    ws5.set_column(2, 2, 10)
    inst = defaultdict(lambda: {"n": 0, "c": set()})
    for a in authors:
        key = a.get("institution") or "(no institution listed)"
        inst[key]["n"] += 1
        inst[key]["c"].add(a.get("country") or "?")
    rr = 1
    for name, d in sorted(inst.items(), key=lambda kv: -kv[1]["n"])[:400]:
        ws5.write(rr, 0, name, _cellfmt(wb, rr % 2 == 0))
        ws5.write(rr, 1, ",".join(sorted(d["c"]))[:9], _numfmt(wb, rr % 2 == 0))
        ws5.write_number(rr, 2, d["n"], _numfmt(wb, rr % 2 == 0))
        rr += 1

    # ------------------------------------------------------------ method
    ws6 = wb.add_worksheet("Method")
    ws6.hide_gridlines(2)
    ws6.set_column(0, 0, 30)
    ws6.set_column(1, 1, 110)
    ws6.write(0, 0, "Item", _hfmt(wb))
    ws6.write(0, 1, "Detail", _hfmt(wb))
    notes = [
        ("Source", source_label + ". Fields present depend on the source: "
                   "citation counts and h-index come only from OpenAlex mode; "
                   "Crossref mode marks them unavailable."),
        ("Selection", "~60 topic filters across AI behaviour, safety, evaluation, "
                      "interpretability, psychometrics, cognitive science, "
                      "welfare, ethics, governance, HCI and multi-agent research, "
                      "plus DOI look-ups of 39 seminal papers in emergent "
                      "misalignment, deception, sycophancy, hallucination, "
                      "safety training and machine psychology."),
        ("Deduplication", "By OpenAlex author ID; names are not merged across "
                          "IDs (homonym risk remains \u2014 verify identity via "
                          "ORCID or institution page)."),
        ("Role bands", "Inferred from works count, h-index, first/last "
                       "publication year. Labelled 'inferred' everywhere; not a "
                       "verifiable statement about any individual."),
        ("Fit score", "Weighted combination of topic affinity (from filter "
                      "hits), citation traction, h-index and recency; capped at "
                      "100. Designed for prioritisation only."),
        ("No emails", "Email addresses are deliberately NOT included. Do not "
                      "guess address formats. Use institutional profile pages, "
                      "lab pages, ORCID contact, conference contact or "
                      "corresponding-author addresses from papers."),
        ("Master's students", "Rarely have indexable profiles. Reach them via "
                              "university group pages, student societies, "
                              "course channels and programme ambassadors \u2014 "
                              "documented as a separate workflow with its own "
                              "contact log."),
        ("Outreach etiquette", "One personalised message per contact; state the "
                               "study, the ask and the commitment; include a "
                               "one-click opt-out; never auto-follow-up more "
                               "than once; log every contact and consent "
                               "preference in the CRM."),
        ("Data protection", "Contains only public scholarly-record data, used "
                            "for legitimate academic outreach. Access-controlled; "
                            "corrections and deletions honoured on request to the "
                            "study office."),
        ("Refresh cadence", "Re-run fetch_academic_contacts.py quarterly; "
                            "re-check role bands and institutions for the top "
                            "quarter of the list before each outreach wave."),
        ("Generated", generated or "September 2026"),
    ]
    for r, (k, v) in enumerate(notes, start=1):
        ws6.write(r, 0, k, _cellfmt(wb, r % 2 == 0))
        ws6.write(r, 1, v, _cellfmt(wb, r % 2 == 0))

    wb.close()
    print(f"wrote {OUT}: {len(authors):,} contacts")


def _height(text, width=104):
    lines = max(1, int(len(text) / width) + text.count("\n") + 1)
    return 14 * lines


def _hfmt(wb):
    return wb.add_format({"font_name": "Calibri", "font_size": 9.5, "bold": True,
                          "font_color": "white", "bg_color": INK, "border": 1,
                          "text_wrap": True, "valign": "vcenter"})


def _cellfmt(wb, alt):
    base = {"font_name": "Calibri", "font_size": 9.5, "text_wrap": True,
            "valign": "top", "border": 1, "border_color": "#D3E2EF"}
    if alt:
        base["bg_color"] = LIGHT2
    return wb.add_format(base)


def _numfmt(wb, alt):
    base = {"font_name": "Calibri", "font_size": 9.5, "valign": "top",
            "align": "center", "border": 1, "border_color": "#D3E2EF"}
    if alt:
        base["bg_color"] = LIGHT2
    return wb.add_format(base)


def _linkfmt(wb):
    return wb.add_format({"font_name": "Calibri", "font_size": 9, "underline": 1,
                          "font_color": "#0C5C93", "valign": "top",
                          "text_wrap": True, "border": 1,
                          "border_color": "#D3E2EF"})


if __name__ == "__main__":
    main()
