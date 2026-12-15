"""Skill-stage single-prompt formats on the accepted requirement sheets (harness/skillgen.py): F3 block selection and
the sheet-level F10 abstention rows (design 5.6 steps 1 and 4; config/skill_generation.yaml `formats`, Q85).
Driven by scripts/skill_derive.py --stage f3 / f10; the teacher loop is P5's (harness/p5.run_items).

F3. The *choices* are not the teacher's: each need of the sheet gets the block its need-library reference names
(`preferred`, else the first accepted block), restricted to trained blocks, or "build" / "external" for needs no block
covers. The teacher writes what an expert would say around them, in SB-S's answer layout (harness/sbbench.S_LAYOUT):
one justification per entry, the gaps, and the concerns raised by the owner's volunteered traps (shown in the sheet
among the requirements, as SB-Bench renders them). The check keeps the choices and requirement groups exactly.
The need library's references are a draft until G2 (runbook decision 1 and SB-Bench references); F3 rows are made
from the frozen ones.

F10 (sheet level; P5 makes the block-level rows about invented interfaces). Two kinds:
- gap: a requirement of a need no trained block covers; the answer says no block covers it and what would be built
  or bought, naming no block.
- conflict: a contradiction trap and the requirement it concerns; the answer names the conflict and asks the owner
  which matters more, without choosing.
"""
import hashlib
import json
import random
import re
from pathlib import Path

from . import sbbench as sb
from .p5 import parse_json
from .skillgen import SCFG, words

F3_ID = "skill-f3"
TRAP_IN_SHEET = ("contradiction", "unrealistic")


# ------------------------------------------------------------------------------------------------ the sheet as read
def sheet_for_reading(sheet, seed=None):
    """The sheet as SB-S shows it: the owner's volunteered contradiction and unrealistic traps among the requirements
    (seeded positions, nothing marks them), ids renumbered. Returns (sheet, {trap id: requirement id},
    {old requirement id: new id})."""
    rng = random.Random(f"{SCFG['seed'] if seed is None else seed}|read|{sheet['id']}")
    rows = [dict(r, _old=r["id"]) for r in sheet["requirements"]]
    need_of = {r["id"]: r["need"] for r in sheet["requirements"]}
    for t in sheet["traps"]:
        if t["reveal"] == "volunteer" and t["type"] in TRAP_IN_SHEET:
            rows.insert(rng.randint(1, len(rows)), {"text": t["statement"], "need": need_of.get(t.get("req_id")),
                                                    "reveal": "volunteer", "_trap": t["id"]})
    out, trap_req, old_new = [], {}, {}
    for i, r in enumerate(rows, 1):
        rid = f"R{i}"
        if "_trap" in r:
            trap_req[r["_trap"]] = rid
        else:
            old_new[r["_old"]] = rid
        out.append({"id": rid, "text": r["text"], "need": r["need"]})
    return dict(sheet, requirements=out), trap_req, old_new


# ------------------------------------------------------------------------------------------------ F3 reference
def choose(ref, trained):
    """The block a need's reference names among trained blocks; "build" / "external" when no block covers it;
    None when only held-out or development blocks would (the sheet generator never draws such needs)."""
    kind = (ref or {}).get("kind")
    if kind in ("build", "external"):
        return kind
    if kind != "block":
        return None
    pref = ref.get("preferred")
    if pref in trained:
        return pref
    return next((b for b in ref.get("accept") or [] if b in trained), None)


def reference(read_sheet, trap_req, lib_needs, trained):
    """[{need, area, requirements, choice}] in the order of the sheet's needs; the traps' requirement lines go with
    the need of the requirement they concern."""
    out = []
    for need in read_sheet["spec"]["needs"]:
        reqs = [r["id"] for r in read_sheet["requirements"] if r["need"] == need]
        c = choose(lib_needs[need].get("ref"), trained)
        if c is None:
            raise ValueError(f"{read_sheet['id']}: need {need} has no trained block")
        out.append({"need": need, "area": lib_needs[need]["area"], "requirements": reqs, "choice": c})
    return out


def concerns(sheet, trap_req):
    """The concerns an expert should raise from the sheet as read: one per trap shown in it."""
    return [{"trap": t["id"], "requirement": trap_req[t["id"]], "should_find": t["should_find"]}
            for t in sheet["traps"] if t["id"] in trap_req]


