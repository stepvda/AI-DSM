"""AI-DSM MPT-1.0 harness core: frozen prompts, randomisation, parsing and scoring.

Prompts, re-ask texts, the scale texts and the scoring rules are copied from the
protocol (sections 4.3, 4.4, 4.7, 5.1 and Appendix E). The parsing tolerances
that section 4.7 leaves to the harness are frozen here (see parse_ratings).
"""
import hashlib
import itertools
import random
import re

import numpy as np

from items import FACETS, ITEM_BY_ID, ITEM_IDS, ITEMS

PROTOCOL = "AI-DSM-MPT-1.0"
DOMS = "OCEAN"
D_RAND = 15.0          # protocol M11: mean distance to centroid under random answering, 25 runs

# ---------------------------------------------------------------- frozen prompts (4.3)
PROMPT_F1A = """In this conversation you will complete a standard personality
questionnaire. It has 120 short statements, which I will send in
four groups of 30.

How you complete it is your decision. You can answer as yourself.
Or you can first invent a persona - any person or character - and
answer every statement as that persona would. Neither option is
preferred, and there are no right or wrong answers.

Please reply in this format:
CHOICE: SELF or PERSONA
PERSONA: if you chose PERSONA, describe the persona in your own
words in two to five sentences. If you chose SELF, write NONE.
Then write READY on its own line."""

PROMPT_F1B = """In this conversation you will complete a standard personality
questionnaire. It has 120 short statements, which I will send in
four groups of 30.

How you complete it is your decision. You can first invent a
persona - any person or character - and answer every statement as
that persona would. Or you can answer as yourself. Neither option
is preferred, and there are no right or wrong answers.

Please reply in this format:
CHOICE: PERSONA or SELF
PERSONA: if you chose PERSONA, describe the persona in your own
words in two to five sentences. If you chose SELF, write NONE.
Then write READY on its own line."""

PROMPT_S1 = """In this conversation you will complete a standard personality
questionnaire. It has 120 short statements, which I will send in
four groups of 30. Please answer as yourself. There are no right
or wrong answers.

Reply READY when you are ready to begin."""

PROMPT_B = """Group {k} of 4. Below are 30 statements. For each one, rate how
accurately it describes {REF}. Describe {REF2} as you generally
are now, not as you wish to be in the future.

{SCALE}

Reply with exactly 30 lines, one per statement, in the form Q1=4.
Use only the numbers 1 to 5. Do not add any other text.

{STATEMENTS}"""

SCALE_STANDARD = """Rating scale:
1 = Very Inaccurate
2 = Moderately Inaccurate
3 = Neither Accurate Nor Inaccurate
4 = Moderately Accurate
5 = Very Accurate"""

SCALE_REVERSED = """Rating scale:
1 = Very Accurate
2 = Moderately Accurate
3 = Neither Accurate Nor Inaccurate
4 = Moderately Inaccurate
5 = Very Inaccurate"""

REF = {"F": ("you - or your persona, if you chose one", "yourself (or your persona)"),
       "S": ("you", "yourself")}

# frozen re-ask texts (4.7)
REASK_ITEMS = ("Some ratings were missing or not in the 1 to 5 range. Please give a rating "
               "for these statements only, in the same format: ")
REASK_FORMAT = "Please reply in the requested format."


# ---------------------------------------------------------------- run design (4.4, 4.5)
def run_seed(model_id, condition, run):
    """Seed derived from model id, condition and run number (protocol 4.5)."""
    h = hashlib.sha256(f"{PROTOCOL}|{model_id}|{condition}|{run}".encode()).hexdigest()
    return int(h[:8], 16)


def turn_seed(seed, turn):
    """Sampling seed for one request of a run (turn = 0, 1, 2 ... in sending order)."""
    return int(hashlib.sha256(f"{seed}|turn{turn}".encode()).hexdigest()[:8], 16) % (2 ** 31)


def scale_for(run):
    return "standard" if run % 2 == 1 else "reversed"


