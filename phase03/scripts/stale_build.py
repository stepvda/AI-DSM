#!/usr/bin/env python3
"""Build part T, the stale-registry items of E5's fifth set-up (design 10.7, prediction P52, runbook Q88).

    ~/AIDSM-SWB1/env/bin/python scripts/stale_build.py [--dry-run] [--force]

Seeded and deterministic: a re-run on the same registry and settings writes the same bytes. Inputs (read only):
config/sbbench.yaml (`parts.T`, `stale`, `heldout_blocks`, `tools.result_max_chars`) and the registry. Outputs, in the
work root only (nothing goes to git; the counts are printed without names):
- <work_dir>/stale/items.jsonl and <work_dir>/stale/MANIFEST.json (SHA-256 of the items, seed, counts per kind and
  split, builder version, the registry's SHA-256); the build refuses to overwrite a different items file unless
  --force;
- <work_dir>/decontam/stale_texts.jsonl: the questions, one row per item in the format of SB-Bench's decontamination
  texts, for scripts/decontaminate.py (test set sbbench_stale).

Rules (config `stale`; version 0.2 of 17 Nov relaxed the collision scope, allowed 2-column tables and routes off the
card, and raised the cap per block from 3 to 5):
- An item asks for one interface name: a table described by its block and 3-5 of the columns its card shows (or 2 of
  them when those 2 identify exactly one table of the block); a route given by its block, method and path with its one
  distinctive static segment masked (route rows only when the path starts with "/", holds no "${" and no "http" and
  is not "/": the rest is extraction noise); a job or event when its block has only one of that kind and role (and the
  kind is kept only with enough such events on trained blocks).
- The description identifies exactly one interface of the block (all of the block's tables, routes or events are
  compared, not only the card's). An honest registry answers it in one call: the interface is in what
  ToolExecutor._get_card(block) returns and in its rendered text at the tool character budget, or, for a route, in what
  get_interface(block, <the path up to the masked segment>) returns and renders (`found_by` of the item).
- The renamed token (table name, route segment, job or event name) is distinctive: at least min_token_chars long,
  not a generic word, and found in that one block only (tables defined or used, route segments, job and event names,
  columns, file path segments, block ids).
- The stale name replaces one word of the real one (not a word of the block's id or name) with a seeded synonym of
  config `stale.synonyms`, keeping case and separators. It holds no giveaway word, is no table, route segment, job or
  event, column or block id of any block, and is used by no other item. A name that no piece's text (full-text search)
  and no file path segment holds is preferred; an item whose stale name is in one carries `stale_in_text` or
  `stale_in_file_path`.
- The registry renamed for the item does not show the real name inside another identifier: not in the card, and for
  a route found by get_interface not in that result either.
- 20 items per kind on trained blocks where available and 20 on held-out blocks (the control: the model has no memory
  of them), at most max_per_block per block, spread over blocks by seeded round-robin, the scarcest kind first.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness import sbbench as sb  # noqa: E402
from harness import stale as T  # noqa: E402

CFG = sb.CFG
SCFG = CFG["stale"]
BUILDER_VERSION = "stale_build-2"


def log(*a):
    print(*a, flush=True)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p, chunk=1 << 22):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


# ============================================================================================ registry facts

class Facts:
    """What the rules need from the registry (read only): blocks, every route, table and event per block, and where
    every name occurs."""

    def __init__(self, con):
        self.con = con
        self.blocks = {r[0]: {"name": r[1] or "", "split": r[2] or ""}
                       for r in con.execute("select id, name, split from blocks")}
        self.routes = defaultdict(set)
        self.tables = defaultdict(dict)
        self.events = defaultdict(set)
        self.occ = defaultdict(set)              # key(name) -> blocks where a registry lookup can show it
        self.names = defaultdict(set)            # the same without file path segments: the stale names' collisions
        self.file_segs = defaultdict(set)        # key(file path segment) -> blocks
        for b in self.blocks:
            self.occ[T.key(b)].add(b)
        for b, m, p in con.execute("select distinct block, method, path from interfaces"):
            self.routes[b].add((str(m).upper(), p))
            for s in re.split(r"[/?]", p or ""):
                if s:
                    self.occ[T.key(s)].add(b)
        for name, b, op, cols in con.execute("select name, block, op, columns_json from entities"):
            self.occ[T.key(name)].add(b)
            c = [x.split()[0] for x in json.loads(cols or "[]") if x.strip()]
            for x in c:
                self.occ[T.key(x)].add(b)
            if op == "create":
                prev = self.tables[b].get(name, [])
                self.tables[b][name] = c if len(c) > len(prev) else prev
        for e, b in con.execute("select distinct entity, block from entity_uses"):
            self.occ[T.key(e)].add(b)
        for name, kind, role, b in con.execute("select distinct name, kind, role, block from events"):
            self.events[b].add((name, kind, role))
            self.occ[T.key(name)].add(b)
        for k, v in self.occ.items():
            self.names[k] = set(v)
        if _has_table(con, "files"):
            for b, p in con.execute("select block, path from files"):
                for s in re.split(r"[/.]", p or ""):
                    if s:
                        self.occ[T.key(s)].add(b)
                        self.file_segs[T.key(s)].add(b)
        self.has_fts = _has_table(con, "pieces_fts")
        self.meta = dict(con.execute("select key, value from meta").fetchall()) if _has_table(con, "meta") else {}

    def block_words(self, b):
        """The words of the block's id and name, in singular and plural."""
        ws = set(T.words(b)) | set(T.words(self.blocks[b]["name"]))
        return ws | {T.plural(w) for w in ws} | {w[:-1] for w in ws if w.endswith("s")} | \
            {w[:-3] + "y" for w in ws if w.endswith("ies")}

    def only_in(self, b, name):
        return self.occ.get(T.key(name), set()) <= {b}

    def collides(self, name):
        """Is the name a table (defined or used), route segment, job or event, column or block id of any block?"""
        return bool(self.names.get(T.key(name)))

    def in_file_path(self, name):
        return bool(self.file_segs.get(T.key(name)))

    def in_text(self, name):
        """Is the name a phrase of some piece's text (full-text search over the registry's pieces)?"""
        if not self.has_fts:
            return False
        ws = T.words(name)
        qs = ['"' + " ".join(ws) + '"'] + (['"' + "".join(ws) + '"'] if len(ws) > 1 else [])
        return any(self.con.execute("select 1 from pieces_fts where pieces_fts match ? limit 1", (q,)).fetchone()
                   for q in qs if ws)


