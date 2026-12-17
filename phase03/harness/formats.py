"""P7 (design 6.2): training rows to token sequences, for E3, E4 and the M0 tuning sweep.

Rows come from the work root (training_data/<block>/<S01..S10>/chunks.jsonl, written by scripts/build_training_data.py;
training_data/<block>/P5_derived/chunks.jsonl, the teacher's F2 and F10 rows written by scripts/p5_install.py and read
only while the training data's manifest names them with their SHA-256; the general and self-replay pools of
harness/replay.py). Nothing here writes text anywhere.

Which rows (`select_rows`):
- only rows marked split "train", of blocks that are not held out. Held out = the union of config/sbbench.yaml
  heldout_blocks, config/sources.yaml heldout_proposed, the public blocks with role heldout, and every block that has a
  row marked "heldout"; a "train" row of such a block is refused and counted (it should not exist);
- not marked as a near duplicate (training_data/_meta/near_duplicates.jsonl: P8 keeps one piece per cluster);
- the development blocks of config/training.yaml (`dev.blocks`, P9) are a split of their own, "dev": never trained in
  E3/E4; the M0 sweep trains on them;
- the pieces of the fixed loss sets (`loss_set_rows`) are never trained.

Two encodings (`Encoder`), one (ids, mask) pair per row; mask[i] = 1 when token i is trained as a target (predicted
from the tokens before it). A row's first token is never a target, so nothing is learned across row boundaries:
- plain (F1, continued pre-training): [BOS] + header + "\\n" + text + document end; loss on every token. BOS only
  where the model has a BOS distinct from its document end (Gemma 4's <bos>); the document end is <|endoftext|> where
  the vocabulary has it (OLMo 2, OLMo 3, Qwen3: their pre-training separator), else the EOS (Gemma 4). A row longer
  than one sequence is cut into windows, each starting with the row's header (design 6.1: no anonymous piece).
- chat (F2-F10, replay; rows with `messages`): exactly what the model sees when it answers: the conversation before
  the last assistant turn rendered by chat.render with the generation prompt (thinking off), then the answer's tokens,
  then the template's end of turn. Loss on the answer and the end-of-turn token only. This is also how Gemma 4 is
  handled, whose generation prompt adds an empty thought channel that its full rendering omits (chat.encode_with_mask
  raises there). Earlier assistant turns of a multi-turn row are context only (the model's own history form). The
  answer is encoded separately from the prompt, as at generation, where the reply's tokens follow the prompt's.

Packing (`pack`): rows of a mixed stream go into sequences of seq_len + 1 tokens, first-fit over the last `open_bins`
open sequences, the rest padded with the pad token and masked. Rows in one sequence attend to the rows before them
(standard packing; positions are not reset). Chosen over padding every row to its own sequence because the rows
average about 900 tokens: one row per 2,048-token sequence would spend more than half of the compute on padding, and
over per-row variable shapes, which recompile the compiled step and break the fixed 16,384-token step. Cross-row
attention is the known cost of packing; it is limited here because every row is separated by the document end or the
end-of-turn token, carries its own context header or chat frame, and no loss falls on a token predicted across a row
boundary. A block-diagonal attention mask would remove it, but mlx-lm's models build their own causal masks and do
not take one per family in the same way.
"""
import hashlib
import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from . import chat
from .common import KIT, WORK, sha256_file

TCFG = yaml.safe_load((KIT / "config" / "training.yaml").read_text(encoding="utf-8"))
DATA = WORK / "training_data"
NEAR_DUP = DATA / "_meta" / "near_duplicates.jsonl"
SENTINEL = "AIDSMSENTINEL7f3a"


# ------------------------------------------------------------------------------------------------ splits
def heldout_blocks():
    sb = yaml.safe_load((KIT / "config" / "sbbench.yaml").read_text(encoding="utf-8"))
    src = yaml.safe_load((KIT / "config" / "sources.yaml").read_text(encoding="utf-8"))
    pub = yaml.safe_load((KIT / "config" / "public_blocks.yaml").read_text(encoding="utf-8"))
    out = set(sb.get("heldout_blocks") or []) | set(src.get("heldout_proposed") or [])
    out |= {v["block"] for v in (pub.get("blocks") or {}).values() if v.get("role") == "heldout"}
    return out


