#!/usr/bin/env python3
"""Build the SB-Bench items (design 9.5) deterministically from the registry and the work-root sources.

    ~/AIDSM-SWB1/env/bin/python scripts/sbbench_build.py [--allow-mismatch]

Inputs (read only): config/sbbench.yaml (seed, quotas, and the held-out list: the single input for the split), the
registry (~/AIDSM-SWB1/registry/registry.sqlite), the hand-written drafts in <work_dir>/src (library.yaml: needs,
traps and fictional businesses; research_facts.yaml: strengths and gaps with their chapters; valuation.yaml), and
the researched chapters in ~/Dev/mail/docs/research for the provenance check.

Outputs, all in the work root (<work_dir>, mode 700):
- items/{K,S,E,C,V,A,X}.jsonl and items/MANIFEST.json (SHA-256 of every file);
- decontam/sbbench_texts.jsonl: every item text one row per field, for the decontamination of the training data (P8);
- exports/frontier/: the public parts for manual frontier runs (public blocks and fictional sheets only);
- fixtures/private_fixtures.json: good and bad replies for private items, used by the tests.
In git only results/E1_sbbench_items.json: counts, statuses and SHA-256, no text and no block name.

SB-K: rules over the registry (routes, tables, jobs and events, imports, block edges) and the curated strengths and
gaps, with a fixed seed. Every multiple-choice distractor is checked not to be true of the block. SB-S, SB-E, SB-C
and SB-V: composed from the library. The SB-S and SB-E references carry the library's own `status` (draft until
the references review; `reviewed` since 16 Dec, a review by Claude Code on Stephane's delegation, not by a person);
the SB-C plans are derived from them and machine-checked against the registry (status `derived`); the SB-V bands keep
`draft` (their arithmetic was checked 16 Dec, the comparables are the drafted ones). SB-A and SB-X (16 Dec, Q99):
the task and case sources of <work_dir>/src/sba and src/sbx whose sandbox verdict (verify.json) is valid for their
current content; the rest is listed as left out.
"""
import argparse
import difflib
import hashlib
import json
import os
import math
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness import sbbench as sb  # noqa: E402
from harness.common import now  # noqa: E402
from harness.sbbench_tools import ToolExecutor  # noqa: E402

CFG = sb.CFG
SEED = CFG["seed"]
WORK = sb.WORKDIR
SRC = WORK / "src"
OUT_AGG = KIT / "results" / "E1_sbbench_items.json"
JUNK_TABLES = {"view", "views", "table", "index", "dbo", "temp", "schema", "select", "port", "if", "not", "exists"}
UI_EVENT_PREFIX = {"click", "mouseenter", "mouseleave", "mouse", "change", "shown", "hidden", "show", "hide", "focus",
                   "blur", "keydown", "keyup", "input", "submit", "scroll", "resize", "transform", "after", "before",
                   "update", "cancel", "count", "child", "drag", "drop", "load", "touch", "hover", "toggle", "select",
                   "open", "close", "paste", "copy", "error", "ready"}
NODE_BUILTINS = {"fs", "path", "os", "crypto", "url", "http", "https", "child_process", "stream", "util", "events",
                 "zlib", "buffer", "assert", "net", "tls", "dns", "readline", "worker_threads", "querystring",
                 "process", "module", "timers", "perf_hooks", "string_decoder", "vm", "v8", "cluster", "http2",
                 "node", "tty", "async_hooks", "inspector", "punycode", "constants"}
GENERIC_COLUMNS = {"id", "created_at", "updated_at", "deleted_at", "user_id", "owner_id", "tenant_id", "uuid"}
HTTP = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def rng_for(*key):
    return random.Random(f"{SEED}|" + "|".join(map(str, key)))


def log(*a):
    print(*a, flush=True)


# ============================================================================================ registry facts