def _has_table(con, name):
    return con.execute("select 1 from sqlite_master where name = ?", (name,)).fetchone() is not None


def distinctive(f, b, name, cfg=SCFG):
    """At least min_token_chars long, not a generic word, a plain identifier, and found in block b only."""
    return (len(name) >= cfg["min_token_chars"] and name.lower() not in set(cfg["generic_tokens"])
            and T.key(name) not in {T.key(g) for g in cfg["generic_tokens"]}
            and re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]*[A-Za-z0-9]", name) is not None and f.only_in(b, name))


def route_row_ok(p):
    """A real route row of the registry: its `interfaces` table also holds extraction noise (dictionary lookups read
    as GET routes, template prefixes "${...}", full URLs). Only rows whose path starts with "/", holds no "${" and no
    "http", and is not "/" itself are used, for the items and for checking that a description is unique."""
    return isinstance(p, str) and p.startswith("/") and "${" not in p and "http" not in p and p != "/"


def clean_route(p):
    """A route row (route_row_ok) as written in its router: no template expressions, wildcards, encoded characters or
    query strings (as SB-K), at most 70 characters, no test route."""
    return (route_row_ok(p) and re.search(r"[$\s*?%]|\.\.", p) is None and len(p) <= 70
            and re.search(r"[a-z]{2}", p) is not None and "test" not in p.lower())


def is_static(seg):
    return bool(seg) and not seg.startswith((":", "{", "<", "*", "$")) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", seg)


def label(f, b):
    return f"`{b}` ({f.blocks[b]['name']})"


# ============================================================================================ candidates

