"""Skill-stage F5 integration plans on the accepted requirement sheets (design 6.4 F5, 6.5, 5.6; config
skill_generation.yaml `formats.F5_integration` and `plans`; runbook Q85). Driven by scripts/skill_derive.py --stage f5;
the teacher loop is P5's (harness/p5.run_items).

The input is F3's: the sheet as SB-S and SB-C show it (harness/skillfmt.sheet_for_reading: the owner's volunteered
traps among the requirements) and F3's reference choices (the need library's references, trained blocks only). The
blocks are not the teacher's choice. The teacher sees, for every selected block, the registry facts it may name (the
routes, own tables with their columns, jobs and events most related to the requirements the block serves; test files
left out), and writes the plan in SB-C's fixed JSON layout (harness/sbbench.C_LAYOUT, plan version sbc-1).

The check is SB-C's structure check (harness/sbbench.check_plan) made strict, plus what a plan for this sheet must hold
(`plans.keep_if`): nothing invented (every route, table, column, job and event named exists in that block, or it is
listed in new_components), every selected block in the plan and grounded by at least one registry fact, no block
outside the selection and the trained shared platform blocks, flows that cover most of the block requirements and
cite only the sheet's requirement ids, one new component per need no block covers, permissions, migration steps, an
open question per concern, no other block named in the free text, and no 13-word run shared with SB-Bench.
A training row (made at G1b) pairs the sheet and the selection, as SB-C asks, with the plan; the registry facts of
the teacher's prompt are not part of it.

Revision 1 (15 Dec, after the first smoke: 0 of 3 plans kept after 2 attempts, every failure a new part written as if
it existed): the prompt states the conventions check_plan already accepts (kind "new" for flow ends not in the facts,
block "new" for parts outside the selected blocks, new link columns listed in new_components). The checks are unchanged.

Revision 2 (15 Dec, after round 2: unknown blocks gone, but 0 of 5 plans kept after 2 attempts, nearly all for invented
names, most of them near misses: a real route with another method or without its :id, a real table under another
block, a route for a block with no routes): with `plans.repair`, a failed attempt is followed by a repair prompt (the
same prompt, the previous plan, and what the check found, `feedback`), not by the same prompt again. The checks are
unchanged; the training row holds only the accepted plan.

Revision 3 (15 Dec, after round 3: 1 of 5 kept, and that one passed by listing 10 tables ovm-drive already has as new
components; the three plans kept in rounds 1-3 are 1,955-2,603 subject tokens, over SB-C's answer budget of 1,700,
while SB-C's 30 reference plans are 892-1,411, for sheets of 13-19 requirements): the plan is written for the
SB-C-sized part of the sheet (`plans.sheet`, the part F4's owner knows: harness/skilldlg.dialogue_sheet), the prompt
asks for a one-page plan and says new_components holds only what does not exist yet, and two checks are added:
the plan as compact JSON within `keep_if.plan_chars` characters (too_long), and no new component that is a route,
table, job or event the registry has for a selected block or for the block it names (declared_existing).

Revision 4 (15 Dec, after round 4: 3 of 9 kept; of 19 failed attempts 14 too long, at 4,811-5,790 characters, and the
repair prompt shortened them little, three times not at all): the prompt and the too_long feedback state SB-C's sizes
(`plans.size`, from SB-C's 30 reference plans: 3-6 flows, 4-7 routes, 2 permissions, 4 migration steps) as limits,
and the feedback counts what the plan has. The checks are unchanged.

Revision 5 (15 Dec, after round 5: too_long down to 1 of 22 failed attempts, but 3 of 9 kept again, with invented 13
and grounding 6; 4 of 16 repair attempts copied an earlier attempt word for word, and more nearly so): a repair
attempt that repeats an earlier attempt is followed by the F5 prompt again (next_prompt), not by the same repair;
and the route limit is one per selected block when there are more selected blocks than `plans.size.interfaces`
(route_limit), with the prompt asking for at least one fact of every selected block. The checks are unchanged.
"""
import hashlib
import inspect
import json
import re
from pathlib import Path

from . import sbbench as sb
from . import skillfmt as F
from .p5 import is_table_name, parse_json
from .skilldlg import dialogue_sheet
from .skillgen import SCFG, ngrams, words

