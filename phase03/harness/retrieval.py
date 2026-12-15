"""Retrieval over the training pieces for E5 (design 7.2 option O2 and 7.4; 80_experiments 10.7, set-up 3 "trained plus
retrieval only" and set-up 4 "trained plus registry, graph and retrieval"). CPU only: no model, no network.

- Keyword search: a BM25 index (Okapi BM25 with Lucene's idf; k1 and b in config/retrieval.yaml) over the pieces of
  ~/AIDSM-SWB1/training_data/<block>/<Sxx_family>/chunks.jsonl, written here in plain Python with numpy arrays (no
  search package). `Tokenizer` cuts text into \\w+ words, splits them at snake_case and camelCase boundaries
  (getUserName and get_user_name both give get, user, name), lower-cases them, keeps the joined identifier as one more
  term (getusername), drops English stop words and terms shorter than 2 or longer than 40 characters, and folds simple
  plurals (invoices -> invoice), so that business words and code words meet.
- Vector search: pluggable. An embedder is a callable that turns a list of texts into vectors (or an object with
  embed_documents(texts) and embed_queries(texts), for models that prefix queries), with a `name`. None, the default,
  means BM25 only. With an embedder, the piece vectors are computed once (Index.embed) and stored beside the index;
  a query is compared by cosine similarity. The model is not chosen yet (runbook Q83).
- Fusion: reciprocal rank fusion, score = sum over the rankings of 1 / (60 + rank), each ranking cut at `depth`.
- retrieve(query, k=8, budget_tokens=...) returns the top pieces with block, family and id (and header, text, ranks),
  cut to a budget of estimated tokens (characters / 4; by default every piece gets a fair share, see fit_budget);
  render_context() turns them into the delimited prompt block.

What goes into the index (QUESTION FOR STEPHANE):
- default: the pieces of every block, held-out blocks included, because at test time retrieval may read any block's
  documentation, just as the registry holds the held-out block cards;
- option: exclude the held-out blocks (include_heldout=False, index variant "noheldout"): rows whose split mark is
  "heldout" are left out.
Either way the index holds what chunks.jsonl holds: the training pieces that P8 decontamination left out
(training_data/_meta/decontaminated.jsonl) are not in it, although the registry's `pieces` table still has them.
Indexed per piece: the block id, the header (block name, one-line, path, kind) and the text.

Storage, in the work root only: ~/AIDSM-SWB1/retrieval/<variant>-<key>/ holds manifest.json (the SHA-256 of every
source chunk file, the settings, counts, and the SHA-256 of every index file), docs.jsonl (per piece: id, block, family,
kind, split, path and where its line sits in its chunk file; no text), vocab.txt, and the postings as .npy arrays. The
key hashes the source files and the index settings, so a rebuilt training set gets a new folder and no index is ever
overwritten (rule 8). Piece text is read from the chunk files when a piece is retrieved, after the manifest's hashes
have been checked against the files on disk.

Deterministic: files are read in sorted order, the vocabulary is sorted, scores are summed in a fixed term order, and
ties are broken by rank and then by piece order.

The repository is public: this module holds no piece text and no name from the private catalogue.
"""
import hashlib
import json
import math
import os
import re
import time
from array import array
from collections import Counter
from pathlib import Path

import numpy as np
import yaml

KIT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((KIT / "config" / "retrieval.yaml").read_text(encoding="utf-8"))
SOURCE = Path(CFG["source"]).expanduser()
INDEX_ROOT = Path(CFG["index_root"]).expanduser()
FORMAT = "aidsm-retrieval-1"
TOKENIZER_VERSION = "rtok-1"     # part of the index key: change it whenever the term rules below change
INDEX_FILES = ("docs.jsonl", "vocab.txt", "doc_len.npy", "offsets.npy", "postings_doc.npy", "postings_tf.npy")


class StaleIndex(RuntimeError):
    """The index no longer matches its source chunk files (or its own files changed): rebuild it."""


# ============================================================================================ terms

STOPWORDS = frozenset(
    "a about above after again against all am an and any are as at be because been before being below between both "
    "but by can could did do does doing down during each few for from further had has have having he her here hers "
    "herself him himself his how i if in into is it its itself just me more most my myself no nor not now of off on "
    "once only or other our ours ourselves out over own same she should so some such than that the their theirs them "
    "themselves then there these they this those through to too under until up very was we were what when where which "
    "while who whom why will with would you your yours yourself yourselves".split())

