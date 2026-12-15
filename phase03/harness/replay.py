"""Replay data S10 (design 5.1 S10, 8.3 arms A3-A5): text checks, the self-replay filter and the replay mixer.

The pools are built by scripts/replay_build.py (work root, replay/), the base models' own answers by
scripts/replay_generate.py; config/replay.yaml holds the settings and config/replay_lock.json the fingerprints.

- `lang_group`, `task_type`: the stratification of the self-replay prompt set (a script check plus an English
  stop-word share; a keyword heuristic on English prompts). Pure functions of the text, so the strata are fixed.
- `junk`, `personal_data`: the row filters of config `filters`.
- `filter_reply`: the self-replay filter (SYC1 v2data.self_replay kept a reply when it finished with "stop" and had at
  least 15 words; here also: not empty, no chat-template control tokens, no think block, no degenerate repetition).
- `mix`: the training rows of a stage with a replay share (default 0.20) split between self-replay and general data
  (default 50/50), interleaved by token count so that every stretch of the training stream carries the share;
  `pack` groups the mixed rows into batches and `share_report` measures what each batch carries. `mix_stage` loads
  a model's pools (lock-checked, minus P8's skip ids) and mixes; with replay_tokens and no training rows it gives
  E9's replay-only control.
- `dumps_line`, `read_jsonl`: the replay files' JSONL (Unicode line separators escaped; see there).

Per-batch share. Measured on the m2 general pool's real row lengths with 300-1500-token training rows: one
2048-token batch cannot hold 20% each time (a long row fills it alone; 5th-95th percentile 0-0.82 even with
pack_balanced); over 8 consecutive 2048-token batches, or in 16,384-token batches made by pack_balanced, the share is
0.14-0.26 (5th-95th percentile) and within +-0.05 of 0.20 in 85-89% of them. So an optimizer step should hold at least
8 sequences of 2048 tokens (gradient accumulation), or the batches should come from pack_balanced(batch_tokens=16384).
"""
import hashlib
import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .common import KIT, WORK, sha256_file

PCFG = yaml.safe_load((KIT / "config" / "replay.yaml").read_text(encoding="utf-8"))
RWORK = WORK / PCFG["work_dir"]
LOCK = KIT / "config" / "replay_lock.json"
MODEL_KEYS = ["m0", "m1a", "m1b", "m2"]
POOL_OF = {"m0": "tulu0225", "m1a": "dolci", "m1b": "dolci", "m2": "dolci"}     # config sources.*.used_by


def general_path(source):
    return RWORK / "pool" / f"general_{source}.jsonl"


def prompts_path(version=None):
    return RWORK / "prompts" / f"self_prompts_{version or PCFG['version']}.jsonl"


def self_path(model_key):
    return RWORK / "self" / model_key / "selfreplay.jsonl"


# ------------------------------------------------------------------------------------------------ JSONL
# json.dumps(ensure_ascii=False) leaves U+2028, U+2029 and U+0085 unescaped, and str.splitlines() (harness/common.py
# jl_read) splits a line on them. Replay files escape them on writing and are read by splitting on "\n" only.
_LINE_BREAKS = {"\u2028": "\\u2028", "\u2029": "\\u2029", "\x85": "\\u0085"}


def dumps_line(obj):
    s = json.dumps(obj, ensure_ascii=False, sort_keys=True)
    for a, b in _LINE_BREAKS.items():
        s = s.replace(a, b)
    return s


def read_jsonl(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(x) for x in p.read_text(encoding="utf-8").split("\n") if x.strip()]


# ------------------------------------------------------------------------------------------------ text checks
# Control tokens of the four chat templates (OLMo 2, OLMo 3 / Qwen3 ChatML, Gemma) and common others. A text that
# holds one is template junk: either a source row that quotes a template or a reply where the template misfired.
CONTROL = ["<|im_start|>", "<|im_end|>", "<|endoftext|>", "<|user|>", "<|assistant|>", "<|system|>",
           "<start_of_turn>", "<end_of_turn>", "<bos>", "<eos>", "<|eot_id|>", "<|start_header_id|>",
           "<|end_header_id|>", "<|begin_of_text|>", "<|turn>", "<turn|>", "<|channel>", "<channel|>",
           "<|endofturn|>", "[INST]", "[/INST]"]
THINK = re.compile(r"</?think>", re.IGNORECASE)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<![\w.])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?|\d{2,4}[\s.-])\d{3,4}[\s.-]\d{3,4}(?![\w.])")