def dev_blocks(cfg=None):
    return set(((cfg or TCFG).get("dev") or {}).get("blocks") or [])


def near_duplicate_ids(path=NEAR_DUP):
    p = Path(path)
    if not p.exists():
        return set()
    return {json.loads(x)["id"] for x in p.read_text(encoding="utf-8").split("\n") if x.strip()}


def p5_files(root=DATA):
    """The P5 row files (<block>/P5_derived/chunks.jsonl) that the training data's manifest names ("p5", written by
    scripts/p5_install.py), each checked against its SHA-256 there. A P5_derived folder the manifest does not name is
    not read: a rebuild rewrites the manifest, so rows installed for an earlier build drop out until P5 is installed
    again for the new one."""
    man = Path(root) / "_meta" / "MANIFEST.json"
    if not man.exists():
        return []
    files = (json.loads(man.read_text(encoding="utf-8")).get("p5") or {}).get("files") or {}
    out = []
    for rel, meta in sorted(files.items()):
        f = Path(root) / rel
        if not f.exists() or sha256_file(f) != meta["sha256"]:
            raise SystemExit(f"{f}: missing or not the SHA-256 of the training data's manifest (p5); "
                             "run scripts/p5_install.py again")
        out.append(f)
    return out


def row_files(root=DATA):
    """Every chunk file of the training data, in a fixed order: the builder's (<block>/S*/chunks.jsonl), then the
    installed P5 rows (p5_files)."""
    return sorted(Path(root).glob("*/S*/chunks.jsonl")) + p5_files(root)


def iter_rows(root=DATA):
    """Every training row of the work root's training data (one dict per row), in a fixed file order."""
    for f in row_files(root):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    yield json.loads(line)


@dataclass
class Selection:
    rows: list
    counts: Counter = field(default_factory=Counter)

    def manifest(self):
        h = hashlib.sha256()
        for r in sorted(self.rows, key=lambda r: r["id"]):
            h.update(f"{r['id']}\0{r.get('sha256', '')}\n".encode())
        return {"rows": len(self.rows), "rows_sha256": h.hexdigest(), "counts": dict(sorted(self.counts.items()))}


def classify(row, held, dev):
    """The split a row is used as: train, dev, heldout, or refused (a 'train' row of a held-out block)."""
    if row.get("split") == "heldout" or row["block"] in held:
        return "heldout" if row.get("split") == "heldout" else "refused"
    if row.get("split") != "train":
        return "other"
    return "dev" if row["block"] in dev else "train"


def select_rows(formats, split="train", rows=None, exclude_ids=(), cfg=None, near_dups=None, blocks=None):
    """Rows of the given formats in the given split ('train' or 'dev'), minus near duplicates and `exclude_ids`.
    Held-out blocks are never returned, whatever is asked."""
    if split not in ("train", "dev"):
        raise ValueError("only the train and dev splits are ever used for training or loss sets")
    held = heldout_blocks()
    dev = dev_blocks(cfg)
    nd = near_duplicate_ids() if near_dups is None else set(near_dups)
    exclude = set(exclude_ids)
    out, c = [], Counter()
    for r in (rows if rows is not None else iter_rows()):
        k = classify(r, held, dev)
        if k != split:
            c[f"split_{k}"] += 1
            continue
        if r.get("format") not in formats:
            c["other_format"] += 1
            continue
        if blocks is not None and r["block"] not in blocks:
            c["other_block"] += 1
            continue
        if r["id"] in nd:
            c["near_duplicate"] += 1
            continue
        if r["id"] in exclude:
            c["loss_set"] += 1
            continue
        c["kept"] += 1
        out.append(r)
    return Selection(out, c)


def _rank(seed, rid):
    return hashlib.sha256(f"{seed}|{rid}".encode()).hexdigest()


def sample_ids(rows, n, seed, fits=None):
    """A fixed sample of n rows: in the order of SHA-256(seed|id), the first n rows that `fits` (default: all). The
    sample depends only on the ids and the fit test, not on the file order."""
    out = []
    for r in sorted(rows, key=lambda r: _rank(seed, r["id"])):
        if len(out) >= n:
            break
        if fits is None or fits(r):
            out.append(r)
    return out


