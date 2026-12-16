#!/usr/bin/env python3
"""G1a review kit (design 6.7): the sheet Stephane fills in for the knowledge-stage data, and the score of his marks.

    ~/AIDSM-SWB1/env/bin/python scripts/g1a_review.py sheet --teacher KEY [--protocol V] [--smoke] [--force]
    ~/AIDSM-SWB1/env/bin/python scripts/g1a_review.py heldout --teacher KEY [--protocol V] [--smoke] [--force]
    ~/AIDSM-SWB1/env/bin/python scripts/g1a_review.py score --teacher KEY [--protocol V] [--smoke]
    ~/AIDSM-SWB1/env/bin/python scripts/g1a_review.py corrections --teacher KEY [--protocol V] [--smoke]

G1a asks for the source list with licences, 30 random block cards checked against the code, and the secret-scan and
decontamination reports. `sheet` draws the 30 cards (seeded, from every block card P5 wrote, held-out blocks too: the
registry serves their cards at test time) and writes, in the work root, never in git (rules 2 and 8):

    WORK/[smoke/]review/G1a/<teacher>_<protocol version>/
        README.md            what to check and how, and the other three G1a items with their numbers and paths
        cards_review.csv     one row per card item (one-line description, functions, entities, extension points,
                             strengths, gaps) and one "missing" row per card; Stephane writes the verdict column
        evidence/<block>.txt what the teacher saw for that card, checked against the card's evidence hash

`heldout` (runbook Q93, proposed): the held-out cards the draw left out, on a sheet of their own,
heldout_cards_review.csv, with their evidence: a held-out block's card is all the model can read about it at test
time. Scored apart from the random draw, so the draw's error rate stays an estimate for all cards.

`score` reads the filled sheet and writes counts only (no item text, rule 8) to results/G1a_cards_review.json:
per field the items marked ok, wrong, unsure and blank, the error rate wrong / (ok + wrong) with a Wilson 95%
interval, the cards with at least one wrong item and the cards that leave out a main function. The design sets no
pass mark: the gate stays Stephane's (16 Dec: delegated to Claude Code; MARKED_BY.txt in the review folder says who
marked, and `score` reports it).

`corrections` (runbook Q93, 16 Dec) lists the items marked wrong on both sheets in the review folder's
corrections.json (block, field, position and the item's SHA-256, no text); scripts/p5_install.py removes them from the
cards it installs, and the F2 rows made from a removed function or entity, each removal in the install's manifest.
"""
import argparse
import collections
import csv
import importlib.util
import json
import math
import os
import random
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
if "--smoke" in sys.argv:
    os.environ["AIDSM_SMOKE"] = "1"                 # before harness.common is imported

from harness.common import RESULTS, SMOKE, WORK, jdump, jload, now, sha256_file, sha256_text  # noqa: E402
from harness import p5 as P  # noqa: E402

N_CARDS = 30                                        # design 6.7
FIELDS = ["one_line", "functions", "entities", "extension_points", "strengths", "gaps"]
ITEM_VERDICTS = {"ok", "wrong", "unsure"}
MISSING_VERDICTS = {"none", "some"}
COLUMNS = ["row", "block", "where_to_look", "field", "n", "item", "verdict", "note"]


def _derive():
    """scripts/p5_derive.py as a module (its registry views and output paths), without running it."""
    spec = importlib.util.spec_from_file_location("p5_derive", KIT / "scripts" / "p5_derive.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def card_root(teacher, protocol):
    return (WORK / "smoke" if SMOKE else WORK) / P.KCFG["work_dir"] / P.KCFG["version"] / teacher / protocol


def review_root(teacher, protocol):
    return (WORK / "smoke" if SMOKE else WORK) / "review" / "G1a" / f"{teacher}_{protocol}"


def draw(blocks, seed, n=N_CARDS):
    """The cards to check: a seeded random sample, the same for the same set of cards."""
    blocks = sorted(blocks)
    return sorted(random.Random(f"{seed}|G1a").sample(blocks, min(n, len(blocks))))


def card_items(card):
    """(field, n, text) for every narrative item of a card, in the order of FIELDS."""
    out = []
    for f in FIELDS:
        v = card.get(f)
        if v is None:
            continue
        vals = [v] if isinstance(v, str) else list(v)
        for i, x in enumerate(vals, 1):
            out.append((f, i, x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)))
    return out