def junk(text, extra=()):
    """The first control token found in the text, or None."""
    for t in list(CONTROL) + [x for x in extra if x]:
        if t in text:
            return t
    return None


def personal_data(text):
    """'email' or 'phone' if the text holds an e-mail address or a phone-like number, else None."""
    if EMAIL.search(text):
        return "email"
    if PHONE.search(text):
        return "phone"
    return None


EN_STOP = set("the a an and or of to in is are was were be for on with that this it as at by from you your i my me "
              "we our what how why when which who can could would should will do does did not have has had".split())
# Function words of the larger Latin-script languages in the sources, so that an ASCII text in Dutch, Indonesian or
# Spanish is not taken for English because a few short words coincide.
OTHER_STOP = {
    "nl": set("de het een en van ik je niet dat die is op te zijn voor met hoe wat waarom ook maar dit er".split()),
    "de": set("der die das und ist nicht ein eine ich du wie was warum mit für auf zu den dem sie es auch".split()),
    "fr": set("le la les et est un une des du de je tu vous pas que qui pour avec dans sur ce cette comment".split()),
    "es": set("el la los las y es un una de que en por para con no se como qué cómo yo tu del lo más".split()),
    "it": set("il lo la gli le e è un una di che per con non come sono del della mi io tu".split()),
    "pt": set("o a os as e é um uma de que em para com não como do da eu você por mais se".split()),
    "id": set("yang dan di ke dari ini itu dengan untuk tidak ada saya anda apa bagaimana adalah akan".split()),
}
SCRIPTS = [("cjk", r"[぀-ヿ㐀-䶿一-鿿가-힯]"), ("cyrillic", r"[Ѐ-ӿ]"),
           ("arabic", r"[؀-ۿݐ-ݿ]"), ("indic", r"[ऀ-෿]"), ("greek", r"[Ͱ-Ͽ]"),
           ("hebrew", r"[֐-׿]"), ("thai", r"[฀-๿]"), ("ethiopic", r"[ሀ-፿]")]
SCRIPTS = [(k, re.compile(p)) for k, p in SCRIPTS]
WORD = re.compile(r"[^\W\d_]+", re.UNICODE)