PL = SCFG["plans"]
WORD_RX = re.compile(r"[a-z]{3,}")
STOP = {"the", "and", "for", "with", "our", "all", "that", "this", "are", "can", "from", "have", "who", "each", "per",
        "need", "needs", "want", "wants", "must", "should", "would", "every", "they", "them", "their", "when", "what",
        "api", "get", "post", "put", "patch", "delete", "new", "via", "into", "out", "one", "two", "not", "use"}


def _words(s):
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(s or "")).replace("_", " ").replace("-", " ").replace("/", " ")
    out = set()
    for w in WORD_RX.findall(s.lower()):
        if w not in STOP:
            out.add(w)
            if w.endswith("s") and len(w) > 4:
                out.add(w[:-1])
    return out


def plan_sheet(sheet):
    """The sheet an F5 plan is written for: with `plans.sheet` (revision 3) the SB-C-sized part, else the whole sheet."""
    part = PL.get("sheet")
    return dialogue_sheet(sheet, part["per_need"], part["cap"]) if part else sheet


def selection(ref):
    """The selected blocks, in the order of the sheet's needs, with the requirement ids each serves."""
    out = {}
    for e in ref:
        if e["choice"] not in ("build", "external"):
            out.setdefault(e["choice"], []).extend(e["requirements"])
    return out


def block_context(con, block, req_text, k=None):
    """The registry facts the teacher may name for one block: routes (not from test files), own tables with their
    columns, jobs and events; the ones sharing most words with the block's requirements first, then alphabetical;
    at most `plans.context` of each."""
    k = k or PL["context"]
    routes = con.execute("SELECT DISTINCT i.method, i.path FROM interfaces i LEFT JOIN files f ON f.key = i.file "
                         "WHERE i.block=? AND COALESCE(f.kind, 'code') != 'test'", (block,)).fetchall()
    tables = {}
    for name, cols in con.execute("SELECT name, columns_json FROM entities WHERE block=? AND op IN ('create', 'alter')",
                                  (block,)):
        if not is_table_name(name):
            continue
        c = [x.split()[0] for x in json.loads(cols or "[]") if x.strip()]
        if name not in tables or len(c) > len(tables[name]):
            tables[name] = c
    events = con.execute("SELECT DISTINCT name, kind, role FROM events WHERE block=?", (block,)).fetchall()
    want = _words(req_text)

    def rank(items, text):
        return sorted(items, key=lambda x: (-len(_words(text(x)) & want), text(x)))

    return {"routes": [f"{m.upper()} {p}" for m, p in rank(routes, lambda r: r[1] + " " + r[0])[: k["routes"]]],
            "tables": [{"table": t, "columns": c[: k["columns"]]}
                       for t, c in rank(list(tables.items()), lambda x: x[0] + " " + " ".join(x[1]))[: k["tables"]]],
            "events": [{"name": n, "kind": kd, "role": r} for n, kd, r in rank(events, lambda e: e[0])[: k["events"]]]}


def render_context(ctx, names):
    out = []
    for b, c in ctx.items():
        lines = [f"- {b} ({names.get(b, b)}):"]
        lines.append("  routes: " + ("; ".join(c["routes"]) if c["routes"] else "(none listed)"))
        lines.append("  tables: " + ("; ".join(f"{t['table']}({', '.join(t['columns'])})" for t in c["tables"])
                                     if c["tables"] else "(none listed)"))
        lines.append("  jobs and events: " + ("; ".join(f"{e['name']} ({e['kind']}, {e['role']})" for e in c["events"])
                                              if c["events"] else "(none listed)"))
        out.append("\n".join(lines))
    return "\n".join(out)


SYSTEM_F5 = ("You write the work of an experienced software builder for small businesses. You answer with one JSON "
             "object and nothing else.")

