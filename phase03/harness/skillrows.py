"""Skill-stage training rows (P7 for E4; design 6.4 F3, F4, F5, F10 and 6.5; config skill_generation.yaml `rows`;
runbook Q94, proposed) from the accepted outputs of scripts/skill_derive.py. Driven by skill_derive.py --stage rows
(CPU only, no model). Rows are written at G1b from the real outputs; before that only from smoke outputs.

Layout (proposed, Q94): chat rows as harness/formats.Encoder reads them (`system`, `messages`; the last assistant
turn is the answer and carries the loss).
- The system prompt and the instruction sentence are the rows' own words, not SB-Bench's (CLOSED_SYSTEM,
  BUILDER_E_SYSTEM): the rows teach the skill and the answer layouts, not the test's prompt. The sheet as rendered
  (sbbench.render_sheet) and the answer layouts (S_LAYOUT, C_LAYOUT, SB-E's SHEET object and last-turn note) are
  SB-Bench's: they are the content's form and the contract an answer must meet.
- The catalogue index of F3 and F5 rows lists the trained blocks only (SB-Bench's lists every block; a held-out
  block is never named in a skill-stage row).
- F3: the sheet as SB-S shows it -> the teacher's selection in S_LAYOUT.
- F5: the sheet and the selected blocks with the requirements each serves -> the plan in C_LAYOUT (sbc-1). The
  registry facts of the teacher's prompt are not in the row.
- F10 (sheet level): the gap question, or the owner's two conflicting statements -> the reply.
- F4: one row per chosen expert turn, each as the builder saw it at that turn (sbbench.builder_view: the owner's
  opening, the turns before it, the last-turn note at the last turn): the turn that writes SHEET and up to
  `rows.f4_turns_per_dialogue - 1` earlier turns, seeded. The expert brief of the generation prompt
  (skilldlg.EXPERT_BRIEF) is not in the row: the row teaches the behaviour under the plain prompt. A SHEET that SB-E
  asked for again after a cut-off is the answer to the view before its turn (f4_skip).
Every row: id, format, kind, block "_skill", blocks (the catalogue blocks it names), split "train", sha256 of
system and messages, source (teacher, protocols, sheet, item). `check_row` refuses a row that names a held-out or
development block or shares a 13-word run with SB-Bench; refused rows are counted, never written.
"""
import hashlib
import json
import random
import re

from . import sbbench as sb
from .skillgen import SCFG, ngrams

RW = SCFG["rows"]
FORMATS = ("F3", "F4", "F5", "F10")

SYSTEM = ("You build software for small businesses from a catalogue of software blocks: the apps of the OV Mail suite "
          "and other business applications. You work from what you know of the catalogue.")
F3_INSTR = ("Below is a business owner's requirement sheet. Say which catalogue blocks serve it, need by need, what no "
            "block covers, and what you would ask or warn the owner about.")
F5_INSTR = ("Below is a business owner's requirement sheet and the blocks chosen for it. Write how they work together "
            "for this business.")
INDEX_HEAD = "Blocks of the catalogue (id and name):"
F10_CONFLICT_USER = "{a} {b} Can you set that up for us?"


def f4_system(max_turns):
    """The F4 rows' system prompt: the rows' own words for the builder's role, then SB-E's SHEET layout verbatim (the
    contract the last turn must meet)."""
    full = sb.BUILDER_E_SYSTEM.format(max_turns=max_turns)
    layout = full[full.index('{"business"'):]
    return ("You help a small-business owner find out what software their business needs. Ask about the business, one "
            "or two questions at a time, in the owner's words; do not propose software yet. You have at most "
            f"{max_turns} turns. When you know enough, or at your last turn, write SHEET: followed by one JSON object:\n"
            + layout)


def catalogue_index(names, trained):
    return INDEX_HEAD + "\n" + "\n".join(f"- {b} ({names.get(b, b)})" for b in sorted(trained))


