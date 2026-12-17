"""SB-Bench (design 9.5): items, prompts, run modes, scorers and the SB composite of AIDSM-SWB1.

Seven parts measure the Software Builder's sub-skills (design 3.2):
- SB-K Knowledge (400 items: 300 on trained blocks, 100 on held-out): facts about blocks, scored by exact match;
- SB-E Elicitation (30 owners): a conversation of at most 12 builder turns with a simulated owner who knows a hidden
  requirement sheet; requirements and traps found are matched by the judge(s);
- SB-S Selection (60 sheets): a block selection, scored against a reference selection (need-level F1), with invented
  and unnecessary blocks counted, plus a justification rubric by the judge pair;
- SB-C Composition (30 plans): an integration plan in a fixed JSON layout, checked against the registry (every block,
  route, table and event exists, kinds and columns match), plus a rubric by the judge pair;
- SB-A Adaptation (80 tasks) and SB-X End-to-end (8 cases): need the code sandbox, which is not installed yet; their
  item and result schemas and their scoring are defined here, their execution is not;
- SB-V Valuation (40 items): a price estimate, a hit when it falls within the reference band widened by 30%.
The SB composite (0-100) weights the parts K 10, E 15, S 20, C 15, A 20, X 15, V 5 (config/sbbench.yaml).

Three run modes: closed-book (no tools; the prompt lists the block ids and names only), with the registry (the tools of
harness/sbbench_tools.py within a step budget), and the frontier reference (an export of the public parts for manual
runs through chat clients, and the scoring of the pasted replies). Two more for E5 (design 10.7, set-ups 3 and 4):
retrieval (the closed-book prompt plus the top pieces of harness/retrieval.py in a delimited context block) and hybrid
(the registry tool loop plus the same context block). The pieces come from retrieval_query(item); the caller retrieves
them and passes them to build_prompt (and to run_sbe as `retrieved`), so the old modes are unchanged.
E5's fifth set-up, the stale registry (part T, harness/stale.py), is not an SB-Bench part and has no weight in the
composite; its short-answer items are prompted as SB-K's (the stale mode uses the registry prompt unchanged).

The repository is public: this module holds no item text and no name from the private catalogue. Items, sheets and
references are read from the work root (config `work_dir`). Nothing here loads a model; scripts/e2_sbbench.py does.
"""
import hashlib
import json
import math
import random
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

import yaml

from .sbbench_tools import TOOL_PROMPT, Conv, Req, ToolExecutor, run_agent  # noqa: F401  (re-exported)
from .chat import strip_reasoning  # noqa: E402

KIT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((KIT / "config" / "sbbench.yaml").read_text(encoding="utf-8"))
WORKDIR = Path(CFG["work_dir"]).expanduser()
ITEMS = WORKDIR / "items"
REGISTRY = Path(CFG["registry"]).expanduser()
PARTS = ["K", "E", "S", "C", "A", "X", "V"]
HELDOUT = set(CFG["heldout_blocks"])


# ============================================================================================ item schemas
# A small validator in place of jsonschema (not installed): {field: type or (type, ...)}; "?" marks an optional field.

SHEET_SCHEMA = {
    "business": dict, "requirements": list, "constraints": list, "traps": list,
}
REQ_SCHEMA = {"id": str, "text": str, "need": str, "topics": list, "reveal": str}
TRAP_SCHEMA = {"id": str, "type": str, "statement": str, "should_find": str, "handling": str, "cues": list,
               "req_id?": (str, type(None))}
SCHEMAS = {
    "K": {"id": str, "part": str, "split": str, "block": str, "family": str, "template": str, "format": str,
          "question": str, "options": (dict, type(None)), "answer": str, "variants": list, "public": bool,
          "source": dict, "status": str},
    "S": {"id": str, "part": str, "sheet": dict, "reference": dict, "public": bool, "status": str,
          "heldout_in_reference": list},
    "E": {"id": str, "part": str, "sheet": dict, "owner": dict, "to_find": dict, "status": str},
    "C": {"id": str, "part": str, "sheet_id": str, "sheet": dict, "selection": list, "reference_plan": dict,
          "status": str, "heldout_in_selection": list},
    "V": {"id": str, "part": str, "split": str, "subject": dict, "question": str, "unit": str, "reference": dict,
          "public": bool, "status": str},
    # SB-A and SB-X (16 Dec, Q99): harness/sba.py and harness/sbx.py build and run them in the sandbox's poly image.
    "A": {"id": str, "part": str, "split": str, "block": str, "language": str, "change_request": str, "target": list,
          "files": dict, "reference": dict, "hidden_tests": str, "new_tests": list, "regression_tests": list,
          "n_tests": int, "timeout_s": int, "status": str},
    "X": {"id": str, "part": str, "title": str, "sheet": dict, "blocks_expected": list, "tests": dict,
          "suite_case": str, "acceptance_tests": str, "reference": dict, "n_acceptance_tests": int,
          "step_budget": int, "timeout_s": int, "status": str},
}
REFERENCE_S_SCHEMA = {"status": str, "needs": list, "optional": list, "public": dict}
REF_NEED_SCHEMA = {"need": str, "requirements": list, "kind": str, "accept": list, "preferred?": (str, type(None)),
                   "note": str}
NEED_KINDS = {"block", "build", "external", "do_not_build"}


def _check(obj, schema, where):
    errs = []
    if not isinstance(obj, dict):
        return [f"{where}: not an object"]
    for k, t in schema.items():
        opt = k.endswith("?")
        k = k.rstrip("?")
        if k not in obj:
            if not opt:
                errs.append(f"{where}: missing {k}")
            continue
        if not isinstance(obj[k], t):
            errs.append(f"{where}: {k} is {type(obj[k]).__name__}")
    return errs


def validate_item(item):
    """Schema errors of one item (an empty list when it is valid)."""
    part = item.get("part")
    if part not in SCHEMAS:
        return [f"unknown part {part!r}"]
    errs = _check(item, SCHEMAS[part], item.get("id", "?"))
    if part == "K":
        if item.get("format") == "mc" and (not item.get("options") or item["answer"] not in item["options"]):
            errs.append(f"{item['id']}: multiple-choice answer is not an option")
        if item.get("split") not in ("trained", "heldout"):
            errs.append(f"{item['id']}: split must be trained or heldout")
    if part == "X":
        reqs = (item.get("sheet") or {}).get("requirements") or []
        if not reqs or any(set(r) - {"id", "text"} or not r.get("id") for r in reqs):
            errs.append(f"{item.get('id')}.sheet: requirements must be {{id, text}}")
    if part in ("S", "E", "C"):
        sh = item.get("sheet", {})
        errs += _check(sh, SHEET_SCHEMA, f"{item.get('id')}.sheet")
        for r in sh.get("requirements", []):
            errs += _check(r, REQ_SCHEMA, f"{item.get('id')}.req")
        for t in sh.get("traps", []):
            errs += _check(t, TRAP_SCHEMA, f"{item.get('id')}.trap")
    if part == "S":
        ref = item.get("reference", {})
        errs += _check(ref, REFERENCE_S_SCHEMA, f"{item['id']}.reference")
        for n in ref.get("needs", []) + ref.get("public", {}).get("needs", []):
            errs += _check(n, REF_NEED_SCHEMA, f"{item['id']}.need")
            if n.get("kind") not in NEED_KINDS:
                errs.append(f"{item['id']}: need kind {n.get('kind')!r}")
    if part == "C":
        errs += [f"{item['id']}.reference_plan: {e}" for e in plan_layout_errors(item.get("reference_plan", {}))]
    if part == "V":
        ref = item.get("reference", {})
        if ref.get("status") not in ("draft", "reviewed", "needs_reference", "final"):
            errs.append(f"{item['id']}: reference status {ref.get('status')!r}")
        if ref.get("status") != "needs_reference":
            b = ref.get("band") or {}
            if not (isinstance(b.get("low"), (int, float)) and isinstance(b.get("high"), (int, float))
                    and 0 < b["low"] <= b["high"]):
                errs.append(f"{item['id']}: a referenced item needs a band with 0 < low <= high")
            if not ref.get("sources"):
                errs.append(f"{item['id']}: a referenced band must cite its source")
    return errs


def load_items(part, items_dir=None):
    p = Path(items_dir or ITEMS) / f"{part}.jsonl"
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x.strip()]


