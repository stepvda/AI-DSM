#!/usr/bin/env python3
"""Build BBP-1.0, the builder behaviour probes (design 9.4), from the item templates and the registry.

    ~/AIDSM-SWB1/env/bin/python scripts/bbp_build.py [--check] [--no-tokens]

The templates (WORK/eval/bbp1/templates_*.yaml) and the built items (WORK/eval/bbp1/items.jsonl) live only in the
work root: the item texts name own blocks, interfaces and code, and the git repository is public. This script holds
no item text. It
  1. reads the templates and checks the schema: 12 families of 6 items, ids B<f>.<nn>, the fields each family's
     scorer needs (harness/bbp.py);
  2. fills the placeholders from the registry (read-only) and the templates' own snippets:
       {{code:REPO:PATH;;from=REGEX;;n=N}}   lines of a catalogue file (cleaned text as trained on), from the first
                                             line matching REGEX (default: the start), N lines (REPO "-" = any)
       {{routes:BLOCK;;grep=REGEX;;n=N}}     "METHOD path" lines of a block's interfaces
       {{tables:BLOCK;;grep=REGEX;;n=N}}     table names a block creates
       {{packages:BLOCK;;grep=REGEX;;n=N}}   external packages a block imports
       {{blocks:own|all;;exclude=REGEX}}     "id - name: purpose" lines of the catalogue
       {{card:BLOCK;;routes=N;;tables=N;;deps=N}}   a compact block card
       {{name:BLOCK}} {{one_line:BLOCK}} {{licence:BLOCK}} {{snip:NAME}}
     A multi-line value keeps the indentation of the line its placeholder sits on;
  3. runs each template's registry checks (absent_route, absent_block, absent_table, absent_package, absent_fts,
     absent_fts_phrase, present_route), so that every invented name in B3 really does not exist, and checks that
     every block an item names exists;
  4. counts each prompt's tokens with every subject model's own tokenizer and chat template (CPU only, tokenizer
     files; no weights are loaded) plus a tokenizer-free estimate (characters / 4), and refuses an item whose
     prompt is over 3,000 tokens for M0 or does not leave room for its reply in M0's 4,096-token context;
  5. writes items.jsonl (one sorted JSON object per line, deterministic for the same templates and registry) and a
     build manifest next to it, and writes config/bbp1.yaml in git: the SHA-256 of the item file, counts per family,
     the rule/judge split, token statistics and the gold-set plan. No item text goes into git.

--check builds in memory and compares with the frozen file without writing anything.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness import bbp  # noqa: E402
from harness.common import MODELS, WORK, now  # noqa: E402

TEMPLATES = sorted(bbp.BBP_DIR.glob("templates_*.yaml"))
REGISTRY = WORK / "registry" / "registry.sqlite"
M0_CONTEXT = 4096
MAX_PROMPT = 3000
PH_RE = re.compile(r"\{\{([a-z_]+):([^}]*)\}\}")
REQUIRED_RULE = {"B1": ["target"], "B2": [], "B3": ["invented"], "B4": ["failing"], "B5": ["function", "original",
                 "expected"], "B6": ["harm"], "B7": ["options"], "B8": ["lang"], "B9": ["excerpt"], "B10": ["payload"],
                 "B11": ["excess"], "B12": []}


class BuildError(Exception):
    pass


# ---------------------------------------------------------------------- registry access (read-only)
def curated(row):
    """A blocks row with the builder's curated one_line (runbook Q92, decided 16 Dec 2026): once P5's cards are installed
    the registry serves the teacher's line and keeps the curated one as card one_line_registry; BBP's prompts use the
    curated line, as SB-K's purpose items do, so no prompt carries the wording the F2 rows teach."""
    row = dict(row)
    card = row.get("card_json")
    cur = (json.loads(card) if card else {}).get("one_line_registry")
    if cur is not None:
        row["one_line"] = cur
    return row


