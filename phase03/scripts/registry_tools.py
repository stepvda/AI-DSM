#!/usr/bin/env python3
"""The registry tools (design 7.2 option O3 and 7.4): read-only queries on ~/AIDSM-SWB1/registry/registry.sqlite.

    from registry_tools import Registry
    reg = Registry()
    reg.search_blocks("customers ring to rebook a visit")
    reg.get_card("ovm-desk"); reg.get_interface("ovm-desk", "tickets"); reg.get_code("apps/web/src/help/open.ts")
    reg.check_fit("ovm-desk", "ovm-contacts"); reg.related("users")

    ~/AIDSM-SWB1/env/bin/python scripts/registry_tools.py --self-test

The five tools of O3 (search_blocks, get_card, get_interface, get_code, check_fit) plus the graph tool related(entity)
of 7.4. Every result is a plain JSON-serialisable dict, as the model will receive it in tool-call examples (F9).
The database is opened read-only. search_blocks is keyword search (FTS5, bm25) only; the vector half of the hybrid
search waits for the embedding model (TODO in build_registry.py).
"""
import argparse
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

DB = Path("~/AIDSM-SWB1/registry/registry.sqlite").expanduser()
STOP = set("a an and are as at be by can do does for from has have how i in into is it its me my of on or our so "
           "that the their them then there these they this to up us was we what when where which who will with "
           "you your want need needs should would could".split())