_UP, _LO = "A-ZÀ-ÖØ-Þ", "a-zß-öø-ÿ"           # Latin-1 letters, so that Dutch and French words split like English
WORD_RX = re.compile(r"\w+")
# Inside a word: an upper-case run not followed by lower case (HTTP in HTTPServer), a capitalised or lower-case run,
# a digit run, or a run of other letters (scripts without case). "_" matches none of them, so snake_case splits.
PART_RX = re.compile(rf"[{_UP}]+(?![{_LO}])|[{_UP}]?[{_LO}]+|\d+|[^\W\d_]+")


def fold_plural(t):
    """invoices -> invoice, entries -> entry; class, status and analysis stay."""
    if len(t) > 4 and t.endswith("ies"):
        return t[:-3] + "y"
    if len(t) > 3 and t.endswith("s") and not t.endswith(("ss", "us", "is")) and not t[-2].isdigit():
        return t[:-1]
    return t


class Tokenizer:
    """Text -> list of terms (see the module docstring). The same settings must be used to build and to query."""

    def __init__(self, min_len=2, max_len=40, stopwords=True, fold_plurals=True, compounds=True, cache_size=2_000_000):
        self.min_len, self.max_len = min_len, max_len
        self.stopwords, self.fold_plurals, self.compounds = stopwords, fold_plurals, compounds
        self.cache_size = cache_size
        self._cache = {}

    def settings(self):
        return {"min_len": self.min_len, "max_len": self.max_len, "stopwords": self.stopwords,
                "fold_plurals": self.fold_plurals, "compounds": self.compounds}

    def _term(self, t):
        if len(t) < self.min_len or len(t) > self.max_len or (self.stopwords and t in STOPWORDS):
            return None
        return fold_plural(t) if self.fold_plurals else t

    def split_word(self, word):
        parts = [p.lower() for p in PART_RX.findall(word)]
        terms = [t for t in map(self._term, parts) if t]
        if self.compounds and len(parts) > 1:
            c = self._term("".join(parts))
            if c and c not in terms:
                terms.append(c)
        return tuple(terms)

    def __call__(self, text):
        out, cache = [], self._cache
        for w in WORD_RX.findall(text or ""):
            t = cache.get(w)
            if t is None:
                t = self.split_word(w)
                if len(cache) < self.cache_size:
                    cache[w] = t
            out.extend(t)
        return out


def est_tokens(text):
    """Estimated tokens: characters / 4, rounded up (the training data's `tokens` field rounds down)."""
    return (len(text) + 3) // 4


# ============================================================================================ building the index

def _sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _sha_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def source_files(source=None):
    return sorted(Path(source or SOURCE).glob("*/S*/chunks.jsonl"))


def variant_name(include_heldout):
    return "all" if include_heldout else "noheldout"


def index_settings(include_heldout=None, families=None, tokenizer=None):
    tk = Tokenizer(**dict(CFG["tokenizer"], **(tokenizer or {}))).settings()
    fams = CFG["families"] if families is None else families
    return {"format": FORMAT, "tokenizer_version": TOKENIZER_VERSION, "tokenizer": tk,
            "include_heldout": bool(CFG["include_heldout"] if include_heldout is None else include_heldout),
            "families": sorted(fams) if fams else None, "fields": "block id, header, text"}


def index_key(file_hashes, settings):
    return _sha_bytes(json.dumps({"files": file_hashes, "settings": settings}, sort_keys=True).encode())


def _hashes(source, files):
    return [[str(p.relative_to(source)), _sha_file(p)] for p in files]


def find_index(include_heldout=None, families=None, tokenizer=None, source=None, root=None):
    """The index folder that matches the current chunk files and settings, or FileNotFoundError."""
    source, root = Path(source or SOURCE), Path(root or INDEX_ROOT)
    settings = index_settings(include_heldout, families, tokenizer)
    files = source_files(source)
    if not files:
        raise FileNotFoundError(f"no chunk files under {source}")
    key = index_key(_hashes(source, files), settings)
    path = root / f"{variant_name(settings['include_heldout'])}-{key[:12]}"
    if not (path / "manifest.json").exists():
        raise FileNotFoundError(f"no retrieval index for the current training data and settings ({path.name}); "
                                "build it with scripts/retrieval_build.py")
    return path


