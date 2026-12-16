#!/usr/bin/env python3
"""P5 install: one P5 run's block cards and accepted F2/F10 rows join the training data (config/knowledge_generation.yaml
`install`; runbook Q89 and gate G1a).

    ~/AIDSM-SWB1/env/bin/python scripts/p5_install.py --teacher KEY [--protocol V] [--smoke] [--check-only]

Reads one run of scripts/p5_derive.py, WORK/[smoke/]knowledge_data/<version>/<teacher>/<protocol>/ (default protocol:
harness/p5.py's protocol now), and writes into the training data, WORK/training_data. With --smoke it reads the smoke
run and writes to WORK/smoke/training_data instead, which holds only what this script writes (cards, P5 rows and the
manifest, made from the real builder's cards and manifest); the real training data is then only read.
- <block>/P5_derived/chunks.jsonl: the block's F2 then F10 rows as P5 wrote them (chat rows: format F2 or F10, family
  P5, derived, split train), trained blocks only, minus the rows on the P8 skip list (below);
- <block>/block_card.json: the builder's fields (id, name, repo, split, interfaces_found, families) and the P5 card's
  fields (one_line, functions, entities, events, extension points, strengths, gaps, market and price position, the
  registry's interface and table lists, depends_on, provenance); the builder's "pending" note goes. Every block, the
  held-out ones too: the registry serves their cards at test time;
- _meta/p5_decontaminated.jsonl: the P5 rows left out because the skip list of scripts/decontaminate.py (the one
  results/E1_decontamination.json names, read as the builder reads it) flags them, with their text, so that the next
  decontamination run sees them again;
- _meta/MANIFEST.json: a "p5" section: the run, counts per format, the row files with rows, tokens and SHA-256
  (harness/formats.py row_files reads exactly these), the cards and the rows left out. A rebuild rewrites the
  manifest, so the P5 rows drop out of training until this script runs again for the new build.
Every file is written with write_keep: an earlier, different version is set aside, never deleted (rule 8). A block
that had P5 rows and has none now gets its old file set aside.

Checks, before anything is written (a real install refuses on any problem; --smoke reports them and goes on):
- gate G2 is not passed (config/training.yaml gates.g2): after G2 the training data is frozen;
- a real install only from the teacher of decision 7 (config/knowledge_generation.yaml teacher.model);
- the run is whole: every file its MANIFEST.json lists has that SHA-256, and no card or row file is unlisted;
- the run is current: its protocol is harness/p5.py's protocol now; every card's evidence, recomputed from the
  registry now, has the card's evidence_sha256; every facts file is what the program makes now from the card and the
  registry; the registry was built from this build of the training data (the builder's "built" time, or the
  manifest's SHA-256 for a registry that predates that key);
- every card's id, name and split are the builder's;
- every row: in rows/<format>/<block>.jsonl with that format and block, family P5, derived, split train, its text the
  question and answer of its messages, its sha256 that of its text, its source this run, its id unique;
- rows of held-out blocks are never installed (counted as refused).

Order around it (runbook): the rebuild with the skip list applied, scripts/build_registry.py, P5, this script,
scripts/near_duplicates.py, scripts/decontaminate.py, this script again (it applies the new skip list),
scripts/build_registry.py (the cards), the SB-Bench items, scripts/g1a_review.py sheet.

G1a corrections (runbook Q93; 16 Dec): when the review folder of this run holds corrections.json
(scripts/g1a_review.py corrections), every item it lists is removed from its card before the install, after a check
that the card's item at that field and position has the listed SHA-256, and so are the F2 rows made from a removed
function (fact fn<i>) or entity (the entity facts of that name). Each removal is listed in the manifest's p5 section.

Counts only (no text) go to results/P5_install_<teacher>_<protocol>.json (with --smoke, WORK/smoke/results).
"""
import argparse
import importlib.util
import json
import os
import sqlite3
import sys
from collections import Counter
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
if "--smoke" in sys.argv:
    os.environ["AIDSM_SMOKE"] = "1"                 # before harness.common is imported: results go to WORK/smoke

from harness.common import RESULTS, SMOKE, WORK, jdump, jl_read, now, sha256_file, sha256_text  # noqa: E402
from harness import p5 as P  # noqa: E402

K = P.KCFG
REAL_DATA = WORK / "training_data"
P5_DIR = "P5_derived"
FORMATS = ("F2", "F10")
BUILDER_FIELDS = ("id", "name", "repo", "split", "interfaces_found", "families")
SAME_FIELDS = ("id", "name", "split")             # must agree between the builder's card and the P5 card