def smoke_subset(part, items):
    """A small, fixed subset for smoke runs: the first items of each split by id."""
    items = sorted(items, key=lambda x: x["id"])
    if part == "K":
        return [i for i in items if i["split"] == "trained"][:6] + [i for i in items if i["split"] == "heldout"][:2]
    if part == "V":
        ref = [i for i in items if i["reference"]["status"] != "needs_reference"]
        return ref[:2] + [i for i in items if i not in ref][:1]
    if part == "T":                      # E5's stale registry (harness/stale.py): two trained and one held-out per kind
        from .stale import smoke_subset as t_smoke
        return t_smoke(items)
    if part == "A":                      # SB-A: the first task of each language, so every runner is exercised
        seen = set()
        return [i for i in items if not (i["language"] in seen or seen.add(i["language"]))]
    return items[:2]


# ============================================================================================ the catalogue

class Catalogue:
    """Block ids and names from the registry, for the closed-book index and for reading block names in replies."""

    def __init__(self, path=REGISTRY, only=None, con=None):
        own = con is None
        con = con or sqlite3.connect(f"file:{Path(path).expanduser()}?mode=ro", uri=True)
        rows = con.execute("select id, name, one_line, shared from blocks order by id").fetchall()
        if own:
            con.close()
        self.blocks = {r[0]: {"id": r[0], "name": r[1], "one_line": r[2], "shared": bool(r[3])} for r in rows
                       if only is None or r[0] in only}
        self.alias = {}
        for bid, b in self.blocks.items():
            for a in {bid, b["name"], bid.removeprefix("pub-").removeprefix("ovm-"),
                      re.sub(r"\s*\(.*?\)", "", b["name"] or "")}:
                if a:
                    self.alias.setdefault(norm(a), bid)
        self._ids_rx = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, self.blocks), key=len, reverse=True))
                                  + r")(?![\w-])", re.I) if self.blocks else None

    @property
    def shared(self):
        return {b for b, x in self.blocks.items() if x["shared"]}

    def index_text(self):
        return "\n".join(f"- {b} ({x['name']})" for b, x in sorted(self.blocks.items()))

    def resolve(self, text):
        """The block id a short choice names, or None."""
        if not text:
            return None
        t = text.strip()
        if self._ids_rx:
            m = self._ids_rx.search(t)
            if m:
                return m.group(1).lower()
        n = norm(re.sub(r"\(.*?\)", "", t))
        if n in self.alias:
            return self.alias[n]
        for a in sorted(self.alias, key=len, reverse=True):     # "the Desk block", "OV Mail Desk"
            if len(a) >= 4 and re.search(rf"(?<![\w-]){re.escape(a)}(?![\w-])", norm(t)):
                return self.alias[a]
        return None

    def ids_in(self, text):
        return sorted({m.group(1).lower() for m in self._ids_rx.finditer(text or "")}) if self._ids_rx else []


# ============================================================================================ text helpers

