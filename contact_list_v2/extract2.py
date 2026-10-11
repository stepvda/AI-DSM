#!/usr/bin/env python3
"""Extract emails + surrounding text context (for attributing a person/role to each address)."""
import html, os, re, sys, json, collections, urllib.parse

EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{2,}\.[A-Za-z]{2,24}")
TAG = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.S | re.I)
TAGS = re.compile(r"<[^>]+>")
WS = re.compile(r"\s+")

BAD_TLD = set("png jpg jpeg gif svg webp css js json woff woff2 ttf eot ico mp4 webm pdf xml map min php html htm zip tsx jsx ts py md sh yml yaml toml lock avif bmp tif tiff heic mp3 wav otf scss less vue svelte".split())
BAD_DOM_SUB = ("sentry.io","sentry-cdn","wixpress.com","example.com","example.org","domain.com","yourdomain","email.com","company.com","test.com","mysite.com","placeholder","w3.org","schema.org","npmjs","jquery","bootstrapcdn","googleapis.com","gstatic.com","cloudflare.com","jsdelivr.net","unpkg.com","fontawesome","typekit","localhost","yoursite","acme.com","emailaddress.com","abc.com","xyz.com","gmail.com.","@2x","@3x")
TLDS = {l.strip().lower() for l in open("tlds.txt") if l.strip() and not l.startswith("#")}
BAD_LOCAL = {"email","your-email","youremail","name","yourname","firstname","lastname","user","username","someone","test","example","sample","foo","bar","john.doe","jane.doe","x","e","a","u003e","2x","3x","git","noreply","no-reply","donotreply",
              "do-not-reply","mailer-daemon","postmaster","webmaster-noreply","void","null","none"}

def plausible(e):
    e = e.strip(".,;:'\"()<>[]{}").lower()
    if "@" in e:
        _l, _d = e.split("@", 1)
        e = _l.strip("-._") + "@" + _d
    if e.count("@") != 1: return None
    local, dom = e.split("@")
    if not local or "." not in dom: return None
    tld = dom.rsplit(".", 1)[1]
    if tld in BAD_TLD or len(tld) < 2 or tld not in TLDS: return None
    if any(b in e for b in BAD_DOM_SUB): return None
    if local in BAD_LOCAL or local.startswith(("sha256","sha384","u00","x00")): return None
    if re.fullmatch(r"[0-9a-f]{16,}", local): return None
    if dom.startswith(".") or dom.endswith(".") or ".." in dom: return None
    if re.search(r"\d+x\d+", dom): return None
    if len(local) > 45: return None
    return e

def text_of(raw):
    t = TAG.sub(" ", raw)
    t = TAGS.sub(" ", t)
    t = html.unescape(t)
    return WS.sub(" ", t)

out = collections.defaultdict(lambda: {"src": set(), "ctx": []})
dirs = [d for d in sys.argv[1:] if os.path.isdir(d)] or ["raw"]
nfiles = 0
for D in dirs:
    for fn in sorted(os.listdir(D)):
        p = os.path.join(D, fn)
        if not os.path.isfile(p): continue
        nfiles += 1
        try:
            raw = open(p, encoding="utf-8", errors="ignore").read()
        except Exception:
            continue
        raw_u = html.unescape(raw)
        try: raw_u = urllib.parse.unquote(raw_u)
        except Exception: pass
        txt = text_of(raw_u)
        dkey, _, page = fn.partition("__")
        page = page.rsplit(".", 1)[0]
        seen_here = set()
        for m in EMAIL.finditer(txt):
            ce = plausible(m.group(0))
            if not ce: continue
            out[ce]["src"].add(f"{dkey}|{page}")
            if ce not in seen_here:
                seen_here.add(ce)
                s = max(0, m.start() - 220); e = min(len(txt), m.end() + 120)
                out[ce]["ctx"].append(txt[s:e].strip())
        # also catch mailto-only / attribute-only hits not present in visible text
        for m in EMAIL.finditer(raw_u):
            ce = plausible(m.group(0))
            if ce and ce not in seen_here:
                seen_here.add(ce)
                out[ce]["src"].add(f"{dkey}|{page}")

res = {e: {"src": sorted(v["src"]), "ctx": v["ctx"][:3]} for e, v in sorted(out.items())}
json.dump(res, open("harvest2.json", "w"), indent=1)
print(f"files {nfiles}  emails {len(res)}")