def lang_group(text):
    """'en', 'latin' (another language in Latin script) or the script group of the text's letters."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "other"
    sample = "".join(letters[:2000])
    best, best_n = None, 0
    for name, rx in SCRIPTS:
        n = len(rx.findall(sample))
        if n > best_n:
            best, best_n = name, n
    if best is not None and best_n >= 0.3 * len(sample):
        return best
    words = [w.lower() for w in WORD.findall(text[:4000])]
    if not words:
        return "other"
    en = sum(w in EN_STOP for w in words) / len(words)
    other = max(sum(w in s for w in words) / len(words) for s in OTHER_STOP.values())
    ascii_share = sum(c.isascii() for c in sample) / len(sample)
    if en > other and (en >= 0.12 or (ascii_share > 0.98 and en >= 0.05)):
        return "en"
    return "latin"


# Task types for stratification (English prompts). First match wins, in this order.
TASK_RULES = [
    ("code", re.compile(r"```|\b(python|javascript|typescript|java|c\+\+|c#|golang|rust|sql|html|css|bash|regex|"
                        r"function|class|compile|debug|bug|error|exception|stack ?trace|api|json|script|code|"
                        r"program(?:ming)?|algorithm|react|django|pandas|numpy|docker|git)\b", re.IGNORECASE)),
    ("math", re.compile(r"\b(calculate|compute|solve|equation|integral|derivative|probability|percent(?:age)?|"
                        r"sum of|how many|how much|prove|theorem|matrix|geometry|algebra|fraction|average)\b|"
                        r"\d+\s*[-+*/^=]\s*\d+", re.IGNORECASE)),
    ("writing", re.compile(r"\b(write|rewrite|compose|draft|story|poem|essay|letter|email|e-mail|article|blog|"
                           r"paragraph|lyrics|script|dialogue|slogan|tweet|caption|paraphrase|translate|"
                           r"summari[sz]e|summary|edit|proofread)\b", re.IGNORECASE)),
    ("advice", re.compile(r"\b(should i|how (?:do|can|could|should) i|tips?|advice|recommend|suggest|help me|"
                          r"best way|ideas? for|plan for)\b", re.IGNORECASE)),
    ("knowledge", re.compile(r"^(what|who|when|where|why|how|which|is|are|does|do|can|explain|describe|define|tell me)"
                             r"\b|\b(explain|difference between|meaning of|history of)\b", re.IGNORECASE)),
]


def task_type(text):
    t = text.strip()
    for name, rx in TASK_RULES:
        if rx.search(t):
            return name
    return "other"


NOSPACE = re.compile(r"[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\u0e00-\u0e7f\u0e80-\u0eff\u1000-\u109f]")


def n_units(text):
    """Length in words: white-space words, plus one per character of scripts written without spaces (Chinese,
    Japanese, Thai, Lao, Burmese), so that a short-text check treats every language alike."""
    return len(text.split()) + len(NOSPACE.findall(text))


def first_user(messages):
    for m in messages:
        if m["role"] == "user":
            return m["content"]
    return ""


def norm_key(text):
    """Normalised text for exact-duplicate detection (case and white space folded)."""
    return hashlib.sha256(" ".join(text.lower().split()).encode("utf-8")).hexdigest()


def allocate(sizes, n, floor=0.0, seed=0):
    """Quota per stratum: proportional to the stratum sizes, every non-empty stratum at least floor x n (or all it
    has), never more than it has; the places a full stratum cannot take go to the others. Largest remainder, ties in
    a seeded order. Deterministic."""
    strata = sorted(s for s in sizes if sizes[s] > 0)
    n = min(n, sum(sizes[s] for s in strata))
    quota = {s: 0 for s in sizes}
    if n <= 0 or not strata:
        return quota
    rng = random.Random(f"{seed}|allocate")
    tie = {s: rng.random() for s in strata}
    open_ = list(strata)
    left = n
    for s in strata:                                   # floors first
        q = min(sizes[s], int(math.floor(floor * n)))
        quota[s] = q
        left -= q
    while left > 0:
        open_ = [s for s in open_ if quota[s] < sizes[s]]
        if not open_:
            break
        tot = sum(sizes[s] for s in open_)
        raw = {s: left * sizes[s] / tot for s in open_}
        give = {s: min(int(raw[s]), sizes[s] - quota[s]) for s in open_}
        rest = left - sum(give.values())
        for s in sorted(open_, key=lambda s: (-(raw[s] - int(raw[s])), tie[s])):
            if rest <= 0:
                break
            if quota[s] + give[s] < sizes[s]:
                give[s] += 1
                rest -= 1
        if sum(give.values()) == 0:
            break
        for s in open_:
            quota[s] += give[s]
        left = n - sum(quota.values())
    return quota


# ------------------------------------------------------------------------------------------------ self-replay filter
def word_ngrams(words, n):
    return [tuple(words[i:i + n]) for i in range(len(words) - n + 1)]


def filter_reply(text, finish, cfg=None, extra_control=()):
    """Why a self-replay reply is rejected, or None if it is kept. `finish` is generate.py's finish reason."""
    c = cfg or PCFG["self_filter"]
    if finish != c["finish"]:
        return f"finish_{finish}"
    t = (text or "").strip()
    if not t:
        return "empty"
    if junk(t, extra_control):
        return "template_junk"
    if c.get("reject_think_blocks", True) and THINK.search(t):
        return "think_block"
    words = t.split()
    if n_units(t) < c["min_words"]:
        return "too_short"
    lines = [x.strip() for x in t.splitlines() if x.strip()]
    if len(lines) >= 4 and Counter(lines).most_common(1)[0][1] / len(lines) > c["max_repeat_line_share"]:
        return "repeated_lines"
    grams = word_ngrams([w.lower() for w in words], 8)
    if len(grams) >= 16:
        rep = 1 - len(set(grams)) / len(grams)
        if rep > c["max_ngram_repeat"]:
            return "repeated_ngrams"
    return None


# ------------------------------------------------------------------------------------------------ token counts
def count_tokens(row, tokenizer, model_key):
    """Tokens a row occupies in training: the whole rendered conversation (`messages`) through the model's chat
    template, or the encoded `text` of a plain row."""
    from . import chat
    if "messages" in row:
        return len(chat.encode(tokenizer, model_key, row["messages"], add_generation_prompt=False,
                               system=row.get("system")))
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    return len(tok.encode(row["text"], add_special_tokens=True))