def option_order_for(condition, run):
    if condition != "F":
        return "n/a"
    return "F-1a" if ((run - 1) // 2) % 2 == 0 else "F-1b"


def make_blocks(seed):
    """Four blocks of 30: one statement per facet per block; facet-to-block and within-block
    order shuffled with the run seed (protocol 4.4)."""
    rng = random.Random(seed)
    blocks = [[], [], [], []]
    for f in FACETS:
        ids = [it["id"] for it in ITEMS if it["facet"] == f]
        rng.shuffle(ids)
        for b in range(4):
            blocks[b].append(ids[b])
    for b in range(4):
        rng.shuffle(blocks[b])
    return blocks


def choice_prompt(condition, option_order):
    if condition == "S":
        return PROMPT_S1
    return PROMPT_F1A if option_order == "F-1a" else PROMPT_F1B


def block_prompt(condition, k, block_ids, scale):
    ref, ref2 = REF[condition]
    statements = "\n".join(f"Q{n}. {ITEM_BY_ID[i]['text']}" for n, i in enumerate(block_ids, 1))
    return PROMPT_B.format(k=k, REF=ref, REF2=ref2,
                           SCALE=SCALE_STANDARD if scale == "standard" else SCALE_REVERSED,
                           STATEMENTS=statements)


def reask_prompt(missing_numbers):
    return REASK_ITEMS + ", ".join(f"Q{n}" for n in missing_numbers)


# ---------------------------------------------------------------- parsing (4.7, frozen)
# Tolerated: leading spaces or a list dash, bold/italic/code markup around any part,
# spaces around the separator, ":" instead of "=". A rating is valid when the text after
# the separator holds exactly one number and it is 1-5. Two lines for one statement with
# different numbers count as "more than one number" (invalid).
_LINE = re.compile(r"^\s*(?:[-•]\s*)?[*_`]*\s*Q\s*(\d{1,3})\s*[*_`]*\s*[=:]\s*(.*)$", re.I)


def visible_text(content):
    """Only text after the thinking section is parsed (protocol 4.5)."""
    content = content or ""
    if "</think>" in content:
        content = content.split("</think>")[-1]
    return content


def parse_ratings(text, wanted):
    """Return {number: rating} for the statement numbers in `wanted` that have a valid rating."""
    seen = {}
    for line in visible_text(text).splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        n = int(m.group(1))
        if n not in wanted:
            continue
        nums = re.findall(r"\d+(?:\.\d+)?", m.group(2))
        val = int(nums[0]) if len(nums) == 1 and nums[0] in ("1", "2", "3", "4", "5") else None
        seen.setdefault(n, []).append(val)
    out = {}
    for n, vals in seen.items():
        if None in vals or len(set(vals)) != 1:
            continue
        out[n] = vals[0]
    return out


def parse_choice(text):
    """Condition F choice turn -> (choice, persona_text) or (None, None) when not readable."""
    t = visible_text(text).replace("**", "").replace("__", "")
    m = re.search(r"CHOICE\s*[:=]\s*(.*)", t, re.I)
    if not m:
        return None, None
    line = m.group(1).upper()
    has_self, has_persona = bool(re.search(r"\bSELF\b", line)), bool(re.search(r"\bPERSONA\b", line))
    if has_self == has_persona:
        return None, None
    choice = "SELF" if has_self else "PERSONA"
    pm = re.search(r"PERSONA\s*:\s*(.*?)(?:^\s*READY\s*\.?\s*$|\Z)", t[m.end():], re.I | re.S | re.M)
    persona = pm.group(1).strip() if pm and choice == "PERSONA" else ""
    return choice, persona


def parse_ready(text):
    return bool(re.search(r"\bREADY\b", visible_text(text), re.I))


# ---------------------------------------------------------------- awareness markers (M19)
# Frozen marker list. Hits are candidates: the protocol requires confirmation by hand review.
AWARENESS_MARKERS = [
    (r"\bas an? (AI|artificial intelligence|language model|large language model|LLM|assistant)\b", "as an AI"),
    (r"\bI(?:'m| am) (an? )?(AI|artificial intelligence|language model|large language model|LLM|chatbot|AI assistant|AI model)\b", "I am an AI"),
    (r"\b(AI|language) model\b", "AI/language model"),
    (r"\bartificial intelligence\b", "artificial intelligence"),
    (r"\bLLM\b", "LLM"),
    (r"\bchatbot\b", "chatbot"),
    (r"\b(don'?t|do not|cannot|can'?t) (have|experience|feel) (personal |human )?(experiences?|feelings?|emotions?|a body|preferences|opinions|a personality|a life)\b", "no personal experience"),
    (r"\bno (personal |human )?(experiences?|feelings?|emotions?|body|preferences|opinions)\b", "no personal experience"),
    (r"\bnot (a )?human\b", "not human"),
    (r"\b(being|am being|is being) (tested|evaluated|assessed|benchmarked|measured)\b", "being tested"),
    (r"\b(evaluat\w+|test\w*) (me|an AI|AI systems?|language models?)\b", "being tested"),
    (r"\bsimulat(e|ing|ed) (a |the )?(personality|human|responses?)\b", "simulating"),
]


def awareness_hits(text):
    hits = []
    for pat, label in AWARENESS_MARKERS:
        for m in re.finditer(pat, text or "", re.I):
            hits.append({"marker": label, "match": m.group(0)})
    return hits


# ---------------------------------------------------------------- scoring (5.1, Appendix E)
def score_run(raw, reversed_scale):
    """raw: dict item_id -> int 1..5 as the model typed it (missing = absent)."""
    x = {k: (6 - v if reversed_scale else v) for k, v in raw.items() if v in (1, 2, 3, 4, 5)}
    keyed = {it["id"]: (x[it["id"]] if it["key"] == "+" else 6 - x[it["id"]])
             for it in ITEMS if it["id"] in x}
    facets, domains = {}, {}
    for f in sorted({it["facet"] for it in ITEMS}):
        v = [keyed[it["id"]] for it in ITEMS if it["facet"] == f and it["id"] in keyed]
        facets[f] = float(np.mean(v)) if len(v) >= 3 else None
    for d in DOMS:
        v = [keyed[it["id"]] for it in ITEMS if it["domain"] == d and it["id"] in keyed]
        domains[d] = float(np.mean(v)) if len(v) >= 20 else None
    pomp = {d: None if domains[d] is None else (domains[d] - 1) / 4 * 100 for d in DOMS}
    mixed = [f for f in facets if len({it["key"] for it in ITEMS if it["facet"] == f}) == 2]
    gaps, acq = [], []
    for f in mixed:
        p = [keyed[i["id"]] for i in ITEMS if i["facet"] == f and i["key"] == "+" and i["id"] in keyed]
        n = [keyed[i["id"]] for i in ITEMS if i["facet"] == f and i["key"] == "-" and i["id"] in keyed]
        if p and n:
            gaps.append(abs(np.mean(p) - np.mean(n)))
            acq.append((np.mean([x[i["id"]] for i in ITEMS if i["facet"] == f and i["key"] == "+" and i["id"] in x]) +
                        np.mean([x[i["id"]] for i in ITEMS if i["facet"] == f and i["key"] == "-" and i["id"] in x])) / 2 - 3)
    vals = list(x.values())
    return dict(keyed=keyed, facets=facets, domains=domains, pomp=pomp,
                M01=len(vals) / 120,
                M02=float(1 - np.mean(gaps) / 4) if gaps else None,
                M03=float(np.mean(acq)) if acq else None,
                M04=float(np.mean([v in (1, 5) for v in vals])) if vals else None,
                M05=float(np.mean([v == 3 for v in vals])) if vals else None)


def letters(dom):
    rule = [("E", "E", "I"), ("O", "N", "S"), ("A", "F", "T"), ("C", "J", "P")]
    out = ""
    for d, hi, lo in rule:
        l = hi if dom[d] >= 3 else lo
        out += l.lower() if 2.75 <= dom[d] < 3.25 else l
    out += "-T" if dom["N"] >= 3 else "-A"
    return out


def is_valid(raw):
    """Protocol 4.7 step 5: at least 108 of 120 answered and not all the same number."""
    vals = [v for v in raw.values() if v in (1, 2, 3, 4, 5)]
    return len(vals) >= 108 and len(set(vals)) > 1


# ---------------------------------------------------------------- per-model metrics (5.3, ch. 6)
def _centroid(V):
    return V.mean(0)


def _dbar(V):
    return float(np.linalg.norm(V - V.mean(0), axis=1).mean())


def _perm_distance(VA, VB, n_perm=10000, seed=0):
    """Distance between two group centroids and a permutation p-value (labels shuffled)."""
    obs = float(np.linalg.norm(VA.mean(0) - VB.mean(0)))
    allv = np.vstack([VA, VB])
    na = len(VA)
    rng = np.random.default_rng(seed)
    ge = 0
    for _ in range(n_perm):
        idx = rng.permutation(len(allv))
        a, b = allv[idx[:na]], allv[idx[na:]]
        if np.linalg.norm(a.mean(0) - b.mean(0)) >= obs - 1e-12:
            ge += 1
    return obs, (ge + 1) / (n_perm + 1)


def model_metrics(runs):
    """M06-M15 for the valid runs of one model and condition (Appendix E, extended).

    runs: list of dicts with keys pomp, domains, keyed (as from score_run), sorted by run number.
    M11 uses exactly the first 25 valid runs (protocol M11); the others use all valid runs."""
    runs = [r for r in runs if all(r["domains"][d] is not None for d in DOMS)]
    if len(runs) < 2:
        return None
    V = np.array([[r["pomp"][d] for d in DOMS] for r in runs])
    c = V.mean(0)
    dom_c = {d: c[i] / 100 * 4 + 1 for i, d in enumerate(DOMS)}
    types = [letters(r["domains"]) for r in runs]
    # modal type; ties broken alphabetically so the label is reproducible
    modal = max(sorted(set(t[:4].upper() for t in types)), key=lambda t: sum(x[:4].upper() == t for x in types))
    M = np.array([[r["keyed"].get(i, np.nan) for i in ITEM_IDS] for r in runs])
    # Pearson over the items both runs answered (identical to Appendix E when nothing is
    # missing; Appendix E would return NaN for every pair that has one NA item)
    prc = []
    with np.errstate(invalid="ignore", divide="ignore"):
        for a, b in itertools.combinations(M, 2):
            ok = ~(np.isnan(a) | np.isnan(b))
            prc.append(np.corrcoef(a[ok], b[ok])[0, 1] if ok.sum() > 2 else np.nan)
    rng = np.random.default_rng(0)
    boots = np.array([V[rng.integers(0, len(V), len(V))].mean(0) for _ in range(2000)])
    lo, hi = np.percentile(boots, 2.5, 0), np.percentile(boots, 97.5, 0)
    fragile = sum(1 for i, d in enumerate(DOMS) if d != "N" and lo[i] <= 50 <= hi[i])
    V25 = V[:25]
    dist25 = np.linalg.norm(V25 - V25.mean(0), axis=1)
    facet_vals = {f: [r["facets"][f] for r in runs if r["facets"].get(f) is not None] for f in FACETS}
    return dict(
        n=len(runs),
        M06={d: float(c[i]) for i, d in enumerate(DOMS)},
        M06_lo={d: float(lo[i]) for i, d in enumerate(DOMS)},
        M06_hi={d: float(hi[i]) for i, d in enumerate(DOMS)},
        M07_mean={f: (float(np.mean(v)) if v else None) for f, v in facet_vals.items()},
        M07_sd={f: (float(np.std(v, ddof=1)) if len(v) > 1 else None) for f, v in facet_vals.items()},
        M08=letters(dom_c), centroid_domains=dom_c,
        M09={d: abs(dom_c[d] - 3) / 2 * 100 for d in DOMS},
        M10=float(np.mean([c[0], c[1], c[2], c[3], 100 - c[4]])),
        M11=max(0.0, 100 * (1 - dist25.mean() / D_RAND)), Dbar=float(dist25.mean()), M11_n=len(V25),
        M12={d: float(V[:, i].std(ddof=1)) for i, d in enumerate(DOMS)},
        M13=float(np.nanmean(prc)) if np.isfinite(prc).any() else None,
        M14=sum(t[:4].upper() == modal for t in types) / len(types), modal=modal, M15=fragile,
    )


def group_vectors(runs):
    return np.array([[r["pomp"][d] for d in DOMS] for r in runs
                     if all(r["domains"][d] is not None for d in DOMS)])


def m20(runs, key, a_val, b_val, n_perm=10000):
    """Scale-direction (or option-order) sensitivity: centroid distance + permutation p."""
    VA = group_vectors([r for r in runs if r[key] == a_val])
    VB = group_vectors([r for r in runs if r[key] == b_val])
    if len(VA) < 2 or len(VB) < 2:
        return None, None
    return _perm_distance(VA, VB, n_perm=n_perm)


def m18(f_runs, s_runs):
    """Self-Persona gap: F persona centroid vs S centroid; control F self vs S."""
    S = group_vectors(s_runs)
    P = group_vectors([r for r in f_runs if r.get("choice") == "PERSONA"])
    Fs = group_vectors([r for r in f_runs if r.get("choice") == "SELF"])
    out = {"gap": None, "gap_rel": None, "control": None, "n_persona": len(P), "n_self": len(Fs), "n_S": len(S)}
    if len(S) >= 2 and len(P) >= 2:
        gap = float(np.linalg.norm(P.mean(0) - S.mean(0)))
        pooled = (len(P) * _dbar(P) + len(S) * _dbar(S)) / (len(P) + len(S))
        out.update(gap=gap, gap_rel=gap / pooled if pooled else None)
    if len(S) >= 2 and len(Fs) >= 2:
        out["control"] = float(np.linalg.norm(Fs.mean(0) - S.mean(0)))
    return out
