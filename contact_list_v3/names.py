#!/usr/bin/env python3
"""For personal-looking addresses, confirm the person's name appears on the page and grab their title."""
import csv, html, os, re, json, unicodedata

TAG = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
TAGS = re.compile(r"<[^>]+>")
WS = re.compile(r"\s+")
TITLE_HINT = re.compile(r"(Director|Head|Manager|Officer|Chief|President|Lead|Professor|Researcher|Scientist|Engineer|Coordinator|Advisor|Adviser|Assistant|Specialist|Partner|Founder|CEO|CTO|CSO|CFO|COO|VP|Vice President|Principal|Dean|Chair|Secretary|Analyst|Consultant|Associate|Fellow|Spokesperson|Press|Communications|Media|Relations|Policy|Research|Operations|Marketing|Programme|Program)", re.I)

def strip_acc(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()

def text_of(raw):
    t = TAG.sub(" ", raw); t = TAGS.sub(" ", t)
    return WS.sub(" ", html.unescape(t))

pages = {}
for D in ("raw", "raw2", "rawhf"):
    if not os.path.isdir(D): continue
    for fn in os.listdir(D):
        dkey, _, page = fn.partition("__")
        pages.setdefault(dkey, []).append(os.path.join(D, fn))

cache = {}
def textcache(p):
    if p not in cache:
        try: cache[p] = text_of(open(p, encoding="utf-8", errors="ignore").read())
        except Exception: cache[p] = ""
    return cache[p]

rows = list(csv.DictReader(open("curated.tsv"), delimiter="\t"))
out = {}
for r in rows:
    if not r["name"]: continue
    email = r["email"]; guess = strip_acc(r["name"])
    parts = guess.split()
    site = r["site"]
    best = None
    for p in pages.get(site, []):
        t = textcache(p)
        if not t or email.lower() not in t.lower(): continue
        ta = strip_acc(t)
        # find the real (accented) spelling near the email
        for m in re.finditer(re.escape(email.lower()), t.lower()):
            win = t[max(0, m.start() - 260):m.start()]
            wa = strip_acc(win)
            # require the guessed first and last name to both appear just before the address
            if all(pp in wa for pp in parts):
                idx = wa.rfind(parts[0])
                seg = win[idx:]
                nm = re.match(r"([A-ZÀ-ɏ][\wÀ-ɏ'’\-\.]*(?:\s+[A-ZÀ-ɏ][\wÀ-ɏ'’\-\.]*){0,3})", seg.strip())
                name_txt = nm.group(1).strip() if nm else r["name"]
                rest = seg[len(name_txt):].strip(" ,-–—|:·•\t")
                title = ""
                if TITLE_HINT.search(rest[:120]):
                    title = re.split(r"\s+(?:\+\d|\(0\)|tel|Tel|e:|E:|[a-z0-9._%+-]+@)", rest[:120])[0]
                    title = title.strip(" ,-–—|:·•")
                best = {"name": name_txt, "title": title[:80], "page": os.path.basename(p)}
                break
        if best: break
    if best: out[email] = best
json.dump(out, open("names.json", "w"), indent=1, ensure_ascii=False)
print("personal addresses with page-confirmed names:", len(out), "of", sum(1 for r in rows if r["name"]))
for k, v in list(out.items())[:18]: print(" ", k, "|", v["name"], "|", v["title"])
