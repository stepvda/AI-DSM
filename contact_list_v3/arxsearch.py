#!/usr/bin/env python3
"""Search arXiv and print candidate technical reports (id, #authors, title)."""
import re, sys, subprocess, html, urllib.parse, time

def search(q, n=25, sort="relevance"):
    url = ("https://export.arxiv.org/api/query?search_query=" + urllib.parse.quote(q) +
           f"&max_results={n}&sortBy={sort}&sortOrder=descending")
    out = subprocess.run(["curl", "-sS", "--max-time", "60", url], capture_output=True, text=True).stdout
    res = []
    for e in re.findall(r"<entry>(.*?)</entry>", out, re.S):
        aid = re.search(r"<id>https?://arxiv\.org/abs/([0-9.]+)v?\d*</id>", e)
        ti = re.search(r"<title>(.*?)</title>", e, re.S)
        au = re.findall(r"<name>(.*?)</name>", e)
        if not aid: continue
        res.append((aid.group(1), len(au), html.unescape(re.sub(r"\s+", " ", ti.group(1))).strip()))
    return res

if __name__ == "__main__":
    for q in sys.argv[1:]:
        print(f"### {q}")
        for i, n, t in search(q):
            if n >= 12:
                print(f"  {i}  {n:4d}  {t[:88]}")
        time.sleep(3)
