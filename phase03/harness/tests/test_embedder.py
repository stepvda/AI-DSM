"""harness/embedder.py: Qwen3-Embedding-0.6B in MLX (runbook Q83).

The model tests need the weights in the work root (MODELS.json entry "embedder") and use the GPU for a few seconds.
The reference scores are the model card's own example (Sentence Transformers and Transformers, float32); bf16 in MLX
gives them to within 0.002.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from harness import embedder as E
from harness import retrieval as R

try:
    ENTRY = E.model_entry()
    HAVE = (Path(ENTRY["path"]) / "model.safetensors").exists()
except (SystemExit, FileNotFoundError, KeyError):
    ENTRY, HAVE = None, False

QUERIES = ["What is the capital of China?", "Explain gravity"]
DOCS = ["The capital of China is Beijing.",
        "Gravity is a force that attracts two bodies towards each other. It gives weight to physical objects and is "
        "responsible for the movement of planets around the sun."]
CARD_SCORES = np.array([[0.7645568251609802, 0.14142508804798126], [0.13549736142158508, 0.5999549627304077]])


class Plain(unittest.TestCase):
    def test_query_text(self):
        self.assertEqual(E.query_text("Find it", "where?"), "Instruct: Find it\nQuery:where?")

    def test_no_embedder_named(self):
        with mock.patch.dict(R.CFG, {"embedder": None}):
            self.assertIsNone(E.load())

    def test_unknown_embedder(self):
        with mock.patch.dict(R.CFG, {"embedder": "some-other-model"}):
            with self.assertRaises(SystemExit):
                E.load()

    def test_no_models_entry(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "MODELS.json"
            p.write_text(json.dumps({"m0": {}}))
            with self.assertRaises(SystemExit):
                E.model_entry(p)

    def test_config_task(self):
        self.assertTrue(R.CFG.get("embed_query_task"))
        self.assertNotIn("\n", R.CFG["embed_query_task"])


@unittest.skipUnless(HAVE, "needs Qwen3-Embedding-0.6B in the work root (MODELS.json entry 'embedder')")
class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = E.Qwen3Embedder(task=E.CARD_TASK)

    def test_model_card_scores(self):
        s = self.e.embed_queries(QUERIES) @ self.e.embed_documents(DOCS).T
        self.assertLess(float(np.abs(s - CARD_SCORES).max()), 0.005)

    def test_unit_length_and_shape(self):
        v = self.e.embed_documents(DOCS + ["", "x"])
        self.assertEqual(v.shape, (4, 1024))
        self.assertEqual(v.dtype, np.float32)
        np.testing.assert_allclose(np.linalg.norm(v, axis=1), 1.0, atol=1e-5)

    def test_eos_as_the_tokenizer_appends_it(self):
        for t in DOCS:
            self.assertEqual(self.e.ids([t])[0], self.e.tok.encode(t, add_special_tokens=True).ids)

    def test_cut_to_max_tokens(self):
        e = self.e
        old = e.max_tokens
        try:
            e.max_tokens = 8
            ids = e.ids([DOCS[1]])[0]
            self.assertEqual(len(ids), 8)
            self.assertEqual(ids[-1], e.eos)
        finally:
            e.max_tokens = old

    def test_padding_does_not_change_vectors(self):
        texts = DOCS + QUERIES + ["a much longer text " * 40]
        alone = np.vstack([self.e.embed_documents([t]) for t in texts])
        mixed = self.e.embed_documents(texts)
        self.assertLess(float(np.abs(alone - mixed).max()), 0.01)
        # bf16 rounding differs with the batch shape (cosine 0.9998 on 15 Dec); in float32 the same check gives
        # 0.999999 and a largest difference of 0.00016, so the padding itself does not reach the vectors.
        self.assertGreater(float(np.min(np.sum(alone * mixed, axis=1))), 0.999)

    def test_order_kept(self):
        v = self.e.embed_documents(DOCS[::-1])
        w = self.e.embed_documents(DOCS)
        np.testing.assert_allclose(v[::-1], w, atol=0.01)

    def test_small_token_budget_splits_batches(self):
        e = self.e
        old = e.batch_tokens
        try:
            e.batch_tokens = 1
            v = e.embed_documents(DOCS)
        finally:
            e.batch_tokens = old
        np.testing.assert_allclose(v, e.embed_documents(DOCS), atol=0.01)

    def test_wrong_weights_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "MODELS.json"
            p.write_text(json.dumps({"embedder": dict(ENTRY, weights_sha256={"model.safetensors": "0" * 64})}))
            with self.assertRaises(SystemExit):
                E.Qwen3Embedder(models=p)


if __name__ == "__main__":
    unittest.main()
