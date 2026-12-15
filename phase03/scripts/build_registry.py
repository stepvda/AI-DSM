#!/usr/bin/env python3
"""E1: the registry and code graph of the catalogue (design 7.4, steps P3 and P4), as one SQLite database.

    ~/AIDSM-SWB1/env/bin/python scripts/build_registry.py

Input: the training data (training_data/*/S*/chunks.jsonl and every block's block_card.json), never the raw
repositories, so the registry holds exactly the cleaned and redacted material the model is trained on.
Output: ~/AIDSM-SWB1/registry/registry.sqlite (work root, not in git) and aggregate counts only in
results/E1_registry.json.

Tables:
- blocks: one row per block (card skeleton from P5, name, one-line purpose, repository, split);
- pieces + pieces_fts: every piece with its header and text, and an FTS5 keyword index (bm25);
- files: one row per source file (repository, path, block, kind, pieces, tokens, commit, licence);
- interfaces: HTTP routes found in code (method, path, file, block), normalised by btd.resolve_route (query strings
  cut, template parameters as ":name", FastAPI router prefixes; prefix_resolved = 1 when a template base was replaced
  by the repository's constant or a mount prefix (include_router) was added). Prefixes given by a variable or a table,
  and Fastify or Express mounts (app.register(..., {prefix}), app.use(prefix, router)), are not resolved yet;
- entities: database tables (created or altered) with columns where the migration lists them, and the block
  of the migration; entity_uses: which file and block reads or writes each known table;
- events: job and event names with the role of each file (produces, consumes, declares);
- imports: every import statement of a code or test file, resolved to a file of the catalogue where possible;
- file_edges and block_edges: the code graph, by imports (and test-to-code links), shared tables and jobs;
- routing_suspects: files whose resolved imports point mostly at one other application block (P3 check of the
  block routing of build_training_data.py).

The query tools (search_blocks, get_card, get_interface, get_code, check_fit, related) are in registry_tools.py.
TODO (GPU lane, after E0): a small open-weight embedding model (about 0.6B parameters, design 7.4) over
pieces.header + pieces.text, stored in a `piece_vectors` table, for the hybrid keyword + vector search.
"""
import argparse
import datetime as dt
import hashlib
import json
import posixpath
import re
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_training_data as btd  # noqa: E402  (same regexes as the S02 derived inventory)

KIT = btd.KIT
DATA = btd.OUT
REG_DIR = btd.WORK / "registry"
DB = REG_DIR / "registry.sqlite"
OUT_AGG = KIT / "results" / "E1_registry.json"

SHARED_BLOCKS = {"ovm-platform", "ovm-suite-framework", "ovm-editor-core", "ovm-ai-assistant", "ovm-api-connector",
                 "ovm-migration"}
CODE_KINDS = {"code", "test", "text asset"}
JS_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
TRY_EXT = ["", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".d.ts", "/index.ts", "/index.tsx", "/index.js",
           "/index.jsx", "/index.mjs"]
PY_IMPORT = re.compile(r"^\s*(?:from\s+(\.*[\w.]*)\s+import\s+([\w*, ()]+)|import\s+([\w.]+(?:\s*,\s*[\w.]+)*))", re.M)
JS_IMPORT = re.compile(r"(?:^|\n)\s*(?:import\b[^'\"`;]*?\bfrom\s*|import\s*|export\b[^'\"`;]*?\bfrom\s*)['\"]([^'\"\n]+)['\"]"
                       r"|\brequire\(\s*['\"]([^'\"\n]+)['\"]\s*\)|\bimport\(\s*['\"]([^'\"\n]+)['\"]\s*\)")
KYSELY_USE = re.compile(r"\.(selectFrom|insertInto|updateTable|deleteFrom|innerJoin|leftJoin|rightJoin|fullJoin|"
                        r"replaceInto|mergeInto)\(\s*['\"](\w+)(?:\s+as\s+\w+)?['\"]")