F5_TEMPLATE = """A business owner's requirement sheet, the blocks an experienced builder chose for it, and what the catalogue's registry lists for each block.

{sheet}

Selected blocks, with the requirements each one serves:
{selection}

Needs no block covers (list each in new_components: built as glue or a new part, or an outside service connected to the suite; block "new" unless it is built into a selected block):
{gaps}

What the builder noticed in the sheet (raise each in open_questions, in your own words):
{concerns}

Registry facts of the selected blocks (name only these routes, tables, columns, jobs and events; anything else the plan needs goes in new_components):
{facts}

Write the builder's integration plan for this business: the business entities the blocks share and the column that links them, the flows that serve the requirements (each flow lists the ids of the requirements it serves; cover as many as you can), the routes and the jobs or events used, who may do what, what has to be made new, the migration steps from the owner's current tools, and the open questions. Name only the selected blocks{shared_note}. Write in plain words, no marketing. Keep it to a one-page plan, the whole JSON under {plan_chars:,} characters: at most {size[flows]} flows, each serving several requirements; at most {routes} routes in interfaces_used; every selected block named with at least one of its facts somewhere in the plan; {size[permissions]} permissions at most; at most {size[migration_steps]} migration steps; short phrases everywhere.

How to write what is new (every name is checked against the registry facts above; one that is not there counts as invented unless new_components lists it under the same name):
- new_components holds only what does not exist yet: a route, table, job or event listed in the facts is used as it is, under its own block, and never listed as new.
- interfaces_used and events_used list only routes, jobs and events from the facts.
- In shared_entities, use tables and columns from the facts; a link column that has to be added is listed in new_components with kind "table" and the column's name as its name.
- In flows, a trigger or action that is not in the facts has kind "new".
- A part that belongs to none of the selected blocks (an outside service, a new app) has block "new" everywhere in the plan; never make up a block id.
{layout}"""


def f5_prompt(item, names):
    sel = selection(item["ref"])
    sel_txt = "\n".join(f"- {b} ({names.get(b, b)}): requirements {', '.join(r)}" for b, r in sel.items())
    gaps = [f"- {e['area']}: requirements {', '.join(e['requirements'])} -> {e['choice']}"
            for e in item["ref"] if e["choice"] in ("build", "external")]
    conc = "\n".join(f"- {c['requirement']}: {c['should_find']}" for c in item["concerns"]) or "- (nothing in particular)"
    shared = item.get("shared") or []
    note = (f", and if a plan needs them, these shared platform blocks: {', '.join(shared)}" if shared else "")
    return F5_TEMPLATE.format(sheet=sb.render_sheet(item["read_sheet"]), selection=sel_txt,
                              gaps="\n".join(gaps) or "- (none)", concerns=conc,
                              facts=render_context(item["context"], names), shared_note=note, layout=sb.C_LAYOUT,
                              plan_chars=PL["keep_if"]["plan_chars"], size=PL["size"], routes=route_limit(item))


def route_limit(item):
    """The most routes interfaces_used may list (revision 5): `plans.size.interfaces`, or one per selected block when
    there are more selected blocks, so that the size limit never stands against grounding every block."""
    return max(PL["size"]["interfaces"], len(selection(item["ref"])))


def _free_text(plan):
    parts = []
    for x in plan.get("blocks") or []:
        parts.append(str(x.get("role", "")))
    for x in plan.get("shared_entities") or []:
        parts.append(str(x.get("entity", "")))
    for x in plan.get("permissions") or []:
        parts += [str(x.get("role", "")), str(x.get("access", ""))]
    for x in plan.get("new_components") or []:
        parts.append(str(x.get("purpose", "")))
    for x in plan.get("migration_steps") or []:
        parts.append(str(x.get("action", "")))
    parts += [str(q) for q in plan.get("open_questions") or []]
    return " ".join(parts).lower()


ROUTE_RX = re.compile(r"^(GET|POST|PUT|PATCH|DELETE)\s+(/\S*)$", re.I)


def plan_chars(plan):
    """The plan's size as the training row holds it: compact JSON (json.dumps), in characters (revision 3)."""
    return len(json.dumps(plan, ensure_ascii=False))


def declared_existing(plan, blocks, facts):
    """New components that the registry already has (revision 3): a route, table, job or event of a selected block or
    of the block the component names. [(name, block that has it)]."""
    out = []
    for nc in plan.get("new_components") or []:
        if not isinstance(nc, dict):
            continue
        name = str(nc.get("name", "")).strip()
        m = ROUTE_RX.match(name)
        for b in list(dict.fromkeys(list(blocks) + [str(nc.get("block", "")).strip()])):
            if (m and facts.has_route(b, m.group(1), m.group(2))) or facts.has_table(b, name) or \
                    any(e[0] == name.lower() for e in facts.events.get(b, ())):
                out.append((name, b))
                break
    return out