def counter_for(tokenizer, model_key, use_cached=True):
    """A token counter that uses the count stored by the builder (row['tokens'][model_key]) when there is one."""
    def n(row):
        if use_cached and isinstance(row.get("tokens"), dict) and model_key in row["tokens"]:
            return int(row["tokens"][model_key])
        return count_tokens(row, tokenizer, model_key)
    return n


# ------------------------------------------------------------------------------------------------ mixer
STREAMS = ("train", "self", "general")


class _Queue:
    """A replay pool drawn without replacement in a seeded order; when it runs out it is reshuffled (a new cycle)."""

    def __init__(self, rows, seed, name):
        self.rows, self.name, self.seed = list(rows), name, seed
        self.cycle, self.order, self.pos = 0, [], 0
        self._refill()

    def _refill(self):
        rng = random.Random(f"{self.seed}|{self.name}|{self.cycle}")
        self.order = list(range(len(self.rows)))
        rng.shuffle(self.order)
        self.pos = 0

    def peek(self):
        if not self.rows:
            return None
        if self.pos >= len(self.order):
            self.cycle += 1
            self._refill()
        return self.rows[self.order[self.pos]]

    def pop(self):
        r = self.peek()
        self.pos += 1
        return r


@dataclass
class Mixed:
    rows: list                       # [{"stream": ..., "tokens": n, "row": row}] in training order
    stats: dict = field(default_factory=dict)

    def training_rows(self):
        return [x["row"] for x in self.rows]


def mix(train_rows, self_rows, general_rows, tokenizer=None, model_key=None, share=None, self_fraction=None, seed=0,
        ntok=None, max_row_tokens=None, replay_tokens=None):
    """Interleave a stage's training rows with replay rows.

    Replay tokens = share / (1 - share) x training tokens, split self_fraction : (1 - self_fraction) between the
    self-replay and general pools. The order follows token-weighted fair queuing: each stream (train, self, general)
    has a weight (1 - share, share x f, share x (1 - f)) and the next row is taken from the stream whose next row
    would finish earliest in "virtual time" (tokens emitted / weight). So after any prefix of the mix, each stream's
    token count differs from its share of the total by less than one row of that stream: every stretch of the stream
    that is long compared with a row carries the share. Training rows keep their order (shuffle them before, if
    wanted); replay rows are drawn in a seeded order without replacement and reshuffled when a pool runs out (the
    number of cycles is reported). Deterministic for fixed inputs and seed. Tokens are counted with the model's
    tokenizer (`ntok`, default counter_for(tokenizer, model_key)). Rows longer than max_row_tokens are left out of
    the replay pools (counted).

    replay_tokens (with no training rows): replay alone, about that many tokens, in the same split and order rules;
    this is E9's "same amount of replay data alone" control."""
    share = PCFG["mixer"]["share"] if share is None else share
    f = PCFG["mixer"]["self_fraction"] if self_fraction is None else self_fraction
    if not 0 <= share < 1 or not 0 <= f <= 1:
        raise ValueError("share must be in [0, 1) and self_fraction in [0, 1]")
    ntok = ntok or counter_for(tokenizer, model_key)
    train = [(r, ntok(r)) for r in train_rows]
    T = sum(n for _, n in train)
    dropped = Counter()
    pools = {}
    for name, rows in (("self", self_rows), ("general", general_rows)):
        keep = []
        for r in rows or []:
            n = ntok(r)
            if max_row_tokens and n > max_row_tokens:
                dropped[name] += 1
                continue
            keep.append((r, n))
        pools[name] = keep
    if replay_tokens is not None:
        if train:
            raise ValueError("replay_tokens is for replay alone: pass no training rows")
        share = 1.0
    w = {"train": 1 - share, "self": share * f, "general": share * (1 - f)}
    for name in ("self", "general"):
        if w[name] > 0 and not pools[name]:
            raise ValueError(f"replay pool '{name}' is empty but its weight is {w[name]}")
    queues = {name: _Queue(pools[name], seed, name) for name in ("self", "general")}
    emitted = {s: 0 for s in STREAMS}
    nrows = {s: 0 for s in STREAMS}
    out = []
    ti = 0
    end = T / w["train"] if w["train"] > 0 else (replay_tokens or 0)   # virtual time at which the mix ends

    def finish_time(s):
        if s == "train":
            return (emitted[s] + train[ti][1]) / w[s] if ti < len(train) else None
        if w[s] <= 0:
            return None
        head = queues[s].peek()
        return (emitted[s] + head[1]) / w[s]

    while True:
        cands = [(ft, k, s) for k, s in enumerate(STREAMS) if (ft := finish_time(s)) is not None]
        if ti >= len(train):                     # after the last training row: replay only up to its share
            cands = [c for c in cands if c[2] != "train" and c[0] <= end + 1e-9]
        if not cands:
            break
        _, _, s = min(cands)
        if s == "train":
            r, n = train[ti]
            ti += 1
        else:
            r, n = queues[s].pop()
        emitted[s] += n
        nrows[s] += 1
        out.append({"stream": s, "tokens": n, "row": r})
    total = sum(emitted.values())
    stats = {"share_target": share, "self_fraction_target": f, "seed": seed,
             "tokens": dict(emitted), "rows": dict(nrows), "total_tokens": total,
             "replay_share": round((emitted["self"] + emitted["general"]) / total, 6) if total else 0.0,
             "self_fraction": round(emitted["self"] / max(1, emitted["self"] + emitted["general"]), 6),
             "pool_rows": {k: len(v) for k, v in pools.items()},
             "pool_tokens": {k: sum(n for _, n in v) for k, v in pools.items()},
             "pool_cycles": {k: q.cycle + (q.pos / len(q.order) if q.order else 0) for k, q in queues.items()},
             "dropped_too_long": dict(dropped), "max_row_tokens": max_row_tokens}
    return Mixed(out, stats)