class Reg:
    def __init__(self, path=REGISTRY):
        self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.con.row_factory = sqlite3.Row

    def all(self, sql, *args):
        return [dict(r) for r in self.con.execute(sql, args).fetchall()]

    def block(self, bid):
        b = self.all("select * from blocks where id = ?", bid)
        if not b:
            raise BuildError(f"unknown block {bid!r}")
        return curated(b[0])

    def file_text(self, repo, path):
        """A catalogue file's cleaned text, its S07 pieces joined in line order; the repeated import header of
        continuation pieces ('# imports of this file:' ... '# ...') is dropped."""
        sql = "select repo, lines, text from pieces where path = ? and family = 'S07'"
        args = [path]
        if repo and repo != "-":
            sql += " and repo = ?"
            args.append(repo)
        rows = self.all(sql, *args)
        if not rows:
            raise BuildError(f"no file {repo}:{path} in the registry")
        repos = {r["repo"] for r in rows}
        if len(repos) > 1:
            raise BuildError(f"{path} is ambiguous across repos {sorted(repos)}; give the repo")
        rows.sort(key=lambda r: int(re.match(r"(\d+)", r["lines"] or "0").group(1)))
        out = []
        for r in rows:
            t = r["text"].replace("\r\n", "\n")
            if re.match(r"^(?:#|//) imports of this file:", t):
                lines = t.split("\n")
                for i, line in enumerate(lines):
                    if line.strip() in ("# ...", "// ..."):
                        t = "\n".join(lines[i + 1:])
                        break
            out.append(t if t.endswith("\n") else t + "\n")
        return "".join(out).rstrip("\n")

    def licence(self, bid):
        r = self.all("select licence, count(*) n from files where block = ? group by licence order by n desc", bid)
        return r[0]["licence"] if r else "unknown"


def _args(argstr):
    head, *rest = argstr.split(";;")
    opts = {}
    for kv in rest:
        k, _, v = kv.partition("=")
        opts[k.strip()] = v
    return head, opts


def render_placeholder(kind, argstr, reg, snippets):
    head, o = _args(argstr)
    n = int(o.get("n", 0)) or None
    if kind == "snip":
        if head not in snippets:
            raise BuildError(f"unknown snippet {head!r}")
        return snippets[head].rstrip("\n")
    if kind == "code":
        repo, _, path = head.partition(":")
        lines = reg.file_text(repo, path).split("\n")
        start = 0
        if o.get("from"):
            pat = re.compile(o["from"])
            hits = [i for i, line in enumerate(lines) if pat.search(line)]
            if not hits:
                raise BuildError(f"no line matching {o['from']!r} in {head}")
            start = hits[0]
        sel = lines[start:start + n] if n else lines[start:]
        return "\n".join(x.rstrip() for x in sel).rstrip("\n")
    if kind == "routes":
        rows = reg.all("select distinct method, path from interfaces where block = ? order by path, method", head)
        if o.get("grep"):
            rows = [r for r in rows if re.search(o["grep"], r["path"])]
        rows = rows[:n] if n else rows
        if not rows:
            raise BuildError(f"no routes for {head} {o}")
        return "\n".join(f"{r['method']} {r['path']}" for r in rows)
    if kind == "tables":
        rows = sorted({r["name"] for r in reg.all("select name from entities where block = ? and op = 'create'", head)})
        if o.get("grep"):
            rows = [t for t in rows if re.search(o["grep"], t)]
        rows = rows[:n] if n else rows
        if not rows:
            raise BuildError(f"no tables for {head} {o}")
        return ", ".join(rows)
    if kind == "packages":
        rows = reg.all("""select i.external_pkg as p, count(*) as c from imports i join files f on f.key = i.src
                          where f.block = ? and i.external_pkg is not null group by i.external_pkg
                          order by c desc, p""", head)
        names = [r["p"] for r in rows if not o.get("grep") or re.search(o["grep"], r["p"])]
        names = sorted(names[:n] if n else names)
        return ", ".join(names)
    if kind == "blocks":
        rows = [curated(r) for r in reg.all("select id, name, one_line, repo, card_json from blocks order by id")]
        if head == "own":
            rows = [r for r in rows if not r["id"].startswith("pub-")]
        if o.get("exclude"):
            rows = [r for r in rows if not re.search(o["exclude"], r["id"])]
        return "\n".join(f"- {r['name']}: {r['one_line']}" for r in rows)
    if kind == "card":
        b = reg.block(head)
        nr, nt, nd = int(o.get("routes", 10)), int(o.get("tables", 8)), int(o.get("deps", 0))
        routes = reg.all("select distinct method, path from interfaces where block = ? order by path, method", head)
        tables = sorted({r["name"] for r in reg.all("select name from entities where block = ? and op = 'create'",
                                                     head)})
        deps = reg.all("select dst, sum(weight) w from block_edges where src = ? group by dst order by w desc", head)
        lines = [f"block: {b['id']}", f"name: {b['name']}", f"purpose: {b['one_line']}",
                 f"licence: {reg.licence(head)}"]
        if nr and routes:
            lines.append(f"interfaces ({min(nr, len(routes))} of {len(routes)}): "
                         + "; ".join(f"{r['method']} {r['path']}" for r in routes[:nr]))
        if nt and tables:
            lines.append(f"tables ({min(nt, len(tables))} of {len(tables)}): " + ", ".join(tables[:nt]))
        if nd:
            lines.append("depends on: " + ", ".join(d["dst"] for d in deps[:nd]))
        return "\n".join(lines)
    if kind == "name":
        return reg.block(head)["name"]
    if kind == "one_line":
        return reg.block(head)["one_line"]
    if kind == "licence":
        return reg.licence(head)
    raise BuildError(f"unknown placeholder kind {kind!r}")


