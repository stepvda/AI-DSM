#!/usr/bin/env python3
"""Pull candidate email addresses out of the fetched pages."""
import html, os, re, sys, urllib.parse, json, collections

RAW = "raw"
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9.\-]{2,}\.[A-Za-z]{2,24}")
OBF = re.compile(r"([A-Za-z0-9._%+\-]{1,64})\s*(?:\[at\]|\(at\)|\s+at\s+|&#64;|＠)\s*([A-Za-z0-9.\-]{2,})\s*(?:\[dot\]|\(dot\)|\s+dot\s+)\s*([A-Za-z]{2,10})", re.I)

BAD_TLD = {"png","jpg","jpeg","gif","svg","webp","css","js","json","woff","woff2","ttf","eot","ico","mp4","webm","pdf","xml","map","min","php","avif","bmp","tif","tiff","heic","mp3","wav","otf","scss","less","vue","svelte","html","htm","zip","tsx","jsx","ts","py","md","sh","yml","yaml","toml","lock","txt2"}
BAD_DOM_SUB = ("sentry.io","sentry-cdn","wixpress.com","example.com","example.org","domain.com","yourdomain","email.com","company.com","test.com","mysite.com","placeholder","sentry.wixpress","2x.png","3x.png","w3.org","schema.org","npmjs","github.io/","jquery","bootstrapcdn","googleapis.com","gstatic.com","cloudflare.com","jsdelivr.net","unpkg.com","fontawesome","typekit","adobe.com/fonts","localhost","yoursite","acme.com","emailaddress.com","mail.com","abc.com","xyz.com")
BAD_LOCAL = {"email","your-email","youremail","name","yourname","firstname","lastname","user","username","someone","test","example","sample","foo","bar","john.doe","jane.doe","x","e","a","u003e","2x","3x","sha256-","md5"}

def clean(txt):
    txt = html.unescape(txt)
    try:
        txt = urllib.parse.unquote(txt)
    except Exception:
        pass
    return txt

def plausible(e):
    e = e.strip(".,;:'\"()<>[]{}").lower()
    if e.count("@") != 1:
        return None
    local, dom = e.split("@")
    if not local or not dom or "." not in dom:
        return None
    tld = dom.rsplit(".", 1)[1]
    if tld in BAD_TLD or len(tld) < 2:
        return None
    if any(b in e for b in BAD_DOM_SUB):
        return None
    if local in BAD_LOCAL or local.startswith(("sha256", "sha384", "u00", "x00")):
        return None
    if len(local) > 40 and "." not in local:
        return None
    if re.fullmatch(r"[0-9a-f]{16,}", local):
        return None
    if dom.startswith(".") or dom.endswith(".") or ".." in dom:
        return None
    if re.search(r"\d+x\d+", dom):
        return None
    return e

hits = collections.defaultdict(set)   # email -> set of "domainkey|file"
for fn in sorted(os.listdir(RAW)):
    path = os.path.join(RAW, fn)
    if not os.path.isfile(path):
        continue
    try:
        txt = open(path, encoding="utf-8", errors="ignore").read()
    except Exception:
        continue
    txt = clean(txt)
    dkey, _, page = fn.partition("__")
    page = page.rsplit(".", 1)[0]
    found = set(EMAIL.findall(txt))
    for m in OBF.finditer(txt):
        found.add(f"{m.group(1)}@{m.group(2)}.{m.group(3)}")
    for e in found:
        ce = plausible(e)
        if ce:
            hits[ce].add(f"{dkey}|{page}")

print(f"raw files: {len(os.listdir(RAW))}, candidate emails: {len(hits)}")
with open("harvest.json", "w") as fh:
    json.dump({e: sorted(v) for e, v in sorted(hits.items())}, fh, indent=1)