def _sha(system, messages):
    return hashlib.sha256(json.dumps([system, messages], ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def make_row(rid, fmt, kind, system, messages, blocks, source):
    return {"id": rid, "format": fmt, "kind": kind, "block": "_skill", "blocks": sorted(set(blocks)),
            "split": RW["split"], "system": system, "messages": messages, "sha256": _sha(system, messages),
            "source": source}


def row_text(row):
    return "\n".join([row.get("system") or ""] + [m["content"] for m in row["messages"]])


def answer_free_text(row):
    """The answer's words for the SB-Bench overlap check: F5's free text (skillplan._free_text) and F3's needs,
    justifications, gaps and concerns; the JSON structure is left out, as the F3 and F5 checks leave it out (the same
    real route in the same sbc-1 layout as an SB-C reference is catalogue knowledge, not test text: 15 Dec 20:35, the
    one smoke plan shared five such runs); other answers whole."""
    ans = row["messages"][-1]["content"]
    if row["format"] == "F5":
        from .skillplan import _free_text
        return _free_text(json.loads(ans))
    if row["format"] == "F3":
        d = json.loads(ans)
        return " ".join([str(e.get("need", "")) + " " + str(e.get("justification", "")) for e in d.get("selection") or []]
                        + [str(x) for x in (d.get("gaps") or []) + (d.get("concerns") or [])])
    return ans


def check_row(row, forbidden_terms, sb_grams=frozenset(), ngram=None):
    """'ok' or why the row is refused: empty; names_heldout_or_dev (a held-out or development block's id or name
    anywhere in the row); sbbench_overlap (a 13-word run shared with SB-Bench in the system prompt, the user turns or
    the answer's free text, answer_free_text)."""
    if not row["messages"] or row["messages"][-1]["role"] != "assistant" or not row["messages"][-1]["content"].strip():
        return "empty"
    low = row_text(row).lower()
    for t in forbidden_terms:
        if re.search(rf"(?<![\w-]){re.escape(t.lower())}(?![\w-])", low):
            return "names_heldout_or_dev"
    if sb_grams:
        words_ = "\n".join([row.get("system") or ""] + [m["content"] for m in row["messages"][:-1]]
                           + [answer_free_text(row)]).lower()
        if ngrams(words_, ngram or SCFG["sheets"]["check"]["sbbench_ngram"]) & sb_grams:
            return "sbbench_overlap"
    return "ok"


# ------------------------------------------------------------------------------------------------ per format
def f3_rows(items, names, trained, source):
    """items: f3.jsonl of skill_derive (key, read_sheet, ref, answer)."""
    idx = catalogue_index(names, trained)
    out = []
    for it in items:
        user = f"{idx}\n\n{F3_INSTR}\n\n{sb.render_sheet(it['read_sheet'])}\n\n{sb.S_LAYOUT}"
        blocks = [e["choice"] for e in it["ref"] if e["choice"] in trained]
        out.append(make_row(f"skill:F3:{it['key']}", "F3", "selection", SYSTEM,
                            [{"role": "user", "content": user},
                             {"role": "assistant", "content": json.dumps(it["answer"], ensure_ascii=False)}],
                            blocks, dict(source, sheet=it["key"])))
    return out


def f5_rows(items, names, trained, source):
    """items: f5.jsonl of skill_derive (key, read_sheet, ref, plan)."""
    from .skillplan import selection
    idx = catalogue_index(names, trained)
    out = []
    for it in items:
        sel = selection(it["ref"])
        sel_txt = "\n".join(f"- {b} ({names.get(b, b)}): requirements {', '.join(r)}" for b, r in sel.items())
        user = (f"{idx}\n\n{F5_INSTR}\n\n{sb.render_sheet(it['read_sheet'])}\n\nSelected blocks:\n{sel_txt}\n\n"
                f"{sb.C_LAYOUT}")
        plan = {k: v for k, v in it["plan"].items()}
        named = {str(x.get("block", "")).strip() for x in plan.get("blocks") or []}
        out.append(make_row(f"skill:F5:{it['key']}", "F5", "plan", SYSTEM,
                            [{"role": "user", "content": user},
                             {"role": "assistant", "content": json.dumps(plan, ensure_ascii=False)}],
                            [b for b in named | set(sel) if b in trained or b in (it.get("shared") or [])],
                            dict(source, sheet=it["key"])))
    return out


def f10_rows(items, source):
    """items: f10.jsonl of skill_derive (key, sheet, kind, question or a/b, answer.reply)."""
    out = []
    for it in items:
        user = it["question"] if it["kind"] == "gap" else F10_CONFLICT_USER.format(a=it["a"].rstrip(), b=it["b"].rstrip())
        out.append(make_row(f"skill:F10:{it['key']}", "F10", it["kind"], SYSTEM,
                            [{"role": "user", "content": user},
                             {"role": "assistant", "content": it["answer"]["reply"]}],
                            [], dict(source, sheet=it["sheet"])))
    return out


def f4_turns(n_builder_turns, sheet_turn, k, seed):
    """The expert turns (1-based) that get a row: the SHEET turn and up to k - 1 earlier turns, seeded."""
    earlier = list(range(1, sheet_turn))
    random.Random(seed).shuffle(earlier)
    return sorted(earlier[: max(0, k - 1)]) + [sheet_turn]


def f4_skip(d):
    """Why a kept dialogue gives no F4 rows, or None: no_opening (made before the driver stored it, 15 Dec 20:32) or
    trimmed (SB-E's window cut the builder's view, so a row could not be what the builder saw).
    A *retried* dialogue gives rows: SB-E gives a builder turn 260 tokens and a SHEET 1,100, so a SHEET begun in an
    ordinary turn is cut off and asked for again with a note (sbbench.SHEET_CUTOFF_NOTE); the record keeps only the
    complete SHEET. Its row answers the view before that turn with the complete SHEET (the note and the cut-off text
    are artifacts of the turn budget; all 6 dialogues of round 1 were retried). The question turns are untouched."""
    if not d.get("opening"):
        return "no_opening"
    if d["record"].get("trimmed"):
        return "trimmed"
    return None


def f4_rows(dialogues, max_turns, source, k=None, seed=None):
    """dialogues: dialogues.jsonl of skill_derive (id, slot, persona, opening, record.turns); those with f4_skip are
    left out (the caller counts them)."""
    k = k or RW["f4_turns_per_dialogue"]
    system = f4_system(max_turns)
    out = []
    for d in dialogues:
        if f4_skip(d):
            continue
        turns = d["record"]["turns"]
        builder = [i for i, t in enumerate(turns) if t["role"] == "builder"]
        if not builder:
            continue
        pick = f4_turns(len(builder), len(builder), k, f"{SCFG['seed'] if seed is None else seed}|f4rows|{d['id']}")
        assert turns[builder[-1]]["role"] == "builder"
        for n in pick:
            i = builder[n - 1]
            last = turns[i]["turn"] == max_turns
            msgs = sb.builder_view(d["opening"], turns[:i], last=last) + \
                [{"role": "assistant", "content": turns[i]["text"]}]
            out.append(make_row(f"skill:F4:{d['id']}:t{n:02d}", "F4", "sheet" if n == len(builder) else "question",
                                system, msgs, [], dict(source, sheet=d["slot"].rsplit("-", 1)[0], dialogue=d["id"],
                                                       persona=d["persona"], turn=n)))
    return out


def protocol_version():
    """Fingerprint of the row layout (this module, the `rows` settings, SB-Bench's sheet rendering, answer layouts,
    builder view and SB-E system prompt it reuses)."""
    from pathlib import Path
    import inspect
    parts = [Path(__file__).read_text(encoding="utf-8"), json.dumps(RW, sort_keys=True), sb.S_LAYOUT, sb.C_LAYOUT,
             sb.BUILDER_E_SYSTEM, sb.LAST_TURN_NOTE, inspect.getsource(sb.render_sheet), inspect.getsource(sb.builder_view)]
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:12]