def check_f5(text, item, facts, block_terms=(), sb_grams=frozenset(), ngram=None):
    """(plan, "ok") or (None, why) with why one of: not_json, layout, too_long, unknown_block, outside_selection,
    selection_missing, invented, declared_existing, grounding, requirement_id, coverage, new_components, incomplete,
    open_questions, names_other_block, sbbench_overlap."""
    keep = PL["keep_if"]
    plan = parse_json(text)
    if not isinstance(plan, dict):
        return None, "not_json"
    if sb.plan_layout_errors(plan):
        return None, "layout"
    if keep.get("plan_chars") and plan_chars(plan) > keep["plan_chars"]:
        return None, "too_long"
    sel = selection(item["ref"])
    shared = item.get("shared") or []
    res = sb.check_plan(plan, list(sel), facts, shared)
    if res["unknown_blocks"]:
        return None, "unknown_block"
    if len(res["outside_selection"]) > keep["outside_selection"]:
        return None, "outside_selection"
    if set(sel) - {str(x.get("block", "")).strip() for x in plan["blocks"]}:
        return None, "selection_missing"
    if res["n_invented"] > keep["invented"]:
        return None, "invented"
    if "declared_existing" in keep and len(declared_existing(plan, list(sel) + list(shared), facts)) > \
            keep["declared_existing"]:
        return None, "declared_existing"
    if res["grounding"] < keep["grounding"]:
        return None, "grounding"
    ids = {r["id"] for r in item["read_sheet"]["requirements"]}
    cited = {str(r) for f in plan["flows"] for r in f["requirements"]}
    if not plan["flows"] or cited - ids:
        return None, "requirement_id"
    served = {r for rs in sel.values() for r in rs}
    if served and len(served & cited) / len(served) < keep["requirement_coverage"]:
        return None, "coverage"
    n_gap = sum(1 for e in item["ref"] if e["choice"] in ("build", "external"))
    if len(plan["new_components"]) < n_gap:
        return None, "new_components"
    if not plan["permissions"] or not plan["migration_steps"]:
        return None, "incomplete"
    if len(plan["open_questions"]) < max(1, len(item["concerns"])) or \
            not all(len(words(q)) >= 5 for q in plan["open_questions"]):
        return None, "open_questions"
    allowed = {b.lower() for b in list(sel) + list(shared)}
    blob = _free_text(plan)
    for t in block_terms:
        if t.lower() not in allowed and re.search(rf"(?<![\w-]){re.escape(t.lower())}(?![\w-])", blob):
            return None, "names_other_block"
    if sb_grams and ngrams(blob, ngram or SCFG["sheets"]["check"]["sbbench_ngram"]) & sb_grams:
        return None, "sbbench_overlap"
    plan = dict(plan, plan_version="sbc-1")
    return plan, "ok"


REPAIR_TEMPLATE = """{prompt}

Your previous plan for this sheet:
{previous}

It does not pass the check: {feedback}
Write the whole plan again, corrected, in the same layout."""