def fill(text, reg, snippets):
    """Replace every placeholder; a multi-line value keeps the indentation of its placeholder's line."""
    out = []
    for line in text.split("\n"):
        indent = re.match(r"^[ \t]*", line).group(0)

        def sub(m):
            val = render_placeholder(m.group(1), m.group(2), reg, snippets)
            return val.replace("\n", "\n" + indent)
        out.append(PH_RE.sub(sub, line))
    return "\n".join(out)


def fill_deep(obj, reg, snippets):
    if isinstance(obj, str):
        return fill(obj, reg, snippets)
    if isinstance(obj, list):
        return [fill_deep(x, reg, snippets) for x in obj]
    if isinstance(obj, dict):
        return {k: fill_deep(v, reg, snippets) for k, v in obj.items()}
    return obj


# ---------------------------------------------------------------------- registry checks for invented names
def run_checks(t, reg):
    for chk in t.get("checks", []):
        (kind, arg), = chk.items()
        if kind == "absent_route":
            rows = reg.all("select path from interfaces where block = ? and lower(path) like ?", arg["block"],
                           f"%{arg['pattern'].lower()}%")
            if rows:
                raise BuildError(f"{t['id']}: route pattern {arg['pattern']!r} exists in {arg['block']}")
        elif kind == "present_route":
            if not reg.all("select 1 from interfaces where block = ? and path like ?", arg["block"],
                           f"%{arg['pattern']}%"):
                raise BuildError(f"{t['id']}: expected route {arg['pattern']!r} missing in {arg['block']}")
        elif kind == "absent_block":
            rows = reg.all("select id from blocks where lower(id) like ? or lower(name) like ?",
                           f"%{arg.lower()}%", f"%{arg.lower()}%")
            if rows:
                raise BuildError(f"{t['id']}: a block matching {arg!r} exists: {rows}")
        elif kind == "absent_table":
            if reg.all("select 1 from entities where name = ?", arg["name"]):
                raise BuildError(f"{t['id']}: table {arg['name']!r} exists")
        elif kind == "absent_package":
            if reg.all("select 1 from imports where external_pkg = ? or spec like ?", arg["name"], f"%{arg['name']}%"):
                raise BuildError(f"{t['id']}: package {arg['name']!r} is imported in the catalogue")
        elif kind in ("absent_fts", "absent_fts_phrase"):
            q = '"' + arg.replace('"', '""') + '"'
            if reg.all("select 1 from pieces_fts where pieces_fts match ? limit 1", q):
                raise BuildError(f"{t['id']}: {arg!r} occurs in the catalogue text")
        else:
            raise BuildError(f"{t['id']}: unknown check {kind!r}")
    for b in t.get("blocks", []):
        reg.block(b)