def loss_set_rows(name, encoder=None, rows=None, cfg=None, general_rows=None, seed=None):
    """The rows of one fixed loss set (config loss_sets): 'catalogue' (held-back F1 pieces of the training blocks),
    'catalogue_dev' (F1 pieces of the development blocks) or 'general' (rows of the general replay pool). Only rows
    that fit one sequence are drawn, so every row is measured whole."""
    cfg = cfg or TCFG
    n = cfg["loss_sets"][name]["rows"]
    seed = cfg["seed"] if seed is None else seed
    fits = (lambda r: encoder.fits(r)) if encoder is not None else None
    if name == "general":
        return sample_ids(general_rows or [], n, f"{seed}|general", fits)
    split = "train" if name == "catalogue" else "dev"
    sel = select_rows(["F1"], split=split, rows=rows, cfg=cfg)
    return sample_ids(sel.rows, n, f"{seed}|{name}", fits)


# ------------------------------------------------------------------------------------------------ groups (A5)
def expert_group(row, cfg=None):
    """A5 expert group of a training row (config a5.groups): by format, or for F1 by source family. Replay rows have
    no group (None): they are mixed into every expert's phase."""
    if "stream" in row and row["stream"] != "train":
        return None
    g = (cfg or TCFG)["a5"]["groups"]
    fmt = row.get("format")
    if fmt == "F1":
        for name, spec in g.items():
            if row.get("family") in (spec.get("f1_families") or []):
                return name
        return "knowledge"
    for name, spec in g.items():
        if fmt in (spec.get("formats") or []):
            return name
    raise ValueError(f"no A5 group for format {fmt}")


# ------------------------------------------------------------------------------------------------ encoding
def f6_history_messages(row):
    """An F6 row from git history ('Change request (commit message): ...' then 'Patch (...):' and the diff) as a chat
    row: the user turn holds the header and the change request, the assistant turn the patch."""
    text = row["text"]
    i = text.find("\nPatch (")
    if i < 0:
        raise ValueError(f"{row['id']}: no patch part")
    return [{"role": "user", "content": row["header"] + "\n\n" + text[:i].strip()},
            {"role": "assistant", "content": text[i + 1:]}]


def load_tokenizer(model_key=None, path=None):
    """The tokenizer as mlx_lm.load gives it (EOS ids from config.json), without loading any weights."""
    from mlx_lm.utils import load_tokenizer as _lt
    if path is None:
        from .common import MODELS
        man = json.loads((MODELS / "MODELS.json").read_text(encoding="utf-8"))
        path = man[model_key]["path"]
    conf = json.loads((Path(path) / "config.json").read_text(encoding="utf-8"))
    eos = conf.get("eos_token_id", (conf.get("text_config") or {}).get("eos_token_id"))
    return _lt(Path(path), eos_token_ids=eos)


def stage_seq(stage, cfg=None):
    """(seq_len, step_sequences) of a training stage: config/training.yaml stage_sequences over the defaults (Q95)."""
    c = cfg or TCFG
    o = (c.get("stage_sequences") or {}).get(stage) or {}
    return int(o.get("seq_len", c["seq_len"])), int(o.get("step_sequences", c["step_sequences"]))


