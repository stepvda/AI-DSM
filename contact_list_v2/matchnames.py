#!/usr/bin/env python3
"""Attach a person's name to a personal-looking address by matching it to that site's own team page."""
import csv, json, re, unicodedata

def sa(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()

leaders = json.load(open("leaders4.json"))
names = json.load(open("names.json"))
rows = list(csv.DictReader(open("curated.tsv"), delimiter="\t"))
ROLE = re.compile(r"^(info|contact|hello|hi|press|media|pr|support|help|sales|legal|privacy|dpo|security|"
                  r"abuse|careers|jobs|hr|partners?|partnerships|research|team|admin|office|general|"
                  r"enquir|inquir|marketing|comms|news|ir|investor|billing|compliance|copyright|dmca|"
                  r"feedback|community|events|api|dev|grants?|education|academy|oss|opensource|donate|"
                  r"ops|operations|trust|safety|policy|data|ethics|talent|recruit)", re.I)

added = 0
for r in rows:
    e = r["email"]
    if e in names: continue
    local = e.split("@")[0]
    if ROLE.match(local) or len(local) < 3: continue
    site = r["site"]
    people = leaders.get(site) or leaders.get(site.replace("www.", "")) or leaders.get("www." + site)
    if not people: continue
    lp = sa(re.sub(r"[^A-Za-z]", "", local))
    lp_parts = [sa(p) for p in re.split(r"[._\-]", local) if p]
    hits = []
    for p in people:
        toks = [sa(t) for t in p["name"].split() if len(t) > 1]
        if len(toks) < 2: continue
        first, last = toks[0], toks[-1]
        forms = {first, last, first + last, first + "." + last, first[0] + last, first + last[0],
                 last + first, first[:1] + "." + last}
        if lp in {f.replace(".", "") for f in forms} or ".".join(lp_parts) in forms or lp_parts == [first, last]:
            hits.append(p)
    if len(hits) == 1:
        names[e] = {"name": hits[0]["name"], "title": hits[0]["title"],
                    "page": hits[0]["page"], "matched": True}
        added += 1
json.dump(names, open("names.json", "w"), indent=1, ensure_ascii=False)
print("names attached by team-page match:", added, "| total named:", len(names))
for e, v in list(names.items()):
    if v.get("matched"): print("  ", e, "->", v["name"], "|", v["title"])
