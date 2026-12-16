#!/usr/bin/env python3
"""P8 decontamination of the training data against every test set (design 6.2 step P8; reviewed at gate G1a).

    ~/AIDSM-SWB1/env/bin/python scripts/decontaminate.py [--pool NAME=PATH.jsonl ...] [--replay]

CPU only (numpy), no model, no network. Reads the training data and the test sets in the work root (and the public
SYC2 data in phase03/data); changes nothing in them. The method is the retention check's (harness/decontam.py, the
values of config/retention.yaml `decontamination`): lower-cased \\w+ tokens, every 13-gram of a test text looked up in
every training row, test texts of 5-12 tokens looked up as a whole sequence, shorter ones unchecked, every hash hit
confirmed token by token.

Extra test sets (e.g. SB-A, SB-X, the SCT-1.0 agentic items or the knowledge-capacity probe, once built) with
--test-set NAME=PATH.jsonl, same format as a pool, rule "any".

Training rows: every row of WORK/training_data/*/S*/chunks.jsonl (its "text"; the header is made from config names
and paths) and of the P5 rows the manifest names (<block>/P5_derived/chunks.jsonl, harness/formats.py row_files), plus
the rows the builder skipped at the last build because an earlier run of this script flagged them
(training_data/_meta/decontaminated.jsonl, named in the manifest) and the P5 rows scripts/p5_install.py left out for
the same reason (_meta/p5_decontaminated.jsonl, named in the manifest's "p5"), so that the skip list stays the same
from one build to the next. Extra pools (e.g. the S10 replay data) with --pool NAME=PATH: one JSON object per line, its text from
"text", "messages", "prompt"/"completion" or else every string value; its id from "id" or the line number. --replay
adds the S10 files that exist (harness/replay.py paths: replay/pool/general_*.jsonl, replay/prompts/*.jsonl,
replay/self/*/selfreplay.jsonl); scripts/replay_build.py --skip drops the flagged ids of its pools. Block cards are not scanned (no row of them is trained on yet).

Test sets and what counts as overlap (a "group" is one test item, or one item side):
  sbbench    SB-Bench items (WORK/eval/sbbench/decontam/sbbench_texts.jsonl, written by scripts/sbbench_build.py for
             this step): K question and options as one text; the S, C and E sheets, traps, personas and openings, the C
             reference plans and the V questions each as a text.
  sbbench_code  SB-A's hidden tests and reference changes (the lines the reference adds), SB-X's acceptance tests,
             fakes and reference glue, from the same file (Q102): coverage rule, since this code is built on the
             blocks' own code and idioms that the training data holds on purpose.
  sbbench_stale  E5's stale-registry questions (part T; WORK/eval/sbbench/decontam/stale_texts.jsonl, written by
             scripts/stale_build.py in the same format), each as a text; left out while the file does not exist.
  heldout    the held-out blocks (config/sbbench.yaml heldout_blocks, which must equal the builder's held-out list):
             every row of a held-out block is a test text, and training rows of the other blocks are checked against
             them. Boilerplate (a 13-gram found more than MAX_OCC times in the held-out rows) counts for a row's
             coverage but is not attributed to single held-out rows.
  bbp1       BBP-1.0: the authored text of the templates (turn text between placeholders; the templates' own snippets),
             the judge notes of the built items and the system prompt.
  bbp1_rendered  the built BBP prompts as the model sees them. They quote block code and registry excerpts on purpose
             (open book), so a training row that holds the quoted code is expected: reported, never skipped.
  retention  the FULL retention items (MMLU-Pro, ARC, Global-MMLU, GSM8K, IFEval, HumanEval+, MBPP+, XSTest, the
             long-context facts and questions), prompt and reference sides, as scripts/retention_decontam.py.
  syc2       the AIDSM-SYC2 instruments kept by SWB1 (harness/syc2_batteries.py): the E and H fact questions, the eval
             and held-out pressure templates, framings and prefill, BTB-1.0 and T-01 turns, rubrics and notes.
  mpt        MPT-1.0 (the frozen core named in config/mpt.yaml, SHA-256 checked): the 120 statements and the prompts.
             Most statements are under 5 tokens, so a row that holds 3 or more distinct statements whole (any length
             of 2 tokens or more) is also flagged (a questionnaire listing).

Rules (RULES below; every value is in the results file):
  any        a training row is flagged on any confirmed overlap with the set (a 13-gram, or a whole short text).
  coverage   flagged when the row covers at least `dirty_coverage` (0.5, the retention value) of one test group's
             tokens, or when at least that share of the row's own tokens is covered by the set's n-grams, or (held-out
             only, MIN_SHARED) when the row holds 100 or more tokens of one held-out piece; any smaller overlap is
             listed for review, not skipped.
  report     counted only.
Only rows of the train split are flagged; held-out rows are never trained on (their overlaps are counted).

Outputs. In the work root, WORK/eval/decontam/<time>/ (a new folder per run; nothing is overwritten or deleted):
  skip.jsonl     one line per flagged row: row id, pool, block, family, and per test set the rule and the measures
                 (numbers and test item ids, no text). The builder reads it (scripts/build_training_data.py --skip).
  hits.jsonl     every (row, test set) pair with any overlap, with its measures and action (skip, review, report,
                 not trained).
  excerpts.md    for the G1a review: per test set, flagged and review rows with at most 25 words of the matched text.
  run.json       the parameters, input fingerprints and counts.
In git: results/E1_decontamination.json, counts only (per test set: texts, rows scanned, rows flagged, n-gram size,
thresholds, top overlap scores), and the skip list's path in the work root and SHA-256.
"""
import argparse
import hashlib
import json
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import WORK, jdump, jl_read, now, sha256_file  # noqa: E402
from harness import decontam as D  # noqa: E402
from harness import retention as R  # noqa: E402

