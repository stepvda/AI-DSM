#!/usr/bin/env python3
"""Build the BM25 retrieval index of E5 (harness/retrieval.py; design 7.2 O2, 7.4) from the training pieces. CPU only.

    ~/AIDSM-SWB1/env/bin/python scripts/retrieval_build.py [--exclude-heldout] [--source DIR] [--root DIR] [--embed]

Reads ~/AIDSM-SWB1/training_data/<block>/<Sxx_family>/chunks.jsonl and writes the index to the work root,
~/AIDSM-SWB1/retrieval/<variant>-<key>/ (variant "all" or "noheldout"; the key hashes the chunk files and the
settings of config/retrieval.yaml). An index that already exists for the same files and settings is not rebuilt, and
none is ever overwritten. Prints counts only (pieces, blocks, terms, tokens, time): no piece text and no block name.

--embed (runbook Q83, decided 15 Dec): also compute the piece vectors of Qwen3-Embedding-0.6B (harness/embedder.py) and
store them beside the index, dense/qwen3-embedding-0.6b.npy with its .json (index key, count, dimension, SHA-256).
A GPU job under the guard (about an hour for 87,000 pieces): run it detached, in a gap between heavy jobs (design 11.1).
Vectors already stored for this index are kept, never recomputed. Set `embedder` in config/retrieval.yaml once they
are there; until then retrieval stays keyword-only (BM25).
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
    ap.add_argument("--embed", action="store_true", help="also compute and store the piece vectors (GPU, Q83)")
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
    if a.embed:
        embed(man)


def embed(man):
    """Piece vectors of the embedder, under the guard; counts and times only."""
    import numpy as np
    from harness import embedder as E
    from harness.guard import Guard
    ix = R.Index(man["path"], verify=True)
    t0 = time.time()
    emb = E.Qwen3Embedder(task=R.CFG.get("embed_query_task"))
    print(f"embedder {emb.name} (revision {str(emb.revision)[:12]}, weights checked) loaded in {time.time() - t0:.1f} s")
    if ix.vectors(emb.name) is not None:
        print(f"vectors {emb.name} already stored for {ix.path.name}: kept, not recomputed")
        return
    batch, every, state = 64, 50, {"n": 0, "t": time.time()}
    with Guard(f"retrieval_embed_{ix.path.name}") as guard:
        def log(msg):
            guard.safe_point()
            state["n"] += 1
            if state["n"] % every == 0 or state["n"] * batch >= ix.n:
                done = min(state["n"] * batch, ix.n)
                el = time.time() - state["t"]
                print(f"{time.strftime('%H:%M:%S')} embedded {done:,}/{ix.n:,} pieces | {emb.tokens_seen:,} tokens | "
                      f"{emb.tokens_seen / max(el, 1e-9):,.0f} tok/s | {el / 60:.1f} min", flush=True)
        vecs = ix.embed(emb, batch=batch, log=log)
    meta = ix.dense_path(emb.name).with_suffix(".json")
    norms = np.linalg.norm(vecs, axis=1)
    print(f"vectors {vecs.shape[0]:,} x {vecs.shape[1]} stored ({meta.name}); norms {norms.min():.4f}-{norms.max():.4f}; "
          f"{emb.tokens_seen:,} tokens in {(time.time() - state['t']) / 60:.1f} min")
    r = R.Retriever(ix, embedder=emb)
    t1 = time.time()
    hits = [len(r.search(q, 8)) for q in ("invoice payment reminder", "reschedule a booking", "user login password",
                                          "export contacts to a spreadsheet")]
    print(f"hybrid check: 4 generic queries {(time.time() - t1) * 1000 / 4:.0f} ms each, hits {hits}")


if __name__ == "__main__":
    main()