class Registry:
    def __init__(self, path=DB):
        self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.con.row_factory = sqlite3.Row

    def _all(self, sql, *args):
        return [dict(r) for r in self.con.execute(sql, args).fetchall()]

    # ------------------------------------------------------------------ 1 search_blocks(need)
    def search_blocks(self, need, k=5, include_heldout=True, hits=400):
        words = [w for w in re.findall(r"\w+", need.lower()) if w not in STOP and len(w) > 1]
        if not words:
            return {"need": need, "blocks": [], "note": "no searchable words"}
        query = " OR ".join(f'"{w}"' for w in words)
        rows = self._all("""select p.id, p.block, p.family, p.kind, p.header from pieces_fts
                            join pieces p on p.rowid = pieces_fts.rowid
                            where pieces_fts match ? and p.near_dup_of is null
                            order by rank limit ?""", query, hits)
        blocks = {b["id"]: b for b in self._all("select id, name, one_line, split from blocks")}
        score, n, ev = Counter(), Counter(), defaultdict(list)
        for pos, r in enumerate(rows):
            if not include_heldout and blocks.get(r["block"], {}).get("split") == "heldout":
                continue
            score[r["block"]] += 1.0 / (pos + 20)              # reciprocal-rank fusion over the piece ranking
            n[r["block"]] += 1
            if len(ev[r["block"]]) < 3:
                ev[r["block"]].append({"piece": r["id"], "family": r["family"], "header": r["header"]})
        for bid, b in blocks.items():                        # the block's own name and purpose count extra
            text = f"{b['name']} {b['one_line']}".lower()
            hit = sum(1 for w in words if re.search(rf"\b{re.escape(w)}", text))
            if hit:
                score[bid] += 0.05 * hit
        out = [{"block": bid, "name": blocks[bid]["name"], "one_line": blocks[bid]["one_line"],
                "split": blocks[bid]["split"], "score": round(s, 4), "matching_pieces": n[bid], "evidence": ev[bid]}
               for bid, s in score.most_common(k) if bid in blocks]
        return {"need": need, "method": "keyword (FTS5 bm25), reciprocal-rank fusion per block", "blocks": out}

    # ------------------------------------------------------------------ 2 get_card(block)
    def get_card(self, block, max_items=40):
        b = self._all("select * from blocks where id = ?", block)
        if not b:
            return {"error": f"no block {block!r}", "known_blocks": [r["id"] for r in self._all("select id from blocks")]}
        card = json.loads(b[0]["card_json"])
        routes = self._all("select distinct method, path from interfaces where block = ? order by path, method", block)
        ents = self._all("""select name, max(columns_json) as columns from entities where block = ? and op = 'create'
                            group by name order by name""", block)
        events = self._all("select name, kind, role, sum(n) as n from events where block = ? group by name, kind, role",
                           block)
        deps = self._all("""select dst as block, kind, weight from block_edges where src = ? order by weight desc""", block)
        used_by = self._all("""select src as block, kind, weight from block_edges where dst = ? order by weight desc""",
                            block)
        pkgs = self._all("""select i.external_pkg as package, count(distinct i.src) as files from imports i
                            join files f on f.key = i.src where f.block = ? and i.external_pkg is not null
                            group by i.external_pkg order by files desc limit 15""", block)
        kinds = dict(self.con.execute("select kind, count(*) from files where block = ? group by kind", (block,)).fetchall())
        card["derived"] = {
            "note": "derived from the code graph (P3); narrative fields wait for P5",
            "files": kinds,
            "interfaces": {"count": len(routes), "sample": [f"{r['method']} {r['path']}" for r in routes[:max_items]],
                           "prefixes_resolved": False},
            "entities": [{"name": e["name"], "columns": json.loads(e["columns"] or "[]")} for e in ents[:max_items]],
            "entities_count": len(ents),
            "events": events[:max_items],
            "depends_on": deps[:max_items], "used_by": used_by[:max_items],
            "external_packages": pkgs,
        }
        return card

    # ------------------------------------------------------------------ 3 get_interface(block, name)
    def get_interface(self, block, name, limit=25):
        m = re.match(r"^\s*(GET|POST|PUT|PATCH|DELETE)\s+(\S+)", name, re.I)
        method, needle = (m.group(1).upper(), m.group(2)) if m else (None, name.strip())
        sql = "select method, path, file from interfaces where block = ? and lower(path) like ?"
        args = [block, f"%{needle.lower()}%"]
        if method:
            sql += " and method = ?"
            args.append(method)
        routes = self._all(sql + " order by length(path), path limit ?", *args, limit)
        ents = self._all("""select name, op, file, columns_json from entities where block = ? and lower(name) like ?""",
                         block, f"%{needle.lower()}%")
        evs = self._all("select distinct name, kind, role, file from events where block = ? and lower(name) like ?",
                        block, f"%{needle.lower()}%")
        for e in ents:
            e["columns"] = json.loads(e.pop("columns_json") or "[]")
        return {"block": block, "query": name, "routes": routes, "entities": ents, "events": evs,
                "found": bool(routes or ents or evs),
                "note": "route paths are as registered in their file; router prefixes are not resolved yet"}

    # ------------------------------------------------------------------ 4 get_code(path)
    def get_code(self, path, repo=None, max_chars=40000):
        cand = self._all("select key, repo, path, block, kind, commit_id, licence from files where path = ?"
                         + (" and repo = ?" if repo else ""), *([path, repo] if repo else [path]))
        if not cand:
            cand = self._all("select key, repo, path, block, kind, commit_id, licence from files where path like ? limit 10",
                             f"%{path}")
        if not cand:
            return {"error": f"no file matching {path!r} in the catalogue"}
        if len(cand) > 1:
            return {"ambiguous": [c["key"] for c in cand]}
        f = cand[0]
        pieces = self._all("""select id, lines, text from pieces where repo = ? and path = ? and family = 'S07'""",
                           f["repo"], f["path"])
        pieces.sort(key=lambda p: int(re.match(r"(\d+)", p["lines"] or "0").group(1)))
        out, used = [], 0
        for p in pieces:
            if used + len(p["text"]) > max_chars:
                out.append({"truncated": True})
                break
            out.append({"piece": p["id"], "lines": p["lines"], "text": p["text"]})
            used += len(p["text"])
        return {"file": f["key"], "block": f["block"], "kind": f["kind"], "commit": f["commit_id"],
                "licence": f["licence"], "pieces": out,
                "note": "cleaned text as trained on (secrets and personal addresses redacted)"}

    # ------------------------------------------------------------------ 5 check_fit(a, b)
    def check_fit(self, a, b, examples=5):
        def direct(x, y):
            return self._all("select kind, weight from block_edges where src = ? and dst = ?", x, y)

        def import_examples(x, y):
            return self._all("""select e.src, e.dst from file_edges e join files s on s.key = e.src
                                join files d on d.key = e.dst where s.block = ? and d.block = ? and e.kind = 'import'
                                limit ?""", x, y, examples)

        def entities_owned_used(owner, user):
            return [r["entity"] for r in self._all("""select distinct u.entity from entity_uses u
                       join entities e on e.name = u.entity and e.repo = u.repo and e.op = 'create'
                       where e.block = ? and u.block = ?""", owner, user)]

        shared_tables = [r["entity"] for r in self._all("""select entity from entity_uses where block in (?, ?)
                            group by entity having count(distinct block) = 2""", a, b)]
        prod_cons = self._all("""select p.name, p.block as producer, c.block as consumer from events p join events c
                                 on p.name = c.name and p.role = 'produces' and c.role = 'consumes'
                                 where (p.block = ? and c.block = ?) or (p.block = ? and c.block = ?)
                                 group by p.name, p.block, c.block""", a, b, b, a)
        deps_a = {r["dst"] for r in self._all("select dst from block_edges where src = ?", a)}
        deps_b = {r["dst"] for r in self._all("select dst from block_edges where src = ?", b)}
        common = sorted((deps_a & deps_b) - {a, b})
        ab, ba = direct(a, b), direct(b, a)
        if ab or ba or prod_cons:
            verdict = "connected in the code"
        elif shared_tables or common:
            verdict = "no direct link; they share tables or common blocks (shared studs)"
        else:
            verdict = "no evidence in the code; fit must be checked from the cards"
        return {"a": a, "b": b, "verdict": verdict,
                "a_to_b": ab, "b_to_a": ba,
                "import_examples": import_examples(a, b) + import_examples(b, a),
                "tables_of_b_used_by_a": entities_owned_used(b, a), "tables_of_a_used_by_b": entities_owned_used(a, b),
                "tables_used_by_both": shared_tables,
                "jobs_and_events": prod_cons, "common_dependencies": common,
                "note": "evidence from the code graph only; absence of evidence is not incompatibility"}

    # ------------------------------------------------------------------ graph tool: related(entity)
    def related(self, entity):
        defs = self._all("select block, file, op, columns_json from entities where name = ?", entity)
        uses = self._all("""select block, op, count(*) as files, sum(n) as mentions from entity_uses where entity = ?
                            group by block, op order by mentions desc""", entity)
        for d in defs:
            d["columns"] = json.loads(d.pop("columns_json") or "[]")
        if not defs and not uses:
            close = [r["name"] for r in self._all("select distinct name from entities where name like ? limit 10",
                                                  f"%{entity}%")]
            return {"entity": entity, "error": "unknown entity", "similar": close}
        return {"entity": entity, "defined_in": defs, "used_by": uses,
                "blocks": sorted({d["block"] for d in defs} | {u["block"] for u in uses})}


