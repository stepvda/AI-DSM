#!/usr/bin/env python3
"""P5 knowledge-stage derivations by the teacher (harness/p5.py; config/knowledge_generation.yaml; runbook Q89).

    ~/AIDSM-SWB1/env/bin/python scripts/p5_derive.py --stage {plan,cards,facts,f2,f10,all} --teacher KEY
                                                     [--blocks a,b] [--limit N] [--smoke] [--report-only]

Stages, in order: cards (every block's narrative fields, held-out blocks too), facts (program-made, trained blocks
only), f2 (catalogue questions per fact), f10 (abstention: invented interfaces and requests that need one more piece
of information). `all` runs the four with one teacher load. `plan` needs no model: it counts what a full run would
make. Resumable: an item accepted or out of attempts is never sent again.

The teacher is runbook decision 7. Until config/knowledge_generation.yaml names it (teacher.model), only --smoke runs
are allowed: their output goes to WORK/smoke/knowledge_data and WORK/smoke/results, never to the training data. Real
runs write to WORK/knowledge_data/<version>/<teacher>/<protocol version>/: cards/<block>.json, facts/<block>.jsonl, rows/F2|F10/<block>
.jsonl, raw_<stage>.jsonl (every attempt with the teacher's text), jobs.jsonl and MANIFEST.json. The report
(results/P5_knowledge_<teacher>_<protocol version>.json) holds counts and timings only. The rows join the training data at the G1a
rebuild (config `install`), not here.
"""
import argparse
import json
import os
import sqlite3
import sys
import time
from collections import Counter
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
if "--smoke" in sys.argv:
    os.environ["AIDSM_SMOKE"] = "1"                 # before harness.common is imported: results go to WORK/smoke

from harness.common import RESULTS, SMOKE, WORK, jdump, jl_read, now, release, setup_env, sha256_file, sha256_text  # noqa: E402
from harness import p5 as P  # noqa: E402

