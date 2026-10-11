#!/usr/bin/env python3
"""
Extract the contact addresses that model papers print for correspondence.
Papers publish these so readers can write to the authors, so they are contact-intended
publications, like a contact page. Writes to file; prints counts only.
"""
import os, re, json, subprocess, collections, unicodedata

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{2,}\.[A-Za-z]{2,24}")
TLDS = {l.strip().lower() for l in open("tlds.txt") if l.strip() and not l.startswith("#")}
FREE = {"gmail.com","googlemail.com","outlook.com","hotmail.com","yahoo.com","qq.com","163.com","126.com",
        "foxmail.com","icloud.com","protonmail.com","proton.me","me.com","live.com","sina.com","aliyun.com",
        "126.net","yahoo.co.jp","naver.com","daum.net","163.net","yeah.net","sohu.com","mail.ru"}

def asc(s):
    s = unicodedata.normalize("NFD", s)
    return re.sub(r"[^a-z]", "", "".join(c for c in s if unicodedata.category(c) != "Mn").lower())

papers = json.load(open("papers_all.json"))
out = {}
scanned = 0
for fn in sorted(os.listdir("pdf")):
    pid = fn.rsplit(".", 1)[0]
    if pid not in papers:
        continue
    try:
        txt = subprocess.run(["pdftotext", "-f", "1", "-l", "3", os.path.join("pdf", fn), "-"],
                             capture_output=True, text=True, timeout=90).stdout
    except Exception:
        continue
    scanned += 1
    meta = papers[pid]
    au_index = {}
    for a in meta["authors"]:
        toks = [asc(t) for t in a.split() if asc(t)]
        if len(toks) >= 2:
            au_index[(toks[0], toks[-1])] = a
    for m in set(EMAIL.findall(txt)):
        e = m.strip(".,;:'\"()<>[]{}").lower()
        if e.count("@") != 1:
            continue
        local, dom = e.split("@")
        if dom in FREE or "." not in dom or dom.rsplit(".", 1)[1] not in TLDS:
            continue
        if len(local) > 45 or re.fullmatch(r"[0-9a-f]{16,}", local):
            continue
        # try to attach the author whose name the local part matches
        name = ""
        la = re.split(r"[._\-]", local)
        for (f, l), full in au_index.items():
            if local in (f + "." + l, f + l, f[0] + l, f + l[0], f, l) or [f, l] == la:
                name = full
                break
        r = out.setdefault(e, {"names": set(), "orgs": set(), "papers": set(), "models": set()})
        if name:
            r["names"].add(name)
        r["orgs"].add(meta["org"]); r["papers"].add(pid); r["models"].add(meta["model"])

res = {e: {"names": sorted(v["names"])[:2], "orgs": sorted(v["orgs"]), "papers": sorted(v["papers"])[:3],
           "models": sorted(v["models"])[:3]} for e, v in out.items()}
json.dump(res, open("authormail.json", "w"), indent=1, ensure_ascii=False)
named = sum(1 for v in res.values() if v["names"])
doms = collections.Counter(e.split("@")[1] for e in res)
print(f"PDFs scanned: {scanned} | contact addresses printed in papers: {len(res)} | with an author name attached: {named}")
print(f"distinct domains: {len(doms)}")
