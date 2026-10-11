#!/usr/bin/env python3
"""Split the person's name from their job title at the first title keyword."""
import json, re
LEAD = {"Acting","Senior","Deputy","Global","Group","Regional","Executive","Managing","PR","AI","Public",
        "Chief","Vice","Assistant","Associate","Interim","General","Technical","Scientific","Principal",
        "Lead","Staff","Director","Head","Manager","Officer","President","Professor","Researcher",
        "Scientist","Engineer","Coordinator","Advisor","Adviser","Specialist","Partner","Founder",
        "Co-Founder","Cofounder","CEO","CTO","CSO","CFO","COO","VP","Dean","Chair","Secretary",
        "Analyst","Consultant","Fellow","Spokesperson","Press","Communications","Media","Relations",
        "Policy","Research","Operations","Marketing","Programme","Program","Team","Business","Data"}
d = json.load(open("names.json"))
for e, v in d.items():
    combined = (v["name"] + " " + (v["title"] or "")).strip()
    toks = combined.split()
    cut = len(toks)
    for i, tk in enumerate(toks):
        if i >= 1 and tk.strip(",.").capitalize() in {x.capitalize() for x in LEAD}:
            cut = i; break
        if i >= 4:
            cut = i; break
    v["name"] = " ".join(toks[:cut]).strip(" ,-|:")
    v["title"] = " ".join(toks[cut:]).strip(" ,-|:")[:70]
json.dump(d, open("names.json", "w"), indent=1, ensure_ascii=False)
for k, v in list(d.items())[:20]:
    print(f"  {k:42s} {v['name']:26s} | {v['title']}")
print("total:", len(d))
