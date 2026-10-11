#!/usr/bin/env python3
"""Scan fetched about/team/leadership pages for senior-management name + title pairs."""
import html, os, re, json, collections, sys

TITLES = r"(?:Co-?[Ff]ounder(?:\s*(?:&|and)\s*\w+)?|Founder(?:\s*(?:&|and)\s*\w+)?|Chief Executive Officer|CEO|CTO|Chief Technology Officer|Chief Scientist|Chief AI Officer|Chief Research Officer|Chief Operating Officer|COO|Chief Product Officer|CPO|President|Managing Director|Geschaftsfuhrer|Gesch.ftsf.hrer|Head of Research|VP of Research|Vice President of Research|Director of Research|Head of AI|Chief Science Officer|CSO|Chairman|Executive Director|Chief Marketing Officer|CMO|Head of Communications|Head of Policy|Head of Partnerships)"
NAME = r"(?:[A-Z][a-zÀ-ſ'’\-]{1,20}(?:\s+(?:van|von|de|del|der|den|di|da|bin|al|el|Mc|Mac)\s*)?(?:\s+[A-Z][a-zA-ZÀ-ſ'’\-\.]{1,22}){1,3})"
PAT1 = re.compile(NAME + r"\s*[,–—\-–—|:]\s*(" + TITLES + r")\b")
PAT2 = re.compile(r"\b(" + TITLES + r")\s*[,:–—\-–—|]\s*(" + NAME + r")")
TAG = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
TAGS = re.compile(r"<[^>]+>")
WS = re.compile(r"\s+")
PAGES = {"team","about","about_us","people","leadership","management","our_team","about_team","about_leadership","home","contact"}
STOP = re.compile(r"(cookie|privacy|policy|subscribe|newsletter|read more|learn more|all rights|copyright)", re.I)
ROLEWORD = re.compile(r"\b(Officer|President|Engineering|Marketing|Operations|Counsel|Design|Manager|Scientist|Robotics|Industries|Metals|Products|Director|Head|Chief|Founder|Partner|Team|Group|Labs?|Inc|Ltd|GmbH|Corp|Technologies|Solutions|Institute|University|Research|Board|Member|Advisor|Investor|Ventures|Capital|Crowd|Global|Worldwide|Strategy|Development|Communications|Relations|People|Culture|Legal|Finance|Sales|Revenue|Security|Data|Platform|Product|Business|Customer|Success|Services|Support|Human|Talent)\b""")

def text_of(raw):
    t = TAG.sub(" ", raw); t = TAGS.sub(" | ", t)
    return WS.sub(" ", html.unescape(t))

out = collections.defaultdict(list)
for D in ("raw", "raw2"):
    if not os.path.isdir(D): continue
    for fn in sorted(os.listdir(D)):
        dkey, _, page = fn.partition("__")
        page = page.rsplit(".", 1)[0]
        if page not in PAGES: continue
        try: raw = open(os.path.join(D, fn), encoding="utf-8", errors="ignore").read()
        except Exception: continue
        t = text_of(raw)
        seen = set()
        for m in PAT1.finditer(t):
            nm, ti = m.group(0).rsplit(m.group(1), 1)[0], m.group(1)
            nm = nm.strip(" ,-–—|:")
            if len(nm.split()) < 2 or STOP.search(nm) or ROLEWORD.search(nm) or len(nm.split()) > 4: continue
            k = (nm, ti)
            if k in seen: continue
            seen.add(k); out[dkey].append({"name": nm, "title": ti, "page": page})
        for m in PAT2.finditer(t):
            ti, nm = m.group(1), m.group(2).strip(" ,-–—|:")
            if len(nm.split()) < 2 or STOP.search(nm) or ROLEWORD.search(nm) or len(nm.split()) > 4: continue
            k = (nm, ti)
            if k in seen: continue
            seen.add(k); out[dkey].append({"name": nm, "title": ti, "page": page})

json.dump({k: v[:12] for k, v in sorted(out.items())}, open("leaders.json", "w"), indent=1)
print("sites with leadership hits:", len(out), " total pairs:", sum(len(v) for v in out.values()))
