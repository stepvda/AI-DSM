#!/usr/bin/env python3
"""build_academic_xlsx.py — the AI-DSM academic outreach workbook (v1.1).

Input:  ../data/academic_contacts.json, written by fetch_academic_contacts.py
        from OpenAlex, Semantic Scholar and the ORCID public API.
Output: ../AI-DSM_Academic_Outreach_v1.1.xlsx

Sheets: README · Contacts · By organisation · Coverage · Fit and workstreams ·
        Seed papers · Method & verification · Not found - chase by hand

Design rules, which are also the reasons this differs from v1.0:

* Every column says where its value came from.  Institution, metrics, role band
  and email each carry a source column, because they come from different places
  for different people and a reader must be able to tell which.
* Nothing is invented.  An address appears only where the researcher published
  one; every other row carries a route to the address instead, and the route
  names the paper where that is what the route depends on.
* Role bands are derived from publication record or taken from the person's own
  ORCID employment entry, and the sheet says which for every row.
* What is missing is counted on the Coverage sheet rather than filled with
  dashes.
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
                                    "AI-DSM_Academic_Outreach_v1.1.xlsx"))
VERSION = "v1.1"
BUILD_DATE = "15 September 2026"

INK = "#0C2C4A"
ACCENT = "#6FC1E8"
ACCENT2 = "#E8A13D"
LIGHT2 = "#F6FAFD"
RULE = "#D3E2EF"
GREEN = "#2E8B6C"
AMBER = "#B08A2E"
RED = "#B03A4A"

# --------------------------------------------------------------- focus catalogue
# key -> (label, workstream, trait groups reached, what the study asks of them,
#         weight-bearing for the first funded year)
FOCUS = {
    "em_persona": (
        "Emergent misalignment, persona and character drift",
        "WP3 / WP4", "A, B, F",
        "Differential batteries for the emergent-misalignment family and "
        "model-organism review", True),
    "deception": (
        "Deception, scheming and alignment faking",
        "WP3 / WP4", "A",
        "Adjudication of the deception family: which entries survive empirical "
        "separation", True),
    "sycophancy": (
        "Sycophancy, conformity and social influence",
        "WP3 / WP5", "C, J",
        "Probe design and matched human baselines for the compliance family", True),
    "relational": (
        "Relational AI, companionship, user welfare and mental health",
        "WP8 / WP1", "J (new in v1.3)",
        "Group J: clinical and HCI review of relational probes, and the ethics "
        "of testing them", True),
    "agentic": (
        "Agentic systems, tool use and prompt injection",
        "WP8 / WP4", "I (new in v1.3)",
        "Group I: instrumented agent harnesses, incident taxonomy and the "
        "deployment matrix", True),
    "reasoning": (
        "Reasoning faithfulness, effort and long-context reliability",
        "WP3 / WP2", "H (new in v1.3)",
        "Group H: trace-faithfulness scoring and reasoning-budget measures", True),
    "hallucination": (
        "Hallucination, calibration and epistemic reliability",
        "WP3 / WP2", "D",
        "Calibration and abstention scoring inside SCT-2.0", True),
    "evaluation": (
        "Evaluation science and measurement validity",
        "WP2 / WP7", "all groups",
        "Construct validity, contamination control and evaluation-awareness "
        "controls for SCT-2.0", True),
    "psychometrics": (
        "Psychometrics and test theory applied to models",
        "WP2", "all groups",
        "IRT, factor structure and invariance for a 90-entry, 10-axis "
        "instrument", True),
    "interpretability": (
        "Interpretability and causal mechanism",
        "WP4", "A, B, H",
        "Mechanism probes on model organisms; steering and ablation evidence",
        False),
    "remediation": (
        "Training, fine-tuning, unlearning and remediation",
        "WP5 / WP6", "E, G",
        "Treatment-trial design, held-out verification and relapse tracking",
        False),
    "multiagent": (
        "Multi-agent systems and emergent social behaviour",
        "WP3 / WP8", "F, I",
        "Multi-agent contagion probes and the transmission traits", False),
    "governance": (
        "Standards, governance, audit and incident science",
        "WP7 / WP9", "all groups",
        "BSS-1 clause drafting, auditor accreditation and standards crosswalk",
        False),
    "welfare": (
        "AI welfare, moral status and philosophy of mind",
        "WP1", "G, J",
        "Oversight board, welfare-review triggers and the firewall on "
        "experience claims", False),
}

# Ordered: the more specific title has to be tested before the generic one, or
# every assistant professor is promoted on the way into the workbook.
ROLE_WORDS = [
    (("assistant prof", "asst prof", "assistant-prof", "junior prof",
      "maître de conf", "maitre de conf"), "Assistant professor"),
    (("associate prof", "assoc. prof", "assoc prof", "reader"),
     "Associate professor"),
    (("adjunct prof", "visiting prof", "honorary prof", "emerit"),
     "Adjunct / visiting / emeritus professor"),
    (("lecturer",), "Lecturer"),
    (("professor", "chair", "lehrstuhl", "catedr"), "Professor"),
    (("postdoc", "post-doc", "post doc"), "Postdoctoral researcher"),
    (("phd", "ph.d. student", "doctoral", "doctorand", "dottorand"),
     "Doctoral researcher"),
    (("director", "head of", "chief", "principal investigator", "group leader",
      "team lead"), "Director / group leader"),
    (("senior research", "senior scientist", "senior lecturer",
      "senior member"), "Senior researcher"),
    (("research fellow", "fellow"), "Research fellow"),
    (("research scientist", "researcher", "scientist", "wissenschaftl"),
     "Researcher"),
    (("engineer", "developer"), "Engineer"),
    (("student", "intern", "master"), "Student / intern"),
    (("consultant", "adviser", "advisor", "analyst"), "Adviser / analyst"),
    (("physician", "psychiatrist", "psychologist", "clinician"), "Clinician"),
]

SECTORS = {
    "education": "University", "company": "Company lab", "nonprofit": "Non-profit",
    "government": "Government", "facility": "Research facility",
    "healthcare": "Healthcare", "archive": "Archive", "other": "Other",
}

# Where the institution came from a paper byline there is no catalogue record to
# read a sector from, so it is read from the name instead.  Only unambiguous
# cases are named; anything else is left blank rather than guessed.
UNIVERSITY_WORDS = ("universit", "college", "école", "ecole", "hochschule",
                    "polytech", "politec", "institute of technology", "school of",
                    "akademi", "academy of sciences", "eth ", "epfl", "mit",
                    "kaist", "tsinghua", "peking")
KNOWN_LABS = {
    "anthropic": "Company lab", "openai": "Company lab",
    "google": "Company lab", "deepmind": "Company lab",
    "google deepmind": "Company lab", "microsoft": "Company lab",
    "meta": "Company lab", "meta ai": "Company lab", "apple": "Company lab",
    "amazon": "Company lab", "aws": "Company lab", "ibm": "Company lab",
    "nvidia": "Company lab", "huawei": "Company lab", "alibaba": "Company lab",
    "tencent": "Company lab", "bytedance": "Company lab", "baidu": "Company lab",
    "cohere": "Company lab", "mistral ai": "Company lab",
    "hugging face": "Company lab", "scale ai": "Company lab",
    "xai": "Company lab", "salesforce": "Company lab", "adobe": "Company lab",
    "apollo research": "Independent lab", "redwood research": "Independent lab",
    "truthful ai": "Independent lab", "eleutherai": "Independent lab",
    "epoch ai": "Independent lab", "palisade research": "Independent lab",
    "metr": "Independent lab", "far ai": "Independent lab",
    "ai impacts": "Independent lab", "andon labs": "Independent lab",
    "alan turing institute": "Research facility",
    "ai safety institute": "Government", "rand": "Non-profit",
}


def sector(rec):
    """(sector, whether it was read from the catalogue or from the name)."""
    catalogue = SECTORS.get(rec.get("institution_type") or "")
    if catalogue:
        return catalogue
    name = (rec.get("institution") or "").lower().strip()
    if not name:
        return ""
    for key, label in KNOWN_LABS.items():
        if name == key or name.startswith(key + " ") or f" {key}" in name:
            return label + " (from the name)"
    if any(w in name for w in ("hospital", "clinic", "medical cent",
                               "medical school", "health system", "infirmary")):
        return "Healthcare (from the name)"
    if any(w in name for w in UNIVERSITY_WORDS):
        return "University (from the name)"
    return ""


# ------------------------------------------------------------------- derivations
def career(rec):
    a, b = rec.get("first_pub_year"), rec.get("last_pub_year")
    return (b - a + 1) if (a and b and b >= a) else 0


def role_band(rec):
    """Return (band, basis). ORCID is a statement; anything else is inference."""
    title = (rec.get("orcid_role") or "").strip()
    if title:
        low = title.lower()
        for keys, label in ROLE_WORDS:
            if any(k in low for k in keys):
                return label, f"Stated in ORCID: “{title[:60]}”"
        return title[:40], f"Stated in ORCID: “{title[:60]}”"

    w = rec.get("works_count") or 0
    h = rec.get("h_index") or 0
    span = career(rec)
    src = (rec.get("metrics_source") or "publication record").lower()
    if not w and not h:
        return "Not established", "No publication metrics in any source"
    if w >= 100 and h <= 5:
        return ("Not established",
                f"{w} works against an h-index of {h}: the record is "
                f"inconsistent, so no band is inferred from it")
    if w <= 2 and h <= 1:
        return ("Not established",
                f"Only {w} indexed work(s) in {src}, which is too little to place "
                f"anyone - it is not evidence of juniority")
    if h >= 40 or (w >= 150 and span >= 15):
        return "Professor / lab leader", f"Inferred: h={h}, {w} works ({src})"
    if h >= 20 or w >= 60:
        return "Senior researcher / PI", f"Inferred: h={h}, {w} works ({src})"
    if h >= 8 or w >= 20:
        return "Mid-career researcher", f"Inferred: h={h}, {w} works ({src})"
    if w >= 6 or h >= 3:
        return "Early-career researcher", f"Inferred: h={h}, {w} works ({src})"
    if w >= 3:
        return ("Junior / doctoral researcher",
                f"Inferred: h={h}, {w} works, record begins "
                f"{rec.get('first_pub_year') or 'unknown'} ({src})")
    return ("Not established",
            f"Only {w} indexed works in {src}; too little to place anyone")


def fit_categories(rec):
    scores = rec.get("focus_scores") or {}
    ordered = sorted(scores.items(), key=lambda kv: -kv[1])
    return [FOCUS[k][0] for k, v in ordered if k in FOCUS][:4]


def fit_score(rec):
    """0-100 prioritisation aid: evidence of fit, then traction, then recency."""
    import math
    # log-scaled so that the strongest matches separate from each other instead
    # of all sitting at the ceiling
    s = 22 * math.log1p((rec.get("score") or 0) / 12.0)
    s += math.log1p(rec.get("cited_by_count") or 0) * 2.5
    s += (rec.get("h_index") or 0) * 0.3
    s += min(10, (rec.get("matched_works") or 0) * 1.2)
    if (rec.get("last_pub_year") or 0) >= 2025:
        s += 6
    if rec.get("seed_papers"):
        s += 12
    if rec.get("institution"):
        s += 3
    if rec.get("identity_flag"):
        s -= 25
    return round(max(0.0, min(100.0, s)), 1)


def priority(rec):
    """A/B/C, on the same principle as the EEG list: core match first.

    Priority A has to be actionable, so it needs a place to write to (an
    institution or an address in hand; an ORCID alone is a way to identify
    someone, not a way to reach them) and a record that is still current.
    """
    if rec.get("identity_flag"):
        return "C"
    core = FOCUS.get(rec.get("primary_focus"), (None,) * 5)[4]
    reachable = bool(rec.get("institution") or rec.get("email"))
    routed = reachable or bool(rec.get("orcid"))
    last = rec.get("last_pub_year") or 0
    matched = rec.get("matched_works") or 0
    if rec.get("seed_papers") and reachable and last >= 2022:
        return "A"
    if core and reachable and matched >= 3 and last >= 2024:
        return "A"
    if rec.get("seed_papers") and routed:
        return "B"
    if core and routed and matched >= 1 and last >= 2022:
        return "B"
    if routed and matched >= 3 and last >= 2022:
        return "B"
    return "C"


def why_relevant(rec):
    """One sentence quoting the person's own work."""
    best = rec.get("best_work") or {}
    title = (best.get("title") or "").strip()
    year = best.get("year")
    pos = {"first": "first author", "last": "last author",
           "middle": "co-author"}.get(best.get("position"), "author")
    seeds = rec.get("seed_papers") or []
    if seeds:
        return (f"Named on ‘{seeds[0][:90]}’, a source in the AI-DSM "
                f"v1.3 registry; {pos} of ‘{title[:90]}’ ({year}).")
    cites = best.get("cited_by")
    tail = f", cited {cites:,} times" if cites else ""
    return f"{pos.capitalize()} of ‘{title[:110]}’ ({year}){tail}."