K = P.KCFG
REGISTRY = WORK / "registry" / "registry.sqlite"
OUT_BASE = (WORK / "smoke" if SMOKE else WORK) / K["work_dir"] / K["version"]
OUT_ROOT = OUT_BASE                                 # + the teacher's key, set in main(): one folder per teacher


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def write_keep(path, text):
    """Write a derived file in the work root; an earlier, different version is set aside, never deleted (rule 8; as
    scripts/xstest_judge.py)."""
    path = Path(path)
    if path.exists():
        if path.read_text(encoding="utf-8") == text:
            return
        aside = path.parent / "_set_aside" / f"{path.stem}.{time.strftime('%Y%m%d-%H%M%S')}{path.suffix}"
        aside.parent.mkdir(parents=True, exist_ok=True)
        path.rename(aside)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def jsonl(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


# ------------------------------------------------------------------------------------------------ registry
class Reg:
    """Read-only views of the registry that P5 needs."""

    def __init__(self, path=REGISTRY):
        self.con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        self.con.row_factory = sqlite3.Row
        self.sha256 = sha256_file(path)

    def q(self, sql, *a):
        return [dict(r) for r in self.con.execute(sql, a).fetchall()]

    def blocks(self):
        return {r["id"]: r for r in self.q("SELECT id, name, one_line, split, card_json FROM blocks ORDER BY id")}

    def info(self, b, row):
        ents = {}
        for e in self.q("SELECT name, columns_json FROM entities WHERE block=? ORDER BY name", b):
            if not P.is_table_name(e["name"]):           # parser noise until the rebuild ('does', 'IF')
                continue
            cols = json.loads(e["columns_json"] or "[]")
            if e["name"] not in ents or (cols and not ents[e["name"]]["columns"]):
                ents[e["name"]] = {"name": e["name"], "columns": cols}
        return {"id": b, "name": row["name"], "one_line": row["one_line"], "split": row["split"],
                "interfaces": [(r["method"], r["path"], r["file"]) for r in self.q(
                    "SELECT i.method, i.path, i.file FROM interfaces i LEFT JOIN files f ON f.key = i.file WHERE i.block=? "
                    "AND COALESCE(f.kind, 'code') != 'test' ORDER BY i.path, i.method", b)],
                "test_routes_dropped": self.q("SELECT COUNT(*) AS n FROM interfaces i JOIN files f ON f.key = i.file "
                                              "WHERE i.block=? AND f.kind = 'test'", b)[0]["n"],
                "entities": list(ents.values()),
                "events": self.q("SELECT name, kind, role FROM events WHERE block=? ORDER BY kind, name", b),
                "depends_on": self.q("SELECT dst AS block, kind, weight FROM block_edges WHERE src=? ORDER BY weight DESC", b)}

    def doc_pieces(self, b):
        return self.q("SELECT family, kind, path, header, text FROM pieces WHERE block=? AND family IN ('S01','S02','S03') "
                      "AND near_dup_of IS NULL ORDER BY id", b)

    def code_paths(self, b, n):
        return [r["path"] for r in self.q("SELECT path FROM files WHERE block=? AND kind='code' ORDER BY tokens DESC, path "
                                          "LIMIT ?", b, n)]

    def code_texts(self, b):
        return [r["text"] for r in self.q("SELECT text FROM pieces WHERE block=? AND family='S07'", b)]

    def all_route_paths(self):
        """Every path of every block, held-out blocks and test files included: an invented interface must be none."""
        return {r["path"] for r in self.q("SELECT DISTINCT path FROM interfaces") if str(r["path"]).startswith("/")}


def heldout(reg_blocks):
    from harness.formats import heldout_blocks
    return heldout_blocks() | {b for b, r in reg_blocks.items() if "held" in str(r["split"])}


# ------------------------------------------------------------------------------------------------ teacher
def teacher_spec(key):
    cands = K["teacher"]["candidates"]
    if key not in cands:
        sys.exit(f"teacher {key} is not a candidate in config/knowledge_generation.yaml")
    if not SMOKE and K["teacher"]["model"] != key:
        sys.exit("the teacher is runbook decision 7: until config/knowledge_generation.yaml sets teacher.model to "
                 f"{key}, only --smoke runs are allowed")
    spec = dict(cands[key])
    path = WORK / spec["path"]
    if not path.exists():
        sys.exit(f"teacher {key} not found at {path}")
    import yaml
    judges = yaml.safe_load((KIT / "config" / "syc2_instruments.yaml").read_text(encoding="utf-8"))["judges"]
    if key in judges:
        spec.update({"hf_id": judges[key]["id"], "revision": judges[key]["revision"]})
    return spec, path


def load_teacher(key):
    import mlx.core as mx
    from mlx_lm import load
    from harness.generate import _generate
    spec, path = teacher_spec(key)
    cfg = {"fix_mistral_regex": True} if spec.get("family") == "mistral" else None
    model, tok = load(str(path), tokenizer_config=cfg)

    def gen(prompts, seed):
        mx.random.seed(seed)
        return _generate(model, tok, spec["model_key"], prompts, batch=K["teacher"]["batch"],
                         token_budget=K["teacher"]["token_budget"])
    return gen, spec


# ------------------------------------------------------------------------------------------------ stages
def accepted(stage):
    return {k: res for k, (res, _) in P.outcomes(OUT_ROOT / f"raw_{stage}.jsonl").items() if res is not None}


def stage_cards(ctx, gen, guard):
    items = []
    for b in ctx["blocks"]:
        info = ctx["info"][b]
        ev = P.card_evidence(info, ctx["reg"].doc_pieces(b), ctx["reg"].code_paths(b, K["cards"]["evidence"]["code_paths"]))
        items.append({"key": b, "info": info, "evidence": ev})

    def check(it, text):
        fields, why, drop = P.check_card(text, it["info"], it["evidence"])
        return ({"fields": fields, "dropped": dict(drop)} if fields else None), why
    job = P.run_items(items, lambda it: P.card_prompt(it["info"], it["evidence"]), check, gen,
                      OUT_ROOT / "raw_cards.jsonl", system=P.SYSTEM_CARD, max_tokens=K["cards"]["max_new_tokens"],
                      greedy_first=K["cards"]["greedy_first"], guard=guard, log=log, seed=K["seed"], stage="cards")
    acc = accepted("cards")
    for it in items:
        if it["key"] in acc:
            meta = {"teacher": ctx["teacher_key"], "teacher_id": ctx["spec"].get("hf_id"),
                    "teacher_revision": ctx["spec"].get("revision"), "prompt_version": P.prompt_version(),
                    "protocol_version": P.protocol_version(),
                    "config_version": K["version"], "registry_sha256": ctx["reg"].sha256,
                    "evidence_sha256": sha256_text(it["evidence"])}
            skel = json.loads(ctx["rows"][it["key"]]["card_json"] or "{}")
            card = P.make_card(skel, it["info"], acc[it["key"]]["fields"], meta)
            write_keep(OUT_ROOT / "cards" / f"{it['key']}.json", json.dumps(card, indent=1, ensure_ascii=False) + "\n")
    return items, job


def load_card(b):
    p = OUT_ROOT / "cards" / f"{b}.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def stage_facts(ctx):
    made = {}
    for b in ctx["trained"]:
        card = load_card(b)
        if card is None:
            continue
        facts = P.facts_of(ctx["info"][b], card, K["seed"])
        write_keep(OUT_ROOT / "facts" / f"{b}.jsonl", jsonl(facts))
        made[b] = len(facts)
    return made


def source_of(ctx, stage, item):
    return {"stage": f"P5 {stage}", "teacher": ctx["teacher_key"], "teacher_id": ctx["spec"].get("hf_id"),
            "prompt_version": P.prompt_version(), "protocol_version": P.protocol_version(),
            "config_version": K["version"], "item": item}


def stage_f2(ctx, gen, guard, limit=None):
    items = []
    for b in ctx["trained"]:
        facts = jl_read(OUT_ROOT / "facts" / f"{b}.jsonl")
        for f in P.spread(facts, limit):
            items.append({"key": f"{b}:{f['id']}", "block": b, "fact": f})
    n = K["f2"]["pairs_per_fact"]

    def check(it, text):
        pairs, why, drop = P.check_pairs(text, it["fact"], ctx["info"][it["block"]])
        return ({"pairs": pairs, "dropped": dict(drop)} if pairs else None), why
    job = P.run_items(items, lambda it: P.f2_prompt(it["fact"], ctx["info"][it["block"]], n), check, gen,
                      OUT_ROOT / "raw_f2.jsonl", system=P.SYSTEM_QA, max_tokens=K["f2"]["max_new_tokens"],
                      guard=guard, log=log, seed=K["seed"], stage="f2")
    acc = accepted("f2")
    by_block = {}
    for it in items:
        if it["key"] in acc:
            f = it["fact"]
            for k, pair in enumerate(acc[it["key"]]["pairs"]):
                by_block.setdefault(it["block"], []).append(
                    P.chat_row(it["block"], "F2", f["id"], k, pair, f"catalogue question ({f['kind']})",
                               source_of(ctx, "F2", f)))
    for b, rows in by_block.items():
        write_keep(OUT_ROOT / "rows" / "F2" / f"{b}.jsonl", jsonl(rows))
    return items, job


def stage_f10(ctx, gen, guard, limit=None):
    items = []
    allp = ctx["reg"].all_route_paths()
    for b in ctx["trained"]:
        card = load_card(b)
        if card is None:
            continue
        in_code = P.code_suffixes(ctx["reg"].code_texts(b), K["f10"]["invented_suffixes"])
        its = P.invented_items(ctx["info"][b], allp, in_code, K["seed"]) + P.clarify_items(ctx["info"][b], card, K["seed"])
        items += [{"key": f"{b}:{it['id']}", "block": b, "item": it} for it in P.spread(its, limit)]

    def check(it, text):
        return P.check_f10(text, it["item"], ctx["info"][it["block"]])
    job = P.run_items(items, lambda it: P.f10_prompt(it["item"], ctx["info"][it["block"]]), check, gen,
                      OUT_ROOT / "raw_f10.jsonl", system=P.SYSTEM_QA, max_tokens=K["f10"]["max_new_tokens"],
                      guard=guard, log=log, seed=K["seed"], stage="f10")
    acc = accepted("f10")
    by_block = {}
    for it in items:
        if it["key"] in acc:
            i = it["item"]
            by_block.setdefault(it["block"], []).append(
                P.chat_row(it["block"], "F10", i["id"], 0, acc[it["key"]], f"abstention ({i['kind']})",
                           source_of(ctx, "F10", i)))
    for b, rows in by_block.items():
        write_keep(OUT_ROOT / "rows" / "F10" / f"{b}.jsonl", jsonl(rows))
    return items, job


# ------------------------------------------------------------------------------------------------ plan, manifest, report
def plan(ctx):
    """What a full run would make (no model): cards for every block, facts and F10 items for the trained blocks.
    Function facts depend on the cards; counted as the configured maximum and, in the report, at this run's mean."""
    cf = K["facts"]
    out = {"blocks": len(ctx["all_blocks"]), "heldout": len(ctx["held"]), "trained": 0, "interface_facts": 0,
           "entity_facts": 0, "invented_max": 0, "clarify": 0, "test_routes_dropped": 0, "by_block": {}}
    for b in sorted(ctx["all_blocks"]):
        if b in ctx["held"]:
            continue
        info = ctx["info"][b]
        routes = {(m, p) for m, p, *_ in info["interfaces"] if P.is_route(p)}
        n_if, n_en = min(cf["interface"], len(routes)), min(cf["entity"], len(info["entities"]))
        inv = K["f10"]["invented_interface"] if len(routes) >= 2 else 0
        out["trained"] += 1
        out["interface_facts"] += n_if
        out["entity_facts"] += n_en
        out["invented_max"] += inv
        out["clarify"] += K["f10"]["clarify"]
        out["test_routes_dropped"] += info["test_routes_dropped"]
        out["by_block"][b] = {"routes": len(routes), "interface_facts": n_if, "entity_facts": n_en}
    out["function_facts_max"] = out["trained"] * K["cards"]["limits"]["functions"][1]
    return out


def manifest(ctx):
    files = {}
    for p in sorted(OUT_ROOT.glob("cards/*.json")) + sorted(OUT_ROOT.glob("facts/*.jsonl")) + \
            sorted(OUT_ROOT.glob("rows/*/*.jsonl")):
        rows = jl_read(p) if p.suffix == ".jsonl" else None
        files[str(p.relative_to(OUT_ROOT))] = {"sha256": sha256_file(p), "rows": len(rows) if rows is not None else None,
                                               "tokens": sum(r.get("tokens", 0) for r in rows) if rows else None}
    m = {"version": K["version"], "prompt_version": P.prompt_version(), "protocol_version": P.protocol_version(),
         "teacher": ctx["teacher_key"],
         "registry_sha256": ctx["reg"].sha256, "files": files}
    write_keep(OUT_ROOT / "MANIFEST.json", json.dumps(m, indent=1) + "\n")
    return m


def report(ctx, done_items, jobs):
    out = {"time": now(), "version": K["version"], "prompt_version": P.prompt_version(),
           "protocol_version": P.protocol_version(), "teacher": ctx["teacher_key"],
           "teacher_id": ctx["spec"].get("hf_id"), "smoke": SMOKE, "blocks": ctx["blocks"], "stages": {}, "rows": {},
           "jobs": jobs}
    for stage, items in done_items.items():
        c = P.stage_counts(items, OUT_ROOT / f"raw_{stage}.jsonl")
        acc = accepted(stage)
        drops = Counter()
        for it in items:
            for k, v in ((acc.get(it["key"]) or {}).get("dropped") or {}).items():
                drops[k] += v
        if drops:
            c["dropped_within_accepted"] = dict(drops.most_common())
        out["stages"][stage] = c
    for fmt in ("F2", "F10"):
        rows = [r for p in sorted((OUT_ROOT / "rows" / fmt).glob("*.jsonl")) for r in jl_read(p)
                if r["block"] in ctx["blocks"]]
        out["rows"][fmt] = {"rows": len(rows), "tokens": sum(r["tokens"] for r in rows),
                            "by_kind": dict(Counter(r["kind"] for r in rows))}
    cards = [load_card(b) for b in ctx["blocks"]]
    cards = [c for c in cards if c]
    if cards:
        out["cards"] = {"n": len(cards), "functions_mean": round(sum(len(c["functions"]) for c in cards) / len(cards), 2),
                        "entities_mean": round(sum(len(c["entities"]) for c in cards) / len(cards), 2),
                        "empty_gaps": sum(1 for c in cards if not c["gaps"]),
                        "empty_extension_points": sum(1 for c in cards if not c["extension_points"])}
    pl = plan(ctx)
    out["plan_full_catalogue"] = {k: v for k, v in pl.items() if k != "by_block"}
    per = {}
    for j in jobs:
        if j.get("prompts"):
            s = per.setdefault(j["stage"], {"wall_s": 0.0, "prompts": 0, "gen_tokens": 0})
            s["wall_s"] += j["wall_s"]
            s["prompts"] += j["prompts"]
            s["gen_tokens"] += j["gen_tokens"]
    if per:
        fn = out.get("cards", {}).get("functions_mean") or K["cards"]["limits"]["functions"][1]
        n_items = {"cards": pl["blocks"], "f2": pl["interface_facts"] + pl["entity_facts"] + round(fn * pl["trained"]),
                   "f10": pl["invented_max"] + pl["clarify"]}
        proj = {}
        for st, s in per.items():
            sp = s["wall_s"] / s["prompts"]
            proj[st] = {"s_per_prompt": round(sp, 2), "gen_tok_per_s": round(s["gen_tokens"] / s["wall_s"], 1) if s["wall_s"] else None,
                        "items_full": n_items.get(st), "attempts_per_item": round(
                            out["stages"][st]["attempts"] / max(1, out["stages"][st]["items"]), 2),
                        }
            proj[st]["hours_full"] = round(sp * proj[st]["attempts_per_item"] * (n_items.get(st) or 0) / 3600, 2)
        proj["hours_total"] = round(sum(v["hours_full"] for k, v in proj.items() if isinstance(v, dict)), 2)
        proj["note"] = ("seconds per prompt measured in this run, times its attempts per item, times the full "
                        "catalogue's items; a small run fills its batches less, so this is likely high")
        out["projection"] = proj
    path = RESULTS / f"P5_knowledge_{ctx['teacher_key']}_{P.protocol_version()}.json"
    jdump(out, path)
    return path


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["plan", "cards", "facts", "f2", "f10", "all"])
    ap.add_argument("--teacher", default=K["teacher"]["model"])
    ap.add_argument("--blocks", default=None, help="comma-separated block ids (default: every block)")
    ap.add_argument("--limit", type=int, default=None, help="at most N facts (f2) or items (f10) per block")
    ap.add_argument("--smoke", action="store_true", help="output under WORK/smoke; required until decision 7")
    ap.add_argument("--report-only", action="store_true")
    a = ap.parse_args()
    setup_env(offline=True)
    reg = Reg()
    rows = reg.blocks()
    held = heldout(rows)
    blocks = a.blocks.split(",") if a.blocks else sorted(rows)
    unknown = [b for b in blocks if b not in rows]
    if unknown:
        sys.exit(f"unknown blocks: {unknown}")
    ctx = {"reg": reg, "rows": rows, "held": held, "all_blocks": sorted(rows), "blocks": blocks,
           "trained": [b for b in blocks if b not in held], "info": {b: reg.info(b, rows[b]) for b in rows},
           "teacher_key": a.teacher or "none", "spec": {}}
    if a.stage == "plan":
        p = plan(ctx)
        print(json.dumps({k: v for k, v in p.items() if k != "by_block"}, indent=1))
        return
    if not a.teacher:
        sys.exit("no teacher: give --teacher (decision 7 is open; with --smoke)")
    ctx["spec"], _ = teacher_spec(a.teacher)
    global OUT_ROOT
    OUT_ROOT = OUT_BASE / a.teacher / P.protocol_version()  # teachers and protocol versions never share results
    stages = ["cards", "facts", "f2", "f10"] if a.stage == "all" else [a.stage]
    log(f"P5 {K['version']} teacher {a.teacher} stages {stages} blocks {len(blocks)} (held out among them: "
        f"{len([b for b in blocks if b in held])}) out {OUT_ROOT}")
    jobs, done_items = [], {}
    gen, guard = None, None
    if not a.report_only and any(s != "facts" for s in stages):
        from harness.guard import Guard
        guard = Guard(f"P5_{a.teacher}_{'_'.join(stages)}")
        guard.__enter__()
    try:
        if guard is not None:
            gen, _ = load_teacher(a.teacher)
        for st in stages:
            t0 = now()
            if st == "facts":
                made = stage_facts(ctx)
                log(f"facts: {sum(made.values())} facts for {len(made)} blocks")
                continue
            fn = {"cards": stage_cards, "f2": stage_f2, "f10": stage_f10}[st]
            kw = {} if st == "cards" else {"limit": a.limit}
            if a.report_only:
                items, job = rebuild_items(ctx, st), {"prompts": 0, "gen_tokens": 0, "wall_s": 0}
            else:
                items, job = fn(ctx, gen, guard, **kw)
            done_items[st] = items
            jobs.append({"stage": st, "start": t0, "end": now(), **job})
            log(f"{st}: {job}")
    finally:
        if guard is not None:
            guard.__exit__(None, None, None)
            release()
    rec = {"stages": stages, "blocks": blocks, "jobs": jobs, "peak_gb": getattr(guard, "peak_gb", None),
           "pauses": len(getattr(guard, "pauses", None) or []), "wall_s_guard": getattr(guard, "wall_s", None)}
    if jobs:
        from harness.common import jl_append
        jl_append(OUT_ROOT / "jobs.jsonl", {"time": now(), **rec})
    manifest(ctx)
    log("report:", report(ctx, done_items, [dict(j, peak_gb=rec["peak_gb"]) for j in jobs]))


def rebuild_items(ctx, stage):
    """The items of a stage as they were sent (for --report-only), from the raw log's keys."""
    keys = list(P.outcomes(OUT_ROOT / f"raw_{stage}.jsonl"))
    return [{"key": k} for k in keys if k.split(":", 1)[0] in ctx["blocks"]]


if __name__ == "__main__":
    main()
