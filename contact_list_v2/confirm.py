#!/usr/bin/env python3
"""Re-fetch each cited source page live and confirm the address is published there."""
import json, os, re, subprocess, sys, html, urllib.parse, concurrent.futures as cf
from slugmap import url_for
HFMAN = json.load(open("hfmanifest.json")) if os.path.exists("hfmanifest.json") else {}

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
H = json.load(open("harvest2.json"))
CACHE = "confirm.json"
out = json.load(open(CACHE)) if os.path.exists(CACHE) else {}

PREF = ["contact","contact_us","contacts","about","about_us","home","press","media","newsroom",
        "imprint","impressum","legal_notice","mentions_legales","team","people","research",
        "partners","partnerships","privacy","privacy_policy","legal","terms","well_known_security_txt"]

def cand_urls(email):
    srcs = H[email]["src"]
    pairs = []
    for s in srcs:
        d, _, p = s.partition("|")
        pairs.append((d, p))
    pairs.sort(key=lambda t: PREF.index(t[1]) if t[1] in PREF else 99)
    urls = []
    for d, p in pairs[:4]:
        if d.endswith(".md") and d in HFMAN:
            urls.append(f"https://huggingface.co/{HFMAN[d]}/raw/main/README.md")
        elif d.endswith(".json") or d.endswith(".md"):
            base = d.split("_")[0]
            urls.append(f"https://huggingface.co/{base}")
        elif p in ("org", "list"):
            urls.append(f"https://huggingface.co/{d}")
        else:
            urls.append(url_for(d, p))
    return urls

def check(email):
    for u in cand_urls(email):
        try:
            r = subprocess.run(["curl", "-sSL", "--max-time", "25", "--compressed", "-A", UA,
                                "-w", "\n@@HTTP:%{http_code}", u],
                               capture_output=True, text=True, timeout=32)
            body = r.stdout
            code = body.rsplit("@@HTTP:", 1)[-1].strip() if "@@HTTP:" in body else "000"
            txt = body.rsplit("\n@@HTTP:", 1)[0]
            t = html.unescape(txt)
            try: t = urllib.parse.unquote(t)
            except Exception: pass
            if code == "200" and email.lower() in t.lower():
                return email, {"url": u, "code": code, "found": True}
        except Exception:
            continue
    return email, {"url": cand_urls(email)[0] if cand_urls(email) else "", "code": "", "found": False}

emails = [l.strip() for l in open(sys.argv[1]) if l.strip() and l.strip() in H]
todo = [e for e in emails if e not in out]
print(f"confirming {len(todo)} of {len(emails)}")
n = 0
with cf.ThreadPoolExecutor(max_workers=12) as ex:
    for e, v in ex.map(check, todo):
        out[e] = v; n += 1
        if n % 50 == 0:
            print(f"  {n}/{len(todo)} confirmed-so-far={sum(1 for x in out.values() if x['found'])}")
            json.dump(out, open(CACHE, "w"), indent=0, sort_keys=True)
json.dump(out, open(CACHE, "w"), indent=0, sort_keys=True)
print("live-confirmed:", sum(1 for v in out.values() if v["found"]), "/", len(out))