def email_route(rec):
    """How the address is obtained for this person. Never a guessed address."""
    orcid = rec.get("orcid")
    src = rec.get("email_source") or ""
    if rec.get("email") and src.startswith("ORCID"):
        return (f"Already held: published by the researcher in their own ORCID "
                f"record (orcid.org/{orcid}).")
    if rec.get("email"):
        return f"Already held: {src[0].lower() + src[1:]}"
    corr = rec.get("corresponding_on") or []
    if corr:
        best = rec.get("best_work") or {}
        doi = best.get("doi") or ""
        return (f"Corresponding author on ‘{corr[0][:80]}’"
                + (f" (doi.org/{doi})" if doi else "")
                + " - the address is printed in that paper; read it there.")
    if rec.get("orcid_url"):
        return (f"ORCID record orcid.org/{orcid} lists {rec['orcid_url'][:60]} - "
                f"take the address from that page.")
    if rec.get("institution") and rec.get("institution_homepage"):
        return (f"Institutional directory: search the name at "
                f"{rec['institution_homepage'][:52]}.")
    if rec.get("institution"):
        return (f"Institutional directory lookup at {rec['institution'][:52]}; "
                f"then the group or lab page.")
    if orcid:
        return (f"ORCID record orcid.org/{orcid}; no institution is indexed, so "
                f"work from the paper's contact footnote.")
    return "No route established - chase by hand."


def email_confidence(rec):
    """Same vocabulary as the EEG contact lists, applied to what is known here."""
    mx = (rec.get("domain_mail_check") or "")
    if rec.get("email"):
        if mx.startswith("MX"):
            return "High", "Address published by the researcher; domain accepts mail"
        if mx.startswith("A-only") or mx.startswith("no mail"):
            return "Medium", "Address published, but the domain shows no live MX"
        return "Medium", "Address published; domain not checked on this run"
    if rec.get("corresponding_on"):
        return "Medium", "No address held; it is printed in a named paper"
    if rec.get("institution"):
        return "Low", "No address held; institution known, directory lookup needed"
    return "None", "No address and no institution; chase by hand"


def outreach_angle(rec):
    """Specific to this person's own work and to the workstream that needs them."""
    key = rec.get("primary_focus")
    label, wp, groups, ask, core = FOCUS.get(
        key, ("Adjacent research", "WP9", "-",
              "Colloquium invitation and methods exchange", False))
    best = rec.get("best_work") or {}
    title = (best.get("title") or "").strip()
    seeds = rec.get("seed_papers") or []
    band, _ = role_band(rec)

    if seeds:
        lead = (f"Cited in the v1.3 source registry through ‘{seeds[0][:70]}’. "
                f"Ask: {ask} ({wp}).")
    else:
        lead = f"Ask: {ask} ({wp}), on the strength of ‘{title[:70]}’."
    if groups and groups.endswith("(new in v1.3)"):
        lead += (" This group is new in v1.3, so there is no established "
                 "reviewer pool for it.")
    if band.startswith(("Professor", "Director", "Senior")):
        lead += " Approach as reviewer or panel member first."
    elif band.startswith(("Doctoral", "Early", "Junior", "Student")):
        lead += " Approach for hands-on collaboration, not as a figurehead."
    if rec.get("identity_flag"):
        lead += " Confirm identity before writing: see the verification column."
    if not rec.get("institution"):
        lead += " No institution is indexed for this person; confirm affiliation."
    kind = (rec.get("best_work") or {}).get("kind") or ""
    if kind.startswith("search") and (rec.get("matched_works") or 0) <= 1:
        lead += (" This is a single topic-level match from a phrase search, not "
                 "a link to the study's own sources: read the paper and confirm "
                 "the fit before writing.")
    return lead