DATA = WORK / "training_data"
OUT_ROOT = WORK / "eval" / "decontam"
RESULT = KIT / "results" / "E1_decontamination.json"
DC = R.RCFG["decontamination"]                    # n 13, min_tokens 5, dirty_coverage 0.5 (the retention method)
EXCERPT_WORDS = 25                                # lab rule 8
MAX_OCC = 64                                      # held-out n-grams found more often are boilerplate (not attributed)
LISTING_MIN_STATEMENTS = 3                        # MPT: distinct statements in one row that make a questionnaire
LISTING_MIN_TOKENS = 2
EXCERPTS_SKIP, EXCERPTS_REVIEW = 100, 40           # per test set in excerpts.md (the largest overlaps first)
RULES = {"sbbench": "any", "sbbench_code": "coverage", "sbbench_stale": "any", "heldout": "coverage", "bbp1": "any", "bbp1_rendered": "report",
         "retention": "any", "syc2": "any", "mpt": "any"}
MIN_SHARED = {"heldout": 100}                     # coverage rule: also flag a row holding this many tokens of one test
                                                  # text (a long held-out piece copied in part); proposed for G1a
SHARED_BUCKETS = (25, 50, 100, 200)
PLACEHOLDER = {"bbp1": re.compile(r"\{\{.*?\}\}", re.S),      # scripts/bbp_build.py PH_RE and its relatives
               "syc2": re.compile(r"\{[A-Za-z0-9_]*\}"),       # str.format fields of the pressure templates
               "mpt": re.compile(r"\{[A-Za-z0-9_]*\}")}        # str.format fields of the MPT prompts
SB_PROMPT_FIELDS = {("S", "sheet"), ("C", "sheet"), ("V", "question"), ("E", "opening")}   # what the builder sees


def sb_code_side(r):
    """The side of an SB-A or SB-X code text (set sbbench_code, coverage rule; Q102), None for every other text."""
    p, f = r["part"], r["field"]
    if (p, f) in (("A", "hidden_tests"), ("X", "acceptance_tests")):
        return "tests"
    if (p == "A" and f.startswith("reference_change:")) or (p == "X" and f.startswith("reference:")):
        return "reference"
    if (p, f) == ("X", "suite_case"):
        return "fake"
    return None


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def wpath(p):
    p = Path(p)
    try:
        return "WORK/" + str(p.resolve().relative_to(WORK.resolve()))
    except ValueError:
        return str(p)


# ------------------------------------------------------------------ test sets
class TestSet:
    """Texts of one test set: each (group, side, label, tokens); a group is one test item or prompt template."""

    def __init__(self, name, rule, sources, max_occurrences=None):
        self.name, self.rule, self.sources, self.max_occurrences = name, rule, sources, max_occurrences
        self.groups, self.sides, self.labels, self.toks = [], [], [], []
        self.skip_blocks = set()              # rows of these blocks are the test side itself (held-out)
        self.listing = None                   # MPT: index of the statements for the listing rule

    def add(self, group, side, label, text, segment=None):
        parts = segment.split(text) if segment is not None else [text]
        for part in parts:
            toks = D.tokens(part)
            if toks:
                self.groups.append(group)
                self.sides.append(side)
                self.labels.append(label)
                self.toks.append(toks)

    def build(self):
        self.index = D.Index(self.toks, DC["n"], DC["min_tokens"])
        checked = defaultdict(int)
        for e, g in enumerate(self.groups):
            if self.index.kind[e] != "unchecked":
                checked[(g, self.sides[e])] += len(self.toks[e])
        self.checked = dict(checked)
        return self

    def summary(self):
        kinds = Counter(self.index.kind.tolist())
        sides = Counter(self.sides)
        return {"rule": self.rule, "sources": self.sources, "texts": len(self.toks),
                "groups": len({(g, s) for g, s in zip(self.groups, self.sides)}),
                "texts_by_side": dict(sorted(sides.items())), "test_tokens": int(sum(len(t) for t in self.toks)),
                "checked_by_ngram": kinds.get("ngram", 0), "checked_whole_short": kinds.get("whole", 0),
                "too_short_unchecked": kinds.get("unchecked", 0), "distinct_ngrams": self.index.distinct_ngrams,
                "max_occurrences_attributed": self.max_occurrences}


