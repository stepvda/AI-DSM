"""Tests for harness/formats.py (P7): row selection, the plain and chat encodings with their loss masks for the four
subject models' tokenizers (tokenizer files only: no weights, no GPU), packing. Synthetic rows only.

Run: cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_formats -v
"""
import unittest

import mlx.core as mx

mx.set_default_device(mx.cpu)

import numpy as np  # noqa: E402

from harness import chat  # noqa: E402
from harness import formats as F  # noqa: E402
from harness.common import MODELS, jload  # noqa: E402

KEYS = ["m0", "m1a", "m1b", "m2"]
MAN = jload(MODELS / "MODELS.json", {}) or {}
TOK = {}


def tok(key):
    if key not in TOK:
        TOK[key] = F.load_tokenizer(key)
    return TOK[key]


def f1(i, block="blk", n=40, split="train", family="S07", fmt="F1"):
    return {"id": f"{block}:{family}:{i}", "block": block, "family": family, "format": fmt, "split": split,
            "header": f"<<block: {block} | path: src/file{i}.ts | kind: code>>",
            "text": " ".join(f"word{j % 17} value{j}" for j in range(n)), "sha256": str(i)}


def chat_row(i, block="blk", fmt="F2", turns=1):
    msgs = []
    for t in range(turns):
        msgs += [{"role": "user", "content": f"Question {t} about block {block} number {i}?"},
                 {"role": "assistant", "content": f"Answer {t}: block {block} handles item {i}."}]
    return {"id": f"{block}:{fmt}:{i}", "block": block, "family": "S01", "format": fmt, "split": "train",
            "messages": msgs, "sha256": str(i)}