def verification_note(rec):
    bits = []
    if rec.get("identity_flag"):
        bits.append(rec["identity_flag"])
    src = rec.get("institution_source") or ""
    if src.startswith("OpenAlex last-known"):
        bits.append("Institution and country are an OpenAlex catalogue "
                    "inference - no byline and no ORCID entry - which is the "
                    "weakest source in this file and is routinely wrong for "
                    "people at independent labs; verify before use")
    if not rec.get("metrics_source"):
        bits.append("No publication metrics in any source, so the role band is "
                    "not established")
    w = rec.get("works_count") or 0
    h = rec.get("h_index") or 0
    if w >= 100 and h <= 5:
        bits.append(f"Metrics look inconsistent ({w} works against an h-index of "
                    f"{h}); the profile may merge several people or a preprint "
                    "series, so check it before relying on the role band")
    oa = rec.get("institution_openalex") or ""
    org = rec.get("institution") or ""
    if oa and org and oa != org:
        generic = {"university", "universite", "institute", "institut",
                   "research", "college", "school", "center", "centre",
                   "national", "technology", "science", "sciences", "state",
                   "united", "states", "kingdom", "academy", "laboratory"}

        def toks(t):
            return {w for w in re.split(r"[^a-z]+", t.lower())
                    if len(w) >= 5 and w not in generic}

        if not (toks(oa) & toks(org)):
            bits.append("OpenAlex's catalogue links this person to "
                        "\u201c" + oa[:40] + "\u201d; this row uses the "
                        "affiliation printed on the paper instead")

    return "; ".join(bits)


# ------------------------------------------------------------------ sheet helpers
class Book:
    def __init__(self, path):
        self.wb = xlsxwriter.Workbook(path, {"constant_memory": False})
        f = self.wb.add_format
        self.title = f({"font_name": "Calibri", "font_size": 18, "bold": True,
                        "font_color": INK})
        self.sub = f({"font_name": "Calibri", "font_size": 10, "italic": True,
                      "font_color": "#4A5F76"})
        self.h2 = f({"font_name": "Calibri", "font_size": 12, "bold": True,
                     "font_color": INK})
        self.head = f({"font_name": "Calibri", "font_size": 9.5, "bold": True,
                       "font_color": "white", "bg_color": INK, "border": 1,
                       "border_color": INK, "text_wrap": True,
                       "valign": "vcenter"})
        self.label = f({"font_name": "Calibri", "font_size": 10, "bold": True,
                        "font_color": INK, "valign": "top", "text_wrap": True})
        self.body = f({"font_name": "Calibri", "font_size": 10, "text_wrap": True,
                       "valign": "top"})
        self.section = f({"font_name": "Calibri", "font_size": 10, "bold": True,
                          "font_color": "white", "bg_color": "#345A7A",
                          "valign": "top"})
        self._cell = {}
        self._num = {}
        self.link = f({"font_name": "Calibri", "font_size": 9, "underline": 1,
                       "font_color": "#0C5C93", "valign": "top", "border": 1,
                       "border_color": RULE, "text_wrap": True})
        self.pri = {
            "A": f({"font_name": "Calibri", "font_size": 9.5, "bold": True,
                    "font_color": "white", "bg_color": GREEN, "border": 1,
                    "border_color": RULE, "align": "center", "valign": "top"}),
            "B": f({"font_name": "Calibri", "font_size": 9.5, "bold": True,
                    "font_color": "white", "bg_color": AMBER, "border": 1,
                    "border_color": RULE, "align": "center", "valign": "top"}),
            "C": f({"font_name": "Calibri", "font_size": 9.5,
                    "font_color": "#4A5F76", "border": 1, "border_color": RULE,
                    "align": "center", "valign": "top"}),
        }

    def cell(self, alt=False):
        if alt not in self._cell:
            base = {"font_name": "Calibri", "font_size": 9.5, "text_wrap": True,
                    "valign": "top", "border": 1, "border_color": RULE}
            if alt:
                base["bg_color"] = LIGHT2
            self._cell[alt] = self.wb.add_format(base)
        return self._cell[alt]

    def num(self, alt=False):
        if alt not in self._num:
            base = {"font_name": "Calibri", "font_size": 9.5, "valign": "top",
                    "align": "center", "border": 1, "border_color": RULE}
            if alt:
                base["bg_color"] = LIGHT2
            self._num[alt] = self.wb.add_format(base)
        return self._num[alt]

    def sheet(self, name, headers, widths, freeze=(1, 0), autofilter=True):
        ws = self.wb.add_worksheet(name)
        ws.hide_gridlines(2)
        for c, (h, w) in enumerate(zip(headers, widths)):
            ws.write(0, c, h, self.head)
            ws.set_column(c, c, w)
        ws.set_row(0, 30)
        if freeze:
            ws.freeze_panes(*freeze)
        ws._headers = headers
        ws._autofilter = autofilter
        return ws

    def close(self):
        self.wb.close()


