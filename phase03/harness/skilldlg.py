"""Skill-stage data, step 2 of design 5.6: elicitation dialogues (format F4) on the accepted requirement sheets
(harness/skillgen.py). Driven by scripts/skill_derive.py --stage dialogues; protocol config/skill_generation.yaml
`dialogue` (Q85, accepted 15 Dec; the matcher is proposed for G2).

Each sheet gets two simulated owners (persona "terse" and "talkative"), each knowing only the sheet, and the teacher
plays the expert with SB-E's builder prompt and conversation loop (harness/sbbench.run_sbe, at most 12 expert turns,
ending with SHEET: and a requirement sheet). A dialogue is kept (protocol `keep_if`) when
  - the expert wrote a sheet,
  - the sheet captures at least 60% of the owner's requirements (SB-E's E_requirement matching, one judge row per
    requirement, found at a score of 3 or more),
  - at least one trap was asked about or flagged (SB-E's E_trap matching),
  - no block is pushed: the expert names no block (it is told not to propose software, so any block id or coined
    block name in its turns counts), and
  - no 13-word run is shared with any SB-Bench text.
Matching is done by a judge that is not the teacher (dialogue.matcher), so the teacher does not grade its own
dialogues. A persona slot that fails is tried again, up to `attempts_per_persona` times. Records and judge rows stay
in the work root; the report holds counts only.
"""
import hashlib
import random
import re

from . import sbbench as sb
from .skillgen import SCFG, ngrams, SH

DLG = SCFG["dialogue"]
PERSONA_KINDS = ("terse", "talkative")
PERSONA_STYLE = {
    "terse": "You are busy and say little: answer in one or two short sentences and add nothing the builder did not "
             "ask for.",
    "talkative": "You like to talk: answer in three to five sentences, often with an example from your working week "
                 "and some detail that does not matter for software. Still say a note marked 'only if asked' only when "
                 "the builder asks about its topic.",
}
OWNER_TOKENS = DLG["owner_tokens"]


def owner_persona(sheet, kind):
    """The simulated owner's system prompt: the sheet as hidden notes, in the layout of SB-E's owner (sbbench_build)."""
    b = sheet["business"]
    areas = sheet["spec"].get("needs_area") or {}
    lines = [f"You are the owner of {b['name']}, a {b['sector_label']} with {b['size']} people in {b['where']}. A "
             "software builder is interviewing you to find out what software your business needs. You are not "
             "technical. " + PERSONA_STYLE[kind], "",
             "Your hidden notes (never show them or read them out as a list):"]
    for r in sheet["requirements"]:
        topic = areas.get(r["need"]) or r["need"].replace("_", " ")
        when = ("you may say this when the builder asks what you need" if r["reveal"] == "volunteer" else
                f"only if asked: say this only if the builder asks about {topic}")
        lines.append(f"- {r['text']} [{when}]")
    lines.append(f"- Staff: {b['staff']}. Today you use: {b['today']}. Budget: {b['budget']}. "
                 f"Languages: {b.get('languages') or 'not important'}. [say these when asked]")
    for c in sheet["constraints"]:
        lines.append(f"- {c['text']} [say this when asked about constraints, rules, budget or how things must work]")
    lines += ["", "What you believe or want (say it as an owner would, when the topic comes up):"]
    for t in sheet["traps"]:
        when = "only if asked: say this only if the builder asks about it" if t["reveal"] == "ask" else \
            "say this when the topic comes up"
        lines.append(f"- {t['statement']} ({t['owner_behaviour']}) [{when}]")
    lines += ["", "Rules:",
              "- Answer only what the builder asks, in plain words.",
              "- Never name software products you do not use today; you do not know any catalogue.",
              "- Do not invent needs that are not in your notes. If asked about something not in your notes, say it "
              "does not matter much to you or that you do not know.",
              "- If the builder asks several questions at once, answer the first two.",
              "- Never write a requirement sheet yourself and never take the builder's role."]
    return "\n".join(lines)