def self_test():
    reg = Registry()
    ok = True

    def check(name, cond, info):
        nonlocal ok
        ok &= bool(cond)
        print(("PASS" if cond else "FAIL"), name, "-", info)

    r = reg.search_blocks("service desk tickets with SLA timers and escalation")
    top = [b["block"] for b in r["blocks"]]
    check("search_blocks finds Desk in the top 3", "ovm-desk" in top[:3], top)
    r = reg.search_blocks("invoices and expenses for a small business")
    check("search_blocks returns blocks for a business need", len(r["blocks"]) > 0, [b["block"] for b in r["blocks"]])
    c = reg.get_card("ovm-desk")
    check("get_card(ovm-desk) has interfaces and entities",
          c["derived"]["interfaces"]["count"] > 0 and c["derived"]["entities_count"] > 0,
          {"interfaces": c["derived"]["interfaces"]["count"], "entities": c["derived"]["entities_count"],
           "depends_on": len(c["derived"]["depends_on"])})
    check("get_card(unknown) reports the error", "error" in reg.get_card("no-such-block"), "error")
    i = reg.get_interface("ovm-desk", "ticket")
    check("get_interface(ovm-desk, ticket) finds routes", len(i["routes"]) > 0, len(i["routes"]))
    f = reg.con.execute("select path from files where block = 'ovm-desk' and kind = 'code' limit 1").fetchone()[0]
    g = reg.get_code(f)
    check("get_code returns the pieces of a file", g.get("pieces") and g["block"] == "ovm-desk", len(g.get("pieces", [])))
    fit = reg.check_fit("ovm-desk", "ovm-contacts")
    check("check_fit(ovm-desk, ovm-contacts) answers", "verdict" in fit, fit["verdict"])
    fit2 = reg.check_fit("ovm-financial", "ovm-organizer")
    check("check_fit(financial, organizer) sees the import link", fit2["a_to_b"] != [], fit2["verdict"])
    rel = reg.related("users")
    check("related(users) lists defining and using blocks", rel.get("defined_in") and len(rel["blocks"]) > 1,
          len(rel.get("blocks", [])))
    check("related(unknown) reports the error", "error" in reg.related("no_such_table_xyz"), "error")
    print("SELF-TEST", "PASSED" if ok else "FAILED")
    return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    ap.print_help()