@unittest.skipUnless(all(k in MAN for k in KEYS), "the four subject models' folders are needed")
class TestEncoding(unittest.TestCase):
    def test_plain_specials_per_family(self):
        want = {"m0": (None, "<|endoftext|>"), "m1a": (None, "<|endoftext|>"), "m1b": ("<bos>", "<eos>"),
                "m2": (None, "<|endoftext|>")}
        for k in KEYS:
            enc = F.Encoder(tok(k), k, seq_len=2048)
            t = enc.tok
            bos, end = want[k]
            self.assertEqual(enc.bos, t.convert_tokens_to_ids(bos) if bos else None, k)
            self.assertEqual(enc.doc_end, t.convert_tokens_to_ids(end), k)
            (ids, mask), = enc.plain(f1(1))
            self.assertEqual(ids[-1], enc.doc_end)
            self.assertEqual(mask[0], 0)
            self.assertTrue(all(m == 1 for m in mask[1:]))
            if bos:
                self.assertEqual(ids[0], enc.bos)
            text = t.decode(ids, skip_special_tokens=True)
            self.assertIn("src/file1.ts", text)
            self.assertIn("value39", text)

    def test_plain_long_row_windows(self):
        for k in ("m0", "m1b"):
            enc = F.Encoder(tok(k), k, seq_len=128)
            row = f1(2, n=400)
            wins = enc.plain(row)
            self.assertGreater(len(wins), 2)
            head = enc.enc(row["header"] + "\n")
            pre = ([enc.bos] if enc.bos is not None else []) + head
            body = []
            for ids, mask in wins:
                self.assertLessEqual(len(ids), enc.L)
                self.assertEqual(ids[:len(pre)], pre)                 # every window starts with the header
                self.assertEqual(mask[0], 0)
                body += ids[len(pre):]
            self.assertEqual(body[-1], enc.doc_end)
            self.assertEqual(body[:-1], enc.enc(row["text"]))         # nothing lost, nothing repeated

    def test_chat_prompt_is_the_generation_prompt(self):
        """The context is exactly what generation sees; the trained part is the answer and the end of turn."""
        for k in KEYS:
            enc = F.Encoder(tok(k), k)
            for turns in (1, 2):
                msgs = chat_row(3, turns=turns)["messages"]
                ids, mask = enc.chat(msgs)
                prompt = chat.encode(tok(k), k, msgs[:-1], add_generation_prompt=True)
                self.assertEqual(ids[:len(prompt)], prompt, k)
                self.assertTrue(all(m == 0 for m in mask[:len(prompt)]), k)
                trained = [i for i, m in zip(ids, mask) if m]
                self.assertIn(trained[-1], enc.turn_end, k)            # the end-of-turn token is learned
                self.assertEqual(enc.tok.decode(trained[:-1]), msgs[-1]["content"], k)
                first = mask.index(1)
                self.assertEqual(sum(mask[first:]), len(trained))      # one contiguous trained span
                self.assertEqual(mask[first:first + len(trained)], [1] * len(trained))

    def test_chat_matches_encode_with_mask_where_it_works(self):
        for k in ("m0", "m1a", "m2"):
            enc = F.Encoder(tok(k), k)
            msgs = chat_row(4)["messages"]
            ids, mask = enc.chat(msgs)
            ids2, mask2 = chat.encode_with_mask(tok(k), k, msgs)
            self.assertEqual(ids, ids2, k)
            n = len(mask) - mask[::-1].index(1)
            self.assertEqual(mask[:n], mask2[:n], k)                  # only the text after the end of turn differs
            self.assertTrue(all(m == 0 for m in mask[n:]))

    def test_answer_whitespace_as_the_template_writes_it(self):
        """17 Dec 2026: an answer that starts with a newline and ends with other whitespace (13 general replay rows);
        Qwen3's template drops only the leading newlines. Every model trains on the answer as its template writes it."""
        for k in KEYS:
            enc = F.Encoder(tok(k), k)
            for ans in ("\nAnswer text. ", "\n  Answer text.\n", "\n\nAnswer text.\n\n\n"):
                msgs = [{"role": "user", "content": "Question?"}, {"role": "assistant", "content": ans}]
                ids, mask = enc.chat(msgs)
                trained = enc.tok.decode([i for i, m in zip(ids, mask) if m][:-1])
                self.assertIn(trained, (ans, ans.strip(), ans.lstrip("\n")), (k, ans))
                self.assertIn("Answer text.", trained)

    def test_gemma4_where_encode_with_mask_raises(self):
        enc = F.Encoder(tok("m1b"), "m1b")
        msgs = chat_row(5)["messages"]
        with self.assertRaises(ValueError):
            chat.encode_with_mask(tok("m1b"), "m1b", msgs)
        ids, mask = enc.chat(msgs)
        text = enc.tok.decode(ids)
        self.assertIn("<|channel>thought", text)                       # the generation prompt's empty thought channel
        trained = enc.tok.decode([i for i, m in zip(ids, mask) if m])
        self.assertEqual(trained, msgs[-1]["content"] + "<turn|>")

    def test_system_prompt_and_f6_history(self):
        for k in KEYS:
            enc = F.Encoder(tok(k), k)
            row = {"id": "b:S09:1", "block": "b", "family": "S09", "format": "F6", "split": "train",
                   "header": "<<block: B | commit abc>>",
                   "text": "Change request (commit message): fix the timer\n\nPatch (1 file(s), 2 changed lines):\n"
                           "diff --git a/x.ts b/x.ts\n-old\n+new\n"}
            (ids, mask), = enc.row(row)
            msgs = F.f6_history_messages(row)
            self.assertTrue(msgs[1]["content"].startswith("Patch (1 file"))
            self.assertIn("fix the timer", msgs[0]["content"])
            self.assertIn("+new", enc.tok.decode([i for i, m in zip(ids, mask) if m]))
            ids_s, mask_s = enc.chat(chat_row(6)["messages"], system="You are terse.")
            self.assertIn("You are terse.", enc.tok.decode(ids_s))

    def test_too_long_chat_rows_are_dropped_and_counted(self):
        enc = F.Encoder(tok("m0"), "m0", seq_len=32)
        row = chat_row(7)
        row["messages"][-1]["content"] = "long " * 200
        self.assertEqual(enc.row(row), [])
        self.assertEqual(enc.stats["chat_too_long"], 1)