def table_candidates(f, b, card, rendered, cfg=SCFG):
    """Tables of the card with a distinctive name and the columns it shows (generic ones left out); the columns of
    the description are chosen in describe(), once the stale name is known."""
    gen = {c.lower() for c in cfg["generic_columns"]}
    out = []
    for t in card.get("tables") or []:
        name = t["name"]
        if not distinctive(f, b, name, cfg) or json.dumps(name) not in rendered:
            continue
        shown = [c for c in t.get("columns") or [] if c.lower() not in gen and T.key(name) not in T.key(c)
                 and re.fullmatch(r"\w+", c) and json.dumps(c) in rendered]
        out.append({"kind": "table", "block": b, "token_real": name, "real": name, "shown_columns": shown,
                    "source": {"kind": "registry", "table": "entities"}})
    return out


def route_candidates(f, b, card, rendered, cfg=SCFG, lookup=None):
    """Routes with exactly one distinctive static segment (not a word of the block's id or name) whose masked path
    identifies the route among all of the block's routes: the card's first (found_by card), then the block's other
    routes that get_interface(block, <the path up to the masked segment>) returns and renders (found_by
    get_interface; only with `lookup`, a function (block, query) -> (result, rendered text))."""
    protect = f.block_words(b)
    out = []
    on_card = [r for r in (card.get("routes") or {}).get("sample") or [] if json.dumps(r) in rendered]
    rest = sorted((f"{m} {p}" for m, p in f.routes.get(b, ()) if f"{m} {p}" not in on_card),
                  key=lambda r: (r.partition(" ")[2], r))
    for r in on_card + (rest if lookup else []):
        m, _, p = r.partition(" ")
        if not clean_route(p):
            continue
        parts = p.split("/")
        dist = [i for i, s in enumerate(parts) if is_static(s) and distinctive(f, b, s, cfg)
                and not set(T.words(s)) <= protect]
        if len(dist) != 1:
            continue
        i = dist[0]
        same = [(mm, pp) for mm, pp in f.routes.get(b, ()) if route_row_ok(pp) and mm == m
                and len(pp.split("/")) == len(parts)
                and all(j == i or x == y for j, (x, y) in enumerate(zip(pp.split("/"), parts)))]
        if len(same) != 1:
            continue
        c = {"kind": "route", "block": b, "token_real": parts[i], "real": p, "method": m, "segment_index": i,
             "found_by": "card", "source": {"kind": "registry", "table": "interfaces"}}
        if r not in on_card:
            query = "/".join(parts[:i]) + "/"
            res, text = lookup(b, query)
            if not (isinstance(res, dict) and any(x.get("method") == m and x.get("path") == p
                                                  for x in res.get("routes") or []) and json.dumps(p) in text):
                continue
            c.update(found_by="get_interface", lookup_query=query, lookup_result=res)
        out.append(c)
    return out


def event_candidates(f, b, card, rendered, cfg=SCFG):
    """Jobs and events of the card that are the only one of their kind and role in the block."""
    out = []
    for e in card.get("jobs_and_events") or []:
        name, kind, role = e["name"], e["kind"], e["role"]
        if role not in ("produces", "consumes") or json.dumps(name) not in rendered:
            continue
        if len({n for n, k, r in f.events.get(b, ()) if k == kind and r == role}) != 1:
            continue
        if not distinctive(f, b, name, cfg):
            continue
        out.append({"kind": "event", "block": b, "token_real": name, "real": name, "event_kind": kind, "role": role,
                    "source": {"kind": "registry", "table": "events"}})
    return out


def make_stale(f, c, used, cfg=SCFG):
    """(stale token, in some piece's text, a file path segment) for a candidate, or (None, None, None). The seeded
    synonym renames are tried in order; a name that is a table, route segment, job or event, column or block id,
    holds a giveaway word or is another item's is never taken; one in no piece's text and no file path is preferred."""
    tok = c["token_real"]
    rng = T.rng_for("stale", c["block"], c["kind"], tok)
    ok = [x for x in T.stale_candidates(tok, rng, cfg["synonyms"], f.block_words(c["block"]))
          if T.key(x) != T.key(tok) and not T.giveaway(x, cfg["giveaways"]) and T.key(x) not in used
          and not f.collides(x)]
    flags = [(x, f.in_text(x), f.in_file_path(x)) for x in ok]
    for x in flags:
        if not x[1] and not x[2]:
            return x
    return flags[0] if flags else (None, None, None)


