#!/usr/bin/env python3
"""Fetch full author lists for every paper in papers2.tsv via the arXiv API (batched)."""
import re, json, html, subprocess, time, os

exp = {}
for line in open("papers2.tsv"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 3: exp[p[0]] = (p[1], p[2])

out = json.load(open("papers_all.json")) if os.path.exists("papers_all.json") else {}
todo = [i for i in exp if i not in out]
print(f"{len(exp)} papers, {len(todo)} to fetch")
for k in range(0, len(todo), 25):
    batch = todo[k:k + 25]
    url = "https://export.arxiv.org/api/query?id_list=" + ",".join(batch) + "&max_results=50"
    x = subprocess.run(["curl", "-sS", "--max-time", "90", url], capture_output=True, text=True).stdout
    for e in re.findall(r"<entry>(.*?)</entry>", x, re.S):
        aid = re.search(r"<id>https?://arxiv\.org/abs/([0-9.]+)v?\d*</id>", e)
        ti = re.search(r"<title>(.*?)</title>", e, re.S)
        au = re.findall(r"<name>(.*?)</name>", e)
        if not aid: continue
        i = aid.group(1)
        org, model = exp.get(i, ("?", "?"))
        out[i] = {"org": org, "model": model,
                  "title": html.unescape(re.sub(r"\s+", " ", ti.group(1))).strip() if ti else "",
                  "authors": [html.unescape(a).strip() for a in au]}
    json.dump(out, open("papers_all.json", "w"), indent=1, ensure_ascii=False)
    print(f"  {min(k+25, len(todo))}/{len(todo)}")
    time.sleep(3)

names = {}
for i, v in out.items():
    for a in v["authors"]:
        names.setdefault((v["org"], a), []).append((i, v["model"]))
print("papers:", len(out), "| author slots:", sum(len(v["authors"]) for v in out.values()),
      "| unique (org, person):", len(names))