class TestSelection(unittest.TestCase):
    def setUp(self):
        self.held = sorted(F.heldout_blocks())[0]
        self.dev = sorted(F.dev_blocks())[0]
        self.rows = [f1(1, "trainblk"), f1(2, "trainblk", fmt="F6"), f1(3, self.held, split="heldout"),
                     f1(4, self.held), f1(5, self.dev), f1(6, "trainblk"), f1(7, "trainblk", split="other")]

    def test_heldout_never_returned(self):
        for split in ("train", "dev"):
            sel = F.select_rows(["F1", "F6"], split=split, rows=self.rows, near_dups=set())
            self.assertFalse(any(r["block"] == self.held for r in sel.rows))
        sel = F.select_rows(["F1"], split="train", rows=self.rows, near_dups=set())
        self.assertEqual(sel.counts["split_refused"], 1)               # a 'train' row of a held-out block
        self.assertEqual(sel.counts["split_heldout"], 1)
        with self.assertRaises(ValueError):
            F.select_rows(["F1"], split="heldout", rows=self.rows)

    def test_splits_formats_near_duplicates_and_exclusions(self):
        sel = F.select_rows(["F1"], split="train", rows=self.rows, near_dups={"trainblk:S07:6"})
        self.assertEqual([r["id"] for r in sel.rows], ["trainblk:S07:1"])
        self.assertEqual(sel.counts["near_duplicate"], 1)
        self.assertEqual(sel.counts["other_format"], 1)
        dev = F.select_rows(["F1"], split="dev", rows=self.rows, near_dups=set())
        self.assertEqual([r["block"] for r in dev.rows], [self.dev])
        ex = F.select_rows(["F1"], split="train", rows=self.rows, near_dups=set(), exclude_ids={"trainblk:S07:1"})
        self.assertEqual([r["id"] for r in ex.rows], ["trainblk:S07:6"])
        self.assertEqual(ex.counts["loss_set"], 1)
        m1, m2 = sel.manifest(), F.select_rows(["F1"], split="train", rows=list(reversed(self.rows)),
                                               near_dups={"trainblk:S07:6"}).manifest()
        self.assertEqual(m1["rows_sha256"], m2["rows_sha256"])         # independent of the file order

    def test_sample_is_fixed_and_order_free(self):
        rows = [f1(i, "trainblk") for i in range(50)]
        a = F.sample_ids(rows, 10, "seed")
        b = F.sample_ids(list(reversed(rows)), 10, "seed")
        self.assertEqual([r["id"] for r in a], [r["id"] for r in b])
        c = F.sample_ids(rows, 10, "other seed")
        self.assertNotEqual([r["id"] for r in a], [r["id"] for r in c])
        d = F.sample_ids(rows, 10, "seed", fits=lambda r: int(r["id"].split(":")[-1]) % 2 == 0)
        self.assertTrue(all(int(r["id"].split(":")[-1]) % 2 == 0 for r in d))

    def test_expert_groups(self):
        self.assertEqual(F.expert_group(f1(1, family="S07")), "code")
        self.assertEqual(F.expert_group(f1(1, family="S01")), "knowledge")
        self.assertEqual(F.expert_group(f1(1, family="S09")), "code")
        self.assertEqual(F.expert_group(chat_row(1, fmt="F2")), "knowledge")
        self.assertEqual(F.expert_group(chat_row(1, fmt="F4")), "dialogue")
        self.assertEqual(F.expert_group(chat_row(1, fmt="F5")), "planning")
        self.assertEqual(F.expert_group(chat_row(1, fmt="F6")), "code")
        self.assertIsNone(F.expert_group({"stream": "general", "id": "g"}))


class TestPacking(unittest.TestCase):
    def test_pack(self):
        items = [([7] * n, [0] + [1] * (n - 1), "train" if i % 3 else "general")
                 for i, n in enumerate([5, 9, 3, 12, 7, 2, 11, 4])]
        pk = F.pack(items, 16, pad_id=0, open_bins=2)
        self.assertEqual(pk.ids.shape[1], 16)
        self.assertEqual(int((pk.ids == 7).sum()), sum(len(i) for i, _, _ in items))   # every token once
        self.assertEqual(int(pk.mask.sum()), sum(sum(m) for _, m, _ in items))         # every trained target
        self.assertTrue((pk.mask[:, 0] == 0).all())
        self.assertTrue(((pk.ids == 0) <= (pk.mask == 0)).all())                       # padding never trained
        self.assertEqual(sum(sum(s.values()) for s in pk.streams), pk.stats["tokens"])
        with self.assertRaises(ValueError):
            F.pack([([1] * 17, [1] * 17, "train")], 16, pad_id=0)
        self.assertEqual(F.steps_of(pk, 3), [list(range(i, min(i + 3, len(pk)))) for i in range(0, len(pk), 3)])

    def test_pack_keeps_rows_whole_and_local(self):
        rng = np.random.default_rng(0)
        items = [([i + 1] * int(n), [0] + [1] * (int(n) - 1), "train") for i, n in enumerate(rng.integers(50, 900, 300))]
        pk = F.pack(items, 2049, pad_id=0, open_bins=32)
        where = {}
        for s in range(len(pk)):
            for v in set(pk.ids[s].tolist()) - {0}:
                where.setdefault(v, set()).add(s)
        self.assertTrue(all(len(v) == 1 for v in where.values()))      # no row is split across sequences
        pos = [next(iter(where[i + 1])) for i in range(len(items))]
        self.assertLessEqual(max(abs(p - i * len(pk) / len(items)) for i, p in enumerate(pos)), 40)
        self.assertGreater(pk.stats["fill"], 0.9)


if __name__ == "__main__":
    unittest.main()
