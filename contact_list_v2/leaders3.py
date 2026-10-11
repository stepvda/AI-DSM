#!/usr/bin/env python3
"""Filter leadership candidates: drop testimonials, advisors at other companies, truncated titles."""
import json, re, collections

d = json.load(open("leaders2.json"))
QUOTE = re.compile(r"[“”‘’\"]")
OTHERCO = re.compile(r"^(?:\s*(?:,|and|&)?\s*)(?:of|at|,)\s+[A-Z][A-Za-z0-9.\-]+", )
TRUNC = re.compile(r"(Senior|Executive|Vice|Deputy|Interim|Global|Group|Regional)\s*$", re.I)
PAGE_RANK = {"team":0,"leadership":0,"our_team":0,"about_team":0,"about_leadership":0,"people":1,
             "management":0,"about":2,"about_us":2,"impressum":1,"imprint":1,"legal_notice":1,
             "mentions_legales":1,"company_contact":2,"home":4}

out = {}
for site, cands in d.items():
    keep = []
    for c in cands:
        ctx, nm, ti = c["ctx"], c["name"], c["title"]
        i = ctx.find(nm)
        before = ctx[max(0, i - 60):i] if i >= 0 else ""
        after = ctx[i + len(nm) + len(ti):] if i >= 0 else ""
        if QUOTE.search(before[-45:]):            # testimonial quote just before the name
            continue
        if TRUNC.search(before.strip()):          # "Senior Vice | President" style truncation
            continue
        if OTHERCO.match(after):                  # "CEO of <OtherCompany>" / "CEO at <OtherCompany>"
            continue
        if re.search(r"(Former|Ex-|Advisor|Advisory|Board Member|Investor)\s*$", before.strip(), re.I):
            continue
        c["rank"] = PAGE_RANK.get(c["page"], 3)
        keep.append(c)
    keep.sort(key=lambda x: x["rank"])
    keep = [k for k in keep if k["rank"] <= 2]
    if keep:
        out[site] = keep[:6]
json.dump(out, open("leaders3.json", "w"), indent=1, ensure_ascii=False)
print("sites:", len(out), "pairs:", sum(len(v) for v in out.values()))