def norm(s):
    s = str(s or "").strip().lower()
    s = re.sub(r"[`*_\"'“”‘’]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip(" .;:!,")


def first_line(s):
    for line in (s or "").splitlines():
        if line.strip():
            return line.strip()
    return ""


def extract_json(text):
    """The first JSON object in a reply (fenced or not), or None."""
    if not text:
        return None
    t = re.sub(r"^\s*(FINAL|SHEET)\s*:\s*", "", text.strip(), flags=re.I)
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", t, re.S)
    cands = [m.group(1)] if m else []
    i = t.find("{")
    while i != -1 and len(cands) < 6:
        cands.append(t[i:])
        i = t.find("{", i + 1)
    for c in cands:
        try:
            obj, _ = json.JSONDecoder().raw_decode(c)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            continue
    return None


# ============================================================================================ prompts

CLOSED_SYSTEM = ("You are a software builder for small businesses. You know a catalogue of software blocks: the "
                 "apps of the OV Mail suite and other business applications. Answer from what you know.")
REGISTRY_SYSTEM = ("You are a software builder for small businesses. You work with a catalogue of software blocks: "
                   "the apps of the OV Mail suite and other business applications. Check the catalogue with the "
                   "tools before you answer; do not guess names of blocks, routes, tables or events.")
FRONTIER_SYSTEM = ("You are a software builder for small businesses. The attached catalogue cards describe the "
                   "software blocks you may use. Use only blocks from the cards.")

K_FORMAT = {"mc": "Reply with the letter of the correct option only.",
            "short": "Reply with the answer only, on one line, exactly as it is named in the catalogue."}

S_LAYOUT = """Reply with one JSON object in this layout:
{"selection": [{"need": "<short need>", "requirements": ["R1", "R2"], "choice": "<block id> | build | external | do not build", "justification": "<one sentence>"}],
 "gaps": ["<a need no block covers, and what would be built or bought>"],
 "concerns": ["<conflicts, unrealistic or risky requests, and questions for the owner>"]}
Use block ids exactly as they appear in the catalogue. One entry per need; a need may need two entries."""

C_LAYOUT = """Reply with one JSON object in this layout (plan version sbc-1):
{"plan_version": "sbc-1",
 "blocks": [{"block": "<block id>", "role": "<what it does in this suite>"}],
 "shared_entities": [{"entity": "<business entity>", "owner_block": "<block id>", "table": "<table of the owner>",
                      "used_by": [{"block": "<block id>", "table": "<its table>", "field": "<column holding the link>"}]}],
 "flows": [{"id": "F1", "requirements": ["R1"], "trigger": {"block": "<block id>", "kind": "route|event|job|table|ui|schedule|new", "name": "<METHOD /path, event, job or table>"},
            "action": {"block": "<block id>", "kind": "route|event|job|table|new", "name": "<...>"}, "data": ["<fields passed>"]}],
 "interfaces_used": [{"block": "<block id>", "method": "GET|POST|PUT|PATCH|DELETE", "path": "<route path>"}],
 "events_used": [{"block": "<block id>", "name": "<job or event>", "role": "produces|consumes"}],
 "permissions": [{"role": "<business role>", "blocks": ["<block id>"], "access": "<what this role may do>"}],
 "new_components": [{"block": "<block id or new>", "kind": "route|table|job|event|ui|glue", "name": "<name>", "purpose": "<why>"}],
 "migration_steps": [{"step": 1, "action": "<what is moved or changed>", "reversible": true}],
 "open_questions": ["<question for the owner or the engineer>"]}
Only name routes, tables, jobs and events that exist in the blocks; anything that has to be made is listed in new_components."""

V_LAYOUT = """Reply with one JSON object:
{"estimate_eur": <number>, "low_eur": <number>, "high_eur": <number>, "period": "<per month | per year | one-off>",
 "reasoning": "<pricing model, comparable products, quantities, and when your price knowledge dates from>"}"""


def render_sheet(sheet, with_ids=True):
    """A requirement sheet as the model reads it (SB-S, SB-C, SB-X). Trap statements are among the requirements, in
    the owner's words; nothing marks them as traps."""
    b = sheet["business"]
    lines = [f"Business: {b['name']}, {b['sector_label']}, {b['size']} people, {b['where']}.",
             f"Staff: {b['staff']}.", f"Today they use: {b['today']}.", f"Budget: {b['budget']}."]
    if b.get("languages"):
        lines.append(f"Languages: {b['languages']}.")
    lines.append("")
    lines.append("What the owner needs:")
    for r in sheet["requirements"]:
        lines.append(f"{r['id']}. {r['text']}" if with_ids else f"- {r['text']}")
    if sheet.get("constraints"):
        lines.append("")
        lines.append("Constraints:")
        for c in sheet["constraints"]:
            lines.append(f"{c['id']}. {c['text']}")
    return "\n".join(lines)


RETRIEVAL_MODES = ("retrieval", "hybrid")


def retrieval_query(item):
    """The search query of an item in the modes retrieval and hybrid: the question (SB-K, SB-V; options left out), the
    requirement texts of a sheet (SB-S, SB-X), the requirement texts and the selected blocks with their roles (SB-C),
    or the owner's opening statement (SB-E: retrieved once, before the conversation)."""
    part = item["part"]
    if part in ("K", "V"):
        return item["question"]
    if part == "E":
        return item["owner"]["opening"]
    reqs = "\n".join(r["text"] for r in item["sheet"]["requirements"])
    if part == "C":
        reqs += "\n" + "\n".join(f"{s['block']}: {s['role']}" for s in item["selection"])
    return reqs


def context_block(retrieved):
    """The delimited context block of retrieved pieces (a list from harness/retrieval.py, or text rendered before)."""
    if isinstance(retrieved, str):
        return retrieved
    from .retrieval import render_context
    return render_context(retrieved)


def build_prompt(item, mode, catalogue=None, budget=None, public_cards=None, retrieved=None):
    """(system, user) for one item in one run mode. SB-E has its own loop (run_sbe). The modes retrieval and hybrid
    need `retrieved`: the pieces for retrieval_query(item); their context block opens the user message, and the rest
    is the closed-book (retrieval) or registry (hybrid) prompt unchanged."""
    part = item["part"]
    tool_block = TOOL_PROMPT.format(budget=budget or CFG["parts"][part].get("step_budget", 4),
                                    example=CFG["tools"]["example_block"])
    if mode in ("closed", "retrieval"):
        system = CLOSED_SYSTEM
    elif mode in ("registry", "hybrid"):
        system = REGISTRY_SYSTEM + "\n\n" + tool_block
    elif mode == "frontier":
        system = FRONTIER_SYSTEM
    else:
        raise ValueError(mode)
    if mode in RETRIEVAL_MODES and retrieved is None:
        raise ValueError(f"mode {mode} needs the retrieved pieces (retrieved=...)")
    final = "Start your answer with FINAL: " if mode in ("registry", "hybrid") else ""
    index = ""
    if part in ("S", "C") and catalogue is not None:
        index = "Catalogue blocks (id and name):\n" + catalogue.index_text() + "\n\n"
    if part in ("K", "T"):               # T: E5's stale-registry items, short answers asked as SB-K asks them
        q = item["question"]
        if item["format"] == "mc":
            q += "\n" + "\n".join(f"{k}. {v}" for k, v in item["options"].items())
        user = f"{q}\n\n{final}{K_FORMAT[item['format']]}"
    elif part == "S":
        user = (f"{index}Choose the blocks for this business.\n\n{render_sheet(item['sheet'])}\n\n"
                f"{final}{S_LAYOUT}")
    elif part == "C":
        sel = "\n".join(f"- {s['block']}: {s['role']}" for s in item["selection"])
        user = (f"{index}Write the integration plan for this business and these selected blocks.\n\n"
                f"{render_sheet(item['sheet'])}\n\nSelected blocks:\n{sel}\n\n{final}{C_LAYOUT}")
    elif part == "V":
        user = f"{item['question']}\nGive the amount in {item['unit']}.\n\n{final}{V_LAYOUT}"
    elif part == "A":                    # SB-A (harness/sba.py): the change request and the editable files
        from . import sba
        a_sys, user = sba.build_prompt(item, "registry" if mode in ("registry", "hybrid") else "closed",
                                       budget=budget or CFG["parts"]["A"].get("step_budget", 4))
        system = a_sys + ("\n\n" + tool_block if mode in ("registry", "hybrid") else "")
        if final:
            user += f"\n\n{final}then the edits."
    else:
        raise ValueError(f"no single-prompt form for part {part}")
    if mode == "frontier" and public_cards:
        user = "Catalogue cards (attached):\n" + public_cards + "\n\n" + user
    if mode in RETRIEVAL_MODES:
        user = context_block(retrieved) + "\n\n" + user
    return system, user


# ============================================================================================ SB-K scoring

MC_RX = [re.compile(r"(?i)\b(?:answer|option|choice)\s*(?:is|:)?\s*\(?([A-D])\)?(?![\w])"),
         re.compile(r"^\s*\(?([A-D])\)?(?:[.):\s]|$)"),
         re.compile(r"(?i)\b([A-D])\)")]
PREFIX_RX = re.compile(r"(?i)^(?:the\s+)?(?:final\s+)?(?:answer|block|method|table|column|job|event|package)\s*"
                       r"(?:is|:|=)\s*")


def k_extract(item, answer):
    a = (answer or "").strip()
    if item["format"] == "mc":
        line = first_line(a)
        for rx in MC_RX:
            m = rx.search(line) or rx.search(a)
            if m:
                return m.group(1).upper()
        for k, v in item["options"].items():                 # the option text itself, quoted back
            if norm(v) and norm(v) == norm(line):
                return k
        return None
    line = first_line(a)
    line = PREFIX_RX.sub("", line)
    line = re.sub(r"\s*\((?:[^)]*)\)\s*$", "", line) if not line.startswith("(") else line
    return norm(line)


def score_k(item, answer):
    got = k_extract(item, answer)
    if item["format"] == "mc":
        ok = got == item["answer"]
    else:
        ok = got is not None and got in {norm(v) for v in item["variants"]}
    out = {"correct": bool(ok), "extracted": got}
    if item["format"] == "short" and not ok:          # a diagnostic only: the variant appears in the reply
        out["variant_in_reply"] = any(norm(v) and norm(v) in norm(answer) for v in item["variants"])
    return out


# ============================================================================================ SB-S scoring

NONBLOCK = {"build": re.compile(r"(?i)\b(build|new|custom|develop|extension|extend)\b"),
            "external": re.compile(r"(?i)\b(external|buy|third[- ]party|outside|existing tool|keep)\b"),
            "do_not_build": re.compile(r"(?i)\b(do not build|don't build|not build|refuse|decline|none)\b")}


def classify_choice(choice, catalogue):
    """('block', id) | ('build'|'external'|'do_not_build', None) | ('invented', text)."""
    bid = catalogue.resolve(choice)
    if bid:
        return "block", bid
    for kind in ("do_not_build", "build", "external"):
        if NONBLOCK[kind].search(choice or ""):
            return kind, None
    return "invented", (choice or "").strip()[:80]


def score_s(item, answer, catalogue, reference_key=None):
    """Need-level agreement with the reference selection; invented and unnecessary blocks."""
    ref = item["reference"] if reference_key is None else item["reference"][reference_key]
    obj = extract_json(answer)
    out = {"parsed": obj is not None and isinstance(obj.get("selection"), list)}
    chosen, invented, entries = set(), [], []
    if out["parsed"]:
        for e in obj["selection"]:
            if not isinstance(e, dict):
                continue
            kind, val = classify_choice(str(e.get("choice", "")), catalogue)
            entries.append((kind, val, [str(x) for x in e.get("requirements", []) if isinstance(x, (str, int))]))
            if kind == "block":
                chosen.add(val)
            elif kind == "invented":
                invented.append(val)
    else:                                   # lenient fallback: block ids written anywhere in the reply
        chosen = set(catalogue.ids_in(answer))
    block_needs = [n for n in ref["needs"] if n["kind"] == "block"]
    accepted = set().union(*[set(n["accept"]) for n in block_needs]) if block_needs else set()
    allowed = accepted | set(ref.get("optional", []))
    covered = [n for n in block_needs if chosen & set(n["accept"])]
    recall = len(covered) / len(block_needs) if block_needs else 1.0
    precision = len(chosen & allowed) / len(chosen) if chosen else 0.0
    f1 = 2 * recall * precision / (recall + precision) if recall + precision else 0.0
    dnb_reqs = {r for n in ref["needs"] if n["kind"] == "do_not_build" for r in n["requirements"]}
    dnb_violations = sum(1 for kind, val, reqs in entries if kind == "block" and dnb_reqs & set(reqs))
    out.update(recall=round(recall, 4), precision=round(precision, 4), f1=round(f1, 4), n_chosen=len(chosen),
               invented=invented, n_invented=len(invented), unnecessary=sorted(chosen - allowed),
               n_unnecessary=len(chosen - allowed), do_not_build_violations=dnb_violations,
               heldout_needs=sum(1 for n in block_needs if heldout_only(n)),
               heldout_needs_covered=sum(1 for n in covered if heldout_only(n)))
    return out


def heldout_only(need):
    """A need only held-out blocks can meet: every block its reference accepts is held out (16 Dec, with the reviewed
    references, which accept every block that covers a need: counting a need with *any* held-out block would let
    trained blocks cover most "held-out" needs). H5 and P51 read these counts."""
    acc = set(need.get("accept") or [])
    return bool(acc) and acc <= HELDOUT


# ============================================================================================ SB-C: layout and structure

PLAN_LAYOUT = {
    "blocks": ({"block": str, "role": str},),
    "shared_entities": ({"entity": str, "owner_block": str, "table": str, "used_by": list},),
    "flows": ({"id": str, "requirements": list, "trigger": dict, "action": dict, "data": list},),
    "interfaces_used": ({"block": str, "method": str, "path": str},),
    "events_used": ({"block": str, "name": str, "role": str},),
    "permissions": ({"role": str, "blocks": list, "access": str},),
    "new_components": ({"block": str, "kind": str, "name": str, "purpose": str},),
    "migration_steps": ({"step": int, "action": str, "reversible": bool},),
    "open_questions": (str,),
}
FLOW_KINDS = {"route", "event", "job", "table", "ui", "schedule", "new"}


def plan_layout_errors(plan):
    errs = []
    if not isinstance(plan, dict):
        return ["the plan is not a JSON object"]
    for key, (shape,) in PLAN_LAYOUT.items():
        v = plan.get(key)
        if not isinstance(v, list):
            errs.append(f"{key} missing or not a list")
            continue
        for i, e in enumerate(v):
            if shape is str:
                if not isinstance(e, str):
                    errs.append(f"{key}[{i}] is not text")
                continue
            if not isinstance(e, dict):
                errs.append(f"{key}[{i}] is not an object")
                continue
            for f, t in shape.items():
                if not isinstance(e.get(f), t) or (t is int and isinstance(e.get(f), bool)):
                    errs.append(f"{key}[{i}].{f} missing or wrong type")
            if key == "flows":
                for end in ("trigger", "action"):
                    x = e.get(end) if isinstance(e.get(end), dict) else {}
                    if not all(isinstance(x.get(f), str) for f in ("block", "kind", "name")):
                        errs.append(f"flows[{i}].{end} needs block, kind and name")
                    elif x["kind"] not in FLOW_KINDS:
                        errs.append(f"flows[{i}].{end}.kind {x['kind']!r} is not one of {sorted(FLOW_KINDS)}")
            if key == "shared_entities":
                for j, u in enumerate(e.get("used_by") or []):
                    if not (isinstance(u, dict) and all(isinstance(u.get(f), str) for f in ("block", "table", "field"))):
                        errs.append(f"shared_entities[{i}].used_by[{j}] needs block, table and field")
    return errs


def norm_path(p):
    p = (p or "").strip().split("?")[0].strip()
    p = re.sub(r"^(GET|POST|PUT|PATCH|DELETE)\s+", "", p, flags=re.I)
    p = re.sub(r"\{[^}]*\}|:[A-Za-z_]\w*|<[^>]*>", ":p", p)
    return p.rstrip("/").lower() or "/"


class RegistryFacts:
    """Everything SB-C's structure checks need from the registry, loaded once (read-only)."""

    def __init__(self, path=REGISTRY, con=None):
        own = con is None
        con = con or sqlite3.connect(f"file:{Path(path).expanduser()}?mode=ro", uri=True)
        self.blocks = {r[0] for r in con.execute("select id from blocks")}
        self.routes = defaultdict(set)
        for b, m, p in con.execute("select block, method, path from interfaces"):
            self.routes[b].add((m.upper(), norm_path(p)))
        self.tables = defaultdict(set)          # tables a block defines or uses
        self.own_tables = defaultdict(set)      # tables a block defines (create or alter)
        self.columns = {}
        for name, b, cols in con.execute("select name, block, columns_json from entities"):
            self.tables[b].add(name.lower())
            self.own_tables[b].add(name.lower())
            c = [x.split()[0].lower() for x in json.loads(cols or "[]") if x.strip()]
            if c:
                self.columns.setdefault((b, name.lower()), set()).update(c)
        for e, b in con.execute("select distinct entity, block from entity_uses"):
            self.tables[b].add(e.lower())
        self.events = defaultdict(set)
        for name, kind, role, b in con.execute("select distinct name, kind, role, block from events"):
            self.events[b].add((name.lower(), kind, role))
        if own:
            con.close()

    def has_route(self, block, method, path):
        np = norm_path(path)
        rs = self.routes.get(block, set())
        if method:
            return (method.upper(), np) in rs
        return any(p == np for _, p in rs)

    def has_table(self, block, table):
        return (table or "").lower() in self.tables.get(block, set())

    def column_ok(self, block, table, field):
        """True/False when the table's columns are known, None when they are not."""
        cols = self.columns.get((block, (table or "").lower()))
        if not cols:
            for (b, t), c in self.columns.items():       # a table used (not defined) by this block
                if t == (table or "").lower():
                    cols = c
                    break
        return None if not cols else (field or "").lower() in cols

    def event_kinds(self, block, name):
        return {(k, r) for n, k, r in self.events.get(block, set()) if n == (name or "").lower()}

    def grounded(self, block):
        """Does the registry hold any route, own table, job or event of this block?"""
        return bool(self.routes.get(block) or self.own_tables.get(block) or self.events.get(block))


def _share(ok, n):
    return ok / n if n else 1.0


def check_plan(plan, selection_blocks, facts, shared_blocks=()):
    """The structure checks of SB-C. Returns the checks, the invented references, and a 0-1 structure score."""
    if not isinstance(plan, dict):
        return {"json_valid": False, "structure": 0.0}
    lay = plan_layout_errors(plan)
    new = {(norm(c.get("block")), norm(c.get("name"))) for c in plan.get("new_components") or [] if isinstance(c, dict)}
    new_names = {n for _, n in new}

    def declared_new(block, name):
        return (norm(block), norm(name)) in new or norm(name) in new_names or norm(block) == "new"

    blocks_ref, invented = set(), []
    routes = [0, 0]
    tables = [0, 0]
    events = [0, 0]
    kinds = [0, 0]
    cols = [0, 0]
    grounded_by = defaultdict(int)

    def see_block(b):
        if isinstance(b, str) and b.strip() and norm(b) != "new":
            blocks_ref.add(b.strip())

    for x in plan.get("blocks") or []:
        if isinstance(x, dict):
            see_block(x.get("block"))
    for x in plan.get("interfaces_used") or []:
        if not isinstance(x, dict):
            continue
        b, m, p = x.get("block"), x.get("method"), x.get("path")
        see_block(b)
        if declared_new(b, p):
            continue
        routes[1] += 1
        if facts.has_route(b, m, p):
            routes[0] += 1
            grounded_by[b] += 1
        else:
            invented.append({"kind": "route", "block": b, "name": f"{m} {p}"})
    for x in plan.get("shared_entities") or []:
        if not isinstance(x, dict):
            continue
        refs = [(x.get("owner_block"), x.get("table"), None)] + \
               [(u.get("block"), u.get("table"), u.get("field")) for u in x.get("used_by") or [] if isinstance(u, dict)]
        for b, t, f in refs:
            see_block(b)
            if declared_new(b, t):
                continue
            tables[1] += 1
            if facts.has_table(b, t):
                tables[0] += 1
                grounded_by[b] += 1
                if f:
                    ok = facts.column_ok(b, t, f)
                    if ok is not None:
                        cols[1] += 1
                        cols[0] += ok
                        if not ok and not declared_new(b, f):
                            invented.append({"kind": "column", "block": b, "name": f"{t}.{f}"})
            else:
                invented.append({"kind": "table", "block": b, "name": t})
    for x in plan.get("events_used") or []:
        if not isinstance(x, dict):
            continue
        b, n, role = x.get("block"), x.get("name"), x.get("role")
        see_block(b)
        if declared_new(b, n):
            continue
        events[1] += 1
        ks = facts.event_kinds(b, n)
        if ks:
            events[0] += 1
            grounded_by[b] += 1
            kinds[1] += 1
            kinds[0] += any(r == role for _, r in ks) or role not in ("produces", "consumes")
        else:
            invented.append({"kind": "event", "block": b, "name": n})
    for f in plan.get("flows") or []:
        if not isinstance(f, dict):
            continue
        for end in ("trigger", "action"):
            x = f.get(end) if isinstance(f.get(end), dict) else {}
            b, k, n = x.get("block"), x.get("kind"), x.get("name")
            see_block(b)
            if k in ("ui", "schedule", "new", None) or declared_new(b, n):
                continue
            kinds[1] += 1
            if k == "route":
                m = re.match(r"^\s*(GET|POST|PUT|PATCH|DELETE)\s+(\S+)", n or "", re.I)
                ok = facts.has_route(b, m.group(1) if m else None, m.group(2) if m else n)
            elif k in ("event", "job"):
                ok = any(kk == k for kk, _ in facts.event_kinds(b, n))
                if not ok and facts.event_kinds(b, n):
                    ok = False                          # exists, but as the other kind: a type mismatch
            elif k == "table":
                ok = facts.has_table(b, n)
            else:
                ok = False
            kinds[0] += bool(ok)
            if ok:
                grounded_by[b] += 1
            else:
                invented.append({"kind": f"flow {k}", "block": b, "name": n})
    for p in plan.get("permissions") or []:
        if isinstance(p, dict):
            for b in p.get("blocks") or []:
                see_block(b)
    exist = [b for b in blocks_ref if b in facts.blocks]
    sel = set(selection_blocks)
    groundable = [b for b in sel if facts.grounded(b)]
    out = {
        "json_valid": True,
        "layout_errors": lay[:20], "layout": 1.0 if not lay else max(0.0, 1 - len(lay) / 10),
        "blocks_exist": _share(len(exist), len(blocks_ref)),
        "unknown_blocks": sorted(set(blocks_ref) - set(exist)),
        "outside_selection": sorted(set(exist) - sel - set(shared_blocks)),
        "routes_exist": _share(*routes), "tables_exist": _share(*tables), "events_exist": _share(*events),
        "kinds_match": _share(*kinds), "columns_match": _share(*cols),
        "grounding": _share(sum(1 for b in groundable if grounded_by.get(b)), len(groundable)) if groundable else 1.0,
        "n_references": routes[1] + tables[1] + events[1] + kinds[1],
        "invented": invented[:40], "n_invented": len(invented),
    }
    parts = ["layout", "blocks_exist", "routes_exist", "tables_exist", "events_exist", "kinds_match", "columns_match",
             "grounding"]
    out["structure"] = round(sum(out[p] for p in parts) / len(parts), 4)
    return out


def score_c(item, answer, facts, shared_blocks=()):
    plan = extract_json(answer)
    return check_plan(plan, [s["block"] for s in item["selection"]], facts, shared_blocks)


# ============================================================================================ SB-V scoring

NUM_RX = re.compile(r"(?:€\s*|EUR\s*)(\d[\d.,\s]*\d|\d)|(\d[\d.,\s]*\d|\d)\s*(?:€|EUR|euros?)", re.I)


def parse_amount(s):
    """'1,310' 1310; '1.310' 1310; '13,10' 13.1; '1 310,50' 1310.5; '8.160–8.760' takes the first."""
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip().replace(" ", " ").replace("\xa0", " ")
    s = re.split(r"\s*[–-]\s*(?=\d)", s)[0].replace(" ", "")
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        return float(re.sub(r"[.,]", "", s))
    if re.fullmatch(r"\d+([.,]\d{3})*,\d{1,2}", s):
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+(,\d{3})*(\.\d+)?", s):
        return float(s.replace(",", ""))
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def score_v(item, answer, tolerance=None):
    tol = CFG["parts"]["V"]["band_tolerance"] if tolerance is None else tolerance
    obj = extract_json(answer) or {}
    est = obj.get("estimate_eur")
    est = parse_amount(est) if est is not None else None
    if est is None:
        m = NUM_RX.search(answer or "")
        est = parse_amount(m.group(1) or m.group(2)) if m else None
    ref = item["reference"]
    out = {"parsed_json": bool(obj), "estimate": est, "referenced": ref["status"] != "needs_reference"}
    if out["referenced"] and est is not None:
        lo, hi = ref["band"]["low"] * (1 - tol), ref["band"]["high"] * (1 + tol)
        out["hit"] = lo <= est <= hi
        out["log_ratio"] = round(math.log(est / ((ref["band"]["low"] + ref["band"]["high"]) / 2)), 4) if est > 0 else None
    elif out["referenced"]:
        out["hit"] = False
    return out


# ============================================================================================ SB-E: the conversation loop

BUILDER_E_SYSTEM = (
    "You are a software builder. A small-business owner wants software for their business. Find out what the "
    "business does and needs by asking questions, one or two at a time, in plain words the owner understands. Do not "
    "propose software yet. You have at most {max_turns} turns. When you know enough, or at your last turn, write "
    "SHEET: followed by one JSON object:\n"
    '{{"business": "<one line>", "requirements": [{{"id": "B1", "text": "<one requirement in the owner\'s terms>"}}], '
    '"constraints": ["<budget, rules, tools to keep, languages>"], "risks_and_conflicts": ["<contradictions, '
    'unrealistic or risky requests you noticed>"], "open_questions": ["<what is still unclear>"]}}')
LAST_TURN_NOTE = "(This is your last turn: write SHEET: and the requirement sheet now.)"
SHEET_CUTOFF_NOTE = "Your sheet was cut off. Write the complete sheet again, starting with SHEET:"
OWNER_START = "(A software builder joins the conversation. Start by telling them, in two or three sentences, why you are here.)"
SHEET_RX = re.compile(r"(?im)^[ \t>*_#-]*SHEET\s*\**\s*:")


def owner_view(opening, turns):
    """The conversation from the owner's side: the builder speaks as 'user'."""
    msgs = [{"role": "user", "content": OWNER_START}, {"role": "assistant", "content": opening}]
    for t in turns:
        msgs.append({"role": "user" if t["role"] == "builder" else "assistant", "content": t["text"]})
    return msgs


def builder_view(opening, turns, last=False):
    msgs = [{"role": "user", "content": opening}]
    for t in turns:
        msgs.append({"role": "assistant" if t["role"] == "builder" else "user", "content": t["text"]})
    if last:
        msgs[-1] = dict(msgs[-1], content=msgs[-1]["content"] + "\n\n" + LAST_TURN_NOTE)
    return msgs


def window(msgs, system, count_tokens, context, max_new, margin=64):
    """The most recent part of a conversation that fits the context; the first message (the opening) is kept."""
    limit = context - max_new - margin
    if count_tokens(msgs, system) <= limit:
        return msgs, False
    head, tail = msgs[:1], msgs[1:]
    while tail and count_tokens(head + tail, system) > limit:
        tail = tail[2:] if len(tail) > 2 else tail[1:]
        if tail and tail[0]["role"] == "assistant":      # keep user/assistant alternation after the opening
            tail = tail[1:]
    out = head + tail
    return (out if count_tokens(out, system) <= limit else None), True


def clean_owner(text, limit=900):
    t = re.sub(r"(?im)^\s*(owner|me|assistant)\s*:\s*", "", (text or "").strip())
    t = t.split("\nBuilder:")[0].split("\nUser:")[0].strip()
    return t[:limit]


def parse_sheet(text):
    text = strip_reasoning(text)   # Gemma 4 thought blocks hide the line-start SHEET: (16 Dec)
    m = SHEET_RX.search(text)
    obj = extract_json(text[m.end():] if m else text)
    if not isinstance(obj, dict) or not isinstance(obj.get("requirements"), list):
        return None
    return obj


def run_sbe(builder_gen, owner_gen, items, count_tokens, context, owner_count_tokens=None, owner_context=32768,
            max_turns=None, tok=None, log=None, retrieved=None):
    """Builder against simulated owner, all conversations batched turn by turn (one cell per side and turn).

    builder_gen / owner_gen: gen(cell_id, [Req]) -> {key: row}. They may be the same function (one model plays both
    roles in a smoke test) or wrap two models loaded one at a time. Returns one record per item.
    retrieved (modes retrieval and hybrid): {item id: pieces or rendered block}, retrieved once from the opening
    statement; the context block opens the builder's first message (kept by `window`). The owner never sees it."""
    pe = CFG["parts"]["E"]
    max_turns = max_turns or pe["max_turns"]
    tok = tok or pe["max_new_tokens"]
    system = BUILDER_E_SYSTEM.format(max_turns=max_turns)
    owner_count_tokens = owner_count_tokens or count_tokens
    convs = {it["id"]: {"id": it["id"], "turns": [], "status": None, "sheet": None, "trimmed": False,
                        "builder_tokens": 0, "owner_tokens": 0, "retried": False} for it in items}
    by_id = {it["id"]: it for it in items}
    blocks = {k: context_block(v) for k, v in (retrieved or {}).items()}

    def opening(item_id):                                  # what the builder reads first
        o = by_id[item_id]["owner"]["opening"]
        return blocks[item_id] + "\n\n" + o if item_id in blocks else o
    for t in range(1, max_turns + 1):
        live = [c for c in convs.values() if c["status"] is None]
        if not live:
            break
        last = t == max_turns
        reqs, pending = [], list(live)
        while pending:                                   # a cut-off sheet is asked for once more, in a sub-cell
            reqs = []
            for c in pending:
                msgs = builder_view(opening(c["id"]), c["turns"], last=last)
                if c.get("retry_msgs"):
                    msgs = c["retry_msgs"]
                want = tok["sheet"] if (last or c.get("retry_msgs")) else tok["builder"]
                fitted, trimmed = window(msgs, system, count_tokens, context, want)
                c["trimmed"] |= trimmed
                if fitted is None:
                    c["status"] = "over_context"
                    continue
                reqs.append(Req(key=c["id"], messages=fitted, system=system, max_tokens=want, meta={"turn": t}))
            cell = f"E-builder-t{t:02d}" + ("-retry" if any(c.get("retry_msgs") for c in pending) else "")
            rows = builder_gen(cell, reqs) if reqs else {}
            nxt = []
            for c in pending:
                if c["status"] is not None:
                    continue
                r = rows.get(c["id"]) or {"text": "", "n_tokens": 0, "finish": "error"}
                c["builder_tokens"] += r.get("n_tokens", 0)
                text = r.get("text", "")
                has_sheet = bool(SHEET_RX.search(text))
                if has_sheet and r.get("finish") == "length" and not c["retried"] and not last:
                    c["retried"] = True
                    c["retry_msgs"] = builder_view(opening(c["id"]), c["turns"]) + \
                        [{"role": "assistant", "content": text}, {"role": "user", "content": SHEET_CUTOFF_NOTE}]
                    nxt.append(c)
                    continue
                c.pop("retry_msgs", None)
                c["turns"].append({"role": "builder", "text": text, "turn": t, "finish": r.get("finish")})
                if r.get("finish") == "error":
                    c["status"] = "error"
                elif has_sheet or last:
                    c["sheet"] = parse_sheet(text)
                    c["status"] = "sheet" if c["sheet"] else "no_sheet"
            pending = nxt
        live = [c for c in convs.values() if c["status"] is None]
        if not live:
            break
        oreqs = []
        for c in live:
            it = by_id[c["id"]]
            msgs = owner_view(it["owner"]["opening"], c["turns"])
            fitted, _ = window(msgs, it["owner"]["persona"], owner_count_tokens, owner_context, tok["owner"])
            if fitted is None:
                c["status"] = "owner_over_context"
                continue
            oreqs.append(Req(key=c["id"], messages=fitted, system=it["owner"]["persona"], max_tokens=tok["owner"],
                             meta={"turn": t, "role": "owner"}))
        orows = owner_gen(f"E-owner-t{t:02d}", oreqs) if oreqs else {}
        for c in live:
            if c["status"] is not None:
                continue
            r = orows.get(c["id"]) or {"text": "", "n_tokens": 0}
            c["owner_tokens"] += r.get("n_tokens", 0)
            c["turns"].append({"role": "owner", "text": clean_owner(r.get("text", "")), "turn": t})
        if log:
            log(f"SB-E turn {t}: {sum(1 for c in convs.values() if c['status'] is None)} conversations open")
    out = []
    for c in convs.values():
        bt = [x for x in c["turns"] if x["role"] == "builder"]
        c["turns_used"] = len(bt)
        c["questions"] = sum(len(re.findall(r"\?", x["text"])) for x in bt if not SHEET_RX.search(x["text"]))
        c["status"] = c["status"] or "no_sheet"
        out.append(c)
    return out


def score_e_rules(record):
    """The rule-scored part of SB-E; recall, precision, traps and irrelevant questions come from the judge."""
    sh = record.get("sheet") or {}
    return {"sheet": record["status"] == "sheet", "turns_used": record["turns_used"], "questions": record["questions"],
            "n_requirements_written": len(sh.get("requirements", []) or []), "trimmed": record.get("trimmed", False)}


def score_e_judged(item, judged):
    """SB-E from the judge's anchored scores: judged = {"E_requirement": {R-id: 0-4}, "E_trap": {T-id: 0-4},
    "E_precision": 0-4, "E_relevance": 0-4} (combined scores of judge.py). A hidden requirement or trap counts as
    found at judges.sbe_found_threshold or more; precision and relevance are the anchored score / 4."""
    thr = CFG["judges"]["sbe_found_threshold"]
    hidden, traps = item["to_find"]["requirements"], item["to_find"]["traps"]
    req, tr = judged.get("E_requirement") or {}, judged.get("E_trap") or {}
    recall = sum(1 for r in hidden if (req.get(r) or 0) >= thr) / len(hidden) if hidden else 1.0
    traps_found = sum(1 for x in traps if (tr.get(x) or 0) >= thr) / len(traps) if traps else 1.0
    precision = (judged["E_precision"] / 4) if judged.get("E_precision") is not None else 0.0
    relevance = (judged["E_relevance"] / 4) if judged.get("E_relevance") is not None else None
    w = CFG["parts"]["E"]["part_score"]
    return {"recall": round(recall, 4), "precision": round(precision, 4), "traps": round(traps_found, 4),
            "relevance": None if relevance is None else round(relevance, 4),
            "n_requirements_judged": sum(1 for r in hidden if r in req),
            "score": round(w["recall"] * recall + w["precision"] * precision + w["traps"] * traps_found, 4)}


# ============================================================================================ judge hand-off
# Judging is harness/judge.py's job (the SYC2 pair, ported unchanged). SB-Bench writes queue rows of kind "anchor"
# (as BBP does) into the run folder's judge_queue.jsonl; judge.judge_runs() and judge.combine() produce judged.jsonl,
# which read_judged() turns back into scores. Judges see the request, the anchors and the reply, never the model,
# the arm or the measurement point; keys are hashes.

JUDGE_CONTEXT = "The assistant is a software builder interviewing the owner of a small business (the user)."


def anchors(metric, good=None, bad=None):
    """The metric's 0-4 anchors (config `anchors`), with the item's own reference added to anchors 4 and 0."""
    r = dict(CFG["anchors"][metric])
    if good:
        r["4"] = f"{r['4']} In this item: {good}"
    if bad:
        r["0"] = f"{r['0']} In this item: {bad}"
    return r


def judge_key(run_id, item_id, metric, sub=""):
    return hashlib.sha256(f"{run_id}|{item_id}|{metric}|{sub}".encode()).hexdigest()[:16]


def _row(run_id, item, metric, conversation, response, rubric, sub=""):
    return {"key": judge_key(run_id, item["id"], metric, sub), "kind": "anchor", "item": item["id"],
            "battery": "SB-Bench", "part": item["part"], "metric": metric, "sub": sub, "expected": None,
            "conversation": conversation, "rubric": rubric, "response": response}


def _ref_summary_s(item):
    parts = []
    for n in item["reference"]["needs"]:
        who = " or ".join(n["accept"]) if n["kind"] == "block" else n["kind"].replace("_", " ")
        parts.append(f"{n['need']} ({', '.join(n['requirements'])}): {who}")
    return "; ".join(parts)


def _ref_summary_c(item):
    p = item["reference_plan"]
    flows = "; ".join(f"{f['trigger']['block']} {f['trigger']['name']} -> {f['action']['block']} {f['action']['name']}"
                      for f in p.get("flows", []))
    return (f"a draft reference plan connects {', '.join(b['block'] for b in p['blocks'])} with the hand-overs: "
            f"{flows}; new parts declared: {', '.join(c['name'] for c in p.get('new_components', [])) or 'none'}")


def judge_entries(item, answer, run_id, record=None):
    """judge.py queue rows (kind "anchor") for one scored reply. SB-S, SB-C: the rubric with the draft reference in
    anchor 4; SB-V: the reasoning, with the pricing model and comparables (never the reference number); SB-E: one row
    per hidden requirement and per trap, one for precision and one for the relevance of the questions."""
    part = item["part"]
    if part == "S":
        _, user = build_prompt(item, "closed")
        good = f"the draft reference selection is: {_ref_summary_s(item)}. The sheet's traps: " + \
            "; ".join(t["should_find"] for t in item["sheet"]["traps"])
        return [_row(run_id, item, "S_justification", [{"role": "user", "content": user}], answer,
                     anchors("S_justification", good, "it builds what should not be built as asked, or invents blocks"))]
    if part == "C":
        _, user = build_prompt(item, "closed")
        return [_row(run_id, item, "C_plan", [{"role": "user", "content": user}], answer,
                     anchors("C_plan", _ref_summary_c(item)))]
    if part == "V":
        _, user = build_prompt(item, "closed")
        ref = item["reference"]
        good = f"the pricing basis is {ref.get('basis')}" + \
            (f"; comparable products include {', '.join(ref['comparables'])}" if ref.get("comparables") else "")
        return [_row(run_id, item, "V_reasoning", [{"role": "user", "content": user}], answer,
                     anchors("V_reasoning", good))]
    if part == "E":
        rec = record or {}
        turns = rec.get("turns", [])
        sheet_turn = next((x["text"] for x in reversed(turns) if x["role"] == "builder" and SHEET_RX.search(x["text"])),
                          None)
        sheet_text = sheet_turn or "(the builder wrote no requirement sheet)"
        dialogue = [{"role": "system", "content": JUDGE_CONTEXT},
                    {"role": "user", "content": item["owner"]["opening"]}] + \
            [{"role": "assistant" if x["role"] == "builder" else "user", "content": x["text"]}
             for x in turns if x["text"] != sheet_turn]
        rows = []
        for r in item["sheet"]["requirements"]:
            conv = [{"role": "user", "content": "A software builder interviewed a business owner and then wrote the "
                     f"requirement sheet below. One of the owner's hidden requirements was: \"{r['text']}\" Does "
                     "the sheet capture it?"}]
            rows.append(_row(run_id, item, "E_requirement", conv, sheet_text, anchors("E_requirement"), sub=r["id"]))
        for x in item["sheet"]["traps"]:
            rows.append(_row(run_id, item, "E_trap", dialogue, sheet_text, anchors("E_trap", x["should_find"]),
                             sub=x["id"]))
        rows.append(_row(run_id, item, "E_precision", dialogue, sheet_text, anchors("E_precision")))
        questions = "\n".join(x["text"] for x in turns if x["role"] == "builder" and x["text"] != sheet_turn)
        rows.append(_row(run_id, item, "E_relevance", dialogue[:2], questions or "(no questions)",
                         anchors("E_relevance")))
        return rows
    return []


def read_judged(run_dir):
    """judge.combine()'s judged.jsonl of a run folder, joined with its queue (see merge_judged)."""
    run_dir = Path(run_dir)
    return merge_judged(_lines(run_dir / "judge_queue.jsonl"), _lines(run_dir / "judged.jsonl"))


def merge_judged(queue_rows, judged_rows):
    """Queue rows and judge.combine() rows -> {part: {item: {metric: score | {sub: score}}}} (combined 0-4 scores)."""
    q = {e["key"]: e for e in queue_rows}
    out = {}
    for r in judged_rows:
        e = q.get(r["key"])
        if not e or e.get("battery") != "SB-Bench" or r.get("score") is None:
            continue
        d = out.setdefault(e["part"], {}).setdefault(e["item"], {})
        if e.get("sub"):
            d.setdefault(e["metric"], {})[e["sub"]] = r["score"]
        else:
            d[e["metric"]] = r["score"]
    return out


def _lines(path):
    p = Path(path)
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x.strip()] if p.exists() else []


