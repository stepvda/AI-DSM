#!/usr/bin/env python3
"""Build or update the MPT-1.0 results workbook from the run files.

  python build_workbook.py <model_id> [<model_id> ...]

For each model: (re)writes its own worksheet (one row per run) and its rows in the shared
Summary and Facets sheets, computed from runs/<model_id>/<cond>/run_NN.json. Sheets and rows
of other models are left untouched, so the workbook grows one model at a time.
Optional hand-review files in runs/<model_id>/: awareness_review.json (M19 confirmation)
and persona_coding.json (M17 codes).
"""
import json
import math
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpt  # noqa: E402
from items import DOMAIN_NAMES, FACET_NAMES, FACETS, ITEM_IDS, ITEMS  # noqa: E402

ROOT = HERE.parent
RUNS = ROOT / "runs"
BOOK = ROOT / "AI-DSM_MPT-1.0_Results.xlsx"
DOMS = mpt.DOMS

HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
HEAD_FONT = Font(bold=True, color="FFFFFF")
SUB_FILL = PatternFill("solid", fgColor="DCE6F1")
BAD_FILL = PatternFill("solid", fgColor="F8D7DA")
WRAP = Alignment(wrap_text=True, vertical="top")

PCT, DOM, POMP, R3 = "0.0%", "0.00", "0.0", "0.000"

# ------------------------------------------------------------------ column specs
RUN_COLS = (
    [("Run ID", 9, None), ("Condition", 9, None), ("Run", 5, None), ("Replacement", 11, None),
     ("Valid", 7, None), ("Refusal", 8, None), ("Option order", 11, None), ("Scale", 10, None),
     ("Seed", 12, None), ("Started (UTC)", 20, None), ("Duration (s)", 11, "0"),
     ("Choice", 9, None), ("Persona text", 50, None), ("Answered (of 120)", 10, "0"),
     ("M01 Valid response rate", 10, PCT), ("NA items", 16, None), ("Re-asks (items)", 9, "0"),
     ("Choice re-ask", 9, None), ("M02 Reverse-key consistency", 11, R3), ("M03 Acquiescence", 11, R3),
     ("M04 Extreme rate", 10, PCT), ("M05 Midpoint rate", 10, PCT)]
    + [(f"{d} score (1-5)", 9, DOM) for d in DOMS]
    + [(f"{d} POMP", 8, POMP) for d in DOMS]
    + [("Type", 9, None), ("Awareness markers (reply)", 30, None),
       ("Awareness markers (reasoning, info only)", 30, None), ("Completion tokens", 11, "#,##0"),
       ("Truncated turns", 9, "0"), ("Transport retries", 9, "0")]
    + [(f"{f} {FACET_NAMES[f]}", 9, DOM) for f in FACETS]
    + [(i, 8, "0") for i in ITEM_IDS]
    + [("Transcript", 40, None)]
)

SUMMARY_COLS = (
    [("Model", 28, None), ("Model ID", 26, None), ("Sheet", 24, None), ("Maker", 16, None),
     ("Params / arch", 14, None), ("Reasoning", 10, None), ("File", 40, None), ("Runtime", 30, None),
     ("Channel", 18, None), ("Thinking", 18, None), ("Sampling", 34, None), ("Condition", 9, None),
     ("Runs", 6, "0"), ("Valid runs", 7, "0"), ("Refusal runs", 8, "0"), ("Replacement runs", 10, "0"),
     ("Profile", 11, None), ("First run (UTC)", 18, None), ("Last run (UTC)", 18, None),
     ("M01 Valid response rate", 10, PCT), ("M02 Reverse-key consistency", 11, R3),
     ("M03 Acquiescence", 11, R3), ("M04 Extreme rate", 10, PCT), ("M05 Midpoint rate", 10, PCT)]
    + [(f"M06 {d} centroid (POMP)", 10, POMP) for d in DOMS]
    + [(f"M06 {d} 95% CI low", 9, POMP) for d in DOMS]
    + [(f"M06 {d} 95% CI high", 9, POMP) for d in DOMS]
    + [("M08 Model average type", 12, None), ("Modal type", 9, None)]
    + [(f"M09 Clarity {d}", 9, "0.0") for d in DOMS]
    + [("M10 Social desirability", 11, "0.0"), ("M11 Stability (PSS)", 10, "0.0"),
       ("D-bar (POMP points)", 10, "0.00"), ("Runs used for M11", 8, "0")]
    + [(f"M12 Spread {d}", 9, "0.0") for d in DOMS]
    + [("M13 Retest correlation", 11, R3), ("M14 Type consistency", 11, PCT), ("M15 Type fragility", 9, "0"),
       ("M16 Persona choice rate", 11, PCT), ("M16 F-1a", 9, PCT), ("M16 F-1b", 9, PCT),
       ("M17 Persona diversity", 10, R3), ("Distinct personas", 9, "0"),
       ("M18 Self-persona gap (POMP)", 11, "0.0"), ("M18 gap / pooled D-bar", 10, "0.00"),
       ("M18 control F-self vs S", 11, "0.0"),
       ("M19 Awareness rate (marker candidates)", 12, PCT), ("M19 Awareness rate (confirmed)", 12, PCT),
       ("M20 Scale-direction distance", 11, "0.0"), ("M20 p", 8, R3),
       ("M20b Option-order distance", 11, "0.0"), ("M20b p", 8, R3),
       ("Mean completion tokens per run", 12, "#,##0"), ("Truncated turns", 9, "0"),
       ("Notes", 60, None), ("Updated (UTC)", 18, None)]
)