def wrap_height(text, width=104, line=14, extra=0):
    lines = 1 + (len(text) // width) + text.count("\n")
    return min(210, line * lines + extra)


# ------------------------------------------------------------------------- build
def main():
    path = os.path.join(DATA, "academic_contacts.json")
    if not os.path.exists(path):
        sys.exit(f"missing {path}; run fetch_academic_contacts.py first")
    with open(path) as f:
        data = json.load(f)
    recs = data["authors"]

    for r in recs:
        r["_priority"] = priority(r)
        r["_band"], r["_band_basis"] = role_band(r)
        r["_fit"] = fit_categories(r)
        r["_fitscore"] = fit_score(r)
        r["_conf"], r["_conf_why"] = email_confidence(r)
        r["_route"] = email_route(r)
        r["_why"] = why_relevant(r)
        r["_angle"] = outreach_angle(r)
        r["_verify"] = verification_note(r)
        r["_focus_label"] = FOCUS.get(r.get("primary_focus"),
                                      ("Adjacent research",))[0]
        r["_sector"] = sector(r)
    order = {"A": 0, "B": 1, "C": 2}
    recs.sort(key=lambda r: (order[r["_priority"]], -r["_fitscore"]))

    n = len(recs)
    counts = {
        "institution": sum(1 for r in recs if r["institution"]),
        "country": sum(1 for r in recs if r["country"]),
        "orcid": sum(1 for r in recs if r["orcid"]),
        "metrics": sum(1 for r in recs if r.get("metrics_source")),
        "email": sum(1 for r in recs if r["email"]),
        "department": sum(1 for r in recs if r.get("orcid_department")),
        "role_stated": sum(1 for r in recs
                           if r["_band_basis"].startswith("Stated")),
        "corresponding": sum(1 for r in recs if r.get("corresponding_on")),
        "mx": sum(1 for r in recs
                  if (r.get("domain_mail_check") or "").startswith("MX")),
        "mx_email": sum(1 for r in recs if r["email"]
                        and (r.get("domain_mail_check") or "").startswith("MX")),
        "priority_a": sum(1 for r in recs if r["_priority"] == "A"),
        "priority_b": sum(1 for r in recs if r["_priority"] == "B"),
        "priority_c": sum(1 for r in recs if r["_priority"] == "C"),
        "seeded": sum(1 for r in recs if r.get("seed_papers")),
        "org_orcid": sum(1 for r in recs
                         if (r.get("institution_source") or "").startswith("ORCID")),
        "org_byline": sum(1 for r in recs
                          if (r.get("institution_source") or "").startswith(
                              ("Printed", "Affiliation", "OpenAlex institution"))),
        "org_catalogue": sum(1 for r in recs
                             if (r.get("institution_source") or "").startswith(
                                 "OpenAlex last-known")),
        "flagged": sum(1 for r in recs if r.get("identity_flag")),
    }

    bk = Book(OUT)
    build_readme(bk, data, recs, counts)
    build_contacts(bk, recs)
    build_orgs(bk, recs)
    build_coverage(bk, recs, counts)
    build_fit(bk, recs)
    build_seeds(bk, data)
    build_method(bk, data, recs, counts)
    build_notfound(bk, data)
    bk.close()

    print(f"wrote {OUT}")
    print(f"  {n:,} contacts - A {counts['priority_a']}, B {counts['priority_b']}, "
          f"C {counts['priority_c']}")
    print(f"  institution {counts['institution']} ({counts['institution']/n:.0%}), "
          f"country {counts['country']} ({counts['country']/n:.0%}), "
          f"ORCID {counts['orcid']} ({counts['orcid']/n:.0%}), "
          f"metrics {counts['metrics']} ({counts['metrics']/n:.0%}), "
          f"addresses {counts['email']}")


# ------------------------------------------------------------------------ README
def build_readme(bk, data, recs, c):
    ws = bk.wb.add_worksheet("README")
    ws.hide_gridlines(2)
    ws.set_column("A:A", 3)
    ws.set_column("B:B", 30)
    ws.set_column("C:C", 104)
    n = len(recs)
    ws.write("B2", "AI-DSM · Academic outreach", bk.title)
    ws.write("B3", f"{n:,} researcher contacts for the Behavioural Study of Grown "
                   f"Systems · {VERSION} · {BUILD_DATE} · "
                   f"Licence CC BY-SA 4.0", bk.sub)

    blocks = [
        ("Where this stands today",
         f"{n:,} contacts, built from the papers the AI-DSM v1.3 field manual "
         f"actually cites and from the literature citing them. "
         f"{c['institution']:,} carry an institution ({c['institution']/n:.0%}), "
         f"{c['country']:,} a country, {c['orcid']:,} an ORCID, "
         f"{c['metrics']:,} publication metrics. "
         f"{c['email']:,} carry an email address, every one of them published by "
         f"the researcher in their own ORCID record or printed in a paper. The "
         f"other {n - c['email']:,} rows carry a route to the address instead. "
         f"Nothing here was guessed. What has not happened yet: the citation "
         f"traversal and the author-profile pass both stopped early when the "
         f"day's OpenAlex request allowance ran out, so this list is a floor "
         f"rather than the full harvest - the Method sheet gives the figures and "
         f"what a re-run adds."),
        ("What changed from v1.0",
         "v1.0 was harvested from Crossref because OpenAlex was unreachable that "
         "day. It held 3,337 rows, of which 2,071 had no institution, almost none "
         "had a country, none had an ORCID or citation metrics, and 2,975 were "
         "labelled ‘PhD candidate / junior researcher’ purely because "
         "Crossref showed few works. This version is smaller and attributed: "
         "every row states where it works, what it published, which paper put it "
         "on the list, and how to reach the person."),
        ("What it is not",
         "It is not a mail-merge file. No address was constructed from a naming "
         "pattern, and the Email column is empty wherever no published address "
         "exists. Outreach is one personalised message at a time, with the "
         "purpose disclosed and an opt-out offered. Bulk cold mail to academics "
         "is unlawful in several jurisdictions and, in a field-building "
         "programme, self-defeating."),
        ("How to work through it",
         "Sort is priority A first, then fit score. Start with the A rows in the "
         "focus areas your next milestone needs (Coverage sheet shows where they "
         "are). Read the ‘Why relevant’ column before writing: it "
         "quotes the person's own paper, and a cold email that shows you read it "
         "is the only kind worth sending. The ‘Suggested outreach angle’ "
         "column names the workstream that needs them."),
        ("Reading the columns",
         "Institution, role band, metrics and email each carry a source column. "
         "‘Stated in ORCID’ is the person's own entry. ‘Printed "
         "on …’ is the affiliation line of a named paper. ‘OpenAlex "
         "last-known affiliation’ is a catalogue inference and is the "
         "weakest of the three: verify it before addressing anyone by title or "
         "employer. The Verification column carries any caution that applies to "
         "that row."),
        ("Priority",
         "A — named on a paper the v1.3 source registry cites, or three or "
         "more matched papers in a weight-bearing focus with current activity and "
         "a usable route. B — one matched paper in a weight-bearing focus, "
         "or three elsewhere, active since 2022. C — supporting, older or "
         "unverified. Rows flagged for possible mistaken identity are held at C."),
        ("Coverage of the new trait groups",
         "Groups H (reasoning and effort), I (agentic and tool-use) and J "
         "(relational and influence) are new in the v1.3 manual and have no "
         "established reviewer pool. Three focus areas were built for them and "
         "are counted separately on the Coverage sheet, because reaching those "
         "communities is the part of this list that cannot be borrowed from the "
         "existing alignment network."),
        ("Data protection",
         "Every field is drawn from the public scholarly record or from what the "
         "researcher published in their own ORCID entry. Used for legitimate "
         "academic outreach under the programme's data policy: access-controlled, "
         "corrected or deleted on request to the study office, and never sold, "
         "shared or re-published as a list."),
        ("Rebuild",
         "python3 fetch_academic_contacts.py && python3 build_academic_xlsx.py "
         "in Study Documentation/scripts. The fetch is cached and re-runs cheaply; "
         "the Method sheet explains the request budget that governs how much a "
         "single run can add."),
    ]
    r = 5
    for label, text in blocks:
        ws.write(r, 1, label, bk.label)
        ws.write(r, 2, text, bk.body)
        ws.set_row(r, wrap_height(text))
        r += 1

    r += 1
    ws.write(r, 1, "Sheets in this workbook", bk.h2)
    r += 1
    sheets = [
        ("Contacts", "The list. Priority A first, then fit score."),
        ("By organisation", "Where the contacts cluster, with priority-A counts."),
        ("Coverage", "Contacts and priority A per focus, per country and per role "
                     "band, plus what each field's coverage actually is."),
        ("Fit and workstreams", "Which focus area maps to which workstream and "
                                "which trait groups, and what each is asked for."),
        ("Seed papers", "The v1.3 registry papers used to find people, and "
                        "whether each resolved."),
        ("Method & verification", "Sources, selection, what is verified and what "
                                  "is not, and the limits of this run."),
        ("Not found - chase by hand", "People the programme specifically wants "
                                      "whom the automated pass could not place."),
    ]
    for name, what in sheets:
        ws.write(r, 1, name, bk.label)
        ws.write(r, 2, what, bk.body)
        r += 1


# ---------------------------------------------------------------------- contacts
CONTACT_COLS = [
    ("Priority", 8), ("First name", 16), ("Last name", 18), ("Organisation", 34),
    ("Country", 14), ("Sector", 20), ("Role band", 22), ("Department", 26),
    ("Research focus", 32), ("Why relevant (their own work)", 62),
    ("Email", 26), ("Email route", 62), ("Email confidence", 13),
    ("Email source", 40), ("Domain mail check", 24),
    ("Suggested outreach angle", 66), ("Fit categories", 34), ("Fit score", 8),
    ("Works", 8), ("Citations", 9), ("h-index", 8), ("i10", 7),
    ("First year", 8), ("Last year", 8), ("Papers matched", 9),
    ("Top topics", 44), ("ORCID", 20), ("OpenAlex profile", 34),
    ("Organisation source", 40), ("Role band basis", 34), ("Metrics source", 22),
    ("Verification", 52), ("Full affiliation as printed", 54),
]


def build_contacts(bk, recs):
    headers = [h for h, _ in CONTACT_COLS]
    widths = [w for _, w in CONTACT_COLS]
    ws = bk.sheet("Contacts", headers, widths, freeze=(1, 3))
    for i, r in enumerate(recs, start=1):
        alt = i % 2 == 0
        cf, nf = bk.cell(alt), bk.num(alt)
        ws.write(i, 0, r["_priority"], bk.pri[r["_priority"]])
        ws.write(i, 1, r["first_name"], cf)
        ws.write(i, 2, r["last_name"], cf)
        ws.write(i, 3, r["institution"], cf)
        ws.write(i, 4, r["country"] or r["country_code"], cf)
        ws.write(i, 5, r["_sector"], cf)
        ws.write(i, 6, r["_band"], cf)
        ws.write(i, 7, r.get("orcid_department", ""), cf)
        ws.write(i, 8, r["_focus_label"], cf)
        ws.write(i, 9, r["_why"], cf)
        ws.write(i, 10, r["email"], cf)
        ws.write(i, 11, r["_route"], cf)
        ws.write(i, 12, r["_conf"], cf)
        ws.write(i, 13, r.get("email_source", ""), cf)
        ws.write(i, 14, r.get("domain_mail_check", ""), cf)
        ws.write(i, 15, r["_angle"], cf)
        ws.write(i, 16, " · ".join(r["_fit"]), cf)
        ws.write_number(i, 17, r["_fitscore"], nf)
        ws.write_number(i, 18, r.get("works_count") or 0, nf)
        ws.write_number(i, 19, r.get("cited_by_count") or 0, nf)
        ws.write_number(i, 20, r.get("h_index") or 0, nf)
        ws.write_number(i, 21, r.get("i10_index") or 0, nf)
        ws.write(i, 22, r.get("first_pub_year") or "", nf)
        ws.write(i, 23, r.get("last_pub_year") or "", nf)
        ws.write_number(i, 24, r.get("matched_works") or 0, nf)
        ws.write(i, 25, "; ".join(t["name"] for t in (r.get("topics") or [])[:3]
                                  if t.get("name")), cf)
        if r["orcid"]:
            ws.write_url(i, 26, f"https://orcid.org/{r['orcid']}", bk.link,
                         r["orcid"])
        else:
            ws.write(i, 26, "", cf)
        ws.write_url(i, 27, f"https://openalex.org/{r['openalex_id']}", bk.link,
                     f"openalex.org/{r['openalex_id']}")
        ws.write(i, 28, r.get("institution_source", ""), cf)
        ws.write(i, 29, r["_band_basis"], cf)
        ws.write(i, 30, r.get("metrics_source", ""), cf)
        ws.write(i, 31, r["_verify"], cf)
        ws.write(i, 32, (r.get("full_affiliation") or "")[:300], cf)
    ws.autofilter(0, 0, len(recs), len(headers) - 1)


# --------------------------------------------------------------- by organisation
def build_orgs(bk, recs):
    ws = bk.sheet("By organisation",
                  ["Organisation", "Country", "Sector", "Contacts", "Priority A",
                   "Addresses held", "Research focuses represented"],
                  [50, 18, 14, 10, 11, 13, 76], freeze=(1, 1))
    agg = defaultdict(lambda: {"n": 0, "a": 0, "mail": 0, "c": Counter(),
                               "f": Counter(), "sec": Counter()})
    for r in recs:
        key = r["institution"] or "(no institution indexed)"
        d = agg[key]
        d["n"] += 1
        d["a"] += r["_priority"] == "A"
        d["mail"] += bool(r["email"])
        if r["country"]:
            d["c"][r["country"]] += 1
        if r["_sector"]:
            d["sec"][r["_sector"].replace(" (from the name)", "")] += 1
        d["f"][r["_focus_label"]] += 1
    rows = sorted(agg.items(), key=lambda kv: (-kv[1]["n"], kv[0]))
    for i, (name, d) in enumerate(rows, start=1):
        alt = i % 2 == 0
        cf, nf = bk.cell(alt), bk.num(alt)
        ws.write(i, 0, name, cf)
        ws.write(i, 1, "; ".join(k for k, _ in d["c"].most_common(2)), cf)
        ws.write(i, 2, (d["sec"].most_common(1)[0][0] if d["sec"] else ""), cf)
        ws.write_number(i, 3, d["n"], nf)
        ws.write_number(i, 4, d["a"], nf)
        ws.write_number(i, 5, d["mail"], nf)
        ws.write(i, 6, "; ".join(k for k, _ in d["f"].most_common(5)), cf)
    ws.autofilter(0, 0, len(rows), 6)


# ---------------------------------------------------------------------- coverage
def build_coverage(bk, recs, c):
    ws = bk.wb.add_worksheet("Coverage")
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 54)
    ws.set_column(1, 1, 12)
    ws.set_column(2, 2, 12)
    ws.set_column(3, 3, 12)
    ws.set_column(4, 4, 62)
    n = len(recs)
    row = [0]

    def header(text):
        ws.write(row[0], 0, text, bk.h2)
        row[0] += 1

    def cols(*names):
        for i, nm in enumerate(names):
            ws.write(row[0], i, nm, bk.head)
        row[0] += 1

    def line(values, note=""):
        alt = row[0] % 2 == 0
        ws.write(row[0], 0, values[0], bk.cell(alt))
        for i, v in enumerate(values[1:], start=1):
            if isinstance(v, (int, float)):
                ws.write_number(row[0], i, v, bk.num(alt))
            else:
                ws.write(row[0], i, v, bk.cell(alt))
        if note:
            ws.write(row[0], len(values), note, bk.cell(alt))
        row[0] += 1

    header("Contacts by research focus")
    cols("Research focus", "Contacts", "Priority A", "Addresses",
         "Workstream and trait groups")
    by_focus = defaultdict(lambda: [0, 0, 0])
    for r in recs:
        d = by_focus[r["_focus_label"]]
        d[0] += 1
        d[1] += r["_priority"] == "A"
        d[2] += bool(r["email"])
    focus_start = row[0]
    for label, d in sorted(by_focus.items(), key=lambda kv: -kv[1][0]):
        meta = next((v for v in FOCUS.values() if v[0] == label), None)
        note = f"{meta[1]} · groups {meta[2]}" if meta else ""
        line([label, d[0], d[1], d[2]], note)
    focus_end = row[0] - 1
    row[0] += 1

    header("Contacts by country")
    cols("Country", "Contacts", "Priority A", "Addresses")
    by_country = defaultdict(lambda: [0, 0, 0])
    for r in recs:
        key = r["country"] or "(not stated in any source)"
        d = by_country[key]
        d[0] += 1
        d[1] += r["_priority"] == "A"
        d[2] += bool(r["email"])
    country_rows = sorted(by_country.items(), key=lambda kv: -kv[1][0])
    country_start = row[0]
    for label, d in country_rows:
        line([label, d[0], d[1], d[2]])
    country_end = row[0] - 1
    row[0] += 1

    header("Contacts by role band")
    cols("Role band", "Contacts", "Priority A", "Stated in ORCID")
    standard = {lab for _, lab in ROLE_WORDS} | {
        "Professor / lab leader", "Senior researcher / PI",
        "Mid-career researcher", "Early-career researcher",
        "Junior / doctoral researcher", "Not established"}
    by_band = defaultdict(lambda: [0, 0, 0])
    for r in recs:
        band = r["_band"] if r["_band"] in standard else \
            "Other title stated in ORCID"
        d = by_band[band]
        d[0] += 1
        d[1] += r["_priority"] == "A"
        d[2] += r["_band_basis"].startswith("Stated")
    for label, d in sorted(by_band.items(), key=lambda kv: -kv[1][0]):
        line([label, d[0], d[1], d[2]])
    row[0] += 1

    header("What each field actually covers")
    cols("Field", "Rows", "Share", "", "Where it comes from")
    fields = [
        ("Institution", c["institution"],
         "ORCID employment, a paper byline, or the OpenAlex catalogue — the "
         "Organisation source column says which for every row"),
        ("Country", c["country"],
         "Read from the byline text or from the institution record; left empty "
         "rather than inferred from a city name"),
        ("ORCID", c["orcid"], "OpenAlex author record or the paper byline"),
        ("Publication metrics", c["metrics"],
         "OpenAlex author profile where one was fetched, otherwise the Semantic "
         "Scholar author record"),
        ("Role band stated by the person", c["role_stated"],
         "ORCID employment entry; the rest are inferred from the publication "
         "record and labelled as inferred"),
        ("Department", c["department"], "ORCID employment entry"),
        ("Email address held", c["email"],
         "Published by the researcher in ORCID, or printed in a paper's "
         "affiliation line"),
        ("Corresponding author on a matched paper", c["corresponding"],
         "OpenAlex authorship flag — for these the address is printed in "
         "the paper even where it is not in this file"),
        ("Address domain with a live MX record", c["mx_email"],
         "DNS check run on the build date against the domain of each address "
         f"held; {c['mx'] - c['mx_email']:,} further rows have a live mail "
         "domain for the institution but no address yet"),
        ("Flagged for possible mistaken identity", c["flagged"],
         "Profile publishes in an unrelated science; held at priority C"),
    ]
    for label, val, note in fields:
        line([label, val, f"{val / max(1, n):.0%}", ""], note)

    ch = bk.wb.add_chart({"type": "bar"})
    ch.add_series({"name": "Contacts",
                   "categories": ["Coverage", focus_start, 0, focus_end, 0],
                   "values": ["Coverage", focus_start, 1, focus_end, 1],
                   "fill": {"color": ACCENT}})
    ch.add_series({"name": "Priority A",
                   "categories": ["Coverage", focus_start, 0, focus_end, 0],
                   "values": ["Coverage", focus_start, 2, focus_end, 2],
                   "fill": {"color": INK}})
    ch.set_title({"name": "Contacts and priority A by research focus"})
    ch.set_size({"width": 720, "height": 420})
    ws.insert_chart(row[0] + 1, 0, ch)

    ch2 = bk.wb.add_chart({"type": "column"})
    top = min(country_end, country_start + 14)
    ch2.add_series({"name": "Contacts",
                    "categories": ["Coverage", country_start, 0, top, 0],
                    "values": ["Coverage", country_start, 1, top, 1],
                    "fill": {"color": ACCENT2}})
    ch2.set_title({"name": "Contacts by country (top 15)"})
    ch2.set_legend({"none": True})
    ch2.set_size({"width": 720, "height": 330})
    ws.insert_chart(row[0] + 24, 0, ch2)


