#!/usr/bin/env python3
"""Build a per-company list of named model builders from published paper author lists (names only)."""
import json, collections, re

papers = json.load(open("papers_all.json"))
per = collections.defaultdict(lambda: collections.defaultdict(list))
for pid, v in papers.items():
    for a in v["authors"]:
        a = re.sub(r"\s+", " ", a).strip()
        if len(a.split()) < 2: continue
        per[v["org"]][a].append((pid, v["model"]))

out = {}
for org, people in per.items():
    ranked = sorted(people.items(), key=lambda t: (-len(t[1]), t[0].lower()))
    out[org] = [{"name": n, "papers": [p for p, _ in ps][:4],
                 "models": sorted({m for _, m in ps})[:4], "count": len(ps)}
                for n, ps in ranked]
json.dump(out, open("keypeople.json", "w"), indent=1, ensure_ascii=False)
tot = sum(len(v) for v in out.values())
print(f"organisations: {len(out)} | named model builders: {tot}")
print(f"{'organisation':32s} {'people':>7}  {'on 2+ papers':>12}")
for org, v in sorted(out.items(), key=lambda t: -len(t[1]))[:26]:
    multi = sum(1 for x in v if x["count"] > 1)
    print(f"{org[:32]:32s} {len(v):7d}  {multi:12d}")