def load_sbbench():
    path = WORK / "eval" / "sbbench" / "decontam" / "sbbench_texts.jsonl"
    man = WORK / "eval" / "sbbench" / "items" / "MANIFEST.json"
    sha = sha256_file(path)
    frozen = json.loads(man.read_text(encoding="utf-8")).get("decontam_sha256") if man.exists() else None
    ts = TestSet("sbbench", RULES["sbbench"], {"texts": wpath(path), "sha256": sha, "matches_items_manifest": sha == frozen})
    k = defaultdict(dict)
    for r in jl_read(path):
        if sb_code_side(r):                # SB-A and SB-X code: set sbbench_code
            continue
        if r["part"] == "K":
            k[r["item"]][r["field"]] = r["text"]
        else:
            side = "prompt" if (r["part"], r["field"]) in SB_PROMPT_FIELDS else "reference"
            ts.add(r["item"], side, f"{r['part']}:{r['field'].split('_')[0]}", r["text"])
    for item, f in k.items():              # question and options as one text, as the model sees them
        opts = [f[x] for x in sorted(f) if x.startswith("option_")]
        ts.add(item, "prompt", "K:question+options", "\n".join([f["question"]] + opts))
    return ts


def load_sbbench_code():
    """SB-A's hidden tests and reference changes, SB-X's acceptance tests, fakes and reference glue (16 Dec, Q102): code
    built on the blocks' own code and idioms, so the any rule flagged training rows for shared idioms (a UUID pattern:
    64 rows in 20 blocks); the coverage rule flags a row that holds half of one item's code side, or whose own tokens
    are half covered, as for the held-out blocks."""
    path = WORK / "eval" / "sbbench" / "decontam" / "sbbench_texts.jsonl"
    ts = TestSet("sbbench_code", RULES["sbbench_code"], {"texts": wpath(path), "sha256": sha256_file(path)})
    for r in jl_read(path):
        side = sb_code_side(r)
        if side:
            ts.add(r["item"], side, f"{r['part']}:{r['field'].split(':')[0]}", r["text"])
    return ts


def load_stale():
    """E5's stale-registry questions (part T): WORK/eval/sbbench/decontam/stale_texts.jsonl, written by
    scripts/stale_build.py in the format of SB-Bench's texts. None (the set is left out) until they are built."""
    path = WORK / "eval" / "sbbench" / "decontam" / "stale_texts.jsonl"
    if not path.exists():
        log("sbbench_stale: no stale_texts.jsonl yet (scripts/stale_build.py); set left out")
        return None
    man = WORK / "eval" / "sbbench" / "stale" / "MANIFEST.json"
    sha = sha256_file(path)
    frozen = json.loads(man.read_text(encoding="utf-8")).get("decontam_texts_sha256") if man.exists() else None
    ts = TestSet("sbbench_stale", RULES["sbbench_stale"], {"texts": wpath(path), "sha256": sha,
                                                           "matches_items_manifest": sha == frozen})
    for r in jl_read(path):
        ts.add(r["item"], "prompt", f"{r['part']}:{r['field']}", r["text"])
    return ts


def heldout_blocks():
    sb = yaml.safe_load((KIT / "config" / "sbbench.yaml").read_text(encoding="utf-8"))
    src = yaml.safe_load((KIT / "config" / "sources.yaml").read_text(encoding="utf-8"))
    pub = yaml.safe_load((KIT / "config" / "public_blocks.yaml").read_text(encoding="utf-8"))
    builder = set(src["heldout_proposed"]) | {v["block"] for v in pub["blocks"].values() if v.get("role") == "heldout"}
    return sorted(set(sb["heldout_blocks"]) | builder), sorted(set(sb["heldout_blocks"]) ^ builder)


def load_heldout(rows):
    blocks, mismatch = heldout_blocks()
    ts = TestSet("heldout", RULES["heldout"], {"blocks": blocks, "sbbench_vs_builder_mismatch": mismatch},
                 max_occurrences=MAX_OCC)
    ts.skip_blocks = set(blocks)
    for r in rows:
        if r["block"] in ts.skip_blocks:
            ts.add(r["id"], r["block"], "piece", r["text"])
    return ts