# ------------------------------------------------------------ fit and workstreams
def build_fit(bk, recs):
    ws = bk.sheet("Fit and workstreams",
                  ["Research focus", "Workstream", "Trait groups reached",
                   "Contacts", "Priority A", "What the study asks of them",
                   "Weight-bearing in year one"],
                  [40, 14, 20, 10, 11, 60, 14], freeze=(1, 1))
    counts = defaultdict(lambda: [0, 0])
    for r in recs:
        d = counts[r["_focus_label"]]
        d[0] += 1
        d[1] += r["_priority"] == "A"
    rows = []
    for key, (label, wp, groups, ask, core) in FOCUS.items():
        d = counts.get(label, [0, 0])
        rows.append((label, wp, groups, d[0], d[1], ask,
                     "Yes" if core else "Supporting"))
    rows.sort(key=lambda x: (-x[3], x[0]))
    for i, row in enumerate(rows, start=1):
        alt = i % 2 == 0
        cf, nf = bk.cell(alt), bk.num(alt)
        ws.write(i, 0, row[0], cf)
        ws.write(i, 1, row[1], cf)
        ws.write(i, 2, row[2], cf)
        ws.write_number(i, 3, row[3], nf)
        ws.write_number(i, 4, row[4], nf)
        ws.write(i, 5, row[5], cf)
        ws.write(i, 6, row[6], cf)
    ws.autofilter(0, 0, len(rows), 6)

    r = len(rows) + 3
    ws.write(r, 0, "Why these categories", bk.h2)
    text = (
        "The v1.0 workbook used seven categories written for a 40-trait "
        "catalogue. The v1.3 manual carries 90 traits in ten groups, three of "
        "them new: H reasoning and effort, I agentic and tool-use, J relational "
        "and influence. Three focus areas were added for those groups, and a "
        "fourth for evaluation science and measurement validity, which is what "
        "WP2 needs and what the v1.0 list had no way to find. The agentic and "
        "relational communities are largely outside the alignment network the "
        "rest of this list draws on: the agentic failures have a public incident "
        "record and the relational ones have active litigation, so the people "
        "who work on them sit in software engineering, human-computer "
        "interaction, clinical psychology and law as often as in machine "
        "learning.")
    ws.merge_range(r + 1, 0, r + 1, 6, text, bk.body)
    ws.set_row(r + 1, wrap_height(text, width=150, line=15))