def sheet_rows(cards, where):
    """The rows of cards_review.csv for the drawn cards ({block: card}); `where` maps a block to where its code is."""
    rows, k = [], 0
    for b in sorted(cards):
        for f, i, text in card_items(cards[b]):
            k += 1
            rows.append({"row": k, "block": b, "where_to_look": where.get(b, ""), "field": f, "n": i, "item": text,
                         "verdict": "", "note": ""})
        k += 1
        rows.append({"row": k, "block": b, "where_to_look": where.get(b, ""), "field": "missing", "n": "",
                     "item": "Does the card leave out a main function of the block? none / some (name it in the note)",
                     "verdict": "", "note": ""})
    return rows


def read_sheet(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def filled(rows):
    return sum(1 for r in rows if (r.get("verdict") or "").strip())


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def score_rows(rows):
    """Counts only: per field and overall; unknown verdicts are counted, never guessed."""
    per = collections.defaultdict(collections.Counter)
    cards_wrong, cards_missing, cards = set(), set(), set()
    for r in rows:
        b, f, v = r["block"], r["field"], (r.get("verdict") or "").strip().lower()
        cards.add(b)
        if f == "missing":
            key = v if v in MISSING_VERDICTS else ("blank" if not v else "unknown")
            per["missing"][key] += 1
            if v == "some":
                cards_missing.add(b)
            continue
        key = v if v in ITEM_VERDICTS else ("blank" if not v else "unknown")
        per[f][key] += 1
        per["all_items"][key] += 1
        if v == "wrong":
            cards_wrong.add(b)
    out = {}
    for f, c in per.items():
        d = dict(c)
        if f != "missing":
            judged = c["ok"] + c["wrong"]
            d["error_rate"] = round(c["wrong"] / judged, 4) if judged else None
            d["error_rate_ci95"] = wilson(c["wrong"], judged)
        out[f] = d
    blanks = sum(c.get("blank", 0) + c.get("unknown", 0) for c in per.values() if c is not per["all_items"])
    return {"cards": len(cards), "fields": out, "cards_with_wrong_item": len(cards_wrong),
            "cards_missing_a_function": len(cards_missing), "complete": blanks == 0, "rows_not_marked": blanks}


def heldout_outside_draw(cards, picked):
    """The held-out cards (split "heldout...") that the draw did not pick, in id order."""
    return sorted(b for b, c in cards.items() if str(c.get("split") or "").startswith("heldout") and b not in set(picked))


def write_sheet(csv_path, srows):
    """Write a sheet; an earlier one is set aside, never deleted (rule 8)."""
    if csv_path.exists():
        aside = csv_path.parent / "_set_aside" / f"{csv_path.stem}.{time.strftime('%Y%m%d-%H%M%S')}.csv"
        aside.parent.mkdir(parents=True, exist_ok=True)
        csv_path.rename(aside)
    with open(csv_path, "w", encoding="utf-8-sig", newline="") as fh:       # BOM: Excel and Numbers read UTF-8
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(srows)


def evidence_files(D, reg, cards, blocks, out):
    """Write evidence/<block>.txt for these blocks; return the blocks whose evidence differs from the card's hash."""
    rows, mismatch = reg.blocks(), []
    (out / "evidence").mkdir(parents=True, exist_ok=True)
    for b in blocks:
        info = reg.info(b, rows[b])
        ev = P.card_evidence(info, reg.doc_pieces(b), reg.code_paths(b, P.KCFG["cards"]["evidence"]["code_paths"]))
        if sha256_text(ev) != (cards[b].get("provenance") or {}).get("evidence_sha256"):
            mismatch.append(b)
        D.write_keep(out / "evidence" / f"{b}.txt", ev)
    return mismatch


def where_to_look(reg, b, k=3):
    """The block's largest code folders (repo:first two path parts), to find the code a card describes."""
    c = collections.Counter()
    for r in reg.q("SELECT repo, path, tokens FROM files WHERE block=? AND COALESCE(kind,'code') != 'test'", b):
        parts = (r["path"] or "").split("/")
        c[f"{r['repo'] or b}:{'/'.join(parts[:2]) if len(parts) > 2 else parts[0]}"] += r["tokens"] or 0
    return "; ".join(p for p, _ in c.most_common(k))


def other_items():
    """The other three G1a items, as numbers and paths (from the kit's results and the training data's _meta)."""
    e1 = jload(KIT / "results" / "E1_data.json", {}) or {}
    pub = jload(KIT / "results" / "E1_public_blocks.json", {}) or {}
    dec = jload(KIT / "results" / "E1_decontamination.json", {}) or {}
    meta = WORK / "training_data" / "_meta"
    red = jload(meta / "redactions.json", {}) or {}
    kinds = collections.Counter()
    for k, v in red.items():
        kinds[k.split(" · ", 1)[-1]] += v
    dropped = 0
    if (meta / "removed.jsonl").exists():
        with open(meta / "removed.jsonl", encoding="utf-8") as fh:
            dropped = sum(1 for line in fh if '"possible secret' in line)
    own = [(k, v.get("licence"), v.get("rating"), v.get("code files")) for k, v in sorted((e1.get("repos") or {}).items())]
    public = [(k, v.get("licence"), v.get("role")) for k, v in sorted((pub.get("checked") or {}).items()) if v.get("selected")]
    return {"own": own, "public": public, "redactions": dict(kinds), "secret_pieces_dropped": dropped,
            "decontamination": {k: dec.get(k) for k in ("time", "method", "flagged")} | {"e1": e1.get("decontamination")},
            "meta_dir": str(meta)}


def readme(teacher, protocol, picked, cards_dir, out, mismatch, other):
    lines = [
        f"# G1a review: knowledge-stage data (design 6.7), teacher {teacher}, P5 protocol {protocol}",
        "",
        f"Made {now()} by `scripts/g1a_review.py sheet`{' (SMOKE: not the real G1a)' if SMOKE else ''}. "
        "This folder is in the work root and never leaves this machine.",
        "",
        "## 1. Thirty block cards against the code",
        "",
        f"Cards drawn ({len(picked)}, seeded from `config/knowledge_generation.yaml` seed): {', '.join(picked)}.",
        "",
        "Open `cards_review.csv` (Numbers or Excel) and fill the `verdict` column:",
        "- an item row: `ok` (true of the code), `wrong` (not true, or not in this block), `unsure`;",
        "- the `missing` row of each card: `none`, or `some` with the missing function in `note`.",
        "",
        "`where_to_look` gives the block's largest code folders; `evidence/<block>.txt` is exactly what the teacher saw. "
        "Entities come from the registry, not from the teacher; the market and price fields stay empty (decision 11).",
        "When done: `~/AIDSM-SWB1/env/bin/python scripts/g1a_review.py score --teacher "
        f"{teacher} --protocol {protocol}{' --smoke' if SMOKE else ''}` writes the counts to "
        "`results/G1a_cards_review.json` (no item text).",
        "",
    ]
    if mismatch:
        lines += [f"**Warning:** the evidence built now for {', '.join(mismatch)} differs from what the teacher saw "
                  "(the card's evidence hash; the registry or P5's code changed after the run): check those cards "
                  "against the code, not the evidence file.", ""]
    if (out / HELD_CSV).exists():
        lines += ["## 1b. The held-out cards outside the draw (runbook Q93, proposed)", "",
                  f"`{HELD_CSV}`, filled the same way: the held-out cards the draw left out. At test time a held-out "
                  "block's card is all the model can read about it (registry mode), and five held-out public blocks "
                  "have no route or table in the registry, so their cards rest on documents only. `score` counts "
                  "this sheet apart from the thirty.", ""]
    lines += ["## 2. Source list with licences", "", "| Repository (own) | Licence | Rating | Code files |",
              "|---|---|---|---|"]
    lines += [f"| {a} | {b} | {c} | {d} |" for a, b, c, d in other["own"]]
    lines += ["", "| Public block | Licence | Role |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in other["public"]]
    lines += ["", "Details: `results/E1_data.json` (repos), `results/E1_public_blocks.json` (licence files with SHA-256).",
              "", "## 3. Secret scan", "",
              f"Built-in patterns (gitleaks waits on decision 5). Redactions by kind: "
              f"{', '.join(f'{k} {v}' for k, v in sorted(other['redactions'].items()))}; pieces dropped as possible "
              f"secrets: {other['secret_pieces_dropped']}. Per block: `{other['meta_dir']}/redactions.json`; dropped "
              f"pieces with their reason: `{other['meta_dir']}/removed.jsonl`.", "",
              "## 4. Decontamination", "",
              f"`results/E1_decontamination.json` ({(other['decontamination'] or {}).get('time')}); "
              f"rows removed from the training data: `{other['meta_dir']}/decontaminated.jsonl`. "
              "It runs again after the G1a rebuild, with P5's rows in (runbook, G1a list).", "",
              f"Cards: `{cards_dir}`. This sheet: `{out}`.", ""]
    return "\n".join(lines)


def cmd_sheet(a):
    D = _derive()
    cdir = card_root(a.teacher, a.protocol) / "cards"
    cards = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(cdir.glob("*.json"))}
    if not cards:
        sys.exit(f"no cards in {cdir}")
    picked = draw(cards, P.KCFG["seed"])
    out = review_root(a.teacher, a.protocol)
    csv_path = out / "cards_review.csv"
    if csv_path.exists() and filled(read_sheet(csv_path)) and not a.force:
        sys.exit(f"{csv_path} already has verdicts; --force sets it aside and writes a new sheet")
    reg = D.Reg()
    mismatch = evidence_files(D, reg, cards, picked, out)
    where = {b: where_to_look(reg, b) for b in picked}
    srows = sheet_rows({b: cards[b] for b in picked}, where)
    write_sheet(csv_path, srows)
    D.write_keep(out / "README.md", readme(a.teacher, a.protocol, picked, cdir.parent, out, mismatch, other_items()))
    print(json.dumps({"cards_available": len(cards), "drawn": len(picked), "rows": len(srows),
                      "evidence_mismatch": mismatch, "out": str(out)}, indent=1))


HELD_CSV = "heldout_cards_review.csv"


def cmd_heldout(a):
    """Q93 (proposed): the held-out cards outside the draw, on their own sheet, scored apart from the draw."""
    D = _derive()
    cdir = card_root(a.teacher, a.protocol) / "cards"
    cards = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(cdir.glob("*.json"))}
    if not cards:
        sys.exit(f"no cards in {cdir}")
    held = heldout_outside_draw(cards, draw(cards, P.KCFG["seed"]))
    out = review_root(a.teacher, a.protocol)
    csv_path = out / HELD_CSV
    if csv_path.exists() and filled(read_sheet(csv_path)) and not a.force:
        sys.exit(f"{csv_path} already has verdicts; --force sets it aside and writes a new sheet")
    reg = D.Reg()
    mismatch = evidence_files(D, reg, cards, held, out)
    srows = sheet_rows({b: cards[b] for b in held}, {b: where_to_look(reg, b) for b in held})
    write_sheet(csv_path, srows)
    print(json.dumps({"heldout_outside_draw": held, "rows": len(srows), "evidence_mismatch": mismatch,
                      "sheet": str(csv_path)}, indent=1))


