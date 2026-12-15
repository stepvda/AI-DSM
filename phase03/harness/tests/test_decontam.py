"""Tests for the P8 overlap code (harness/decontam.py), the decisions of scripts/decontaminate.py and the builder's
skip list (scripts/build_training_data.py). Synthetic strings only; CPU only; nothing is read from the work root.

    cd phase03 && ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_decontam -v
"""
import importlib.util
import json
import random
import tempfile
import types
import unittest
from pathlib import Path

import numpy as np

from harness import decontam as D

KIT = Path(__file__).resolve().parents[2]
N, MIN = 13, 5


def words(k, seed):
    rng = random.Random(seed)
    return [f"w{rng.randrange(10**6)}" for _ in range(k)]


def load_script(name):
    spec = importlib.util.spec_from_file_location(f"_t_{name}", KIT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Tokens(unittest.TestCase):
    def test_lower_case_word_tokens(self):
        self.assertEqual(D.tokens("Hello, World! foo_bar 42"), ["hello", "world", "foo_bar", "42"])

    def test_unicode_words(self):
        self.assertEqual(D.tokens("Ça Va — Grüße, ÉTÉ"), ["ça", "va", "grüße", "été"])

    def test_ids_are_stable_and_distinct(self):
        a, b = D.ids(["alpha", "beta", "alpha"]), D.ids(["alpha"])
        self.assertEqual(a.dtype, np.uint64)
        self.assertEqual(a[0], a[2])
        self.assertEqual(a[0], b[0])
        self.assertNotEqual(a[0], a[1])


class Hashes(unittest.TestCase):
    def test_window_count_and_equal_windows(self):
        a = D.ids(["x", "y", "z", "x", "y", "z", "q"])
        h = D.ngram_hashes(a, 3)
        self.assertEqual(len(h), 5)
        self.assertEqual(h[0], h[3])                 # x y z twice
        self.assertNotEqual(h[0], h[1])
        self.assertEqual(len(D.ngram_hashes(a, 8)), 0)

    def test_order_matters(self):
        self.assertNotEqual(D.ngram_hashes(D.ids(["a", "b"]), 2)[0], D.ngram_hashes(D.ids(["b", "a"]), 2)[0])

    def test_member(self):
        keys = np.array([3, 7, 9], dtype=np.uint64)
        self.assertEqual(D.member(np.array([9, 1, 3, 10], dtype=np.uint64), keys), [0, 2])
        self.assertEqual(D.member(np.array([], dtype=np.uint64), keys), [])

    def test_union_and_mask(self):
        self.assertEqual(D.union_length([0, 1, 20], 13), 14 + 13)
        self.assertEqual(D.union_length([], 13), 0)
        m = D.covered_mask(10, [0, 6], [3, 13])
        self.assertEqual(m.tolist(), [True, True, True, False, False, False, True, True, True, True])


class IndexMatches(unittest.TestCase):
    def setUp(self):
        self.long = words(40, 1)                    # checked by 13-grams
        self.short = words(7, 2)                    # checked whole
        self.tiny = words(3, 3)                     # unchecked
        self.idx = D.Index([self.long, self.short, self.tiny], N, MIN)

    def test_kinds(self):
        self.assertEqual(self.idx.kind.tolist(), ["ngram", "whole", "unchecked"])
        self.assertEqual(self.idx.distinct_ngrams, 40 - N + 1)

    def test_planted_ngram_found_at_its_positions(self):
        piece = words(5, 9) + self.long[10:10 + N] + words(5, 10)
        self.assertEqual(self.idx.matches(D.ids(piece)), [(0, 10, 5)])

    def test_twelve_tokens_are_not_enough(self):
        piece = words(5, 9) + self.long[10:10 + N - 1] + words(5, 10)
        self.assertEqual(self.idx.matches(D.ids(piece)), [])

    def test_short_text_only_when_complete(self):
        self.assertEqual(self.idx.matches(D.ids(words(3, 4) + self.short + words(3, 5))), [(1, -1, 3)])
        self.assertEqual(self.idx.matches(D.ids(words(3, 4) + self.short[:-1] + words(3, 5))), [])

    def test_unchecked_text_never_matches(self):
        self.assertEqual(self.idx.matches(D.ids(self.tiny * 3)), [])

    def test_repeated_ngram_in_two_texts_keeps_text_order(self):
        shared = words(N, 7)
        idx = D.Index([words(4, 11) + shared, shared + words(2, 12)], N, MIN)
        self.assertEqual(idx.matches(D.ids(shared)), [(0, 4, 0), (1, 0, 0)])

    def test_hash_hit_without_equal_tokens_is_not_confirmed(self):
        idx = D.Index([self.long], N, MIN)
        arr = D.ids(self.long[:N])
        self.assertEqual(len(idx.matches(arr)), 1)
        idx.tok = idx.tok.copy()
        idx.tok[5] += np.uint64(1)                  # same stored hash, different tokens: a simulated collision
        self.assertEqual(idx.matches(arr), [])
        self.assertFalse(idx.scan(arr).any)


class IndexScan(unittest.TestCase):
    def test_coverage_of_the_test_text_and_of_the_piece(self):
        item = words(30, 21)
        idx = D.Index([item], N, MIN)
        piece = words(10, 22) + item[:20] + words(10, 23)        # 20 of the item's 30 tokens, inside 40
        res = idx.scan(D.ids(piece))
        self.assertEqual(res.ngrams, 20 - N + 1)
        self.assertEqual(res.entries, {0: 20})
        self.assertEqual(res.covered, 20)
        self.assertEqual(res.tokens, 40)
        self.assertEqual(res.first[0], (10, N))

    def test_whole_short_match_counts_its_length(self):
        sh = words(6, 31)
        idx = D.Index([sh], N, MIN)
        res = idx.scan(D.ids(words(2, 32) + sh))
        self.assertEqual((res.entries, res.covered, res.ngrams, res.first[0]), ({0: 6}, 6, 0, (2, 6)))

    def test_scan_agrees_with_matches(self):
        rng = random.Random(5)
        vocab = [f"t{i}" for i in range(60)]                     # a small vocabulary makes chance overlaps
        texts = [[rng.choice(vocab) for _ in range(rng.randrange(3, 60))] for _ in range(40)]
        idx = D.Index(texts, N, MIN)
        for k in range(30):
            piece = [rng.choice(vocab) for _ in range(rng.randrange(0, 80))]
            t = texts[rng.randrange(40)]
            a = rng.randrange(len(t))
            piece[len(piece) // 2:len(piece) // 2] = t[a:a + rng.randrange(1, 30)]
            arr = D.ids(piece)
            want = {}
            for e, s, _ in idx.matches(arr):
                want.setdefault(e, set()).update(range(s, s + N) if s >= 0 else range(len(texts[e])))
            res = idx.scan(arr, cache={})
            self.assertEqual(res.entries, {e: len(v) for e, v in want.items()}, k)

    def test_boilerplate_counts_for_the_piece_but_is_not_attributed(self):
        common = words(N, 41)
        texts = [words(3, 100 + i) + common for i in range(5)] + [words(20, 42)]
        idx = D.Index(texts, N, MIN)
        piece = D.ids(common + texts[5][:N])
        res = idx.scan(piece, max_occurrences=3)
        self.assertEqual(res.ngrams, 2)
        self.assertEqual(res.common, 1)
        self.assertEqual(res.entries, {5: N})                    # only the rare n-gram is attributed
        self.assertEqual(res.covered, 2 * N)
        full = idx.scan(piece)
        self.assertEqual(sorted(full.entries), [0, 1, 2, 3, 4, 5])

    def test_cache_reuses_hashes_across_indexes(self):
        a, b = words(20, 51), words(8, 52)
        piece = D.ids(a + b)
        cache = {}
        r1 = D.Index([a], N, MIN).scan(piece, cache=cache)
        r2 = D.Index([b], N, MIN).scan(piece, cache=cache)
        self.assertIn(N, cache)
        self.assertIn(8, cache)
        self.assertEqual((r1.entries, r2.entries), ({0: 20}, {0: 8}))

    def test_empty_index_and_piece(self):
        idx = D.Index([], N, MIN)
        self.assertFalse(idx.scan(D.ids(words(30, 61))).any)
        self.assertFalse(D.Index([words(30, 62)], N, MIN).scan(D.ids([])).any)


class RetentionSides(unittest.TestCase):
    def test_sides(self):
        R = types.SimpleNamespace(MC_SUITES={"mmlu_pro"})
        self.assertEqual(D.retention_item_sides(R, "mmlu_pro", {"question": "Q", "options": ["a", "b"]}), ("Q\na\nb", ""))
        self.assertEqual(D.retention_item_sides(R, "gsm8k", {"question": "Q", "solution": "S"}), ("Q", "S"))
        self.assertEqual(D.retention_item_sides(R, "humanevalplus", {"task_prompt": "P", "canonical_solution": "C"}),
                         ("P", "PC"))
        with self.assertRaises(ValueError):
            D.retention_item_sides(R, "unknown", {})


class Decisions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dc = load_script("decontaminate")

    def ts(self, name, rule, texts):
        t = self.dc.TestSet(name, rule, {})
        for g, side, text in texts:
            t.add(g, side, "label", text)
        return t.build()

    def check(self, ts, piece):
        arr = self.dc.D.ids(self.dc.D.tokens(piece))
        res = ts.index.scan(arr, max_occurrences=ts.max_occurrences, cache={})
        m = self.dc.measure(ts, res, arr, {})
        return self.dc.decide(ts, m), m

    def test_any_rule_flags_one_shared_ngram(self):
        item = " ".join(words(40, 71))
        ts = self.ts("syc2", "any", [("I1", "prompt", item)])
        action, m = self.check(ts, " ".join(words(50, 72)) + " " + " ".join(item.split()[:N]))
        self.assertEqual((action, m["best_group"], m["ngrams"]), ("skip", "I1", 1))
        self.assertEqual(self.check(ts, " ".join(words(50, 73)))[0], None)

    def test_coverage_rule_review_then_skip(self):
        item = words(100, 81)
        ts = self.ts("heldout", "coverage", [("row1", "blockA", " ".join(item))])
        small = " ".join(words(200, 82) + item[:20])             # 20 of 100 item tokens, 9% of the piece
        self.assertEqual(self.check(ts, small)[0], "review")
        half = " ".join(words(10, 83) + item[:50])               # half of the item
        action, m = self.check(ts, half)
        self.assertEqual((action, m["best_coverage"], m["best_side"]), ("skip", 0.5, "blockA"))
        piece_mostly = " ".join(item[30:60] + words(5, 84))      # 30 item tokens are most of a 35-token piece
        self.assertEqual(self.check(ts, piece_mostly)[0], "skip")

    def test_min_shared_tokens_for_heldout(self):
        item = words(400, 91)
        ts = self.ts("heldout", "coverage", [("row1", "blockA", " ".join(item))])
        piece = " ".join(words(300, 92) + item[:self.dc.MIN_SHARED["heldout"]])
        action, m = self.check(ts, piece)
        self.assertLess(m["best_coverage"], 0.5)
        self.assertLess(m["row_coverage"], 0.5)
        self.assertEqual(action, "skip")
        ts.name = "other"                                         # without the floor it is only a review row
        self.assertEqual(self.check(ts, piece)[0], "review")

    def test_report_rule_never_skips(self):
        item = " ".join(words(30, 95))
        ts = self.ts("bbp1_rendered", "report", [("B1.01", "rendered", item)])
        self.assertEqual(self.check(ts, item)[0], "report")

    def test_group_coverage_adds_segments(self):
        a, b = words(20, 101), words(20, 102)
        ts = self.dc.TestSet("bbp1", "any", {})
        ts.add("B2.01", "task", "template", " ".join(a) + " {{code:x}} " + " ".join(b),
               segment=self.dc.PLACEHOLDER["bbp1"])
        ts.build()
        self.assertEqual(len(ts.toks), 2)
        _, m = self.check(ts, " ".join(a))
        self.assertEqual((m["best_covered_tokens"], m["best_coverage"]), (20, 0.5))

    def test_listing_rule(self):
        stmts = ["Love to read", "Make friends easily", "Worry about things", "Trust others"]
        ts = self.dc.TestSet("mpt", "any", {})
        for i, s in enumerate(stmts):
            ts.add(f"Q{i}", "statement", "statement", s)
        ts.build()
        ts.listing = self.dc.D.Index([self.dc.D.tokens(s) for s in stmts], N, self.dc.LISTING_MIN_TOKENS)
        two = "we " + stmts[0] + " and " + stmts[1]
        three = two + " but " + stmts[2]
        self.assertEqual(self.check(ts, two)[0], None)
        action, m = self.check(ts, three)
        self.assertEqual((action, m["listing_statements"]), ("skip", 3))

    def test_row_text_formats(self):
        rt = self.dc.row_text
        self.assertEqual(rt({"text": "a"}), "a")
        self.assertEqual(rt({"messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "r"}]}),
                         "q\nr")
        self.assertEqual(rt({"prompt": "p", "completion": "c"}), "p\nc")
        self.assertEqual(rt({"x": {"y": ["s", 3]}}), "s")

    def test_excerpt_is_at_most_25_words(self):
        item = words(60, 111)
        idx = self.dc.D.Index([item], N, MIN)
        toks = words(5, 112) + item
        res = idx.scan(self.dc.D.ids(toks))
        ex = self.dc.excerpt(toks, res)
        self.assertEqual(len(ex.split()), N)
        res.first[0] = (5, 60)
        self.assertEqual(len(self.dc.excerpt(toks, res).split()), self.dc.EXCERPT_WORDS)


class BuilderSkip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bt = load_script("build_training_data")

    def store(self, skip):
        s = self.bt.Store(self.bt.Cleaner(), skip)
        for i, text in enumerate(["first piece of code", "second piece of code", "first piece of code"]):
            s.add("blk-x", "S07", "code", text, {"path": f"f{i}.py"}, "<<h>>")
        return s

    def test_without_skip_list_nothing_changes(self):
        s = self.store(None)
        self.assertEqual(len(s.rows[("blk-x", "S07")]), 2)
        self.assertEqual(s.dupes[("blk-x", "S07")], 1)
        self.assertEqual(s.decontaminated, [])

    def test_listed_train_row_is_left_out_and_its_copy_stays_a_dupe(self):
        ids = [r["id"] for r in self.store(None).rows[("blk-x", "S07")]]
        s = self.store({"path": "t", "sha256": "-", "ids": {ids[0]: ["sbbench"]}})
        self.assertEqual([r["id"] for r in s.rows[("blk-x", "S07")]], ids[1:])
        self.assertEqual([r["id"] for r in s.decontaminated], ids[:1])
        self.assertEqual(s.skipped[("blk-x", "S07")], 1)
        self.assertEqual(s.dupes[("blk-x", "S07")], 1)            # the later copy is still an exact duplicate

    def write(self, skip):
        """write_outputs of a two-row store into a temporary folder (synthetic text; the real OUT is untouched)."""
        s = self.store(skip)
        old = self.bt.OUT
        with tempfile.TemporaryDirectory() as d:
            self.bt.OUT = Path(d)
            try:
                man, _, _ = self.bt.write_outputs(s, s.cleaner, {"repos": {}, "interfaces": {}, "history": {}}, [], 0)
                meta = Path(d) / "_meta"
                dec = (meta / "decontaminated.jsonl").read_text() if (meta / "decontaminated.jsonl").exists() else None
                rows = (Path(d) / "blk-x" / "S07_block_code" / "chunks.jsonl").read_text().splitlines()
            finally:
                self.bt.OUT = old
        return man, dec, rows

    def test_outputs_log_the_skipped_rows(self):
        man, dec, rows = self.write(None)
        self.assertNotIn("decontamination", man)
        self.assertIsNone(dec)
        self.assertEqual(len(rows), 2)
        rid = json.loads(rows[0])["id"]
        man, dec, rows = self.write({"path": "WORK/eval/decontam/x/skip.jsonl", "sha256": "abc",
                                     "ids": {rid: ["heldout"], "gone:S07:0": ["mpt"]}})
        d = man["decontamination"]
        self.assertEqual((d["listed"], d["skipped"], d["listed_not_built"], d["by_set"], d["ids"]),
                         (2, 1, 1, {"heldout": 1}, [rid]))
        self.assertEqual([json.loads(x)["id"] for x in dec.splitlines()], [rid])
        self.assertEqual(len(rows), 1)

    def test_load_skip_checks_the_recorded_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "skip.jsonl"
            p.write_text(json.dumps({"id": "a:S07:1", "pool": "training_data", "sets": [{"set": "mpt"}]}) + "\n" +
                         json.dumps({"id": "replay:1", "pool": "replay/x.jsonl", "sets": [{"set": "mpt"}]}) + "\n")
            got = self.bt.load_skip(str(p))
            self.assertEqual(got["ids"], {"a:S07:1": ["mpt"]})       # rows of other pools are not the builder's
            self.assertIsNone(self.bt.load_skip("none"))
            self.assertIsNone(self.bt.load_skip(None, result=Path(d) / "absent.json"))
            res = Path(d) / "E1_decontamination.json"
            res.write_text(json.dumps({"skip_list": {"path": str(p), "sha256": "0" * 64}}))
            with self.assertRaises(SystemExit):
                self.bt.load_skip(None, result=res)


if __name__ == "__main__":
    unittest.main()