SQL_USE = re.compile(r"(?i)\b(from|join|into|update)\s+[\"`]?([a-z_][a-z0-9_]*)")
JOB_CALL = re.compile(r"\b(?:boss|pgBoss|bus|queue|jobs?|this\.boss|this\.bus)\.(send|sendAfter|sendSingleton|sendThrottled|"
                      r"sendDebounced|insert|schedule|publish|work|subscribe|createQueue)\(\s*['\"]([\w.:-]+)['\"]")
EVENT_CALL = re.compile(r"\b(emit|dispatch|on|once|addListener)\(\s*['\"]([a-z][\w-]*[.:][\w.:-]+)['\"]")
ROLE = {"work": "consumes", "subscribe": "consumes", "on": "consumes", "once": "consumes", "addListener": "consumes",
        "createQueue": "declares"}
PREAMBLE = re.compile(r"\A(?://|#|--) imports of this file:\n(.*?)\n(?://|#|--) \.\.\.\n", re.S)

SCHEMA = """
create table meta(key text primary key, value text);
create table blocks(id text primary key, name text, one_line text, repo text, split text, shared int, card_json text);
create table pieces(id text primary key, block text, family text, format text, kind text, repo text, path text,
                    lines text, commit_id text, licence text, header text, text text, tokens int, split text,
                    sha256 text, near_dup_of text);
create virtual table pieces_fts using fts5(header, text, content='pieces', content_rowid='rowid',
                                            tokenize='unicode61 remove_diacritics 2');
create table files(key text primary key, repo text, path text, block text, kind text, ext text, pieces int, tokens int,
                   commit_id text, licence text);
create table interfaces(block text, method text, path text, file text, repo text, prefix_resolved int default 0);
create table entities(name text, block text, file text, repo text, op text, columns_json text);
create table entity_uses(entity text, block text, file text, repo text, op text, n int);
create table events(name text, kind text, role text, block text, file text, repo text, n int);
create table imports(src text, spec text, target text, target_block text, external_pkg text, resolved int);
create table file_edges(src text, dst text, kind text);
create table block_edges(src text, dst text, kind text, weight int, primary key(src, dst, kind));
create table routing_suspects(file text, assigned_block text, imports_block text, share real, n int);
create index i_pieces_path on pieces(repo, path);
create index i_pieces_block on pieces(block, family);
create index i_files_block on files(block);
create index i_if_block on interfaces(block);
create index i_ent_name on entities(name);
create index i_use_ent on entity_uses(entity);
create index i_ev_name on events(name);
create index i_imp_src on imports(src);
create index i_fe on file_edges(src, dst);
"""


def lines_start(lines):
    m = re.match(r"(\d+)", lines or "")
    return int(m.group(1)) if m else 0


def load():
    near = {}
    nd = DATA / "_meta" / "near_duplicates.jsonl"
    if nd.exists():
        for line in nd.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            near[r["id"]] = r["kept_id"]
    pieces = []
    for f in sorted(DATA.glob("*/S*/chunks.jsonl")):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                r["near_dup_of"] = near.get(r["id"])
                pieces.append(r)
    cards = {}
    for f in sorted(DATA.glob("*/block_card.json")):
        c = json.loads(f.read_text(encoding="utf-8"))
        cards[c["id"]] = c
    return pieces, cards


def imports_of(text, ext):
    """Import specifiers of a piece: from its 'imports of this file' preamble and its body."""
    out = []
    if ext == ".py":
        for m in PY_IMPORT.finditer(text):
            if m.group(1) is not None:
                mod = m.group(1)
                names = [n.strip(" ()") for n in m.group(2).split(",") if n.strip(" ()")]
                out.append(("py", mod, names))
            else:
                for mod in m.group(3).split(","):
                    out.append(("py", mod.strip(), []))
    elif ext in JS_EXT or ext in (".vue", ".svelte"):
        for m in JS_IMPORT.finditer(text):
            spec = m.group(1) or m.group(2) or m.group(3)
            if spec:
                out.append(("js", spec, []))
    return out