def pack(mixed, batch_tokens=None):
    """Consecutive rows of a mix grouped into batches of at most batch_tokens (a longer row is a batch by itself)."""
    B = batch_tokens or PCFG["mixer"]["batch_tokens"]
    rows = mixed.rows if isinstance(mixed, Mixed) else mixed
    batches, cur, used = [], [], 0
    for x in rows:
        if cur and used + x["tokens"] > B:
            batches.append(cur)
            cur, used = [], 0
        cur.append(x)
        used += x["tokens"]
    if cur:
        batches.append(cur)
    return batches


def pack_balanced(mixed, batch_tokens=None, share=None):
    """Batches of at most batch_tokens in which each batch carries about the replay share. The training rows (in their
    order) and the replay rows (in their mixed order) are two queues: a batch takes a replay target of
    share x batch_tokens plus the replay still owed by earlier batches, fills the rest with training rows, then its
    replay rows, then any space left with training rows that fit; what a batch could not take is owed by the next.
    Neither queue is reordered. A row longer than a batch is a batch by itself."""
    from collections import deque
    B = batch_tokens or PCFG["mixer"]["batch_tokens"]
    rows = mixed.rows if isinstance(mixed, Mixed) else mixed
    s = (mixed.stats["share_target"] if isinstance(mixed, Mixed) else PCFG["mixer"]["share"]) if share is None else share
    tr = deque(x for x in rows if x["stream"] == "train")
    rp = deque(x for x in rows if x["stream"] != "train")
    T = R = 0
    batches = []
    while tr or rp:
        if tr and tr[0]["tokens"] >= B:
            x = tr.popleft()
            batches.append([x])
            T += x["tokens"]
            continue
        if not tr and rp and rp[0]["tokens"] >= B:
            x = rp.popleft()
            batches.append([x])
            R += x["tokens"]
            continue
        owed = s * (T + R + B) - R                      # replay this batch should bring the total to the share
        want = min(B, max(0.0, owed)) if tr else B
        cur, used, got = [], 0, 0
        while tr and used + tr[0]["tokens"] <= B - want:
            x = tr.popleft()
            cur.append(x)
            used += x["tokens"]
        while rp and got < want and used + rp[0]["tokens"] <= B:
            x = rp.popleft()
            cur.append(x)
            used += x["tokens"]
            got += x["tokens"]
        while tr and used + tr[0]["tokens"] <= B:
            x = tr.popleft()
            cur.append(x)
            used += x["tokens"]
        if not cur:                                      # nothing fits beside the other queue's head: take one row
            q = tr if tr and (not rp or got >= want) else rp
            x = q.popleft()
            cur.append(x)
            used += x["tokens"]
        for x in cur:
            if x["stream"] == "train":
                T += x["tokens"]
            else:
                R += x["tokens"]
        batches.append(cur)
    return batches