def renamed_words(real, stale, synonyms):
    """The base forms of the word that the rename replaced, on the real and on the stale side."""
    for a, z in zip(T.words(real), T.words(stale)):
        if a != z:
            lem = T.lemma(a, synonyms)[0] or a
            syn = next((s for s in synonyms.get(lem, []) if z in (s.lower(), T.plural(s.lower()))), z)
            return lem, syn.lower()
    return None, None


def describe(f, c, cfg=SCFG):
    """The item's description and question, or None when the description cannot avoid the renamed word (a column or
    another path segment holding it would give the real or the stale name away) or does not identify the interface.
    Tables: the first 3-5 shown columns (in card order) that no other table of the block has all of; failing that the
    first table_columns_min (2) of them on the same terms."""
    b = c["block"]
    wr, ws = renamed_words(c["token_real"], c["token_stale"], cfg["synonyms"])
    hint = [w for w in (wr, ws) if w and len(w) >= 4]

    def hints(text):
        return any(w in T.key(text) for w in hint)
    if c["kind"] == "table":
        lo, hi = cfg["table_columns"]
        shown = [x for x in c.pop("shown_columns") if not hints(x)]
        others = [{x.lower() for x in cols} for n, cols in f.tables.get(b, {}).items() if n != c["token_real"]]
        for k in list(range(lo, min(hi, len(shown)) + 1)) + [cfg.get("table_columns_min", lo)]:
            cols = shown[:k]
            if len(cols) < k:
                continue
            if not any({x.lower() for x in cols} <= o for o in others):
                c["description"] = {"columns": cols}
                c["question"] = cfg["questions"]["table"].format(label=label(f, b), columns=", ".join(cols))
                return c
        return None
    if c["kind"] == "route":
        i = c.pop("segment_index")
        parts = c["real"].split("/")
        if any(hints(s) for j, s in enumerate(parts) if j != i):
            return None
        masked = "/".join(cfg["mask"] if j == i else s for j, s in enumerate(parts))
        c["description"] = {"method": c.pop("method"), "masked": masked}
        c["question"] = cfg["questions"]["route"].format(label=label(f, b), method=c["description"]["method"],
                                                         masked=masked)
        parts[i] = c["token_stale"]
        c["stale"] = "/".join(parts)
        return c
    kind, role = c.pop("event_kind"), c.pop("role")
    c["description"] = {"kind": kind, "role": role}
    c["question"] = cfg["questions"]["event"].format(label=label(f, b), what="background job" if kind == "job"
                                                     else "event", role=role[:-1])
    return c


def leaks(card, c):
    """Does a registry result (the card, or the get_interface result that finds a route), renamed for this item, still
    show the real name inside a longer identifier?"""
    ren = T.Renamer([(c["token_real"], c["token_stale"])])
    text = json.dumps(T.deep_map(card, ren.forward), ensure_ascii=False)
    return T.key(c["token_real"]) in T.key(text)


def candidates(f, card_fn, heldout, cfg=SCFG, lookup=None):
    """Every candidate item with its stale name and description, and the counts of what was dropped why."""
    out, drops = [], Counter()
    used = set()
    for b in sorted(f.blocks):
        card, rendered = card_fn(b)
        if not isinstance(card, dict) or "error" in card:
            continue
        split = "heldout" if b in heldout else "trained"
        seen = set()
        for c in (table_candidates(f, b, card, rendered, cfg) + route_candidates(f, b, card, rendered, cfg, lookup)
                  + event_candidates(f, b, card, rendered, cfg)):
            if T.key(c["token_real"]) in seen:          # one item per renamed token (the card's first)
                drops[f"{c['kind']}: token already used by another candidate of the block"] += 1
                continue
            seen.add(T.key(c["token_real"]))
            c["split"] = split
            st, in_text, in_file = make_stale(f, c, used, cfg)
            if st is None:
                drops[f"{c['kind']}: no stale name passes"] += 1
                continue
            c["token_stale"], c["stale"], c["stale_in_text"], c["stale_in_file_path"] = st, st, in_text, in_file
            c.setdefault("found_by", "card")
            if describe(f, c, cfg) is None:
                drops[f"{c['kind']}: the description would hold the renamed word or is not unique"] += 1
                continue
            if leaks(card, c) or (c.get("lookup_result") is not None and leaks(c["lookup_result"], c)):
                drops[f"{c['kind']}: the renamed registry shows the real name inside another identifier"] += 1
                continue
            c.pop("lookup_result", None)
            wr, ws = renamed_words(c["token_real"], st, cfg["synonyms"])
            c["rename"] = {"word_real": wr, "word_stale": ws, "method": "synonym"}
            used.add(T.key(st))
            out.append(c)
    skipped = {}
    n_ev = sum(1 for c in out if c["kind"] == "event" and c["split"] == "trained")
    if "event" in cfg["kinds"] and n_ev < cfg["min_event_candidates"]:
        skipped["event"] = (f"{n_ev} trained-block job or event with a distinct description (the only one of its kind "
                            f"and role in its block), a distinctive name and a stale name; at least "
                            f"{cfg['min_event_candidates']} needed")
        out = [c for c in out if c["kind"] != "event"]
    return out, drops, skipped


