#!/usr/bin/env python3
"""Verify candidate addresses: syntax, DNS/MX routing, disposable-domain check."""
import json, os, re, subprocess, sys, time, concurrent.futures as cf

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
CACHE = "verify.json"
res = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
mxc = json.load(open("mxcache.json")) if os.path.exists("mxcache.json") else {}

emails = [l.strip() for l in open(sys.argv[1]) if l.strip()]
todo = [e for e in emails if e not in res]
print(f"{len(emails)} emails, {len(todo)} to check")

doms = sorted({e.split('@')[1].lower() for e in todo} - set(mxc))
def dig(d):
    try:
        out = subprocess.run(["dig", "+short", "+time=4", "+tries=2", "MX", d],
                             capture_output=True, text=True, timeout=20).stdout
        hosts = [ln.split()[-1].rstrip(".") for ln in out.strip().splitlines()
                 if ln.strip() and not ln.startswith(";")]
        if hosts:
            return d, {"mx": hosts[:4], "routes": True}
        a = subprocess.run(["dig", "+short", "+time=4", "A", d],
                           capture_output=True, text=True, timeout=20).stdout.strip()
        return d, {"mx": [], "routes": False, "a": bool(a)}
    except Exception as exc:
        return d, {"mx": [], "routes": False, "err": str(exc)[:60]}

if doms:
    with cf.ThreadPoolExecutor(max_workers=16) as ex:
        for d, v in ex.map(dig, doms):
            mxc[d] = v
    json.dump(mxc, open("mxcache.json", "w"), indent=0, sort_keys=True)
print("domains with mail routing:", sum(1 for v in mxc.values() if v.get("routes")), "/", len(mxc))

def disify(e):
    for attempt in range(3):
        try:
            out = subprocess.run(["curl", "-sS", "--max-time", "20", f"https://disify.com/api/email/{e}"],
                                 capture_output=True, text=True, timeout=25).stdout.strip()
            if out.startswith("{"):
                d = json.loads(out)
                if "error" not in d:
                    return e, d
                time.sleep(3 + attempt * 4)
            else:
                time.sleep(2)
        except Exception:
            time.sleep(2)
    return e, {"unchecked": True}

if "--api" in sys.argv:
    batch = [e for e in todo if EMAIL_RE.match(e)]
    done = 0
    with cf.ThreadPoolExecutor(max_workers=4) as ex:
        for e, d in ex.map(disify, batch):
            dom = e.split('@')[1].lower()
            res[e] = {"format": bool(EMAIL_RE.match(e)), "api": d,
                      "mx": mxc.get(dom, {}).get("mx", []),
                      "routes": mxc.get(dom, {}).get("routes", False)}
            done += 1
            if done % 50 == 0:
                print(f"  {done}/{len(batch)}")
                json.dump(res, open(CACHE, "w"), indent=0, sort_keys=True)
else:
    for e in todo:
        dom = e.split('@')[1].lower()
        res[e] = {"format": bool(EMAIL_RE.match(e)), "api": None,
                  "mx": mxc.get(dom, {}).get("mx", []),
                  "routes": mxc.get(dom, {}).get("routes", False)}

json.dump(res, open(CACHE, "w"), indent=0, sort_keys=True)
ok = sum(1 for v in res.values() if v["format"] and v["routes"])
print(f"format+routing OK: {ok}/{len(res)}")
