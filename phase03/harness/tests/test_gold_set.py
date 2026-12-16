"""Tests of the gold set's statistics and draw helpers (scripts/gold_set.py). CPU only; no run folders are read.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_gold_set -v

Krippendorff's alpha reproduces the worked example of Krippendorff (2011, "Computing Krippendorff's alpha-reliability":
4 coders, 12 units, missing values; nominal 0.743, ordinal 0.815, interval 0.849). Cohen's kappa on small cases; the
pool picker is deterministic for a seed and falls back to the other model when the preferred pool is empty.
"""
import importlib.util
import random
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]


def load():
    spec = importlib.util.spec_from_file_location("gold_set", KIT / "scripts" / "gold_set.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G = load()
EXAMPLE = [[1, 1, 1], [2, 2, 3, 2], [3, 3, 3, 3], [3, 3, 3, 3], [2, 2, 2, 2], [1, 2, 3, 4], [4, 4, 4, 4],
           [1, 1, 2, 1], [2, 2, 2, 2], [5, 5, 5], [1, 1], [3]]


class Alpha(unittest.TestCase):
    def test_worked_example(self):
        self.assertAlmostEqual(G.kripp_alpha(EXAMPLE, "nominal"), 0.743, places=3)
        self.assertAlmostEqual(G.kripp_alpha(EXAMPLE, "ordinal"), 0.815, places=3)
        self.assertAlmostEqual(G.kripp_alpha(EXAMPLE, "interval"), 0.849, places=3)

    def test_perfect_and_none(self):
        self.assertEqual(G.kripp_alpha([[0, 0], [2, 2], [4, 4]]), 1.0)
        self.assertIsNone(G.kripp_alpha([[3]]))

    def test_half_points(self):                         # combined pair scores can be x.5
        a = G.kripp_alpha([[2.5, 3], [0, 0], [4, 4], [1.5, 1], [3, 3]])
        self.assertTrue(0.5 < a < 1.0)

    def test_bootstrap_interval(self):
        units = [[i % 5, i % 5] for i in range(20)] + [[0, 4]]
        lo, hi = G.boot_alpha(units, reps=500)
        self.assertLessEqual(lo, G.kripp_alpha(units))
        self.assertLessEqual(hi, 1.0)


class Kappa(unittest.TestCase):
    def test_cases(self):
        self.assertEqual(G.cohen_kappa([1, 1, 0, 0], [1, 1, 0, 0]), 1.0)
        self.assertEqual(G.cohen_kappa([1, 1, 0, 0], [1, 0, 0, 0]), 0.5)
        self.assertIsNone(G.cohen_kappa([1, 1], [1, 1]))  # chance agreement 1: undefined
        self.assertIsNone(G.cohen_kappa([], []))


class Pick(unittest.TestCase):
    def test_deterministic_and_fallback(self):
        pools = {"m0": ["a", "b", "c"], "m1a": []}
        x = G.pick(random.Random(1), pools, ["m1a", "m0"])
        self.assertEqual(x, G.pick(random.Random(1), pools, ["m1a", "m0"]))
        self.assertEqual(x[0], "m0")
        self.assertEqual(G.pick(random.Random(1), {"m0": ["a"]}, ["m0"], exclude={"a"}), (None, None))


if __name__ == "__main__":
    unittest.main()