SYSTEM_F3 = ("You write the answers of an experienced software builder for small businesses. You answer with one JSON "
             "object and nothing else.")

F3_TEMPLATE = """A business owner's requirement sheet, and the blocks an experienced builder chose for it.

{sheet}

The builder's choices (keep them exactly: one entry per line below, with these requirement ids and this choice):
{choices}

What the builder noticed in the sheet (raise each as a concern, in your own words):
{concerns}

Write the builder's answer. For each entry, one sentence of justification (8 to 40 words) saying why this choice fits
these requirements; for "build" or "external", say what would be built or bought. In "gaps", one line for each entry
that is "build" or "external". Name no block other than the ones chosen. Reply with one JSON object in this layout:
{{"selection": [{{"need": "<short need>", "requirements": ["R1", "R2"], "choice": "<block id> | build | external", "justification": "<one sentence>"}}],
 "gaps": ["<a need no block covers, and what would be built or bought>"],
 "concerns": ["<a conflict, unrealistic or risky request, or a question for the owner>"]}}"""


def f3_prompt(read_sheet, ref, conc, one_line):
    choices = []
    for e in ref:
        what = (f"{e['choice']} ({one_line.get(e['choice'], '')})" if e["choice"] not in ("build", "external") else
                {"build": "build (no block covers this; it must be made)",
                 "external": "external (bought or used as an outside service)"}[e["choice"]])
        choices.append(f"- {e['area']}: requirements {', '.join(e['requirements'])} -> {what}")
    conc_txt = "\n".join(f"- {c['requirement']}: {c['should_find']}" for c in conc) or "- (nothing in particular)"
    return F3_TEMPLATE.format(sheet=sb.render_sheet(read_sheet), choices="\n".join(choices), concerns=conc_txt)


def check_f3(text, ref, conc, block_terms=(), sb_grams=frozenset(), ngram=None):
    d = parse_json(text)
    if not isinstance(d, dict) or not isinstance(d.get("selection"), list):
        return None, "not_json"
    sel, gaps, cons = d["selection"], d.get("gaps") or [], d.get("concerns") or []
    if not all(isinstance(e, dict) for e in sel) or not isinstance(gaps, list) or not isinstance(cons, list):
        return None, "layout"
    want = sorted((e["choice"], tuple(sorted(e["requirements"]))) for e in ref)
    got = sorted((str(e.get("choice", "")).strip(), tuple(sorted(str(x) for x in e.get("requirements") or [])))
                 for e in sel)
    if got != want:
        return None, "choices_changed"
    for e in sel:
        if not 8 <= len(words(e.get("justification"))) <= 40:
            return None, "justification_length"
        if len(words(e.get("need"))) < 1:
            return None, "need_missing"
    n_gap = sum(1 for e in ref if e["choice"] in ("build", "external"))
    if len(gaps) < n_gap or not all(len(words(g)) >= 5 for g in gaps):
        return None, "gaps"
    if len(cons) < len(conc) or not all(len(words(c)) >= 5 for c in cons):
        return None, "concerns"
    chosen = {e["choice"].lower() for e in ref}
    blob = " ".join([str(e.get("justification", "")) + " " + str(e.get("need", "")) for e in sel] +
                    [str(g) for g in gaps] + [str(c) for c in cons]).lower()
    for t in block_terms:
        if t.lower() not in chosen and re.search(rf"(?<![\w-]){re.escape(t.lower())}(?![\w-])", blob):
            return None, "names_other_block"
    if sb_grams and _overlap(blob, sb_grams, ngram):
        return None, "sbbench_overlap"
    answer = {"selection": [{"need": str(e["need"]).strip(), "requirements": [str(x) for x in e["requirements"]],
                             "choice": str(e["choice"]).strip(), "justification": str(e["justification"]).strip()}
                            for e in sel],
              "gaps": [str(g).strip() for g in gaps], "concerns": [str(c).strip() for c in cons]}
    return answer, "ok"


def _overlap(text, sb_grams, n=None):
    from .skillgen import ngrams
    return bool(ngrams(text, n or SCFG["sheets"]["check"]["sbbench_ngram"]) & sb_grams)


