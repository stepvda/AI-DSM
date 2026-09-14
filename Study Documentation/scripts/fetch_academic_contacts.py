#!/usr/bin/env python3
"""fetch_academic_contacts.py — build the 2,000+ researcher outreach list.

OpenAlex (openalex.org) is a free scholarly graph.  This script uses its filter
endpoints only (the search endpoints are rate-limit-heavy):

  1. pull the full topic list once and match topics locally against the study's
     subject terms;
  2. collect the most-cited recent works per topic and harvest their authors;
  3. add authors of ~40 seminal papers looked up by DOI;
  4. fetch full author profiles and write a prioritised JSON dataset.

Every record is a real, verifiable OpenAlex author profile. No emails are
invented; enrichment is a separate documented step by the outreach team.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
MAILTO = "ai-dsm-study@example.org"
BASE = "https://api.openalex.org"

TOPIC_TERMS = [
    ("alignment", 10), ("interpretability", 9), ("deception", 9),
    ("sycophancy", 8), ("reward hacking", 8), ("machine psychology", 9),
    ("ai welfare", 8), ("consciousness machine", 6), ("ai ethics", 7),
    ("ai governance", 7), ("trustworthy machine learning", 8),
    ("adversarial machine learning", 6), ("explainable", 6),
    ("psychometrics", 8), ("personality", 6), ("metacognition", 5),
    ("theory of mind", 7), ("multi-agent", 7), ("reinforcement learning", 6),
    ("fine-tuning", 7), ("in-context learning", 6), ("hallucination", 8),
    ("calibration", 7), ("computational psychiatry", 4),
    ("behavioral assessment", 6), ("research ethics", 5),
    ("reproducibility", 5), ("human-computer interaction trust", 4),
    ("responsible ai", 7), ("generative ai", 7), ("foundation models", 8),
    ("large language model", 9), ("auditing", 7), ("prompt", 6),
    ("jailbreak", 7), ("agentic", 7), ("continual learning", 6),
    ("catastrophic forgetting", 7), ("model collapse", 6),
    ("safety critical", 6), ("language model evaluation", 8),
    ("model behavior", 7), ("neural network robustness", 5),
    ("uncertainty quantification", 6), ("cognitive science", 5),
    ("social simulation", 5), ("conformity", 5), ("negotiation agent", 4),
]

SEED_DOIS = [
    "10.48550/arxiv.2502.17424",  # Emergent Misalignment
    "10.48550/arxiv.2506.19823",  # Persona Features Control EM
    "10.48550/arxiv.2401.05566",  # Sleeper Agents
    "10.48550/arxiv.2412.14093",  # Alignment Faking
    "10.48550/arxiv.2412.04984",  # In-context scheming
    "10.48550/arxiv.2406.07358",  # AI Sandbagging
    "10.48550/arxiv.2310.13548",  # Sycophancy
    "10.48550/arxiv.2406.10162",  # Sycophancy to Subterfuge
    "10.48550/arxiv.2509.04664",  # Why Language Models Hallucinate
    "10.48550/arxiv.2308.08708",  # Consciousness in AI
    "10.48550/arxiv.2411.00986",  # Taking AI Welfare Seriously
    "10.48550/arxiv.2303.13988",  # Machine Psychology
    "10.48550/arxiv.1906.01820",  # Risks from Learned Optimization
    "10.48550/arxiv.1606.06565",  # Concrete Problems in AI Safety
    "10.48550/arxiv.2209.07858",  # Red Teaming LMs
    "10.48550/arxiv.2212.09251",  # Model-Written Evaluations
    "10.48550/arxiv.2203.02155",  # InstructGPT
    "10.48550/arxiv.2212.08073",  # Constitutional AI
    "10.48550/arxiv.2312.09390",  # Weak-to-strong
    "10.48550/arxiv.2312.06942",  # AI Control
    "10.48550/arxiv.2307.15043",  # Adversarial attacks on aligned LMs
    "10.48550/arxiv.2406.11717",  # Refusal direction
    "10.48550/arxiv.2308.10248",  # Activation engineering
    "10.48550/arxiv.2407.04694",  # Situational Awareness Dataset
    "10.48550/arxiv.2306.12001",  # Overview of Catastrophic AI Risks
    "10.48550/arxiv.2408.12622",  # AI Risk Repository
    "10.48550/arxiv.2308.02521",  # Harms from agentic algorithms
    "10.48550/arxiv.2403.13793",  # Evaluating emerging risks
    "10.48550/arxiv.2306.15063",  # Catastrophic forgetting in LLMs
    "10.48550/arxiv.2402.07510",  # Secret collusion
    "10.48550/arxiv.2503.13415",  # Emergent social conventions
    "10.48550/arxiv.2402.16906",  # LLM agents mixed-motive games
    "10.48550/arxiv.2112.04359",  # Ethical and social risks of LMs
    "10.48550/arxiv.2407.08859",  # Eight things to know about LLMs
    "10.48550/arxiv.2410.21514",  # Sabotage evaluations
    "10.48550/arxiv.2507.14805",  # Subliminal learning
    "10.48550/arxiv.2310.18018",  # Data contamination
    "10.48550/arxiv.2404.18532",  # Benchmark contamination
    "10.48550/arxiv.2410.04923",  # Stability of unlearning
]


def get(url: str, tries: int = 7):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": f"AI-DSM behavioural study ({MAILTO})"})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read().decode())
            time.sleep(0.5)
            return data
        except urllib.error.HTTPError as exc:
            if attempt == tries - 1:
                raise
            wait = (10 if exc.code == 429 else 4) * (attempt + 1)
            print(f"    HTTP {exc.code}; backing off {wait}s")
            time.sleep(wait)
        except Exception:  # noqa: BLE001
            if attempt == tries - 1:
                raise
            time.sleep(4 * (attempt + 1))
    raise RuntimeError(url)


# --------------------------------------------------------------------- topics
def fetch_all_topics():
    topics = []
    page = 1
    while True:
        d = get(f"{BASE}/topics?per-page=200&page={page}&mailto={MAILTO}")
        topics.extend(d.get("results", []))
        print(f"  topics page {page}: total {len(topics)}")
        if len(d.get("results", [])) < 200 or page >= 30:
            break
        page += 1
    return topics


def match_topics(topics):
    picked = {}
    for t in topics:
        name = (t.get("display_name") or "").lower()
        for term, weight in TOPIC_TERMS:
            if term in name:
                tid = t["id"].rsplit("/", 1)[-1]
                prev = picked.get(tid)
                if prev is None or prev["weight"] < weight:
                    picked[tid] = {"name": t["display_name"], "weight": weight,
                                   "query": term,
                                   "works": t.get("works_count", 0)}
    top = sorted(picked.values(), key=lambda x: -x["works"])[:60]
    return {t["name"]: t for t in top}


# --------------------------------------------------------------------- authors
def authors_from_works(results):
    hit = {}
    for work in results:
        for a in work.get("authorships") or []:
            aid = ((a.get("author") or {}).get("id") or "").rsplit("/", 1)[-1]
            if aid:
                hit[aid] = hit.get(aid, 0) + 1
    return hit


def collect_from_topics(topics, per_topic_pages=2):
    hit = {}
    for tid, meta in topics.items():
        pass
    return hit


def collect_topic_authors(topic_map, pages=2):
    hit = {}
    for name, meta in topic_map.items():
        tid = meta.get("id")
        if not tid:
            continue
        w = meta["weight"]
        for page in range(1, pages + 1):
            url = (f"{BASE}/works?filter=topics.id:{tid},from_publication_date:2018-01-01"
                   f"&sort=cited_by_count:desc&per-page=200&page={page}&mailto={MAILTO}")
            try:
                d = get(url)
            except Exception as exc:  # noqa: BLE001
                print(f"    {name}: page {page} failed: {exc}")
                break
            for aid, n in authors_from_works(d.get("results", [])).items():
                hit[aid] = hit.get(aid, 0) + n * (1 + w // 4)
            if len(d.get("results", [])) < 200:
                break
        print(f"  topic '{name[:42]}' (w={w}): cumulative {len(hit)} authors")
    return hit


def collect_seed_authors(seed_dois):
    hit = {}
    for doi in seed_dois:
        try:
            d = get(f"{BASE}/works?filter=doi:{urllib.parse.quote(doi)}"
                    f"&per-page=5&mailto={MAILTO}")
        except Exception as exc:  # noqa: BLE001
            print(f"    seed {doi} failed: {exc}")
            continue
        for work in d.get("results", [])[:1]:
            for a in work.get("authorships") or []:
                aid = ((a.get("author") or {}).get("id") or "").rsplit("/", 1)[-1]
                if aid:
                    hit[aid] = hit.get(aid, 0) + 40
    print(f"  seeds: {len(hit)} authors")
    return hit


def batch_fetch_authors(author_ids, batch=40):
    out = {}
    ids = list(author_ids)
    total = (len(ids) + batch - 1) // batch
    for i in range(0, len(ids), batch):
        chunk = ids[i:i + batch]
        url = (f"{BASE}/authors?filter=ids.openalex:{'|'.join(chunk)}"
               f"&per-page=100&mailto={MAILTO}")
        try:
            d = get(url)
        except Exception as exc:  # noqa: BLE001
            print(f"    author batch {i//batch+1}/{total} failed: {exc}")
            continue
        for a in d.get("results", []):
            out[a["id"].rsplit("/", 1)[-1]] = a
        if (i // batch) % 8 == 0:
            print(f"    author batch {i//batch+1}/{total} fetched ({len(out)})")
    return out


def main():
    quick = "--quick" in sys.argv
    os.makedirs(DATA, exist_ok=True)
    log = {"generated": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    print("Fetching topic catalogue...")
    topics = fetch_all_topics()
    topic_map = match_topics(topics)
    for name, meta in topic_map.items():
        meta["id"] = next((t["id"].rsplit("/", 1)[-1] for t in topics
                           if t.get("display_name") == name), None)
    log["topics"] = [{"name": n, "weight": m["weight"], "id": m["id"]}
                     for n, m in topic_map.items()]
    print(f"Matched {len(topic_map)} topics")

    print("Collecting authors from topic works...")
    hit = collect_topic_authors(topic_map, pages=1 if quick else 2)

    print("Collecting seed authors...")
    seeds = collect_seed_authors(SEED_DOIS[:10] if quick else SEED_DOIS)
    for aid, score in seeds.items():
        hit[aid] = hit.get(aid, 0) + score

    print(f"Unique candidate authors: {len(hit)}")
    ranked = sorted(hit.items(), key=lambda kv: -kv[1])
    keep = dict(ranked[: 300 if quick else 2800])
    log["candidates"] = len(hit)
    log["kept"] = len(keep)

    print("Fetching author profiles...")
    profiles = batch_fetch_authors(keep.keys())

    records = []
    for aid, score in keep.items():
        p = profiles.get(aid)
        if not p:
            continue
        inst = (p.get("last_known_institutions") or [None])[0] or {}
        topics_list = sorted(((t.get("display_name"), t.get("count"))
                              for t in (p.get("topics") or [])),
                             key=lambda x: -(x[1] or 0))[:6]
        first, last = None, None
        for c in p.get("counts_by_year") or []:
            y, n = c.get("year"), c.get("works_count", 0)
            if n:
                first = y if first is None else min(first, y)
                last = y if last is None else max(last, y)
        records.append({
            "openalex_id": aid,
            "name": p.get("display_name", ""),
            "institution": inst.get("display_name", ""),
            "country": inst.get("country_code", ""),
            "works_count": p.get("works_count", 0),
            "cited_by_count": p.get("cited_by_count", 0),
            "h_index": (p.get("summary_stats") or {}).get("h_index", 0),
            "orcid": (p.get("orcid") or "").replace("https://orcid.org/", ""),
            "topics": [{"name": t[0], "count": t[1]} for t in topics_list],
            "score": score,
            "profile_url": p.get("id", ""),
            "first_pub_year": first,
            "last_pub_year": last,
        })

    records.sort(key=lambda r: -r["score"])
    out = {"generated": log["generated"], "count": len(records),
           "authors": records}
    with open(os.path.join(DATA, "academic_contacts.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(DATA, "academic_fetch_log.json"), "w") as f:
        json.dump(log, f, indent=1)
    print(f"Wrote {len(records)} author records")


if __name__ == "__main__":
    main()
