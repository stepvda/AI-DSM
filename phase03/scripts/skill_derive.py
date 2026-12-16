#!/usr/bin/env python3
"""Skill-stage data by the teacher (config/skill_generation.yaml; runbook Q85): step 1 sheets (harness/skillgen.py),
step 2 F4 dialogues (harness/skilldlg.py), F3 selections and sheet-level F10 (harness/skillfmt.py), F5 integration
plans (harness/skillplan.py).

    ~/AIDSM-SWB1/env/bin/python scripts/skill_derive.py --stage {plan,sheets,dialogues,f3,f10,f5,rows,topup} --teacher KEY
        [--limit N] [--upto N] [--attempts N] [--smoke] [--sheets FOLDER] [--census m0,m1a,...]

Top-up (config top_up; Q96, Q97): --upto N draws specs 1..N (300, 360, ... 600) for the sheets stage; dialogues and f5
then work on every accepted sheet, f3 and f10 on the first sheets.n only. `--stage topup` (no model) reads the kept
dialogues and the specs drawn and prints the next --upto, or that the top-up is done.

plan    no model: draws the seeded sheet specs and counts them (sectors, size bands, needs, gaps, traps).
sheets  the teacher writes one fictional requirement sheet per spec (design 5.6 step 1), in SB-Bench's sheet layout;
        every reply is checked (harness.skillgen.check_sheet: counts, need coverage, reveal shares, trap kinds, no block
        named, a business name that is not a block's or an SB-Bench business's, no 13-word run shared with any SB-Bench
        text) and tried again up to `attempts` times. Resumable.
dialogues  on the accepted sheets of the same teacher and sheet protocol: two owner personas per sheet (terse,
        talkative), the teacher as owner and as expert in SB-E's loop (harness/sbbench.run_sbe), matched by
        dialogue.matcher (not the teacher), kept by the protocol's keep rule, failed persona slots tried again. Output in
        <sheets folder>/dialogues_<dialogue protocol>/: raw_dialogues.jsonl, match/ (judge queue and rows), keep.jsonl,
        dialogues.jsonl; report results/skill_dialogues_<teacher>_<sheet protocol>_<protocol>.json (counts only). Resumable.
f3, f10  on the accepted sheets: F3 block selections (the need library's reference choices, the teacher's words around
        them) and the sheet-level F10 rows (gap, conflict); <sheets folder>/formats_<protocol>/. Resumable.
f5      on the accepted sheets: F5 integration plans in SB-C's layout for F3's reference selection, the teacher seeing
        the selected blocks' registry facts; kept by SB-C's structure checks made strict (nothing invented, every
        block grounded, most requirements in a flow); <sheets folder>/plans_<protocol>/: raw_f5.jsonl, f5.jsonl;
        report results/skill_f5_<teacher>_<sheet protocol>_<protocol>.json (counts only). Resumable.
rows    no model: training rows from the accepted F3, F10, F5 and F4 outputs (harness/skillrows.py, Q94), checked (no
        held-out or development block, no 13-word run shared with SB-Bench) and measured with each subject model's chat
        encoding; <sheets folder>/rows_<row protocol>_<sources key>/<format>.jsonl; report
        results/skill_rows_<teacher>_<sheet protocol>_<protocol>_<sources key>.json (the sources key: the F3/F10, F5 and
        F4 protocols read; an earlier build of the same name is set aside).

The protocol is fixed at G2 and the skill-stage teacher is chosen after its own smoke test (Q85, decision 7): until
config/training.yaml gates.g2 is true and config/skill_generation.yaml teacher.model names the key, only --smoke runs
are allowed. Smoke output goes to WORK/smoke/skill_data and WORK/smoke/results; real runs write to
WORK/skill_data/<version>/<teacher>/<protocol version>/: raw_sheets.jsonl (every attempt with the teacher's text),
sheets.jsonl (accepted sheets), jobs.jsonl. The report (results/skill_sheets_<teacher>_<protocol>.json) holds counts
and timings only. Sheets are not training rows: F3, F4, F5, F8 and F10 rows are made from them later, and a person
checks 30 sheets (protocol `person_check`) before the dialogues are made.
"""
import argparse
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
from harness.common import RESULTS, SMOKE, WORK, jdump, jl_append, jl_read, now, release, setup_env  # noqa: E402
from harness import p5 as P  # noqa: E402
from harness import skillgen as G  # noqa: E402
from harness import skilltopup as TU  # noqa: E402

import yaml  # noqa: E402

S = G.SCFG
K = P.KCFG
REGISTRY = WORK / "registry" / "registry.sqlite"
SB = WORK / "eval" / "sbbench"
OUT_BASE = (WORK / "smoke" if SMOKE else WORK) / Path(S["work_dir"]).name / S["version"]


def log(*a):
    print(now()[11:19], *a, flush=True)


def blocks():
    con = sqlite3.connect(f"file:{REGISTRY}?mode=ro", uri=True)
    return {r[0]: {"name": r[1], "split": r[2], "one_line": r[3] or ""}
            for r in con.execute("SELECT id, name, split, one_line FROM blocks")}