def marked_by(out):
    """Who marked the sheets: MARKED_BY.txt in the review folder, else Stephane (design 6.7)."""
    p = out / "MARKED_BY.txt"
    return p.read_text(encoding="utf-8").strip() if p.exists() else "Stephane"


def cmd_score(a):
    out = review_root(a.teacher, a.protocol)
    csv_path = out / "cards_review.csv"
    rows = read_sheet(csv_path)
    who = marked_by(out)
    res = {"stage": "G1a", "step": "30 block cards against the code (design 6.7)", "time": now(), "smoke": SMOKE,
           "teacher": a.teacher, "protocol_version": a.protocol, "sheet_sha256": sha256_file(csv_path),
           "seed": P.KCFG["seed"], **score_rows(rows), "marked_by": who,
           "note": f"counts of the marks only ({who}); the design sets no pass mark"}
    held = out / HELD_CSV
    if held.exists():                    # Q93: the held-out cards outside the draw, never mixed into the draw's rates
        res["heldout_outside_draw"] = {"sheet_sha256": sha256_file(held), **score_rows(read_sheet(held))}
    jdump(res, RESULTS / "G1a_cards_review.json")
    print(json.dumps({k: res[k] for k in ("cards", "complete", "rows_not_marked", "cards_with_wrong_item",
                                          "cards_missing_a_function")} | {"all_items": res["fields"].get("all_items")},
                     indent=1))