class Resolver:
    def __init__(self, files):
        self.by_repo = defaultdict(set)
        for repo, path in files:
            self.by_repo[repo].add(path)
        self.py_index = defaultdict(lambda: defaultdict(list))   # repo -> dotted-suffix -> paths
        for repo, paths in self.by_repo.items():
            for p in paths:
                if p.endswith(".py"):
                    mod = p[:-3].replace("/", ".")
                    if mod.endswith(".__init__"):
                        mod = mod[:-9]
                    parts = mod.split(".")
                    for i in range(len(parts)):
                        self.py_index[repo][".".join(parts[i:])].append(p)
        self.workspace = defaultdict(dict)                         # repo -> package name -> directory
        for repo, paths in self.by_repo.items():
            for p in paths:
                m = re.match(r"(packages/([\w-]+))/", p)
                if m:
                    self.workspace[repo].setdefault(f"@ovm/{m.group(2)}", m.group(1))

    def _try(self, repo, base):
        base = posixpath.normpath(base)
        paths = self.by_repo[repo]
        stem = re.sub(r"\.(m|c)?jsx?$", "", base)
        for cand in [base] + [stem + e for e in TRY_EXT]:
            if cand in paths:
                return cand
        return None

    def resolve(self, repo, src, lang, spec):
        """Returns (target path or None, external package or None)."""
        d = posixpath.dirname(src)
        if lang == "py":
            if spec.startswith("."):
                dots = len(spec) - len(spec.lstrip("."))
                base = d
                for _ in range(dots - 1):
                    base = posixpath.dirname(base)
                rest = spec.lstrip(".").replace(".", "/")
                cand = posixpath.join(base, rest) if rest else base
                for c in (cand + ".py", cand + "/__init__.py"):
                    if c in self.by_repo[repo]:
                        return c, None
                return None, None
            hits = self.py_index[repo].get(spec, [])
            if hits:
                return max(hits, key=lambda h: len(posixpath.commonprefix([h, src]))), None
            return None, spec.split(".")[0]
        if spec.startswith("."):
            return self._try(repo, posixpath.join(d, spec)), None
        if spec.startswith(("@/", "~/")):
            parts = src.split("/")
            if "src" in parts:
                root = "/".join(parts[:len(parts) - 1 - parts[::-1].index("src")])
                return self._try(repo, posixpath.join(root, spec[2:])), None
            return None, None
        if spec.startswith("/"):
            return self._try(repo, spec.lstrip("/")), None
        pkg = "/".join(spec.split("/")[:2]) if spec.startswith("@") else spec.split("/")[0]
        if pkg in self.workspace[repo]:
            root = self.workspace[repo][pkg]
            sub = spec[len(pkg):].lstrip("/")
            for base in ([posixpath.join(root, "src", sub), posixpath.join(root, sub)] if sub else
                         [posixpath.join(root, "src", "index"), posixpath.join(root, "index")]):
                t = self._try(repo, base)
                if t:
                    return t, None
            return None, None
        return None, pkg