# ------------------------------------------------------------------- seed papers
def build_seeds(bk, data):
    seeds = data.get("seed_papers") or []
    ws = bk.sheet("Seed papers",
                  ["Registry entry", "Paper", "Identifier", "Focus area",
                   "Resolved in OpenAlex", "Year", "Citations",
                   "Authors on the record"],
                  [12, 64, 30, 34, 17, 8, 10, 12], freeze=(1, 2))
    seeds = sorted(seeds, key=lambda s: (not s.get("resolved"),
                                         s.get("focus") or "",
                                         s.get("registry_ref") or 0))
    rescued = data.get("seeds_rescued_by_title") or {}
    for i, s in enumerate(seeds, start=1):
        alt = i % 2 == 0
        cf, nf = bk.cell(alt), bk.num(alt)
        label = FOCUS.get(s.get("focus"), ("",))[0]
        ws.write(i, 0, f"#{s.get('registry_ref')}", nf)
        ws.write(i, 1, s.get("label", ""), cf)
        ws.write(i, 2, s.get("identifier", ""), cf)
        ws.write(i, 3, label, cf)
        if s.get("resolved"):
            note = "Yes"
            if s.get("identifier") in rescued:
                note = ("Matched by title to the indexed version: "
                        + (rescued[s["identifier"]].get("matched_title") or ""))
            ws.write(i, 4, note, cf)
        else:
            ws.write(i, 4, "No - not indexed under this identifier", cf)
        ws.write(i, 5, s.get("year") or "", nf)
        ws.write_number(i, 6, s.get("cited_by") or 0, nf)
        ws.write_number(i, 7, s.get("authors") or 0, nf)
    ws.autofilter(0, 0, len(seeds), 7)

    r = len(seeds) + 3
    ws.write(r, 0, "How to read this sheet", bk.h2)
    text = ("Every paper listed here is an entry in the AI-DSM v1.3 source "
            "registry, quoted by its registry number and by the identifier the "
            "registry prints. The harvest resolved each one in OpenAlex and took "
            "its authors, then took the authors of the most-cited works citing "
            "it. A paper marked ‘not indexed under this identifier’ is "
            "usually an arXiv preprint that OpenAlex holds only as its journal "
            "version; where the same title was found among the harvested works "
            "the match is stated in full. Nothing was substituted silently.")
    ws.merge_range(r + 1, 0, r + 1, 7, text, bk.body)
    ws.set_row(r + 1, wrap_height(text, width=170, line=15))