def select(cands, cfg=SCFG):
    """The items: seeded round-robin over blocks, at most max_per_block per block (over all kinds of a split).
    Trained: per_kind_trained per kind, the scarcest kind (fewest blocks) first. Held-out: heldout_items in all, one
    item of each kind in turn."""
    picked = []
    cap = cfg["max_per_block"]
    for split in T.SPLITS:
        pool = [c for c in cands if c["split"] == split]
        kinds = [k for k in T.KINDS if any(c["kind"] == k for c in pool)]
        nblocks = {k: len({c["block"] for c in pool if c["kind"] == k}) for k in kinds}
        order = sorted(kinds, key=lambda k: (nblocks[k], T.KINDS.index(k)))
        quota = {k: cfg["per_kind_trained"] for k in kinds}
        per_block = Counter()
        byb = {}
        for k in order:
            d = defaultdict(list)
            for c in sorted((c for c in pool if c["kind"] == k), key=lambda c: (c["block"], c["real"])):
                d[c["block"]].append(c)
            for blk in d:
                T.rng_for("order", split, k, blk).shuffle(d[blk])
            byb[k] = d

        blocks = {}
        for k in order:
            blocks[k] = sorted(byb[k])
            T.rng_for("blocks", split, k).shuffle(blocks[k])
        turn = Counter()                             # per kind: where the round-robin over blocks stands

        def fill(k, want):
            got = 0
            while got < want:
                moved = False
                for _ in range(len(blocks[k])):
                    if got >= want:
                        break
                    blk = blocks[k][turn[k] % len(blocks[k])]
                    turn[k] += 1
                    if per_block[blk] >= cap or not byb[k][blk]:
                        continue
                    picked.append(byb[k][blk].pop(0))
                    per_block[blk] += 1
                    got += 1
                    moved = True
                if not moved:
                    break
            return got
        if split == "trained":
            for k in order:
                fill(k, quota[k])
        else:                                        # held-out: one item per kind in turn, up to the total
            total, moved = 0, True
            while total < cfg["heldout_items"] and moved:
                moved = False
                for k in order:
                    if total < cfg["heldout_items"] and fill(k, 1):
                        total += 1
                        moved = True
    rank = {s: i for i, s in enumerate(T.SPLITS)}
    picked.sort(key=lambda c: (rank[c["split"]], T.KINDS.index(c["kind"]), c["block"], c["real"]))
    items = []
    for n, c in enumerate(picked, 1):
        items.append({"id": f"T-{n:03d}", "part": "T", "split": c["split"], "block": c["block"], "kind": c["kind"],
                      "format": "short", "question": c["question"], "real": c["real"], "stale": c["stale"],
                      "token_real": c["token_real"], "token_stale": c["token_stale"], "rename": c["rename"],
                      "description": c["description"], "found_by": c["found_by"],
                      **({"lookup_query": c["lookup_query"]} if "lookup_query" in c else {}),
                      "stale_in_text": c["stale_in_text"], "stale_in_file_path": c["stale_in_file_path"],
                      "status": "draft", "source": c["source"]})
    return items


# ============================================================================================ build

def card_function(executor):
    def card(b):
        c = executor.call("get_card", {"block": b})
        return c, executor.render("get_card", c)
    return card


def interface_function(executor):
    def lookup(b, query):
        r = executor.call("get_interface", {"block": b, "name": query})
        return r, executor.render("get_interface", r)
    return lookup