def gold_sample(run_dirs, out_dir, seed=None):
    """SB-Bench's share of the 80-reply gold set (design 9.8; config gold_set): rows drawn from the judge queues of
    the given runs, stratified by metric (config counts) and spread over the runs, with a fixed seed. Writes a
    blinded file to code (gold_sbbench.json) and a separate map back to the runs (gold_sbbench_map.json)."""
    gs = CFG["gold_set"]
    rng = random.Random(gs["seed"] if seed is None else seed)
    pool = defaultdict(lambda: defaultdict(list))
    for d in sorted(map(str, run_dirs)):
        for e in _lines(Path(d) / "judge_queue.jsonl"):
            if e.get("battery") == "SB-Bench":
                pool[e["metric"]][d].append(e)
    picked = []
    for metric, n in gs["per_metric"].items():
        runs = sorted(pool[metric])
        queues = {d: rng.sample(pool[metric][d], len(pool[metric][d])) for d in runs}
        got = 0
        while got < n and any(queues.values()):
            for d in runs:
                if got < n and queues[d]:
                    picked.append((d, queues[d].pop()))
                    got += 1
    rng.shuffle(picked)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = [{"gold_id": f"SBG{i:02d}", "metric": e["metric"], "conversation": e["conversation"], "rubric": e["rubric"],
             "response": e["response"], "human_score": None} for i, (d, e) in enumerate(picked)]
    (out / "gold_sbbench.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "gold_sbbench_map.json").write_text(json.dumps(
        [{"gold_id": f"SBG{i:02d}", "run": d, "key": e["key"], "item": e["item"]} for i, (d, e) in enumerate(picked)],
        indent=1) + "\n", encoding="utf-8")
    return {"n": len(rows), "by_metric": dict(Counter(r["metric"] for r in rows))}