class Encoder:
    """Rows to (ids, mask) for one model; see the module docstring for the two encodings."""

    def __init__(self, tokenizer, model_key, seq_len=None, cfg=None):
        self.cfg = cfg or TCFG
        self.wrapper = tokenizer
        self.tok = getattr(tokenizer, "_tokenizer", tokenizer)
        self.key = model_key
        self.seq_len = seq_len or self.cfg["seq_len"]
        self.L = self.seq_len + 1
        vocab = self.tok.get_vocab()
        eos = self.tok.eos_token_id
        self.doc_end = vocab["<|endoftext|>"] if "<|endoftext|>" in vocab else eos
        bos = self.tok.bos_token_id
        self.bos = bos if bos is not None and bos != self.doc_end else None
        self.pad = self.tok.pad_token_id if self.tok.pad_token_id is not None else self.doc_end
        ends = set(getattr(tokenizer, "eos_token_ids", None) or ([eos] if eos is not None else []))
        specials = {i for i, t in getattr(self.tok, "added_tokens_decoder", {}).items() if t.special}
        self.turn_end = ends | specials | {self.doc_end}
        self.stats = Counter()
        self._suffix = {}

    def enc(self, text):
        return self.tok.encode(text, add_special_tokens=False)

    # ---------------------------------------------------------------- plain
    def plain(self, row):
        """F1: one or more (ids, mask) windows."""
        head = self.enc(row["header"] + "\n")
        body = self.enc(row["text"])
        pre = ([self.bos] if self.bos is not None else []) + head
        if len(pre) > self.L // 2:
            raise ValueError(f"{row.get('id')}: header of {len(head)} tokens")
        ids = pre + body + [self.doc_end]
        if len(ids) <= self.L:
            return [(ids, [0] + [1] * (len(ids) - 1))]
        out, cap, i = [], self.L - len(pre), 0
        while i < len(body):
            part = body[i:i + cap]
            i += len(part)
            w = pre + part
            if i >= len(body):
                if len(w) < self.L:
                    w = w + [self.doc_end]
                else:                                      # the document end starts a last, short window
                    out.append((w, [0] + [1] * (len(w) - 1)))
                    w = pre + [self.doc_end]
            out.append((w, [0] + [1] * (len(w) - 1)))
        self.stats["plain_windows"] += len(out)
        self.stats["plain_split_rows"] += 1
        return out

    # ---------------------------------------------------------------- chat
    def _answer_frame(self, messages, system):
        """The template's text after an assistant answer (end of turn), and whether it keeps the answer verbatim."""
        frame = chat.render(self.wrapper, self.key, messages[:-1] + [{"role": "assistant", "content": SENTINEL}],
                            add_generation_prompt=False, system=system)
        i = frame.rfind(SENTINEL)
        if i < 0:
            raise ValueError("the chat template drops the assistant answer")
        return frame[:i], frame[i + len(SENTINEL):]

    def chat(self, messages, system=None):
        """(ids, mask) of a conversation whose last turn is the assistant answer to train on."""
        if not messages or messages[-1]["role"] != "assistant":
            raise ValueError("the last message must be the assistant turn to train on")
        answer = messages[-1]["content"]
        before, after = self._answer_frame(messages, system)
        full = chat.render(self.wrapper, self.key, messages, add_generation_prompt=False, system=system)
        # The trained text is the answer as the template writes it: verbatim, stripped, or (Qwen3, whose template
        # writes content.lstrip('\n')) without its leading newlines only (17 Dec 2026: 13 of 16,963 general replay
        # rows start with a newline and end with other whitespace, and stopped m1a's A3 data plan).
        text = next((t for t in (answer, answer.strip(), answer.lstrip("\n")) if full == before + t + after), None)
        if text is None:
            raise ValueError("the chat template changes the answer text")
        prompt = chat.render(self.wrapper, self.key, messages[:-1], add_generation_prompt=True, system=system)
        p, a, s = self.enc(prompt), self.enc(text), self.enc(after)
        k = next((j for j, t in enumerate(s) if t in self.turn_end), None)
        if k is None:
            raise ValueError("no end-of-turn token after the answer")
        ids = p + a + s
        mask = [0] * len(p) + [1] * (len(a) + k + 1) + [0] * (len(s) - k - 1)
        return ids, mask

    # ---------------------------------------------------------------- rows
    def is_chat(self, row):
        return "messages" in row or (row.get("format") == "F6" and self.cfg.get("f6_history_as_chat", True))

    def messages_of(self, row):
        return row["messages"] if "messages" in row else f6_history_messages(row)

    def row(self, row):
        """A training row to a list of (ids, mask); [] when a chat row does not fit one sequence (counted)."""
        if self.is_chat(row):
            ids, mask = self.chat(self.messages_of(row), row.get("system"))
            if len(ids) > self.L:
                self.stats["chat_too_long"] += 1
                return []
            return [(ids, mask)]
        if row.get("format") != "F1" or "text" not in row:
            raise ValueError(f"{row.get('id')}: format {row.get('format')} has no encoding")
        return self.plain(row)

    def fits(self, row):
        try:
            pieces = self.row(row)
        except ValueError:
            return False
        return len(pieces) == 1

    def n_tokens(self, row):
        return sum(len(ids) for ids, _ in self.row(row))