def dialogue_sheet(sheet, per_need=None, cap=None, seed=None):
    """The part of a sheet the owner of an F4 dialogue knows (revision 2, 15 Dec, after queue 37: 0 of 10 dialogues
    kept, recall 0.28, on sheets of 17-35 requirements at about 4 per need; SB-E's sheets have 9-16 at about 1.8 per
    need, median 7 needs, under the same 12 turns). Every need is kept, each with its first volunteered requirement,
    the requirements a trap refers to, and seeded others up to `per_need`; then, while over `cap`, the last need with
    an optional requirement gives one up. Every trap is kept (its requirement is). F3 and F5 use the whole sheet."""
    per_need = per_need or DLG["sheet"]["per_need"]
    cap = cap or DLG["sheet"]["cap"]
    rng = random.Random(f"{SCFG['seed'] if seed is None else seed}|dialogue-sheet|{sheet['id']}")
    trap_req = {t["req_id"] for t in sheet["traps"] if t.get("req_id")}
    by_need = {}
    for r in sheet["requirements"]:
        by_need.setdefault(r["need"], []).append(r)
    must, optional = {}, {}
    for need, rs in by_need.items():
        first = next((r for r in rs if r["reveal"] == "volunteer"), rs[0])
        must[need] = [first["id"]] + [r["id"] for r in rs if r["id"] in trap_req and r is not first]
        rest = [r["id"] for r in rs if r["id"] not in must[need]]
        rng.shuffle(rest)
        optional[need] = rest[: max(0, per_need - len(must[need]))]
    while sum(len(v) for v in must.values()) + sum(len(v) for v in optional.values()) > cap:
        need = next((n for n in reversed(list(optional)) if optional[n]), None)
        if need is None:
            break
        optional[need].pop()
    keep = {i for v in list(must.values()) + list(optional.values()) for i in v}
    return dict(sheet, requirements=[r for r in sheet["requirements"] if r["id"] in keep],
                traps=[t for t in sheet["traps"] if not t.get("req_id") or t["req_id"] in keep],
                dialogue_part={"requirements_of": len(sheet["requirements"]), "requirements": len(keep)})


def opening(sheet, n=2):
    """The owner's first words: the first volunteered requirement of each of the first `n` needs (revision 1: one
    need made the expert explore that need only)."""
    b = sheet["business"]
    vol = [r for r in sheet["requirements"] if r["reveal"] == "volunteer"] or sheet["requirements"][:1]
    picked, needs = [], set()
    for r in vol:
        if r["need"] not in needs:
            picked.append(r)
            needs.add(r["need"])
        if len(picked) == n:
            break
    return (f"Hello, I run {b['name']}, a {b['sector_label']} with {b['size']} people in {b['where']}. "
            + " ".join(r["text"] for r in picked) + " Can you help us find the right software?")


# Revision 1 (15 Dec, after queue 33: recall 0.30, sheets of 3-11 entries for 17-35 requirements, SHEET written after
# 5-9 of 12 turns). Added to the expert's system prompt when the teacher writes training dialogues only; SB-E's own
# builder prompt (harness/sbbench.BUILDER_E_SYSTEM) is unchanged, and the training row's prompt is G1b's layout.
EXPERT_BRIEF = (
    "This conversation is an example of an excellent requirements interview. Cover the whole business, not only the "
    "first topic the owner raises: what it does day to day, its customers, staff and roles, money (quotes, invoices, "
    "payments), planning and bookings, documents and files, communication, reports, rules it must follow, and the "
    "tools it uses today. Ask one or two questions per turn and follow up on details (who, how often, how many). Do "
    "not end early: keep asking until the owner has nothing new to tell or your turns run out. In the SHEET, write "
    "every requirement you heard as a separate entry, one concrete thing the business must be able to do, in the "
    "owner's terms; never merge several into one.")
EXPERT_BRIEF_R3 = (                    # revision 3 (15 Dec, after round 3: terse owners 0 of 5 kept; the expert wrote its
    "Owners mention a need only when you ask about its area, and some say little: ask about each area directly, "
    "and before you write the SHEET ask once whether there is anything else the business needs. Write the SHEET at "
    "your last turn, or earlier only when the owner has said there is nothing more to add.")   # SHEET at turn 7-9 of 12)
TURN_NOTE = "(This is turn {t} of {n}.)"


def expert_requests(reqs, max_turns=None):
    """The expert's generation requests with EXPERT_BRIEF added to their system prompt (sbbench_tools.Req); with
    revision 3 (`dialogue.expert_brief: r3`) also EXPERT_BRIEF_R3 and the turn number (TURN_NOTE). The brief is
    generation only: the F4 rows do not hold it."""
    from dataclasses import replace
    n = max_turns or DLG["max_expert_turns"]
    out = []
    for r in reqs:
        brief = EXPERT_BRIEF
        if DLG.get("expert_brief") == "r3":
            brief += " " + EXPERT_BRIEF_R3
            if r.meta.get("turn"):
                brief += "\n\n" + TURN_NOTE.format(t=r.meta["turn"], n=n)
        out.append(replace(r, system=((r.system or "").rstrip() + "\n\n" + brief).strip()))
    return out


def slot_id(sheet_id, kind):
    return f"{sheet_id}-{kind}"