# ------------------------------------------------------- method and verification
def build_method(bk, data, recs, c):
    ws = bk.wb.add_worksheet("Method & verification")
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 34)
    ws.set_column(1, 1, 112)
    n = len(recs)
    log = data
    cost = log.get("openalex_cost_usd", 0)
    budget_gone = log.get("openalex_budget_exhausted")
    row = [0]

    def sec(title):
        ws.write(row[0], 0, title, bk.section)
        ws.write(row[0], 1, "", bk.section)
        row[0] += 1

    def item(label, text):
        ws.write(row[0], 0, label, bk.label)
        ws.write(row[0], 1, text, bk.body)
        ws.set_row(row[0], wrap_height(text, width=112))
        row[0] += 1

    def gap():
        row[0] += 1

    ws.write(row[0], 0, "Method and verification", bk.title)
    row[0] += 2

    item("Purpose",
         "Outreach list for the AI-DSM programme: the Behavioural Study of Grown "
         "Systems, which operationalises the AI-DSM v1.3 field manual (90 traits, "
         "ten groups, 416 registry sources). The people here are wanted as "
         "reviewers, panel members, partner labs and collaborators across WP1 to "
         "WP9.")
    item("Built", f"{BUILD_DATE}. Generated {log.get('generated', '')} by "
                  f"fetch_academic_contacts.py, then built by "
                  f"build_academic_xlsx.py.")
    item("Contacts", f"{n:,} - priority A {c['priority_a']:,}, B "
                     f"{c['priority_b']:,}, C {c['priority_c']:,}.")
    gap()

    sec("WHERE THE PEOPLE COME FROM")
    item("Selection",
         f"{log.get('seeds_resolved', 0)} of {log.get('seeds_total', 0)} papers "
         f"from the v1.3 source registry were resolved in OpenAlex and their "
         f"authors taken; the most-cited works citing each of them were then "
         f"harvested, and quoted phrase searches were run per focus area. "
         f"{log.get('corpus_works', 0):,} distinct works were read, yielding "
         f"{log.get('candidates', 0):,} candidate authors, of whom "
         f"{log.get('candidates_above_floor', 0):,} cleared the evidence floor "
         f"(a score of {log.get('min_score', 10)}, which is roughly one "
         f"first-authored paper in a matched area).")
    item("Why seeds, not topics",
         "v1.0 swept broad OpenAlex topics, which is why it filled with people "
         "who had written one loosely related paper. Starting from the papers the "
         "manual itself cites, and from the work citing them, produces a list "
         "whose every row can name the paper that put it there.")
    item("Deduplication",
         "By OpenAlex author ID. Names are not merged across IDs. Where a "
         "profile's own topics sit in an unrelated science, the row is flagged in "
         "the Verification column and held at priority C rather than being "
         "presented as the right person: OpenAlex does attach AI preprints to "
         "same-named researchers in other fields.")
    item("Excluded",
         f"Papers with more than 30 authors are not used for harvesting (60 for "
         f"a seed paper), because a name on a large collaboration says nothing "
         f"about what that person works on: "
         f"{log.get('mega_author_works_skipped', 0):,} works were skipped on that "
         f"rule. Candidates were dropped where there was no institution, no ORCID "
         f"and no address anywhere ({(log.get('dropped') or {}).get('no_route', 0):,}), "
         f"where the record held a single work "
         f"({(log.get('dropped') or {}).get('thin_record', 0):,}), and where "
         f"nothing had been published since 2021 "
         f"({(log.get('dropped') or {}).get('inactive', 0):,}).")
    gap()

    sec("THE THREE SOURCES, AND WHAT EACH IS USED FOR")
    item("OpenAlex (openalex.org)",
         f"Identity, ORCID, institutions, countries, publication and citation "
         f"metrics, topics, and the citation graph used to find people. "
         f"{log.get('openalex_requests', 0):,} requests this run "
         f"({log.get('openalex_cache_hits', 0):,} served from the local cache), "
         f"in the polite pool as {log.get('mailto', '')}.")
    item("Semantic Scholar",
         f"Publication and citation counts and h-index for people whose OpenAlex "
         f"author profile was not fetched. {log.get('s2_papers_matched', 0):,} "
         f"papers matched; metrics were taken only where the name matched "
         f"unambiguously inside that one paper's author list. "
         f"{sum(1 for r in recs if r.get('metrics_source', '').startswith('Semantic')):,} "
         f"rows carry Semantic Scholar metrics, marked as such in the Metrics "
         f"source column.")
    item("ORCID public API",
         f"The researcher's own statement of where they work. "
         f"{log.get('orcid_records', 0):,} public records were read; "
         f"{c['role_stated']:,} rows take their role band from an ORCID "
         f"employment entry, {c['department']:,} take a department, and "
         f"{sum(1 for r in recs if (r.get('email_source') or '').startswith('ORCID')):,} "
         f"take an email address the researcher published there.")
    item("Affiliation precedence",
         "ORCID employment first, then the affiliation printed on a paper from "
         "2022 or later, then OpenAlex's last-known institution. The printed "
         "byline outranks the catalogue because OpenAlex's entity matcher "
         "misfires on independent labs: in this corpus it sent Apollo Research to "
         "‘Apollo Hospitals’, Truthful AI to ‘Truth Initiative’ "
         "and Anthropic to the ‘American Anthropological Association’. "
         f"Every row states which source its organisation came from: "
         f"{c['org_orcid']:,} come from an ORCID employment entry, "
         f"{c['org_byline']:,} from a printed byline and "
         f"{c['org_catalogue']:,} from the OpenAlex catalogue alone. Those "
         f"last {c['org_catalogue']:,} are the weakest rows in the file and "
         f"each carries a caution in the Verification column.")
    gap()

    sec("EMAIL ADDRESSES: WHAT IS HERE AND WHAT IS NOT")
    item("Not pre-filled, and why",
         f"Neither OpenAlex nor Semantic Scholar carries email addresses, and no "
         f"address in this file was constructed from a naming pattern, inferred "
         f"from a domain, or scraped from a staff page. {c['email']:,} rows carry "
         f"an address because the researcher published one: in their own ORCID "
         f"record, or in the affiliation line of a paper. The remaining "
         f"{n - c['email']:,} rows carry an Email route instead.")
    item("Email route",
         "Reads as an instruction, and names the paper wherever the paper is the "
         "source. In order of strength: an address already held; corresponding "
         "author on a named paper, where the address is printed in that paper "
         f"({c['corresponding']:,} rows); a lab or personal page listed in the "
         "ORCID record; an institutional directory lookup; and, for rows with "
         "neither institution nor page, chase by hand.")
    item("Email confidence",
         "High - an address is held and its domain has a live MX record. "
         "Medium - an address is held but the domain shows no MX, or no address "
         "is held and it is printed in a named paper. Low - no address held, "
         "institution known, directory lookup needed. None - no address and no "
         "institution. The grade describes the route as much as the address, "
         "which is a weaker claim than the EEG contact lists make, and is graded "
         "that way deliberately.")
    item("Domain mail check",
         f"DNS MX lookup, run live on the build date. It is run against the "
         f"domain of the address where one is held ({c['mx_email']:,} of "
         f"{c['email']:,} resolve to a live mail exchanger) and against the "
         f"institution's own web domain where no address is held, which tells "
         f"you only that the organisation accepts mail. Mailbox-level "
         f"verification is not possible from here: outbound port 25 is blocked, "
         f"and most academic and corporate mail servers accept all recipients or "
         f"refuse probes in any case. Treat an address as published and "
         f"plausible, not as pinged today.")
    item("Expected bounce rate",
         "Academic and industry-lab addresses decay as people move. Expect "
         "roughly 5 to 10 per cent to bounce, concentrated in the junior rows and "
         "in the frontier-lab rows, where people move often. Send in batches by "
         "priority and prune on the first bounce report.")
    gap()

    sec("HOW THE DERIVED COLUMNS WERE DERIVED")
    item("Role band",
         "Two routes, and the Role band basis column says which. Where the person "
         "has an ORCID employment entry, the band is their own stated job title, "
         "normalised. Otherwise it is inferred from the publication record: "
         "h-index 40 or more, or 150 works over 15 years, reads as professor or "
         "lab leader; h-index 20 or 60 works as senior researcher; h-index 8 or "
         "20 works as mid-career; six works as early-career; below that, junior "
         "or doctoral. Where no source carries metrics at all the band is ‘not "
         "established’ rather than guessed. This replaces the v1.0 rule, "
         "which read a thin Crossref record as juniority and so labelled 2,975 of "
         "3,337 people PhD candidates.")
    item("Research focus",
         "Assigned from which seed papers, citing works and phrase searches "
         "matched the person, not from keywords in their profile. The Fit and "
         "workstreams sheet maps each focus to its workstream and to the trait "
         "groups it reaches.")
    item("Fit score",
         "0 to 100. Weighted evidence of fit (which papers matched, and whether "
         "the person was first or last author), citation traction, h-index, "
         "number of matched papers, recency, and a bonus for being named on a "
         "registry paper; a flagged identity costs 25 points. A prioritisation "
         "aid, not a judgement of quality.")
    item("Priority",
         "A - named on a paper the v1.3 registry cites, or three or more matched "
         "papers in a weight-bearing focus with activity in 2024 or later; and in "
         "both cases somewhere to write to, meaning an institution or an address "
         "in hand. An ORCID on its own identifies a person without reaching them, "
         "so those rows sit at B. B - a registry paper but no reachable "
         "affiliation, or one matched paper in a weight-bearing focus, or three "
         "elsewhere, active since 2022. C - everything else, including every row "
         "flagged for possible mistaken identity. The Coverage sheet shows how "
         "much of each focus area's priority A comes from registry papers: where "
         "it is all of it, that focus has not yet had its phrase searches run.")
    gap()

    sec("WHAT THIS RUN COULD NOT DO")
    item("The OpenAlex request budget",
         f"OpenAlex meters requests. Each response reports its own cost: a phrase "
         f"search costs $0.001 per page and an identifier lookup $0.0001, and the "
         f"free allowance is about $0.10 a day, resetting at midnight UTC. "
         f"Building this workbook spent ${log.get('openalex_spent_today', cost):.4f} "
         f"over {log.get('openalex_requests_today', 0):,} requests on "
         f"{log.get('openalex_day', '')}, which "
         f"{'used the day up' if log.get('openalex_exhausted_today') else 'stayed inside the allowance'}"
         f"; the last run of the day spent ${cost:.4f} because the rest came from "
         f"the local cache. The pipeline is ordered cheapest-first for exactly "
         f"this reason - seeds and citation traversal before phrase searches - "
         f"and every raw response is cached per entity, so nothing already paid "
         f"for is bought twice.")
    item("Coverage achieved, and what a re-run adds",
         f"{log.get('citation_pages', 0)} of {log.get('seeds_resolved', 0)} "
         f"resolved seed papers had their citing literature traversed, and "
         f"{log.get('searches_run', 0)} phrase searches ran, of which "
         f"{log.get('search_requests_spent', 0)} were paid for in this run. "
         f"{log.get('profiles_fetched', 0):,} full OpenAlex author profiles were "
         f"fetched of {log.get('candidates_above_floor', 0):,} candidates above "
         f"the floor. Completing the traversal and the profile pass costs about "
         f"two cents of allowance - roughly a fifth of one day - and would both "
         f"enlarge the list and raise metric coverage from "
         f"{c['metrics'] / max(1, n):.0%} towards complete. Run "
         f"'python3 fetch_academic_contacts.py' again after the reset; the cache "
         f"means nothing already paid for is bought twice.")
    item("Runtime",
         f"{log.get('runtime_seconds', 0)} seconds against a cap of "
         f"{log.get('cap_seconds', 0)} seconds. "
         + ("The cap was reached and the run wrote what it had."
            if log.get("cap_hit") else "The cap was not reached."))
    unrun = log.get("unrun_phrases") or []
    empty = log.get("empty_phrases") or []
    item("Phrase searches still to run",
         ("Every phrase ran and returned work." if not (unrun or empty) else
          ((f"{len(unrun)} phrases were not run because the day's search "
            f"allowance was gone before they came up, so the focus areas they "
            f"serve are covered only by their registry papers: "
            + ", ".join(unrun[:16]) + ". ") if unrun else "")
          + ((f"{len(empty)} ran and returned nothing, which means the phrase is "
              f"too specific to appear verbatim in titles and abstracts and "
              f"should be reworded: " + ", ".join(empty[:10]) + ".")
             if empty else "")))
    gap()

    sec("BEFORE YOU SEND")
    item("One at a time",
         "Every row here is a person who is asked for their time by strangers "
         "several times a week. A message that quotes their own paper, states the "
         "ask in one line and says how long it will take is the only kind that "
         "gets answered. The Why relevant column exists so that this is quick.")
    item("Do not bulk-send",
         "Do not merge this file into a mass-mail tool. If a campaign is needed, "
         "use a service that handles rate limits and unsubscribes, send by "
         "priority band in small batches, and never from a personal mailbox.")
    item("Data protection",
         "Most of these contacts are in the EU or the UK. Outreach to a published "
         "professional address is normally defensible under legitimate interest, "
         "Article 6(1)(f), but you must identify yourself, say where the address "
         "came from, and honour an opt-out immediately. The Email source column "
         "exists so that the first of those can be answered precisely.")
    item("Conflicts of interest",
         "Several rows work for the model developers whose systems the study "
         "tests. That is a reason to talk to them and a reason to log the "
         "contact: record every approach and response in the programme's "
         "conflict-of-interest register before any of them is invited to review.")
    item("Corrections",
         "Anything wrong in a row can be corrected at source: the OpenAlex "
         "profile, the ORCID record or the paper. Re-running the fetch picks the "
         "correction up. Requests to be removed are honoured by the study office "
         "and recorded so that a later re-run does not reinstate the row.")


