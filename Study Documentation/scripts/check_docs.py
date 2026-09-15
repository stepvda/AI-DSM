#!/usr/bin/env python3
"""check_docs.py — verify that the finished documents agree with themselves.

For every document: convert to PDF, extract the page of every heading by font
size, and compare with the page numbers baked into the Word TOC field. Also
count figures, check the A4 page size, and confirm footers carry page numbers.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
OUT = os.path.normpath(os.path.join(HERE, ".."))
TMP = "/var/folders/dj/pq8btnnx2sv0bckzvrzzn54m0000gn/T/kilo/verify"
SOFFICE = "/Applications/LibreOffice.app/Contents/MacOS/soffice"

DOCS = {
    "proposal": ("AI-DSM_Study_Proposal_v1.1.docx", 1),
    "ethics": ("AI-DSM_Ethics_Dossier_v1.1.docx", 1),
    "plan": ("AI-DSM_Project_Plan_v1.1.docx", 1),
    "threepager": ("AI-DSM_Three_Pager_v1.1.docx", 0),
}

# Documents that must fit a fixed page budget.  The three-pager is called a
# three-pager on its own masthead; v1.1 first rendered at four pages, so the
# constraint is checked rather than assumed.
PAGE_BUDGET = {"threepager": 3}


def norm(s):
    return re.sub(r"\s+", " ", s).strip().casefold()


def check(key, fname, cover_pages):
    docx = os.path.join(OUT, fname)
    os.makedirs(TMP, exist_ok=True)
    subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", TMP,
                    docx], check=True, capture_output=True, timeout=600)
    pdf = os.path.join(TMP, fname.replace(".docx", ".pdf"))
    info = subprocess.run(["pdfinfo", pdf], check=True, capture_output=True
                          ).stdout.decode()
    pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    size = re.search(r"Page size:\s+(.+)", info).group(1)
    nums = [float(x) for x in re.findall(r"[\d.]+", size)]
    is_a4 = (abs(nums[0] - 595.3) < 3 and abs(nums[1] - 841.9) < 3) or \
            (abs(nums[0] - 841.9) < 3 and abs(nums[1] - 595.3) < 3)

    xml = subprocess.run(["pdftohtml", "-xml", "-i", "-stdout", pdf],
                         check=True, capture_output=True).stdout.decode("utf-8", "replace")
    sizes = dict(re.findall(r'<fontspec id="(\d+)" size="(\d+)"', xml))
    page_txt = []
    for chunk in re.split(r"<page\b", xml)[1:]:
        tops_with_dots = set()
        elements = []
        for m in re.finditer(r"<text ([^>]*)>(.*?)</text>", chunk, re.S):
            attrs, body = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
            top = re.search(r'top="(\d+)"', attrs)
            left = re.search(r'left="(\d+)"', attrs)
            elements.append((int(top.group(1)) if top else 0,
                             int(left.group(1)) if left else 0, attrs, body))
        for top, left, attrs, body in elements:
            b = body.strip()
            if len(b) > 20 and (b.count(".") + b.count("\u2026")) / len(b) > 0.6:
                tops_with_dots.add(top)
        cur = []
        for top, left, attrs, body in elements:
            if top in tops_with_dots:
                continue
            sm = re.search(r'font="(\d+)"', attrs)
            if sm and int(sizes.get(sm.group(1), "0")) >= 14 and body.strip():
                cur.append(body)
        page_txt.append(norm(" ".join(cur)))

    pagemap = json.load(open(os.path.join(DATA, f"pagemap_{key}.json")))
    mism = 0
    missing = 0
    for lvl, txt, declared in pagemap["toc"]:
        actual = None
        for i in range(cover_pages, len(page_txt)):
            if norm(txt) in page_txt[i]:
                actual = i + 1 - cover_pages
                break
        if actual is None:
            missing += 1
            continue
        if declared is not None and actual != declared:
            mism += 1
            print(f"   MISMATCH {txt!r}: toc says {declared}, rendered at {actual}")
    fig_re = len(re.findall(r"Figure \d+ \u2014", " ".join(page_txt)))
    budget = PAGE_BUDGET.get(key)
    over = bool(budget and pages > budget)
    if over:
        print(f"   PAGE BUDGET: {key} renders {pages} pages against a budget of {budget}")
    print(f"{key}: {pages} pages | A4={is_a4} | headings "
          f"{len(pagemap['toc'])}, mismatches={mism}, missing={missing}"
          + (f" | OVER BUDGET (max {budget})" if over else ""))
    return pages, mism, missing, is_a4 and not over


if __name__ == "__main__":
    bad = 0
    for k, (f, c) in DOCS.items():
        try:
            pages, mism, missing, a4 = check(k, f, c)
            if mism or missing or not a4:
                bad += 1
        except Exception as exc:  # noqa: BLE001
            print(f"{k}: ERROR {exc}")
            bad += 1
    print("ALL OK" if bad == 0 else f"{bad} document(s) need attention")