# ------------------------------------------------------------------------------------------------ packing
@dataclass
class Packed:
    ids: np.ndarray                  # (n, L) int32
    mask: np.ndarray                 # (n, L) uint8: mask[:, 0] is always 0
    streams: list                    # per sequence: Counter of positions per stream (train, self, general)
    groups: list                     # per sequence: the A5 group of its training rows (None for loss sets/replay)
    stats: dict = field(default_factory=dict)

    def __len__(self):
        return len(self.ids)

    def sha256(self):
        h = hashlib.sha256()
        h.update(np.ascontiguousarray(self.ids).tobytes())
        h.update(np.ascontiguousarray(self.mask).tobytes())
        return h.hexdigest()


def pack(items, L, pad_id, open_bins=None):
    """items: iterable of (ids, mask, stream). First-fit into the last `open_bins` open sequences of L tokens; a
    sequence leaves the window when a new one opens beyond it. Returns Packed (sequences in the order they closed,
    which follows the stream order)."""
    open_bins = open_bins or TCFG["packing"]["open_bins"]
    bins, done = [], []                               # bin: [ids, mask, Counter]
    n_items = used = 0
    for ids, mask, stream in items:
        if len(ids) > L:
            raise ValueError(f"an item of {len(ids)} tokens does not fit {L}")
        n_items += 1
        used += len(ids)
        for b in bins:
            if len(b[0]) + len(ids) <= L:
                b[0].extend(ids)
                b[1].extend(mask)
                b[2][stream] += len(ids)
                break
        else:
            bins.append([list(ids), list(mask), Counter({stream: len(ids)})])
            if len(bins) > open_bins:
                done.append(bins.pop(0))
    done.extend(bins)
    n = len(done)
    arr = np.full((n, L), pad_id, dtype=np.int32)
    msk = np.zeros((n, L), dtype=np.uint8)
    for i, (ids, mask, _) in enumerate(done):
        arr[i, :len(ids)] = ids
        msk[i, :len(mask)] = mask
        msk[i, 0] = 0
    stats = {"sequences": n, "items": n_items, "tokens": used, "fill": round(used / max(1, n * L), 4),
             "trained_targets": int(msk.sum())}
    return Packed(arr, msk, [b[2] for b in done], [None] * n, stats)


def encode_stream(encoder, mixed_rows, cache=None):
    """(ids, mask, stream) items of a mixed stream (harness/replay.py Mixed.rows: {"stream", "row"}), in order."""
    cache = {} if cache is None else cache
    for x in mixed_rows:
        r = x["row"]
        key = (x["stream"], r["id"])
        if key not in cache:
            cache[key] = encoder.row(r)
        for ids, mask in cache[key]:
            yield ids, mask, x["stream"]


def steps_of(packed, step_sequences=None):
    """Sequence indices of each optimizer step: consecutive groups of step_sequences (the last may be shorter)."""
    k = step_sequences or TCFG["step_sequences"]
    return [list(range(i, min(i + k, len(packed)))) for i in range(0, len(packed), k)]


def shuffled(rows, seed):
    rows = list(rows)
    random.Random(seed).shuffle(rows)
    return rows


def data_files_manifest():
    """Fingerprints of the inputs every selection depends on (no text)."""
    out = {}
    for name, p in (("training_data_manifest", DATA / "_meta" / "MANIFEST.json"), ("near_duplicates", NEAR_DUP),
                    ("training_yaml", KIT / "config" / "training.yaml"), ("sbbench_yaml", KIT / "config" / "sbbench.yaml"),
                    ("replay_lock", KIT / "config" / "replay_lock.json")):
        out[name] = sha256_file(p) if Path(p).exists() else None
    return out


def group_rows(rows, cfg=None):
    by = defaultdict(list)
    for r in rows:
        by[expert_group(r, cfg)].append(r)
    return by