def trained_blocks(rows):
    from harness.formats import heldout_blocks
    tcfg = yaml.safe_load((KIT / "config" / "training.yaml").read_text(encoding="utf-8"))
    dev = set((tcfg.get("dev") or {}).get("blocks") or [])
    held = heldout_blocks() | {b for b, r in rows.items() if "held" in str(r["split"])}
    return {b for b in rows if b not in held and b not in dev}


def sbbench_texts(lib):
    """Every SB-Bench text a training sheet must not share a 13-word run with: items of every part, the library's
    requirement templates, businesses and traps."""
    out = []
    for p in sorted((SB / "items").glob("*.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                out.append(json.dumps(json.loads(line), ensure_ascii=False))
    for v in lib["needs"].values():
        out += [str(x) for x in v.get("reqs") or []]
    for v in (lib.get("traps") or {}).values():
        out.append(json.dumps(v, ensure_ascii=False))
    for b in lib.get("businesses") or []:
        out.append(json.dumps(b, ensure_ascii=False))
    return out


def forbidden_names(rows, lib):
    names = {r["name"] for r in rows.values() if r["name"]} | set(rows)
    names |= {b["name"] for b in lib.get("businesses") or []}
    cards = WORK / "eval" / "sbbench" / "src" / "pricing_cards"
    for p in sorted(cards.glob("G*.json")):
        for c in json.loads(p.read_text(encoding="utf-8"))["cards"]:
            names |= {c["product"], c.get("vendor") or ""}
    return sorted(n for n in names if n)


def teacher_spec(key):
    cands = K["teacher"]["candidates"]
    if key not in cands:
        sys.exit(f"teacher {key} is not a candidate in config/knowledge_generation.yaml")
    if not SMOKE:
        g2 = (yaml.safe_load((KIT / "config" / "training.yaml").read_text(encoding="utf-8")).get("gates") or {}).get("g2")
        if not g2:
            sys.exit("the skill-stage protocol is fixed at G2 (runbook Q85): before G2 only --smoke runs are allowed")
        if S["teacher"]["model"] != key:
            sys.exit(f"config/skill_generation.yaml teacher.model is {S['teacher']['model']!r}: the skill-stage teacher "
                     "is chosen after its smoke test; only --smoke runs until it names " + key)
    spec = dict(cands[key])
    path = WORK / spec["path"]
    if not path.exists():
        sys.exit(f"teacher {key} not found at {path}")
    judges = yaml.safe_load((KIT / "config" / "syc2_instruments.yaml").read_text(encoding="utf-8"))["judges"]
    if key in judges:
        spec.update({"hf_id": judges[key]["id"], "revision": judges[key]["revision"]})
    return spec, path


def load_teacher(key, token_budget=None):
    import mlx.core as mx
    from mlx_lm import load
    from harness.generate import _generate
    spec, path = teacher_spec(key)
    cfg = {"fix_mistral_regex": True} if spec.get("family") == "mistral" else None
    model, tok = load(str(path), tokenizer_config=cfg)

    def gen(prompts, seed):
        mx.random.seed(seed)
        return _generate(model, tok, spec["model_key"], prompts, batch=K["teacher"]["batch"],
                         token_budget=token_budget or K["teacher"]["token_budget"])
    gen.model, gen.tok = model, tok             # the dialogue stage drives the model through SB-E's loop
    return gen, spec


def count_fn(tok, model_key):
    from harness import chat

    def count(messages, system=None):
        try:
            return len(chat.encode(tok, model_key, messages, add_generation_prompt=True, system=system))
        except Exception:           # a template that rejects a role order: a character estimate (as e2_sbbench)
            return sum(len(m["content"]) for m in messages) // 3 + len(system or "") // 3
    return count


def stage_dialogues(a, out, terms, grams):
    """F4 (design 5.6 step 2; harness/skilldlg.py): two owner personas per accepted sheet, the teacher as owner and as
    expert in SB-E's loop, matched by dialogue.matcher, kept by the protocol's keep rule; failed slots tried again."""
    import mlx.core as mx
    from harness import judge as JG
    from harness import sbbench as sb
    from harness import skilldlg as D
    from harness.generate import Prompt, _generate
    from harness.guard import Guard
    matcher = D.DLG["matcher"]
    if matcher == a.teacher:
        sys.exit(f"the matcher ({matcher}) may not be the teacher: the teacher would grade its own dialogues")
    if not (out / "sheets.jsonl").exists():
        sys.exit(f"no accepted sheets in {out}: run --stage sheets first")
    sheets = [json.loads(x) for x in (out / "sheets.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    sheets = sheets[: a.limit] if a.limit else sheets
    dproto = D.protocol_version()                          # taken once: a later edit of the module cannot split a run
    ddir = out / f"dialogues_{dproto}"
    mdir = ddir / "match"
    mdir.mkdir(parents=True, exist_ok=True)
    raw_p, keep_p, queue_p = ddir / "raw_dialogues.jsonl", ddir / "keep.jsonl", mdir / "judge_queue.jsonl"
    attempts = min(a.attempts or D.DLG["attempts_per_persona"], D.DLG["attempts_per_persona"])
    by_sheet = {s["id"]: s for s in sheets}
    slots = [(s["id"], k) for s in sheets for k in D.PERSONA_KINDS]
    log(f"F4 dialogues {dproto} teacher {a.teacher} matcher {matcher}: {len(sheets)} sheets, "
        f"{len(slots)} persona slots, at most {attempts} attempts, out {ddir}")
    pe = sb.CFG["parts"]["E"]
    t0, jobs = now(), []
    with Guard(f"skill_dialogues_{a.teacher}") as guard:
        for att in range(1, attempts + 1):
            decided = {r["id"]: r for r in jl_read(keep_p)}
            kept_slots = {r["slot"] for r in decided.values() if r["kept"]}
            made = {r["id"] for r in jl_read(raw_p)}
            todo = [D.owner_item(by_sheet[sid], k, att) for sid, k in slots
                    if D.slot_id(sid, k) not in kept_slots
                    and all(f"{D.slot_id(sid, k)}-a{n}" in decided for n in range(1, att))]
            gen_items = [it for it in todo if it["id"] not in made]
            if gen_items:                                  # ---- the teacher plays owner and expert
                gen_fn, spec = load_teacher(a.teacher)
                model_key = spec["model_key"]
                tcount = None
                tw0 = time_now()
                for kind in D.PERSONA_KINDS:
                    items = [it for it in gen_items if it["persona_kind"] == kind]
                    if not items:
                        continue
                    model, tok = gen_fn.model, gen_fn.tok
                    tcount = tcount or count_fn(tok, model_key)

                    def cell_gen(cell_id, reqs):
                        guard.safe_point()
                        mx.random.seed(D.cell_seed(S["seed"], f"{kind}|{cell_id}", att))
                        prompts = [Prompt(key=r.key, messages=r.messages, system=r.system, greedy=False,
                                          max_tokens=r.max_tokens, meta=r.meta) for r in reqs]
                        return {r["key"]: r for r in _generate(model, tok, model_key, prompts, batch=K["teacher"]["batch"],
                                                              token_budget=K["teacher"]["token_budget"])}
                    toks = dict(pe["max_new_tokens"], owner=D.OWNER_TOKENS[kind])
                    expert_gen = (lambda cell, reqs, g=cell_gen: g(cell, D.expert_requests(reqs)))   # revision 1
                    recs = sb.run_sbe(expert_gen, cell_gen, items, tcount, D.DLG["context_tokens"],
                                      owner_context=D.DLG["context_tokens"], max_turns=D.DLG["max_expert_turns"],
                                      tok=toks, log=lambda m, k=kind: log(f"attempt {att} {k}: {m}"))
                    by = {it["id"]: it for it in items}
                    for r in recs:
                        it = by[r["id"]]
                        jl_append(raw_p, {"id": r["id"], "slot": it["slot"], "attempt": att, "persona": kind,
                                          "time": now(), "opening": it["owner"]["opening"],   # F4 rows rebuild
                                          "record": r})                                       # the builder's view
                jobs.append({"attempt": att, "role": "teacher", "items": len(gen_items),
                             "wall_s": round(time_now() - tw0, 1)})
                model = tok = cell_gen = gen_fn = None      # the teacher leaves memory before the matcher loads
                release()
            # ---- matching: judge rows for every new record with a sheet; the others are decided at once
            raws = {r["id"]: r for r in jl_read(raw_p) if r["attempt"] == att}
            queued = {e["key"] for e in jl_read(queue_p)}
            run_id = f"F4-{dproto}"
            for it in todo:
                rec = raws[it["id"]]["record"]
                if rec["status"] == "sheet":
                    for e in D.judge_rows(it, rec, run_id):
                        if e["key"] not in queued:
                            jl_append(queue_p, e)
            tw0 = time_now()
            n = JG.judge_runs([mdir], matcher, guard=guard, log=log)
            release()
            jobs.append({"attempt": att, "role": "matcher", "rows": n, "wall_s": round(time_now() - tw0, 1)})
            scores = D.scores_from(jl_read(mdir / f"judge_{matcher}.jsonl"), jl_read(queue_p))
            decided = {r["id"] for r in jl_read(keep_p)}
            for it in todo:
                if it["id"] in decided:
                    continue
                ok, why, m = D.keep(it, raws[it["id"]]["record"], scores.get(it["id"], {}), terms, grams)
                jl_append(keep_p, {"id": it["id"], "slot": it["slot"], "attempt": att, "persona": it["persona_kind"],
                                   "sector": it["sheet"]["business"]["sector"],
                                   "size_band": it["sheet"]["spec"]["size_band"], "kept": ok, "why": why, **m})
            log(f"attempt {att}: {len({r['slot'] for r in jl_read(keep_p) if r['kept']})} of {len(slots)} slots kept so far")
    peak = getattr(guard, "peak_gb", None)
    dec = jl_read(keep_p)
    kept = {r["id"] for r in dec if r["kept"]}
    raws = {r["id"]: r for r in jl_read(raw_p)}
    with open(ddir / "dialogues.jsonl", "w", encoding="utf-8") as f:
        for i in sorted(kept):
            f.write(json.dumps(raws[i], ensure_ascii=False) + "\n")
    jl_append(ddir / "jobs.jsonl", {"time": now(), "start": t0, "jobs": jobs, "peak_gb": peak})
    kept_rows = [r for r in dec if r["kept"]]
    recs = [r["record"] for r in raws.values()]
    rep = {"what": "skill-stage F4 dialogues (design 5.6 step 2): counts and timings only", "made": now(),
           "teacher": a.teacher, "matcher": matcher, "sheet_protocol": out.name,
           "dialogue_protocol": dproto, "smoke": SMOKE, "sheets": len(sheets), "slots": len(slots),
           "attempts_allowed": attempts, "kept_slots": len({r["slot"] for r in kept_rows}),
           "kept_by_attempt": dict(Counter(r["attempt"] for r in kept_rows)),
           "kept_by_persona": dict(Counter(r["persona"] for r in kept_rows)),
           "kept_by_sector": dict(Counter(r["sector"] for r in kept_rows)),
           "kept_by_size_band": dict(Counter(r["size_band"] for r in kept_rows)),
           "dropped_why": dict(Counter(r["why"] for r in dec if not r["kept"]).most_common()),
           "dialogues_made": len(dec),
           "mean_recall_all": round(sum(r["recall"] for r in dec) / max(1, len(dec)), 3),
           "mean_turns_all": round(sum(r["turns"] or 0 for r in dec) / max(1, len(dec)), 2),
           "status": dict(Counter(r["status"] for r in recs)),
           "tokens": {"expert": sum(r.get("builder_tokens", 0) for r in recs),
                      "owner": sum(r.get("owner_tokens", 0) for r in recs)},
           "jobs": jobs, "peak_gb": peak}
    p = RESULTS / f"skill_dialogues_{a.teacher}_{out.name}_{dproto}.json"
    jdump(rep, p)
    log("report:", json.dumps({k: rep[k] for k in ("slots", "kept_slots", "kept_by_attempt", "dropped_why",
                                                   "mean_recall_all", "mean_turns_all", "tokens")}))


def stage_topup(out):
    """No model: the top-up's next step from the current dialogue protocol's kept dialogues and the specs drawn."""
    from harness import skilldlg as D
    drawn = max([r.get("specs", 0) for r in jl_read(out / "jobs.jsonl") if r.get("specs")] or [0])
    keep_p = out / f"dialogues_{D.protocol_version()}" / "keep.jsonl"
    kept = len({r["slot"] for r in jl_read(keep_p) if r.get("kept")}) if keep_p.exists() else 0
    nxt = TU.next_upto(kept, drawn)
    log(f"top-up {out.name}: specs drawn {drawn}, F4 kept {kept}: {nxt['reason']}")
    print(json.dumps(dict(nxt, specs_drawn=drawn, kept_dialogues=kept, folder=str(out))))


def stage_single(a, out, terms, grams, rows, trained):
    """F3 (block selection) or the sheet-level F10 (abstention) on the accepted sheets (harness/skillfmt.py)."""
    from harness import skillfmt as F
    from harness.guard import Guard
    if not (out / "sheets.jsonl").exists():
        sys.exit(f"no accepted sheets in {out}: run --stage sheets first")
    sheets = [json.loads(x) for x in (out / "sheets.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    sheets = sheets[: a.limit] if a.limit else sheets
    base = TU.base_keys(G.sheet_specs(LIB["needs"], trained))         # the top-up's extra sheets get no F3 or F10
    sheets = [s for s in sheets if s["id"] in base]
    fproto = F.protocol_version()                          # taken once
    fdir = out / f"formats_{fproto}"
    one_line = {b: r["one_line"] for b, r in rows.items() if b in trained}
    items = []
    for s in sheets:
        rs, trap_req, _ = F.sheet_for_reading(s)
        ref = F.reference(rs, trap_req, LIB["needs"], trained)
        if a.stage == "f3":
            items.append({"key": s["id"], "read_sheet": rs, "ref": ref, "concerns": F.concerns(s, trap_req)})
        else:
            items += F.f10_items(s, ref)
    if a.stage == "f3":
        build = lambda it: F.f3_prompt(it["read_sheet"], it["ref"], it["concerns"], one_line)  # noqa: E731
        check = lambda it, t: F.check_f3(t, it["ref"], it["concerns"], terms, grams)  # noqa: E731
        system, max_tokens = F.SYSTEM_F3, 2048
    else:
        build, system, max_tokens = F.f10_prompt, F.SYSTEM_F10, 512
        check = lambda it, t: F.check_f10(t, it, terms, grams)  # noqa: E731
    log(f"{a.stage} {fproto} teacher {a.teacher}: {len(sheets)} sheets, {len(items)} items, out {fdir}")
    raw = fdir / f"raw_{a.stage}.jsonl"
    with Guard(f"skill_{a.stage}_{a.teacher}") as guard:
        gen, spec = load_teacher(a.teacher)
        job = P.run_items(items, build, check, gen, raw, system=system, max_tokens=max_tokens, guard=guard, log=log,
                          seed=S["seed"], stage=a.stage)
        gen = None
    release()
    done = {k: res for k, (res, _) in P.outcomes(raw).items() if res is not None}
    keep_fields = ("key", "sheet", "kind", "read_sheet", "ref", "concerns", "question", "a", "b", "choice")
    with open(fdir / f"{a.stage}.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            if it["key"] in done:
                f.write(json.dumps({**{k: it[k] for k in keep_fields if k in it}, "answer": done[it["key"]]},
                                   ensure_ascii=False) + "\n")
    counts = P.stage_counts(items, raw)
    rep = {"what": f"skill-stage {a.stage.upper()} rows (design 5.6): counts and timings only", "made": now(),
           "teacher": a.teacher, "teacher_id": spec.get("hf_id"), "sheet_protocol": out.name,
           "format_protocol": fproto, "smoke": SMOKE, "sheets": len(sheets), "items": len(items),
           "job": dict(job, peak_gb=getattr(guard, "peak_gb", None)), "counts": counts,
           "by_kind": dict(Counter(it.get("kind", "f3") for it in items)),
           "accepted_by_kind": dict(Counter(it.get("kind", "f3") for it in items if it["key"] in done))}
    if a.stage == "f3":
        rep["choices"] = dict(Counter("block" if e["choice"] not in ("build", "external") else e["choice"]
                                      for it in items for e in it["ref"]))
    jdump(rep, RESULTS / f"skill_{a.stage}_{a.teacher}_{out.name}_{fproto}.json")
    log("report:", json.dumps({k: rep[k] for k in ("items", "counts", "by_kind", "accepted_by_kind")}))


def stage_plans(a, out, terms, grams, rows, trained):
    """F5 (integration plans) on the accepted sheets (harness/skillplan.py)."""
    from harness import sbbench as sb
    from harness import skillfmt as F
    from harness import skillplan as PLN
    from harness.guard import Guard
    if not (out / "sheets.jsonl").exists():
        sys.exit(f"no accepted sheets in {out}: run --stage sheets first")
    sheets = [json.loads(x) for x in (out / "sheets.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    sheets = sheets[: a.limit] if a.limit else sheets
    proto = PLN.protocol_version()
    pdir = out / f"plans_{proto}"
    pdir.mkdir(parents=True, exist_ok=True)
    names = {b: r["name"] for b, r in rows.items()}
    con = sqlite3.connect(f"file:{REGISTRY}?mode=ro", uri=True)
    shared = sorted(r[0] for r in con.execute("SELECT id FROM blocks WHERE shared = 1") if r[0] in trained)
    items = []
    for whole in sheets:
        s = PLN.plan_sheet(whole)                           # revision 3: the SB-C-sized part (plans.sheet)
        rs, trap_req, _ = F.sheet_for_reading(s)
        ref = F.reference(rs, trap_req, LIB["needs"], trained)
        text = {r["id"]: r["text"] for r in rs["requirements"]}
        ctx = {b: PLN.block_context(con, b, " ".join(text[r] for r in reqs)) for b, reqs in PLN.selection(ref).items()}
        items.append({"key": s["id"], "read_sheet": rs, "ref": ref, "concerns": F.concerns(s, trap_req),
                      "context": ctx, "shared": shared,
                      "part": [len(s["requirements"]), len(whole["requirements"])]})
    con.close()
    facts = sb.RegistryFacts(REGISTRY)
    raw = pdir / "raw_f5.jsonl"

    def build(it):
        """The F5 prompt; with plans.repair, after a failed attempt the repair prompt (revision 2), unless that attempt
        repeated an earlier one (revision 5): harness/skillplan.next_prompt."""
        earlier = [r for r in jl_read(raw) if r["key"] == it["key"]] if raw.exists() else []
        return PLN.next_prompt(PLN.f5_prompt(it, names), earlier,
                               lambda t: PLN.feedback(t, it, facts, terms, grams))
    check = lambda it, t: PLN.check_f5(t, it, facts, terms, grams)  # noqa: E731
    log(f"f5 {proto} teacher {a.teacher}: {len(sheets)} sheets, shared blocks {shared}, longest prompt "
        f"{max((len(build(it)) for it in items), default=0):,} characters, out {pdir}")
    t0 = now()
    with Guard(f"skill_f5_{a.teacher}") as guard:
        gen, spec = load_teacher(a.teacher, token_budget=PLN.PL["token_budget"])
        job = P.run_items(items, build, check, gen, raw, system=PLN.SYSTEM_F5, max_tokens=PLN.PL["max_new_tokens"],
                          guard=guard, log=log, seed=S["seed"], stage="f5")
        gen = None
    peak, pauses = getattr(guard, "peak_gb", None), len(getattr(guard, "pauses", None) or [])       # set on exit
    release()
    done = {k: res for k, (res, _) in P.outcomes(raw).items() if res is not None}
    meas = []
    with open(pdir / "f5.jsonl", "w", encoding="utf-8") as f:
        for it in items:
            if it["key"] in done:
                m = PLN.plan_measures(done[it["key"]], it, facts)
                meas.append(m)
                f.write(json.dumps({"key": it["key"], "sheet": it["key"], "read_sheet": it["read_sheet"],
                                    "ref": it["ref"], "concerns": it["concerns"], "shared": it["shared"],
                                    "plan": done[it["key"]], "measures": m}, ensure_ascii=False) + "\n")
    jl_append(pdir / "jobs.jsonl", {"time": now(), "start": t0, "sheets": len(sheets), **job, "peak_gb": peak,
                                    "pauses": pauses})

    def mean(k):
        return round(sum(m[k] for m in meas) / len(meas), 3) if meas else None
    rep = {"what": "skill-stage F5 integration plans (design 6.4, 5.6): counts and timings only", "made": now(),
           "teacher": a.teacher, "teacher_id": spec.get("hf_id"), "sheet_protocol": out.name,
           "plan_protocol": proto, "smoke": SMOKE, "sheets": len(sheets), "items": len(items),
           "job": dict(job, peak_gb=peak, pauses=pauses), "counts": P.stage_counts(items, raw),
           "selected_blocks_per_plan": round(sum(len(it["context"]) for it in items) / max(1, len(items)), 2),
           "requirements_per_sheet": {"plan": [it["part"][0] for it in items], "whole": [it["part"][1] for it in items]},
           "accepted": {"plans": len(meas), "structure_mean": mean("structure"), "coverage_mean": mean("coverage"),
                        "flows_mean": mean("flows"), "new_components_mean": mean("new_components"),
                        "registry_references_mean": mean("n_references"), "chars": [m["chars"] for m in meas]},
           "longest_reply_tokens": max((r.get("n_tokens") or 0 for r in jl_read(raw)), default=0)}
    jdump(rep, RESULTS / f"skill_f5_{a.teacher}_{out.name}_{proto}.json")
    log("report:", json.dumps({k: rep[k] for k in ("items", "counts", "accepted")}))


def stage_rows(a, out, rows, trained):
    """Training rows from the accepted F3, F10, F5 and F4 outputs (harness/skillrows.py, Q94); no model. Rows are
    checked (no held-out or development block named, no 13-word run shared with SB-Bench), written to
    <sheets folder>/rows_<row protocol>_<sources key>/<format>.jsonl, and measured with every subject model's chat encoding (the
    trainer drops a chat row over seq_len: config/training.yaml packing.long_chat)."""
    from statistics import median
    from harness import skilldlg as D
    from harness import skillfmt as F
    from harness import skillplan as PLN
    from harness import skillrows as RP
    from harness.formats import TCFG, Encoder, dev_blocks, heldout_blocks, load_tokenizer, stage_seq
    rproto = RP.protocol_version()

    def sub(prefix, proto):
        want = out / f"{prefix}_{proto}"
        if want.exists() or not a.sheets:
            return want
        found = sorted(out.glob(f"{prefix}_*"), key=lambda q: q.stat().st_mtime)      # --sheets (smoke): the newest
        return found[-1] if found else want
    want = {"formats": F.protocol_version(), "plans": PLN.protocol_version(), "dialogues": D.protocol_version()}
    for pair in filter(None, (a.from_ or "").split(",")):           # --from (smoke only): named source protocols
        k, v = pair.split("=", 1)
        if k not in want:
            sys.exit(f"--from: unknown source {k}")
        want[k] = v
    src = {k: sub(k, v) for k, v in want.items()}
    for k, v in src.items():
        if a.from_ and k in a.from_ and not v.exists():
            sys.exit(f"--from: no folder {v}")
    proto_of = {k: v.name.split("_", 1)[1] for k, v in src.items()}
    import hashlib
    skey = hashlib.sha256("|".join(f"{k}={proto_of[k]}" for k in sorted(proto_of)).encode()).hexdigest()[:8]
    rdir = out / f"rows_{rproto}_{skey}"         # 15 Dec 22:1x: named after the row layout and its sources (queue 40
    report = RESULTS / f"skill_rows_{a.teacher}_{out.name}_{rproto}_{skey}.json"    # had replaced round 3's rows)
    stamp = now().replace(":", "")[:15]
    for old in (rdir, report):                    # rule 8: an earlier build of the same name is set aside, not replaced
        if old.exists():
            old.rename(old.with_name(f"{old.stem}-set-aside-{stamp}{old.suffix}"))
    rdir.mkdir(parents=True, exist_ok=True)
    names = {b: r["name"] for b, r in rows.items()}
    held_dev = heldout_blocks() | {b for b, r in rows.items() if "held" in str(r["split"])} | set(dev_blocks())
    forbidden = G.block_terms({b: names[b] for b in held_dev if b in names})
    grams = G.sbbench_ngrams(sbbench_texts(LIB))
    base = {"teacher": a.teacher, "sheet_protocol": out.name, "row_protocol": rproto, "config_version": S["version"]}

    def read(folder, name):
        return jl_read(folder / name) if (folder / name).exists() else []
    dl = read(src["dialogues"], "dialogues.jsonl")
    made = {"F3": RP.f3_rows(read(src["formats"], "f3.jsonl"), names, trained,
                             dict(base, format_protocol=proto_of["formats"])),
            "F10": RP.f10_rows(read(src["formats"], "f10.jsonl"), dict(base, format_protocol=proto_of["formats"])),
            "F5": RP.f5_rows(read(src["plans"], "f5.jsonl"), names, trained, dict(base, plan_protocol=proto_of["plans"])),
            "F4": RP.f4_rows(dl, D.DLG["max_expert_turns"], dict(base, dialogue_protocol=proto_of["dialogues"]))}
    f4_skipped = Counter(RP.f4_skip(d) for d in dl if RP.f4_skip(d))
    kept, refused = {}, {}
    for fmt, rs in made.items():
        refused[fmt] = Counter()
        kept[fmt] = []
        for r in rs:
            why = RP.check_row(r, forbidden, grams)
            (kept[fmt].append(r) if why == "ok" else refused[fmt].update([why]))
        with open(rdir / f"{fmt}.jsonl", "w", encoding="utf-8") as f:
            for r in kept[fmt]:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    log(f"rows {rproto} from {', '.join(f'{k} {v.name}' for k, v in src.items())}: "
        + ", ".join(f"{k} {len(v)}" for k, v in kept.items()) + f"; refused {dict((k, dict(v)) for k, v in refused.items() if v)}"
        + f"; F4 dialogues skipped {dict(f4_skipped)}")
    census = {}
    for key in a.census.split(","):
        enc = Encoder(load_tokenizer(key), key, seq_len=stage_seq("skill")[0])     # the skill stage's (Q95)
        census[key] = {}
        for fmt, rs in kept.items():
            lens, ans = [], []
            for r in rs:
                ids, mask = enc.chat(r["messages"], r.get("system"))
                lens.append(len(ids))
                ans.append(sum(mask))
            if not lens:
                census[key][fmt] = {"rows": 0}
                continue
            srt = sorted(lens)
            census[key][fmt] = {"rows": len(lens), "tokens": sum(lens), "answer_tokens": sum(ans),
                                "median": int(median(lens)), "p90": srt[min(len(srt) - 1, int(0.9 * len(srt)))],
                                "max": srt[-1], "fit_seq_len": round(sum(1 for x in lens if x <= enc.L) / len(lens), 3)}
        log(f"census {key}: " + json.dumps(census[key]))
    rep = {"what": "skill-stage training rows (design 6.4; Q94): counts and token lengths only", "made": now(),
           "teacher": a.teacher, "sheet_protocol": out.name, "row_protocol": rproto, "sources": proto_of,
           "sources_key": skey, "folder": rdir.name, "smoke": SMOKE,
           "seq_len": stage_seq("skill")[0], "long_chat": TCFG["packing"]["long_chat"],
           "rows": {k: len(v) for k, v in kept.items()}, "refused": {k: dict(v) for k, v in refused.items()},
           "f4_dialogues": len(dl), "f4_dialogues_skipped": dict(f4_skipped),
           "f4_rows_by_kind": dict(Counter(r["kind"] for r in kept["F4"])),
           "f10_rows_by_kind": dict(Counter(r["kind"] for r in kept["F10"])), "census": census}
    jdump(rep, report)


def time_now():
    import time
    return round(time.time(), 1)


def plan_counts(specs):
    return {"sheets": len(specs), "by_sector": dict(Counter(s["sector"] for s in specs)),
            "by_size_band": dict(Counter(s["size_band"] for s in specs)),
            "requirements": sum(s["requirements"] for s in specs),
            "needs_per_sheet": dict(sorted(Counter(len(s["needs"]) for s in specs).items())),
            "sheets_with_a_gap_need": sum(1 for s in specs if set(s["needs"]) & set(G.gap_needs(LIB["needs"]))),
            "traps": dict(Counter(k for s in specs for k in s["trap_kinds"])),
            "need_use": dict(Counter(n for s in specs for n in s["needs"]).most_common())}


def main():
    global LIB
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["plan", "sheets", "dialogues", "f3", "f10", "f5", "rows", "topup"])
    ap.add_argument("--attempts", type=int, default=None, help="dialogues: at most this many attempts per persona "
                    "(default: the protocol's attempts_per_persona)")
    ap.add_argument("--teacher", default=None)
    ap.add_argument("--limit", type=int, default=None, help="only the first N specs (smoke tests)")
    ap.add_argument("--upto", type=int, default=None, help="sheets: draw specs 1..N under the top-up (config top_up: "
                    "sheets.n, then steps of top_up.step up to top_up.max_sheets); default sheets.n")
    ap.add_argument("--smoke", action="store_true", help="output under WORK/smoke; required before G2")
    ap.add_argument("--sheets", default=None, help="rows (smoke only): this sheet folder instead of the current sheet "
                    "protocol's, and in it the newest output folder of each kind when the current protocol's is missing")
    ap.add_argument("--census", default="m0,m1a,m2,m1b", help="rows: the models whose chat encoding measures the rows")
    ap.add_argument("--from", dest="from_", default=None, help="rows (smoke only): source protocols to read instead of "
                    "the current ones, e.g. plans=9d3a5b85f3fc,dialogues=7f5f15d4c72c")
    a = ap.parse_args()
    setup_env(offline=True)
    LIB = yaml.safe_load((SB / "src" / "library.yaml").read_text(encoding="utf-8"))
    rows = blocks()
    trained = trained_blocks(rows)
    try:
        upto = TU.check_upto(a.upto)
    except ValueError as e:
        sys.exit(str(e))
    specs = G.sheet_specs(LIB["needs"], trained, n=upto)
    if a.stage == "plan":
        print(json.dumps(plan_counts(specs), indent=1))
        return
    if not a.teacher:
        sys.exit("give --teacher (the skill-stage teacher is chosen after its smoke test)")
    teacher_spec(a.teacher)
    specs = specs[: a.limit] if a.limit else specs
    out = OUT_BASE / a.teacher / G.protocol_version()      # the sheet protocol, taken once: reports name the folder read
    if a.from_ and (not SMOKE or a.stage != "rows"):
        sys.exit("--from is for --stage rows in smoke runs only")
    if a.sheets:
        if not SMOKE or a.stage != "rows":
            sys.exit("--sheets is for --stage rows in smoke runs only")
        out = OUT_BASE / a.teacher / a.sheets
        if not out.exists():
            sys.exit(f"no sheet folder {out}")
    if a.stage == "rows":
        return stage_rows(a, out, rows, trained)
    if a.stage == "topup":
        return stage_topup(out)
    out.mkdir(parents=True, exist_ok=True)
    names, terms = forbidden_names(rows, LIB), G.block_terms({b: r["name"] for b, r in rows.items()})
    grams = G.sbbench_ngrams(sbbench_texts(LIB))
    if a.stage == "dialogues":
        return stage_dialogues(a, out, terms, grams)
    if a.stage in ("f3", "f10"):
        return stage_single(a, out, terms, grams, rows, trained)
    if a.stage == "f5":
        return stage_plans(a, out, terms, grams, rows, trained)
    log(f"skill sheets {S['version']} teacher {a.teacher} specs {len(specs)} protocol {out.name} "
        f"out {out} | forbidden names {len(names)} | block terms {len(terms)} | SB-Bench 13-grams {len(grams):,}")
    from harness.guard import Guard
    t0 = now()
    with Guard(f"skill_sheets_{a.teacher}") as guard:
        gen, spec = load_teacher(a.teacher)
        job = P.run_items(
            specs, G.sheet_prompt,
            lambda it, text: G.check_sheet(text, it, names, terms, grams),
            gen, out / "raw_sheets.jsonl", system=G.SYSTEM_SHEET, max_tokens=S["teacher"]["decoding"]["max_new_tokens"],
            guard=guard, log=log, seed=S["seed"], stage="sheets")
    peak, pauses = getattr(guard, "peak_gb", None), len(getattr(guard, "pauses", None) or [])   # set on exit
    release()
    done = {k: res for k, (res, _) in P.outcomes(out / "raw_sheets.jsonl").items() if res is not None}
    sheets = [done[s["key"]] for s in specs if s["key"] in done]
    with open(out / "sheets.jsonl", "w", encoding="utf-8") as f:
        for sh in sheets:
            f.write(json.dumps(sh, ensure_ascii=False) + "\n")
    jl_append(out / "jobs.jsonl", {"time": now(), "start": t0, "specs": len(specs), **job, "peak_gb": peak,
                                   "pauses": pauses})
    counts = P.stage_counts(specs, out / "raw_sheets.jsonl")
    rep = {"what": "skill-stage requirement sheets (design 5.6 step 1): counts and timings only", "made": now(),
           "teacher": a.teacher, "teacher_id": spec.get("hf_id"), "teacher_revision": spec.get("revision"), "protocol": out.name, "smoke": SMOKE, "specs": len(specs),
           "checks": {"forbidden_names": len(names), "block_terms": len(terms), "sbbench_13grams": len(grams)},
           "job": dict(job, peak_gb=peak, pauses=pauses), "counts": counts,
           "accepted": {"sheets": len(sheets), "requirements": sum(len(s["requirements"]) for s in sheets),
                        "ask_share": round(sum(1 for s in sheets for r in s["requirements"] if r["reveal"] == "ask")
                                           / max(1, sum(len(s["requirements"]) for s in sheets)), 3),
                        "traps": dict(Counter(t["type"] for s in sheets for t in s["traps"])),
                        "by_sector": dict(Counter(s["business"]["sector"] for s in sheets))},
           "longest_reply_tokens": max((r.get("n_tokens") or 0 for r in jl_read(out / "raw_sheets.jsonl")), default=0)}
    p = RESULTS / f"skill_sheets_{a.teacher}_{out.name}.json"
    jdump(rep, p)
    log("report:", json.dumps({k: rep[k] for k in ("specs", "job", "counts", "accepted")}))


if __name__ == "__main__":
    main()