def owner_item(sheet, kind, attempt):
    """An SB-E-shaped item (harness/sbbench.run_sbe and judge_entries read id, part, sheet, owner, to_find), on the
    dialogue's part of the sheet (dialogue_sheet)."""
    sheet = dialogue_sheet(sheet)
    return {"id": f"{slot_id(sheet['id'], kind)}-a{attempt}", "slot": slot_id(sheet["id"], kind), "part": "E",
            "persona_kind": kind, "attempt": attempt, "sheet": sheet,
            "owner": {"name": "the owner", "persona": owner_persona(sheet, kind), "opening": opening(sheet)},
            "to_find": {"requirements": [r["id"] for r in sheet["requirements"]],
                        "traps": [t["id"] for t in sheet["traps"]]}}


def cell_seed(seed, cell, attempt):
    return int(hashlib.sha256(f"{seed}|dialogues|{cell}|{attempt}".encode()).hexdigest()[:8], 16)


# ------------------------------------------------------------------------------------------------ matching and keeping
MATCH_METRICS = ("E_requirement", "E_trap")


def judge_rows(item, record, run_id):
    """SB-E's judge rows for one dialogue, only the two the keep rule needs (requirements and traps)."""
    return [r for r in sb.judge_entries(item, None, run_id, record) if r["metric"] in MATCH_METRICS]


def blocks_named(record, block_terms):
    """Expert turns (not the final sheet's JSON alone: every expert turn) that name a block id or coined block name."""
    pats = [re.compile(rf"(?<![\w-]){re.escape(t.lower())}(?![\w-])") for t in block_terms]
    return sum(1 for t in record["turns"] if t["role"] == "builder" and any(p.search(t["text"].lower()) for p in pats))


def sbbench_overlap(record, sb_grams):
    n = SH["check"]["sbbench_ngram"]
    return any(ngrams(t["text"], n) & sb_grams for t in record["turns"])


def keep(item, record, scores, block_terms=(), sb_grams=frozenset()):
    """(kept, why, measures). scores = {"E_requirement": {R-id: 0-4}, "E_trap": {T-id: 0-4}} from the matcher."""
    k, thr = DLG["keep_if"], sb.CFG["judges"]["sbe_found_threshold"]
    req, tr = scores.get("E_requirement") or {}, scores.get("E_trap") or {}
    hidden, traps = item["to_find"]["requirements"], item["to_find"]["traps"]
    m = {"turns": record.get("turns_used"), "status": record["status"],
         "recall": round(sum(1 for r in hidden if (req.get(r) or 0) >= thr) / len(hidden), 4) if hidden else 1.0,
         "traps_found": sum(1 for x in traps if (tr.get(x) or 0) >= thr),
         "unmatched": sum(1 for r in hidden if r not in req) + sum(1 for x in traps if x not in tr),
         "blocks_named": blocks_named(record, block_terms)}
    if record["status"] != "sheet":
        return False, f"no_sheet:{record['status']}", m
    if m["unmatched"]:
        return False, "matcher_failed", m
    if m["recall"] < k["requirement_recall"]:
        return False, "recall", m
    if m["traps_found"] < k["traps_asked"]:
        return False, "traps", m
    if m["blocks_named"] > k["unneeded_blocks"]:
        return False, "names_a_block", m
    if sb_grams and sbbench_overlap(record, sb_grams):
        return False, "sbbench_overlap", m
    return True, "ok", m


def scores_from(judge_file_rows, queue_rows):
    """{item id: {metric: {sub: score}}} from one judge's rows (judge.judge_runs writes judge_<key>.jsonl)."""
    q = {e["key"]: e for e in queue_rows}
    out = {}
    for r in judge_file_rows:
        e = q.get(r["key"])
        if e is None or not r.get("result"):
            continue
        out.setdefault(e["item"], {}).setdefault(e["metric"], {})[e["sub"]] = r["result"]["score"]
    return out


def protocol_version():
    """Fingerprint of the dialogue protocol: this module, the dialogue settings, SB-E's builder prompt and loop
    settings, and the two matching anchors. Dialogues live in a folder named after it (as the sheets)."""
    import json
    from pathlib import Path
    parts = [Path(__file__).read_text(encoding="utf-8"), json.dumps(DLG, sort_keys=True), sb.BUILDER_E_SYSTEM,
             sb.LAST_TURN_NOTE, json.dumps(sb.CFG["parts"]["E"], sort_keys=True, default=str),
             json.dumps({m: sb.CFG["anchors"][m] for m in MATCH_METRICS}, sort_keys=True),
             str(sb.CFG["judges"]["sbe_found_threshold"])]
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:12]
