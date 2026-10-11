#!/usr/bin/env python3
"""Leadership candidates with page context, for manual verification."""
import html, os, re, json, collections
TITLES = r"(?:Co-?[Ff]ounder|Founder|Chief Executive Officer|CEO|CTO|Chief Technology Officer|Chief Scientist|Chief AI Officer|Chief Research Officer|Chief Operating Officer|COO|Chief Product Officer|President|Managing Director|Gesch.ftsf.hrer|Head of Research|VP of Research|Director of Research|Head of AI|Chief Science Officer|Executive Director|Chief Marketing Officer|Head of Communications|Head of Policy|Head of Partnerships|Chairman|Chairwoman)"
NAME = r"[A-ZÀ-ɏ][a-zÀ-ɏ'’\-]{1,18}(?:\s+[A-ZÀ-ɏ][a-zA-ZÀ-ɏ'’\-\.]{1,20}){1,2}"
TAG = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
WS = re.compile(r"\s+")
PAGES = {"team","about","about_us","people","leadership","management","our_team","about_team","about_leadership","home","company_contact","impressum","imprint","legal_notice","mentions_legales"}
BAD = re.compile(r"\b(Officer|President|Engineering|Marketing|Operations|Counsel|Design|Manager|Scientist|Robotics|Industries|Metals|Products|Director|Head|Chief|Founder|Partners?|Team|Group|Labs?|Inc|Ltd|GmbH|Corp|Technologies|Solutions|Institute|University|Research|Board|Member|Advisor|Ventures|Capital|Global|Worldwide|Strategy|Development|Communications|Relations|People|Culture|Legal|Finance|Sales|Revenue|Security|Data|Platform|Product|Business|Customer|Success|Services|Support|Human|Talent|Keynote|Health|Bank|Media|News|Cloud|Systems|Company|Networks|Studios|Holdings|Foundation|Academy|School|College|Center|Centre|Society|Association|Ex|The)\b")
PAIR = re.compile(r"(" + NAME + r")\s*(?:<[^>]*>|\s|[,–—\-|:·•])*?(" + TITLES + r")\b")

def text_of(raw):
    t = TAG.sub(" ", raw)
    t = re.sub(r"<[^>]+>", " | ", t)
    return WS.sub(" ", html.unescape(t))

out = collections.defaultdict(dict)
for D in ("raw", "raw2"):
    if not os.path.isdir(D): continue
    for fn in sorted(os.listdir(D)):
        dkey, _, page = fn.partition("__")
        page = page.rsplit(".", 1)[0]
        if page not in PAGES: continue
        try: raw = open(os.path.join(D, fn), encoding="utf-8", errors="ignore").read()
        except Exception: continue
        t = text_of(raw)
        for m in PAIR.finditer(t):
            nm, ti = m.group(1).strip(), m.group(2).strip()
            if BAD.search(nm) or len(nm) > 34: continue
            key = (nm, ti)
            if key in out[dkey]: continue
            ctx = WS.sub(" ", t[max(0, m.start()-60):m.end()+80].replace("|", " "))
            out[dkey][key] = {"name": nm, "title": ti, "page": page, "ctx": ctx[:170]}
res = {k: list(v.values())[:8] for k, v in sorted(out.items()) if v}
json.dump(res, open("leaders2.json", "w"), indent=1, ensure_ascii=False)
print("sites:", len(res), "pairs:", sum(len(v) for v in res.values()))