def main():
    # no options; the parser is here so that --help prints the usage instead of rebuilding (15 Dec 19:12)
    argparse.ArgumentParser(description="Build the registry and code graph from the training data (overwrites "
                            "~/AIDSM-SWB1/registry/registry.sqlite; set the old one aside first).").parse_args()
    t0 = time.time()
    pieces, cards = load()
    REG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DB.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.executescript(SCHEMA)

    # ---------------------------------------------------------------- blocks and pieces
    for bid, c in sorted(cards.items()):
        con.execute("insert into blocks values(?,?,?,?,?,?,?)",
                    (bid, c.get("name"), c.get("one_line"), c.get("repo"), c.get("split"),
                     int(bid in SHARED_BLOCKS), json.dumps(c, ensure_ascii=False)))
    rows = []
    for r in pieces:
        s = r["source"]
        rows.append((r["id"], r["block"], r["family"], r.get("format"), r["kind"], s.get("repo"), s.get("path"),
                     s.get("lines"), s.get("commit"), s.get("licence"), r.get("header"), r["text"], r.get("tokens", 0),
                     r.get("split"), r.get("sha256"), r["near_dup_of"]))
    con.executemany("insert into pieces values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.execute("insert into pieces_fts(pieces_fts) values('rebuild')")
    t_fts = time.time() - t0

    # ---------------------------------------------------------------- files (code, tests, text assets)
    by_file = defaultdict(list)
    for r in pieces:
        if r["family"] == "S07" and r["kind"] in CODE_KINDS and r["source"].get("path"):
            by_file[(r["source"]["repo"], r["source"]["path"])].append(r)
    file_block, file_kind = {}, {}
    for key, rs in by_file.items():
        blk = Counter(r["block"] for r in rs).most_common(1)[0][0]
        kinds = Counter(r["kind"] for r in rs).most_common(1)[0][0]
        file_block[key] = blk
        file_kind[key] = kinds
        s = rs[0]["source"]
        con.execute("insert into files values(?,?,?,?,?,?,?,?,?,?)",
                    (f"{key[0]}:{key[1]}", key[0], key[1], blk, kinds, posixpath.splitext(key[1])[1].lower(), len(rs),
                     sum(r.get("tokens", 0) for r in rs), s.get("commit"), s.get("licence")))

    # ---------------------------------------------------------------- interfaces, entities, events
    defined = defaultdict(set)                     # entity -> blocks that create or alter it
    file_text = {}
    for key, rs in by_file.items():
        rs = sorted(rs, key=lambda r: lines_start(r["source"].get("lines")))
        file_text[key] = "\n".join(r["text"] for r in rs)
    const_seen = defaultdict(lambda: defaultdict(set))       # repo -> NAME -> literal paths (template bases, Q31)
    mounts_seen, router_files, reexports = defaultdict(list), defaultdict(set), defaultdict(dict)  # FastAPI mounts
    for (repo, path), text in file_text.items():
        btd.add_path_constants(const_seen[repo], text)
        if file_kind.get((repo, path)) != "test":
            if "include_router" in text:
                mounts_seen[repo] += btd.fastapi_mounts(text)
            if "APIRouter" in text and btd.APIROUTER_RX.search(text):
                router_files[repo].add(path)
            reexports[repo].update(btd.package_reexports(path, text))
    consts = {r: btd.unique_constants(v) for r, v in const_seen.items()}
    mounts = {r: btd.mount_map(mounts_seen[r], router_files[r], reexports[r]) for r in router_files}
    for (repo, path), text in file_text.items():
        blk = file_block[(repo, path)]
        fkey = f"{repo}:{path}"
        routes, tables, _ = btd.parse_interfaces(text)
        found = {}
        for method, rpath in sorted(set(routes)):
            rp, ok = btd.resolve_route(rpath, consts.get(repo, {}))
            if rp is not None and path in mounts.get(repo, {}) and rp.startswith("/"):
                rp, ok = btd.join_prefix(mounts[repo][path], rp), True
            if rp is not None:
                found[(method, rp)] = max(found.get((method, rp), 0), int(ok))
        for (method, rp), ok in sorted(found.items()):
            con.execute("insert into interfaces(block, method, path, file, repo, prefix_resolved) values(?,?,?,?,?,?)",
                        (blk, method, rp, fkey, repo, ok))
        creates = {m.group(1) for rx in (btd.SQLT_RX, btd.PYT_RX) for m in rx.finditer(text)}
        creates |= {m.group(1) for m in re.finditer(r"\bcreateTable\(\s*['\"](\w+)['\"]", text)}
        for t, cols in tables.items():
            op = "create" if t in creates else "alter"
            con.execute("insert into entities values(?,?,?,?,?,?)", (t, blk, fkey, repo, op, json.dumps(cols)))
            defined[(repo, t)].add(blk)
        ev = Counter()
        for m in JOB_CALL.finditer(text):
            ev[(m.group(2), "job", ROLE.get(m.group(1), "produces"))] += 1
        for m in EVENT_CALL.finditer(text):
            ev[(m.group(2), "event", ROLE.get(m.group(1), "produces"))] += 1
        for (name, kind, role), n in ev.items():
            con.execute("insert into events values(?,?,?,?,?,?,?)", (name, kind, role, blk, fkey, repo, n))
    known = defaultdict(set)
    for repo, t in defined:
        known[repo].add(t)
    for (repo, path), text in file_text.items():
        blk = file_block[(repo, path)]
        uses = Counter()
        for m in KYSELY_USE.finditer(text):
            if m.group(2) in known[repo]:
                uses[(m.group(2), "read" if m.group(1) in ("selectFrom",) or "Join" in m.group(1) else "write")] += 1
        for line in text.splitlines():
            if re.match(r"\s*(import|export)\b|\s*(//|\*|/\*|#)", line) or "require(" in line:
                continue
            for m in SQL_USE.finditer(line):
                if m.group(2) in known[repo]:
                    uses[(m.group(2), "read" if m.group(1).lower() in ("from", "join") else "write")] += 1
        for (t, op), n in uses.items():
            con.execute("insert into entity_uses values(?,?,?,?,?,?)", (t, blk, f"{repo}:{path}", repo, op, n))

    # ---------------------------------------------------------------- imports and the code graph
    res = Resolver(by_file.keys())
    edges = set()
    imp_rows = []
    for (repo, path), rs in by_file.items():
        ext = posixpath.splitext(path)[1].lower()
        specs = set()
        for r in rs:
            m = PREAMBLE.match(r["text"])
            if m:
                for lang, spec, _ in imports_of(m.group(1), ext):
                    specs.add((lang, spec))
            for lang, spec, _ in imports_of(r["text"], ext):
                specs.add((lang, spec))
        src = f"{repo}:{path}"
        for lang, spec in sorted(specs):
            target, pkg = res.resolve(repo, path, lang, spec)
            tkey = f"{repo}:{target}" if target else None
            tblk = file_block.get((repo, target)) if target else None
            imp_rows.append((src, spec, tkey, tblk, pkg, int(target is not None)))
            if target and target != path:
                kind = "test" if rs[0]["kind"] == "test" else "import"
                edges.add((src, tkey, kind))
    con.executemany("insert into imports values(?,?,?,?,?,?)", imp_rows)
    con.executemany("insert into file_edges values(?,?,?)", sorted(edges))

    bedge = Counter()
    fb = {f"{k[0]}:{k[1]}": v for k, v in file_block.items()}
    out_by_file = defaultdict(Counter)
    for s, d, kind in edges:
        a, b = fb.get(s), fb.get(d)
        if a and b and a != b:
            bedge[(a, b, kind)] += 1
        if a and b and kind == "import":
            out_by_file[s][b] += 1
    # shared tables: a block that uses a table another block defines
    for (t, blk, fkey, repo, op, n) in con.execute("select * from entity_uses").fetchall():
        for owner in defined.get((repo, t), ()):
            if owner != blk:
                bedge[(blk, owner, "entity")] += 1
    # jobs and events: producer block -> consumer block
    prod, cons = defaultdict(set), defaultdict(set)
    for name, role, blk in con.execute("select name, role, block from events").fetchall():
        if role == "consumes":
            cons[name].add(blk)
        elif role == "produces":
            prod[name].add(blk)
    for name in set(prod) & set(cons):
        for a in prod[name]:
            for b in cons[name]:
                if a != b:
                    bedge[(a, b, "job/event")] += 1
    con.executemany("insert into block_edges values(?,?,?,?)", [(a, b, k, n) for (a, b, k), n in sorted(bedge.items())])

    # routing check: files whose imports go mostly to one other application block
    suspects = []
    for s, cnt in out_by_file.items():
        total = sum(cnt.values())
        own = fb[s]
        other, n = max(((b, n) for b, n in cnt.items() if b != own), key=lambda x: x[1], default=(None, 0))
        if other and other not in SHARED_BLOCKS and total >= 3 and n / total >= 0.8 and cnt.get(own, 0) == 0:
            suspects.append((s, own, other, round(n / total, 2), total))
    con.executemany("insert into routing_suspects values(?,?,?,?,?)", suspects)

    con.execute("insert into meta values('built', ?)", (dt.datetime.now().isoformat(timespec="seconds"),))
    manifest = DATA / "_meta" / "MANIFEST.json"
    if manifest.exists():
        con.execute("insert into meta values('training_data_manifest_sha256', ?)",
                    (hashlib.sha256(manifest.read_bytes()).hexdigest(),))
        con.execute("insert into meta values('training_data_built', ?)",    # the build, whatever P5 adds later
                    (json.loads(manifest.read_text(encoding="utf-8")).get("built"),))
    con.commit()
    con.execute("vacuum")
    con.close()
    tmp.replace(DB)

    # ---------------------------------------------------------------- aggregates (no text, no paths)
    con = sqlite3.connect(DB)
    q = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    imp_total = q("select count(*) from imports")
    internal = q("select count(*) from imports where external_pkg is null")
    agg = {
        "stage": "E1", "step": "registry and code graph (design 7.4; P3, P4)",
        "built": dt.datetime.now().isoformat(timespec="seconds"), "seconds": round(time.time() - t0, 1),
        "seconds_pieces_and_fts": round(t_fts, 1), "db_mb": round(DB.stat().st_size / 2**20, 1),
        "counts": {
            "blocks": q("select count(*) from blocks"), "pieces": q("select count(*) from pieces"),
            "pieces_marked_near_duplicate": q("select count(*) from pieces where near_dup_of is not null"),
            "files": q("select count(*) from files"),
            "interfaces": q("select count(*) from interfaces"),
            "interfaces_distinct": q("select count(*) from (select distinct block, method, path from interfaces)"),
            "entities": q("select count(distinct repo || ':' || name) from entities"),
            "entities_created": q("select count(distinct repo || ':' || name) from entities where op = 'create'"),
            "entity_uses": q("select count(*) from entity_uses"),
            "events": q("select count(distinct name) from events"),
            "event_rows": q("select count(*) from events"),
            "imports": imp_total, "imports_internal": internal,
            "imports_internal_resolved": q("select count(*) from imports where resolved = 1"),
            "file_edges": q("select count(*) from file_edges"),
            "block_edges": q("select count(*) from block_edges"),
            "routing_suspects": q("select count(*) from routing_suspects"),
        },
        "block_edges_by_kind": dict(con.execute("select kind, count(*) from block_edges group by kind").fetchall()),
        "per_block": {b: {"files": f, "interfaces": i, "entities": e, "events": v, "out_edges": o, "in_edges": n}
                      for b, f, i, e, v, o, n in con.execute("""
            select b.id,
              (select count(*) from files where block = b.id),
              (select count(distinct method || ' ' || path) from interfaces where block = b.id),
              (select count(distinct name) from entities where block = b.id and op = 'create'),
              (select count(distinct name) from events where block = b.id),
              (select count(*) from block_edges where src = b.id),
              (select count(*) from block_edges where dst = b.id)
            from blocks b order by b.id""").fetchall()},
        "top_external_packages": dict(con.execute("""select external_pkg, count(distinct src) from imports
            where external_pkg is not null group by external_pkg order by 2 desc limit 25""").fetchall()),
        "embeddings": "not built: GPU-lane job after E0 (TODO in build_registry.py)",
    }
    con.close()
    OUT_AGG.write_text(json.dumps(agg, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: agg[k] for k in ("seconds", "db_mb", "counts", "block_edges_by_kind")}, indent=1))


if __name__ == "__main__":
    main()
