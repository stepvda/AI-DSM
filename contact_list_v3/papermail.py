#!/usr/bin/env python3
"""Extract ORGANISATIONAL mailboxes published in official model papers (role mailboxes only)."""
import os, re, json, html, collections

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{2,}\.[A-Za-z]{2,24}")
TLDS = {l.strip().lower() for l in open("tlds.txt") if l.strip() and not l.startswith("#")}
ROLE = re.compile(r"^(info|contact|contact_us|contactus|hello|hi|press|media|pr|support|help|sales|legal|"
                  r"privacy|dpo|security|abuse|careers|jobs|hr|partner|partners|partnership|partnerships|"
                  r"research|team|admin|office|general|enquiry|enquiries|inquiry|inquiries|marketing|comms|"
                  r"communications|news|service|api|dev|developers|grants?|education|academy|oss|opensource|"
                  r"open-source|ai|lab|labs|model|models|llm|[a-z0-9\-_.]*?(team|llm|model|ai|lab|bot|gpt|oss|"
                  r"opensource|support|contact|info|service|research))$", re.I)
FREE = {"gmail.com","googlemail.com","outlook.com","hotmail.com","yahoo.com","qq.com","163.com","126.com",
        "foxmail.com","icloud.com","protonmail.com","proton.me","me.com","live.com","sina.com","aliyun.com"}

papers = json.load(open("papers_all.json"))
found = {}
for fn in sorted(os.listdir("html")):
    pid = fn.rsplit(".", 1)[0]
    if pid not in papers: continue
    try:
        txt = html.unescape(open(os.path.join("html", fn), encoding="utf-8", errors="ignore").read())
    except Exception:
        continue
    for m in set(EMAIL.findall(txt)):
        e = m.strip(".,;:'\"()<>[]{}").lower()
        if e.count("@") != 1: continue
        local, dom = e.split("@")
        if dom in FREE or "." not in dom: continue
        if dom.rsplit(".", 1)[1] not in TLDS: continue
        if not ROLE.match(local): continue          # organisational mailboxes only
        r = found.setdefault(e, {"orgs": set(), "papers": set(), "models": set()})
        r["orgs"].add(papers[pid]["org"]); r["papers"].add(pid); r["models"].add(papers[pid]["model"])
out = {e: {"orgs": sorted(v["orgs"]), "papers": sorted(v["papers"]), "models": sorted(v["models"])}
       for e, v in found.items()}
json.dump(out, open("papermail.json", "w"), indent=1, ensure_ascii=False)
print("organisational mailboxes published in model papers:", len(out))
print("organisations covered:", len({o for v in out.values() for o in v["orgs"]}))