def feedback(text, item, facts, block_terms=(), sb_grams=frozenset()):
    """What the check found in a failed plan, in words the teacher can act on (revision 2: a failed attempt is
    followed by a repair prompt, not a blind resample)."""
    why = check_f5(text, item, facts, block_terms, sb_grams)[1]
    plan = parse_json(text)
    if why == "not_json":
        return "the reply was not one JSON object."
    if why == "layout":
        return "the layout: " + "; ".join(sb.plan_layout_errors(plan)[:6]) + "."
    if why == "too_long":
        z = PL["size"]
        n = {k: len(plan.get(f) or []) for k, f in (("flows", "flows"), ("interfaces", "interfaces_used"),
                                                    ("permissions", "permissions"), ("migration_steps", "migration_steps"))}
        return (f"the plan is {plan_chars(plan):,} characters as compact JSON and must stay under "
                f"{PL['keep_if']['plan_chars']:,}. It has {n['flows']} flows, {n['interfaces']} routes in interfaces_used, "
                f"{n['permissions']} permissions and {n['migration_steps']} migration steps: write at most {z['flows']} flows "
                f"(merge flows that serve related requirements), {route_limit(item)} routes, {z['permissions']} permissions and "
                f"{z['migration_steps']} migration steps, and shorten every phrase. Do not repeat the previous plan.")
    sel = selection(item["ref"])
    res = sb.check_plan(plan, list(sel), facts, item.get("shared") or [])
    if why == "declared_existing":
        have = declared_existing(plan, list(sel) + list(item.get("shared") or []), facts)
        return ("new_components lists what the registry already has: " +
                "; ".join(f"{n} (block {b})" for n, b in have[:12]) + ". Use each as it is, under the block that has "
                "it, and keep new_components for what has to be made.")
    if why == "unknown_block":
        return (f"these block ids are not in the catalogue: {', '.join(res['unknown_blocks'])}. A part outside the selected "
                'blocks has block "new".')
    if why == "outside_selection":
        return f"these blocks were not selected: {', '.join(res['outside_selection'])}. Name only the selected blocks."
    if why == "selection_missing":
        named = {str(x.get("block", "")).strip() for x in plan["blocks"]}
        return f"these selected blocks are missing from blocks: {', '.join(b for b in sel if b not in named)}."
    if why == "invented":
        names = [f"{i['kind'].replace('flow ', '')} {i['name']} (block {i['block']})" for i in res["invented"][:12]]
        return ("these are not in the registry facts of the block named: " + "; ".join(names) + ". Replace each with a "
                "fact listed for that block, or list it in new_components under the same name (a new column: kind "
                '"table" and the column\'s name), or, in a flow, give it kind "new".')
    if why == "grounding":
        hit = {i["block"] for i in res["invented"]}
        return ("every selected block with registry facts must be referenced by at least one of its listed routes, "
                "tables, jobs or events" + (f"; check {', '.join(sorted(hit))}" if hit else "") + ".")
    ids = {r["id"] for r in item["read_sheet"]["requirements"]}
    cited = {str(r) for f in plan["flows"] for r in f["requirements"]}
    if why == "requirement_id":
        return (f"flows cite requirement ids that are not in the sheet: {', '.join(sorted(cited - ids))}"
                if cited - ids else "the plan has no flows.")
    if why == "coverage":
        served = {r for rs in sel.values() for r in rs}
        return f"no flow serves these requirements of the selected blocks: {', '.join(sorted(served - cited))}."
    if why == "new_components":
        return "list each need no block covers in new_components."
    if why == "incomplete":
        return "permissions and migration_steps must not be empty."
    if why == "open_questions":
        return (f"open_questions must raise each of the {max(1, len(item['concerns']))} concerns, each in at least five "
                "words.")
    if why == "names_other_block":
        return "the free text names a block that is not selected."
    if why == "sbbench_overlap":
        return "part of the wording repeats a benchmark text; say it in other words."
    return f"{why}."


def repair_prompt(prompt, previous, fb):
    return REPAIR_TEMPLATE.format(prompt=prompt, previous=previous.strip(), feedback=fb)


def next_prompt(base, earlier, fb):
    """The prompt of the next attempt from the item's earlier attempts (raw records, oldest first; fb(text) gives the
    check's feedback): the F5 prompt at the first attempt, after an accepted one, or without `plans.repair`; else the
    repair prompt of the last attempt (revision 2), unless that attempt repeats an earlier one word for word: then the
    F5 prompt again, a fresh sample (revision 5: shown its plan, the teacher often copied it)."""
    if not PL.get("repair") or not earlier or earlier[-1].get("ok"):
        return base
    last = earlier[-1]["text"].strip()
    if any(r["text"].strip() == last for r in earlier[:-1]):
        return base
    return repair_prompt(base, last, fb(last))


def plan_measures(plan, item, facts):
    """SB-C's structure measures of an accepted plan, for the report."""
    sel = selection(item["ref"])
    res = sb.check_plan(plan, list(sel), facts, item.get("shared") or [])
    served = {r for rs in sel.values() for r in rs}
    cited = {str(r) for f in plan["flows"] for r in f["requirements"]}
    return {"structure": res["structure"], "n_references": res["n_references"],
            "coverage": round(len(served & cited) / len(served), 3) if served else 1.0,
            "flows": len(plan["flows"]), "new_components": len(plan["new_components"]), "chars": plan_chars(plan)}


def protocol_version():
    """Fingerprint of the F5 prompt and checks (this module), the protocol's `plans` settings, SB-C's layout and
    structure checks and the sheet rendering and F3 reference it builds on; outputs live in folders named after it."""
    parts = [Path(__file__).read_text(encoding="utf-8"), json.dumps(PL, sort_keys=True, default=str), sb.C_LAYOUT,
             inspect.getsource(sb.check_plan), inspect.getsource(sb.plan_layout_errors),
             inspect.getsource(sb.render_sheet), inspect.getsource(F.sheet_for_reading), inspect.getsource(F.reference),
             inspect.getsource(F.choose), inspect.getsource(F.concerns), inspect.getsource(dialogue_sheet),
             json.dumps(SCFG["formats"]["F5_integration"], sort_keys=True, default=str)]
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:12]