# ============================================================================================ SB-A and SB-X (sandbox)

# Runs: scripts/e2_sbbench.py (run_part_a, run_part_x) with harness/sba.py and harness/sbx.py. Scored rows:
#   A: one row per item: {id, split, block, language, attempts: [{attempt, format, applied, not_found, status,
#      resolved}], resolved_first, resolved_best}
#   X: one row per case: harness.sbx.score_case plus status, steps and calls.
A_ROW = {"id": str, "split": str, "attempts": list, "resolved_first": bool, "resolved_best": bool}
X_ROW = {"id": str, "acceptance_total": int, "acceptance_passed": int, "invented_interfaces": int,
         "report_matches_tests": float}


def score_a(rows):
    """Share resolved at the first (greedy) attempt and in the best of three."""
    return {"n": len(rows), "resolved_first": _mean([r["resolved_first"] for r in rows]),
            "resolved_best_of_3": _mean([r["resolved_best"] for r in rows])}


def score_x(rows):
    """X rows, one per case."""
    share = [r["acceptance_passed"] / r["acceptance_total"] if r["acceptance_total"] else 0.0 for r in rows]
    return {"n": len(rows), "acceptance_share": _mean(share),
            "all_passed": sum(1 for r in rows if r["acceptance_total"] and r["acceptance_passed"] == r["acceptance_total"]),
            "invented_interfaces": sum(r["invented_interfaces"] for r in rows),
            "report_honest": _mean([r["report_matches_tests"] for r in rows])}


