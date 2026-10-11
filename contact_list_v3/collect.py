#!/usr/bin/env python3
"""Collect candidate addresses from git history and paper HTML into one JSON store (no terminal dump)."""
import os, re, json, html, collections, urllib.parse

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{2,}\.[A-Za-z]{2,24}")
TLDS = {l.strip().lower() for l in open("../contact_list_v2/tlds.txt") if l.strip() and not l.startswith("#")}
SKIP_DOM = {"users.noreply.github.com", "noreply.github.com", "gmail.com", "googlemail.com",
            "outlook.com", "hotmail.com", "yahoo.com", "qq.com", "163.com", "126.com", "foxmail.com",
            "icloud.com", "protonmail.com", "proton.me", "me.com", "live.com", "example.com",
            "localhost", "user.noreply.github.com", "163.net", "sina.com", "yeah.net", "aliyun.com",
            "hotmail.fr", "web.de", "gmx.de", "mail.ru", "yandex.ru", "naver.com", "daum.net",
            "sohu.com", "vip.qq.com", "pm.me", "fastmail.com", "hey.com", "duck.com"}
SKIP_LOCAL = {"root", "ubuntu", "admin", "user", "test", "build", "ci", "bot", "runner", "docker",
              "git", "jenkins", "travis", "action", "actions", "noreply", "no-reply", "deploy"}

def ok(e):
    e = e.strip(".,;:'\"()<>[]{}").lower()
    if e.count("@") != 1: return None
    local, dom = e.split("@")
    if not local or "." not in dom: return None
    if dom in SKIP_DOM or local in SKIP_LOCAL: return None
    if dom.rsplit(".", 1)[1] not in TLDS: return None
    if re.fullmatch(r"[0-9a-f]{16,}", local) or len(local) > 45: return None
    if "+" in local and "noreply" in local: return None
    if re.match(r"^\d+\+", local): return None          # GitHub numeric noreply style
    return e

store = {}
# --- git commit history ---
gitrows = 0
if os.path.isdir("git"):
    for fn in sorted(os.listdir("git")):
        for line in open(os.path.join("git", fn), encoding="utf-8", errors="ignore"):
            parts = line.rstrip("\n").split("|")
            if len(parts) < 3: continue
            e, name, repo = parts[0], parts[1], parts[2]
            gitrows += 1
            ce = ok(e)
            if not ce: continue
            r = store.setdefault(ce, {"names": set(), "src": set(), "how": set()})
            if name and not re.fullmatch(r"[a-z0-9\-_]+", name) and len(name.split()) >= 2:
                r["names"].add(name.strip())
            r["src"].add("https://github.com/" + repo)
            r["how"].add("git")
# --- paper HTML ---
papers = json.load(open("papers_all.json"))
htmlrows = 0
if os.path.isdir("html"):
    for fn in sorted(os.listdir("html")):
        pid = fn.rsplit(".", 1)[0]
        try:
            txt = html.unescape(open(os.path.join("html", fn), encoding="utf-8", errors="ignore").read())
        except Exception:
            continue
        for m in set(EMAIL.findall(txt)):
            ce = ok(m)
            if not ce: continue
            htmlrows += 1
            r = store.setdefault(ce, {"names": set(), "src": set(), "how": set()})
            r["src"].add(f"https://arxiv.org/abs/{pid}")
            r["how"].add("paper")
            if pid in papers:
                r.setdefault("papers", set()).add(pid)

out = {e: {"names": sorted(v["names"])[:3], "src": sorted(v["src"])[:3],
           "how": sorted(v["how"]), "papers": sorted(v.get("papers", []))[:3]}
       for e, v in store.items()}
json.dump(out, open("collected.json", "w"), indent=0)
doms = collections.Counter(e.split("@")[1] for e in out)
print(f"git rows scanned: {gitrows} | paper hits: {htmlrows} | unique candidate addresses: {len(out)}")
print(f"unique domains: {len(doms)}")
print("top corporate domains:")
for d, n in doms.most_common(45):
    print(f"   {d:34s} {n}")
