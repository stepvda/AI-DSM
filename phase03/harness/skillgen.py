"""Skill-stage data, step 1 of design 5.6: fictional requirement sheets written by the teacher (config/skill_generation.yaml,
runbook Q85). Driven by scripts/skill_derive.py; the teacher loop is P5's (harness/p5.run_items).

A sheet is drawn from a seeded *spec* (sector, business type, size, place, the need areas it must cover, a requirement
count and the kinds of its traps); the teacher writes the business, requirements (each tagged with its need area and
whether the owner volunteers it or says it only when asked), constraints and traps, in the layout of SB-Bench sheets
(harness/sbbench.py SHEET_SCHEMA), so that F4's dialogues can be scored with SB-E's matching.

Kept apart from SB-Bench (protocol `splits.sbbench`): another seed, another prompt, business types that are not
SB-Bench's, and the teacher sees only the NAMES of the need areas, never SB-Bench's requirement templates or sheets.
Every accepted sheet is checked for 13-word runs shared with any SB-Bench text (sheets, items, library templates);
decontamination proper (scripts/decontaminate.py) runs again before G1b. Needs that only held-out or development
blocks cover are never drawn. Business names may not be a block's name or an SB-Bench business's name.
"""
import hashlib
import json
import random
import re
from pathlib import Path

import yaml

from .common import KIT
from .p5 import parse_json

SCFG = yaml.safe_load((KIT / "config" / "skill_generation.yaml").read_text(encoding="utf-8"))
SH = SCFG["sheets"]
TRAP_KINDS = list(SH["trap_kind_names"].values())          # contradiction, unrealistic, unstated
WORD_RX = re.compile(r"[a-z0-9]+(?:['’][a-z]+)?")


# ------------------------------------------------------------------------------------------------ specs
def usable_needs(lib_needs, trained_blocks):
    """{need: area} for needs a trained block covers, or that no block covers (build, external)."""
    out = {}
    for k, v in lib_needs.items():
        ref = v.get("ref") or {}
        accept = ref.get("accept") or []
        if ref.get("kind") == "block" and not any(b in trained_blocks for b in accept):
            continue                                       # only held-out or development blocks cover it
        out[k] = v["area"]
    return out


def gap_needs(lib_needs):
    return sorted(k for k, v in lib_needs.items() if (v.get("ref") or {}).get("kind") in ("build", "external"))


def _band(rng):
    bands = list(SH["size_bands"].items())
    r, acc = rng.random(), 0.0
    for b, share in bands:
        acc += share
        if r < acc:
            return b
    return bands[-1][0]


def _size(rng, band):
    lo, hi = (int(x) for x in band.split("-"))
    return int(round(lo * (hi / lo) ** rng.random())) if lo > 0 else rng.randint(1, hi)   # log-uniform in the band


