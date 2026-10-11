#!/usr/bin/env python3
"""Pull organisational mailboxes out of the model-paper PDFs (role mailboxes only, file output)."""
import os, re, json, subprocess, collections

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{2,}\.[A-Za-z]{2,24}")
TLDS = {l.strip().lower() for l in open("tlds.txt") if l.strip() and not l.startswith("#")}
ROLE = re.compile(r"^(info|contact|contact_us|contactus|hello|press|media|pr|support|help|sales|legal|"
                  r"privacy|dpo|security|careers|jobs|partner|partners|partnership|partnerships|research|"
                  r"team|office|general|enquiry|enquiries|inquiry|inquiries|marketing|comms|communications|"
                  r"service|api|developers?|grants?|education|academy|oss|opensource|open-source|ai|lab|labs|"
                  r"model|models|llm)$|^[a-z0-9\-_.]{2,30}(team|llm|model|models|ai|lab|labs|oss|opensource|"
                  r"support|contact|info|service|research|report|feedback|inquiry|inquiries)$", re.I)
FREE = {"gmail.com","googlemail.com","outlook.com","hotmail.com","yahoo.com","qq.com","163.com","126.com",
        "foxmail.com","icloud.com","protonmail.com","proton.me","me.com","live.com","sina.com","aliyun.com",
        "126.net","hotmail.co.uk","yahoo.co.jp","naver.com","daum.net","163.net"}

papers = json.load(open("papers_all.json"))
found = json.load(open("papermail.json")) if os.path.exists("papermail.json") else {}
found = {k: {"orgs": set(v["orgs"]), "papers": set(v["papers"]), "models": set(v["models"])}
         for k, v in found.items()}
n = 0
for fn in sorted(os.listdir("pdf")):
    pid = fn.rsplit(".", 1)[0]
    if pid not in papers: continue
    try:
        txt = subprocess.run(["pdftotext", "-f", "1", "-l", "4", os.path.join("pdf", fn), "-"],
                             capture_output=True, text=True, timeout=90).stdout
        tail = subprocess.run(["pdftotext", "-f", "5", "-l", "9", os.path.join("pdf", fn), "-"],
                              capture_output=True, text=True, timeout=90).stdout
    except Exception:
        continue
    n += 1
    for m in set(EMAIL.findall(txt + " " + tail)):
        e = m.strip(".,;:'\"()<>[]{}").lower()
        if e.count("@") != 1: continue
        local, dom = e.split("@")
        if dom in FREE or "." not in dom: continue
        if dom.rsplit(".", 1)[1] not in TLDS: continue
        if not ROLE.match(local): continue
        r = found.setdefault(e, {"orgs": set(), "papers": set(), "models": set()})
        r["orgs"].add(papers[pid]["org"]); r["papers"].add(pid); r["models"].add(papers[pid]["model"])
out = {e: {"orgs": sorted(v["orgs"]), "papers": sorted(v["papers"]), "models": sorted(v["models"])}
       for e, v in found.items()}
json.dump(out, open("papermail.json", "w"), indent=1, ensure_ascii=False)
print(f"PDFs scanned: {n} | organisational mailboxes from papers: {len(out)} | orgs: {len({o for v in out.values() for o in v['orgs']})}")