def _module(name):
    spec = importlib.util.spec_from_file_location(name, KIT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_root(teacher, protocol, smoke=SMOKE):
    return (WORK / "smoke" if smoke else WORK) / K["work_dir"] / K["version"] / teacher / protocol


def jsonl(rows):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


# ------------------------------------------------------------------------------------------------ the run
def load_run(root):
    """The run's manifest, cards {block: card}, facts {block: [fact]} and rows {(format, block): [row]}."""
    man = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
    cards = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((root / "cards").glob("*.json"))}
    facts = {p.stem: jl_read(p) for p in sorted((root / "facts").glob("*.jsonl"))}
    rows = {(p.parent.name, p.stem): jl_read(p) for p in sorted((root / "rows").glob("*/*.jsonl"))}
    return man, cards, facts, rows


def check_whole(root, man):
    """Problems: listed files missing or changed since the run, card and row files the manifest does not list."""
    out = []
    listed = man.get("files") or {}
    for rel, meta in sorted(listed.items()):
        p = root / rel
        if not p.exists():
            out.append(("run_file_missing", rel))
        elif sha256_file(p) != meta["sha256"]:
            out.append(("run_file_changed", rel))
    for p in sorted(root.glob("cards/*.json")) + sorted(root.glob("facts/*.jsonl")) + sorted(root.glob("rows/*/*.jsonl")):
        if str(p.relative_to(root)) not in listed:
            out.append(("run_file_unlisted", str(p.relative_to(root))))
    return out


def check_rows(rows, man, teacher, protocol):
    """Problems of the rows (kind, where); a row with a problem is never installed."""
    out, seen = [], set()
    for (fmt, b), rs in sorted(rows.items()):
        if fmt not in FORMATS:
            out.append(("row_format_folder", f"{fmt}/{b}"))
            continue
        for r in rs:
            where = f"{fmt}/{b}:{r.get('id')}"
            msgs = r.get("messages") or []
            src = r.get("source") or {}
            text = r.get("text") or ""
            if r.get("id") in seen:
                out.append(("row_id_twice", where))
            seen.add(r.get("id"))
            if r.get("format") != fmt or r.get("block") != b or not str(r.get("id", "")).startswith(f"p5:{b}:{fmt}:"):
                out.append(("row_not_its_file", where))
            if r.get("family") != "P5" or r.get("derived") is not True or r.get("split") != "train":
                out.append(("row_marks", where))
            if len(msgs) != 2 or [m.get("role") for m in msgs] != ["user", "assistant"] or \
                    text != msgs[0].get("content", "") + "\n\n" + msgs[1].get("content", ""):
                out.append(("row_text_not_messages", where))
            if r.get("sha256") != sha256_text(text):
                out.append(("row_sha256", where))
            if src.get("protocol_version") != protocol or src.get("teacher") != teacher or \
                    src.get("config_version") != man.get("version"):
                out.append(("row_source", where))
    return out


def check_cards(cards, builder_cards):
    out = []
    for b, c in sorted(cards.items()):
        bc = builder_cards.get(b)
        if bc is None:
            out.append(("card_no_builder_card", b))
            continue
        for k in SAME_FIELDS:
            if c.get(k) != bc.get(k):
                out.append((f"card_{k}_differs", b))
    return out


def check_current(cards, facts, reg, seed):
    """Problems: cards whose evidence, recomputed from the registry now, is not the evidence they were written from;
    facts files that are not what the program makes now."""
    out = []
    rows = reg.blocks()
    ncode = K["cards"]["evidence"]["code_paths"]
    for b, c in sorted(cards.items()):
        if b not in rows:
            out.append(("card_block_not_in_registry", b))
            continue
        info = reg.info(b, rows[b])
        ev = P.card_evidence(info, reg.doc_pieces(b), reg.code_paths(b, ncode))
        if sha256_text(ev) != (c.get("provenance") or {}).get("evidence_sha256"):
            out.append(("card_evidence_changed", b))
        if b in facts and P.facts_of(info, c, seed) != facts[b]:
            out.append(("facts_changed", b))
    return out


def registry_build(reg_path):
    """(built time of the training data, manifest SHA-256) the registry records, either may be None."""
    con = sqlite3.connect(f"file:{reg_path}?mode=ro", uri=True)
    meta = dict(con.execute("SELECT key, value FROM meta").fetchall())
    con.close()
    return meta.get("training_data_built"), meta.get("training_data_manifest_sha256")


