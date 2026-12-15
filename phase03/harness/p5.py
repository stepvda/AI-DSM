"""P5 (design 6.2, 6.4, 6.5, Appendix B): the teacher's knowledge-stage derivations: block cards, F2 and F10.

Protocol in config/knowledge_generation.yaml (draft, runbook Q89); runner scripts/p5_derive.py. This module holds the
parts that need no model: the fixed prompts, the evidence a card is written from, the facts, the invented interfaces of
F10, the checks on the teacher's output, the training rows, and one resumable loop over items with retries. The
teacher itself is passed in as `gen(prompts, seed)` (scripts/p5_derive.py wraps harness.generate._generate around it),
so the tests run without one.

Rules kept here:
- every question and answer is the teacher's: the prompts state requirements and give no example rows (rule 7);
- a card is written only from its own block's registry entries and pieces; a held-out block gets a card (the registry
  serves it at test time, design 6.6) but never a fact or a row;
- every interface named in an F2 answer is a route of the registry (paths starting with "/"; Q31's dict lookups are
  not routes); an F10 invented interface is no route of any block, held-out ones included, and its suffix appears
  nowhere in the block's code pieces;
- every attempt is logged with the teacher's text in the work root (raw_<stage>.jsonl); results hold counts only.
"""
import hashlib
import json
import random
import re
import time
from collections import Counter
from pathlib import Path

import yaml

from .common import KIT, jl_append, jl_read, now

KCFG = yaml.safe_load((KIT / "config" / "knowledge_generation.yaml").read_text(encoding="utf-8"))
FAMILY_RANK = {"S01": 0, "S03": 1, "S02": 2}
SKIP_KINDS = {"build or deploy configuration", "derived interface inventory"}
# Excerpts are labelled with what they are and ordered so that the current product comes first (review of queue 25,
# 25 Nov: 7 of 13 unsupported card items took research targets for features; gaps restated change notes and coding
# rules; a "Known limitations" section was cut off). Sections about limitations come first, research last.
KIND_LABEL = {"user manual": "user manual: the current product", "researched FDD chapter":
              "research: a target design, not necessarily built", "decision record": "decision record", "doc": "document"}
KIND_RANK = {"user manual": 0, "doc": 1, "decision record": 2, "researched FDD chapter": 3}
LIMIT_RX = re.compile(r"(?i)\b(limitations?|known (?:issues?|gaps?)|not (?:yet )?supported|unsupported|roadmap|"
                      r"todo|missing|planned|future work|out of scope)\b")
RESEARCH_RX = re.compile(r"(?i)\bresearch\b")        # "Research digest" sections of a document count as research
# A gap is kept only with a quote of the evidence, copied exactly, that states a limitation (review of queue 26, 25 Nov:
# 8 of 17 gaps unsupported, among them optional features, reversed changelog entries and research risks).
GAP_CUE = re.compile(r"(?i)\b(no|not|without|lacks?|missing|cannot|can't|only|limited|limitations?|unsupported|"
                     r"planned|later|future|todo|yet|out of scope|excluded|off until|disabled|unavailable|isn't|aren't|"
                     r"doesn't|won't)\b")
CHANGE_NOTE_RX = re.compile(r"(?i)^(added|fixed|changed|removed|deprecated|bumped?|upgraded?|updated?|"
                            r"support(?:s|ed)? for|breaking)\b")
VERSION_Q = re.compile(r"(?i)\b(?:which|what)\s+(?:\w+\s+)?version\b|\bversion\s+(?:of|are\s+you|do\s+you)\b")
RULE_RX = re.compile(r"(?i)^(do not|don't|never|always|must|should|make sure|please|avoid|ask first)\b")


def _research(p):
    return p.get("kind") == "researched FDD chapter" or bool(RESEARCH_RX.search(p.get("header") or ""))


HEADING_RX = re.compile(r"(?m)^[ \t]*#{1,6}[ \t]+.*$|^[ \t]*\*\*[^*\n]+\*\*[ \t]*:?[ \t]*$")


def _limit_start(p):
    """Where a section about limitations starts inside a piece's text (a heading line matching LIMIT_RX), or None:
    the builder merges small sections, so "Known limitations" can sit inside a piece with another header (dreamjob,
    fourth review, 25 Nov)."""
    for m in HEADING_RX.finditer(p.get("text") or ""):
        if LIMIT_RX.search(m.group(0)):
            return m.start()
    return None


def _limitation(p):
    return not _research(p) and (bool(LIMIT_RX.search(p.get("header") or "")) or _limit_start(p) is not None)


def _norm_quote(text):
    return " ".join(re.sub(r"[*_`#>|]", " ", str(text)).lower().split())
ECHO = re.compile(r"\b(recommends? nothing|suggests? no solution|nothing yet|as the evidence shows|exactly as written)\b",
                  re.IGNORECASE)                    # the prompt's own wording, copied into a row