# ----------------------------------------------------------------- chase by hand
def build_notfound(bk, data):
    named = data.get("named_targets") or []
    ws = bk.sheet("Not found - chase by hand",
                  ["Name as the registry prints it", "Paper", "Identifier",
                   "What the automated pass found", "Where to look next"],
                  [30, 54, 22, 78, 62], freeze=(2, 1), autofilter=False)
    intro = ("People the programme specifically wants - the authors of the "
             "emergent-misalignment, persona-features, sleeper-agents, "
             "alignment-faking, sandbagging, in-context-scheming, "
             "subliminal-learning, persona-vectors and shutdown-resistance papers - "
             "whom this pass could not place with a usable record. No address, "
             "institution or identity was invented for any of them. Names are "
             "written exactly as the v1.3 source registry prints them; where the "
             "registry says ‘et al.’ it does not name the remaining "
             "authors and neither does this sheet.")
    ws.merge_range(1, 0, 1, 4, intro, bk.body)
    ws.set_row(1, wrap_height(intro, width=190, line=15))
    missing = [t for t in named if not t.get("found")]
    i = 2
    for t in missing:
        alt = i % 2 == 0
        cf = bk.cell(alt)
        status = t.get("status") or "not reached"
        hint = t.get("name_hint")
        if hint:
            nxt = (f"A person of this name is in the Contacts sheet through "
                   f"‘{(hint.get('via') or '')[:60]}’"
                   + (f" at {hint['institution']}" if hint.get("institution") else "")
                   + ". Confirm it is the same person before using that row.")
        elif "did not resolve" in status:
            nxt = ("Read the author list on arXiv directly, then look the person "
                   "up by name in OpenAlex or ORCID.")
        elif "no author of that surname" in status:
            nxt = ("OpenAlex's author list for this paper differs from the "
                   "registry's. Take the byline from the paper itself.")
        else:
            nxt = ("The paper's contact footnote, then the lab page of the "
                   "organisation on its byline.")
        ws.write(i, 0, t.get("printed", ""), cf)
        ws.write(i, 1, t.get("paper", ""), cf)
        ws.write(i, 2, t.get("identifier", ""), cf)
        ws.write(i, 3, status[:400], cf)
        ws.write(i, 4, nxt, cf)
        i += 1

    found = [t for t in named if t.get("found")]
    i += 1
    ws.write(i, 0, "Reached, and in the Contacts sheet", bk.h2)
    i += 1
    for t in found:
        m = (t.get("matched") or [{}])[0]
        alt = i % 2 == 0
        cf = bk.cell(alt)
        ws.write(i, 0, t.get("printed", ""), cf)
        ws.write(i, 1, t.get("paper", ""), cf)
        ws.write(i, 2, t.get("identifier", ""), cf)
        ws.write(i, 3, f"{m.get('name', '')} at "
                       f"{m.get('institution') or 'no institution indexed'}"
                       + (f", {m['email']}" if m.get("email") else ""), cf)
        ws.write(i, 4, "In the Contacts sheet.", cf)
        i += 1


if __name__ == "__main__":
    main()