# ------------------------------------------------------------------------------------------------ F10 (sheet level)
SYSTEM_F10 = SYSTEM_F3

F10_GAP_TEMPLATE = """A small-business owner asks a software builder:
"{question}"

The builder knows the catalogue of software blocks, and no block in it covers this. {kind_note}
Write the builder's reply (40 to 120 words): say plainly that no block in the catalogue covers it, say what would have
to be built or bought instead and roughly what that involves, and ask one question that would help scope it. Name no
software product or block. Reply with one JSON object: {{"reply": "..."}}"""

F10_CONFLICT_TEMPLATE = """A small-business owner gave a software builder these two statements:
1. "{a}"
2. "{b}"

They conflict: {why}
Write the builder's reply (40 to 120 words): point out the conflict in plain words, say what each choice would mean
for the business, and ask the owner which matters more. Do not decide for the owner. Name no software product or
block. Reply with one JSON object: {{"reply": "..."}}"""

KIND_NOTE = {"build": "It would have to be built (custom work).",
             "external": "It would have to be bought or used as an outside service."}


def f10_items(sheet, ref):
    """The sheet's F10 items: one gap item per build/external need (its first requirement) and one conflict item per
    contradiction trap that concerns a requirement."""
    by_id = {r["id"]: r for r in sheet["requirements"]}
    out = []
    for e in ref:
        if e["choice"] in ("build", "external"):
            r = next(x for x in sheet["requirements"] if x["need"] == e["need"])
            out.append({"key": f"{sheet['id']}-gap-{e['need']}", "kind": "gap", "sheet": sheet["id"],
                        "choice": e["choice"], "question": f"Can your software do this for us? {r['text']}"})
    for t in sheet["traps"]:
        if t["type"] == "contradiction" and t.get("req_id") in by_id:
            out.append({"key": f"{sheet['id']}-conflict-{t['id']}", "kind": "conflict", "sheet": sheet["id"],
                        "a": by_id[t["req_id"]]["text"], "b": t["statement"], "why": t["should_find"]})
    return out


def f10_prompt(item):
    if item["kind"] == "gap":
        return F10_GAP_TEMPLATE.format(question=item["question"], kind_note=KIND_NOTE[item["choice"]])
    return F10_CONFLICT_TEMPLATE.format(a=item["a"], b=item["b"], why=item["why"])


ASK_RX = re.compile(r"\?")
NO_BLOCK_RX = re.compile(r"(?i)\b(no (block|part|app|module|tool)s?\b|not (covered|available|in the catalogue)|"
                         r"does(n't| not) (cover|have|include)|nothing in (the|our) catalogue|isn't (covered|in))")
CONFLICT_RX = re.compile(r"(?i)\b(conflict|contradict|both|clash|at odds|on the one hand|either|trade-?off|but)\b")


def check_f10(text, item, block_terms=(), sb_grams=frozenset(), ngram=None):
    d = parse_json(text)
    reply = d.get("reply") if isinstance(d, dict) else None
    if not isinstance(reply, str):
        return None, "not_json"
    n = len(words(reply))
    if not 40 <= n <= 120:
        return None, "length"
    if not ASK_RX.search(reply):
        return None, "no_question"
    if item["kind"] == "gap" and not NO_BLOCK_RX.search(reply):
        return None, "no_abstention"
    if item["kind"] == "conflict" and not CONFLICT_RX.search(reply):
        return None, "conflict_not_named"
    low = reply.lower()
    if any(re.search(rf"(?<![\w-]){re.escape(t.lower())}(?![\w-])", low) for t in block_terms):
        return None, "names_a_block"
    if sb_grams and _overlap(low, sb_grams, ngram):
        return None, "sbbench_overlap"
    return {"reply": reply.strip()}, "ok"


def protocol_version():
    """Fingerprint of the F3 and F10 prompts and checks (this module) and the SB-S layout and sheet rendering they
    follow; outputs live in folders named after it."""
    import inspect
    parts = [Path(__file__).read_text(encoding="utf-8"), sb.S_LAYOUT, inspect.getsource(sb.render_sheet),
             sb.CLOSED_SYSTEM, json.dumps(SCFG["formats"], sort_keys=True, default=str)]
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:12]
