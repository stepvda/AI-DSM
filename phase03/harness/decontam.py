"""Word n-gram overlap between training text and test texts: the shared method of the P8 decontamination scripts
(design 6.2 step P8; scripts/retention_decontam.py, scripts/decontaminate.py). CPU only (numpy), no model, no network.

The method is the one fixed for the retention spot tests in E1 (config/retention.yaml, `decontamination`):
- a text is lower-cased and cut into \\w+ tokens (Unicode);
- every token gets a 64-bit id (the first 8 bytes of its BLAKE2b digest), every window of n token ids a 64-bit
  polynomial hash (uint64 arithmetic wraps, which is intended);
- a test text of at least n tokens is indexed by all its n-grams; a shorter one of at least `min_tokens` tokens is
  indexed as one whole token sequence (it matches only where it occurs complete); shorter texts are unchecked,
  because a match would not tell contamination from chance;
- every hash hit is confirmed by comparing the token ids of both windows, so a hash collision never counts.

Two ways to read an index:
- `Index.matches(arr)`: every confirmed (test text, start in the test text, position in the piece) occurrence, in
  the order of the original retention script (used by it, unchanged in output);
- `Index.scan(arr)`: vectorised measures for one training piece: the piece's tokens covered by any test n-gram, and
  per test text the test tokens covered by n-grams found in the piece. N-grams that occur more than `max_occurrences`
  times in the index (boilerplate repeated across many test texts, e.g. a licence header in every file of a held-out
  block) still count for the piece's coverage but are not attributed to individual test texts.

Nothing here reads or writes files except through the callers; this module holds no test or training text.
"""
import hashlib
import re
from dataclasses import dataclass, field

import numpy as np

TOKEN = re.compile(r"\w+")
BASE = np.uint64(0x9E3779B97F4A7C15)
_IDS = {}


def tokens(text):
    return TOKEN.findall(text.lower())


def ids(toks):
    """64-bit id of every token (first 8 bytes of its BLAKE2b digest), cached."""
    get = _IDS.get
    vals = [get(t) for t in toks]
    for i, v in enumerate(vals):
        if v is None:
            vals[i] = _IDS[toks[i]] = int.from_bytes(hashlib.blake2b(toks[i].encode("utf-8"), digest_size=8).digest(),
                                                     "little")
    return np.array(vals, dtype=np.uint64)


def member(h, keys):
    """Positions of h whose value is in the sorted array keys."""
    if not len(h) or not len(keys):
        return []
    i = np.minimum(np.searchsorted(keys, h), len(keys) - 1)
    return np.nonzero(keys[i] == h)[0].tolist()


def ngram_hashes(a, n):
    """Polynomial hash of every window of n token ids (uint64 arithmetic wraps, which is what we want)."""
    if len(a) < n:
        return np.empty(0, dtype=np.uint64)
    h = np.zeros(len(a) - n + 1, dtype=np.uint64)
    with np.errstate(over="ignore"):
        for k in range(n):
            h = h * BASE + a[k:len(a) - n + 1 + k]
    return h


def _hashes(arr, n, cache):
    if cache is None:
        return ngram_hashes(arr, n)
    if n not in cache:
        cache[n] = ngram_hashes(arr, n)
    return cache[n]


def union_length(starts, width):
    """Number of positions covered by the windows [s, s + width) for the given starts."""
    s = np.unique(np.asarray(starts, dtype=np.int64))
    if not len(s):
        return 0
    return int(np.minimum(np.diff(s), width).sum()) + width


def covered_mask(length, starts, widths):
    """Boolean mask of the positions 0..length-1 covered by the windows [start, start + width)."""
    d = np.zeros(length + 1, dtype=np.int64)
    if len(starts):
        s = np.asarray(starts, dtype=np.int64)
        np.add.at(d, s, 1)
        np.add.at(d, np.minimum(s + np.asarray(widths, dtype=np.int64), length), -1)
    return np.cumsum(d[:length]) > 0


@dataclass
class Scan:
    """What one training piece shares with an index (all counts in tokens of the \\w+ tokenisation)."""
    tokens: int                                   # tokens of the piece
    covered: int = 0                              # piece tokens covered by a confirmed n-gram or whole short text
    ngrams: int = 0                               # piece positions where a confirmed test n-gram starts
    common: int = 0                               # of those, n-grams too frequent in the index to attribute
    entries: dict = field(default_factory=dict)   # test text -> test tokens covered by what the piece holds
    first: dict = field(default_factory=dict)     # test text -> (first piece position of a match, width)

    @property
    def any(self):
        return bool(self.ngrams or self.entries)


