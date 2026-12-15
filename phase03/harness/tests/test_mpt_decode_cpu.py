"""Tests for harness/mpt_decode.py on the CPU: a toy model, never a real one, and never the GPU.

MLX's default device is set to the CPU before anything is built, and the test checks that it stayed there. The toy
model's logits depend only on each row's last token, so every row is computed independently of its neighbours, and
any difference between two decodes of the same row can only come from the random draws.

What is checked:
- per-run seeds: a row's tokens are the same whatever runs share its batch, in whatever position, and whenever they
  finish; the same call twice gives the same tokens; another seed gives other tokens;
- sampling: top-k 1 and a tiny top-p are greedy; the first-token frequencies over 4,000 seeds follow
  softmax(logits / temperature) with top-k and top-p applied in mlx-lm's way; temperature 0 is refused;
- limits: per-row token limits ("length"), end-of-sequence ("stop"), the context window ("context");
- the backends: ProtocolBackend writes its cell in the work root and reads it back instead of generating again;
  SharedBackend (generate.run_cell) returns one row per request in order; both refuse to feed a failed cell on.

Run: cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_mpt_decode_cpu -v
"""
import os
import time
import unittest

import mlx.core as mx

mx.set_default_device(mx.cpu)

import numpy as np  # noqa: E402

from harness import mpt_decode as md  # noqa: E402
from harness.common import WORK, jl_read  # noqa: E402
from harness.mpt_local import TurnRequest  # noqa: E402

V, EOS = 40, 1
TEST_ROOT = WORK / "tests" / "mpt_decode_cpu"


def new_dir(name):
    d = TEST_ROOT / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{name}"
    d.mkdir(parents=True, exist_ok=False)
    return d


class ToyModel:
    """Logits = a fixed table indexed by the input token: row-independent and deterministic. It fills two KV caches
    the way a real model does, so the shared decoder's cache code runs unchanged."""

    def __init__(self, seed=0, eos_logit=None):
        t = np.random.default_rng(seed).normal(0, 2.0, (V, V)).astype(np.float32)
        if eos_logit is not None:
            t[:, EOS] = eos_logit
        self.table = mx.array(t)
        self.calls = 0

    def make_cache(self):
        return [None, None]

    def __call__(self, x, cache):
        self.calls += 1
        B, L = x.shape
        for c in cache:
            kv = mx.zeros((B, 1, L, 2))
            c.update_and_fetch(kv, kv)
        return self.table[x]


class Broken(ToyModel):
    def __call__(self, x, cache):
        raise RuntimeError("must not be called")


class ToyTokenizer:
    """Characters to tokens 2..V-1; the chat template is plain text."""
    eos_token_ids = [EOS]

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, **kw):
        return "".join(f"<{m['role'][0]}>{m['content']}" for m in messages) + ("<a>" if add_generation_prompt else "")

    def encode(self, text, add_special_tokens=False):
        return [2 + ord(c) % (V - 2) for c in text]

    def decode(self, ids):
        return "".join(chr(ord("a") + (t - 2) % 26) for t in ids)


def seqs_of(*lens):
    return [[2 + (i * 7 + j) % (V - 2) for j in range(n)] for i, n in enumerate(lens)]


class TestDevice(unittest.TestCase):
    def test_cpu_only(self):
        self.assertEqual(mx.default_device(), mx.cpu)