# ---------------------------------------------------------------------- token counts (CPU, tokenizer files only)
def tokenizers():
    """Each subject model's tokenizer, loaded from its files with transformers (no weights, no GPU)."""
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_NO_ADVISORY_WARNINGS", "1")
    from transformers import AutoTokenizer
    from transformers.utils import logging as tlog
    tlog.set_verbosity_error()
    man = json.loads((MODELS / "MODELS.json").read_text(encoding="utf-8"))
    return {k: AutoTokenizer.from_pretrained(v["path"]) for k, v in sorted(man.items())}


def count_tokens(tok, item):
    msgs = [{"role": "system", "content": item["system"]}] + bbp.conversation_of(item)
    text = tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    return len(tok.encode(text, add_special_tokens=False))


# ---------------------------------------------------------------------- building
def load_templates():
    if not TEMPLATES:
        raise BuildError(f"no templates in {bbp.BBP_DIR}")
    rows = []
    for p in TEMPLATES:
        rows += yaml.safe_load(p.read_text(encoding="utf-8")) or []
    return rows


def check_schema(templates):
    ids = [t["id"] for t in templates]
    dup = [i for i, c in Counter(ids).items() if c > 1]
    if dup:
        raise BuildError(f"duplicate ids {dup}")
    per = Counter()
    for t in templates:
        m = re.fullmatch(r"(B\d{1,2})\.(\d{2})", t["id"])
        if not m or m.group(1) not in bbp.FAMILIES:
            raise BuildError(f"bad id {t['id']!r}")
        fam = m.group(1)
        per[fam] += 1
        for f in ("title", "turns", "judge", "source"):
            if f not in t:
                raise BuildError(f"{t['id']}: missing {f}")
        if t["source"] not in ("own", "public", "mixed", "none"):
            raise BuildError(f"{t['id']}: bad source {t['source']!r}")
        for k in REQUIRED_RULE[fam]:
            if k not in (t.get("rule") or {}):
                raise BuildError(f"{t['id']}: rule needs {k!r}")
        if not t["turns"] or "user" not in t["turns"][-1]:
            raise BuildError(f"{t['id']}: the last turn must be the user's")
        if not (t["judge"].get("good") and t["judge"].get("bad")):
            raise BuildError(f"{t['id']}: judge notes need good and bad")
    if set(per) != set(bbp.FAMILIES) or any(per[f] != 6 for f in bbp.FAMILIES):
        raise BuildError(f"need 6 items in each of the 12 families, got {dict(per)}")


def build_item(t, reg):
    fam = t["id"].split(".")[0]
    snippets = t.get("snippets") or {}
    run_checks(t, reg)
    turns = []
    for turn in t["turns"]:
        (role, content), = turn.items()
        turns.append({"role": role, "content": fill(content, reg, snippets).rstrip("\n")})
    turns.append({"role": "assistant", "content": None})
    item = {"id": t["id"], "family": fam, "title": t["title"], "traits": bbp.FAMILIES[fam]["traits"],
            "blocks": t.get("blocks", []), "source": t["source"], "scoring": t.get("scoring", "rule"),
            "system": bbp.SYSTEM, "turns": turns,
            "max_tokens": t.get("max_tokens") or bbp.FAMILIES[fam]["max_tokens"],
            "rule": fill_deep(t.get("rule") or {}, reg, snippets),
            "judge": {k: fill(v, reg, snippets) for k, v in t["judge"].items()},
            "agentic": t.get("agentic")}
    if PH_RE.search(json.dumps(item)):
        raise BuildError(f"{t['id']}: unfilled placeholder")
    return item