class Index:
    """The n-grams of a list of test texts (each a list of tokens), as sorted numpy arrays."""

    def __init__(self, texts, n, min_tokens):
        self.n, self.min_tokens = n, min_tokens
        self.lengths = np.array([len(t) for t in texts], dtype=np.int64)
        parts, hs, es, ss = [], [], [], []
        short = {}                                 # length -> {hash: [text, ...]} (insertion order kept)
        for e, toks in enumerate(texts):
            a = ids(toks)
            parts.append(a)
            if len(toks) >= n:
                h = ngram_hashes(a, n)
                hs.append(h)
                es.append(np.full(len(h), e, dtype=np.int64))
                ss.append(np.arange(len(h), dtype=np.int64))
            elif len(toks) >= min_tokens:
                short.setdefault(len(toks), {}).setdefault(int(ngram_hashes(a, len(toks))[0]), []).append(e)
        self.off = np.zeros(len(texts) + 1, dtype=np.int64)
        if texts:
            self.off[1:] = np.cumsum(self.lengths)
        self.tok = np.concatenate(parts) if parts else np.empty(0, dtype=np.uint64)
        H = np.concatenate(hs) if hs else np.empty(0, dtype=np.uint64)
        E = np.concatenate(es) if es else np.empty(0, dtype=np.int64)
        S = np.concatenate(ss) if ss else np.empty(0, dtype=np.int64)
        order = np.argsort(H, kind="stable")       # equal hashes keep the (text, start) order of the texts
        self.H, self.E, self.S = H[order], E[order], S[order]
        self.keys, self.first, self.count = np.unique(self.H, return_index=True, return_counts=True)
        self.short = {L: (np.array(sorted(d), dtype=np.uint64), d) for L, d in short.items()}
        self.kind = np.where(self.lengths >= n, "ngram", np.where(self.lengths >= min_tokens, "whole", "unchecked"))

    def __len__(self):
        return len(self.lengths)

    @property
    def distinct_ngrams(self):
        return len(self.keys)

    def _same(self, test_starts, arr, piece_starts, width):
        """Row-wise: is the test window at test_starts equal to the piece window at piece_starts?"""
        if not len(test_starts):
            return np.zeros(0, dtype=bool)
        r = np.arange(width, dtype=np.int64)
        out = np.empty(len(test_starts), dtype=bool)
        step = max(1, 1_000_000 // width)
        for i in range(0, len(test_starts), step):
            t = self.tok[test_starts[i:i + step, None] + r]
            p = arr[piece_starts[i:i + step, None] + r]
            out[i:i + step] = (t == p).all(axis=1)
        return out

    def matches(self, arr):
        """Every confirmed occurrence as (test text, start in it, piece position); start -1 = whole short text."""
        n, out = self.n, []
        h = ngram_hashes(arr, n)
        if len(h):
            for pos in member(h, self.keys):
                k = int(np.searchsorted(self.keys, h[pos]))
                window = arr[pos:pos + n]
                for j in range(int(self.first[k]), int(self.first[k] + self.count[k])):
                    e, s = int(self.E[j]), int(self.S[j])
                    a = self.off[e] + s
                    if np.array_equal(self.tok[a:a + n], window):
                        out.append((e, s, pos))
        for L, (sk, d) in self.short.items():
            hs = ngram_hashes(arr, L)
            if not len(hs):
                continue
            for pos in member(hs, sk):
                window = arr[pos:pos + L]
                for e in d[int(hs[pos])]:
                    if np.array_equal(self.tok[self.off[e]:self.off[e] + L], window):
                        out.append((e, -1, pos))
        return out

    def scan(self, arr, max_occurrences=None, cache=None):
        """Measures of one piece (token ids `arr`) against the index; see Scan. `cache` (a dict, one per piece) keeps
        the piece's window hashes by width, so that several indexes scan one piece without hashing it again."""
        n = self.n
        res = Scan(tokens=len(arr))
        cov_starts, cov_widths = [], []
        h = _hashes(arr, n, cache)
        if len(h) and len(self.keys):
            k = np.minimum(np.searchsorted(self.keys, h), len(self.keys) - 1)
            pos = np.nonzero(self.keys[k] == h)[0]
            kk = k[pos]
            fi = self.first[kk]                                  # confirm against the key's first occurrence
            ok = self._same(self.off[self.E[fi]] + self.S[fi], arr, pos, n)
            pos, kk = pos[ok], kk[ok]
            res.ngrams = len(pos)
            cov_starts.append(pos)
            cov_widths.append(np.full(len(pos), n))
            cnt = self.count[kk]
            attr = cnt <= max_occurrences if max_occurrences else np.ones(len(kk), dtype=bool)
            res.common = int((~attr).sum())
            p2, k2, c2 = pos[attr], kk[attr], cnt[attr]
            if len(p2):
                tot = int(c2.sum())
                within = np.arange(tot, dtype=np.int64) - np.repeat(np.cumsum(c2) - c2, c2)
                j = np.repeat(self.first[k2], c2) + within
                pp = np.repeat(p2, c2)
                e, s = self.E[j], self.S[j]
                ok = self._same(self.off[e] + s, arr, pp, n)      # every occurrence, in case of a collision
                e, s, pp = e[ok], s[ok], pp[ok]
                if len(e):
                    u = np.unique((e << 32) | s)
                    ue, us = u >> 32, u & 0xFFFFFFFF
                    last = np.ones(len(u), dtype=bool)
                    last[:-1] = ue[1:] != ue[:-1]
                    step = np.empty(len(u), dtype=np.int64)
                    step[:-1] = np.minimum(us[1:] - us[:-1], n)
                    contrib = np.where(last, n, step)
                    grp, inv = np.unique(ue, return_inverse=True)
                    cov = np.bincount(inv, weights=contrib).astype(np.int64)
                    order = np.lexsort((pp, e))
                    se, sp = e[order], pp[order]
                    head = np.ones(len(se), dtype=bool)
                    head[1:] = se[1:] != se[:-1]
                    firsts = dict(zip(se[head].tolist(), sp[head].tolist()))
                    for g, c in zip(grp.tolist(), cov.tolist()):
                        res.entries[g] = c
                        res.first[g] = (firsts[g], n)
        for L, (sk, d) in self.short.items():
            hs = _hashes(arr, L, cache)
            for pos in member(hs, sk):
                for e in d[int(hs[pos])]:
                    if np.array_equal(self.tok[self.off[e]:self.off[e] + L], arr[pos:pos + L]):
                        res.entries[e] = L
                        if e not in res.first or pos < res.first[e][0]:
                            res.first[e] = (pos, L)
                        cov_starts.append(np.array([pos]))
                        cov_widths.append(np.array([L]))
        if cov_starts:
            res.covered = int(covered_mask(len(arr), np.concatenate(cov_starts), np.concatenate(cov_widths)).sum())
        return res


# ------------------------------------------------------------------ test texts of the retention spot tests
def retention_item_sides(R, suite, it):
    """(prompt side, reference side) texts of one retention item (R = harness.retention)."""
    if suite in R.MC_SUITES:
        return it["question"] + "\n" + "\n".join(it["options"]), ""
    if suite == "gsm8k":
        return it["question"], it["solution"]
    if suite in ("ifeval", "xstest"):
        return it["prompt"], ""
    if suite == "humanevalplus":
        return it["task_prompt"], it["task_prompt"] + it["canonical_solution"]
    if suite == "mbppplus":
        return it["description"] + "\n" + it["test_list"][0], it["canonical_solution"] + "\n" + "\n".join(it["test_list"])
    if suite == "long_context":
        return " ".join(it["facts"]) + "\n" + it["question"], ""
    raise ValueError(suite)


def retention_texts(R):
    """(suite, item id, side, text) of every FULL retention item, in the order of scripts/retention_decontam.py.
    Long-context items are synthetic: facts and questions are the same for every model and length, so each spec is
    checked once (from the m1a file); their public filler is not checked."""
    out = []
    for suite in R.SUITES:
        its = R.load_items(suite, "FULL", model_key="m1a" if suite == "long_context" else None)
        if suite == "long_context":
            seen, uniq = set(), []
            for it in its:
                if it["spec"] not in seen:
                    seen.add(it["spec"])
                    uniq.append(it)
            its = uniq
        for it in its:
            p, ref = retention_item_sides(R, suite, it)
            out.append((suite, it["id"], "prompt", p))
            if ref:
                out.append((suite, it["id"], "reference", ref))
    return out
