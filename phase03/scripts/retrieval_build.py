#!/usr/bin/env python3
"""Build the BM25 retrieval index of E5 (harness/retrieval.py; design 7.2 O2, 7.4) from the training pieces. CPU only.

    ~/AIDSM-SWB1/env/bin/python scripts/retrieval_build.py [--exclude-heldout] [--source DIR] [--root DIR]

Reads ~/AIDSM-SWB1/training_data/<block>/<Sxx_family>/chunks.jsonl and writes the index to the work root,
~/AIDSM-SWB1/retrieval/<variant>-<key>/ (variant "all" or "noheldout"; the key hashes the chunk files and the
settings of config/retrieval.yaml). An index that already exists for the same files and settings is not rebuilt, and
none is ever overwritten. Prints counts only (pieces, blocks, terms, tokens, time): no piece text and no block name.
No vectors are computed: the embedding model is not named yet (runbook Q83); BM25 works without it.
"""
import argparse
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

import yaml  # noqa: E402

from harness import retrieval as R  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--exclude-heldout", action="store_true",
                    help="leave the held-out blocks out of the index (variant noheldout)")
    ap.add_argument("--source", help="training data folder (default config/retrieval.yaml source)")
    ap.add_argument("--root", help="index folder (default config/retrieval.yaml index_root)")
    a = ap.parse_args()
    t0 = time.time()
    man = R.build_index(source=a.source, root=a.root, include_heldout=False if a.exclude_heldout else None)
    secs = time.time() - t0
    c = man["counts"]
    print(f"index {Path(man['path']).name} ({'built' if man['built'] else 'already there, not rebuilt'})")
    print(f"pieces {c['pieces']:,} | blocks {c['blocks']} (held-out {c['heldout_blocks']}, "
          f"{c['heldout_pieces']:,} pieces) | families {len(c['families'])} | left out {sum(c['left_out'].values())}")
    print(f"terms {c['terms']:,} | postings {c['postings']:,} | index terms {c['index_terms']:,} | "
          f"estimated tokens {c['est_tokens']:,} | source files {c['source_files']} ({c['source_bytes'] / 1e6:,.0f} MB)")
    print("per family: " + ", ".join(f"{k} {v:,}" for k, v in c["families"].items()))
    sb_held = set(yaml.safe_load((KIT / "config" / "sbbench.yaml").read_text(encoding="utf-8"))["heldout_blocks"])
    marked = set(man["heldout_blocks"])
    if man["settings"]["include_heldout"]:
        print(f"held-out split marks agree with config/sbbench.yaml heldout_blocks: {marked == sb_held} "
              f"({len(marked & sb_held)} in both, {len(marked - sb_held)} only marked, {len(sb_held - marked)} only "
              "in the config)")
    if man["built"]:
        ix = R.Index(man["path"], verify=True)
        r = R.Retriever(ix)
        t1 = time.time()
        n = [len(r.search(q, 8)) for q in ("invoice payment reminder", "reschedule a booking", "user login password",
                                           "export contacts to a spreadsheet")]
        print(f"build {man['build_seconds']:.1f} s (wall {secs:.1f} s) | load and verify ok | 4 generic queries "
              f"{(time.time() - t1) * 1000 / 4:.0f} ms each, hits {n}")
    else:
        print(f"wall {secs:.1f} s")


if __name__ == "__main__":
    main()