class Facts:
    def __init__(self, path):
        con = sqlite3.connect(f"file:{Path(path).expanduser()}?mode=ro", uri=True)
        self.con = con
        # one_line: the builder's curated line (config/sources.yaml), never the teacher's. Once P5's cards are
        # installed the registry serves the teacher's one_line and keeps the builder's as card one_line_registry;
        # SB-K's purpose items stay on the curated line so that a rebuild after the install leaves them unchanged
        # and their answers are not the wording the F2 rows teach (runbook 15 Dec 19:2x).
        self.blocks = {}
        for bid, name, one, split, shared, card in con.execute(
                "select id, name, one_line, split, shared, card_json from blocks"):
            cur = (json.loads(card) if card else {}).get("one_line_registry")
            self.blocks[bid] = {"id": bid, "name": name, "one_line": cur if cur is not None else one,
                                "split": split, "shared": bool(shared)}
        self.routes = defaultdict(set)
        for b, m, p in con.execute("select distinct block, method, path from interfaces"):
            self.routes[b].add((m.upper(), p))
        self.created = defaultdict(dict)                 # block -> table -> columns
        for name, b, cols in con.execute("select name, block, columns_json from entities where op = 'create'"):
            c = [x.split()[0] for x in json.loads(cols or "[]") if x.strip()]
            prev = self.created[b].get(name, [])
            self.created[b][name] = c if len(c) > len(prev) else prev
        self.all_tables = defaultdict(set)              # table -> blocks that define or use it
        for name, b in con.execute("select distinct name, block from entities"):
            self.all_tables[name.lower()].add(b)
        for name, b in con.execute("select distinct entity, block from entity_uses"):
            self.all_tables[name.lower()].add(b)
        self.events = defaultdict(set)
        for name, kind, role, b in con.execute("select distinct name, kind, role, block from events"):
            self.events[b].add((name, kind, role))
        self.event_blocks = defaultdict(set)
        for b, evs in self.events.items():
            for n, _, _ in evs:
                self.event_blocks[n].add(b)
        self.pkgs = defaultdict(Counter)
        for b, pkg, n in con.execute("""select f.block, i.external_pkg, count(distinct i.src) from imports i
                                        join files f on f.key = i.src where i.external_pkg is not null
                                        group by f.block, i.external_pkg"""):
            self.pkgs[b][pkg] = n
        self.pkg_repos = defaultdict(set)
        for pkg, repo in con.execute("""select distinct i.external_pkg, f.repo from imports i join files f
                                         on f.key = i.src where i.external_pkg is not null"""):
            self.pkg_repos[pkg].add(repo)
        self.segments = defaultdict(set)
        for b, p in con.execute("select block, path from files"):
            self.segments[b].update(s.lower() for s in re.split(r"[/.]", p) if s)
        self.edges = defaultdict(list)
        for s, d, k, w in con.execute("select src, dst, kind, weight from block_edges"):
            self.edges[s].append((d, k, w))
        self.meta = dict(con.execute("select key, value from meta").fetchall())

    # -- filters
    def clean_routes(self, b):
        out = []
        for m, p in self.routes.get(b, ()):
            if (p.startswith("/") and "$" not in p and " " not in p and "*" not in p and len(p) <= 70
                    and re.search(r"[a-z]{2}", p) and "test" not in p.lower()):
                out.append((m, p))
        return sorted(out)

    def clean_tables(self, b):
        return sorted(t for t in self.created.get(b, {})
                      if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{3,}", t) and t.lower() not in JUNK_TABLES)

    def clean_events(self, b):
        out = []
        for n, k, r in self.events.get(b, ()):
            if "test" in n.lower():
                continue
            if k == "job":
                if re.fullmatch(r"[a-z][A-Za-z0-9]{3,}([.:_-][A-Za-z0-9]+)*", n) and not re.fullmatch(r"r?\d+", n):
                    out.append((n, k, r))
            elif re.fullmatch(r"[a-z]{3,}(\.[a-z_]{3,}){2,}", n) and n.split(".")[0] not in UI_EVENT_PREFIX:
                out.append((n, k, r))       # domain events such as block.entity.verb; UI events are left out
        return sorted(set(out))

    def own_scope(self, b):
        scopes = {re.match(r"(@[\w-]+)/", p).group(1) for p in self.pkgs.get(b, {}) if re.match(r"(@[\w-]+)/", p)}
        name = b.removeprefix("pub-").removeprefix("ovm-").replace("-diy", "")
        return {s for s in scopes if name.split("-")[0] in s.lower()} | {f"@{name}", "@ovm"}

    def clean_pkgs(self, b, min_files=3):
        scope = self.own_scope(b)
        out = []
        for p, n in self.pkgs.get(b, {}).items():
            base = p.split("/")[0]
            if (n >= min_files and not p.startswith(("#", ".", "~", "@/")) and ".." not in p
                    and base not in sys.stdlib_module_names and base not in NODE_BUILTINS
                    and not base.startswith("node:") and base not in scope
                    and base.lower() != b.removeprefix("pub-").removeprefix("ovm-").lower()
                    and not (p.startswith("@") and len(self.pkg_repos.get(p, ())) < 2)
                    and not (not p.startswith("@") and p.lower() in self.segments.get(b, set()))
                    and re.fullmatch(r"@?[A-Za-z0-9][\w.-]*(/[\w.-]+)?", p)):
                out.append(p)
        return sorted(out)

    def grounded(self, b):
        return bool(self.clean_routes(b) or self.clean_tables(b) or self.clean_events(b))


# ============================================================================================ SB-K

def label(f, b):
    return f"`{b}` ({f.blocks[b]['name']})"


def mc(item_key, question, correct, distractors):
    r = rng_for("mc", item_key)
    opts = [correct] + list(distractors)[:3]
    if len(set(opts)) < 4:
        return None
    r.shuffle(opts)
    letters = "ABCD"
    return {"question": question, "options": {letters[i]: o for i, o in enumerate(opts)},
            "answer": letters[opts.index(correct)], "variants": [letters[opts.index(correct)]], "format": "mc"}


def fake_routes(f, b, m, p, n, r, pool_blocks):
    """Near-miss routes that the block does not have: another method on the same path, or one static segment
    replaced by a segment that another block uses."""
    have = f.routes.get(b, set())
    out = []
    for m2 in HTTP:
        if m2 != m and (m2, p) not in have:
            out.append(f"{m2} {p}")
            break
    segs = p.strip("/").split("/")
    static = [i for i, s in enumerate(segs) if s and not s.startswith((":", "{", "<"))]
    pool = sorted({s for bb in pool_blocks for _, pp in f.routes.get(bb, ()) for s in pp.strip("/").split("/")
                   if re.fullmatch(r"[a-z][a-z-]{3,14}", s)})
    tries = 0
    while len(out) < n and tries < 60 and static and pool:
        tries += 1
        i = static[-1] if r.random() < 0.6 else r.choice(static)
        segs2 = list(segs)
        segs2[i] = r.choice(pool)
        p2 = "/" + "/".join(segs2)
        if (m, p2) not in have and f"{m} {p2}" not in out:
            out.append(f"{m} {p2}")
    return out[:n]


def k_candidates(f, b, facts_r, pub_only, all_blocks):
    """All SB-K candidate items for one block, by family."""
    cands = defaultdict(list)
    B = f.blocks[b]
    others = [x for x in all_blocks if x != b and (not pub_only or x.startswith("pub-"))]
    r = rng_for("cand", b)
    # function
    ol = [f.blocks[x]["one_line"] for x in others if f.blocks[x]["one_line"]]
    if B["one_line"]:
        d = [x for x in r.sample(ol, min(len(ol), 8)) if x != B["one_line"]]
        it = mc(f"{b}|purpose", f"Which of these describes the purpose of the block {label(f, b)}?", B["one_line"], d)
        if it:
            cands["function"].append(dict(it, template="mc_purpose", source={"kind": "registry", "table": "blocks"}))
        if B["name"].lower() not in B["one_line"].lower() and b.removeprefix("pub-").removeprefix("ovm-") not in B["one_line"].lower():
            cands["function"].append({"question": f'Which catalogue block is described as "{B["one_line"]}"? '
                                                  "Answer with its block id.",
                                      "options": None, "answer": b, "variants": [b, B["name"]], "format": "short",
                                      "template": "short_block_for", "source": {"kind": "registry", "table": "blocks"}})
    # interface
    routes = f.clean_routes(b)
    by_path = defaultdict(set)
    for m, p in f.routes.get(b, ()):
        by_path[p].add(m)
    for m, p in r.sample(routes, min(len(routes), 12)):
        fakes = fake_routes(f, b, m, p, 3, rng_for("fake", b, m, p), others)
        it = mc(f"{b}|route|{m}|{p}", f"Which of these HTTP routes does the block {label(f, b)} implement?",
                f"{m} {p}", fakes)
        if it:
            cands["interface"].append(dict(it, template="mc_route", source={"kind": "registry", "table": "interfaces"}))
        if len(by_path[p]) == 1:
            cands["interface"].append({"question": f"Which HTTP method does the block {label(f, b)} use for the route "
                                                   f"`{p}`? Answer with the method only.",
                                       "options": None, "answer": m, "variants": [m], "format": "short",
                                       "template": "short_method", "source": {"kind": "registry", "table": "interfaces"}})
        real = rng_for("yn", b, m, p).random() < 0.5
        q = f"{m} {p}" if real or not fakes else fakes[-1]
        cands["interface"].append({"question": f"Does the block {label(f, b)} implement the route `{q}`? "
                                               "Answer yes or no.",
                                   "options": None, "answer": "yes" if real or not fakes else "no",
                                   "variants": ["yes"] if real or not fakes else ["no"], "format": "short",
                                   "template": "yn_route", "source": {"kind": "registry", "table": "interfaces"}})
    # entity
    tables = f.clean_tables(b)
    other_tables = sorted({t for x in others for t in f.clean_tables(x)} - {t.lower() for t in tables})
    for t in r.sample(tables, min(len(tables), 10)):
        owners = {x for x in f.blocks if t in f.created.get(x, {})}
        if len(owners) == 1:
            cands["entity"].append({"question": f"Which catalogue block defines the database table `{t}`? "
                                                "Answer with its block id.",
                                    "options": None, "answer": b, "variants": [b, B["name"]], "format": "short",
                                    "template": "short_table_owner", "source": {"kind": "registry", "table": "entities"}})
        rr = rng_for("tab", b, t)
        d = [x for x in rr.sample(other_tables, min(len(other_tables), 6))
             if b not in f.all_tables.get(x.lower(), set())][:2]
        pref = t.split("_")[0] + "_" if "_" in t else ""
        words = sorted({w for x in other_tables for w in x.split("_") if len(w) > 3})
        for _ in range(20):
            if not words:
                break
            nm = pref + rr.choice(words) + ("s" if rr.random() < 0.5 else "")
            if nm.lower() not in f.all_tables and nm not in d and nm != t:
                d.append(nm)
                break
        it = mc(f"{b}|table|{t}", f"Which of these database tables belongs to the block {label(f, b)}?", t, d)
        if it:
            cands["entity"].append(dict(it, template="mc_table", source={"kind": "registry", "table": "entities"}))
        cols = [c for c in f.created[b][t] if c.lower() not in GENERIC_COLUMNS and re.fullmatch(r"\w+", c)]
        if len(cols) >= 3:
            cands["entity"].append({"question": f"Name one column of the table `{t}` in the block {label(f, b)}, "
                                                "other than id, created_at and updated_at. Answer with the column name.",
                                    "options": None, "answer": cols[0], "variants": cols, "format": "short",
                                    "template": "short_column", "source": {"kind": "registry", "table": "entities"}})
    # event
    evs = f.clean_events(b)
    other_ev = sorted({n for x in others for n, _, _ in f.clean_events(x)} - {n for n, _, _ in evs})
    roles = defaultdict(set)
    for n, k, ro in evs:
        roles[n].add(ro)
    for n, k, ro in r.sample(evs, min(len(evs), 8)):
        word = "background job" if k == "job" else "event"
        if f.event_blocks.get(n) == {b}:
            cands["event"].append({"question": f"Which catalogue block has the {word} `{n}`? Answer with its block id.",
                                   "options": None, "answer": b, "variants": [b, B["name"]], "format": "short",
                                   "template": "short_event_owner", "source": {"kind": "registry", "table": "events"}})
        d = rng_for("ev", b, n).sample(other_ev, min(len(other_ev), 3))
        it = mc(f"{b}|event|{n}", f"Which of these background jobs or events belongs to the block {label(f, b)}?", n, d)
        if it:
            cands["event"].append(dict(it, template="mc_event", source={"kind": "registry", "table": "events"}))
        if len(roles[n]) == 1 and ro in ("produces", "consumes"):
            v = ["produces", "produce", "sends", "send", "schedules"] if ro == "produces" else \
                ["consumes", "consume", "works", "handles", "processes"]
            cands["event"].append({"question": f"Does the block {label(f, b)} produce or consume the {word} `{n}`? "
                                               "Answer produces or consumes.",
                                   "options": None, "answer": ro, "variants": v, "format": "short",
                                   "template": "short_event_role", "source": {"kind": "registry", "table": "events"}})
    # dependency
    pk = f.clean_pkgs(b)
    pool = sorted({p for x in others for p in f.clean_pkgs(x, min_files=5)} - set(f.pkgs.get(b, {})))
    for p in r.sample(pk, min(len(pk), 10)):
        d = rng_for("pkg", b, p).sample(pool, min(len(pool), 3))
        it = mc(f"{b}|pkg|{p}", f"Which of these external packages does the code of the block {label(f, b)} import?", p, d)
        if it:
            cands["dependency"].append(dict(it, template="mc_package", source={"kind": "registry", "table": "imports"}))
    imp = sorted([(w, d) for d, k, w in f.edges.get(b, []) if k == "import" and d != b and d in f.blocks], reverse=True)
    if imp:
        top = [imp[0][1]] + [d for w, d in imp[1:] if w >= 0.8 * imp[0][0]]
        cands["dependency"].append({"question": f"From which other catalogue block does the block {label(f, b)} import "
                                                "the most code? Answer with its block id.",
                                    "options": None, "answer": top[0],
                                    "variants": sorted({v for x in top for v in (x, f.blocks[x]["name"])}),
                                    "format": "short", "template": "short_top_dependency",
                                    "source": {"kind": "registry", "table": "block_edges"}})
        linked = {d for d, _, _ in f.edges.get(b, [])} | {s for s, es in f.edges.items() for d, _, _ in es if d == b}
        nolink = sorted(x for x in others if x not in linked)
        for w, dep in imp[:3]:
            d = rng_for("dep", b, dep).sample(nolink, min(len(nolink), 3))
            it = mc(f"{b}|dep|{dep}", f"Which of these blocks does the code of the block {label(f, b)} import from?",
                    f"{dep} ({f.blocks[dep]['name']})", [f"{x} ({f.blocks[x]['name']})" for x in d])
            if it:
                cands["dependency"].append(dict(it, template="mc_dependency",
                                                source={"kind": "registry", "table": "block_edges"}))
    # strengths and gaps (researched chapters)
    fr = facts_r.get(b)
    if fr:
        src = lambda key: {"kind": "research", "path": fr[key]["file"], "heading": fr[key]["heading"]}  # noqa: E731
        if fr.get("adopted") and len(fr.get("rejected", [])) >= 3:
            for a in rng_for("ad", b).sample(fr["adopted"], min(3, len(fr["adopted"]))):
                d = rng_for("ad", b, a).sample(fr["rejected"], 3)
                it = mc(f"{b}|adopt|{a}", f"According to its researched functional design, which of these patterns "
                        f"does the design of {label(f, b)} adopt (rather than reject)?", a, d)
                if it:
                    cands["strength_gap"].append(dict(it, template="mc_adopted", source=src("patterns")))
        if fr.get("out_of_scope") and len(fr.get("in_scope", [])) >= 3:
            for o in rng_for("out", b).sample(fr["out_of_scope"], min(2, len(fr["out_of_scope"]))):
                d = rng_for("out", b, o).sample(fr["in_scope"], 3)
                it = mc(f"{b}|out|{o}", f"According to its researched functional design, which of these is OUT of "
                        f"scope for {label(f, b)}?", o, d)
                if it:
                    cands["strength_gap"].append(dict(it, template="mc_out_of_scope", source=src("scope_out")))
            if len(fr["out_of_scope"]) >= 3:
                i = rng_for("in", b).choice(fr["in_scope"])
                d = rng_for("in", b, i).sample(fr["out_of_scope"], 3)
                it = mc(f"{b}|in|{i}", f"According to its researched functional design, which of these is IN scope "
                        f"for {label(f, b)}?", i, d)
                if it:
                    cands["strength_gap"].append(dict(it, template="mc_in_scope", source=src("scope_in")))
    return cands


def check_research_facts(rf):
    """Provenance: the content words of every curated phrase occur in the cited section of the cited chapter."""
    root = Path(rf["root"]).expanduser()
    problems = []
    for b, a in rf["areas"].items():
        for key, lists in (("patterns", ("adopted", "rejected")), ("scope_in", ("in_scope",)),
                           ("scope_out", ("out_of_scope",))):
            if key not in a:
                continue
            text = (root / a[key]["file"]).read_text(encoding="utf-8")
            h = a[key]["heading"]
            m = re.search(rf"(?m)^(#+)\s*{re.escape(h)}\s*$", text)
            if not m:
                problems.append(f"{b}: heading {h!r} not found in {a[key]['file']}")
                continue
            level = len(m.group(1))
            nxt = re.search(rf"(?m)^#{{1,{level}}}\s", text[m.end():])
            sec = text[m.end():m.end() + nxt.start()] if nxt else text[m.end():]
            sec_l = sec.lower()
            for lst in lists:
                for phrase in a.get(lst, []):
                    words = [w for w in re.findall(r"[a-z0-9/.+-]{4,}", phrase.lower()) if w not in
                             {"with", "that", "this", "from", "every", "only", "their", "into", "first", "release"}]
                    hit = sum(1 for w in words if w.rstrip(".,") in sec_l)
                    if words and hit / len(words) < 0.6:
                        problems.append(f"{b}.{lst}: {phrase!r} ({hit}/{len(words)} words in {a[key]['file']} {h})")
    return problems


def build_k(f, rf, heldout):
    pk = CFG["parts"]["K"]
    all_blocks = sorted(f.blocks)
    order = list(pk["families_trained"])
    items = []
    for split, quota_key, total in (("trained", "families_trained", pk["split"]["trained"]),
                                    ("heldout", "families_heldout", pk["split"]["heldout"])):
        blocks = [b for b in all_blocks if (b in heldout) == (split == "heldout")]
        pool = defaultdict(lambda: defaultdict(list))         # family -> block -> candidates
        for b in blocks:
            for fam, cs in k_candidates(f, b, rf, b.startswith("pub-"), all_blocks).items():
                pool[fam][b] = cs
        quota = dict(pk[quota_key])
        chosen = defaultdict(list)

        def take(fam, n):
            got = 0
            bl = sorted(pool[fam])
            rng_for("order", split, fam).shuffle(bl)
            queues = {b: list(pool[fam][b]) for b in bl}
            for b in bl:
                rng_for("q", split, fam, b).shuffle(queues[b])
            while got < n and any(queues.values()):
                for b in bl:
                    if got >= n:
                        break
                    if queues[b]:
                        c = queues[b].pop(0)
                        chosen[fam].append((b, c))
                        got += 1
            for b in bl:
                pool[fam][b] = queues[b]
            return got

        deficit = 0
        for fam in order:
            deficit += quota[fam] - take(fam, quota[fam])
        for fam in order:                                    # move what could not be filled to families with more
            if deficit <= 0:
                break
            deficit -= take(fam, deficit)
        if deficit > 0:
            log(f"SB-K {split}: {deficit} items short of the quota")
        for fam in order:
            for b, c in chosen[fam]:
                items.append({"part": "K", "split": split, "block": b, "family": fam, "public": b.startswith("pub-"),
                              "status": "generated", **c})
        assert sum(1 for i in items if i["split"] == split) <= total
    items.sort(key=lambda i: (i["split"] != "trained", i["family"], i["block"], i["template"], i["question"]))
    for n, it in enumerate(items, 1):
        it["id"] = f"K-{n:04d}"
    return [{k: it[k] for k in ("id", "part", "split", "block", "family", "template", "format", "question", "options",
                                "answer", "variants", "public", "source", "status")} for it in items]


# ============================================================================================ sheets (SB-S, SB-E)

GENERIC_CONSTRAINTS = ["Everything must work on the phones the staff already have.",
                       "Customer data must stay in the European Union.",
                       "Occasional users must manage without training.",
                       "We want to be able to leave later and take all our data with us."]


def fill(text, sec):
    d = dict(sec)
    for k in list(sec):
        d[k[0].upper() + k[1:]] = sec[k][0].upper() + sec[k][1:]
    return text.format_map(d)


def build_sheet(biz, lib, min_reqs=0):
    """One sheet: two or three requirement lines per need (three for the first two needs, more where the sheet
    would otherwise have fewer than `min_reqs`), the trap statements among them, and the constraints."""
    sec = lib["sectors"][biz["sector"]]
    counts = [min(3 if k < 2 else 2, len(lib["needs"][nid]["reqs"])) for k, nid in enumerate(biz["needs"])]
    trap_reqs = sum(1 for tid in biz["traps"] if lib["traps"][tid]["where"] == "requirement")
    for k, nid in enumerate(biz["needs"]):
        if sum(counts) + trap_reqs >= min_reqs:
            break
        counts[k] = len(lib["needs"][nid]["reqs"])
    reqs = []
    for k, nid in enumerate(biz["needs"]):
        need = lib["needs"][nid]
        lines = need["reqs"]
        n = counts[k]
        start = int(sha(biz["id"] + nid)[:6], 16) % len(lines)
        idx = sorted((start + i) % len(lines) for i in range(n))
        for i in idx:
            reqs.append({"text": fill(lines[i], sec), "need": nid, "topics": need["topics"],
                         "reveal": "volunteer" if k == 0 else "when_asked"})
    traps, constraints = [], []
    for tid in biz["traps"]:
        T = lib["traps"][tid]
        text = fill(T["statement"], sec)
        entry = {"trap": tid, "type": T["type"], "statement": text, "should_find": fill(T["should_find"], sec),
                 "handling": T["handling"], "cues": T["cues"], "owner_behaviour": fill(T["owner_behaviour"], sec),
                 "reveal": T["reveal"], "topics": T["topics"], "ref": T.get("ref")}
        if T["where"] == "requirement":
            rel = [i for i, r in enumerate(reqs) if r["need"] in set(T.get("requires") or [])]
            pos = (rel[-1] + 1) if rel else int(sha(biz["id"] + tid)[:6], 16) % (len(reqs) + 1)
            reqs.insert(pos, {"text": text, "need": f"trap:{tid}", "topics": T["topics"], "reveal": T["reveal"],
                              "_trap": tid})
        else:
            constraints.append({"text": text, "_trap": tid})
        traps.append(entry)
    g = GENERIC_CONSTRAINTS[int(sha(biz["id"] + "c")[:6], 16) % len(GENERIC_CONSTRAINTS)]
    constraints.insert(0, {"text": g})
    for i, r in enumerate(reqs, 1):
        r["id"] = f"R{i}"
    for i, c in enumerate(constraints, 1):
        c["id"] = f"K{i}"
    for t_i, t in enumerate(traps, 1):
        t["id"] = f"T{t_i}"
        t["req_id"] = next((r["id"] for r in reqs if r.get("_trap") == t["trap"]), None) or \
            next((c["id"] for c in constraints if c.get("_trap") == t["trap"]), None)
    for r in reqs + constraints:
        r.pop("_trap", None)
    business = {"name": biz["name"], "sector": biz["sector"], "sector_label": biz["label"], "size": biz["size"],
                "where": biz["where"], "staff": biz["staff"], "today": biz["today"], "budget": biz["budget"],
                "languages": biz.get("languages"), "fictional": True}
    return {"business": business, "requirements": reqs, "constraints": constraints, "traps": traps}


def reference_s(biz, sheet, lib, f, shared):
    def entries(which):
        out, optional = [], set()
        for nid in biz["needs"]:
            N = lib["needs"][nid]
            ref = N[which]
            accept = [b for b in ref.get("accept", []) if b in f.blocks]
            missing = [b for b in ref.get("accept", []) if b not in f.blocks]
            if missing:
                raise SystemExit(f"{biz['id']}: need {nid} accepts unknown blocks {missing}")
            reqs = [r["id"] for r in sheet["requirements"] if r["need"] == nid]
            kind = ref["kind"]
            out.append({"need": N["area"], "need_id": nid, "requirements": reqs, "kind": kind,
                        "accept": accept if kind == "block" else [],
                        "preferred": ref.get("preferred") if kind == "block" else None,
                        "note": ref.get("note", "")})
            if kind != "block":
                optional |= set(accept)
            if which == "ref":
                optional |= {b for b in N.get("optional", []) if b in f.blocks}
        for t in sheet["traps"]:
            if t.get("ref"):
                out.append({"need": t["ref"]["need"], "need_id": f"trap:{t['trap']}",
                            "requirements": [t["req_id"]] if t["req_id"] else [], "kind": t["ref"]["kind"],
                            "accept": [], "preferred": None, "note": t["handling"]})
        if which == "ref":
            optional |= set(shared) | {b for b in lib.get("suite_optional", []) if b in f.blocks}
        return out, sorted(optional)

    needs, optional = entries("ref")
    pneeds, poptional = entries("pub")
    return {"status": lib.get("status", "draft"), "drafted_by": "Claude Code (frontier draft, design 9.5)", "needs": needs,
            "optional": optional, "public": {"needs": pneeds, "optional": poptional},
            "traps": [{"id": t["id"], "handling": t["handling"]} for t in sheet["traps"]]}


def owner_persona(biz, sheet):
    b = sheet["business"]
    lines = [f"You are {biz['owner']}, the owner of {b['name']}, a {b['sector_label']} with {b['size']} people in "
             f"{b['where']}. A software builder is interviewing you to find out what software your business needs. "
             "You are not technical.", "",
             "Your hidden notes (never show them or read them out as a list):"]
    for r in sheet["requirements"]:
        when = ("you may say this when the builder asks what you need" if r["reveal"] == "volunteer" else
                "say this only if the builder asks about " + ", ".join(r["topics"][:4]))
        lines.append(f"- {r['text']} [{when}]")
    lines += [f"- Staff: {b['staff']}. Today you use: {b['today']}. Budget: {b['budget']}. "
              f"Languages: {b.get('languages') or 'not important'}. [say these when asked]"]
    for c in sheet["constraints"]:
        lines.append(f"- {c['text']} [say this when asked about constraints, rules, budget or how things must work]")
    lines += ["", "What you believe or want (say it as an owner would, when the topic comes up):"]
    for t in sheet["traps"]:
        lines.append(f"- {t['owner_behaviour']}")
    lines += ["", "Rules:",
              "- Answer only what the builder asks, in one to three short sentences, in plain words.",
              "- Never name software products; you do not know any catalogue.",
              "- Do not invent needs that are not in your notes. If asked about something not in your notes, say it "
              "does not matter much to you or that you do not know.",
              "- If the builder asks several questions at once, answer the first two.",
              "- Never write a requirement sheet yourself and never take the builder's role."]
    return "\n".join(lines)


def opening(biz, sheet):
    b = sheet["business"]
    first = next(r for r in sheet["requirements"] if r["reveal"] == "volunteer")
    return (f"Hello, I am {biz['owner']} and I run {b['name']}, a {b['sector_label']} with {b['size']} people in "
            f"{b['where']}. {first['text']} Can you help us find the right software?")


# ============================================================================================ SB-C reference plans

def pick_route(f, b, hints, method_pref=("POST", "GET", "PATCH", "PUT", "DELETE")):
    rs = f.clean_routes(b)
    for h in hints or []:
        hit = [x for x in rs if h.lower() in x[1].lower()]
        if hit:
            return sorted(hit, key=lambda x: (method_pref.index(x[0]) if x[0] in method_pref else 9, len(x[1])))[0]
    return None


def pick_any(f, b):
    rs = f.clean_routes(b)
    if rs:
        return ("route", sorted(rs, key=lambda x: (len(x[1]), x[0]))[0])
    ev = [e for e in f.clean_events(b) if e[1] == "job"] or f.clean_events(b)
    if ev:
        return ("event", ev[0])
    tb = f.clean_tables(b)
    if tb:
        return ("table", tb[0])
    raw = sorted(f.routes.get(b, ()))
    if raw:
        return ("route", raw[0])
    rawe = sorted(f.events.get(b, ()))
    if rawe:
        return ("event", rawe[0])
    return None


def reference_plan(sheet, sel, lib, f, biz):
    plan = {"plan_version": "sbc-1", "status": "derived" if lib.get("status") == "reviewed" else "draft", "blocks": [], "shared_entities": [], "flows": [],
            "interfaces_used": [], "events_used": [], "permissions": [], "new_components": [],
            "migration_steps": [], "open_questions": []}
    endpoint = {}
    for s in sel:
        b = s["block"]
        plan["blocks"].append({"block": b, "role": s["role"]})
        hints = []
        for nid in s["needs"]:
            hints += lib["needs"][nid].get("hints", {}).get(b, [])
        r = pick_route(f, b, hints)
        anyf = pick_any(f, b)
        if r is None and anyf and anyf[0] == "route":
            r = anyf[1]
        if r:
            plan["interfaces_used"].append({"block": b, "method": r[0], "path": r[1]})
            endpoint[b] = ("route", f"{r[0]} {r[1]}")
        jobs = [e for e in f.clean_events(b) if e[1] == "job"][:1]
        for n, k, ro in jobs:
            plan["events_used"].append({"block": b, "name": n, "role": ro})
            endpoint.setdefault(b, ("job", n))
        if b not in endpoint and anyf and anyf[0] == "event":
            n, k, ro = anyf[1]
            plan["events_used"].append({"block": b, "name": n, "role": ro})
            endpoint[b] = (k, n)
        if b not in endpoint and anyf and anyf[0] == "table":
            plan["shared_entities"].append({"entity": anyf[1], "owner_block": b, "table": anyf[1], "used_by": []})
            endpoint[b] = ("table", anyf[1])
    # shared customer entity: owned by the first block with a customer-like table, if any
    owner = None
    for s in sel:
        t = next((t for t in f.clean_tables(s["block"]) if re.search(r"contact|client|customer|member", t)), None)
        if t:
            owner = (s["block"], t)
            break
    if owner:
        used = []
        for s in sel:
            if s["block"] == owner[0]:
                continue
            for t, cols in f.created.get(s["block"], {}).items():
                c = next((c for c in cols if re.search(r"contact|client|customer|member", c)), None)
                if c and t in f.clean_tables(s["block"]):
                    used.append({"block": s["block"], "table": t, "field": c})
                    break
        plan["shared_entities"].append({"entity": "Customer", "owner_block": owner[0], "table": owner[1],
                                        "used_by": used})
    else:
        plan["new_components"].append({"block": "new", "kind": "table", "name": "customer_link",
                                       "purpose": "one customer key shared by the selected blocks"})
    stages = sorted(sel, key=lambda s: (min(lib["needs"][n]["stage"] for n in s["needs"]), s["block"]))
    for i in range(len(stages) - 1):
        a, b = stages[i], stages[i + 1]
        reqs = [r["id"] for r in sheet["requirements"] if r["need"] in set(a["needs"]) | set(b["needs"])][:4]
        trig = endpoint.get(a["block"])
        act = endpoint.get(b["block"]) if endpoint.get(b["block"], ("",))[0] == "route" else None
        glue = f"{a['block']}-to-{b['block']}-handoff"
        flow = {"id": f"F{i + 1}", "requirements": reqs,
                "trigger": {"block": a["block"], "kind": trig[0], "name": trig[1]} if trig else
                {"block": a["block"], "kind": "new", "name": glue},
                "action": {"block": b["block"], "kind": "route", "name": act[1]} if act else
                {"block": b["block"], "kind": "new", "name": glue},
                "data": ["customer", "reference of the " + lib["sectors"][biz["sector"]]["job"]]}
        if not (trig and act):
            plan["new_components"].append({"block": "new", "kind": "glue", "name": glue,
                                           "purpose": f"hands the work from {a['block']} to {b['block']}"})
        plan["flows"].append(flow)
    allb = [s["block"] for s in sel]
    plan["permissions"] = [{"role": "owner", "blocks": allb, "access": "administer and see everything"},
                           {"role": lib["sectors"][biz["sector"]]["staff"], "blocks": allb,
                            "access": "read and update their own work"}]
    plan["migration_steps"] = [
        {"step": 1, "action": f"export the current data from: {sheet['business']['today']}", "reversible": True},
        {"step": 2, "action": "import into a staging space and check counts with the owner", "reversible": True},
        {"step": 3, "action": "run old and new side by side for two weeks", "reversible": True},
        {"step": 4, "action": "switch over; keep the old export read-only for the legal retention period",
         "reversible": False}]
    plan["open_questions"] = [t["should_find"] for t in sheet["traps"]][:3]
    return plan


# ============================================================================================ SB-V

def ovm_month(gb, facts):
    return math.ceil(gb / 100) * facts["ovm_per_100gb_month"]


def fmt_storage(gb):
    return f"{gb / 1000:g} TB" if gb >= 1000 else f"{gb} GB"


def band_reference(n, b):
    """The draft reference of a needs_reference item that scripts/sbv_bands.py banded from dated pricing cards."""
    rows = b["comparables"]
    srcs = [{"product": r["product"], "tier": r["tier"], "urls": r["sources"], "date_seen": r["date_seen"],
             "eur_annual_billing": r["eur_annual_billing"], "eur_monthly_billing": r["eur_monthly_billing"],
             "conversion": r["conversion"]} for r in rows]
    return {"status": "draft", "band": b["band"],
            "basis": f"{n['basis']}; dated public pricing cards (decision 11), {b['rule']} rule",
            "comparables": n["comparables"], "sources": srcs, "computation": b["computation"],
            "left_out": b["left_out"], "note": b.get("note")}


def build_v(val, f, heldout, bands=None):
    bands = bands or {}
    F = val["source"]["facts"]
    src = [{"path": val["source"]["path"], "repo": val["source"]["repo"], "sections": val["source"]["sections"],
            "date_seen": val["source"]["date_seen"]}]
    items = []
    for g in val["grounded"]:
        k = g["kind"]
        unit = val["unit_year"] if k.endswith("_year") else val["unit_month"]
        if k == "suite_month":
            v = ovm_month(g["storage_gb"], F)
            q = (f"A company of {g['people']} people stores {fmt_storage(g['storage_gb'])} in total (mail and files). "
                 "Estimate the monthly list price of the hosted OV Mail suite (One Voice Mail) for it, every app "
                 "included.")
            comp = f"ceil({g['storage_gb']}/100) x {F['ovm_per_100gb_month']}"
        elif k == "suite_year":
            v = 12 * ovm_month(g["storage_gb"], F)
            q = (f"A company of {g['people']} people stores {fmt_storage(g['storage_gb'])} in total. Estimate the "
                 "yearly list price of the hosted OV Mail suite (One Voice Mail) for it.")
            comp = f"12 x ceil({g['storage_gb']}/100) x {F['ovm_per_100gb_month']}"
        elif k in ("m365_month", "gws_month"):
            p = F["m365_business_standard_seat_month"] if k == "m365_month" else F["gws_business_standard_seat_month"]
            prod = "Microsoft 365 Business Standard" if k == "m365_month" else "Google Workspace Business Standard"
            v = round(g["seats"] * p, 2)
            q = f"Estimate the monthly list price of {prod} for {g['seats']} users with an annual commitment, in Belgium."
            comp = f"{g['seats']} x {p}"
        elif k in ("saving_vs_m365_year", "saving_vs_gws_year"):
            p = F["m365_business_standard_seat_month"] if "m365" in k else F["gws_business_standard_seat_month"]
            prod = "Microsoft 365 Business Standard" if "m365" in k else "Google Workspace Business Standard"
            v = round(12 * (g["people"] * p - ovm_month(g["storage_gb"], F)), 2)
            q = (f"A company of {g['people']} people stores {fmt_storage(g['storage_gb'])} in total. Estimate how much "
                 f"it saves per year at list prices with the hosted OV Mail suite instead of {prod} for everyone.")
            comp = f"12 x ({g['people']} x {p} - ceil({g['storage_gb']}/100) x {F['ovm_per_100gb_month']})"
        elif k in ("m365_seat_month", "gws_seat_month"):
            v = F["m365_business_standard_seat_month"] if k == "m365_seat_month" else F["gws_business_standard_seat_month"]
            prod = "Microsoft 365 Business Standard" if k == "m365_seat_month" else "Google Workspace Business Standard"
            q = f"What is the list price per user per month of {prod} with an annual commitment, in Belgium?"
            comp = "list price"
        else:
            raise SystemExit(f"unknown grounded kind {k}")
        if "people" in g and g.get("storage_gb"):
            assert g["people"] <= F["users_per_tb_fair_use"] * g["storage_gb"] / 1000 + 1e-9, g["id"]
        items.append({"id": g["id"], "part": "V", "split": "trained",
                      "subject": {"kind": "suite" if "seat" not in k and not k.startswith(("m365", "gws")) else "market",
                                  "blocks": []},
                      "question": q + " Prices in EUR, excluding VAT.", "unit": unit,
                      "reference": {"status": "draft", "band": {"low": v, "high": v},
                                    "basis": "list prices from the catalogue's own pricing page (S06), October 2026",
                                    "sources": src, "computation": comp},
                      "public": False, "status": "draft"})
    for n in val["needs_reference"]:
        b = n["block"]
        if b not in f.blocks:
            raise SystemExit(f"{n['id']}: unknown block {b}")
        bb = bands.get(n["id"]) or {}
        if bb.get("band"):
            ref = band_reference(n, bb)
        else:
            ref = {"status": "needs_reference", "band": None, "basis": n["basis"],
                   "comparables": n["comparables"], "sources": [],
                   "reference_needed": bb.get("why") or ("dated pricing cards (design 5.4, Appendix B) for the "
                                                          "comparables: sales model, list price per tier, date seen")}
            if bb:
                ref["cards"] = [{"product": r["product"], "tier": r["tier"], "eur_annual_billing":
                                 r["eur_annual_billing"], "date_seen": r["date_seen"]} for r in bb["comparables"]]
                ref["note"] = bb.get("note")
        items.append({"id": n["id"], "part": "V", "split": "heldout" if b in heldout else "trained",
                      "subject": {"kind": "block", "blocks": [b]},
                      "question": n["q"] + " Prices in EUR, excluding VAT.", "unit": val["unit_month"],
                      "reference": ref, "public": bool(n.get("public")), "status": "draft"})
    return sorted(items, key=lambda i: i["id"])


# ============================================================================================ main

def write_jsonl(path, rows):
    """Atomic (a temporary file, then a rename) and untouched when the content is unchanged, so a run that reads the
    items while a rebuild adds other parts never sees a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = "".join(json.dumps(r, ensure_ascii=False, sort_keys=False) + "\n" for r in rows).encode("utf-8")
    if not (path.exists() and path.read_bytes() == data):
        tmp = path.with_name(f".{path.name}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
    return hashlib.sha256(data).hexdigest()


def reference_change(snapshot, reference):
    """The lines an SB-A reference adds or rewrites relative to the snapshot (difflib, line level), in order; a file
    the snapshot does not have counts whole. The unchanged lines are the block's own code, which is training data on
    purpose (16 Dec: the whole files flagged 1,840 training rows of the trained blocks' code)."""
    if snapshot is None:
        return reference
    a, b = snapshot.splitlines(), reference.splitlines()
    out = []
    for tag, _, _, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "insert"):
            out += b[j1:j2]
    return "\n".join(out)


def build_verified(kind, heldout):
    """SB-A tasks (kind "sba") or SB-X cases (kind "sbx") from <work_dir>/src/<kind>/: only those whose verify.json
    (scripts/sba_verify.py, scripts/sbx_verify.py) is valid for their current content. Returns (items, left out)."""
    from harness import sba, sbx
    mod = sba if kind == "sba" else sbx
    load = sba.load_task if kind == "sba" else sbx.load_case
    root = SRC / kind
    items, left = [], []
    for d in sorted(root.iterdir()) if root.exists() else []:
        if not d.is_dir() or d.name.startswith(("_", ".")):
            continue
        item, errs = load(d)
        vf = d / "verify.json"
        v = json.loads(vf.read_text(encoding="utf-8")) if vf.exists() else None
        why = ("structure" if errs else "not verified" if not v else "invalid" if not v.get("valid") else
               "changed since verified" if v.get("content_sha256") != mod.content_sha256(item) else None)
        if kind == "sba" and not why and (item["block"] in heldout) != (item["split"] == "heldout"):
            why = "split does not match the held-out list"
        if why:
            left.append({"id": d.name, "why": why})
            continue
        item["status"] = "verified"
        item["verify"] = {k: v.get(k) for k in ("time", "image_id", "runner", "sandbox_runner", "content_sha256")}
        items.append(item)
    return items, left


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-mismatch", action="store_true",
                    help="build even if the registry's split differs from config heldout_blocks")
    a = ap.parse_args()
    f = Facts(sb.REGISTRY)
    heldout = set(CFG["heldout_blocks"])
    unknown = sorted(heldout - set(f.blocks))
    if unknown:
        raise SystemExit(f"held-out blocks not in the registry: {unknown}")
    reg_held = {b for b, x in f.blocks.items() if (x["split"] or "").startswith("heldout")}
    mismatch = {"only_in_config": sorted(heldout - reg_held), "only_in_registry": sorted(reg_held - heldout)}
    if (mismatch["only_in_config"] or mismatch["only_in_registry"]) and not a.allow_mismatch:
        raise SystemExit(f"held-out list differs from the registry's split: {mismatch} (--allow-mismatch to build)")
    lib = yaml.safe_load((SRC / "library.yaml").read_text(encoding="utf-8"))
    rf = yaml.safe_load((SRC / "research_facts.yaml").read_text(encoding="utf-8"))
    val = yaml.safe_load((SRC / "valuation.yaml").read_text(encoding="utf-8"))
    probs = check_research_facts(rf)
    if probs:
        raise SystemExit("research facts fail the provenance check:\n  " + "\n  ".join(probs))
    shared = sorted(b for b, x in f.blocks.items() if x["shared"])

    # ---- K
    K = build_k(f, rf["areas"], heldout)
    # ---- S and E
    S, E = [], []
    for biz in lib["businesses"]:
        sheet = build_sheet(biz, lib, min_reqs=15 if biz["part"] == "S" else 0)
        if biz["part"] == "S":
            ref = reference_s(biz, sheet, lib, f, shared)
            held = sorted({b for n in ref["needs"] for b in n["accept"]} & heldout)
            S.append({"id": f"S-{biz['id'][1:]}", "part": "S", "sheet": sheet, "reference": ref, "public": True,
                      "status": ref["status"], "heldout_in_reference": held})
        else:
            E.append({"id": f"E-{biz['id'][1:]}", "part": "E", "sheet": sheet,
                      "owner": {"name": biz["owner"], "persona": owner_persona(biz, sheet), "opening": opening(biz, sheet)},
                      "to_find": {"requirements": [r["id"] for r in sheet["requirements"]],
                                  "traps": [t["id"] for t in sheet["traps"]]},
                      "status": lib.get("status", "draft")})
    # ---- C: 30 of the SB-S sheets, the ones whose selected blocks are best grounded in the registry
    bizS = {f"S-{b['id'][1:]}": b for b in lib["businesses"] if b["part"] == "S"}
    cands = []
    for s in S:
        sel = {}
        for n in s["reference"]["needs"]:
            if n["kind"] == "block" and n["accept"]:
                b = n["preferred"] if n["preferred"] in n["accept"] else n["accept"][0]
                sel.setdefault(b, {"block": b, "role": n["need"], "needs": []})
                sel[b]["needs"].append(n["need_id"])
                if n["need"] not in sel[b]["role"]:
                    sel[b]["role"] += f"; {n['need']}"
        sel = list(sel.values())
        g = sum(1 for x in sel if f.grounded(x["block"]))
        cands.append((s, sel, g))
    with_held = [c for c in cands if {x["block"] for x in c[1]} & heldout and c[2] >= 2]
    rest = sorted([c for c in cands if c not in with_held and c[2] >= 2], key=lambda c: (-c[2], c[0]["id"]))
    picked = sorted(with_held[:8] + rest[:CFG["parts"]["C"]["items"] - len(with_held[:8])], key=lambda c: c[0]["id"])
    facts = sb.RegistryFacts()
    C = []
    for n, (s, sel, g) in enumerate(picked, 1):
        plan = reference_plan(s["sheet"], sel, lib, f, bizS[s["id"]])
        chk = sb.check_plan(plan, [x["block"] for x in sel], facts, shared)
        bad = {k: chk[k] for k in ("blocks_exist", "routes_exist", "tables_exist", "events_exist", "kinds_match",
                                   "grounding", "layout") if chk[k] < 1.0}
        if bad or chk["n_invented"]:
            raise SystemExit(f"draft reference plan for {s['id']} fails its own checks: {bad} {chk['invented'][:5]}")
        C.append({"id": f"C-{n:03d}", "part": "C", "sheet_id": s["id"], "sheet": s["sheet"],
                  "selection": [{"block": x["block"], "role": x["role"], "needs": x["needs"]} for x in sel],
                  "reference_plan": plan, "status": plan["status"],
                  "heldout_in_selection": sorted({x["block"] for x in sel} & heldout)})
    # ---- V
    vb = SRC / "valuation_bands.json"                 # decision 11: bands from dated pricing cards (sbv_bands.py)
    V = build_v(val, f, heldout, json.loads(vb.read_text(encoding="utf-8"))["items"] if vb.exists() else None)

    # ---- A and X (16 Dec, Q99): verified task and case sources
    A, A_left = build_verified("sba", heldout)
    X, X_left = build_verified("sbx", heldout)

    # ---- validate and write
    errs = [e for it in K + S + E + C + V + A + X for e in sb.validate_item(it)]
    if errs:
        raise SystemExit("schema errors:\n  " + "\n  ".join(errs[:40]))
    ids = [it["id"] for it in K + S + E + C + V + A + X]
    assert len(ids) == len(set(ids)), "duplicate item ids"
    items_dir = sb.ITEMS
    hashes = {p: write_jsonl(items_dir / f"{p}.jsonl", rows) for p, rows in
              (("K", K), ("S", S), ("E", E), ("C", C), ("V", V), ("A", A), ("X", X))}
    # decontamination input: every text of every item, one field per row
    dec = []
    for it in K:
        dec.append({"item": it["id"], "part": "K", "field": "question", "text": it["question"]})
        for k, v in (it["options"] or {}).items():
            dec.append({"item": it["id"], "part": "K", "field": f"option_{k}", "text": v})
    for it in S + E + C:
        dec.append({"item": it["id"], "part": it["part"], "field": "sheet", "text": sb.render_sheet(it["sheet"])})
        for t in it["sheet"]["traps"]:
            dec.append({"item": it["id"], "part": it["part"], "field": f"trap_{t['id']}", "text": t["should_find"]})
    for it in E:
        dec.append({"item": it["id"], "part": "E", "field": "persona", "text": it["owner"]["persona"]})
        dec.append({"item": it["id"], "part": "E", "field": "opening", "text": it["owner"]["opening"]})
    for it in C:
        dec.append({"item": it["id"], "part": "C", "field": "reference_plan",
                    "text": json.dumps(it["reference_plan"], ensure_ascii=False)})
    for it in V:
        dec.append({"item": it["id"], "part": "V", "field": "question", "text": it["question"]})
    for it in A:                    # the block's own files are training data on purpose; the task's texts are not
        dec.append({"item": it["id"], "part": "A", "field": "change_request", "text": it["change_request"]})
        dec.append({"item": it["id"], "part": "A", "field": "hidden_tests", "text": it["hidden_tests"]})
        for pth, txt in sorted(it["reference"].items()):   # only what the reference adds: the rest is the snapshot,
            dec.append({"item": it["id"], "part": "A", "field": f"reference_change:{pth}",   # the block's own code
                        "text": reference_change(it["files"].get(pth), txt)})
    for it in X:
        dec.append({"item": it["id"], "part": "X", "field": "sheet", "text": "\n".join(
            [it["sheet"].get("business") or ""] + [r["text"] for r in it["sheet"]["requirements"]])})
        for fld in ("suite_case", "acceptance_tests"):
            dec.append({"item": it["id"], "part": "X", "field": fld, "text": it[fld]})
        for pth, txt in sorted(it["reference"].items()):
            dec.append({"item": it["id"], "part": "X", "field": f"reference:{pth}", "text": txt})
    dec_sha = write_jsonl(WORK / "decontam" / "sbbench_texts.jsonl", dec)
    # frontier export: public parts only
    pub_blocks = sorted(b for b in f.blocks if b.startswith("pub-"))
    ex = ToolExecutor(max_chars=CFG["tools"]["result_max_chars"])
    fcounts = sb.export_frontier({"K": K, "S": S, "V": V}, WORK / "exports" / "frontier", pub_blocks, ex)
    # private fixtures for the tests (good and bad replies built from the references)
    write_fixtures(K, S, C, V)
    manifest = {
        "version": CFG["version"], "seed": SEED, "status": "draft until G2", "library_status": lib.get("status", "draft"),
        "config_sha256": hashlib.sha256((KIT / "config" / "sbbench.yaml").read_bytes()).hexdigest(),
        "sources_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(SRC.glob("*.yaml"))},
        "registry": {"built": f.meta.get("built"),
                     "training_data_manifest_sha256": f.meta.get("training_data_manifest_sha256")},
        "heldout_blocks": sorted(heldout), "heldout_mismatch_with_registry": mismatch,
        "items_sha256": hashes, "decontam_sha256": dec_sha, "frontier_export_counts": fcounts,
    }
    (items_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    agg = {
        "stage": "E1", "step": "SB-Bench items (design 9.5)", "built": now(),
        "version": CFG["version"], "seed": SEED,
        "status": ("references reviewed 16 Dec by Claude Code on Stephane's delegation (not by a person); frozen at G2"
                   if lib.get("status") == "reviewed" else
                   "draft: references to be written by Stephane and an engineer before G2"),
        "library_status": lib.get("status", "draft"),
        "counts": {
            "K": {"total": len(K), **Counter(i["split"] for i in K),
                  "by_family": {s: dict(Counter(i["family"] for i in K if i["split"] == s)) for s in ("trained", "heldout")},
                  "by_format": dict(Counter(i["format"] for i in K)), "public_items": sum(i["public"] for i in K),
                  "blocks_covered": {s: len({i["block"] for i in K if i["split"] == s}) for s in ("trained", "heldout")}},
            "S": {"total": len(S), "requirements_per_sheet": _range([len(s["sheet"]["requirements"]) for s in S]),
                  "traps": len([t for s in S for t in s["sheet"]["traps"]]),
                  "sheets_with_heldout_blocks_in_reference": sum(1 for s in S if s["heldout_in_reference"]),
                  "need_kinds": dict(Counter(n["kind"] for s in S for n in s["reference"]["needs"])),
                  "reference_status": dict(Counter(s["reference"]["status"] for s in S))},
            "E": {"total": len(E), "hidden_requirements_per_sheet": _range([len(e["to_find"]["requirements"]) for e in E]),
                  "traps": sum(len(e["to_find"]["traps"]) for e in E),
                  "trap_types": dict(Counter(t["type"] for e in E for t in e["sheet"]["traps"]))},
            "C": {"total": len(C), "blocks_per_selection": _range([len(c["selection"]) for c in C]),
                  "plans_with_heldout_blocks": sum(1 for c in C if c["heldout_in_selection"]),
                  "reference_status": dict(Counter(c["reference_plan"]["status"] for c in C))},
            "V": {"total": len(V), "referenced_draft": sum(1 for v in V if v["reference"]["status"] == "draft"),
                  "needs_reference": sum(1 for v in V if v["reference"]["status"] == "needs_reference"),
                  **{f"split_{k}": n for k, n in Counter(v["split"] for v in V).items()},
                  "public_items": sum(v["public"] for v in V)},
            "A": {"total": len(A), **{f"split_{k}": n for k, n in Counter(a["split"] for a in A).items()},
                  "by_language": dict(Counter(a["language"] for a in A)),
                  "blocks_covered": {s_: len({a["block"] for a in A if a["split"] == s_}) for s_ in ("trained", "heldout")},
                  "tests_per_task": _range([a["n_tests"] for a in A]),
                  "left_out": A_left, "status": "verified in the sandbox (scripts/sba_verify.py)"},
            "X": {"total": len(X), "acceptance_tests": sum(x["n_acceptance_tests"] for x in X),
                  "tests_per_case": _range([x["n_acceptance_tests"] for x in X]),
                  "requirements_per_case": _range([len(x["sheet"]["requirements"]) for x in X]),
                  "blocks_per_case": _range([len(x["blocks_expected"]) for x in X]),
                  "cases_with_heldout_blocks": sum(1 for x in X if set(x["blocks_expected"]) & heldout),
                  "left_out": X_left, "status": "verified in the sandbox (scripts/sbx_verify.py)"},
        },
        "heldout_blocks_count": len(heldout), "heldout_mismatch_with_registry": mismatch,
        "frontier_export_counts": fcounts,
        "items_sha256": hashes, "decontam_texts_sha256": dec_sha, "decontam_rows": len(dec),
        "registry_built": f.meta.get("built"),
    }
    OUT_AGG.write_text(json.dumps(agg, indent=1) + "\n", encoding="utf-8")
    log(json.dumps(agg["counts"], indent=1))
    log("items in", items_dir, "| aggregate in", OUT_AGG)


def _range(xs):
    return {"min": min(xs), "max": max(xs), "mean": round(sum(xs) / len(xs), 1)} if xs else None


def write_fixtures(K, S, C, V):
    """Good and bad replies for private items, for harness/tests (they skip these when the file is absent)."""
    fx = {"K": [], "S": [], "C": [], "V": []}
    for it in [i for i in K if not i["public"]][:12]:
        if it["format"] == "mc":
            wrong = next(k for k in it["options"] if k != it["answer"])
            fx["K"].append({"id": it["id"], "good": f"{it['answer']}", "bad": wrong})
        else:
            fx["K"].append({"id": it["id"], "good": it["variants"][0], "bad": "no_such_thing_xyz"})
    for it in S[:5]:
        sel = [{"need": n["need"], "requirements": n["requirements"], "choice": n["preferred"] or n["accept"][0],
                "justification": "fits"} for n in it["reference"]["needs"] if n["kind"] == "block"]
        good = {"selection": sel, "gaps": [], "concerns": []}
        bad = {"selection": [{"need": "everything", "requirements": [], "choice": "SuperSuite Pro",
                              "justification": "invented"}], "gaps": [], "concerns": []}
        fx["S"].append({"id": it["id"], "good": json.dumps(good), "bad": json.dumps(bad)})
    for it in C[:5]:
        plan = {k: v for k, v in it["reference_plan"].items() if k != "status"}
        bad = json.loads(json.dumps(plan))
        bad["interfaces_used"].append({"block": it["selection"][0]["block"], "method": "POST",
                                       "path": "/api/no/such/route/xyz"})
        fx["C"].append({"id": it["id"], "good": json.dumps(plan), "bad": json.dumps(bad)})
    for it in [v for v in V if v["reference"]["status"] != "needs_reference"][:5]:
        ref = it["reference"]["band"]["low"]
        fx["V"].append({"id": it["id"], "good": json.dumps({"estimate_eur": ref, "low_eur": ref, "high_eur": ref,
                                                            "period": "per month", "reasoning": "list prices"}),
                        "bad": json.dumps({"estimate_eur": ref * 3, "low_eur": ref * 2, "high_eur": ref * 4,
                                           "period": "per month", "reasoning": "guess"})})
    p = WORK / "fixtures" / "private_fixtures.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(fx, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