def check_registry_sync(reg_meta, manifest, manifest_sha):
    built, sha = reg_meta
    if built is not None:
        return [] if built == manifest.get("built") else [("registry_not_from_this_build", "registry")]
    return [] if sha == manifest_sha else [("registry_not_from_this_build", "registry")]


# ------------------------------------------------------------------------------------------- G1a corrections
def corrections_file(teacher, protocol):
    return (WORK / "smoke" if SMOKE else WORK) / "review" / "G1a" / f"{teacher}_{protocol}" / "corrections.json"


def _item_text(x):
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)       # as g1a_review.card_items shows it


def apply_corrections(cards, facts, rows, corr):
    """Cards without the items of `corr` (scripts/g1a_review.py corrections), and rows without the F2 rows made from a
    removed function or entity. Returns (cards, rows, removed, f2_rows_removed, problems); the inputs are not changed.
    An item whose text at that field and position does not have the listed SHA-256 is not removed (a problem)."""
    out_cards, drop_facts, removed, problems = dict(cards), set(), [], []
    by_block = {}
    for it in corr.get("items") or []:
        by_block.setdefault(it["block"], []).append(it)
    for b, its in sorted(by_block.items()):
        if b not in cards:
            problems.append(("correction_block_without_card", b))
            continue
        card = json.loads(json.dumps(cards[b]))
        drop = {}
        for it in its:
            f, n = it["field"], int(it["n"])
            v = card.get(f)
            vals = [] if v is None or isinstance(v, str) else list(v)
            if not 1 <= n <= len(vals):
                problems.append(("correction_not_applicable", f"{b}:{f}:{n}"))
                continue
            x = vals[n - 1]
            if sha256_text(_item_text(x)) != it["item_sha256"]:
                problems.append(("correction_item_differs", f"{b}:{f}:{n}"))
                continue
            fids = []
            if f == "functions":
                fid = f"fn{n - 1:02d}"
                same = [q for q in facts.get(b, []) if q.get("id") == fid]
                if same and same[0].get("text") == x:
                    fids.append(fid)
                elif same:
                    problems.append(("correction_fact_differs", f"{b}:{fid}"))
            elif f == "entities" and isinstance(x, dict):
                fids = [q["id"] for q in facts.get(b, []) if q.get("kind") == "entity" and q.get("name") == x.get("name")]
            drop.setdefault(f, set()).add(n - 1)
            drop_facts.update((b, i) for i in fids)
            removed.append({k: it[k] for k in ("sheet", "row", "block", "field", "n", "item_sha256")} | {"facts": fids})
        for f, idx in drop.items():
            card[f] = [x for i, x in enumerate(card[f]) if i not in idx]
        out_cards[b] = card
    out_rows, n_rows = {}, Counter()
    for (fmt, b), rs in rows.items():
        keep = []
        for r in rs:
            parts = str(r.get("id", "")).split(":")
            if fmt == "F2" and len(parts) > 3 and (b, parts[3]) in drop_facts:
                n_rows[b] += 1
            else:
                keep.append(r)
        out_rows[(fmt, b)] = keep
    return out_cards, out_rows, removed, n_rows, problems


# ------------------------------------------------------------------------------------------------ install
def merged_card(builder_card, p5_card):
    """The builder's own fields, then the P5 card's; fields of an earlier install that this card lacks become None."""
    out = {k: builder_card.get(k) for k in BUILDER_FIELDS if k in builder_card}
    for k in builder_card:
        if k not in out and k != "pending":
            out[k] = None
    for k, v in p5_card.items():
        if k not in BUILDER_FIELDS:
            out[k] = v
    return out


def plan_install(cards, rows, builder_cards, held, skip_ids, bad_rows):
    """What would be written: {block: card}, {block: [rows]}, the rows left out by the skip list, and counts."""
    new_cards = {b: merged_card(builder_cards[b], c) for b, c in cards.items() if b in builder_cards}
    by_block, left_out, c = {}, [], Counter()
    for (fmt, b), rs in sorted(rows.items(), key=lambda kv: (kv[0][1], FORMATS.index(kv[0][0])
                                                             if kv[0][0] in FORMATS else 9)):
        for r in rs:
            if f"{fmt}/{b}:{r.get('id')}" in bad_rows:
                c["rows_with_a_problem"] += 1
            elif b in held:
                c["rows_refused_heldout"] += 1
            elif b not in builder_cards:
                c["rows_block_not_built"] += 1
            elif r["id"] in skip_ids:
                left_out.append(r)
                c[f"left_out_{fmt}"] += 1
            else:
                by_block.setdefault(b, []).append(r)
                c[f"rows_{fmt}"] += 1
                c[f"tokens_{fmt}"] += r.get("tokens", 0)
    return new_cards, by_block, left_out, c