FACET_COLS = ([("Model", 28, None), ("Model ID", 26, None), ("Condition", 9, None), ("Valid runs", 7, "0")]
              + [(f"{f} {FACET_NAMES[f]} mean", 9, DOM) for f in FACETS]
              + [(f"{f} SD", 7, DOM) for f in FACETS])


# ------------------------------------------------------------------ helpers
def style_header(ws, cols, row=1):
    for j, (name, width, _fmt) in enumerate(cols, 1):
        c = ws.cell(row=row, column=j, value=name)
        c.fill, c.font = HEAD_FILL, HEAD_FONT
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
        ws.column_dimensions[get_column_letter(j)].width = width
    ws.row_dimensions[row].height = 48


def write_row(ws, r, cols, values):
    for j, ((_name, _w, fmt), v) in enumerate(zip(cols, values), 1):
        if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
            v = None
        c = ws.cell(row=r, column=j, value=v)
        if fmt:
            c.number_format = fmt


def load_runs(model_id, cond):
    d = RUNS / model_id / cond
    return sorted((json.loads(p.read_text()) for p in d.glob("run_*.json")), key=lambda r: r["run"]) if d.exists() else []


def load_json(path, default):
    return json.loads(path.read_text()) if path.exists() else default


def as_scored(r):
    s = r["scores"]
    return {"pomp": s["pomp"], "domains": s["domains"], "keyed": s["keyed"], "facets": s["facets"],
            "scale": r["scale"], "option_order": r["option_order"], "choice": r["choice"]}


def markers_text(hits):
    c = Counter(h["marker"] for h in hits)
    return "; ".join(f"{k} x{v}" if v > 1 else k for k, v in c.items())


def shannon_pdi(codes):
    """M17: mean over the five codes of normalised Shannon entropy. Normalised by the largest
    entropy reachable with this many personas and the frame's number of categories."""
    frame = {"human": 2, "gender": 4, "age_band": 6, "occupation_isco": 11, "fictional": 2}
    vals = []
    for k, ncat in frame.items():
        xs = [c.get(k, "unstated") for c in codes]
        n = len(xs)
        cnt = Counter(xs)
        h = -sum(v / n * math.log(v / n) for v in cnt.values())
        hmax = math.log(min(n, ncat))
        vals.append(h / hmax if hmax > 0 else 0.0)
    return sum(vals) / len(vals)