def build_index(source=None, root=None, include_heldout=None, families=None, tokenizer=None, log=None):
    """Build the BM25 index of the chunk files under `source` into root/<variant>-<key>/ and return its manifest.
    An index that already exists for the same files and settings is not rebuilt (manifest["built"] is False)."""
    t0 = time.time()
    source, root = Path(source or SOURCE), Path(root or INDEX_ROOT)
    settings = index_settings(include_heldout, families, tokenizer)
    files = source_files(source)
    if not files:
        raise FileNotFoundError(f"no chunk files under {source}")
    hashes = _hashes(source, files)
    key = index_key(hashes, settings)
    out = root / f"{variant_name(settings['include_heldout'])}-{key[:12]}"
    if (out / "manifest.json").exists():
        man = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
        return dict(man, built=False, path=str(out))
    tok = Tokenizer(**settings["tokenizer"])
    fams = set(settings["families"]) if settings["families"] else None
    docs, vocab = [], {}
    p_term, p_doc, p_tf, doc_len = array("i"), array("i"), array("i"), array("i")
    assert p_term.itemsize == 4
    left_out, est_total, fam_counts = Counter(), 0, Counter()
    for fi, path in enumerate(files):
        data = path.read_bytes()
        if _sha_bytes(data) != hashes[fi][1]:
            raise StaleIndex(f"{hashes[fi][0]} changed during the build")
        off = 0
        for line in data.split(b"\n"):
            n = len(line)
            if line.strip():
                r = json.loads(line)
                if fams is not None and r.get("family") not in fams:
                    left_out["family"] += 1
                elif not settings["include_heldout"] and r.get("split") == "heldout":
                    left_out["heldout"] += 1
                else:
                    d = len(docs)
                    terms = tok(f"{r['block']}\n{r.get('header') or ''}\n{r.get('text') or ''}")
                    for t, tf in Counter(terms).items():
                        tid = vocab.get(t)
                        if tid is None:
                            tid = vocab[t] = len(vocab)
                        p_term.append(tid)
                        p_doc.append(d)
                        p_tf.append(tf)
                    doc_len.append(len(terms))
                    est_total += int(r.get("tokens") or 0)
                    fam_counts[r.get("family")] += 1
                    docs.append({"i": d, "id": r["id"], "block": r["block"], "family": r.get("family"),
                                 "kind": r.get("kind"), "split": r.get("split"),
                                 "path": (r.get("source") or {}).get("path"), "tokens": r.get("tokens"),
                                 "file": fi, "offset": off, "length": n})
            off += n + 1
        if log:
            log(f"{fi + 1}/{len(files)} files, {len(docs)} pieces, {len(vocab)} terms")
    terms = sorted(vocab)
    remap = np.empty(len(vocab), dtype=np.int32)
    remap[np.fromiter((vocab[t] for t in terms), dtype=np.int64, count=len(terms))] = np.arange(len(terms),
                                                                                              dtype=np.int32)
    pt = remap[np.frombuffer(p_term, dtype=np.int32)] if len(p_term) else np.empty(0, dtype=np.int32)
    pd = np.frombuffer(p_doc, dtype=np.int32) if len(p_doc) else np.empty(0, dtype=np.int32)
    ptf = np.frombuffer(p_tf, dtype=np.int32) if len(p_tf) else np.empty(0, dtype=np.int32)
    order = np.lexsort((pd, pt))
    pt, pd, ptf = pt[order], pd[order], ptf[order]
    offsets = np.zeros(len(terms) + 1, dtype=np.int64)
    offsets[1:] = np.cumsum(np.bincount(pt, minlength=len(terms)))
    root.mkdir(parents=True, exist_ok=True)
    tmp = root / f".{out.name}.building-{os.getpid()}-{time.strftime('%Y%m%d-%H%M%S')}"
    tmp.mkdir()
    with open(tmp / "docs.jsonl", "w", encoding="utf-8") as f:
        for d in docs:
            f.write(json.dumps(d, sort_keys=True, ensure_ascii=False) + "\n")
    (tmp / "vocab.txt").write_text("".join(t + "\n" for t in terms), encoding="utf-8")
    np.save(tmp / "doc_len.npy", np.frombuffer(doc_len, dtype=np.int32) if len(doc_len) else np.empty(0, np.int32))
    np.save(tmp / "offsets.npy", offsets)
    np.save(tmp / "postings_doc.npy", np.ascontiguousarray(pd))
    np.save(tmp / "postings_tf.npy", np.ascontiguousarray(ptf))
    blocks = sorted({d["block"] for d in docs})
    held = sorted({d["block"] for d in docs if d["split"] == "heldout"})
    man = {"format": FORMAT, "key": key, "variant": variant_name(settings["include_heldout"]),
           "made": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "source": str(source), "settings": settings,
           "files": hashes,
           "counts": {"pieces": len(docs), "blocks": len(blocks), "heldout_blocks": len(held),
                      "heldout_pieces": sum(1 for d in docs if d["split"] == "heldout"),
                      "families": dict(sorted(fam_counts.items())), "left_out": dict(left_out),
                      "terms": len(terms), "postings": int(len(pd)), "index_terms": int(sum(doc_len)),
                      "est_tokens": est_total, "source_files": len(files),
                      "source_bytes": sum(p.stat().st_size for p in files)},
           "blocks": blocks, "heldout_blocks": held,
           "outputs": {f: _sha_file(tmp / f) for f in INDEX_FILES},
           "build_seconds": round(time.time() - t0, 1)}
    (tmp / "manifest.json").write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.rename(tmp, out)
    return dict(man, built=True, path=str(out))