def write_install(data, write_keep, new_cards, by_block, left_out, manifest, p5_section, skip):
    """Write cards, row files, the left-out rows and the manifest; returns the manifest's "p5" section."""
    files = {}
    for b, rs in sorted(by_block.items()):
        p = data / b / P5_DIR / "chunks.jsonl"
        write_keep(p, jsonl(rs))
        files[f"{b}/{P5_DIR}/chunks.jsonl"] = {"rows": len(rs), "tokens": sum(r.get("tokens", 0) for r in rs),
                                               "by_format": dict(Counter(r["format"] for r in rs)),
                                               "sha256": sha256_file(p)}
    set_aside = []
    for p in sorted(data.glob(f"*/{P5_DIR}/chunks.jsonl")):     # a block without rows now: its old file is set aside
        if str(p.relative_to(data)) not in files:
            aside = p.parent / "_set_aside" / f"chunks.{now().replace(':', '').replace('-', '')[:15]}.jsonl"
            aside.parent.mkdir(parents=True, exist_ok=True)
            p.rename(aside)
            set_aside.append(str(p.relative_to(data)))
    for b, card in sorted(new_cards.items()):
        write_keep(data / b / "block_card.json", json.dumps(card, indent=1, ensure_ascii=False))
    sec = dict(p5_section, files=files, files_set_aside=set_aside)
    if skip is not None:
        dp = data / "_meta" / "p5_decontaminated.jsonl"
        rows = sorted(left_out, key=lambda r: r["id"])
        write_keep(dp, jsonl(rows))
        sec["decontamination"] = {
            "step": "P8, scripts/decontaminate.py", "skip_list": skip["path"], "skip_list_sha256": skip["sha256"],
            "skipped": len(rows), "skipped_tokens": sum(r.get("tokens", 0) for r in rows),
            "by_format": dict(sorted(Counter(r["format"] for r in rows).items())),
            "by_set": dict(sorted(Counter(s for r in rows for s in skip["ids"][r["id"]]).items())),
            "file": "_meta/p5_decontaminated.jsonl", "file_sha256": sha256_file(dp), "ids": [r["id"] for r in rows]}
    m = dict(manifest)
    m["p5"] = sec
    write_keep(data / "_meta" / "MANIFEST.json", json.dumps(m, indent=1, ensure_ascii=False))
    return sec


