#!/usr/bin/env python3
"""verify_urls.py — HTTP-verify every grant-programme URL in grants_data.py.

Verification means: as of the check date, the URL resolves over HTTPS to a live
page (HTTP status < 400) without a TLS error.  Redirects are followed and the
final URL recorded.  Results are written to ../data/grant_url_status.json and
embedded in the workbook's verification log.
"""
from __future__ import annotations

import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

import grants_data

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126.0 Safari/537.36 AI-DSM-Study")


def check(url):
    ctx = ssl.create_default_context()
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, method=method,
                                         headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20, context=ctx) as r:
                return {"status": r.status, "final": r.url, "ok": True,
                        "method": method}
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (400, 403, 405, 406, 429, 503, 999):
                continue  # some servers reject HEAD; retry with GET
            return {"status": e.code, "final": url,
                    "ok": e.code < 400, "method": method}
        except Exception as e:  # noqa: BLE001
            if method == "HEAD":
                continue
            return {"status": None, "final": url, "ok": False,
                    "method": method, "error": type(e).__name__}
    return {"status": None, "final": url, "ok": False, "error": "unreachable"}


def main():
    import datetime as dt
    urls = []
    for row in grants_data.ROWS:
        if row[7] not in urls:
            urls.append(row[7])
    out = {"checked_on": dt.date.today().isoformat(), "results": {}}
    for i, u in enumerate(urls, start=1):
        prev = out["results"].get(u)
        if prev and prev.get("ok"):
            continue
        res = check(u)
        out["results"][u] = res
        flag = "OK " if res.get("ok") else "FAIL"
        print(f"[{i}/{len(urls)}] {flag} {res.get('status')} {u}")
        if i % 25 == 0:
            with open(os.path.join(DATA, "grant_url_status.json"), "w") as f:
                json.dump(out, f, indent=1)
        time.sleep(0.7)
    with open(os.path.join(DATA, "grant_url_status.json"), "w") as f:
        json.dump(out, f, indent=1)
    ok = sum(1 for r in out["results"].values() if r.get("ok"))
    print(f"\nverified {ok}/{len(urls)} URLs live")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