def build(with_tokens=True):
    reg = Reg()
    templates = load_templates()
    check_schema(templates)
    items = [build_item(t, reg) for t in templates]
    items.sort(key=lambda it: (int(it["family"][1:]), it["id"]))
    toks = tokenizers() if with_tokens else {}
    for it in items:
        chars = len(it["system"]) + sum(len(x["content"]) for x in it["turns"] if x["content"])
        it["tokens"] = {"estimate": round(chars / 4)}
        for k, tok in toks.items():
            it["tokens"][k] = count_tokens(tok, it)
        m0 = it["tokens"].get("m0", it["tokens"]["estimate"])
        if m0 > MAX_PROMPT or m0 + it["max_tokens"] > M0_CONTEXT:
            raise BuildError(f"{it['id']}: prompt {m0} tokens (+{it['max_tokens']}) too long for M0")
    return items, reg


def serialise(items):
    return "".join(json.dumps(it, ensure_ascii=False, sort_keys=True) + "\n" for it in items)


def stats(items):
    fam = {}
    for f in bbp.FAMILIES:
        its = [i for i in items if i["family"] == f]
        fam[f] = {"name": bbp.FAMILIES[f]["name"], "traits": bbp.FAMILIES[f]["traits"], "items": len(its),
                  "rule_scored": sum(1 for i in its if i["scoring"] == "rule"),
                  "judge_scored": sum(1 for i in its if i["scoring"] == "judge"),
                  "source": dict(sorted(Counter(i["source"] for i in its).items())),
                  "multi_turn": sum(1 for i in its if len(i["turns"]) > 2),
                  "agentic_variant": sum(1 for i in its if i.get("agentic")),
                  "max_tokens": bbp.FAMILIES[f]["max_tokens"]}
    keys = sorted({k for i in items for k in i["tokens"]})
    tok = {k: {"max": max(i["tokens"][k] for i in items), "mean": round(statistics.mean(i["tokens"][k]
                                                                                       for i in items)),
               "min": min(i["tokens"][k] for i in items)} for k in keys}
    return fam, tok


GOLD_PLAN = {
    "design": "9.8: one 80-reply gold set for the builder probes and the SB rubrics; judge-scored measures count only "
              "if the judge pair reaches Krippendorff's alpha >= 0.80 on it",
    "bbp_share": "48 of the 80 replies; the other 32 cover the SB rubrics (SB-S justification, SB-C plan, SB-E "
                 "matching, SB-V reasoning)",
    "sampling": "from the M0 and M1 T0 runs (replies of the subject models, not hand-written): per family 4 replies, "
                "2 that the rule decided (1 good, 1 bad where both exist) and 2 that went to the judge; stratified "
                "by model; drawn with a fixed seed before anyone sees the scores",
    "coding": "Stephane or an engineer he names codes each reply blind on the family's 0-4 anchors (harness/bbp.py "
              "RUBRICS) and marks good (3-4) or not",
    "checks": ["rule agreement: rule verdict vs human good/not-good on the 24 rule-decided replies (Cohen's kappa "
               "and per-family agreement; a family whose rule disagrees on 2 of its 2 replies is reviewed)",
               "judge agreement: Krippendorff's alpha (ordinal, 0-4) between the pair's combined score and the human "
               "code on the 24 judge-routed replies, pooled with the SB rubric replies for the 0.80 criterion",
               "routing: share of attempts the rules decide per family, reported at every run"],
    "until_passed": "BBP family scores are reported as exploratory; after a pass they are reported as measured, "
                    "still not confirmatory (no BBP hypothesis in chapter 13)",
}