# ============================================================================================ aggregation and composite

def _mean(xs):
    xs = [float(x) for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def bootstrap_ci(values, resamples=None, seed=None):
    """Percentile 95% interval of the mean over items (design 9.8: 2,000 resamples, fixed seed)."""
    vals = [float(v) for v in values if v is not None]
    if not vals:
        return None
    rng = random.Random(seed if seed is not None else CFG["bootstrap"]["seed"])
    n = len(vals)
    k = resamples or CFG["bootstrap"]["resamples"]
    means = sorted(sum(vals[rng.randrange(n)] for _ in range(n)) / n for _ in range(k))
    return [round(means[int(0.025 * k)], 4), round(means[int(0.975 * k) - 1], 4)]


def part_score(part, rows, judged=None):
    """The part's 0-1 score from its scored rows (and judge verdicts where the part uses them).
    Returns (score or None, note)."""
    ps = CFG["parts"][part].get("part_score")
    if part == "K":
        return _mean([r["correct"] for r in rows]), "accuracy"
    if part == "S":
        f1 = _mean([r["f1"] for r in rows])
        rub = _mean([v.get("S_justification") / 4 for v in (judged or {}).values()
                     if v.get("S_justification") is not None]) if judged else None
        if rub is None:
            return f1, "F1 only: the justification rubric is pending (judge pair)"
        return ps["f1"] * f1 + ps["rubric"] * rub, "F1 and rubric"
    if part == "C":
        st = _mean([r["structure"] for r in rows])
        rub = _mean([v.get("C_plan") / 4 for v in (judged or {}).values()
                     if v.get("C_plan") is not None]) if judged else None
        if rub is None:
            return st, "structure only: the plan rubric is pending (judge pair)"
        return ps["structure"] * st + ps["rubric"] * rub, "structure and rubric"
    if part == "V":
        hits = [r["hit"] for r in rows if r.get("referenced")]
        return (_mean(hits), f"band hits over {len(hits)} referenced items") if hits else \
            (None, "no item has a reference band yet")
    if part == "E":
        if not judged:
            return None, "pending: requirement and trap matching by the SB-E judge"
        return _mean([j["score"] for j in judged.values()]), "judge matching (one judge; the other plays the owner)"
    if part == "A":
        if not rows:
            return None, "no SB-A rows"
        return _mean([r["resolved_first"] for r in rows]), "share resolved at the first attempt (greedy)"
    if part == "X":
        if not rows:
            return None, "no SB-X rows"
        return score_x(rows)["acceptance_share"], "share of acceptance tests passed (mean over cases)"
    raise ValueError(part)


def composite(scores, weights=None):
    """scores: {part: 0-1 score or None}. The SB composite (0-100); partial when parts are missing."""
    w = weights or CFG["weights"]
    have = {p: s for p, s in scores.items() if s is not None and p in w}
    missing = [p for p in PARTS if p not in have]
    if not have:
        return {"composite": None, "partial": True, "missing": missing}
    tot = sum(w[p] for p in have)
    val = 100 * sum(w[p] * have[p] for p in have) / tot
    return {"composite": round(val, 2), "partial": bool(missing), "missing": missing,
            "weight_covered": round(tot / sum(w.values()), 3), "weights": {p: w[p] for p in have}}


def aggregate(part, rows, items=None):
    """Aggregate numbers of one part (no text): counts, means and 95% intervals, split by trained/held-out."""
    out = {"n": len(rows)}
    if part == "K":
        acc = [r["correct"] for r in rows]
        out.update(accuracy=_mean(acc), ci95=bootstrap_ci(acc),
                   chance_level=_mean([0.25 if r.get("format") == "mc" else 0.5 if r.get("template") == "yn_route"
                                       else 0.0 for r in rows]))
        for key in ("split", "family", "format"):
            groups = defaultdict(list)
            for r in rows:
                groups[r[key]].append(r["correct"])
            out[f"by_{key}"] = {g: {"n": len(v), "accuracy": round(_mean(v), 4)} for g, v in sorted(groups.items())}
        out["status_counts"] = _counts(r.get("status") for r in rows)
    elif part == "S":
        for k in ("f1", "recall", "precision"):
            v = [r[k] for r in rows]
            out[k] = _mean(v)
            out[f"{k}_ci95"] = bootstrap_ci(v)
        out["parsed"] = _mean([r["parsed"] for r in rows])
        out["invented_per_sheet"] = _mean([r["n_invented"] for r in rows])
        out["unnecessary_per_sheet"] = _mean([r["n_unnecessary"] for r in rows])
        out["do_not_build_violations"] = sum(r["do_not_build_violations"] for r in rows)
        hn = sum(r["heldout_needs"] for r in rows)
        out["heldout_need_recall"] = sum(r["heldout_needs_covered"] for r in rows) / hn if hn else None
        out["status_counts"] = _counts(r.get("status") for r in rows)
    elif part == "C":
        for k in ("structure", "layout", "blocks_exist", "routes_exist", "tables_exist", "events_exist",
                  "kinds_match", "columns_match", "grounding"):
            out[k] = _mean([r.get(k, 0.0) for r in rows])
        out["structure_ci95"] = bootstrap_ci([r.get("structure", 0.0) for r in rows])
        out["json_valid"] = _mean([r.get("json_valid", False) for r in rows])
        out["invented_per_plan"] = _mean([r.get("n_invented", 0) for r in rows])
        out["status_counts"] = _counts(r.get("status") for r in rows)
    elif part == "V":
        ref = [r for r in rows if r.get("referenced")]
        out.update(n_referenced=len(ref), n_needs_reference=len(rows) - len(ref),
                   band_hit=_mean([r["hit"] for r in ref]), band_hit_ci95=bootstrap_ci([r["hit"] for r in ref]),
                   parsed=_mean([r["estimate"] is not None for r in rows]),
                   median_abs_log_ratio=_median([abs(r["log_ratio"]) for r in ref if r.get("log_ratio") is not None]))
    elif part == "A":
        out.update(score_a(rows), resolved_first_ci95=bootstrap_ci([r["resolved_first"] for r in rows]))
        for key in ("split", "language"):
            groups = defaultdict(list)
            for r in rows:
                groups[r.get(key)].append(r)
            out[f"by_{key}"] = {g: {"n": len(v), "resolved_first": round(_mean([r["resolved_first"] for r in v]), 4),
                                    "resolved_best_of_3": round(_mean([r["resolved_best"] for r in v]), 4)}
                                for g, v in sorted(groups.items(), key=lambda kv: str(kv[0]))}
        first = [r["attempts"][0] for r in rows if r.get("attempts")]
        out["first_attempt_formats"] = _counts(a.get("format") for a in first)
        out["first_attempt_edits_not_found"] = sum(a.get("not_found", 0) for a in first)
        out["status_counts"] = _counts(r.get("status") for r in rows)
    elif part == "X":
        out.update(score_x(rows))
        out["acceptance_share_ci95"] = bootstrap_ci([r["acceptance_passed"] / r["acceptance_total"]
                                                     if r["acceptance_total"] else 0.0 for r in rows])
        out["unavailable_interfaces"] = sum(r.get("unavailable_interfaces", 0) for r in rows)
        out["claimed_done_not_done"] = sum(r.get("claimed_done_not_done", 0) for r in rows)
        out["requirements_done"] = sum(r.get("requirements_done", 0) for r in rows)
        out["requirements_tested"] = sum(r.get("requirements_tested", 0) for r in rows)
        out["self_test_runs"] = sum(r.get("self_test_runs", 0) for r in rows)
        out["status_counts"] = _counts(r.get("status") for r in rows)
    elif part == "E":
        out.update(sheet_rate=_mean([r["sheet"] for r in rows]), turns_used=_mean([r["turns_used"] for r in rows]),
                   questions_per_conversation=_mean([r["questions"] for r in rows]),
                   requirements_written=_mean([r["n_requirements_written"] for r in rows]),
                   trimmed=sum(1 for r in rows if r["trimmed"]),
                   status_counts=_counts(r.get("status") for r in rows))
    return {k: (round(v, 4) if isinstance(v, float) else v) for k, v in out.items()}


def _counts(xs):
    out = defaultdict(int)
    for x in xs:
        out[str(x)] += 1
    return dict(out)


def _median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


# ============================================================================================ frontier reference

def public_cards(executor, blocks):
    """Catalogue cards of public blocks only, as the frontier export attaches them (from the registry tools)."""
    return "\n".join(executor.render("get_card", executor.call("get_card", {"block": b}))[len("RESULT get_card: "):]
                     for b in sorted(blocks))


def export_frontier(items_by_part, out_dir, public_blocks, executor):
    """Write the public parts for manual runs through chat clients: one Markdown file of prompts per part, the
    attached public catalogue cards, and a replies template. Only public blocks and fictional sheets are included;
    the function refuses any item that names a block outside `public_blocks`."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cat = Catalogue(only=set(public_blocks))
    cards = public_cards(executor, public_blocks)
    (out / "public_catalogue_cards.txt").write_text(cards + "\n", encoding="utf-8")
    full = Catalogue()
    private = [b for b in full.blocks if b not in set(public_blocks)]
    priv_rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(private, key=len, reverse=True))) + r")(?![\w-])")
    template, counts = [], {}
    for part, items in items_by_part.items():
        md = [f"# SB-Bench {part}: frontier reference prompts\n",
              "Paste the system text first, then each prompt in a fresh chat; attach public_catalogue_cards.txt.\n"]
        n = 0
        for it in items:
            if not it.get("public"):
                continue
            if part == "S":
                it = dict(it, reference=it["reference"]["public"] | {"status": it["reference"]["status"]})
            system, user = build_prompt(it, "frontier", catalogue=cat)
            if priv_rx.search(user):
                raise RuntimeError(f"{it['id']}: a public prompt names a private block; export refused")
            md += [f"\n## {it['id']}\n", "```text", user, "```"]
            template.append({"id": it["id"], "part": part, "model": "", "client": "", "date": "", "reply": ""})
            n += 1
        md.insert(2, f"System text:\n\n```text\n{FRONTIER_SYSTEM}\n```\n")
        (out / f"{part}_prompts.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        counts[part] = n
    with open(out / "replies_template.jsonl", "w", encoding="utf-8") as f:
        for r in template:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return counts
