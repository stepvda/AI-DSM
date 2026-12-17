"""Gemma 4's output format (16 Dec 2026): its thought-channel blocks and its own tool-call tokens.

The SB-Bench T0 run of m1b (Gemma 4) read 0 of 400 tool calls in registry mode and missed requirement sheets that
followed a thought block; these tests hold the fix (harness.chat.strip_reasoning, the decoder's rows, the parsers)."""
import unittest

from harness import retention
from harness.chat import strip_reasoning
from harness.sbbench import parse_sheet
from harness.sbbench_tools import parse_reply

EMPTY = "<|channel>thought\n<channel|>"


class StripReasoning(unittest.TestCase):
    def test_empty_and_full_blocks(self):
        self.assertEqual(strip_reasoning(EMPTY + "FINAL: B"), "FINAL: B")
        self.assertEqual(strip_reasoning("<|channel>thought\nI should look.\n<channel|>FINAL: B"), "FINAL: B")
        self.assertEqual(strip_reasoning(EMPTY + "a" + EMPTY + "b"), "ab")

    def test_untouched(self):
        for s in ["FINAL: B", "", "width/<|channel>/width", "<think></think>x"]:
            self.assertEqual(strip_reasoning(s), s)
        self.assertEqual(strip_reasoning(None), "")


class GemmaToolCalls(unittest.TestCase):
    def test_native_call_after_thought_block(self):
        p = parse_reply(EMPTY + '<|tool_call>call:get_card {"block": "domains"}<tool_call|>')
        self.assertEqual((p.kind, p.name, p.args), ("tool", "get_card", {"block": "domains"}))

    def test_gemma_string_quotes_and_bare_keys(self):
        p = parse_reply('<|tool_call>call:get_interface{block:<|"|>ovm-api<|"|>,name:<|"|>/api/x<|"|>}<tool_call|>')
        self.assertEqual((p.kind, p.args), ("tool", {"block": "ovm-api", "name": "/api/x"}))

    def test_unknown_tool_is_an_error(self):
        p = parse_reply('<|tool_call>call:nope {"a": 1}<tool_call|>')
        self.assertEqual(p.kind, "error")

    def test_mixed_tool_prefix(self):   # 17 Dec: m1b's T0 registry SB-X 01 and 05 wrote call:TOOL:name
        p = parse_reply('<|tool_call>call:TOOL:search_blocks {"need": "email"}<tool_call|>')
        self.assertEqual((p.kind, p.name, p.args), ("tool", "search_blocks", {"need": "email"}))
        p = parse_reply('<|tool_call>call:TOOL: nope {"a": 1}<tool_call|>')
        self.assertEqual((p.kind, p.name), ("error", "nope"))

    def test_first_call_wins(self):
        p = parse_reply('TOOL: get_card {"block": "a"}\n<|tool_call>call:get_card {"block": "b"}<tool_call|>')
        self.assertEqual(p.args, {"block": "a"})

    def test_final_after_thought_block(self):
        p = parse_reply(EMPTY + "FINAL: the answer")
        self.assertEqual((p.kind, p.answer), ("final", "the answer"))


class Sheets(unittest.TestCase):
    def test_sheet_after_thought_block(self):
        sh = parse_sheet(EMPTY + 'SHEET: {"business": "x", "requirements": [{"id": "R1", "text": "y"}]}')
        self.assertIsNotNone(sh)


class Retention(unittest.TestCase):
    def test_clean_reply(self):
        self.assertEqual(retention.clean_reply(EMPTY + "Mom finds my room<turn|>"), "Mom finds my room")


if __name__ == "__main__":
    unittest.main()


class BlockedReasoningOpener(unittest.TestCase):
    """With thinking off the decoder never writes a reasoning opener (16 Dec 2026: m1b looped on empty thought
    blocks under greedy decoding in SB-Bench T0 registry mode)."""

    class Tok:
        def __init__(self, vocab, template):
            self.vocab, self.chat_template = vocab, template

        def get_vocab(self):
            return dict(self.vocab)

    def test_blocked_ids_rule(self):
        from harness import chat
        gemma = self.Tok({"<|channel>": 100, "<channel|>": 101, "a": 5}, "{{ '<|channel>thought\\n<channel|>' }}")
        qwen = self.Tok({"<think>": 151667, "a": 5}, "{{ '<think>\\n\\n</think>' }}")
        olmo = self.Tok({"a": 5}, "{{ messages }}")
        stray = self.Tok({"<think>": 9}, "{{ messages }}")            # a token the template never uses
        self.assertEqual(chat.blocked_ids(gemma), [100])
        self.assertEqual(chat.blocked_ids(qwen), [151667])
        self.assertEqual(chat.blocked_ids(olmo), [])
        self.assertEqual(chat.blocked_ids(stray), [])
        old = chat.THINKING
        try:
            chat.THINKING = True
            self.assertEqual(chat.blocked_ids(gemma), [])
        finally:
            chat.THINKING = old

    def test_block_mask(self):
        import mlx.core as mx
        from harness.generate import block_mask
        self.assertIsNone(block_mask(8, []))
        self.assertIsNone(block_mask(8, None))
        self.assertIsNone(block_mask(8, [151667]))                     # beyond a tiny model's vocabulary
        m = block_mask(8, [2, 5]).tolist()
        self.assertEqual([i for i, v in enumerate(m) if v == float("-inf")], [2, 5])
        logits = mx.array([[0.0, 1.0, 9.0, 3.0, 0.0, 8.0, 0.0, 0.0]], dtype=mx.bfloat16)
        self.assertEqual(mx.argmax(logits + block_mask(8, [2, 5], logits.dtype), axis=-1).tolist(), [3])

    def test_decode_never_writes_a_blocked_token(self):
        """A fake model that always prefers token 3, then 4: blocked 3 gives 4s, unblocked gives 3s; the same
        call with an id the model never picks (7) gives the unblocked output exactly."""
        import mlx.core as mx
        from harness import generate as g

        class Fake:
            layers = [None]

            def __call__(self, x, cache=None):
                row = mx.array([0.0, 0.0, 0.0, 5.0, 4.0, 0.0, 0.0, 0.0])
                return mx.broadcast_to(row, (x.shape[0], x.shape[1], 8))
        out = g._decode(Fake(), [[1]], 4, True, {0}, batch=1)
        self.assertEqual(out[0], ([3, 3, 3, 3], "length"))
        self.assertEqual(g._decode(Fake(), [[1]], 4, True, {0}, batch=1, blocked=[3])[0], ([4, 4, 4, 4], "length"))
        self.assertEqual(g._decode(Fake(), [[1]], 4, True, {0}, batch=1, blocked=[7])[0], out[0])


class RealTokenizers(unittest.TestCase):
    """The study's own tokenizers: only m1b (Gemma 4, <|channel> = 100) and m1a (Qwen3, <think>) have an opener."""

    def test_study_models(self):
        import json
        from harness import chat, formats
        from harness.common import MODELS
        man = MODELS / "MODELS.json"
        if not man.exists():
            self.skipTest("no models")
        paths = json.loads(man.read_text(encoding="utf-8"))
        want = {"m0": [], "m1a": [151667], "m1b": [100], "m2": []}
        for key, ids in want.items():
            if key not in paths:
                continue
            with self.subTest(model=key):
                self.assertEqual(chat.blocked_ids(formats.load_tokenizer(key)), ids)


class NoVocabulary(unittest.TestCase):
    def test_toy_tokenizer_masks_nothing(self):
        from harness import chat

        class Toy:
            chat_template = "<|channel>"
        self.assertEqual(chat.blocked_ids(Toy()), [])