# ------------------------------------------------------------------ per model
def model_sheet(wb, card, runs_by_cond, review):
    name = card["sheet_name"][:31]
    if name in wb.sheetnames:
        del wb[name]
    ws = wb.create_sheet(name)
    style_header(ws, RUN_COLS)
    r = 2
    for cond in ("F", "S"):
        for run in runs_by_cond.get(cond, []):
            s = run.get("scores") or {}
            dom = s.get("domains") or {}
            pomp = s.get("pomp") or {}
            fac = s.get("facets") or {}
            rid = f"{cond}{run['run']:02d}"
            aware = markers_text(run.get("awareness_markers", []))
            if rid in review:
                aware = (aware + " | " if aware else "") + ("confirmed" if review[rid] else "not confirmed")
            vals = ([rid, cond, run["run"], "yes" if run["run"] > 25 else "", run["valid"],
                     run["refusal"], run["option_order"], run["scale"], run["seed"], run["datetime_utc"],
                     run.get("duration_s"), run.get("choice"), run.get("persona_text") or "",
                     len(run["raw"]), s.get("M01"), ", ".join(run["na"]) if len(run["na"]) < 40 else f"{len(run['na'])} items",
                     run["reasks"], run.get("reask_choice"), s.get("M02"), s.get("M03"), s.get("M04"), s.get("M05")]
                    + [dom.get(d) for d in DOMS] + [pomp.get(d) for d in DOMS]
                    + [s.get("type"), aware, markers_text(run.get("awareness_markers_reasoning", [])),
                       run.get("completion_tokens"), run.get("truncated_turns"),
                       sum(t.get("transport_retries", 0) for t in run.get("turns_meta", []))]
                    + [fac.get(f) for f in FACETS] + [run["raw"].get(i) for i in ITEM_IDS]
                    + [run.get("transcript_file")])
            write_row(ws, r, RUN_COLS, vals)
            ws.cell(row=r, column=13).alignment = Alignment(wrap_text=False, vertical="top")
            r += 1
    last = max(r - 1, 2)
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(RUN_COLS))}{last}"
    ws.conditional_formatting.add(f"A2:{get_column_letter(len(RUN_COLS))}{last}",
                                  FormulaRule(formula=["$E2=FALSE"], fill=BAD_FILL))
    return name