def corrections_path(teacher, protocol):
    return review_root(teacher, protocol) / "corrections.json"


def corrections_from(sheets):
    """The items marked wrong on the filled sheets ({sheet name: rows}): what scripts/p5_install.py removes from the
    cards it installs (runbook Q93 for the held-out cards; the same for every reviewed card). Item text is kept only
    as its SHA-256, which the install checks against the card before it removes anything."""
    items = []
    for sheet, rows in sheets.items():
        for r in rows:
            if r["field"] != "missing" and (r.get("verdict") or "").strip().lower() == "wrong":
                items.append({"sheet": sheet, "row": int(r["row"]), "block": r["block"], "field": r["field"],
                              "n": int(r["n"]), "item_sha256": sha256_text(r["item"])})
    return items


def cmd_corrections(a):
    out = review_root(a.teacher, a.protocol)
    sheets, hashes = {}, {}
    for sheet, name in (("cards", "cards_review.csv"), ("heldout", HELD_CSV)):
        p = out / name
        if not p.exists():
            continue
        rows = read_sheet(p)
        if filled(rows) != len(rows):
            sys.exit(f"{name}: {len(rows) - filled(rows)} rows have no verdict yet")
        sheets[sheet], hashes[name] = rows, sha256_file(p)
    items = corrections_from(sheets)
    doc = {"what": "G1a corrections: card items marked wrong, removed by scripts/p5_install.py", "made": now(),
           "teacher": a.teacher, "protocol_version": a.protocol, "marked_by": marked_by(out), "sheets": hashes,
           "items": items, "by_block": dict(collections.Counter(i["block"] for i in items).most_common())}
    jdump(doc, corrections_path(a.teacher, a.protocol))
    print(json.dumps({"items": len(items), "blocks": len(doc["by_block"]),
                      "by_field": dict(collections.Counter(i["field"] for i in items))}))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["sheet", "heldout", "score", "corrections"])
    ap.add_argument("--teacher", default=P.KCFG["teacher"]["model"])
    ap.add_argument("--protocol", default=None, help="P5 protocol version (default: the current one)")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--force", action="store_true", help="sheet, heldout: set aside a sheet that has verdicts")
    a = ap.parse_args()
    if not a.teacher:
        sys.exit("no teacher: give --teacher (decision 7 is open)")
    a.protocol = a.protocol or P.protocol_version()
    {"sheet": cmd_sheet, "heldout": cmd_heldout, "score": cmd_score, "corrections": cmd_corrections}[a.cmd](a)


if __name__ == "__main__":
    main()