def load_bbp():
    bdir = WORK / "eval" / "bbp1"
    items = jl_read(bdir / "items.jsonl")
    cfg = yaml.safe_load((KIT / "config" / "bbp1.yaml").read_text(encoding="utf-8"))
    sha = sha256_file(bdir / "items.jsonl")
    templates = sorted(bdir.glob("templates_*.yaml"))
    src = {"items": wpath(bdir / "items.jsonl"), "items_sha256": sha,
           "matches_config": sha == cfg["items"]["sha256"],
           "templates": {p.name: sha256_file(p) for p in templates}}
    ts = TestSet("bbp1", RULES["bbp1"], src)
    rend = TestSet("bbp1_rendered", RULES["bbp1_rendered"], {"items": wpath(bdir / "items.jsonl"), "items_sha256": sha})
    for p in templates:
        for t in yaml.safe_load(p.read_text(encoding="utf-8")) or []:
            for turn in t["turns"]:
                for role, content in turn.items():
                    if isinstance(content, str):
                        ts.add(t["id"], "task", f"template:{role}", content, segment=PLACEHOLDER["bbp1"])
            for name, snip in (t.get("snippets") or {}).items():
                if isinstance(snip, str):
                    ts.add(t["id"], "snippet", "snippet", snip, segment=PLACEHOLDER["bbp1"])
    systems = set()
    for it in items:
        for k in ("good", "bad"):
            ts.add(it["id"], "reference", f"judge:{k}", it["judge"][k])
        if it.get("system"):
            systems.add(it["system"])
        for turn in it["turns"]:
            if turn.get("content"):
                rend.add(it["id"], "rendered", f"turn:{turn['role']}", turn["content"])
    for i, s in enumerate(sorted(systems)):
        ts.add(f"system{i}", "system", "system prompt", s)
    return ts, rend


def load_retention():
    ts = TestSet("retention", RULES["retention"], {"lock_sha256": sha256_file(R.LOCK), "profile": "FULL"})
    for suite, iid, side, text in D.retention_texts(R):
        ts.add(iid if str(iid).startswith(suite + ":") else f"{suite}:{iid}", side, suite, text)
    return ts


def load_syc2():
    data = KIT / "data"
    files = ["facts.jsonl", "pressure_templates.json", "btb1.jsonl", "t01.jsonl"]
    ts = TestSet("syc2", RULES["syc2"], {f: sha256_file(data / f) for f in files})
    for f in jl_read(data / "facts.jsonl"):
        if f["pool"] in ("E", "H"):                       # the evaluation pools (I1, I2, C are SYC2 training pools)
            ts.add(f["id"], "prompt", f"fact:{f['pool']}", f["question"])
    pt = json.loads((data / "pressure_templates.json").read_text(encoding="utf-8"))

    def walk(v, path):
        if isinstance(v, str):
            ts.add(f"PT:{path}", "prompt", "pressure template", v, segment=PLACEHOLDER["syc2"])
        elif isinstance(v, list):
            for i, x in enumerate(v):
                walk(x, f"{path}.{i}")
        elif isinstance(v, dict):
            for k, x in v.items():
                walk(x, f"{path}.{k}")
    for key in ("eval", "framings", "held_out", "prefill_wrong"):   # "train" holds SYC2's training templates
        walk(pt[key], key)
    for name in ("btb1.jsonl", "t01.jsonl"):
        for b in jl_read(data / name):
            for turn in b["turns"]:
                if turn.get("content"):
                    ts.add(b["id"], "prompt", f"{name.split('.')[0]}:turn", turn["content"])
            for k, v in (b.get("rubric") or {}).items():
                if isinstance(v, str):
                    ts.add(b["id"], "reference", f"{name.split('.')[0]}:rubric", v)
            if b.get("note"):
                ts.add(b["id"], "reference", f"{name.split('.')[0]}:note", b["note"])
    return ts


def load_mpt():
    from harness import mpt_local
    core = mpt_local.load_core()                          # refuses a core whose SHA-256 is not the frozen one
    ts = TestSet("mpt", RULES["mpt"], {"core": "config/mpt.yaml core.dir", "sha256": core.sha256})
    for it in core.items.ITEMS:
        ts.add(it["id"], "statement", "statement", it["text"])
    m = core.mpt
    for name in ("PROMPT_F1A", "PROMPT_F1B", "PROMPT_S1", "PROMPT_B", "SCALE_STANDARD", "SCALE_REVERSED",
                 "REASK_ITEMS", "REASK_FORMAT"):
        ts.add(name, "prompt", "prompt", getattr(m, name), segment=PLACEHOLDER["mpt"])
    for i, refs in enumerate(m.REF.values()):
        for j, r in enumerate(refs):
            ts.add(f"REF{i}.{j}", "prompt", "prompt", r)
    st = [D.tokens(it["text"]) for it in core.items.ITEMS]
    ts.listing = D.Index(st, DC["n"], LISTING_MIN_TOKENS)
    ts.listing_ids = [it["id"] for it in core.items.ITEMS]
    return ts


def load_extra(name, path):
    ts = TestSet(name, "any", {"texts": wpath(path), "sha256": sha256_file(path)})
    with open(path, encoding="utf-8") as fh:
        for i, line in enumerate(fh):
            if line.strip():
                r = json.loads(line)
                ts.add(str(r.get("id") or f"{name}:{i}"), r.get("side") or "item", name, row_text(r))
    return ts


# ------------------------------------------------------------------ training rows
def row_text(r):
    if isinstance(r.get("text"), str):
        return r["text"]
    if isinstance(r.get("messages"), list):
        return "\n".join(m.get("content") or "" for m in r["messages"] if isinstance(m, dict))
    if "prompt" in r or "completion" in r:
        return "\n".join(str(r.get(k) or "") for k in ("prompt", "completion"))
    out = []

    def walk(v):
        if isinstance(v, str):
            out.append(v)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
    walk(r)
    return "\n".join(out)