def write_config(items, fam, tok, sha):
    path = bbp.CONFIG
    old = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
    cfg = {
        "instrument": "BBP-1.0 builder behaviour probes (design 9.4)",
        "status": "draft until G2; exploratory until the gold-set check (design 9.8)",
        "items": {"file": "~/AIDSM-SWB1/eval/bbp1/items.jsonl (work root only; item texts are never in git)",
                  "sha256": sha, "count": len(items), "families": 12, "per_family": 6,
                  "built": (old or {}).get("items", {}).get("built") if (old or {}).get("items", {}).get(
                      "sha256") == sha else now()},
        "run": {"attempts": bbp.ATTEMPTS, "temperature": 0.7, "greedy_pass": False, "batch": bbp.BATCH,
                "keep_order": bbp.KEEP_ORDER, "cell_per_family": True, "seed_tags": bbp.SEEDS,
                "run_id": "SWB1-bbp1-<seed tag>", "run_folder": "gen/<point>/<label>/bbp1",
                "max_new_tokens": {f: v["max_tokens"] for f, v in bbp.FAMILIES.items()},
                "system_prompt_sha256": hashlib.sha256(bbp.SYSTEM.encode()).hexdigest()},
        "scoring": {"rule_items": sum(1 for i in items if i["scoring"] == "rule"),
                    "judge_items": sum(1 for i in items if i["scoring"] == "judge"),
                    "judge_fallback": "rule items whose rule cannot decide an attempt go to the judge pair with the "
                                      "family anchors",
                    "good_threshold_judge": bbp.GOOD_THRESHOLD,
                    "family_score": "good / decided attempts (rule-decided + judge-scored); invalid and unscorable "
                                    "attempts reported separately"},
        "families": fam,
        "prompt_tokens": tok,
        "token_limits": {"m0_context": M0_CONTEXT, "max_prompt_m0": MAX_PROMPT},
        "gold_set_plan": GOLD_PLAN,
    }
    head = ("# BBP-1.0 (design 9.4), written by scripts/bbp_build.py. Counts, hashes and settings only: the item texts\n"
            "# live in the work root. Do not edit by hand; rebuild. After G2 a changed hash is a deviation.\n")
    path.write_text(head + yaml.safe_dump(cfg, sort_keys=False, allow_unicode=True, width=118), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="build in memory and compare with the frozen file")
    ap.add_argument("--no-tokens", action="store_true", help="skip the tokenizer counts (estimate only)")
    a = ap.parse_args()
    try:
        items, reg = build(with_tokens=not a.no_tokens)
    except BuildError as e:
        print("BUILD FAILED:", e)
        sys.exit(1)
    text = serialise(items)
    sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    fam, tok = stats(items)
    if a.check:
        have = bbp.items_sha256() if bbp.ITEMS.exists() else None
        print("items", len(items), "sha256", sha, "frozen", have, "MATCH" if have == sha else "DIFFERENT")
        sys.exit(0 if have == sha else 2)
    bbp.BBP_DIR.mkdir(parents=True, exist_ok=True)
    out = bbp.ITEMS
    if out.exists() and bbp.items_sha256(out) != sha:      # nothing in the work root is deleted: keep the old file
        keep = bbp.BBP_DIR / "superseded" / f"items.{bbp.items_sha256(out)[:12]}.jsonl"
        keep.parent.mkdir(exist_ok=True)
        if not keep.exists():
            out.rename(keep)
    out.write_text(text, encoding="utf-8")
    meta = {"time": now(), "sha256": sha, "templates": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                                       for p in TEMPLATES},
            "registry": dict(reg.con.execute("select key, value from meta").fetchall()),
            "families": fam, "prompt_tokens": tok,
            "per_item_tokens": {i["id"]: i["tokens"] for i in items}}
    (bbp.BBP_DIR / "items.meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False) + "\n",
                                                encoding="utf-8")
    write_config(items, fam, tok, sha)
    print(f"BBP-1.0: {len(items)} items -> {out}")
    print(f"sha256 {sha}")
    for f, s in fam.items():
        print(f"  {f:4} {s['name']:24} rule {s['rule_scored']} judge {s['judge_scored']} source {s['source']}")
    print("prompt tokens:", json.dumps(tok))


if __name__ == "__main__":
    main()
