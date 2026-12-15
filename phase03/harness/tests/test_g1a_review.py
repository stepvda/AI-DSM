"""Tests of the G1a review kit (scripts/g1a_review.py; design 6.7). CPU only, no model, no registry.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_g1a_review -v

Draw: the 30 cards are a seeded sample, stable for the same cards; Sheet: one row per narrative item plus one
"missing" row per card, and the CSV survives a round trip with the BOM spreadsheets need; Score: counts and error
rates of the marks, blanks and unknown words counted, never guessed.
"""
import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("g1a_review", KIT / "scripts" / "g1a_review.py")
G = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(G)

CARD = {"id": "blk", "one_line": "Tickets and queues for support teams",
        "functions": ["Create tickets", "Assign tickets to queues"], "entities": ["blk_tickets"],
        "extension_points": ["Queue rules: routing per team"], "strengths": [], "gaps": ["No SLA timers"],
        "events": None, "market_position": None}


class Draw(unittest.TestCase):
    def test_seeded_and_stable(self):
        blocks = [f"b{i:02d}" for i in range(61)]
        a = G.draw(blocks, 20261123)
        self.assertEqual(len(a), 30)
        self.assertEqual(a, G.draw(list(reversed(blocks)), 20261123))      # order of the input does not matter
        self.assertNotEqual(a, G.draw(blocks, 1))
        self.assertEqual(a, sorted(a))

    def test_fewer_cards_than_thirty(self):
        self.assertEqual(G.draw(["x", "y"], 5), ["x", "y"])


class Sheet(unittest.TestCase):
    def test_items(self):
        it = G.card_items(CARD)
        self.assertEqual([f for f, _, _ in it], ["one_line", "functions", "functions", "entities",
                                                 "extension_points", "gaps"])
        self.assertEqual(it[2], ("functions", 2, "Assign tickets to queues"))

    def test_rows_and_round_trip(self):
        rows = G.sheet_rows({"blk": CARD, "abc": {"one_line": "x", "functions": ["y"]}}, {"blk": "repo:app"})
        self.assertEqual([r["block"] for r in rows][:3], ["abc", "abc", "abc"])    # blocks in order
        self.assertEqual(rows[2]["field"], "missing")
        self.assertEqual([r["row"] for r in rows], list(range(1, len(rows) + 1)))
        self.assertEqual(sum(r["field"] == "missing" for r in rows), 2)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.csv"
            with open(p, "w", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=G.COLUMNS)
                w.writeheader()
                w.writerows(rows)
            self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"))
            back = G.read_sheet(p)
            self.assertEqual(list(back[0]), G.COLUMNS)                          # the BOM is not in the first name
            self.assertEqual(len(back), len(rows))
            self.assertEqual(G.filled(back), 0)


class Heldout(unittest.TestCase):
    def test_outside_draw(self):
        cards = {"a": {"split": "train"}, "b": {"split": "heldout (proposed)"}, "c": {"split": "heldout"},
                 "d": {"split": None}, "e": {"split": "heldout"}}
        self.assertEqual(G.heldout_outside_draw(cards, ["a", "c"]), ["b", "e"])
        self.assertEqual(G.heldout_outside_draw(cards, []), ["b", "c", "e"])

    def test_write_sheet_sets_aside(self):
        rows = G.sheet_rows({"blk": CARD}, {})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "h.csv"
            G.write_sheet(p, rows)
            G.write_sheet(p, rows[:2])
            self.assertEqual(len(G.read_sheet(p)), 2)
            aside = list((Path(d) / "_set_aside").glob("h.*.csv"))
            self.assertEqual(len(aside), 1)
            self.assertEqual(len(G.read_sheet(aside[0])), len(rows))


class Score(unittest.TestCase):
    def rows(self):
        r = G.sheet_rows({"blk": CARD, "abc": {"one_line": "x", "functions": ["y", "z"]}}, {})
        # abc: one_line, 2 functions, missing; blk: one_line, 2 functions, entity, extension point, gap, missing
        marks = ["ok", "wrong", "ok", "none", "OK ", "ok", "unsure", "", "maybe", "ok", "some"]
        for row, m in zip(r, marks):
            row["verdict"] = m
        return r

    def test_counts(self):
        s = G.score_rows(self.rows())
        f = s["fields"]
        self.assertEqual(s["cards"], 2)
        self.assertEqual(f["all_items"]["ok"], 5)                         # "OK " counts as ok
        self.assertEqual(f["all_items"]["wrong"], 1)
        self.assertEqual(f["all_items"]["unsure"], 1)
        self.assertEqual(f["all_items"]["blank"], 1)
        self.assertEqual(f["all_items"]["unknown"], 1)                    # "maybe" is counted, not read as a mark
        self.assertEqual(f["all_items"]["error_rate"], 0.1667)
        self.assertEqual(f["functions"]["wrong"], 1)
        self.assertEqual(f["missing"], {"none": 1, "some": 1})
        self.assertEqual(s["cards_with_wrong_item"], 1)
        self.assertEqual(s["cards_missing_a_function"], 1)
        self.assertFalse(s["complete"])
        self.assertEqual(s["rows_not_marked"], 2)

    def test_complete(self):
        r = G.sheet_rows({"abc": {"one_line": "x"}}, {})
        r[0]["verdict"], r[1]["verdict"] = "ok", "none"
        s = G.score_rows(r)
        self.assertTrue(s["complete"])
        self.assertEqual(s["fields"]["all_items"]["error_rate"], 0.0)

    def test_wilson(self):
        lo, hi = G.wilson(0, 30)
        self.assertEqual(lo, 0.0)
        self.assertAlmostEqual(hi, 0.1135, places=3)
        self.assertIsNone(G.wilson(0, 0))


if __name__ == "__main__":
    unittest.main()