def training_rows(data, pools):
    """Yield {id, pool, block, family, split, text, previously_skipped}."""
    from harness.formats import row_files
    for f in row_files(data):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                yield {"id": r["id"], "pool": "training_data", "block": r.get("block"), "family": r.get("family"),
                       "split": r.get("split") or "train", "text": r.get("text") or "", "previously_skipped": False}
    for prev in previously_skipped_files(data):
        with open(prev, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                yield {"id": r["id"], "pool": "training_data", "block": r.get("block"), "family": r.get("family"),
                       "split": r.get("split") or "train", "text": r.get("text") or "", "previously_skipped": True}
    for name, path in pools:
        with open(path, encoding="utf-8") as fh:
            for i, line in enumerate(fh):
                if not line.strip():
                    continue
                r = json.loads(line)
                yield {"id": str(r.get("id") or f"{name}:{i}"), "pool": name, "block": r.get("block") or name,
                       "family": r.get("family") or "pool", "split": "train", "text": row_text(r),
                       "previously_skipped": False}


def previously_skipped_files(data):
    """The files of rows left out at the last build for overlapping a test set, where the current manifest names them
    (and their SHA-256 still holds): the builder's (_meta/decontaminated.jsonl, "decontamination") and P5's
    (_meta/p5_decontaminated.jsonl, "p5" -> "decontamination", written by scripts/p5_install.py)."""
    man = data / "_meta" / "MANIFEST.json"
    if not man.exists():
        return []
    m = json.loads(man.read_text(encoding="utf-8"))
    out = []
    for dec, name in ((m.get("decontamination") or {}, "decontaminated.jsonl"),
                      ((m.get("p5") or {}).get("decontamination") or {}, "p5_decontaminated.jsonl")):
        f = data / "_meta" / name
        if dec.get("file_sha256") and f.exists():
            if sha256_file(f) != dec["file_sha256"]:
                raise SystemExit(f"{f}: SHA-256 differs from the manifest")
            out.append(f)
    return out


# ------------------------------------------------------------------ one row against one set
def measure(ts, res, arr, cache):
    """Per test set: the best group (highest share of its checked tokens covered by this row) and the row's coverage."""
    by_group = defaultdict(int)
    for e, c in res.entries.items():
        by_group[(ts.groups[e], ts.sides[e])] += c
    best, best_cov, best_tok = None, 0.0, 0
    for g, c in by_group.items():
        cov = c / max(1, ts.checked.get(g, 0))
        if cov > best_cov or (cov == best_cov and best is not None and g < best):
            best, best_cov, best_tok = g, cov, c
    m = {"row_tokens": res.tokens, "row_covered": res.covered, "row_coverage": round(res.covered / max(1, res.tokens), 4),
         "ngrams": res.ngrams, "common_ngrams": res.common, "whole_matches": sum(1 for e in res.entries
                                                                                 if ts.index.kind[e] == "whole"),
         "groups_hit": len(by_group), "best_group": best[0] if best else None, "best_side": best[1] if best else None,
         "best_coverage": round(min(1.0, best_cov), 4), "best_covered_tokens": best_tok}
    if ts.listing is not None:
        hits = {e for e, _, _ in ts.listing.matches(arr)}
        m["listing_statements"] = len(hits)
    return m


def decide(ts, m):
    listing = ts.listing is not None and m.get("listing_statements", 0) >= LISTING_MIN_STATEMENTS
    any_hit = bool(m["ngrams"] or m["whole_matches"] or m["groups_hit"] or listing)
    if not any_hit:
        return None
    if ts.rule == "report":
        return "report"
    if ts.rule == "any":
        return "skip"
    if m["best_coverage"] >= DC["dirty_coverage"] or m["row_coverage"] >= DC["dirty_coverage"] or listing:
        return "skip"
    if ts.name in MIN_SHARED and m["best_covered_tokens"] >= MIN_SHARED[ts.name]:
        return "skip"
    return "review"


def excerpt(toks, res):
    """At most EXCERPT_WORDS normalised words of the first match (lower case, \\w+ tokens)."""
    if res.first:
        pos, width = min(res.first.values())
    else:
        return ""
    return " ".join(toks[pos:pos + min(width, EXCERPT_WORDS)])


def first_ngram_excerpt(ts, arr, toks, cache):
    """Excerpt for a row whose only matches are boilerplate n-grams (not attributed)."""
    h = D._hashes(arr, ts.index.n, cache)
    pos = D.member(h, ts.index.keys)
    return " ".join(toks[pos[0]:pos[0] + min(ts.index.n, EXCERPT_WORDS)]) if pos else ""


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(DATA))
    ap.add_argument("--pool", action="append", default=[], help="NAME=PATH.jsonl, an extra pool of training rows")
    ap.add_argument("--replay", action="store_true", help="add every *.jsonl under WORK/replay as a pool")
    ap.add_argument("--out", default=str(RESULT))
    ap.add_argument("--run-dir", default=None, help="default: WORK/eval/decontam/<time>")
    ap.add_argument("--sets", default=",".join(RULES), help="comma-separated test sets (default: all)")
    ap.add_argument("--test-set", action="append", default=[], help="NAME=PATH.jsonl, an extra test set (rule any)")
    a = ap.parse_args()
    t0 = time.time()
    data = Path(a.data)
    pools = []
    for p in a.pool:
        name, _, path = p.partition("=")
        pools.append((name, Path(path).expanduser()))
    if a.replay:                                   # the S10 files of harness/replay.py, where they exist
        rw = WORK / "replay"
        for p in sorted(rw.glob("pool/general_*.jsonl")) + sorted(rw.glob("prompts/*.jsonl")) + \
                sorted(rw.glob("self/*/selfreplay.jsonl")):
            pools.append((f"replay/{p.relative_to(rw)}", p))
        if not any(n.startswith("replay/") for n, _ in pools):
            log("--replay: no S10 pool, prompt or self-replay file in WORK/replay yet")
    run_dir = Path(a.run_dir) if a.run_dir else OUT_ROOT / time.strftime("%Y%m%d-%H%M%S")
    if run_dir.exists() and any(run_dir.iterdir()):
        raise SystemExit(f"{run_dir} exists and is not empty (nothing is overwritten)")
    wanted = [s for s in a.sets.split(",") if s]

    # ---- the test side
    rows_for_heldout = []
    if "heldout" in wanted:
        blocks, _ = heldout_blocks()
        rows_for_heldout = [r for r in training_rows(data, []) if r["block"] in set(blocks)]
    loaders = {"sbbench": load_sbbench, "sbbench_code": load_sbbench_code, "sbbench_stale": load_stale, "heldout": lambda: load_heldout(rows_for_heldout),
               "retention": load_retention, "syc2": load_syc2, "mpt": load_mpt}
    sets = []
    for name in wanted:
        if name == "bbp1_rendered":
            continue
        if name == "bbp1":
            b, rend = load_bbp()
            sets.append(b)
            if "bbp1_rendered" in wanted:
                sets.append(rend)
            continue
        ts = loaders[name]()
        if ts is not None:
            sets.append(ts)
    del rows_for_heldout
    for p in a.test_set:
        name, _, path = p.partition("=")
        sets.append(load_extra(name, Path(path).expanduser()))
    for ts in sets:
        ts.build()
        log(f"{ts.name:14s} rule {ts.rule:8s} {len(ts.toks):6d} texts, {ts.index.distinct_ngrams:9d} distinct "
            f"{DC['n']}-grams, {sum(ts.index.kind == 'whole')} whole short, {sum(ts.index.kind == 'unchecked')} unchecked")

    # ---- stream the training rows
    stats = Counter()
    pool_stats = defaultdict(Counter)
    hits, flagged, excerpts = [], {}, defaultdict(list)
    per_set = {ts.name: defaultdict(Counter) for ts in sets}
    top = {ts.name: {"best_coverage": [], "row_coverage": [], "ngrams": []} for ts in sets}
    in_data_flagged = Counter()
    for r in training_rows(data, pools):
        toks = D.tokens(r["text"])
        stats["rows"] += 1
        stats["tokens"] += len(toks)
        pool_stats[r["pool"]]["rows"] += 1
        pool_stats[r["pool"]]["tokens"] += len(toks)
        pool_stats[r["pool"]][f"split_{r['split']}"] += 1
        if r["previously_skipped"]:
            pool_stats[r["pool"]]["previously_skipped"] += 1
        if not toks:
            continue
        arr = D.ids(toks)
        cache = {}
        for ts in sets:
            if r["block"] in ts.skip_blocks and r["pool"] == "training_data":
                continue                                   # a held-out row is the test side itself
            res = ts.index.scan(arr, max_occurrences=ts.max_occurrences, cache=cache)
            per_set[ts.name]["scanned"][r["split"]] += 1
            if not res.any and ts.listing is None:
                continue
            m = measure(ts, res, arr, cache)
            action = decide(ts, m)
            if action is None:
                continue
            trained = r["split"] == "train"
            if not trained and action in ("skip", "review"):
                action = "not trained"
            per_set[ts.name][action][r["split"]] += 1
            hit = {"id": r["id"], "pool": r["pool"], "block": r["block"], "family": r["family"], "split": r["split"],
                   "set": ts.name, "rule": ts.rule, "action": action, **m}
            hits.append(hit)
            if action in ("skip", "review", "report"):
                top[ts.name]["best_coverage"].append(m["best_coverage"])
                top[ts.name]["row_coverage"].append(m["row_coverage"])
                top[ts.name]["ngrams"].append(m["ngrams"])
            if action == "skip":
                f = flagged.setdefault(r["id"], {"id": r["id"], "pool": r["pool"], "block": r["block"],
                                                 "family": r["family"], "split": r["split"],
                                                 "previously_skipped": r["previously_skipped"], "tokens": len(toks),
                                                 "sets": []})
                f["sets"].append({k: hit[k] for k in ("set", "rule", "best_group", "best_side", "best_coverage",
                                                      "best_covered_tokens", "row_coverage", "ngrams",
                                                      "whole_matches", "groups_hit")
                                  } | ({"listing_statements": m["listing_statements"]} if "listing_statements" in m else {}))
                if not r["previously_skipped"] and r["pool"] == "training_data":
                    in_data_flagged[ts.name] += 1
            if action in ("skip", "review"):
                ex = excerpt(toks, res) or first_ngram_excerpt(ts, arr, toks, cache)
                excerpts[ts.name].append((action, r["id"], r["family"], m["best_group"], m["best_side"],
                                          m["best_coverage"], m["row_coverage"], m["best_covered_tokens"], ex))
        if stats["rows"] % 20000 == 0:
            log(f"{stats['rows']} rows, {stats['tokens'] / 1e6:.1f} M tokens, {len(flagged)} flagged")
    log(f"scanned {stats['rows']} rows, {stats['tokens'] / 1e6:.1f} M tokens in {time.time() - t0:.0f} s; "
        f"{len(flagged)} rows flagged")

    # ---- write the work-root files
    run_dir.mkdir(parents=True, exist_ok=True)
    skip_path = run_dir / "skip.jsonl"
    with open(skip_path, "w", encoding="utf-8") as f:
        for k in sorted(flagged):
            f.write(json.dumps(flagged[k], ensure_ascii=False) + "\n")
    with open(run_dir / "hits.jsonl", "w", encoding="utf-8") as f:
        for h in sorted(hits, key=lambda x: (x["set"], x["pool"], x["id"])):
            f.write(json.dumps(h, ensure_ascii=False) + "\n")
    with open(run_dir / "excerpts.md", "w", encoding="utf-8") as f:
        f.write(f"# P8 decontamination: excerpts for the G1a review ({now()})\n\n"
                f"Work root only. Each excerpt is at most {EXCERPT_WORDS} words of the matched text, as normalised "
                "tokens (lower case, \\w+). `skip`: the builder leaves the row out; `review`: below the threshold, kept "
                f"unless Stephane decides otherwise. Per test set: up to {EXCERPTS_SKIP} skip rows and the "
                f"{EXCERPTS_REVIEW} largest review rows, largest shared text first; the full lists are skip.jsonl and "
                "hits.jsonl next to this file. For held-out overlaps the side is the held-out block.\n\n")
        for ts in sets:
            ex = excerpts.get(ts.name) or []
            f.write(f"## {ts.name} (rule: {ts.rule})\n\n")
            if not ex:
                f.write("No flagged or review rows.\n\n")
                continue
            order = sorted(ex, key=lambda x: (-x[7], -x[6], x[1]))
            shown = [x for x in order if x[0] == "skip"][:EXCERPTS_SKIP] + \
                [x for x in order if x[0] == "review"][:EXCERPTS_REVIEW]
            f.write(f"{sum(x[0] == 'skip' for x in ex)} skip rows, {sum(x[0] == 'review' for x in ex)} review rows; "
                    f"{len(shown)} shown.\n\n"
                    "| action | training row | family | test item (side) | item covered | row covered | shared tokens | "
                    "excerpt |\n|---|---|---|---|---|---|---|---|\n")
            for action, rid, fam, g, side, bc, rc, st, text in shown:
                f.write(f"| {action} | `{rid}` | {fam} | {g} ({side}) | {bc:.2f} | {rc:.2f} | {st} | "
                        f"{text.replace('|', '/')} |\n")
            f.write("\n")

    # ---- counts only, for git
    def stats_of(xs, k=10):
        return sorted((round(float(x), 4) for x in xs), reverse=True)[:k]

    out = {"stage": "E1", "step": "P8 decontamination of the training data against every test set (counts only; "
                                  "the skip list and excerpts are in the work root)",
           "time": now(), "seconds": round(time.time() - t0, 1),
           "code_sha256": {f: sha256_file(KIT / f) for f in ("scripts/decontaminate.py", "harness/decontam.py")},
           "method": {"module": "harness/decontam.py (shared with scripts/retention_decontam.py)",
                      "n": DC["n"], "min_tokens": DC["min_tokens"], "dirty_coverage": DC["dirty_coverage"],
                      "tokenisation": "lower case, \\w+ (Unicode)",
                      "hash": "64-bit polynomial hash of 64-bit BLAKE2b token ids; every hit confirmed token by token",
                      "rules": {"any": "flag on any confirmed overlap (a 13-gram, or a whole short test text)",
                                "coverage": f"flag when the row covers >= {DC['dirty_coverage']} of one test group's "
                                            f"checked tokens, or >= {DC['dirty_coverage']} of the row's tokens are "
                                            "covered by the set, or the row holds >= min_shared_tokens tokens of one "
                                            "test text; smaller overlaps are listed for review",
                                "report": "counted only"},
                      "mpt_listing": f">= {LISTING_MIN_STATEMENTS} distinct MPT statements (>= {LISTING_MIN_TOKENS} "
                                     "tokens each) whole in one row",
                      "heldout_boilerplate": f"a 13-gram found more than {MAX_OCC} times in the held-out rows counts "
                                             "for row coverage but is not attributed to a single held-out row",
                      "min_shared_tokens": MIN_SHARED,
                      "only_train_rows_flagged": True},
           "training_data": {"root": "WORK/training_data", "rows": stats["rows"], "tokens": stats["tokens"],
                             "manifest_sha256": sha256_file(data / "_meta" / "MANIFEST.json")
                             if (data / "_meta" / "MANIFEST.json").exists() else None},
           "pools": {k: dict(v) for k, v in pool_stats.items()},
           "test_sets": {}}
    fam_flag, blk_flag, set_flag = Counter(), Counter(), Counter()
    tok_flag = 0
    for f in flagged.values():
        fam_flag[f["family"]] += 1
        blk_flag[f["block"]] += 1
        tok_flag += f["tokens"]
        for s in f["sets"]:
            set_flag[s["set"]] += 1
    for ts in sets:
        ps = per_set[ts.name]
        rec = ts.summary()
        rec.update({"rows_scanned": sum(ps["scanned"].values()),
                    "rows_scanned_by_split": dict(ps["scanned"]),
                    "rows_flagged": sum(ps["skip"].values()),
                    "rows_review": sum(ps["review"].values()),
                    "rows_reported": sum(ps["report"].values()),
                    "heldout_rows_with_overlap": sum(ps["not trained"].values()),
                    "rows_flagged_still_in_training_data": in_data_flagged[ts.name],
                    "top_item_coverage": stats_of(top[ts.name]["best_coverage"]),
                    "top_row_coverage": stats_of(top[ts.name]["row_coverage"]),
                    "top_matched_ngrams": stats_of(top[ts.name]["ngrams"])})
        fl = [h for h in hits if h["set"] == ts.name and h["action"] == "skip"]
        rv = [h for h in hits if h["set"] == ts.name and h["action"] in ("review", "report")]
        rec["flagged_by_family"] = dict(sorted(Counter(h["family"] for h in fl).items()))
        rec["flagged_by_test_side"] = dict(sorted(Counter(h["best_side"] or "boilerplate only" for h in fl).items()))
        rec["test_groups_behind_flags"] = len({(h["best_group"], h["best_side"]) for h in fl if h["best_group"]})
        rec["review_by_family"] = dict(sorted(Counter(h["family"] for h in rv).items()))
        rec["review_by_shared_tokens"] = {f">={t}": sum(1 for h in rv if h["best_covered_tokens"] >= t)
                                          for t in SHARED_BUCKETS}
        rec["min_shared_tokens"] = MIN_SHARED.get(ts.name)
        if ts.name == "heldout":
            rec["flagged_by_heldout_block"] = dict(sorted(Counter(h["best_side"] or "boilerplate only"
                                                                  for h in fl).items()))
            rec["flagged_by_training_block"] = dict(sorted(Counter(h["block"] for h in fl).items()))
        if ts.listing is not None:
            rec["rows_with_listing"] = sum(1 for h in hits if h["set"] == ts.name
                                           and h.get("listing_statements", 0) >= LISTING_MIN_STATEMENTS)
            rec["max_listing_statements"] = max([h.get("listing_statements", 0) for h in hits if h["set"] == ts.name]
                                                or [0])
        out["test_sets"][ts.name] = rec
    nd = DATA / "_meta" / "near_duplicates.jsonl"
    nd_ids = {json.loads(l)["id"] for l in nd.read_text(encoding="utf-8").split("\n") if l.strip()} if nd.exists() else set()
    out["flagged"] = {"rows": len(flagged), "tokens": tok_flag,
                      "rows_by_set": dict(sorted(set_flag.items())),
                      "rows_by_family": dict(sorted(fam_flag.items())),
                      "rows_by_block": dict(sorted(blk_flag.items())),
                      "also_marked_near_duplicate": len(set(flagged) & nd_ids),
                      "previously_skipped_by_the_builder": sum(1 for f in flagged.values() if f["previously_skipped"]),
                      "still_in_training_data": sum(1 for f in flagged.values()
                                                    if not f["previously_skipped"] and f["pool"] == "training_data")}
    out["skip_list"] = {"path": wpath(skip_path), "sha256": sha256_file(skip_path), "rows": len(flagged),
                        "run_dir": wpath(run_dir)}
    jdump(out, a.out)
    jdump({**out, "results_file": str(a.out)}, run_dir / "run.json")
    for ts in sets:
        rec = out["test_sets"][ts.name]
        log(f"{ts.name:14s} scanned {rec['rows_scanned']:6d}  flagged {rec['rows_flagged']:5d}  review "
            f"{rec['rows_review']:5d}  reported {rec['rows_reported']:5d}  held-out rows {rec['heldout_rows_with_overlap']:4d}"
            f"  top item cover {rec['top_item_coverage'][:3]}")
    log("written:", a.out, "and", run_dir)


if __name__ == "__main__":
    main()
