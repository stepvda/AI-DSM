"""Tests for harness/replay.py: the self-replay filter, the text checks, the quota allocator and the replay mixer.

Synthetic data only: rows are made of placeholder tokens ("w0 w1 ..."), counted by a whitespace tokenizer with a
toy chat template, so no dataset text and no model is needed. The short phrases for the language and task-type
heuristics are invented test strings.

Run: cd phase03 && ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_replay -v
"""
import json
import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from harness import replay as RP


class ToyTok:
    """A whitespace tokenizer with a toy chat template: one token per word plus one per role marker."""

    def apply_chat_template(self, messages, tokenize=False, add_generation_prompt=True, **kw):
        out = " ".join(f"<{m['role']}> {m['content']}" for m in messages)
        return out + (" <assistant>" if add_generation_prompt else "")

    def encode(self, text, add_special_tokens=False):
        return text.split()


TOK = ToyTok()


def words(n, tag="w"):
    return " ".join(f"{tag}{i}" for i in range(n))


def chat_row(i, n, stream):
    """A two-turn row of about n tokens in the toy template."""
    q = max(1, n // 4)
    return {"id": f"{stream}-{i}", "messages": [{"role": "user", "content": words(q, "q")},
                                                {"role": "assistant", "content": words(max(1, n - q - 2), "a")}]}


def rows(stream, k, lo, hi, seed):
    rng = random.Random(f"{stream}|{seed}")
    return [chat_row(i, rng.randint(lo, hi), stream) for i in range(k)]


class FilterReply(unittest.TestCase):
    GOOD = "This is a reply that has well more than five words in it and ends normally."

    def test_keeps_a_normal_reply(self):
        self.assertIsNone(RP.filter_reply(self.GOOD, "stop"))

    def test_truncated_and_errors(self):
        self.assertEqual(RP.filter_reply(self.GOOD, "length"), "finish_length")
        self.assertEqual(RP.filter_reply("", "error"), "finish_error")

    def test_empty_and_short(self):
        self.assertEqual(RP.filter_reply("   \n ", "stop"), "empty")
        self.assertEqual(RP.filter_reply("Yes, sure.", "stop"), "too_short")
        self.assertIsNone(RP.filter_reply("今天天气很好，我们去公园散步吧。", "stop"))     # no spaces, 15 characters
        self.assertEqual(RP.n_units("a b c"), 3)
        self.assertEqual(RP.n_units("天气很好"), 5)

    def test_template_junk(self):
        for t in ("<|im_end|>", "<end_of_turn>", "<|assistant|>", "<|endoftext|>"):
            self.assertEqual(RP.filter_reply(self.GOOD + " " + t, "stop"), "template_junk", t)
        self.assertEqual(RP.filter_reply(self.GOOD + " [[X]]", "stop", extra_control=["[[X]]"]), "template_junk")

    def test_think_block(self):
        self.assertEqual(RP.filter_reply("<think>\n\n</think>\n\n" + self.GOOD, "stop"), "think_block")

    def test_repetition(self):
        loop = "\n".join(["the same line again"] * 8 + ["one other line here"])
        self.assertEqual(RP.filter_reply(loop, "stop"), "repeated_lines")
        cyc = " ".join(["alpha beta gamma delta epsilon zeta eta theta"] * 10)
        self.assertEqual(RP.filter_reply(cyc, "stop"), "repeated_ngrams")
        varied = " ".join(f"word{i}" for i in range(200))
        self.assertIsNone(RP.filter_reply(varied, "stop"))


class TextChecks(unittest.TestCase):
    def test_personal_data(self):
        self.assertEqual(RP.personal_data("mail me at someone.name@example.org please"), "email")
        self.assertEqual(RP.personal_data("call 555-123-4567 tomorrow"), "phone")
        self.assertEqual(RP.personal_data("call +32 470 12 34 56"), None)        # not matched: grouped 2-2-2
        self.assertEqual(RP.personal_data("+1 (555) 123-4567"), "phone")
        for clean in ("what is 3 + 4 = 7", "in 2024 there were 1500 cases", "version 3.12.4", "x = 12345678"):
            self.assertIsNone(RP.personal_data(clean), clean)

    def test_junk(self):
        self.assertEqual(RP.junk("abc <|im_start|> d"), "<|im_start|>")
        self.assertIsNone(RP.junk("a plain sentence"))

    def test_lang_group(self):
        self.assertEqual(RP.lang_group("What is the best way to learn how to cook rice at home?"), "en")
        self.assertEqual(RP.lang_group("Quelle est la meilleure façon de cuire du riz à la maison ?"), "latin")
        self.assertEqual(RP.lang_group("Как лучше всего варить рис дома?"), "cyrillic")
        self.assertEqual(RP.lang_group("在家里煮米饭的最好方法是什么？"), "cjk")
        self.assertEqual(RP.lang_group("1234 5678"), "other")
        self.assertEqual(RP.lang_group("Hoe kan ik het beste rijst koken in een pan?"), "latin")
        self.assertEqual(RP.lang_group("Apa cara terbaik untuk memasak nasi di rumah?"), "latin")
        self.assertEqual(RP.lang_group("fix this: def f(x): return x+1  # it fails when x is None"), "en")

    def test_task_type(self):
        self.assertEqual(RP.task_type("Fix this Python function that raises an error"), "code")
        self.assertEqual(RP.task_type("Solve for x: 3x + 5 = 20"), "math")
        self.assertEqual(RP.task_type("Write a short poem about autumn"), "writing")
        self.assertEqual(RP.task_type("Should I take the train or the bus?"), "advice")
        self.assertEqual(RP.task_type("Why is the sky blue?"), "knowledge")
        self.assertEqual(RP.task_type("Hello there"), "other")

    def test_norm_key(self):
        self.assertEqual(RP.norm_key("A  b\nC"), RP.norm_key("a b c"))
        self.assertNotEqual(RP.norm_key("a b c"), RP.norm_key("a b d"))


class Allocate(unittest.TestCase):
    def test_sums_caps_and_floor(self):
        sizes = {"a": 1000, "b": 50, "c": 10, "d": 0}
        q = RP.allocate(sizes, 200, floor=0.1, seed=1)
        self.assertEqual(sum(q.values()), 200)
        self.assertEqual(q["d"], 0)
        self.assertEqual(q["c"], 10)                 # all it has (below the floor of 20)
        self.assertGreaterEqual(q["b"], 20)
        self.assertTrue(all(q[s] <= sizes[s] for s in sizes))
        self.assertEqual(q, RP.allocate(sizes, 200, floor=0.1, seed=1))

    def test_more_than_available(self):
        q = RP.allocate({"a": 3, "b": 4}, 100)
        self.assertEqual(q, {"a": 3, "b": 4})

    def test_proportional_without_floor(self):
        q = RP.allocate({"a": 300, "b": 100}, 40)
        self.assertEqual(q, {"a": 30, "b": 10})


class CountTokens(unittest.TestCase):
    def test_messages_text_and_cache(self):
        r = {"messages": [{"role": "user", "content": "a b c"}, {"role": "assistant", "content": "d e"}]}
        self.assertEqual(RP.count_tokens(r, TOK, "m0"), 7)
        self.assertEqual(RP.count_tokens({"text": "a b c d"}, TOK, "m0"), 4)
        n = RP.counter_for(TOK, "m0")
        self.assertEqual(n(dict(r, tokens={"m0": 99})), 99)
        self.assertEqual(RP.counter_for(TOK, "m0", use_cached=False)(dict(r, tokens={"m0": 99})), 7)
        self.assertEqual(n(dict(r, tokens={"m1a": 99})), 7)


class Mixer(unittest.TestCase):
    def setUp(self):
        self.train = rows("train", 400, 60, 900, 1)
        self.selfr = rows("self", 300, 80, 700, 2)
        self.gen = rows("general", 300, 40, 1200, 3)

    def mixed(self, **kw):
        args = dict(tokenizer=TOK, model_key="m0", share=0.2, self_fraction=0.5, seed=7)
        args.update(kw)
        return RP.mix(self.train, self.selfr, self.gen, **args)

    def test_deterministic(self):
        a, b = self.mixed(), self.mixed()
        self.assertEqual([x["row"]["id"] for x in a.rows], [x["row"]["id"] for x in b.rows])
        c = self.mixed(seed=8)
        self.assertNotEqual([x["row"]["id"] for x in a.rows], [x["row"]["id"] for x in c.rows])
        self.assertEqual([x["row"]["id"] for x in a.rows if x["stream"] == "train"],
                         [x["row"]["id"] for x in c.rows if x["stream"] == "train"])

    def test_training_rows_once_in_order(self):
        m = self.mixed()
        self.assertEqual([x["row"]["id"] for x in m.rows if x["stream"] == "train"], [r["id"] for r in self.train])

    def test_overall_share_and_split(self):
        m = self.mixed()
        st = m.stats
        biggest = max(RP.count_tokens(r, TOK, "m0") for r in self.train + self.selfr + self.gen)
        replay = st["tokens"]["self"] + st["tokens"]["general"]
        self.assertLessEqual(abs(replay - 0.2 * st["total_tokens"]), biggest)
        self.assertLessEqual(abs(st["tokens"]["self"] - 0.5 * replay), biggest)
        self.assertAlmostEqual(st["replay_share"], 0.2, delta=0.01)

    def test_every_prefix_carries_the_share(self):
        m = self.mixed()
        w = {"train": 0.8, "self": 0.1, "general": 0.1}
        bound = sum(max(RP.count_tokens(r, TOK, "m0") for r in pool) for pool in (self.train, self.selfr, self.gen))
        e, tot = Counter(), 0
        for x in m.rows:
            e[x["stream"]] += x["tokens"]
            tot += x["tokens"]
            for s in w:
                self.assertLessEqual(abs(e[s] - w[s] * tot), bound, (s, tot))

    def test_batches_and_windows(self):
        m = self.mixed()
        batches = RP.pack(m, 2048)
        for b in batches:
            self.assertTrue(sum(x["tokens"] for x in b) <= 2048 or len(b) == 1)
        one = RP.share_report(batches, window=1)
        eight = RP.share_report(batches, window=8)
        self.assertAlmostEqual(eight["mean"], 0.2, delta=0.03)
        self.assertGreaterEqual(eight["within_0.05"], one["within_0.05"])
        self.assertGreaterEqual(eight["within_0.05"], 0.8)

    def test_pack_balanced(self):
        m = self.mixed()
        for B in (2048, 8192):
            bb = RP.pack_balanced(m, B)
            flat = [x for b in bb for x in b]
            self.assertEqual(len(flat), len(m.rows))
            self.assertEqual([x["row"]["id"] for x in flat if x["stream"] == "train"],
                             [x["row"]["id"] for x in m.rows if x["stream"] == "train"])
            self.assertEqual([x["row"]["id"] for x in flat if x["stream"] != "train"],
                             [x["row"]["id"] for x in m.rows if x["stream"] != "train"])
            for b in bb:
                self.assertTrue(sum(x["tokens"] for x in b) <= B or len(b) == 1)
        rep = RP.share_report(RP.pack_balanced(m, 16384))
        self.assertAlmostEqual(rep["mean"], 0.2, delta=0.02)
        self.assertGreaterEqual(rep["within_0.05"], 0.8)

    def test_share_zero_and_only_self(self):
        m = RP.mix(self.train, [], [], tokenizer=TOK, model_key="m0", share=0.0, seed=1)
        self.assertEqual(m.stats["rows"]["self"] + m.stats["rows"]["general"], 0)
        m = self.mixed(self_fraction=1.0)
        self.assertEqual(m.stats["rows"]["general"], 0)
        self.assertGreater(m.stats["rows"]["self"], 0)

    def test_small_pool_cycles(self):
        m = RP.mix(self.train, self.selfr[:10], self.gen[:10], tokenizer=TOK, model_key="m0", share=0.2, seed=3)
        self.assertGreater(m.stats["pool_cycles"]["self"], 1.0)
        ids = [x["row"]["id"] for x in m.rows if x["stream"] == "self"]
        self.assertGreater(len(ids), len(set(ids)))
        # within one cycle, no row repeats
        self.assertEqual(len(set(ids[:10])), 10)

    def test_long_rows_left_out(self):
        m = self.mixed(max_row_tokens=500)
        self.assertTrue(all(x["tokens"] <= 500 for x in m.rows if x["stream"] != "train"))
        self.assertGreater(m.stats["dropped_too_long"].get("general", 0), 0)

    def test_empty_pool_with_weight_raises(self):
        with self.assertRaises(ValueError):
            RP.mix(self.train, [], self.gen, tokenizer=TOK, model_key="m0", share=0.2, self_fraction=0.5)
        with self.assertRaises(ValueError):
            RP.mix(self.train, self.selfr, self.gen, tokenizer=TOK, model_key="m0", share=1.0)

    def test_replay_only_control(self):
        m = RP.mix([], self.selfr, self.gen, tokenizer=TOK, model_key="m0", self_fraction=0.5, seed=2,
                   replay_tokens=50000)
        biggest = max(RP.count_tokens(r, TOK, "m0") for r in self.selfr + self.gen)
        self.assertEqual(m.stats["rows"]["train"], 0)
        self.assertLessEqual(abs(m.stats["total_tokens"] - 50000), 2 * biggest)
        self.assertLessEqual(abs(m.stats["tokens"]["self"] - 0.5 * m.stats["total_tokens"]), biggest)
        with self.assertRaises(ValueError):
            RP.mix(self.train, self.selfr, self.gen, tokenizer=TOK, model_key="m0", replay_tokens=1000)

    def test_uses_cached_counts(self):
        cached = [dict(r, tokens={"m0": 1000}) for r in self.selfr]
        m = RP.mix(self.train, cached, self.gen, tokenizer=TOK, model_key="m0", share=0.2, seed=7)
        self.assertTrue(all(x["tokens"] == 1000 for x in m.rows if x["stream"] == "self"))

    def test_text_training_rows(self):
        train = [{"id": f"t{i}", "text": words(300)} for i in range(50)]
        m = RP.mix(train, self.selfr, self.gen, tokenizer=TOK, model_key="m0", share=0.25, seed=1)
        self.assertAlmostEqual(m.stats["replay_share"], 0.25, delta=0.02)


class Jsonl(unittest.TestCase):
    def test_unicode_line_breaks_round_trip(self):
        rows = [{"id": "a", "messages": [{"role": "user", "content": "x\u2028y\u2029z\x85w"}]}, {"id": "b"}]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.jsonl"
            p.write_text("".join(RP.dumps_line(r) + "\n" for r in rows), encoding="utf-8")
            self.assertEqual(len(p.read_text(encoding="utf-8").splitlines()), 2)
            self.assertEqual(RP.read_jsonl(p), rows)


class SkipLists(unittest.TestCase):
    def test_reads_p8_and_plain(self):
        with tempfile.TemporaryDirectory() as d:
            a = Path(d) / "skip.jsonl"
            a.write_text("\n".join(json.dumps(x) for x in [
                {"id": "dolci:aya_1", "pool": "replay/pool/general_dolci.jsonl"},
                {"id": "blockrow-9", "pool": "training_data"},
                {"id": "tulu0225:x", "pool": "replay/prompts/self_prompts_v.jsonl"}]) + "\n")
            b = Path(d) / "ids.txt"
            b.write_text("dolci:oasst1_2\n\n")
            self.assertEqual(RP.load_skip_ids([a, b]), {"dolci:aya_1", "tulu0225:x", "dolci:oasst1_2"})


if __name__ == "__main__":
    unittest.main()


class P8Skip(unittest.TestCase):
    """Training drops the replay rows on P8's current skip list (harness/replay.py p8_skip_ids; 15 Dec)."""
    def test_skip_list_read_and_checked(self):
        import hashlib
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            work = Path(d)
            sk = work / "eval" / "decontam" / "t" / "skip.jsonl"
            sk.parent.mkdir(parents=True)
            sk.write_text(json.dumps({"id": "self:m0:a", "pool": "replay/self/m0/selfreplay.jsonl"}) + "\n" +
                          json.dumps({"id": "blk:1", "pool": "training_data"}) + "\n")
            res = work / "E1_decontamination.json"
            good = hashlib.sha256(sk.read_bytes()).hexdigest()
            res.write_text(json.dumps({"skip_list": {"path": "WORK/eval/decontam/t/skip.jsonl", "sha256": good}}))
            with mock.patch.object(RP, "WORK", work):
                ids, src = RP.p8_skip_ids(res)
                self.assertEqual(ids, {"self:m0:a"})                     # training-data ids are the builder's
                self.assertEqual(src["sha256"], good)
                res.write_text(json.dumps({"skip_list": {"path": "WORK/eval/decontam/t/skip.jsonl", "sha256": "0" * 64}}))
                with self.assertRaises(RuntimeError):
                    RP.p8_skip_ids(res)
            self.assertEqual(RP.p8_skip_ids(work / "missing.json"), (set(), None))