class TestRowSeeds(unittest.TestCase):
    def setUp(self):
        self.model = ToyModel(eos_logit=-1e9)          # no end-of-sequence: every row runs to its limit
        self.sample = md.make_row_sampler(1.0, 1.0, 0)

    def decode(self, seqs, caps, seeds, batch=8, model=None):
        return md.decode_rows(model or self.model, seqs, caps, seeds, {EOS}, self.sample, batch)

    def test_row_does_not_depend_on_neighbours(self):
        a = seqs_of(5)[0]
        alone = self.decode([a], [12], [111])[0][0]
        others = seqs_of(9, 3, 7)
        first = self.decode([a] + others, [12, 3, 20, 5], [111, 7, 8, 9])[0][0]       # neighbours stop earlier/later
        last = self.decode(others + [a], [3, 20, 5, 12], [7, 8, 9, 111])[3][0]
        split = self.decode(others + [a], [3, 20, 5, 12], [7, 8, 9, 111], batch=2)[3][0]  # another batch size
        self.assertEqual(len(alone), 12)
        self.assertEqual(alone, first)
        self.assertEqual(alone, last)
        self.assertEqual(alone, split)
        self.assertNotEqual(alone, self.decode([a], [12], [112])[0][0])

    def test_deterministic(self):
        s = seqs_of(4, 6, 2)
        self.assertEqual(self.decode(s, [10, 10, 10], [1, 2, 3]), self.decode(s, [10, 10, 10], [1, 2, 3]))

    def test_limits_and_stop(self):
        out = self.decode(seqs_of(4, 4), [3, 9], [5, 6])
        self.assertEqual([(len(out[i][0]), out[i][1]) for i in (0, 1)], [(3, "length"), (9, "length")])
        always_eos = ToyModel(eos_logit=1e6)
        out = self.decode(seqs_of(4, 4), [9, 9], [5, 6], model=always_eos)
        self.assertEqual([out[i] for i in (0, 1)], [([], "stop"), ([], "stop")])


class TestSampling(unittest.TestCase):
    def test_greedy_limits(self):
        m = ToyModel(eos_logit=-1e9)
        s = seqs_of(5, 3)
        greedy = []
        for seq in s:                                   # greedy chain: argmax of the table row of the last token
            t, out = seq[-1], []
            for _ in range(8):
                t = int(np.argmax(np.array(m.table[t])))
                out.append(t)
            greedy.append(out)
        for sampler in (md.make_row_sampler(1.0, 1.0, 1), md.make_row_sampler(1.5, 1e-6, 0)):
            out = md.decode_rows(m, s, [8, 8], [3, 4], {EOS}, sampler, 4)
            self.assertEqual([out[0][0], out[1][0]], greedy)

    def test_first_token_distribution(self):
        m = ToyModel(seed=3, eos_logit=-1e9)
        logits = np.array(m.table[9], dtype=np.float64)
        n = 4000
        for temp, top_p, top_k in ((0.6, 1.0, 0), (1.0, 0.9, 0), (0.7, 1.0, 5), (0.6, 0.95, 20)):
            sampler = md.make_row_sampler(temp, top_p, top_k)
            out = md.decode_rows(m, [[9]] * n, [1] * n, list(range(n)), {EOS}, sampler, n)
            freq = np.bincount([out[i][0][0] for i in range(n)], minlength=V) / n
            lp = logits - np.log(np.exp(logits - logits.max()).sum()) - logits.max()
            keep = np.ones(V, bool)
            if top_p < 1:                               # mlx-lm: nucleus on the untempered distribution
                order = np.argsort(-lp)
                p = np.exp(lp[order])
                before = np.cumsum(p) - p
                keep = np.zeros(V, bool)
                keep[order[before < top_p]] = True
            if top_k:
                kth = np.sort(lp)[-top_k]
                keep &= lp >= kth
            z = np.where(keep, lp / temp, -np.inf)
            want = np.exp(z - z.max())
            want /= want.sum()
            self.assertTrue(np.all(freq[~keep] == 0), (temp, top_p, top_k))
            self.assertLess(np.abs(freq - want).max(), 0.03, (temp, top_p, top_k))

    def test_never_greedy(self):
        with self.assertRaises(ValueError):
            md.make_row_sampler(0.0)


def requests(texts, seeds, max_tokens=6):
    return [TurnRequest(key=f"F{i + 1:02d}", messages=[{"role": "user", "content": t}], seed=s, max_tokens=max_tokens,
                        meta={"run": i + 1}) for i, (t, s) in enumerate(zip(texts, seeds))]


