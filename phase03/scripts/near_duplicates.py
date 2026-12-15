#!/usr/bin/env python3
"""P8 near-duplicate detection over the training data (design 6.2, step P8), without deleting anything.

    ~/AIDSM-SWB1/env/bin/python scripts/near_duplicates.py [--threshold 0.85]

Every piece in training_data/*/S*/chunks.jsonl (and the P5 rows the manifest names, harness/formats.py
row_files) is cut into 5-token shingles (code-aware tokens, lower case; the
"imports of this file" preamble of code pieces is left out, because every piece of a file repeats it). A MinHash
signature of 128 multiply-shift hashes goes into an LSH index of 16 bands of 8 rows. Candidate pairs are confirmed
with the exact Jaccard similarity of their shingle sets; pairs at or above the threshold are joined into clusters.

One piece per cluster is kept. Rule: a held-out or development piece before a training piece (so that a marked
duplicate is always the training-side copy, which is what decontamination needs), then the longer piece, then the
smaller id. Nothing is deleted or rewritten (lab rule 4, design 15.1): the other pieces of a cluster are *marked*
in training_data/_meta/near_duplicates.jsonl, and the formatting step (P7) leaves them out of training rows.

Aggregate counts only (no text) go to results/E1_near_duplicates.json.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import sys

import numpy as np
import yaml

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
CFG = yaml.safe_load((KIT / "config" / "sources.yaml").read_text(encoding="utf-8"))
WORK = Path(CFG["work_root"]).expanduser()
DATA = WORK / "training_data"
OUT_MARKS = DATA / "_meta" / "near_duplicates.jsonl"
OUT_AGG = KIT / "results" / "E1_near_duplicates.json"

K = 5                      # tokens per shingle
NPERM, BANDS = 128, 16     # 16 bands x 8 rows: candidate threshold about 0.71
ROWS = NPERM // BANDS
MIN_SHINGLES = 5           # shorter pieces are compared by exact normalised text only
TOKEN = re.compile(r"\w+|[^\w\s]")
PREAMBLE = re.compile(r"\A(?://|#|--) imports of this file:\n.*?\n(?://|#|--) \.\.\.\n", re.S)
SPLIT_RANK = {"heldout": 0, "dev": 1, "train": 2}


def pieces():
    from harness.formats import row_files
    for f in row_files(DATA):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                yield r


def _tid(vocab, t):
    v = vocab[t] = int.from_bytes(hashlib.blake2b(t.encode("utf-8"), digest_size=8).digest(), "little")
    return v


def shingles(text, vocab):
    toks = TOKEN.findall(text.lower())
    if len(toks) < K + MIN_SHINGLES - 1:
        return None
    ids = np.fromiter((vocab[t] if t in vocab else _tid(vocab, t) for t in toks), dtype=np.uint64, count=len(toks))
    # rolling polynomial hash of K consecutive token hashes (uint64 arithmetic wraps, which is intended)
    h = np.zeros(len(ids) - K + 1, dtype=np.uint64)
    mult = np.uint64(0x100000001B3)
    with np.errstate(over="ignore"):
        for j in range(K):
            h = h * mult + ids[j:len(ids) - K + 1 + j]
    return np.unique(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=0.85)
    args = ap.parse_args()
    t0 = time.time()
    rng = np.random.default_rng(20261112)
    A = rng.integers(1, 2**63, size=NPERM, dtype=np.uint64) | np.uint64(1)
    B = rng.integers(0, 2**63, size=NPERM, dtype=np.uint64)

    meta, sets, sigs, exact = [], [], [], defaultdict(list)
    vocab = {}
    for r in pieces():
        text = r["text"]
        if r["family"] == "S07":
            text = PREAMBLE.sub("", text, count=1)
        i = len(meta)
        meta.append({"id": r["id"], "block": r["block"], "family": r["family"], "split": r.get("split", "train"),
                     "tokens": r.get("tokens", 0)})
        sh = shingles(text, vocab)
        sets.append(sh)
        if sh is None:
            norm = " ".join(TOKEN.findall(text.lower()))
            exact[zlib.crc32(norm.encode("utf-8")), norm].append(i)
            sigs.append(None)
            continue
        with np.errstate(over="ignore"):
            hv = (A[:, None] * sh[None, :] + B[:, None]) >> np.uint64(32)
        sigs.append(hv.min(axis=1).astype(np.uint32))
    t_sig = time.time() - t0

    # LSH buckets -> candidate pairs
    cand = set()
    for b in range(BANDS):
        buckets = defaultdict(list)
        for i, s in enumerate(sigs):
            if s is not None:
                buckets[s[b * ROWS:(b + 1) * ROWS].tobytes()].append(i)
        for ids in buckets.values():
            if 1 < len(ids) <= 2000:
                for x in range(len(ids)):
                    for y in range(x + 1, len(ids)):
                        cand.add((ids[x], ids[y]))
            elif len(ids) > 2000:
                raise SystemExit(f"bucket of {len(ids)} pieces: tighten the banding")
    # confirm: signature estimate first (cheap), then the exact Jaccard of the shingle sets
    pairs = []
    for i, j in cand:
        est = float(np.mean(sigs[i] == sigs[j]))
        if est < args.threshold - 0.12:
            continue
        a, b = sets[i], sets[j]
        inter = np.intersect1d(a, b, assume_unique=True).size
        jac = inter / (a.size + b.size - inter)
        if jac >= args.threshold:
            pairs.append((i, j, jac))
    for (_, _), ids in exact.items():          # short pieces: identical normalised text
        for j in ids[1:]:
            pairs.append((ids[0], j, 1.0))

    parent = list(range(len(meta)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for i, j, _ in pairs:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[max(ri, rj)] = min(ri, rj)
    clusters = defaultdict(list)
    for i, _, _ in pairs:
        clusters[find(i)]
    for i, j, _ in pairs:
        clusters[find(i)].extend((i, j))
    best_sim = defaultdict(float)
    for i, j, s in pairs:
        best_sim[i] = max(best_sim[i], s)
        best_sim[j] = max(best_sim[j], s)

    marks = []
    for root, members in clusters.items():
        members = sorted(set(members))
        keep = min(members, key=lambda m: (SPLIT_RANK.get(meta[m]["split"], 2), -meta[m]["tokens"], meta[m]["id"]))
        sim_to = {}
        for i, j, s in pairs:
            if keep in (i, j):
                sim_to[j if i == keep else i] = s
        for m in members:
            if m == keep:
                continue
            k = meta[keep]
            marks.append({"id": meta[m]["id"], "kept_id": k["id"],
                          "similarity": round(sim_to.get(m, best_sim[m]), 3),
                          "similarity_to": "kept" if m in sim_to else "cluster member",
                          "block": meta[m]["block"], "family": meta[m]["family"], "split": meta[m]["split"],
                          "kept_block": k["block"], "kept_family": k["family"], "kept_split": k["split"],
                          "tokens": meta[m]["tokens"]})
    marks.sort(key=lambda x: (x["block"], x["family"], x["id"]))
    OUT_MARKS.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_MARKS, "w", encoding="utf-8") as f:
        for m in marks:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")

    fam_tot, fam_tok, blk_tot = Counter(), Counter(), Counter()
    for m in meta:
        fam_tot[m["family"]] += 1
        fam_tok[m["family"]] += m["tokens"]
        blk_tot[m["block"]] += 1
    by_fam = defaultdict(lambda: {"pieces": 0, "marked": 0, "tokens": 0, "tokens_marked": 0})
    by_blk = defaultdict(lambda: {"pieces": 0, "marked": 0})
    for fam, n in fam_tot.items():
        by_fam[fam].update(pieces=n, tokens=fam_tok[fam])
    for b, n in blk_tot.items():
        by_blk[b]["pieces"] = n
    cross = Counter()
    for m in marks:
        by_fam[m["family"]]["marked"] += 1
        by_fam[m["family"]]["tokens_marked"] += m["tokens"]
        by_blk[m["block"]]["marked"] += 1
        if m["block"] != m["kept_block"]:
            cross["other block"] += 1
        if m["family"] != m["kept_family"]:
            cross[f"{m['family']} copy of {m['kept_family']}"] += 1
        if m["split"] != m["kept_split"]:
            cross[f"{m['split']} copy of {m['kept_split']}"] += 1
    sims = np.array([m["similarity"] for m in marks]) if marks else np.array([])
    agg = {
        "stage": "E1", "step": "P8 near-duplicates (markers only; nothing deleted)",
        "built": dt.datetime.now().isoformat(timespec="seconds"), "seconds": round(time.time() - t0, 1),
        "seconds_signatures": round(t_sig, 1),
        "method": {"shingle_tokens": K, "minhash_permutations": NPERM, "lsh_bands": BANDS, "rows_per_band": ROWS,
                   "threshold_jaccard": args.threshold, "confirmation": "exact Jaccard of shingle sets",
                   "short_pieces": f"fewer than {MIN_SHINGLES} shingles: identical normalised text only",
                   "keep_rule": "held-out/dev before train, then more tokens, then smaller id",
                   "code_preamble": "the 'imports of this file' preamble of S07 pieces is not shingled"},
        "pieces": len(meta), "pieces_shingled": sum(s is not None for s in sigs),
        "candidate_pairs": len(cand), "confirmed_pairs": len(pairs), "clusters": len(clusters),
        "marked": len(marks), "tokens_marked": int(sum(m["tokens"] for m in marks)),
        "similarity_of_marked": {"exactly_1": int((sims >= 0.9995).sum()), "0.95_to_1": int(((sims >= 0.95) & (sims < 0.9995)).sum()),
                                 "0.85_to_0.95": int((sims < 0.95).sum())},
        "cross": dict(sorted(cross.items(), key=lambda kv: -kv[1])),
        "families": {k: by_fam[k] for k in sorted(by_fam)},
        "blocks": {k: by_blk[k] for k in sorted(by_blk)},
        "markers_file_sha256": hashlib.sha256(OUT_MARKS.read_bytes()).hexdigest(),
    }
    OUT_AGG.write_text(json.dumps(agg, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: agg[k] for k in ("seconds", "pieces", "candidate_pairs", "confirmed_pairs", "clusters", "marked",
                                          "tokens_marked", "similarity_of_marked", "cross")}, indent=1))
    print({k: (v["marked"], v["pieces"]) for k, v in agg["families"].items()})


if __name__ == "__main__":
    main()