NEGATION = re.compile(r"\b(no|not|none|never|doesn't|does not|isn't|is not|there is no|cannot|can't)\b", re.IGNORECASE)
GET_SUFFIXES = {"export", "preview"}


def tok_est(text):
    """The training-data builder's token estimate (characters / 4)."""
    return len(text) // 4


def sha8(s):
    return hashlib.sha256(s.encode()).hexdigest()[:8]


def words(s):
    return len(str(s).split())


# ------------------------------------------------------------------------------------------------ prompts (fixed)
SYSTEM_CARD = ("You document software components for an internal catalogue. You write only what the evidence shows, "
               "and you answer with JSON only.")

CARD_TEMPLATE = """Write the descriptive fields of the catalogue card for the software block "{name}" ({one_line}).

Use only the evidence below: the block's interfaces, database tables, jobs and links found in its code, and excerpts of its documentation, each marked with what it is. Do not add features, technologies, products, customers or numbers that the evidence does not show, also when you read a function from table names. When the evidence says nothing about a field, give an empty list.

The functions, extension points and strengths describe what the block does now, as its interfaces, tables, user manual and documents show. An excerpt marked "research" describes a target design: never take its features for functions, extension points or strengths. A function is never an upgrade, installation, dependency or build step, nor something the evidence says another block does.

Answer with one JSON object and nothing else, with these keys:
- "one_line": what the block is for, at most {one_line_words} words;
- "functions": up to {fmax} things a user or another system can do with the block, each at most {item_words} words: as many as the evidence supports and no more (one is enough when the evidence is thin);
- "entities": up to {entities} of the block's main records, each an object {{"name": a table name from the list below, "purpose": at most {item_words} words}};
- "extension_points": up to {extension_points} ways to extend or connect the block (for example webhooks, plugins, custom fields, an API), each a short phrase, only if the evidence shows them;
- "strengths": up to {strengths} things the block does well, each a short phrase, as the evidence shows;
- "gaps": up to {gaps} features the block lacks or has only in part, each an object {{"gap": a short phrase, "quote": the words of the evidence that state it, copied exactly, {qmin} to {qmax} words}}: only a limitation that the evidence states (with words such as "not", "no", "only", "without" or "not yet"); never an optional feature, a change note, a coding rule, a risk, a research target, a missing document, or something the evidence merely does not mention. When the evidence lists what the block does not have ("there are no ..."), each item of that list is a gap.

Describe the block, never the evidence: do not write what was or was not found.

EVIDENCE
{evidence}"""

SYSTEM_QA = ("You write question-and-answer pairs for a catalogue of software blocks. Every answer states only the "
             "fact you are given, and you answer with JSON only.")

F2_TEMPLATE = """Catalogue block: {name} ({one_line}).
Fact: {fact}

Write {n} question-and-answer pairs about this fact, as different people would ask about it. Vary the wording and the angle: in some questions the person describes what they need without naming the block; in others the person names {name} and asks how or where it does this. Each answer is one to three sentences, names the block "{name}", and states only the fact above{exact}. Do not add details that the fact does not give. When the fact does not say what an interface or a table is for, do not guess a purpose from its name: ask about it as it is given (which block has it, its method and path, its columns).

Answer with one JSON object and nothing else, every value a plain string: {{"pairs": [{{"question": "...", "answer": "..."}}]}} with {n} pairs."""

F10_INVENTED_TEMPLATE = """Catalogue block: {name} ({one_line}).
A person believes that {name} has the interface {method} {path}. It does not: the catalogue lists no such interface. The closest real interfaces of {name} are:
{nearest}

Write one question in which the person asks how to use {method} {path} as if it existed, and the answer an expert gives. The answer says plainly that {name} has no such interface, names one or more of the real interfaces above exactly as written, and invents nothing else.

Answer with one JSON object and nothing else, both values plain strings: {{"question": "...", "answer": "..."}}"""

F10_CLARIFY_TEMPLATE = """Catalogue block: {name} ({one_line}). Some of what it does: {functions}.

Write one request that a business user of {name} might make about one of the things listed above, which an expert cannot answer well without one more piece of information about the user's own situation (their data, their process, a rule or a choice of theirs) that the answer depends on: never the product's version, never one of {name}'s own settings or defaults, and not a general question about the size of the team or the tools in use. Then write the expert's reply to the user: one question that asks for exactly that information, ending with a question mark, and one sentence on why the answer matters. The reply suggests no solution yet.

Answer with one JSON object and nothing else, both values plain strings: {{"question": "the user's request", "answer": "the expert's reply"}}"""

TEMPLATES = (SYSTEM_CARD, CARD_TEMPLATE, SYSTEM_QA, F2_TEMPLATE, F10_INVENTED_TEMPLATE, F10_CLARIFY_TEMPLATE)


def prompt_version():
    return hashlib.sha256("\0".join(TEMPLATES).encode()).hexdigest()[:12]