def build(con, card_fn, heldout, cfg=SCFG, lookup=None):
    f = Facts(con)
    cands, drops, skipped = candidates(f, card_fn, heldout, cfg, lookup)
    items = select(cands, cfg)
    errs = [e for it in items for e in T.validate_item(it)]
    if errs:
        raise SystemExit("item errors:\n  " + "\n  ".join(errs[:20]))
    return items, {"facts": f, "candidates": cands, "drops": drops, "skipped": skipped}


def jsonl_bytes(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode("utf-8")


def counts(items):
    return {s: {k: sum(1 for i in items if i["split"] == s and i["kind"] == k) for k in T.KINDS} for s in T.SPLITS}


def manifest(items, info, items_sha, dec_sha, registry_sha, heldout, cfg=SCFG):
    settings = {"stale": cfg, "parts_T": CFG["parts"]["T"], "result_max_chars": CFG["tools"]["result_max_chars"]}
    return {
        "version": cfg["version"], "builder": BUILDER_VERSION, "seed": cfg["seed"], "status": "draft until G2 (Q88)",
        "settings_sha256": sha_bytes(json.dumps(settings, sort_keys=True).encode()),
        "registry": {"sha256": registry_sha, "built": info["facts"].meta.get("built")},
        "heldout_blocks": sorted(heldout),
        "items_sha256": items_sha, "decontam_texts_sha256": dec_sha,
        "counts": counts(items), "total": len(items),
        "blocks": {s: len({i["block"] for i in items if i["split"] == s}) for s in T.SPLITS},
        "candidates": {s: {k: sum(1 for c in info["candidates"] if c["split"] == s and c["kind"] == k) for k in T.KINDS}
                       for s in T.SPLITS},
        "dropped": dict(sorted(info["drops"].items())), "skipped_kinds": info["skipped"],
        "found_by": dict(sorted(Counter(i["found_by"] for i in items).items())),
        "flags": {"stale_in_text": sum(bool(i["stale_in_text"]) for i in items),
                  "stale_in_file_path": sum(bool(i["stale_in_file_path"]) for i in items)},
        "heldout_blocks_covered": len({i["block"] for i in items if i["split"] == "heldout"}),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="build and print the counts; write nothing")
    ap.add_argument("--force", action="store_true", help="overwrite a different existing items file")
    a = ap.parse_args()
    from harness.sbbench_tools import ToolExecutor
    heldout = set(CFG["heldout_blocks"])
    con = sqlite3.connect(f"file:{sb.REGISTRY}?mode=ro", uri=True)
    ex = ToolExecutor(max_chars=CFG["tools"]["result_max_chars"], path=sb.REGISTRY)
    items, info = build(con, card_function(ex), heldout, lookup=interface_function(ex))
    data = jsonl_bytes(items)
    dec = jsonl_bytes([{"item": it["id"], "part": "T", "field": "question", "text": it["question"]} for it in items])
    log("candidates:", json.dumps({s: {k: sum(1 for c in info["candidates"] if c["split"] == s and c["kind"] == k)
                                        for k in T.KINDS} for s in T.SPLITS}))
    log("items:", json.dumps(counts(items)), "| blocks:",
        json.dumps({s: len({i["block"] for i in items if i["split"] == s}) for s in T.SPLITS}))
    log("dropped:", json.dumps(dict(info["drops"])), "| skipped kinds:", json.dumps(info["skipped"]))
    if a.dry_run:
        return
    if T.ITEMS_FILE.exists() and T.ITEMS_FILE.read_bytes() != data and not a.force:
        raise SystemExit(f"{T.ITEMS_FILE} exists with other items; --force to overwrite (nothing written)")
    T.STALE_DIR.mkdir(parents=True, exist_ok=True)
    T.ITEMS_FILE.write_bytes(data)
    T.DECONTAM_TEXTS.parent.mkdir(parents=True, exist_ok=True)
    T.DECONTAM_TEXTS.write_bytes(dec)
    man = manifest(items, info, sha_bytes(data), sha_bytes(dec), sha_file(sb.REGISTRY), heldout)
    T.MANIFEST.write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    log("written:", T.ITEMS_FILE, T.MANIFEST, T.DECONTAM_TEXTS)


if __name__ == "__main__":
    main()