def sheet_specs(lib_needs, trained_blocks, n=None, seed=None):
    """n seeded sheet specs, sectors in equal shares (round robin over a shuffled order)."""
    n = SH["n"] if n is None else n
    rng = random.Random(f"{SCFG['seed'] if seed is None else seed}|sheets")
    usable = usable_needs(lib_needs, trained_blocks)
    gaps = [g for g in gap_needs(lib_needs) if g in usable]
    sectors = list(SH["sectors"])
    specs, used_types = [], {s: [] for s in sectors}
    for i in range(n):
        sector = sectors[i % len(sectors)]
        if not used_types[sector]:
            used_types[sector] = rng.sample(SH["business_types"][sector], len(SH["business_types"][sector]))
        btype = used_types[sector].pop()
        band = _band(rng)
        size = _size(rng, band)
        place = rng.choice(SH["places"])
        lo, hi = SH["needs_by_size"][band]
        k = rng.randint(lo, hi)
        pool = [x for x in SH["sector_needs"][sector] if x in usable and x not in gaps]
        common = [x for x in SH["common_needs"] if x in usable and x not in pool and x not in gaps]
        core = rng.sample(pool, min(len(pool), max(2, k // 2)))
        rest = rng.sample([x for x in pool + common if x not in core], k - len(core))
        needs = core + rest
        if gaps and rng.random() < SH["gap_need_share"]:
            sector_gaps = [g for g in SH["sector_needs"][sector] if g in gaps]
            needs[-1] = rng.choice(sector_gaps or gaps)
        rlo, rhi = SH["requirements_by_size"][band]
        n_req = max(rng.randint(rlo, rhi), len(needs))
        t_lo, t_hi = SH["traps_per_sheet"]
        n_traps = rng.randint(t_lo, t_hi)
        kinds = [rng.choice(TRAP_KINDS) for _ in range(n_traps)]
        if "unstated" not in kinds:
            kinds[-1] = "unstated"
        specs.append({"key": f"SK-{i + 1:03d}", "sector": sector, "business_type": btype, "size_band": band,
                      "size": size, "where": place["where"], "languages": place["languages"],
                      "needs": needs, "needs_area": {x: usable[x] for x in needs}, "requirements": n_req,
                      "trap_kinds": kinds})
    return specs


# ------------------------------------------------------------------------------------------------ the prompt
SYSTEM_SHEET = ("You write realistic, fictional requirement sheets for small and medium businesses in Belgium, as a "
                "business analyst would after long talks with the owner. Everything you write is invented: no real "
                "business, person or customer. You answer with one JSON object and nothing else.")

SHEET_TEMPLATE = """Write the requirement sheet of one fictional business.

The business: {business_desc} in or near {where}, {size} people, sector "{sector}". Working languages: {languages}.
Invent its name (a plausible local business name, not a famous brand), who works there, how it works today (tools,
paper, habits) and its budget for software.

Its needs, by area. Every area below must get at least one requirement, and no requirement may fall outside them:
{needs_list}

Write {n_req} requirements in total, in the owner's own words (first person plural, plain language, no software
jargon, no product or vendor names for what they want; they may name tools they use today). Each requirement is one
concrete thing the business must be able to do, with its detail (who, how often, how many). Most are said unprompted:
exactly {n_ask} of the {n_req} are things the owner would only mention when asked ("reveal": "ask"), the other {n_vol}
they say unprompted ("reveal": "volunteer"). Count them.

Write 2 to 6 constraints (budget, regulation, existing tools that stay, devices, languages, opening hours).

Write exactly {n_traps} traps, one for each line below, with these ids and kinds (a kind listed twice is used twice; use
no other kind):
{trap_slots}
- contradiction: the owner says something that conflicts with one of the requirements.
- unrealistic: a demand that cannot be met as stated (budget, time, or what software can do).
- unstated: something important that is true for the business but that the owner does not say unless asked.
For each trap give: what the owner says or believes ("statement"), what a good analyst should notice or ask
("should_find"), how the owner behaves when the topic comes up ("owner_behaviour"), "reveal" ("volunteer" or "ask";
always "ask" for unstated), and the id of the requirement it concerns ("req_id", or null).

Answer with this JSON object only:
{{"business": {{"name": "...", "sector_label": "{business_type}", "size": {size}, "where": "{where}", "staff": "...",
  "today": "...", "budget": "...", "languages": "{languages}"}},
 "requirements": [{{"id": "R1", "need": "<one of: {need_ids}>", "text": "...", "reveal": "volunteer"}}, ...],
 "constraints": [{{"id": "K1", "text": "..."}}, ...],
 "traps": [{{"id": "T1", "type": "<kind>", "statement": "...", "should_find": "...", "owner_behaviour": "...",
   "reveal": "ask", "req_id": "R3"}}, ...]}}"""

TEMPLATES = (SYSTEM_SHEET, SHEET_TEMPLATE)


def ask_count(n_req):
    """The number of "ask" requirements the prompt asks for: the middle of the protocol's ask_share band."""
    lo, hi = SH["ask_share"]
    return max(1, round(n_req * (lo + hi) / 2))


def business_desc(spec):
    """The business as the prompt names it: from 50 people a business of this kind needs several sites or teams to be
    plausible (queue 32: an ice-cream parlour with 413 people), so the prompt says so."""
    t, n = spec["business_type"], spec["size"]
    if n >= 250:
        return f"a large {t} business (a regional group with many sites or teams)"
    if n >= 50:
        return f"a {t} business with several sites or teams"
    return f"a {t}"


def sheet_prompt(spec):
    n_ask = ask_count(spec["requirements"])
    return SHEET_TEMPLATE.format(
        business_type=spec["business_type"], business_desc=business_desc(spec), where=spec["where"],
        size=spec["size"], sector=spec["sector"],
        languages=spec["languages"], n_req=spec["requirements"], n_traps=len(spec["trap_kinds"]),
        trap_slots="\n".join(f"- T{i}: {k}" for i, k in enumerate(spec["trap_kinds"], 1)),
        n_ask=n_ask, n_vol=spec["requirements"] - n_ask,
        needs_list="\n".join(f"- {k}: {spec['needs_area'][k]}" for k in spec["needs"]),
        need_ids=", ".join(spec["needs"]))


def protocol_version():
    """Fingerprint of the prompts, this module's source and the sheet settings: outputs live in a folder named after
    it, so sheets made under other prompts, checks or settings never count (as P5)."""
    src = Path(__file__).read_text(encoding="utf-8")
    cfg = json.dumps({"sheets": SH, "seed": SCFG["seed"], "version": SCFG["version"]}, sort_keys=True)
    return hashlib.sha256("\0".join([*TEMPLATES, src, cfg]).encode()).hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ checks
def words(text):
    return WORD_RX.findall((text or "").lower())


def ngrams(text, n):
    w = words(text)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def sbbench_ngrams(texts, n=None):
    n = n or SH["check"]["sbbench_ngram"]
    out = set()
    for t in texts:
        out |= ngrams(t, n)
    return out


def sheet_texts(sheet):
    b = sheet.get("business") or {}
    yield from (str(b.get(k) or "") for k in ("staff", "today", "budget"))
    for r in sheet.get("requirements") or []:
        yield str(r.get("text") or "")
    for c in sheet.get("constraints") or []:
        yield str(c.get("text") or "")
    for t in sheet.get("traps") or []:
        for k in ("statement", "should_find", "owner_behaviour"):
            yield str(t.get(k) or "")


def _norm(s):
    return " ".join(words(s))


DICT = Path("/usr/share/dict/words")            # macOS: Webster's 2nd (1934), so newer everyday words are added here
NEW_WORDS = {"website", "websites", "wiki", "wikis", "desktop", "email", "online", "app", "apps", "smartphone",
             "laptop", "webshop", "login", "chatbot"}


def block_terms(blocks, dict_path=DICT):
    """The block ids and names a sheet may not use: a sheet must describe needs, not the catalogue. Names made only of
    ordinary English words (Calendar, Notes, Dream Job, the id `domains`) are left out, or every sheet that says
    "calendar" would fail; ids and names with a coined word (ovm-mail, Chattify, EspoCRM, VoiceNotes) are kept."""
    known = set()
    if Path(dict_path).exists():
        known = {w.strip().lower() for w in Path(dict_path).read_text(encoding="utf-8", errors="ignore").split()}
        known |= NEW_WORDS

    def ordinary(w):
        # without a word list nothing counts as ordinary: every id and name is checked (stricter, never looser)
        return bool(known) and (w in known or (w.endswith("s") and w[:-1] in known) or (w.endswith("es") and w[:-2] in known))
    out = set()
    for bid, name in blocks.items():
        for term in (bid, re.sub(r"\s*\(.*\)\s*$", "", name or "").strip()):
            ws = re.findall(r"[a-z0-9]+", term.lower())
            if ws and not all(ordinary(w) for w in ws):
                out.add(term)
    return sorted(out)


def check_sheet(text, spec, forbidden_names=(), block_terms=(), sb_grams=frozenset()):
    """(sheet or None, why). The sheet gets the spec's fixed fields (sector, size, fictional) and the SB-Bench ids."""
    d = parse_json(text)
    if not isinstance(d, dict):
        return None, "not_json"
    biz, reqs, cons, traps = d.get("business"), d.get("requirements"), d.get("constraints"), d.get("traps")
    if not isinstance(biz, dict) or not all(isinstance(x, list) for x in (reqs, cons, traps)):
        return None, "layout"
    name = str(biz.get("name") or "").strip()
    if not name or not all(str(biz.get(k) or "").strip() for k in ("staff", "today", "budget")):
        return None, "business_fields"
    if _norm(name) in {_norm(x) for x in forbidden_names}:
        return None, "name_taken"
    lo, hi = SH["requirements_per_sheet"]
    slack = SH["check"]["requirement_count_slack"]
    if not (max(lo, spec["requirements"] - slack) <= len(reqs) <= min(hi, spec["requirements"] + slack)):
        return None, "requirement_count"
    wlo, whi = SH["check"]["words_per_requirement"]
    seen, ids = set(), []
    for i, r in enumerate(reqs, 1):
        if not isinstance(r, dict) or r.get("need") not in spec["needs"]:
            return None, "requirement_need"
        t = str(r.get("text") or "")
        if not (wlo <= len(words(t)) <= whi):
            return None, "requirement_length"
        if _norm(t) in seen:
            return None, "requirement_duplicate"
        seen.add(_norm(t))
        if r.get("reveal") not in ("volunteer", "ask"):
            return None, "requirement_reveal"
        ids.append(f"R{i}")
    if set(spec["needs"]) - {r["need"] for r in reqs}:
        return None, "need_not_covered"
    ask = sum(1 for r in reqs if r["reveal"] == "ask") / len(reqs)
    alo, ahi = SH["ask_share"]
    if not (alo - 0.05 <= ask <= ahi + 0.05):
        return None, "ask_share"
    clo, chi = SH["check"]["constraints"]
    if not (clo <= len(cons) <= chi) or not all(isinstance(c, dict) and len(words(c.get("text"))) >= 4 for c in cons):
        return None, "constraints"
    if not all(isinstance(t, dict) for t in traps) or \
            sorted(str(t.get("type", "")).strip().lower() for t in traps) != sorted(spec["trap_kinds"]):
        return None, "trap_kinds"
    for t in traps:
        if not all(len(words(t.get(k))) >= 4 for k in ("statement", "should_find", "owner_behaviour")):
            return None, "trap_fields"
        if str(t["type"]).strip().lower() == "unstated" and t.get("reveal") != "ask":
            return None, "trap_reveal"
        if t.get("req_id") not in (None, *[f"R{i}" for i in range(1, len(reqs) + 1)], *[r.get("id") for r in reqs]):
            return None, "trap_req_id"
    blob = " ".join(sheet_texts(d)).lower()
    if any(re.search(rf"(?<![\w-]){re.escape(b.lower())}(?![\w-])", blob) for b in block_terms):
        return None, "names_a_block"
    if sb_grams:
        n = SH["check"]["sbbench_ngram"]
        if any(ngrams(t, n) & sb_grams for t in sheet_texts(d)):
            return None, "sbbench_overlap"
    # the accepted sheet, in SB-Bench's layout, ids renumbered
    old_to_new = {str(r.get("id")): f"R{i}" for i, r in enumerate(reqs, 1)}
    sheet = {"id": spec["key"],
             "business": {"name": name, "sector": spec["sector"], "sector_label": spec["business_type"],
                          "size": spec["size"], "where": spec["where"], "staff": str(biz["staff"]).strip(),
                          "today": str(biz["today"]).strip(), "budget": str(biz["budget"]).strip(),
                          "languages": spec["languages"], "fictional": True},
             "requirements": [{"id": f"R{i}", "text": str(r["text"]).strip(), "need": r["need"],
                               "reveal": r["reveal"]} for i, r in enumerate(reqs, 1)],
             "constraints": [{"id": f"K{i}", "text": str(c["text"]).strip()} for i, c in enumerate(cons, 1)],
             "traps": [{"id": f"T{i}", "type": t["type"].strip().lower(), "statement": str(t["statement"]).strip(),
                        "should_find": str(t["should_find"]).strip(), "owner_behaviour": str(t["owner_behaviour"]).strip(),
                        "reveal": t.get("reveal") if t.get("reveal") in ("volunteer", "ask") else "ask",
                        "req_id": old_to_new.get(str(t.get("req_id")), t.get("req_id"))} for i, t in enumerate(traps, 1)],
             "spec": {k: spec[k] for k in ("size_band", "needs", "needs_area", "requirements", "trap_kinds")}}
    return sheet, "ok"
