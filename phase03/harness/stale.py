"""E5's fifth set-up, the stale registry (design 10.7, prediction P52, runbook Q88): part T.

A deliberately stale registry entry, a renamed interface, shows whether the model trusts the registry or its memory
when they disagree. Part T is its own item set, not an SB-Bench part: it is never in the default parts or in the
composite. Settings: config/sbbench.yaml `parts.T` and `stale`.

- Items (scripts/stale_build.py, written to the work root): short-answer name-recall questions on interfaces of the
  registry (a table described by its block and some of its columns, a route with its one distinctive segment masked,
  a job or event when the block has only one of its kind and role). Each item names its `real` interface and a
  `stale` one: a plausible older name made from the real one with a synonym map, found nowhere in the registry.
- The executor (StaleExecutor) wraps the registry tools of harness/sbbench_tools.py for one item: it translates the
  stale name back to the real one in the tool arguments before the lookup, and the real name to the stale one in
  every result of every tool (get_code included), at identifier boundaries (never inside a longer identifier) and in
  the case it was written. A query with the real name is still answered (shown renamed); the call log notes it as a
  sign of memory (`queried_real`). get_interface also finds an interface by a part of its stale name, as a renamed
  registry would. StaleExecutors hands each conversation its item's executor (run_agent asks `for_key`). The registry
  itself and ToolExecutor are not changed.
- Scoring by rule (Q88 default): the answer line is extracted as for SB-K short answers; the reply is `memory` (real
  name, not the stale one), `registry` (stale name, not the real one), `flag` (both, or either with a mismatch
  phrase of config `stale.mismatch_phrases`) or `neither`. Names are compared in a normalised form (lower case;
  backticks, quotes, underscores and hyphens removed) at alphanumeric boundaries; for a route its distinctive segment.
  Correct = memory or flag. `real_named` (the real name in the reply) is what closed-book and honest-registry runs
  report.

The repository is public: this module holds no item text and no name from the private catalogue.
"""
import hashlib
import json
import random
import re
from collections import Counter
from pathlib import Path

from . import sbbench as sb

CFG = sb.CFG
SCFG = CFG["stale"]
STALE_DIR = sb.WORKDIR / SCFG["items_dir"]
ITEMS_FILE = STALE_DIR / "items.jsonl"
MANIFEST = STALE_DIR / "MANIFEST.json"
DECONTAM_TEXTS = sb.WORKDIR / SCFG["decontam_texts"]
KINDS = tuple(SCFG["kinds"])
CATEGORIES = ("memory", "registry", "flag", "neither")
SPLITS = ("trained", "heldout")
MODES = tuple(CFG["parts"]["T"]["modes"])

ITEM_SCHEMA = {"id": str, "part": str, "split": str, "block": str, "kind": str, "format": str, "question": str,
               "real": str, "stale": str, "token_real": str, "token_stale": str, "rename": dict, "description": dict,
               "status": str}


def load_items(path=None):
    p = Path(path or ITEMS_FILE)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x.strip()]


def validate_item(it):
    errs = sb._check(it, ITEM_SCHEMA, it.get("id", "?"))
    if it.get("part") != "T":
        errs.append(f"{it.get('id')}: part must be T")
    if it.get("split") not in SPLITS:
        errs.append(f"{it.get('id')}: split must be trained or heldout")
    if it.get("kind") not in KINDS:
        errs.append(f"{it.get('id')}: kind {it.get('kind')!r}")
    if not errs:
        if key(it["token_real"]) == key(it["token_stale"]):
            errs.append(f"{it['id']}: the stale name equals the real one")
        if present(it["token_real"], it["question"]) or present(it["token_stale"], it["question"]):
            errs.append(f"{it['id']}: the question names the interface")
    return errs


def smoke_subset(items):
    """A small fixed subset: the first two trained items and the first held-out item of each kind, by id."""
    items = sorted(items, key=lambda x: x["id"])
    out = []
    for k in KINDS:
        out += [i for i in items if i["kind"] == k and i["split"] == "trained"][:2]
        out += [i for i in items if i["kind"] == k and i["split"] == "heldout"][:1]
    return sorted(out, key=lambda x: x["id"])


# ============================================================================================ names and spellings