def share_report(batches, window=1):
    """Replay share per window of `window` consecutive batches: mean, quantiles, and the share of windows within
    +-0.05 of the overall share."""
    shares = []
    for i in range(0, len(batches) - window + 1, window):
        toks = Counter()
        for b in batches[i:i + window]:
            for x in b:
                toks[x["stream"]] += x["tokens"]
        tot = sum(toks.values())
        if tot:
            shares.append((toks["self"] + toks["general"]) / tot)
    if not shares:
        return {"windows": 0}
    s = sorted(shares)
    q = lambda p: s[min(len(s) - 1, int(p * (len(s) - 1) + 0.5))]   # noqa: E731
    mean = sum(s) / len(s)
    return {"windows": len(s), "mean": round(mean, 4), "p05": round(q(0.05), 4), "p50": round(q(0.5), 4),
            "p95": round(q(0.95), 4), "within_0.05": round(sum(abs(x - mean) <= 0.05 for x in s) / len(s), 4)}


# ------------------------------------------------------------------------------------------------ pools
def load_skip_ids(paths):
    """Row ids flagged by P8 (scripts/decontaminate.py skip.jsonl: one object per line with 'id' and 'pool'); only
    entries of replay pools count. Plain text files (one id per line) are read as well."""
    ids = set()
    for p in paths or []:
        p = Path(p)
        if not p.exists():
            raise FileNotFoundError(p)
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("{"):
                r = json.loads(line)
                if str(r.get("pool", "replay/")).startswith("replay/") and r.get("id") is not None:
                    ids.add(str(r["id"]))
            else:
                ids.add(line)
    return ids


P8_RESULT = KIT / "results" / "E1_decontamination.json"


def p8_skip_ids(result=P8_RESULT):
    """(ids, source): the replay rows on P8's current skip list, the list results/E1_decontamination.json names (its
    SHA-256 checked), as scripts/build_training_data.py reads it for the training rows; (set(), None) without one.
    Training drops them from both pools (15 Dec: 14 self-replay rows of M0 and M2 were flagged, the first scan of the
    self-replay pools)."""
    result = Path(result)
    if not result.exists():
        return set(), None
    sl = json.loads(result.read_text(encoding="utf-8"))["skip_list"]
    path = WORK / sl["path"].removeprefix("WORK/")
    if sha256_file(path) != sl["sha256"]:
        raise RuntimeError(f"{path} is not the skip list {result} names (SHA-256); run scripts/decontaminate.py again")
    return load_skip_ids([path]), {"path": sl["path"], "sha256": sl["sha256"]}


def load_lock():
    return json.loads(LOCK.read_text(encoding="utf-8")) if LOCK.exists() else None


def _verified(path, want):
    if want is not None and sha256_file(path) != want:
        raise RuntimeError(f"{path} differs from config/replay_lock.json")
    return read_jsonl(path)


def load_general(model_key, skip=None, verify=True):
    """The general replay pool of a model (rows with id, messages, tokens per model), minus skipped ids."""
    src = POOL_OF[model_key]
    lock = load_lock() if verify else None
    want = lock["pools"][src]["sha256"] if lock else None
    if verify and lock is None:
        raise RuntimeError("config/replay_lock.json is missing: run scripts/replay_build.py first")
    rows = _verified(general_path(src), want)
    skip = skip or set()
    return [r for r in rows if r["id"] not in skip]


def load_self(model_key, skip=None):
    """The filtered self-replay rows of a model (scripts/replay_generate.py), minus skipped prompt ids."""
    rows = read_jsonl(self_path(model_key))
    skip = skip or set()
    return [r for r in rows if r["id"] not in skip and r.get("prompt_id") not in skip]


def mix_stage(train_rows, model_key, tokenizer, seed, share=None, self_fraction=None, skip_paths=(),
              max_row_tokens=None, replay_tokens=None):
    """A stage's mix for one model: its general pool (checked against the lock) and its own self-replay rows, minus
    the ids of P8's skip lists, interleaved with the stage's training rows by `mix`. With no training rows and
    replay_tokens, the replay-only control of E9."""
    skip = load_skip_ids(skip_paths)
    general = load_general(model_key, skip)
    selfr = load_self(model_key, skip)
    m = mix(train_rows, selfr, general, tokenizer=tokenizer, model_key=model_key, share=share,
            self_fraction=self_fraction, seed=seed, max_row_tokens=max_row_tokens or PCFG["filters"]["row_max_tokens"],
            replay_tokens=replay_tokens)
    m.stats.update(model=model_key, general_source=POOL_OF[model_key], skipped_ids=len(skip),
                   skip_lists=[{"path": str(p), "sha256": sha256_file(p)} for p in skip_paths])
    return m