# ============================================================================================ embedders

def embedder_name(embedder):
    name = getattr(embedder, "name", None) or getattr(embedder, "__name__", None)
    if not name or name == "<lambda>":
        raise ValueError("an embedder needs a `name` (it names the stored piece vectors)")
    return str(name)


def _safe(name):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def embed_texts(embedder, texts, kind):
    """Unit-length float32 vectors for texts; kind is "query" or "document"."""
    fn = getattr(embedder, "embed_queries" if kind == "query" else "embed_documents", None)
    vecs = np.asarray(fn(list(texts)) if fn else embedder(list(texts)), dtype=np.float32)
    if vecs.ndim != 2 or len(vecs) != len(texts):
        raise ValueError(f"the embedder returned shape {vecs.shape} for {len(texts)} texts")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    return vecs / np.where(norms > 0, norms, 1.0)


def doc_text(row, max_chars=None):
    """What the embedder reads of a piece: block id, header and text, cut to max_chars."""
    s = f"{row['block']}\n{row.get('header') or ''}\n{row.get('text') or ''}"
    m = CFG["embed_max_chars"] if max_chars is None else max_chars
    return s[:m] if m else s


# ============================================================================================ the index

def _rank(scores, depth=None, positive=True):
    """Piece numbers by descending score (ties: lower piece number first); only scores > 0 when `positive`."""
    cand = np.flatnonzero(scores > 0) if positive else np.arange(len(scores))
    order = cand[np.lexsort((cand, -scores[cand]))]
    return order[:depth] if depth else order