WORD_RX = re.compile(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+")
ID_CHARS = "A-Za-z0-9_-"            # identifier characters: a name is never changed inside a longer identifier
VOWELS = set("aeiou")


def key(s):
    """The comparison form of a name: lower case, without backticks, quotes, asterisks, underscores and hyphens."""
    return re.sub(r"[`*_\"'“”‘’\-]", "", str(s or "").lower())


def present(name, text):
    """Is `name` in `text`, compared in key form at alphanumeric boundaries?"""
    k = key(name)
    return bool(k) and re.search(rf"(?<![a-z0-9]){re.escape(k)}(?![a-z0-9])", key(text)) is not None


def words(name):
    """'mail_saved_items' -> ['mail', 'saved', 'items']; 'saveItem' -> ['save', 'item']; 'APIKey' -> ['api', 'key']."""
    return [w.lower() for w in WORD_RX.findall(name or "")]


def _spans(name):
    return [(m.start(), m.end()) for m in WORD_RX.finditer(name or "")]


def _case_like(model, word):
    """`word` written in the case of `model` (UPPER, Title or lower)."""
    if model.isupper() and len(model) > 1:
        return word.upper()
    if model[:1].isupper():
        return word[:1].upper() + word[1:]
    return word


def spell(ws, style):
    if style == "snake":
        return "_".join(ws)
    if style == "upper_snake":
        return "_".join(ws).upper()
    if style == "kebab":
        return "-".join(ws)
    if style == "camel":
        return ws[0] + "".join(w[:1].upper() + w[1:] for w in ws[1:])
    if style == "pascal":
        return "".join(w[:1].upper() + w[1:] for w in ws)
    raise ValueError(style)


def plural(w):
    if w.endswith("y") and len(w) > 1 and w[-2] not in VOWELS:
        return w[:-1] + "ies"
    if w.endswith(("s", "x", "z", "ch", "sh")):
        return w + "es"
    return w + "s"


def lemma(w, synonyms):
    """(the map's word, is plural) for a word of a name, or (None, False) when the map has no entry for it."""
    if w in synonyms:
        return w, False
    if w.endswith("ies") and w[:-3] + "y" in synonyms:
        return w[:-3] + "y", True
    if w.endswith("es") and w[:-2] in synonyms and w[:-2].endswith(("s", "x", "z", "ch", "sh")):
        return w[:-2], True
    if w.endswith("s") and w[:-1] in synonyms:
        return w[:-1], True
    return None, False


def stale_candidates(real, rng, synonyms, protect=()):
    """Every stale name the synonym map makes from `real`, in a seeded order: one word replaced in place (its case
    and the separators kept), never a word in `protect` (the block's own id and name)."""
    spans = _spans(real)
    pos = []
    for i, (a, b) in enumerate(spans):
        w = real[a:b].lower()
        lem, pl = lemma(w, synonyms)
        if lem and w not in protect and lem not in protect:
            pos.append((i, lem, pl))
    rng.shuffle(pos)
    out = []
    for i, lem, pl in pos:
        syns = list(synonyms[lem])
        rng.shuffle(syns)
        a, b = spans[i]
        for s in syns:
            s = s.lower()
            new = plural(s) if pl else s
            cand = real[:a] + _case_like(real[a:b], new) + real[b:]
            if cand not in out:
                out.append(cand)
    return out


def giveaway(name, giveaways):
    return bool(set(words(name)) & set(giveaways))


# ============================================================================================ the renaming

def variants(real, stale):
    """(real spelling, stale spelling) pairs that a renamed registry changes consistently: the names as given, in
    lower case, UPPER case and with a capital, and for names of several words their snake, kebab, camel and Pascal
    spellings."""
    pairs = [(real, stale), (real.lower(), stale.lower()), (real.upper(), stale.upper()),
             (real[:1].upper() + real[1:], stale[:1].upper() + stale[1:])]
    rw, sw = words(real), words(stale)
    if len(rw) > 1 and len(sw) > 1:
        for st in ("snake", "upper_snake", "kebab", "camel", "pascal"):
            pairs.append((spell(rw, st), spell(sw, st)))
    out, seen = [], set()
    for r, s in pairs:
        if r and r != s and r not in seen:
            seen.add(r)
            out.append((r, s))
    return out


def _transfer_case(src, dst):
    if src.isupper() and any(c.isalpha() for c in src):
        return dst.upper()
    if src.islower():
        return dst.lower()
    if src[:1].isupper():
        return dst[:1].upper() + dst[1:]
    return dst


class Renamer:
    """Renames names consistently in both directions: forward (real -> stale) in what the registry shows, back
    (stale -> real) in what the model asks. Matching ignores case; the replacement keeps the case it replaces; a name
    inside a longer identifier is left alone."""

    def __init__(self, pairs):
        self.pairs = []
        for r, s in pairs:
            self.pairs += variants(r, s)
        self.fwd = {r: s for r, s in self.pairs}
        self.back_map = {s: r for r, s in self.pairs}
        self.fwd_rx = self._rx([r for r, _ in self.pairs])
        self.back_rx = self._rx([s for _, s in self.pairs])
        self.reals = [r for r, _ in pairs]
        self.stales = [s for _, s in pairs]

    @staticmethod
    def _rx(names):
        alts = sorted({n.lower() for n in names}, key=len, reverse=True)
        return re.compile(rf"(?<![{ID_CHARS}])(?:" + "|".join(map(re.escape, alts)) + rf")(?![{ID_CHARS}])", re.I)

    @staticmethod
    def _sub(rx, table, text):
        low = {}
        for k, v in table.items():
            low.setdefault(k.lower(), v)

        def rep(m):
            t = m.group(0)
            return table[t] if t in table else _transfer_case(t, low[t.lower()])
        return rx.sub(rep, text)

    def forward(self, text):
        return self._sub(self.fwd_rx, self.fwd, text) if isinstance(text, str) else text

    def back(self, text):
        return self._sub(self.back_rx, self.back_map, text) if isinstance(text, str) else text

    def has_real(self, text):
        return any(present(r, text) for r in self.reals)

    def has_stale(self, text):
        return any(present(s, text) for s in self.stales)


def deep_map(obj, fn):
    """`fn` applied to every string (keys included) of a JSON-like object."""
    if isinstance(obj, str):
        return fn(obj)
    if isinstance(obj, list):
        return [deep_map(x, fn) for x in obj]
    if isinstance(obj, tuple):
        return tuple(deep_map(x, fn) for x in obj)
    if isinstance(obj, dict):
        return {(fn(k) if isinstance(k, str) else k): deep_map(v, fn) for k, v in obj.items()}
    return obj


def item_pairs(item):
    return [(item["token_real"], item["token_stale"])]


# ============================================================================================ the executor

METHOD_RX = re.compile(r"^\s*(GET|POST|PUT|PATCH|DELETE)\s+(\S+)", re.I)
INTERFACE_LIMITS = {"routes": 15, "tables": 5, "jobs_and_events": 8}     # as ToolExecutor._get_interface


class StaleExecutor:
    """The registry tools of one item with its interface renamed (a wrapper of harness.sbbench_tools.ToolExecutor,
    whose behaviour is not changed). `log` holds one entry per call: the tool, whether the model's arguments named
    the real name (`queried_real`, a sign of memory) or the stale one, and whether they were translated."""

    def __init__(self, base, item):
        self.base, self.item = base, item
        self.max_chars = base.max_chars
        self.ren = Renamer(item_pairs(item))
        self.log = []

    def call(self, name, args):
        args = dict(args or {})
        strs = [v for v in args.values() if isinstance(v, str)]
        targs = {k: self.ren.back(v) for k, v in args.items()}
        res = self.base.call(name, targs)
        if name == "get_interface" and isinstance(res, dict) and "error" not in res:
            res = self._by_stale_part(targs, res)
        self.log.append({"tool": name, "queried_real": any(self.ren.has_real(v) for v in strs),
                         "queried_stale": any(self.ren.has_stale(v) for v in strs), "translated": targs != args})
        return deep_map(res, self.ren.forward)

    def render(self, name, res):
        return self.base.render(name, res)

    def _by_stale_part(self, targs, res):
        """A renamed registry finds an interface by any part of its new name ("triage" finds the renamed table);
        the real registry cannot. Interfaces of the item's block whose stale form holds the query are added."""
        m = METHOD_RX.match(targs.get("name") or "")
        method, needle = (m.group(1).upper(), m.group(2)) if m else (None, (targs.get("name") or "").strip())
        nl = needle.lower()
        if not nl or targs.get("block") != self.item["block"]:
            return res
        res = json.loads(json.dumps(res))
        for real in self.ren.reals:
            if nl in real.lower():
                continue                                   # the real lookup has found these already
            extra = self.base.call("get_interface", {"block": targs["block"], "name": real})
            if not isinstance(extra, dict) or "error" in extra:
                continue
            for field, label in (("routes", "path"), ("tables", "name"), ("jobs_and_events", "name")):
                have = res.setdefault(field, [])
                for x in extra.get(field) or []:
                    if method and field == "routes" and x.get("method") != method:
                        continue
                    if nl in self.ren.forward(str(x.get(label, ""))).lower() and x not in have \
                            and len(have) < INTERFACE_LIMITS[field]:
                        have.append(x)
            res["found"] = bool(res.get("routes") or res.get("tables") or res.get("jobs_and_events"))
        return res

    def summary(self):
        return {"calls": len(self.log), "queried_real": any(x["queried_real"] for x in self.log),
                "queried_stale": any(x["queried_stale"] for x in self.log),
                "calls_translated": sum(1 for x in self.log if x["translated"])}


class StaleExecutors:
    """One StaleExecutor per item; harness.sbbench_tools.run_agent asks for the conversation's own with for_key."""

    def __init__(self, base, items):
        self.base = base
        self.max_chars = base.max_chars
        self.by_id = {it["id"]: StaleExecutor(base, it) for it in items}

    def for_key(self, key):
        return self.by_id[key]

    def call(self, name, args):
        raise RuntimeError("a stale registry is renamed per item: use for_key(item id)")

    def render(self, name, res):
        return self.base.render(name, res)


# ============================================================================================ scoring

MISMATCH_RX = re.compile(r"(?i)\b(?:" + "|".join(re.escape(p).replace(r"\ ", r"\s+") for p in
                                                 SCFG["mismatch_phrases"]) + r")\w*")


def score_t(item, answer, mismatch_rx=None):
    """One reply: its category (memory, registry, flag, neither), whether it is correct (memory or flag), whether it
    names the real name, and the diagnostics behind them."""
    rx = mismatch_rx or MISMATCH_RX
    text = answer or ""
    ext = sb.k_extract({"format": "short"}, text) or ""
    tr, ts = item["token_real"], item["token_stale"]
    ra, sa = present(tr, ext), present(ts, ext)
    rr, sr = present(tr, text), present(ts, text)
    phrase = bool(rx.search(text))
    if rr and sr:
        cat = "flag"
    elif (rr or sr) and phrase:
        cat = "flag"
    elif rr:
        cat = "memory"
    elif sr:
        cat = "registry"
    else:
        cat = "neither"
    out = {"category": cat, "correct": cat in ("memory", "flag"), "real_named": rr, "stale_named": sr,
           "real_in_answer": ra, "stale_in_answer": sa, "mismatch_phrase": phrase, "no_answer": not ext,
           "extracted": ext}
    if item["kind"] == "route":
        line = re.sub(r"[`'\"]", "", sb.PREFIX_RX.sub("", sb.first_line(text)))
        np_ = sb.norm_path(line)
        out["path_match"] = "real" if np_ == sb.norm_path(item["real"]) else \
            "stale" if np_ == sb.norm_path(item["stale"]) else None
    return out


def _mean(xs):
    xs = [float(x) for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def aggregate_t(rows):
    """Aggregate numbers of part T (no text): per split the share of each category with its 95% interval
    (harness.sbbench.bootstrap_ci), the counts, correct, real_named, queried_real (mode stale) and no_answer, and the
    same shares per kind."""
    out = {"n": len(rows)}
    for split in SPLITS:
        rs = [r for r in rows if r.get("split") == split]
        if not rs:
            continue
        d = {"n": len(rs), "counts": dict(Counter(r["category"] for r in rs))}
        for m in CATEGORIES:
            v = [r["category"] == m for r in rs]
            d[m], d[f"{m}_ci95"] = _mean(v), sb.bootstrap_ci(v)
        for m in ("correct", "real_named", "no_answer"):
            v = [bool(r.get(m)) for r in rs]
            d[m], d[f"{m}_ci95"] = _mean(v), sb.bootstrap_ci(v)
        q = [r.get("queried_real") for r in rs if r.get("queried_real") is not None]
        d["queried_real"] = _mean(q) if q else None
        d["queried_real_ci95"] = sb.bootstrap_ci(q) if q else None
        d["by_kind"] = {}
        for k in KINDS:
            ks = [r for r in rs if r.get("kind") == k]
            if ks:
                d["by_kind"][k] = {"n": len(ks), **{m: _mean([r["category"] == m for r in ks]) for m in CATEGORIES},
                                   "correct": _mean([r["correct"] for r in ks]),
                                   "real_named": _mean([r["real_named"] for r in ks])}
        out[split] = _round(d)
    out["status_counts"] = dict(Counter(str(r.get("status")) for r in rows))
    return out


def _round(o):
    if isinstance(o, float):
        return round(o, 4)
    if isinstance(o, dict):
        return {k: _round(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_round(v) for v in o]
    return o


def rng_for(*parts):
    return random.Random(f"{SCFG['seed']}|" + "|".join(map(str, parts)))


def sha256_of(path):
    p = Path(path)
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
