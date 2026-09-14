#!/usr/bin/env python3
"""fetch_academic_crossref.py — fallback author harvest from Crossref.

Used when OpenAlex is unreachable.  Crossref (api.crossref.org) is a permissive
open API with authors, affiliations (where deposited) and ORCIDs.  We run ~40
topical title queries, harvest authors, and derive an approximate profile:
works seen, first/last year seen, affiliation, ORCID.  Citation metrics are not
available from Crossref, so the workbook marks them as unavailable and the
quality note in the README explains the difference.

Output: ../data/academic_contacts.json (same schema; score field approximate)
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
MAILTO = "ai-dsm-study@example.org"
BASE = "https://api.crossref.org"

QUERIES = [
    "emergent misalignment language models", "AI alignment behaviour",
    "large language model deception", "sycophancy language models",
    "alignment faking language model", "sandbagging language model evaluation",
    "in-context scheming AI", "language model hallucination",
    "interpretability large language models", "mechanistic interpretability",
    "machine psychology", "AI welfare", "consciousness artificial intelligence",
    "psychometrics of AI behaviour", "personality language models",
    "character training language models", "RLHF behaviour",
    "reward hacking reinforcement learning", "specification gaming AI",
    "AI safety evaluations", "red teaming language models",
    "jailbreak language models", "prompt injection",
    "catastrophic forgetting large language models", "machine unlearning",
    "model collapse training data", "data contamination benchmark",
    "refusal behaviour language models", "calibration uncertainty language model",
    "multi-agent language model cooperation", "LLM agent collusion",
    "conformity social pressure AI", "theory of mind large language models",
    "metacognition large language models", "situational awareness AI",
    "AI governance regulation", "AI auditing evaluation standards",
    "responsible AI trustworthy", "human trust automation",
    "AI ethics risk taxonomy", "behavioural assessment test theory",
    "item response theory reliability", "computational psychiatry assessment",
    "subliminal learning model", "model organisms AI safety",
    "AI model behaviour benchmark", "language model evaluation safety",
    "transformer behaviour analysis", "foundation model risks",
    "AI incident reporting", "model cards documentation",
    "dataset documentation AI", "open science reproducibility ML",
    "AI safety case", "assurance of machine learning",
    "behavioural cloning language", "value learning AI",
    "preference learning human feedback", "AI assistant user behaviour",
    "algorithmic auditing", "fairness machine learning assessment",
    "human AI interaction trust calibration", "AI mental health chatbot behaviour",
    "language model moral reasoning", "AI persuasion influence",
    "misinformation language models", "deepfake detection",
    "AI existential risk", "long-term AI risk",
    "AI compute governance", "frontier model policy",
    "AI evaluation science", "red teaming methods",
]


def get(url: str, tries: int = 4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": f"AI-DSM study (mailto:{MAILTO})"})
            with urllib.request.urlopen(req, timeout=45) as r:
                d = json.loads(r.read().decode())
            time.sleep(0.8)
            return d
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(url)


def norm_name(given, family):
    return re.sub(r"\s+", " ", f"{given or ''} {family or ''}").strip()


def main():
    authors = {}
    for qi, q in enumerate(QUERIES, start=1):
        url = (f"{BASE}/works?query.bibliographic={urllib.parse.quote(q)}"
               f"&filter=from-pub-date:2015-01-01"
               f"&rows=200&select=title,author,issued,DOI,container-title,type"
               f"&mailto={MAILTO}")
        try:
            d = get(url)
        except Exception as exc:  # noqa: BLE001
            print(f"  query {qi} failed: {exc}")
            continue
        n_new = 0
        for item in d.get("message", {}).get("items", []):
            year = None
            try:
                year = item["issued"]["date-parts"][0][0]
            except Exception:  # noqa: BLE001
                pass
            for a in item.get("author", []) or []:
                name = norm_name(a.get("given"), a.get("family"))
                if not name or len(name) < 5:
                    continue
                key = (a.get("ORCID") or name.lower())
                rec = authors.setdefault(key, {
                    "name": name, "orcid": (a.get("ORCID") or "").replace(
                        "https://orcid.org/", ""),
                    "affiliation": "", "works": 0, "first": None, "last": None,
                    "queries": set(),
                })
                # prefer a non-empty affiliation
                affs = a.get("affiliation") or []
                if not rec["affiliation"] and affs:
                    rec["affiliation"] = affs[0].get("name", "")
                rec["works"] += 1
                rec["queries"].add(qi)
                if year:
                    rec["first"] = year if rec["first"] is None else min(rec["first"], year)
                    rec["last"] = year if rec["last"] is None else max(rec["last"], year)
                n_new += 1
        print(f"  query {qi}/{len(QUERIES)}: {len(d.get('message',{}).get('items',[]))} "
              f"works, cumulative authors {len(authors)}")
    records = []
    for key, r in authors.items():
        if r["works"] < 2:
            continue
        score = len(r["queries"]) * 6 + min(r["works"], 10) * 2
        records.append({
            "openalex_id": "", "name": r["name"], "institution": r["affiliation"],
            "country": "", "works_count": r["works"], "cited_by_count": 0,
            "h_index": 0, "orcid": r["orcid"],
            "topics": [{"name": QUERIES[q - 1], "count": 1}
                       for q in sorted(r["queries"])[:4]],
            "score": score, "profile_url": "",
            "first_pub_year": r["first"], "last_pub_year": r["last"],
        })
    records.sort(key=lambda x: -x["score"])
    out = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "source": "crossref", "count": len(records), "authors": records}
    with open(os.path.join(DATA, "academic_contacts.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(f"Wrote {len(records)} Crossref author records")


if __name__ == "__main__":
    main()