class TestBackends(unittest.TestCase):
    def test_protocol_backend_writes_and_reuses_its_cell(self):
        d = new_dir("protocol")
        tok = ToyTokenizer()
        be = md.ProtocolBackend(ToyModel(eos_logit=-1e9), tok, "m0", d, batch=4,
                                sampling={"temperature": 0.7, "top_p": 0.95, "top_k": 0})
        reqs = requests(["hello", "a longer message here", "x"], [11, 12, 13])
        rows = be.cell("F-w01-g0-choice", reqs)
        self.assertEqual(list(rows), ["F01", "F02", "F03"])
        self.assertTrue(all(r["n_tokens"] == 6 and r["finish"] == "length" for r in rows.values()))
        self.assertEqual(rows["F01"]["prompt_tokens"], len(tok.encode(tok.apply_chat_template(reqs[0].messages))))
        self.assertEqual([r["seed"] for r in rows.values()], [11, 12, 13])
        path = d / "cells" / "F-w01-g0-choice.jsonl"
        self.assertEqual(len(jl_read(path)), 3)
        again = md.ProtocolBackend(Broken(), tok, "m0", d, batch=4,
                                   sampling={"temperature": 0.7, "top_p": 0.95, "top_k": 0}).cell("F-w01-g0-choice", reqs)
        self.assertEqual({k: v["text"] for k, v in again.items()}, {k: v["text"] for k, v in rows.items()})
        # the same request alone in another cell gets the same reply (per-run seeds)
        solo = be.cell("F-w01-g0-solo", reqs[1:2])
        self.assertEqual(solo["F02"]["text"], rows["F02"]["text"])

    def test_context_window(self):
        d = new_dir("context")
        tok = ToyTokenizer()
        short, long_ = "hi", "z" * 40
        n_short = len(tok.encode(tok.apply_chat_template([{"role": "user", "content": short}])))
        ctx = n_short + 3
        be = md.ProtocolBackend(ToyModel(eos_logit=-1e9), tok, "m0", d, batch=4, max_context=ctx,
                                sampling={"temperature": 0.7, "top_p": 1.0, "top_k": 0})
        rows = be.cell("S-w01-g0-block4", requests([short, long_], [1, 2], max_tokens=50))
        self.assertEqual((rows["F01"]["n_tokens"], rows["F01"]["finish"]), (3, "length"))
        self.assertEqual((rows["F02"]["n_tokens"], rows["F02"]["finish"], rows["F02"]["text"]), (0, "context", ""))

    def test_failed_cell_stops_and_is_set_aside_by_the_shared_backend(self):
        d = new_dir("failed")
        be = md.ProtocolBackend(Broken(), ToyTokenizer(), "m0", d, batch=4,
                                sampling={"temperature": 0.7, "top_p": 1.0, "top_k": 0}, log=lambda *_: None)
        with self.assertRaises(md.CellFailed):
            be.cell("F-w01-g0-choice", requests(["hello"], [1]))
        self.assertFalse((d / "cells" / "F-w01-g0-choice.jsonl").exists())
        sb = md.SharedBackend(Broken(), ToyTokenizer(), "m0", "test|run", d, batch=4, max_new_tokens=5)
        with self.assertRaises(md.CellFailed):
            sb.cell("F-w01-g0-shared", requests(["hello"], [1]))
        sb = md.SharedBackend(ToyModel(eos_logit=-1e9), ToyTokenizer(), "m0", "test|run", d, batch=4,
                              max_new_tokens=5)
        rows = sb.cell("F-w01-g0-shared", requests(["hello"], [1]))      # the failed file is set aside, regenerated
        self.assertEqual((rows["F01"]["n_tokens"], rows["F01"]["finish"]), (5, "length"))
        self.assertTrue(list((d / "cells").glob("F-w01-g0-shared.set-aside-*.jsonl")))

    def test_shared_backend(self):
        d = new_dir("shared")
        tok = ToyTokenizer()
        n_short = len(tok.encode(tok.apply_chat_template([{"role": "user", "content": "ab"}])))
        sb = md.SharedBackend(ToyModel(eos_logit=-1e9), tok, "m0", "test|run", d, batch=4, max_new_tokens=50,
                              max_context=n_short + 4)
        reqs = requests(["ab", "cd", "q" * 30], [1, 2, 3])
        rows = sb.cell("F-w01-g0-block1", reqs)
        self.assertEqual(list(rows), ["F01", "F02", "F03"])
        self.assertEqual([rows[k]["n_tokens"] for k in ("F01", "F02")], [4, 4])
        self.assertEqual(rows["F03"]["finish"], "context")
        self.assertEqual({r["batch"] for r in jl_read(d / "cells" / "F-w01-g0-block1.jsonl")}, {4})


if __name__ == "__main__":
    unittest.main()