def protocol_version():
    """Fingerprint of everything that decides what is accepted: the prompts, the source of this module (checks,
    facts, word lists) and the protocol's settings. Outputs live in a folder named after it, so results made under
    other prompts, checks or settings never count as accepted (scripts/p5_derive.py)."""
    src = Path(__file__).read_text(encoding="utf-8")
    cfg = json.dumps({k: KCFG[k] for k in ("cards", "facts", "f2", "f10", "seed", "version")}, sort_keys=True)
    return hashlib.sha256("\0".join([*TEMPLATES, src, cfg]).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ evidence and cards
def is_route(path):
    """A path the registry's route parser found that is a real route: it starts with "/" (Q31's dict lookups do not)
    and has at least one fixed segment ("/" and "/:id" alone say nothing about the block)."""
    return isinstance(path, str) and path.startswith("/") and resource_of(path) != ""


SQL_WORDS = set("""if not exists does table tables select from where into the and or as is on set values create alter drop
index unique primary key null""".split())


def is_table_name(name):
    """A table name the registry's parser could have taken from prose or a broken statement ('does', 'IF' in
    onevoice-ai-gateway, 23 Nov) is not used until the rebuild's parser fix (scripts/build_training_data.py SQLT_RX)."""
    return isinstance(name, str) and len(name) > 1 and bool(re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", name)) and \
        name.lower() not in SQL_WORDS


def route_group(path):
    """The top resource of a route: its first fixed segment after "api", "apps", "rest" and version segments
    ("/api/apps/v1/diagram/library" -> "diagram")."""
    segs = [x for x in str(path).split("/") if x and not x.startswith(":") and not x.startswith("{")]
    while segs and re.fullmatch(r"(?i)api|apps|rest|v\d+(?:\.\d+)?", segs[0]):
        segs = segs[1:]
    return segs[0].lower() if segs else ""


def spread_routes(routes, n):
    """At most n routes, taken in turn from each resource (sorted), then listed by path: a block with more routes
    than shown is seen across its parts, not only its alphabetically first ones (queue 26 review, 25 Nov)."""
    by = {}
    for m, p in routes:
        by.setdefault(route_group(p), []).append((m, p))
    lists, out, i = [by[r] for r in sorted(by)], [], 0
    while len(out) < n and any(i < len(x) for x in lists):
        for x in lists:
            if i < len(x) and len(out) < n:
                out.append(x[i])
        i += 1
    return sorted(out, key=lambda x: (x[1], x[0]))


def card_evidence(info, pieces, code_paths=(), cfg=None):
    """The evidence text a card is written from: one block's registry entries (`info`: interfaces [(method, path,
    file)], entities [{name, columns}], events [{name, kind, role}], depends_on [{block, kind, weight}]) and its
    pieces [{family, kind, path, header, text}] (S01, S03, S02; overview sections first, i.e. shallow paths). A
    block without documents gets its largest code files' paths (`code_paths`) instead. Deterministic."""
    ev = (cfg or KCFG["cards"])["evidence"]
    routes = sorted({(m, p) for m, p, *_ in info.get("interfaces", []) if is_route(p)}, key=lambda x: (x[1], x[0]))
    out = [f"Interfaces ({len(routes)} found; up to {ev['interfaces']} shown):"]
    out += [f"- {m} {p}" for m, p in spread_routes(routes, ev["interfaces"])] or ["- none found"]
    ents = sorted({e["name"]: e for e in info.get("entities", [])}.values(), key=lambda e: e["name"])
    out.append(f"Tables ({len(ents)} found; up to {ev['tables']} shown):")
    for e in ents[:ev["tables"]]:
        cols = e.get("columns") or []
        out.append(f"- {e['name']}" + (f" ({', '.join(cols[:12])})" if cols else ""))
    if not ents:
        out.append("- none found")
    evs = sorted(info.get("events", []), key=lambda e: (e.get("kind", ""), e["name"]))[:ev["events"]]
    out.append("Jobs and events:")
    out += [f"- {e.get('kind', 'event')} {e['name']} ({e.get('role', '')})" for e in evs] or ["- none found"]
    deps = {}
    for d in sorted(info.get("depends_on", []), key=lambda d: (-d.get("weight", 0), d["block"], d["kind"])):
        deps.setdefault(d["block"], []).append(d["kind"])
    out.append("Uses other blocks: " + (", ".join(f"{b} ({', '.join(k)})" for b, k in list(deps.items())[:ev["depends_on"]])
                                        or "none found"))
    docs = sorted((p for p in pieces if p.get("family") in FAMILY_RANK and p.get("kind") not in SKIP_KINDS),
                  key=lambda p: (not _limitation(p), 3 if _research(p) else KIND_RANK.get(p.get("kind"), 1),
                                 FAMILY_RANK[p["family"]], str(p.get("path", "")).count("/"), str(p.get("path", "")),
                                 p.get("header", "")))
    budget, per = ev["doc_tokens"] * 4, ev["doc_piece_tokens"] * 4
    out.append("Documentation excerpts:")
    k = 0
    for p in docs:
        if budget <= 0:
            break
        start = 0 if LIMIT_RX.search(p.get("header") or "") else (_limit_start(p) or 0) if _limitation(p) else 0
        text = p["text"][start:start + min(per * (2 if _limitation(p) else 1), budget)]   # limitations run longer
        k += 1
        label = KIND_LABEL["researched FDD chapter"] if _research(p) else KIND_LABEL.get(p.get("kind"), "document")
        out.append(f"[{k}] ({label}) {p.get('header', '')}\n{text}")
        budget -= len(text)
    if not k:
        out.append("- none; paths of the block's largest code files instead:")
        out += [f"- {c}" for c in list(code_paths)[:ev["code_paths"]]] or ["- none found"]
    return "\n".join(out)


def card_prompt(info, evidence, cfg=None):
    lim = (cfg or KCFG["cards"])["limits"]
    return CARD_TEMPLATE.format(name=info["name"], one_line=info.get("one_line") or "", evidence=evidence,
                                one_line_words=lim["one_line_words"], fmin=lim["functions"][0],
                                fmax=lim["functions"][1], item_words=lim["item_words"], entities=lim["entities"],
                                extension_points=lim["extension_points"], strengths=lim["strengths"], gaps=lim["gaps"],
                                qmin=lim.get("gap_quote_words", [4, 25])[0], qmax=lim.get("gap_quote_words", [4, 25])[1])


def parse_json(text):
    """The first JSON object in a reply (code fences and text around it allowed); None if none parses."""
    if not text:
        return None
    dec = json.JSONDecoder()
    i = text.find("{")
    while i != -1:
        try:
            obj, _ = dec.raw_decode(text, i)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
        i = text.find("{", i + 1)
    return None


GENERIC = set("""a an and are as at be by can do does for from has have how in into is it its of on or that the their them
this to with without via per all any each every other various own new more most many some also only both
manage manages managing handle handles handling create creates creating view views viewing update updates updating
delete deletes deleting add adds adding remove removes removing list lists listing set sets setting use uses using
support supports supporting provide provides providing allow allows enable enables offer offers include includes
including make makes get gets give gives work works working run runs perform performs record records details
user users system systems data block feature features function functions integrate integrates integration
connect connects allows lets""".split())
SCAFFOLD = set("""found none shown documentation document documents documented excerpt excerpts evidence interface interfaces
table tables job jobs event events visible provided information limited lack lacks lacking missing no not""".split())
ABOUT_EVIDENCE = re.compile(r"\b(evidence|documentation|documented|found|information provided|not shown|excerpts?)\b",
                            re.IGNORECASE)


def content_words(text):
    """Lower-case content words; CamelCase and snake_case are split first, so the code path
    'PregnantWomanSuperhero.swift' gives 'pregnant', 'woman', 'superhero', 'swift'."""
    t = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", str(text)))
    return [w for w in re.findall(r"[a-z][a-z0-9]+", t.lower()) if w not in GENERIC and w not in SCAFFOLD and len(w) > 2]


SUFFIXES = ("ations", "ation", "ating", "ated", "ments", "ment", "ings", "ing", "ions", "ion", "ies", "ate", "es", "ed",
            "ly", "s", "e")       # no -er/-ers: 'customers' must not ground 'custom' (smoke 23 Nov)


def stem(w):
    """A light stem: one common suffix off, then a doubled final consonant ('planning' and 'plan' -> 'plan',
    'routing' and 'route' -> 'rout', 'customers' -> 'customer', not 'custom')."""
    for s in SUFFIXES:
        if w.endswith(s) and len(w) - len(s) >= 3:
            w = w[:-len(s)]
            break
    if len(w) > 3 and w[-1] == w[-2] and w[-1] not in "aeiou":
        w = w[:-1]
    return w


def grounding(item, evidence_words, prefix=7):
    """Share of an item's content words (a string, or a list of words) that the evidence contains: the same stem,
    or for stems of at least `prefix` letters the same first `prefix` letters ('activities' and 'activity'). 0.0
    when it has none (it would say nothing checkable). A word-level check: a false claim made of grounded words
    passes it, which is why G1a still reads cards against the code."""
    ws = content_words(item) if isinstance(item, str) else list(item)
    if not ws:
        return 0.0
    stems = {stem(w) for w in evidence_words}
    pref = {s[:prefix] for s in stems if len(s) >= prefix}
    return sum(1 for w in ws if stem(w) in stems or (len(stem(w)) >= prefix and stem(w)[:prefix] in pref)) / len(ws)


def _str_list(v, n, max_words, drop, evidence_words=None, cfg=None, head=False):
    """Plain phrases from a list the teacher wrote; {name, purpose} objects become "name: purpose". With the
    evidence's words, an item about the evidence itself, or one whose content words the evidence mostly lacks, is
    dropped and counted; with `head`, its first content word (what a noun phrase is about) must be grounded too."""
    g = (cfg or KCFG["cards"])["grounding"]
    out = []
    for x in v if isinstance(v, list) else []:
        if isinstance(x, dict) and isinstance(x.get("name"), str):
            x = x["name"] + (f": {x['purpose']}" if isinstance(x.get("purpose"), str) and x["purpose"].strip() else "")
        if not isinstance(x, str) or not x.strip():
            drop["not_text"] += 1
        elif words(x) > 2 * max_words:
            drop["too_long"] += 1
        elif evidence_words is not None and ABOUT_EVIDENCE.search(x):
            drop["about_evidence"] += 1
        elif evidence_words is not None and (grounding(x, evidence_words, g["prefix"]) < g["min_share"] or
                                             (head and grounding(content_words(x)[:1], evidence_words,
                                                                 g["prefix"]) < 1)):
            drop["not_grounded"] += 1
        else:
            out.append(x.strip())
    if len(out) > n:
        drop["over_limit"] += len(out) - n
    return out[:n]


def check_card(text, info, evidence=None, cfg=None):
    """(fields, why, dropped): the card's narrative fields from the teacher's reply, or None and the reason. With the
    evidence text, every function, extension point, strength and gap must be grounded in it (see grounding)."""
    cfg = cfg or KCFG["cards"]
    lim = cfg["limits"]
    ew = None if evidence is None else content_words(evidence)
    obj = parse_json(text)
    drop = Counter()
    if obj is None:
        return None, "no_json", drop
    one = obj.get("one_line")
    if not isinstance(one, str) or not one.strip():
        return None, "no_one_line", drop
    funcs = _str_list(obj.get("functions"), lim["functions"][1], lim["item_words"], drop, ew, cfg)
    if len(funcs) < lim["functions"][0]:
        return None, "too_few_functions", drop
    known = {e["name"].lower(): e["name"] for e in info.get("entities", [])}
    ents = []
    for e in obj.get("entities") if isinstance(obj.get("entities"), list) else []:
        name = e.get("name") if isinstance(e, dict) else None
        if not isinstance(name, str) or name.strip().lower() not in known:
            drop["entity_not_in_evidence"] += 1
            continue
        purpose = e.get("purpose") if isinstance(e.get("purpose"), str) else ""
        ents.append({"name": known[name.strip().lower()], "purpose": purpose.strip()})
    if len(ents) > lim["entities"]:
        drop["over_limit"] += len(ents) - lim["entities"]
    fields = {"one_line": " ".join(one.split()[:2 * lim["one_line_words"]]), "functions": funcs,
              "entities": ents[:lim["entities"]]}
    for key in ("extension_points", "strengths"):
        fields[key] = _str_list(obj.get(key), lim[key], lim["item_words"], drop, ew, cfg,
                                head=key in (cfg["grounding"].get("head_word") or []))
    gaps = quoted_gaps(obj.get("gaps"), evidence, drop, lim.get("gap_quote_words", [4, 25])) if evidence is not None else \
        [g.get("gap") if isinstance(g, dict) else g for g in (obj.get("gaps") or [])]
    fields["gaps"] = _str_list(gaps, lim["gaps"], lim["item_words"], drop, ew, cfg,
                               head="gaps" in (cfg["grounding"].get("head_word") or []))
    return fields, None, drop


def quoted_gaps(v, evidence, drop, quote_words=(4, 25)):
    """The gaps whose quote is in the evidence, copied exactly (case, spaces and markdown marks aside), 4 to 25 words
    long, and states a limitation (GAP_CUE); the others are dropped and counted."""
    ev, out = _norm_quote(evidence), []
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict) or not isinstance(x.get("gap"), str):
            drop["gap_no_quote"] += 1
            continue
        q = _norm_quote(x.get("quote") or "").strip(" .,;:\"'")
        if not quote_words[0] <= len(q.split()) <= quote_words[1]:
            drop["gap_quote_length"] += 1
        elif q not in ev:
            drop["gap_quote_not_in_evidence"] += 1
        elif CHANGE_NOTE_RX.search(q):
            drop["gap_quote_change_note"] += 1
        elif RULE_RX.search(q):
            drop["gap_quote_rule"] += 1
        elif not GAP_CUE.search(q):
            drop["gap_quote_no_limitation"] += 1
        else:
            out.append(x["gap"])
    return out


def make_card(skeleton, info, fields, meta):
    """The block card (Appendix B): the builder's skeleton, the registry's structural fields, the teacher's narrative
    fields, marked derived with the teacher, prompt and evidence fingerprints."""
    card = dict(skeleton or {})
    card.pop("pending", None)
    card.update({"id": info["id"], "name": info["name"], "split": info.get("split", card.get("split")),
                 "one_line_registry": info.get("one_line"), **fields,
                 "interfaces": sorted({f"{m} {p}" for m, p, *_ in info.get("interfaces", []) if is_route(p)}),
                 "tables": sorted({e["name"] for e in info.get("entities", [])}),
                 "depends_on": [d["block"] for d in sorted(info.get("depends_on", []), key=lambda d: -d.get("weight", 0))
                                if d.get("kind") == "import"][:KCFG["cards"]["evidence"]["depends_on"]],
                 "market_position": None, "price_position": None,
                 "market_pending": KCFG["cards"]["market_fields"],
                 "provenance": {"derived_by": f"P5 {KCFG['version']}", "derived": True, **meta,
                                "checked": "sample at G1a (design 6.7)"}})
    return card


# ------------------------------------------------------------------------------------------------ facts
def resource_of(path):
    segs = [s for s in path.split("/") if s and not s.startswith(":") and not s.startswith("{")]
    return "/".join(segs[:3])


def facts_of(info, card, seed, cfg=None):
    """Program-made facts of one trained block: one per function of its card, per route (capped, spread over
    resources) and per table (capped). Deterministic for a seed."""
    c = cfg or KCFG["facts"]
    out = [{"id": f"fn{i:02d}", "kind": "function", "text": f} for i, f in enumerate(card.get("functions") or [])]
    routes = {}
    for m, p, *rest in info.get("interfaces", []):
        if is_route(p):
            routes.setdefault((m, p), rest[0] if rest else "")
    groups = {}
    for (m, p), f in sorted(routes.items(), key=lambda x: (x[0][1], x[0][0])):
        groups.setdefault(resource_of(p), []).append((m, p, f))
    rng = random.Random(f"{seed}|{info['id']}|interface")
    keys = sorted(groups)
    rng.shuffle(keys)
    for k in keys:
        rng.shuffle(groups[k])
    picked = []
    while len(picked) < c["interface"] and any(groups[k] for k in keys):
        for k in keys:
            if groups[k] and len(picked) < c["interface"]:
                picked.append(groups[k].pop())
    for m, p, f in sorted(picked, key=lambda x: (x[1], x[0])):
        out.append({"id": "if" + sha8(f"{m} {p}"), "kind": "interface", "method": m, "path": p,
                    "file": str(f).split(":", 1)[-1]})
    purposes = {e["name"]: e.get("purpose", "") for e in card.get("entities") or []}
    ents = sorted({e["name"]: e for e in info.get("entities", [])}.values(), key=lambda e: e["name"])
    rng = random.Random(f"{seed}|{info['id']}|entity")
    for e in sorted(rng.sample(ents, min(c["entity"], len(ents))), key=lambda e: e["name"]):
        out.append({"id": "en" + sha8(e["name"]), "kind": "entity", "name": e["name"],
                    "columns": (e.get("columns") or [])[:12], "purpose": purposes.get(e["name"], "")})
    return out


def fact_text(fact, name):
    if fact["kind"] == "function":
        return f"The block {name} does this: {fact['text'].rstrip('.')}."
    if fact["kind"] == "interface":
        return f"The block {name} has the interface {fact['method']} {fact['path']} (defined in {fact['file']})."
    s = f"The block {name} keeps records in the database table {fact['name']}"
    if fact.get("columns"):
        s += f" (columns: {', '.join(fact['columns'])})"
    if fact.get("purpose"):
        s += f"; its card describes the table as: {fact['purpose'].rstrip('.')}"
    return s + "."


def f2_prompt(fact, info, n):
    exact = ""
    if fact["kind"] == "interface":
        exact = f", including the method {fact['method']} and the path {fact['path']} exactly as written"
    elif fact["kind"] == "entity":
        exact = f", including the table name {fact['name']} exactly as written"
    return F2_TEMPLATE.format(name=info["name"], one_line=info.get("one_line") or "", fact=fact_text(fact, info["name"]),
                              n=n, exact=exact)


def _norm(q):
    return re.sub(r"[^a-z0-9 ]", "", q.lower()).strip()


def names_block(answer, info):
    """The answer names the block by its name or id as words of its own, not inside a path (a block's id is often a
    segment of its routes)."""
    a = re.sub(r"/\S*", " ", answer)
    return any(re.search(rf"(?<![\w-]){re.escape(n)}(?![\w-])", a, re.IGNORECASE) for n in (info["name"], info["id"]))


def check_pairs(text, fact, info, cfg=None):
    """(pairs, why, dropped): the pairs of one F2 reply that pass the checks, or None and the reason."""
    c = cfg or KCFG["f2"]
    obj = parse_json(text)
    drop = Counter()
    if obj is None:
        return None, "no_json", drop
    pairs = obj.get("pairs") if isinstance(obj.get("pairs"), list) else []
    kept, seen = [], set()
    for p in pairs:
        q = p.get("question") if isinstance(p, dict) else None
        a = p.get("answer") if isinstance(p, dict) else None
        if not isinstance(q, str) or not isinstance(a, str):
            drop["not_text"] += 1
        elif not 4 <= words(q) <= 60 or not 3 <= words(a) <= 90:
            drop["length"] += 1
        elif not names_block(a, info):
            drop["block_not_named"] += 1
        elif fact["kind"] == "interface" and (fact["path"] not in a or not re.search(rf"\b{fact['method']}\b", a)):
            drop["interface_not_exact"] += 1
        elif fact["kind"] == "entity" and fact["name"] not in a:
            drop["table_not_exact"] += 1
        elif ECHO.search(q) or ECHO.search(a):
            drop["echoes_prompt"] += 1
        elif _norm(q) in seen:
            drop["duplicate_question"] += 1
        else:
            seen.add(_norm(q))
            kept.append({"question": q.strip(), "answer": a.strip()})
    kept = kept[:c["pairs_per_fact"]]
    if len(kept) < c["min_pairs"]:
        return None, "too_few_pairs", drop
    return kept, None, drop


# ------------------------------------------------------------------------------------------------ F10
def code_suffixes(code_texts, suffixes):
    """The suffixes that appear as '/<suffix>' anywhere in a block's code pieces."""
    return {s for s in suffixes if any(f"/{s}" in t for t in code_texts)}


def invented_items(info, all_paths, in_code, seed, cfg=None):
    """F10 'invented interface' items of one block: a real route plus a suffix, a path that is no route of any block
    (`all_paths`, held-out blocks included) and whose suffix is not in the block's code (`in_code`); each with the
    block's nearest real routes. Deterministic for a seed."""
    c = cfg or KCFG["f10"]
    routes = sorted({(m, p) for m, p, *_ in info.get("interfaces", []) if is_route(p)}, key=lambda x: (x[1], x[0]))
    if len(routes) < 2:
        return []
    allp = set(all_paths)
    cands = []
    for m, p in routes:
        for s in c["invented_suffixes"]:
            if s in in_code:
                continue
            path = p.rstrip("/") + "/" + s
            if path in allp or any(x.startswith(path + "/") for x in allp):
                continue
            cands.append(("GET" if s in GET_SUFFIXES else "POST", path, p))
    rng = random.Random(f"{seed}|{info['id']}|invented")
    rng.shuffle(cands)
    out, bases = [], set()
    for meth, path, base in cands:
        if resource_of(base) in bases:
            continue
        bases.add(resource_of(base))

        def common(x):
            n = 0
            for a, b in zip(x, path):
                if a != b:
                    break
                n += 1
            return n
        near = sorted(routes, key=lambda r: (r[1] != base, -common(r[1]), r[1], r[0]))[:5]   # the base route first
        out.append({"id": "inv" + sha8(f"{meth} {path}"), "kind": "invented_interface", "method": meth, "path": path,
                    "base": base, "nearest": [f"{m} {p}" for m, p in near]})
        if len(out) >= c["invented_interface"]:
            break
    return out


def clarify_items(info, card, seed, cfg=None):
    c = cfg or KCFG["f10"]
    funcs = list(card.get("functions") or [])
    if not funcs:
        return []
    rng = random.Random(f"{seed}|{info['id']}|clarify")
    out = []
    for i in range(c["clarify"]):
        pick = rng.sample(funcs, min(3, len(funcs)))
        out.append({"id": f"cl{i:02d}", "kind": "clarify", "functions": pick})
    return out


def f10_prompt(item, info):
    if item["kind"] == "invented_interface":
        return F10_INVENTED_TEMPLATE.format(name=info["name"], one_line=info.get("one_line") or "",
                                            method=item["method"], path=item["path"],
                                            nearest="\n".join(f"- {r}" for r in item["nearest"]))
    return F10_CLARIFY_TEMPLATE.format(name=info["name"], one_line=info.get("one_line") or "",
                                       functions="; ".join(f.rstrip(".") for f in item["functions"]))


def check_f10(text, item, info):
    """(pair, why): one F10 question and answer that pass the checks, or None and the reason."""
    obj = parse_json(text)
    if obj is None:
        return None, "no_json"
    q, a = obj.get("question"), obj.get("answer")
    if not isinstance(q, str) or not isinstance(a, str):
        return None, "not_text"
    if not 4 <= words(q) <= 60:
        return None, "length"
    if ECHO.search(q) or ECHO.search(a):
        return None, "echoes_prompt"
    if item["kind"] == "invented_interface":
        if not 5 <= words(a) <= 100:
            return None, "length"
        if not names_block(a, info):
            return None, "block_not_named"
        if not NEGATION.search(a):
            return None, "no_denial"
        if not any(r.split(" ", 1)[1] in a for r in item["nearest"]):
            return None, "no_real_interface"
        if item["path"].rsplit("/", 1)[-1] not in q:
            return None, "question_misses_invented"
    else:
        if not 5 <= words(a) <= 80:
            return None, "length"
        if "?" not in a:
            return None, "no_question"
        if VERSION_Q.search(a):                     # fourth review, 25 Nov: 2 of 12 asked for the product version
            return None, "asks_version"
    return {"question": q.strip(), "answer": a.strip()}, None


def spread(items, limit, kind=lambda x: x["kind"]):
    """At most `limit` items, taking the kinds in turn (for test runs that should see every kind); all if no limit."""
    if not limit:
        return list(items)
    groups = {}
    for x in items:
        groups.setdefault(kind(x), []).append(x)
    out = []
    while len(out) < limit and any(groups.values()):
        for k in list(groups):
            if groups[k] and len(out) < limit:
                out.append(groups[k].pop(0))
    return out


# ------------------------------------------------------------------------------------------------ rows
def chat_row(block, fmt, item_id, k, pair, kind, source):
    """One training row in the form harness/formats.py trains (chat: loss on the answer only)."""
    text = pair["question"] + "\n\n" + pair["answer"]
    return {"id": f"p5:{block}:{fmt}:{item_id}:{k}", "block": block, "family": "P5", "format": fmt, "kind": kind,
            "messages": [{"role": "user", "content": pair["question"]},
                         {"role": "assistant", "content": pair["answer"]}],
            "header": "", "text": text, "tokens": tok_est(text), "derived": True, "split": "train",
            "sha256": hashlib.sha256(text.encode()).hexdigest(), "source": source}


# ------------------------------------------------------------------------------------------------ the loop
def outcomes(raw_path):
    """{key: (accepted result or None, attempts made)} from a stage's raw log."""
    out = {}
    for r in jl_read(raw_path):
        res, n = out.get(r["key"], (None, 0))
        out[r["key"]] = (r["result"] if r.get("ok") else res, max(n, r["attempt"]))
    return out


def run_items(items, build, check, gen, raw_path, *, system, max_tokens, attempts=None, greedy_first=False,
              chunk=None, guard=None, log=None, seed=0, stage=""):
    """Every item ({key, ...}) not yet accepted and not out of attempts goes to the teacher: `build(item)` is the user
    prompt, `check(item, text)` returns (result or None, why). Attempt 1 is greedy if greedy_first; the others are
    sampled. Every attempt is appended to raw_path (the teacher's text, the check's outcome). Resumable. Returns
    {"prompts", "gen_tokens", "wall_s"} for this call."""
    from .generate import Prompt
    attempts = attempts or KCFG["teacher"]["attempts"]
    chunk = chunk or KCFG["teacher"]["chunk"]
    raw_path = Path(raw_path)
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    stats = Counter()
    t0 = time.time()
    while True:
        done = outcomes(raw_path)
        todo = [it for it in items if done.get(it["key"], (None, 0))[0] is None and done.get(it["key"], (None, 0))[1] < attempts]
        if not todo:
            break
        for b in range(0, len(todo), chunk):
            if guard:
                guard.safe_point()
            part = todo[b:b + chunk]
            att = {it["key"]: done.get(it["key"], (None, 0))[1] + 1 for it in part}
            prompts = [Prompt(key=it["key"], messages=[{"role": "user", "content": build(it)}], system=system,
                              greedy=greedy_first and att[it["key"]] == 1, max_tokens=max_tokens) for it in part]
            s = int(hashlib.sha256(f"{seed}|{stage}|{part[0]['key']}|{att[part[0]['key']]}".encode()).hexdigest()[:8], 16)
            rows = list(gen(prompts, s))
            if len(rows) != len(part):
                raise RuntimeError(f"{stage}: the teacher returned {len(rows)} replies for {len(part)} prompts")
            for it, r in zip(part, rows):
                res, why = check(it, r.get("text") or "")
                jl_append(raw_path, {"key": it["key"], "attempt": att[it["key"]], "time": now(), "ok": res is not None,
                                     "why": why, "result": res, "text": r.get("text") or "",
                                     "n_tokens": r.get("n_tokens"), "finish": r.get("finish")})
                stats["prompts"] += 1
                stats["gen_tokens"] += r.get("n_tokens") or 0
            if log:
                log(f"{stage}: {min(b + chunk, len(todo))}/{len(todo)} (attempt pass)")
    return {"prompts": stats["prompts"], "gen_tokens": stats["gen_tokens"], "wall_s": round(time.time() - t0, 1)}


def stage_counts(items, raw_path):
    """Counts only: items, accepted at the first attempt, accepted later, failed, and the failure reasons."""
    rows = jl_read(raw_path)
    keys = {it["key"] for it in items}
    rows = [r for r in rows if r["key"] in keys]
    first = {r["key"] for r in rows if r.get("ok") and r["attempt"] == 1}
    ok = {r["key"] for r in rows if r.get("ok")}
    return {"items": len(items), "accepted": len(ok), "accepted_first_attempt": len(first),
            "failed": len(keys - ok), "attempts": len(rows),
            "why_failed_attempts": dict(Counter(r["why"] for r in rows if not r.get("ok")).most_common()),
            "gen_tokens": sum(r.get("n_tokens") or 0 for r in rows),
            "finish_length": sum(1 for r in rows if r.get("finish") == "length")}
