#!/usr/bin/env python3
"""8-gram leak check: does any training text appear in a git-visible file of the kit? (CLAUDE.md: never commit training
text; results/ holds aggregate numbers only.)

    ~/AIDSM-SWB1/env/bin/python scripts/leak_check.py [--files a.py,b.yaml] [--max-blocks 2] [--min-run 10] [--show 0]

Every git-visible file of phase03 (tracked, or untracked and not ignored) is cut into lower-case word 8-grams (words =
runs of letters, digits and underscores; punctuation and spacing ignored). The training rows (training_data/*/S*/
chunks.jsonl: the text, train and held-out alike; not the context header, which the builder writes from the kit's own
config/sources.yaml and config/public_blocks.yaml) and the replay pools (replay/pool/*.jsonl, replay/self/*/
selfreplay.jsonl: every message) are streamed through the same cut, and every file 8-gram found in them is a hit.
Hashes only: no text is kept or printed (unless --show N prints N hit 8-grams per file, for review on the screen).

What fails. Single shared 8-grams are expected: code idioms ("from pathlib import Path import numpy as np", the
sys.path line of every script) occur in the training code too. A leaked excerpt is a *run*: n consecutive shared words
give n - 7 consecutive shared 8-grams. The check fails when a file has a run of at least --min-run (default 10, i.e.
17 words in a row; CLAUDE.md allows excerpts of at most 25 words in documents) of block-specific shared 8-grams. An
8-gram found in rows of more than --max-blocks different blocks (licence headers and the like) is "common" and breaks
no run. Exit code 1 on a failure.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import WORK  # noqa: E402

N = 8
WORD = re.compile(r"\w+")
TEXT_EXT = {".py", ".md", ".yaml", ".yml", ".json", ".jsonl", ".txt", ".csv", ".tsv", ".html", ".css", ".js", ".ts",
            ".sh", ".toml", ".cfg", ".ini", ".tex", ".bib", ".svg", ".xml"}


IMPORT_LINE = re.compile(r"(?m)^\s*(?:import\s.*|from\s+\S+\s+import\s.*|(?:const|let|var)\s.*=\s*require\(.*)$")


def words(text):
    """Lower-case words of a text without its import lines (import blocks are idioms, not excerpts)."""
    return WORD.findall(IMPORT_LINE.sub(" ", text).lower())


def grams(text):
    w = words(text)
    for i in range(len(w) - N + 1):
        g = w[i:i + N]
        if all(x.isdigit() for x in g):                   # number lists are not text
            continue
        yield hashlib.blake2b(" ".join(g).encode(), digest_size=8).digest()


def visible_files(kit=KIT):
    out = subprocess.run(["git", "-C", str(kit), "ls-files", "-co", "--exclude-standard", "--", "."],
                         capture_output=True, text=True, check=True).stdout
    return [kit / p for p in out.split("\n") if p.strip()]


def rows_text(work=WORK):
    """(block, text) of every training row and every replay row, streamed."""
    from harness.formats import row_files
    for f in row_files(work / "training_data"):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    yield r.get("block", "?"), r.get("text") or ""
    for f in sorted((work / "replay").glob("pool/*.jsonl")) + sorted((work / "replay").glob("self/*/selfreplay.jsonl")):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    r = json.loads(line)
                    yield f"replay:{r.get('id', '?')}", "\n".join(m.get("content", "") for m in r.get("messages", []))


def check(files, rows, max_blocks=2):
    """{file: {"grams", "specific", "common", "longest_run"}} for the given files against the (block, text) rows."""
    by_file, order = {}, {}
    want = defaultdict(set)
    for f in files:
        try:
            text = Path(f).read_text(encoding="utf-8")
        except (UnicodeDecodeError, FileNotFoundError, IsADirectoryError):
            continue
        seq = list(grams(text))
        g = set(seq)
        by_file[str(f)], order[str(f)] = g, seq
        for h in g:
            want[h].add(str(f))
    seen = defaultdict(set)                            # gram -> blocks it occurs in
    for block, text in rows:
        for h in grams(text):
            if h in want and len(seen[h]) <= max_blocks:
                seen[h].add(block)
    out = {}
    for f, g in by_file.items():
        hits = [h for h in g if h in seen]
        spec = [h for h in hits if len(seen[h]) <= max_blocks]
        sp = set(spec)
        run = best = 0
        for h in order[f]:
            run = run + 1 if h in sp else 0
            best = max(best, run)
        out[f] = {"grams": len(g), "specific": len(spec), "common": len(hits) - len(spec), "longest_run": best,
                  "_hits": spec}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", default=None, help="comma-separated paths (default: every git-visible file)")
    ap.add_argument("--max-blocks", type=int, default=2)
    ap.add_argument("--min-run", type=int, default=10)
    ap.add_argument("--show", type=int, default=0)
    a = ap.parse_args(argv)
    files = [Path(x).resolve() for x in a.files.split(",")] if a.files else visible_files()
    files = [f for f in files if f.suffix.lower() in TEXT_EXT or not f.suffix]
    res = check(files, rows_text(), a.max_blocks)
    bad = {f: v for f, v in res.items() if v["longest_run"] >= a.min_run}
    shown = {f: v for f, v in res.items() if v["specific"]} if a.show else bad
    tot = sum(v["grams"] for v in res.values())
    print(f"{len(res)} files, {tot:,} 8-grams; shared 8-grams: {sum(v['specific'] for v in res.values())} specific, "
          f"{sum(v['common'] for v in res.values())} common; longest run {max((v['longest_run'] for v in res.values()), default=0)}"
          f"; files with a run of {a.min_run} or more: {len(bad)}")
    for f, v in sorted(shown.items()):
        print(f"  {Path(f).relative_to(KIT) if KIT in Path(f).parents else f}: {v['specific']} specific, "
              f"{v['common']} common of {v['grams']}, longest run {v['longest_run']}")
        if a.show:                                     # the file's own 8-grams (git-visible text), for review
            w = words(Path(f).read_text(encoding="utf-8"))
            hit = set(v["_hits"])
            shown = []
            for i in range(len(w) - N + 1):
                g = " ".join(w[i:i + N])
                if hashlib.blake2b(g.encode(), digest_size=8).digest() in hit and g not in shown:
                    shown.append(g)
            for g in shown[:a.show]:
                print("      ", g)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