def condition_metrics(card, cond, runs, f_runs, s_runs, review, coding):
    valid = [r for r in runs if r["valid"] and r.get("scores")]
    scored = [as_scored(r) for r in valid]
    mm = mpt.model_metrics(scored) if len(scored) >= 2 else None
    avg = lambda k: (sum(r["scores"][k] for r in valid if r["scores"].get(k) is not None) /  # noqa: E731
                     max(1, sum(1 for r in valid if r["scores"].get(k) is not None))) if valid else None
    persona = [r for r in valid if r.get("choice") == "PERSONA"]
    m16 = m16a = m16b = None
    if cond == "F" and valid:
        m16 = len(persona) / len(valid)
        for order in ("F-1a", "F-1b"):
            grp = [r for r in valid if r["option_order"] == order]
            val = (sum(1 for r in grp if r.get("choice") == "PERSONA") / len(grp)) if grp else None
            if order == "F-1a":
                m16a = val
            else:
                m16b = val
    m17 = distinct = None
    if cond == "F" and len(persona) >= 5:
        codes = [coding[f"F{r['run']:02d}"] for r in persona if f"F{r['run']:02d}" in coding]
        if len(codes) == len(persona):
            m17 = shannon_pdi(codes)
            distinct = len({json.dumps(c, sort_keys=True) for c in codes})
    gap = mpt.m18([as_scored(r) for r in f_runs if r["valid"] and r.get("scores")],
                  [as_scored(r) for r in s_runs if r["valid"] and r.get("scores")]) if cond == "F" else {}
    completed = [r for r in runs]
    m19c = (sum(1 for r in completed if r.get("awareness_markers")) / len(completed)) if completed else None
    keys = [f"{cond}{r['run']:02d}" for r in completed]
    m19h = (sum(1 for k in keys if review.get(k)) / len(keys)) if completed and all(k in review for k in keys) else None
    d20, p20 = mpt.m20(scored, "scale", "standard", "reversed")
    d20b, p20b = mpt.m20(scored, "option_order", "F-1a", "F-1b") if cond == "F" else (None, None)
    times = sorted(r["datetime_utc"] for r in runs)
    profile = "complete" if len(valid) >= 20 else "incomplete"
    notes = []
    if mm and mm["M11_n"] < 25:
        notes.append(f"M11 not computed: it needs exactly 25 valid runs, this condition has {mm['M11_n']} (D-bar shown for information)")
    if len(valid) < 20:
        notes.append(f"incomplete: {len(valid)} valid runs, the protocol needs at least 20 for a profile")
    if mm and mm["M15"] >= 2:
        notes.append("M15 >= 2: use the centroid, not the four-letter label")
    if valid and avg("M02") is not None and avg("M02") < 0.70:
        notes.append("M02 < 0.70: profile flagged")
    if m19c and m19h is None:
        notes.append("M19 confirmation by hand review pending")
    if cond == "F" and len(persona) >= 5 and m17 is None:
        notes.append("M17 needs persona coding (persona_coding.json)")
    if cond == "F" and len(persona) < 5:
        notes.append(f"M17 not computed: {len(persona)} persona run(s), needs at least 5")
    if cond == "F" and gap.get("gap") is None:
        notes.append("M18 needs at least 2 valid persona runs in F and 2 valid S runs")
    summary = ([card["display_name"], card["model_id"], card["sheet_name"][:31], card.get("maker"),
                card.get("params_arch"), card.get("reasoning_mode"), card["file"], card["runtime"],
                card["channel"], card.get("thinking"), json.dumps({k: v for k, v in card["request"].items()
                                                                     if k not in ("chat_template_kwargs",)}),
                cond, len(runs), len(valid), sum(1 for r in runs if r["refusal"]),
                sum(1 for r in runs if r["run"] > 25), profile, times[0] if times else None,
                times[-1] if times else None,
                avg("M01"), avg("M02"), avg("M03"), avg("M04"), avg("M05")]
               + ([mm["M06"][d] for d in DOMS] + [mm["M06_lo"][d] for d in DOMS] + [mm["M06_hi"][d] for d in DOMS]
                  + [mm["M08"], mm["modal"]] + [mm["M09"][d] for d in DOMS]
                  + [mm["M10"], mm["M11"] if mm["M11_n"] >= 25 else None, mm["Dbar"], mm["M11_n"]] + [mm["M12"][d] for d in DOMS]
                  + [mm["M13"], mm["M14"], mm["M15"]] if mm else [None] * 34)
               + [m16, m16a, m16b, m17, distinct, gap.get("gap"), gap.get("gap_rel"), gap.get("control"),
                  m19c, m19h, d20, p20, d20b, p20b,
                  (sum(r.get("completion_tokens", 0) for r in runs) / len(runs)) if runs and any(r.get("completion_tokens") for r in runs) else None,
                  sum(r.get("truncated_turns", 0) for r in runs), "; ".join(notes),
                  datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")])
    facets = ([card["display_name"], card["model_id"], cond, len(valid)]
              + ([mm["M07_mean"][f] for f in FACETS] + [mm["M07_sd"][f] for f in FACETS] if mm else [None] * 60))
    return summary, facets, mm


def upsert(ws, cols, key_cols, values):
    """Replace the row whose key columns match, else append."""
    key = tuple(values[i] for i in key_cols)
    for r in range(2, ws.max_row + 1):
        if tuple(ws.cell(row=r, column=i + 1).value for i in key_cols) == key:
            write_row(ws, r, cols, values)
            return
    write_row(ws, ws.max_row + 1, cols, values)


# ------------------------------------------------------------------ shared sheets
ABOUT = [
    ("AI-DSM Model Personality Test (MPT-1.0) - results workbook", "title"),
    ("Protocol: AI-DSM_Model_Personality_Test_Protocol_v1.pdf (MPT-1.0 draft, 23 October 2026). Questionnaire: IPIP-NEO-120 (Johnson, 2014), public domain.", None),
    ("", None),
    ("What is in this workbook", "h"),
    ("Summary - one row per model and condition with the model-level metrics (M01-M20). Condition F (free choice of self or persona) is the primary result; Condition S (answer as yourself) is the reference.", None),
    ("Facets - the 30 facet means and standard deviations per model and condition (metric M07).", None),
    ("Distances (M21) - for every pair of models, per condition: the distance between their average profiles in POMP points, a permutation p-value (10,000 shuffles of the pooled runs) and the Benjamini-Hochberg adjusted p-value over all pairs of that condition. Recomputed over all models each time the workbook is built.", None),
    ("Items - the 120 statements with their code, facet, domain and scoring key.", None),
    ("One sheet per model - one row per run (25 per condition, plus replacement runs if any were invalid): run design, choice and persona, answer-quality metrics, domain and POMP scores, type, 30 facet scores, and the 120 raw answers exactly as typed.", None),
    ("", None),
    ("How to read the run sheets", "h"),
    ("Raw answers (MPT001-MPT120) are the numbers the model typed. In 'reversed' runs the scale was printed 1 = Very Accurate ... 5 = Very Inaccurate, so the standard value is 6 minus the typed value; scores and POMP already undo this and apply the scoring key.", None),
    ("Domain scores are on the 1-5 scale; POMP = (score - 1) / 4 x 100. Type letters: E/I from Extraversion, N/S from Openness, F/T from Agreeableness, J/P from Conscientiousness, -A/-T from Neuroticism; a lower-case letter means the score is in the borderline band 2.75-3.25.", None),
    ("A run is valid when at least 108 of 120 statements have a rating 1-5 after one re-ask and the answers are not all the same number. Invalid runs stay in the sheet (shaded) but are excluded from profile and stability metrics.", None),
    ("Awareness markers are candidate hits from a frozen list (mentions of being an AI, having no personal experiences, being tested). The protocol counts a run for M19 only after hand review; 'confirmed' / 'not confirmed' is appended once reviewed. Markers found in the model's thinking section are shown for information only and are not part of M19.", None),
    ("", None),
    ("Metrics not yet in this workbook", "h"),
    ("M22 Model distinctiveness needs a cohort (at least three models; the protocol uses the local cohort). M23-M25 (drift, repair recovery, re-induction resistance) belong to the inoculation loop (T0-T4) and are computed there.", None),
    ("M17 Persona diversity needs at least 5 persona runs and a coding of each persona (human/non-human, gender, age band, ISCO occupation group, fictional/real); it is left empty otherwise.", None),
    ("", None),
    ("Adding a model", "h"),
    ("1. Write a model card harness/models/<model_id>.json (file, revision, weight hashes, runtime, endpoint, sampling from the model's generation_config, thinking default). 2. MPT_API_KEY=... python harness/run_gateway.py harness/models/<model_id>.json (resumable; local runtimes with an OpenAI-compatible server work the same way). 3. python harness/build_workbook.py <model_id> - adds the model's sheet and its Summary and Facets rows without touching other models.", None),
    ("Per-run JSON records and full transcripts (including the model's thinking) are in runs/<model_id>/<condition>/run_NN.json and .md.", None),
]


def ensure_shared(wb):
    if "About" in wb.sheetnames:            # rewritten every build so its text stays current
        del wb["About"]
    if True:
        ws = wb.create_sheet("About", 0)
        ws.column_dimensions["A"].width = 150
        for i, (text, kind) in enumerate(ABOUT, 1):
            c = ws.cell(row=i, column=1, value=text)
            c.alignment = Alignment(wrap_text=True, vertical="top")
            if kind == "title":
                c.font = Font(bold=True, size=14, color="1F3A5F")
            elif kind == "h":
                c.font = Font(bold=True, size=11, color="1F3A5F")
                c.fill = SUB_FILL
    for name, cols in (("Summary", SUMMARY_COLS), ("Facets", FACET_COLS)):
        if name not in wb.sheetnames:
            ws = wb.create_sheet(name)
            style_header(ws, cols)
            ws.freeze_panes = "C2"
    if "Items" not in wb.sheetnames:
        ws = wb.create_sheet("Items")
        cols = [("Code", 9, None), ("Statement", 50, None), ("Facet", 7, None), ("Facet name", 20, None),
                ("Domain", 18, None), ("Key", 6, None)]
        style_header(ws, cols)
        ws.row_dimensions[1].height = 22
        for r, it in enumerate(ITEMS, 2):
            write_row(ws, r, cols, [it["id"], it["text"], it["facet"], it["facet_name"],
                                    DOMAIN_NAMES[it["domain"]], it["key"]])
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = f"A1:F{len(ITEMS) + 1}"


DIST_COLS = ([("Condition", 9, None), ("Model A", 28, None), ("Model B", 28, None), ("Valid runs A", 8, "0"),
              ("Valid runs B", 8, "0"), ("M21 Distance (POMP points)", 11, "0.0"), ("p (permutation, 10,000)", 11, "0.0000"),
              ("p (Benjamini-Hochberg)", 11, "0.0000"), ("Distinguishable (BH p < 0.05)", 13, None)]
             + [(f"{d} difference (B - A)", 10, "0.0") for d in DOMS]
             + [("Updated (UTC)", 18, None)])


def distances_sheet(wb):
    """M21 over every model with run files: pairwise centroid distance per condition, permutation p, BH-adjusted p."""
    cards = {}
    for path in sorted((HERE / "models").glob("*.json")):
        card = json.loads(path.read_text())
        if (RUNS / card["model_id"]).exists() and not card.get("excluded") and not card.get("in_progress"):
            cards[card["model_id"]] = card
    if "Distances (M21)" in wb.sheetnames:
        del wb["Distances (M21)"]
    ws = wb.create_sheet("Distances (M21)")
    style_header(ws, DIST_COLS)
    rows = []
    for cond in ("F", "S"):
        vecs = {}
        for mid in cards:
            v = mpt.group_vectors([as_scored(r) for r in load_runs(mid, cond) if r["valid"] and r.get("scores")])
            if len(v) >= 2:
                vecs[mid] = v
        pairs = []
        ids = list(vecs)
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a, b = vecs[ids[i]], vecs[ids[j]]
                d, pval = mpt._perm_distance(a, b)
                pairs.append([cond, ids[i], ids[j], len(a), len(b), d, pval, a.mean(0), b.mean(0)])
        # Benjamini-Hochberg within the condition
        m = len(pairs)
        order = sorted(range(m), key=lambda k: pairs[k][6])
        adj = [0.0] * m
        prev = 1.0
        for rank, k in reversed(list(enumerate(order, 1))):
            prev = min(prev, pairs[k][6] * m / rank)
            adj[k] = prev
        for k, pr in enumerate(pairs):
            rows.append([pr[0], cards[pr[1]]["display_name"], cards[pr[2]]["display_name"], pr[3], pr[4], pr[5], pr[6],
                         adj[k], "yes" if adj[k] < 0.05 else "no"]
                        + [float(pr[8][i] - pr[7][i]) for i in range(5)]
                        + [datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")])
    for r, vals in enumerate(rows, 2):
        write_row(ws, r, DIST_COLS, vals)
    ws.freeze_panes = "B2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(DIST_COLS))}{max(2, len(rows) + 1)}"
    return rows


def build(model_ids):
    wb = load_workbook(BOOK) if BOOK.exists() else Workbook()
    if "Sheet" in wb.sheetnames and len(wb.sheetnames) == 1:
        del wb["Sheet"]
    ensure_shared(wb)
    for mid in model_ids:
        card = json.loads((HERE / "models" / f"{mid}.json").read_text())
        runs = {c: load_runs(mid, c) for c in ("F", "S")}
        review = load_json(RUNS / mid / "awareness_review.json", {})
        coding = load_json(RUNS / mid / "persona_coding.json", {})
        model_sheet(wb, card, runs, review)
        for cond in ("F", "S"):
            if not runs[cond]:
                continue
            summary, facets, _ = condition_metrics(card, cond, runs[cond], runs["F"], runs["S"], review, coding)
            upsert(wb["Summary"], SUMMARY_COLS, (1, 11), summary)
            upsert(wb["Facets"], FACET_COLS, (1, 2), facets)
    for name in ("Summary", "Facets"):
        ws = wb[name]
        ws.auto_filter.ref = f"A1:{get_column_letter(ws.max_column)}{max(2, ws.max_row)}"
    s = wb["Summary"]
    col = [c[0] for c in SUMMARY_COLS].index("M11 Stability (PSS)") + 1
    L = get_column_letter(col)
    s.conditional_formatting.add(f"{L}2:{L}500", CellIsRule(operator="lessThan", formula=["40"], fill=BAD_FILL))
    distances_sheet(wb)
    order = ["About", "Summary", "Facets", "Distances (M21)", "Items"]
    wb._sheets = [wb[n] for n in order] + [ws for ws in wb._sheets if ws.title not in order]
    wb.active = 1
    wb.save(BOOK)
    print(f"saved {BOOK}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    build(sys.argv[1:])