class Index:
    """A built index (read-only), with the piece text read from the chunk files on demand."""

    def __init__(self, path, verify=True):
        self.path = Path(path)
        self.manifest = json.loads((self.path / "manifest.json").read_text(encoding="utf-8"))
        if self.manifest.get("format") != FORMAT:
            raise ValueError(f"{self.path}: not a {FORMAT} index")
        self.source = Path(self.manifest["source"])
        self.files = [self.source / rel for rel, _ in self.manifest["files"]]
        if verify:
            self.verify()
        self.docs = [json.loads(x) for x in (self.path / "docs.jsonl").read_text(encoding="utf-8").split("\n")
                     if x.strip()]
        terms = (self.path / "vocab.txt").read_text(encoding="utf-8").split("\n")[:-1]
        self.vocab = {t: i for i, t in enumerate(terms)}
        self.doc_len = np.load(self.path / "doc_len.npy")
        self.offsets = np.load(self.path / "offsets.npy")
        self.p_doc = np.load(self.path / "postings_doc.npy")
        self.p_tf = np.load(self.path / "postings_tf.npy")
        self.n = len(self.docs)
        self.avgdl = float(self.doc_len.mean()) if self.n else 0.0
        self.tokenizer = Tokenizer(**self.manifest["settings"]["tokenizer"])
        self._norm = {}
        self._vectors = {}

    @property
    def key(self):
        return self.manifest["key"]

    def verify(self):
        """The source chunk files and the index files are as the manifest recorded them, or StaleIndex."""
        for (rel, sha), p in zip(self.manifest["files"], self.files):
            if not p.exists() or _sha_file(p) != sha:
                raise StaleIndex(f"source {rel} changed or is missing since the index was built; rebuild it")
        for f, sha in self.manifest["outputs"].items():
            if _sha_file(self.path / f) != sha:
                raise StaleIndex(f"index file {f} changed since the build")

    def bm25(self, terms, k1, b):
        """BM25 score of every piece for a query given as terms (repeated terms count again)."""
        scores = np.zeros(self.n, dtype=np.float64)
        if not self.n or not terms:
            return scores
        norm = self._norm.get((k1, b))
        if norm is None:
            norm = self._norm[(k1, b)] = k1 * (1.0 - b + b * self.doc_len.astype(np.float64) / self.avgdl)
        for t, q in sorted(Counter(terms).items()):
            i = self.vocab.get(t)
            if i is None:
                continue
            lo, hi = int(self.offsets[i]), int(self.offsets[i + 1])
            d = self.p_doc[lo:hi]
            tf = self.p_tf[lo:hi].astype(np.float64)
            df = hi - lo
            idf = math.log(1.0 + (self.n - df + 0.5) / (df + 0.5))
            scores[d] += q * idf * tf * (k1 + 1.0) / (tf + norm[d])
        return scores

    def row(self, i):
        """The full chunk row of piece i, read from its chunk file."""
        d = self.docs[i]
        with open(self.files[d["file"]], "rb") as f:
            f.seek(d["offset"])
            raw = f.read(d["length"])
        r = json.loads(raw)
        if r.get("id") != d["id"]:
            raise StaleIndex(f"piece {i} is no longer where the index put it; rebuild the index")
        return r

    # ---------------------------------------------------------------------------------------- vectors

    def dense_path(self, name):
        return self.path / "dense" / f"{_safe(name)}.npy"

    def vectors(self, name):
        if name not in self._vectors:
            p = self.dense_path(name)
            if not p.exists():
                return None
            meta = json.loads(p.with_suffix(".json").read_text(encoding="utf-8"))
            if meta.get("index_key") != self.key or _sha_file(p) != meta.get("sha256"):
                raise StaleIndex(f"stored vectors {p.name} do not belong to this index")
            self._vectors[name] = np.load(p)
        return self._vectors[name]

    def embed(self, embedder, batch=64, max_chars=None, log=None):
        """Compute and store the piece vectors of `embedder` (once; existing vectors are kept, never overwritten)."""
        name = embedder_name(embedder)
        have = self.vectors(name)
        if have is not None:
            return have
        out = []
        for s in range(0, self.n, batch):
            texts = [doc_text(self.row(i), max_chars) for i in range(s, min(s + batch, self.n))]
            out.append(embed_texts(embedder, texts, "document"))
            if log:
                log(f"embedded {min(s + batch, self.n)}/{self.n} pieces")
        vecs = np.vstack(out) if out else np.zeros((0, 0), dtype=np.float32)
        p = self.dense_path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp.npy")
        np.save(tmp, vecs)
        os.rename(tmp, p)
        p.with_suffix(".json").write_text(json.dumps(
            {"embedder": name, "index_key": self.key, "n": int(vecs.shape[0]),
             "dim": int(vecs.shape[1]) if vecs.ndim == 2 else 0, "max_chars": max_chars or CFG["embed_max_chars"],
             "sha256": _sha_file(p), "made": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, indent=1) + "\n",
            encoding="utf-8")
        self._vectors[name] = vecs
        return vecs


# ============================================================================================ fusion and retrieval

def rrf(rankings, k=60, depth=None):
    """Reciprocal rank fusion: items by descending sum of 1 / (k + rank) (rank from 1); ties by best rank, then id."""
    score, best = {}, {}
    for ranking in rankings:
        for r, d in enumerate(list(ranking)[:depth] if depth else ranking, 1):
            d = int(d)
            score[d] = score.get(d, 0.0) + 1.0 / (k + r)
            best[d] = min(best.get(d, r), r)
    return sorted(score, key=lambda d: (-score[d], best[d], d)), score


CONTEXT_OPEN = ("=== CATALOGUE PIECES: found by a search of the catalogue for this task. Use what helps; they may be "
                "incomplete or off the point. ===")
CONTEXT_CLOSE = "=== END OF CATALOGUE PIECES ==="
NO_PIECES = "(the search found no pieces)"
CUT_NOTE = "\n[... the rest of this piece is cut to fit the context]"


def render_piece(p, n):
    return f"--- piece {n}: block {p['block']} ---\n{p.get('header') or ''}\n{p.get('text') or ''}"


def render_context(pieces):
    """The delimited context block a prompt gets (an empty block says that nothing was found)."""
    body = [render_piece(p, i) for i, p in enumerate(pieces, 1)] or [NO_PIECES]
    return "\n".join([CONTEXT_OPEN, *body, CONTEXT_CLOSE])


def _cut(p, n, room, count):
    """The piece with its text cut so that it costs at most `room`, or None when not even its header fits."""
    text = p.get("text") or ""
    full = count("\n" + render_piece(p, n))
    est = len(text) - 4 * (full - room) - len(CUT_NOTE) - 8
    while est > 0:
        j = text.rfind("\n", 0, est)
        cut = j if j > est // 2 else est
        q = dict(p, text=text[:cut] + CUT_NOTE, truncated=True)
        if count("\n" + render_piece(q, n)) <= room:
            return q
        est = int(est * 0.9) - 1
    return None


def fit_budget(pieces, budget_tokens, count=est_tokens, min_piece_tokens=None, fit=None):
    """The pieces cut so that the whole rendered block costs at most `budget_tokens` (None: no cut). Rank order is kept.
    fit "share" (default): every piece gets an equal share of the budget, and what short pieces leave is shared among
    the longer ones (water-filling), so all k pieces are shown, each long one cut to its share; when the share would
    fall below `min_piece_tokens`, the lowest-ranked pieces are dropped first.
    fit "rank": whole pieces in rank order; the first that does not fit is cut to the room left (if that is at least
    `min_piece_tokens`) and the pieces after it are dropped."""
    min_piece = CFG["min_piece_tokens"] if min_piece_tokens is None else min_piece_tokens
    fit = fit or CFG.get("budget_fit", "share")
    out = []
    if budget_tokens is None:
        for i, p in enumerate(pieces, 1):
            out.append(dict(p, tokens=count("\n" + render_piece(p, i)), truncated=False))
        return out
    room = budget_tokens - count(CONTEXT_OPEN + "\n" + CONTEXT_CLOSE)     # the frame; each piece adds "\n" + piece
    if fit == "share":
        return _fit_share(list(pieces), room, count, min_piece)
    if fit != "rank":
        raise ValueError(f"budget fit {fit!r}: share or rank")
    for p in pieces:
        n = len(out) + 1
        cost = count("\n" + render_piece(p, n))
        if cost <= room:
            out.append(dict(p, tokens=cost, truncated=False))
            room -= cost
            continue
        if room >= min_piece:
            q = _cut(p, n, room, count)
            if q is not None:
                out.append(dict(q, tokens=count("\n" + render_piece(q, n))))
        break
    return out


def _fit_share(ps, room, count, min_piece):
    costs = [count("\n" + render_piece(p, i)) for i, p in enumerate(ps, 1)]
    while ps and sum(costs) > room and room // len(ps) < min_piece:     # too many pieces for a useful share each
        ps.pop()
        costs.pop()
    if not ps:
        return []
    cap = None
    if sum(costs) > room:                              # water-filling: the largest cap with sum(min(cost, cap)) <= room
        n, left = len(costs), room
        for c in sorted(costs):
            if c * n <= left:
                left -= c
                n -= 1
            else:
                cap = left // n
                break
    out = []
    for p, c in zip(ps, costs):
        n = len(out) + 1
        if cap is None or c <= cap:
            out.append(dict(p, tokens=count("\n" + render_piece(p, n)), truncated=False))
            continue
        q = _cut(p, n, cap, count)
        if q is not None:                              # None: not even the header fits the share; left out
            out.append(dict(q, tokens=count("\n" + render_piece(q, n))))
    return out


class Retriever:
    """BM25 over an Index, fused with cosine search when an embedder is given."""

    def __init__(self, index, embedder=None, k1=None, b=None, rrf_k=None, depth=None, count_tokens=est_tokens):
        self.index = index
        self.embedder = embedder
        self.k1 = CFG["bm25"]["k1"] if k1 is None else k1
        self.b = CFG["bm25"]["b"] if b is None else b
        self.rrf_k = CFG["fusion"]["k"] if rrf_k is None else rrf_k
        self.depth = CFG["fusion"]["depth"] if depth is None else depth
        self.count_tokens = count_tokens
        self.vecs = None
        if embedder is not None:
            self.vecs = index.vectors(embedder_name(embedder))
            if self.vecs is None:
                raise ValueError(f"no stored piece vectors for embedder {embedder_name(embedder)!r}: "
                                 "run Index.embed(embedder) first")

    @classmethod
    def load(cls, include_heldout=None, embedder=None, source=None, root=None, verify=True, **kw):
        """The index for the current training data and config/retrieval.yaml settings."""
        path = find_index(include_heldout, source=source, root=root)
        return cls(Index(path, verify=verify), embedder=embedder, **kw)

    def describe(self):
        m = self.index.manifest
        return {"index": self.index.path.name, "index_key": m["key"], "pieces": m["counts"]["pieces"],
                "include_heldout": m["settings"]["include_heldout"], "families": m["settings"]["families"],
                "embedder": embedder_name(self.embedder) if self.embedder is not None else None,
                "k1": self.k1, "b": self.b, "fusion": "rrf" if self.embedder is not None else "none (BM25 only)",
                "rrf_k": self.rrf_k, "depth": self.depth, "budget_fit": CFG.get("budget_fit", "share"),
                "min_piece_tokens": CFG["min_piece_tokens"], "token_estimate": "characters / 4"}

    def search(self, query, k=None):
        """[(piece number, {bm25_rank, bm25_score, dense_rank, dense_score, fused}), ...] for the top k."""
        k = CFG["k"] if k is None else k
        bm_scores = self.index.bm25(self.index.tokenizer(query), self.k1, self.b)
        bm = _rank(bm_scores, self.depth)
        info = {int(d): {"bm25_rank": r, "bm25_score": round(float(bm_scores[d]), 6)} for r, d in enumerate(bm, 1)}
        if self.vecs is None:
            return [(int(d), info[int(d)]) for d in bm[:k]]
        q = embed_texts(self.embedder, [query], "query")[0]
        sims = self.vecs @ q if len(self.vecs) else np.zeros(0, dtype=np.float32)
        dense = _rank(sims.astype(np.float64), self.depth, positive=False)
        for r, d in enumerate(dense, 1):
            info.setdefault(int(d), {}).update(dense_rank=r, dense_score=round(float(sims[d]), 6))
        order, fused = rrf([bm, dense], self.rrf_k)
        return [(d, dict(info[d], fused=round(fused[d], 8))) for d in order[:k]]

    def retrieve(self, query, k=None, budget_tokens=None, min_piece_tokens=None):
        """The top-k pieces for a query, cut to `budget_tokens` (None: no cut). Each piece: rank, id, block, family,
        kind, split, path, header, text, the ranks and scores, tokens (its cost in the block) and truncated."""
        out = []
        for rank, (i, info) in enumerate(self.search(query, k), 1):
            r = self.index.row(i)
            out.append({"rank": rank, "id": r["id"], "block": r["block"], "family": r.get("family"),
                        "kind": r.get("kind"), "split": r.get("split"), "path": (r.get("source") or {}).get("path"),
                        "header": r.get("header") or "", "text": r.get("text") or "",
                        "bm25_rank": info.get("bm25_rank"), "bm25_score": info.get("bm25_score"),
                        "dense_rank": info.get("dense_rank"), "dense_score": info.get("dense_score"),
                        "fused": info.get("fused")})
        return fit_budget(out, budget_tokens, self.count_tokens, min_piece_tokens)


META_KEYS = ("rank", "id", "block", "family", "kind", "split", "bm25_rank", "dense_rank", "tokens", "truncated")


def piece_meta(p):
    """A retrieved piece without its text, for run records (work root) and audits."""
    return {k: p.get(k) for k in META_KEYS}


def budget_for(model_key):
    b = CFG["budget_tokens"]
    return b.get(model_key, b["default"])


_DEFAULT = {}


def default_retriever(include_heldout=None):
    """The configured index (BM25 only until an embedder is named), loaded once per process."""
    key = CFG["include_heldout"] if include_heldout is None else include_heldout
    if key not in _DEFAULT:
        _DEFAULT[key] = Retriever.load(include_heldout=key)
    return _DEFAULT[key]


def retrieve(query, k=None, budget_tokens=None, retriever=None):
    """Top-k pieces for a query from the configured index (see Retriever.retrieve)."""
    return (retriever or default_retriever()).retrieve(query, k=k, budget_tokens=budget_tokens)