# ------------------------------------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teacher", default=K["teacher"]["model"])
    ap.add_argument("--protocol", default=None, help="the run's protocol version (default: harness/p5.py's now)")
    ap.add_argument("--smoke", action="store_true", help="read the smoke run, write to WORK/smoke/training_data")
    ap.add_argument("--check-only", action="store_true", help="run the checks, write nothing")
    a = ap.parse_args()
    if not a.teacher:
        sys.exit("no teacher: give --teacher (decision 7 is open; with --smoke)")
    protocol = a.protocol or P.protocol_version()
    D = _module("p5_derive")
    B = _module("build_training_data")
    import yaml
    tcfg = yaml.safe_load((KIT / "config" / "training.yaml").read_text(encoding="utf-8"))
    root = run_root(a.teacher, protocol)
    if not (root / "MANIFEST.json").exists():
        sys.exit(f"no P5 run at {root}")
    target = (WORK / "smoke" / "training_data") if SMOKE else REAL_DATA
    problems = []
    if (tcfg.get("gates") or {}).get("g2"):
        problems.append(("gate_g2_passed", "config/training.yaml"))
    if not SMOKE and K["teacher"]["model"] != a.teacher:
        problems.append(("not_the_decision_7_teacher", a.teacher))
    man, cards, facts, rows = load_run(root)
    if man.get("protocol_version") != protocol or protocol != P.protocol_version():
        problems.append(("protocol_not_current", f"run {man.get('protocol_version')}, harness {P.protocol_version()}"))
    problems += check_whole(root, man)
    bad = check_rows(rows, man, a.teacher, protocol)
    problems += bad
    real_manifest_path = REAL_DATA / "_meta" / "MANIFEST.json"
    real_manifest = json.loads(real_manifest_path.read_text(encoding="utf-8"))
    builder_cards = {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
                     for p in sorted(REAL_DATA.glob("*/block_card.json"))}
    problems += check_cards(cards, builder_cards)
    reg = D.Reg()
    problems += check_current(cards, facts, reg, K["seed"])
    problems += check_registry_sync(registry_build(D.REGISTRY), real_manifest, sha256_file(real_manifest_path))
    held = D.heldout(reg.blocks())
    corr_path, corr_sec = corrections_file(a.teacher, protocol), None
    if corr_path.exists():
        corr = json.loads(corr_path.read_text(encoding="utf-8"))
        if (corr.get("teacher"), corr.get("protocol_version")) != (a.teacher, protocol):
            problems.append(("corrections_of_another_run", str(corr_path)))
        else:
            cards, rows, removed, f2_removed, cprob = apply_corrections(cards, facts, rows, corr)
            problems += cprob
            corr_sec = {"file": str(corr_path.relative_to(WORK)), "sha256": sha256_file(corr_path),
                        "marked_by": corr.get("marked_by"), "items_listed": len(corr.get("items") or []),
                        "items_removed": len(removed),
                        "by_field": dict(sorted(Counter(r["field"] for r in removed).items())),
                        "cards_changed": len({r["block"] for r in removed}),
                        "heldout_cards_changed": len({r["block"] for r in removed if r["block"] in held}),
                        "f2_rows_removed": sum(f2_removed.values()), "removed": removed}
    skip = B.load_skip()
    new_cards, by_block, left_out, counts = plan_install(cards, rows, builder_cards, held,
                                                         set((skip or {}).get("ids") or {}),
                                                         {w for k, w in bad})
    kinds = Counter(k for k, _ in problems)
    summary = {"time": now(), "smoke": SMOKE, "teacher": a.teacher, "protocol_version": protocol,
               "run": str(root.relative_to(WORK)), "target": str(target.relative_to(WORK)),
               "problems": dict(sorted(kinds.items())),
               "problem_blocks": {k: sorted({w.split("/")[-1].split(":")[0] for kk, w in problems if kk == k})[:20]
                                  for k in kinds},
               "cards": len(new_cards), "cards_heldout": len([b for b in new_cards if b in held]),
               "blocks_with_rows": len(by_block), **dict(sorted(counts.items())),
               "skip_list": (skip or {}).get("path"), "installed": False,
               "g1a_corrections": {k: v for k, v in (corr_sec or {}).items() if k != "removed"} or None}
    if problems and not SMOKE:
        print(json.dumps(summary, indent=1))
        sys.exit("refused: the problems above must be resolved first (nothing was written)")
    if a.check_only:
        print(json.dumps(summary, indent=1))
        return
    builder_manifest = {k: v for k, v in real_manifest.items() if k != "p5"}
    teacher_id = next((r.get("source", {}).get("teacher_id") for rs in rows.values() for r in rs), None)
    sec = {"installed": now(), "script": "phase03/scripts/p5_install.py", "config_version": man.get("version"),
           "teacher": a.teacher, "teacher_id": teacher_id, "protocol_version": protocol,
           "prompt_version": man.get("prompt_version"), "run": str(root.relative_to(WORK)),
           "run_manifest_sha256": sha256_file(root / "MANIFEST.json"), "registry_sha256": reg.sha256,
           "builder_built": real_manifest.get("built"), "smoke": SMOKE,
           "problems": dict(sorted(kinds.items())),
           "cards": sorted(new_cards), "rows": {f: counts.get(f"rows_{f}", 0) for f in FORMATS},
           "tokens": {f: counts.get(f"tokens_{f}", 0) for f in FORMATS},
           "rows_refused_heldout": counts.get("rows_refused_heldout", 0), "g1a_corrections": corr_sec}
    sec = write_install(target, D.write_keep, new_cards, by_block, left_out, builder_manifest, sec, skip)
    summary.update(installed=True, files=len(sec["files"]), files_set_aside=len(sec["files_set_aside"]),
                   left_out=(sec.get("decontamination") or {}).get("skipped"),
                   training_data_manifest_sha256=sha256_file(target / "_meta" / "MANIFEST.json"))
    jdump(summary, RESULTS / f"P5_install_{a.teacher}_{protocol}.json")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
