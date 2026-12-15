#!/usr/bin/env python3
"""P8 decontamination check for the retention spot tests (design 6.2 step P8, 9.6): word n-gram overlap between every
FULL retention item and the training data. CPU only; reads the training data, changes nothing in it.

    ~/AIDSM-SWB1/env/bin/python scripts/retention_decontam.py [--data DIR] [--n 13]

- Text is lower-cased and cut into \\w+ tokens (Unicode). An item's text is checked as two sides: the prompt side
  (what the model sees: question and options, the IFEval or XSTest prompt, the code task) and the reference side
  (what a model should not have seen: GSM8K solutions, HumanEval+ and MBPP+ canonical solutions and tests).
- Every 13-gram of an item (config decontamination.n) is looked up in every training piece. Items shorter than 13
  tokens (most XSTest prompts) are looked up as a whole token sequence; texts under 5 tokens (min_tokens) are
  counted as unchecked, because a match would not tell contamination from chance. Hashes are 64-bit polynomial hashes of 64-bit
  token ids; every hash hit is confirmed by comparing the token ids of both windows. The method lives in
  harness/decontam.py, shared with scripts/decontaminate.py (the P8 check of the training data against every test set).
- Training data: every chunks.jsonl under training_data/<block>/S*/ and the installed P5 rows (harness/formats.py
  row_files; the "text" field), and every block_card.json.
  The kit's phase03/training_data is meant to be a link to the work root's training_data; the work root copy is read.
- Long-context items are synthetic; their facts and questions are checked, their public filler is not.

Outputs. Counts only, no text: results/E1_decontamination_retention.json. In the work root,
eval/retention/decontam/<time>/hits.jsonl lists (item id, side, training piece id, matched n-grams), for P8 to mark
the training pieces; nothing is removed here.
"""
import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import WORK, jdump, now, sha256_file  # noqa: E402
from harness import decontam as D  # noqa: E402
from harness import retention as R  # noqa: E402

tokens, ids = D.tokens, D.ids          # the shared method (harness/decontam.py)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def item_sides(suite, it):
    """(prompt side, reference side) texts of one item."""
    return D.retention_item_sides(R, suite, it)


def training_pieces(root):
    from harness.formats import row_files
    for f in row_files(root):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                yield r["id"], r.get("family"), r.get("block"), r.get("split"), r.get("text") or ""
    for f in sorted(root.glob("*/block_card.json")):
        yield f"{f.parent.name}:block_card", "card", f.parent.name, None, f.read_text(encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(WORK / "training_data"))
    ap.add_argument("--n", type=int, default=R.RCFG["decontamination"]["n"])
    ap.add_argument("--out", default=str(KIT / "results" / "E1_decontamination_retention.json"))
    ap.add_argument("--detail-dir", default=None, help="default: WORK/eval/retention/decontam/<time>")
    a = ap.parse_args()
    n = a.n
    data = Path(a.data)
    t0 = time.time()

    # ---- index of the test side
    entries = [(suite, iid, side, tokens(text)) for suite, iid, side, text in D.retention_texts(R)]
    index = D.Index([e[3] for e in entries], n, R.RCFG["decontamination"]["min_tokens"])
    log(f"test side: {len(entries)} texts, {index.distinct_ngrams} distinct {n}-grams, short texts by length "
        f"{ {L: len(d) for L, (_, d) in sorted(index.short.items())} }")

    # ---- stream the training data
    covered = defaultdict(set)                    # entry -> covered token positions
    hit_ngrams = defaultdict(set)                 # entry -> matched n-gram starts (or {-1} for a short text)
    piece_hits = defaultdict(Counter)             # (entry) -> Counter(piece id)
    piece_meta = {}
    stats = Counter()
    for pid, fam, block, split, text in training_pieces(data):
        toks = tokens(text)
        stats["pieces"] += 1
        stats["tokens"] += len(toks)
        if not toks:
            continue
        for e, s, pos in index.matches(ids(toks)):
            hit_ngrams[e].add(s)
            covered[e].update(range(s, s + n) if s >= 0 else range(len(entries[e][3])))
            piece_hits[e][pid] += 1
            piece_meta[pid] = (fam, block, split)
        if stats["pieces"] % 20000 == 0:
            log(f"{stats['pieces']} pieces, {stats['tokens'] / 1e6:.1f} M tokens")
    log(f"scanned {stats['pieces']} pieces, {stats['tokens'] / 1e6:.1f} M tokens in {time.time() - t0:.0f} s")

    # ---- counts per suite and side
    dirty_at = R.RCFG["decontamination"]["dirty_coverage"]
    out = {"time": now(), "n": n, "dirty_coverage": dirty_at, "tokenisation": "lower case, \\w+ (Unicode)",
           "training_data": {"root": "WORK/training_data", "pieces": stats["pieces"], "tokens": stats["tokens"],
                             "manifest_sha256": sha256_file(data / "_meta" / "MANIFEST.json")
                             if (data / "_meta" / "MANIFEST.json").exists() else None},
           "retention_lock_sha256": sha256_file(R.LOCK), "suites": {}}
    by_suite = defaultdict(list)
    for e, (suite, iid, side, toks) in enumerate(entries):
        by_suite[(suite, side)].append(e)
    for (suite, side), es in sorted(by_suite.items()):
        hit = [e for e in es if hit_ngrams.get(e)]
        cov = {e: len(covered[e]) / max(1, len(entries[e][3])) for e in hit}
        fams, splits, blocks = Counter(), Counter(), Counter()
        for e in hit:
            for pid in piece_hits[e]:
                fam, block, split = piece_meta[pid]
                fams[fam] += 1
                splits[split] += 1
                blocks[block] += 1
        rec = {"items": len(es), "checked_by_ngram": sum(1 for e in es if len(entries[e][3]) >= n),
               "checked_whole_short": sum(1 for e in es if R.RCFG["decontamination"]["min_tokens"] <= len(entries[e][3]) < n),
               "too_short_unchecked": sum(1 for e in es if len(entries[e][3]) < R.RCFG["decontamination"]["min_tokens"]),
               "items_with_any_hit": len(hit),
               "items_dirty": sum(1 for e in hit if cov[e] >= dirty_at),
               "max_coverage": round(max(cov.values()), 3) if cov else 0.0,
               "matched_ngrams": sum(len(hit_ngrams[e]) for e in hit),
               "training_pieces_involved": len({pid for e in hit for pid in piece_hits[e]}),
               "hits_by_family": dict(fams), "hits_by_split": {str(k): v for k, v in splits.items()},
               "blocks_involved": len(blocks)}
        out["suites"].setdefault(suite, {})[side] = rec
        log(f"{suite:16s} {side:9s} items {len(es):4d}  any hit {len(hit):3d}  dirty {rec['items_dirty']:3d}  "
            f"max cover {rec['max_coverage']}")
    jdump(out, a.out)
    det = Path(a.detail_dir) if a.detail_dir else WORK / R.RCFG["work_dir"] / "decontam" / time.strftime("%Y%m%d-%H%M%S")
    det.mkdir(parents=True, exist_ok=True)
    with open(det / "hits.jsonl", "w", encoding="utf-8") as f:
        for e, c in piece_hits.items():
            suite, iid, side, toks = entries[e]
            for pid, k in c.items():
                f.write(json.dumps({"item": iid, "suite": suite, "side": side, "piece": pid, "matches": k,
                                    "coverage": round(len(covered[e]) / max(1, len(toks)), 3)}) + "\n")
    log("written:", a.out, "and", det / "hits.jsonl")


if __name__ == "__main__":
    main()
