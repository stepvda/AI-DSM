"""Tests of the P5 install (scripts/p5_install.py) and of the readers of installed rows (harness/formats.py row_files,
scripts/decontaminate.py previously_skipped_files). CPU only, no model, no registry; temporary folders only.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_p5_install -v

Rows: a row as P5 writes it passes; a changed text, a row in the wrong file, a repeated id or a foreign source is a
problem. Run: a changed or unlisted file is a problem. Cards: the builder keeps its own fields, P5 gives the rest, the
pending note goes. Plan: held-out rows are refused, skip-listed rows left out, rows with a problem never installed.
Write: rows, cards and manifest are written, a block without rows now has its old file set aside, the readers read
exactly the files the manifest names, and a changed file stops them.
"""
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from harness import formats as F

KIT = Path(__file__).resolve().parents[2]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, KIT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


I = _load("p5_install")
DC = _load("decontaminate")
MAN = {"version": "knowgen-test"}


def row(block, fmt, item, k, q="Can it send invoices?", a="Yes, through POST /invoices.", **kw):
    text = q + "\n\n" + a
    r = {"id": f"p5:{block}:{fmt}:{item}:{k}", "block": block, "family": "P5", "format": fmt, "kind": "test",
         "messages": [{"role": "user", "content": q}, {"role": "assistant", "content": a}], "header": "",
         "text": text, "tokens": 12, "derived": True, "split": "train",
         "sha256": hashlib.sha256(text.encode()).hexdigest(),
         "source": {"teacher": "J2", "protocol_version": "abc", "config_version": "knowgen-test"}}
    r.update(kw)
    return r


def write_keep(path, text):            # as scripts/p5_derive.py write_keep, in a temporary folder
    path = Path(path)
    if path.exists():
        if path.read_text(encoding="utf-8") == text:
            return
        aside = path.parent / "_set_aside" / f"{path.stem}.{len(list(path.parent.glob('_set_aside/*')))}{path.suffix}"
        aside.parent.mkdir(parents=True, exist_ok=True)
        path.rename(aside)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class Rows(unittest.TestCase):
    def kinds(self, rows):
        return sorted(k for k, _ in I.check_rows(rows, MAN, "J2", "abc"))

    def test_good_rows_pass(self):
        self.assertEqual(self.kinds({("F2", "blk"): [row("blk", "F2", "fn00", 0), row("blk", "F2", "fn00", 1)],
                                     ("F10", "blk"): [row("blk", "F10", "inv00", 0)]}), [])

    def test_changed_text(self):
        r = row("blk", "F2", "fn00", 0)
        r["text"] = r["text"].replace("invoices", "orders")
        self.assertEqual(self.kinds({("F2", "blk"): [r]}), ["row_sha256", "row_text_not_messages"])

    def test_wrong_file_twice_and_foreign_source(self):
        r1, r2 = row("blk", "F2", "fn00", 0), row("blk", "F2", "fn00", 0)
        r3 = row("other", "F2", "fn01", 0)
        r4 = row("blk", "F2", "fn02", 0, source={"teacher": "J1", "protocol_version": "abc",
                                                 "config_version": "knowgen-test"})
        self.assertEqual(self.kinds({("F2", "blk"): [r1, r2, r3, r4]}),
                         ["row_id_twice", "row_not_its_file", "row_source"])

    def test_marks(self):
        self.assertEqual(self.kinds({("F2", "blk"): [row("blk", "F2", "fn00", 0, split="heldout")]}), ["row_marks"])
        self.assertEqual(self.kinds({("F5", "blk"): [row("blk", "F5", "x", 0)]}), ["row_format_folder"])


class Run(unittest.TestCase):
    def test_changed_and_unlisted(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "cards").mkdir()
            (root / "rows" / "F2").mkdir(parents=True)
            (root / "cards" / "blk.json").write_text("{}")
            (root / "rows" / "F2" / "blk.jsonl").write_text("")
            man = {"files": {"cards/blk.json": {"sha256": I.sha256_file(root / "cards" / "blk.json")},
                             "rows/F2/blk.jsonl": {"sha256": "0" * 64}, "facts/gone.jsonl": {"sha256": "0" * 64}}}
            (root / "rows" / "F2" / "new.jsonl").write_text("")
            self.assertEqual(sorted(k for k, _ in I.check_whole(root, man)),
                             ["run_file_changed", "run_file_missing", "run_file_unlisted"])


class Cards(unittest.TestCase):
    def test_merge(self):
        builder = {"id": "blk", "name": "Blk", "one_line": "builder line", "repo": "r", "split": "train",
                   "interfaces_found": {"routes": 3}, "families": {"S01": {}}, "functions": None, "gaps": None,
                   "pending": "P5 writes these"}
        p5 = {"id": "blk", "name": "Blk", "split": "train", "families": {"S01": {"rows": 99}}, "one_line": "teacher line",
              "functions": ["Send invoices"], "provenance": {"derived": True}}
        m = I.merged_card(builder, p5)
        self.assertNotIn("pending", m)
        self.assertEqual(m["families"], {"S01": {}})                 # the builder's own field wins
        self.assertEqual((m["one_line"], m["functions"], m["gaps"]), ("teacher line", ["Send invoices"], None))
        again = I.merged_card(m, {"id": "blk", "functions": ["Other"]})  # a re-install: old P5 fields become None
        self.assertEqual((again["functions"], again["provenance"], again["one_line"]), (["Other"], None, None))

    def test_check_cards(self):
        self.assertEqual(I.check_cards({"a": {"id": "a", "name": "A", "split": "train"},
                                        "b": {"id": "b", "name": "B", "split": "train"},
                                        "c": {"id": "c"}},
                                       {"a": {"id": "a", "name": "A", "split": "train"},
                                        "b": {"id": "b", "name": "B", "split": "heldout"}}),
                         [("card_split_differs", "b"), ("card_no_builder_card", "c")])

    def test_registry_sync(self):
        self.assertEqual(I.check_registry_sync(("t1", "x"), {"built": "t1"}, "y"), [])
        self.assertTrue(I.check_registry_sync(("t0", "y"), {"built": "t1"}, "y"))
        self.assertEqual(I.check_registry_sync((None, "y"), {"built": "t1"}, "y"), [])     # an older registry
        self.assertTrue(I.check_registry_sync((None, "x"), {"built": "t1"}, "y"))


class Corrections(unittest.TestCase):
    """G1a corrections (runbook Q93, 16 Dec): items marked wrong leave the card, with the F2 rows made from them."""

    def setUp(self):
        import hashlib as h
        self.sha = lambda t: h.sha256(t.encode("utf-8")).hexdigest()
        self.cards = {"b1": {"functions": ["Send invoices", "Fly to the moon", "Track time"],
                             "entities": [{"name": "Invoice", "purpose": "invoices"}, {"name": "Rocket", "purpose": "x"}],
                             "gaps": ["No tests"]}}
        self.facts = {"b1": [{"id": "fn00", "kind": "function", "text": "Send invoices"},
                             {"id": "fn01", "kind": "function", "text": "Fly to the moon"},
                             {"id": "enab12", "kind": "entity", "name": "Rocket"}]}
        self.rows = {("F2", "b1"): [row("b1", "F2", "fn00", 0), row("b1", "F2", "fn01", 0), row("b1", "F2", "fn01", 1),
                                    row("b1", "F2", "enab12", 0)],
                     ("F10", "b1"): [row("b1", "F10", "inv1", 0)]}

    def item(self, field, n, text):
        return {"sheet": "cards", "row": 1, "block": "b1", "field": field, "n": n, "item_sha256": self.sha(text)}

    def test_removes_items_and_their_rows(self):
        corr = {"items": [self.item("functions", 2, "Fly to the moon"),
                          self.item("entities", 2, json.dumps({"name": "Rocket", "purpose": "x"})),
                          self.item("gaps", 1, "No tests")]}
        cards, rows, removed, n, probs = I.apply_corrections(self.cards, self.facts, self.rows, corr)
        self.assertEqual(probs, [])
        self.assertEqual(cards["b1"]["functions"], ["Send invoices", "Track time"])
        self.assertEqual([e["name"] for e in cards["b1"]["entities"]], ["Invoice"])
        self.assertEqual(cards["b1"]["gaps"], [])
        self.assertEqual([r["id"] for r in rows[("F2", "b1")]], ["p5:b1:F2:fn00:0"])
        self.assertEqual(len(rows[("F10", "b1")]), 1)
        self.assertEqual(n["b1"], 3)
        self.assertEqual([r["facts"] for r in removed], [["fn01"], ["enab12"], []])
        self.assertEqual(len(self.cards["b1"]["functions"]), 3)          # the input is not changed

    def test_text_must_match(self):
        corr = {"items": [self.item("functions", 1, "Fly to the moon"), self.item("functions", 9, "x"),
                          {**self.item("functions", 1, "Send invoices"), "block": "zz"}]}
        cards, rows, removed, n, probs = I.apply_corrections(self.cards, self.facts, self.rows, corr)
        self.assertEqual(sorted(k for k, _ in probs), ["correction_block_without_card", "correction_item_differs",
                                                       "correction_not_applicable"])
        self.assertEqual(cards["b1"]["functions"], self.cards["b1"]["functions"])
        self.assertEqual(removed, [])
        self.assertEqual(sum(len(v) for v in rows.values()), 5)


class Plan(unittest.TestCase):
    def test_refused_left_out_and_bad(self):
        rows = {("F2", "a"): [row("a", "F2", "fn00", 0), row("a", "F2", "fn00", 1)],
                ("F10", "a"): [row("a", "F10", "inv00", 0)],
                ("F2", "held"): [row("held", "F2", "fn00", 0)]}
        builder = {b: {"id": b, "name": b, "split": "train"} for b in ("a", "held")}
        cards = {b: {"id": b, "functions": []} for b in ("a", "held")}
        bad = {"F2/a:p5:a:F2:fn00:1"}
        new_cards, by_block, left, c = I.plan_install(cards, rows, builder, {"held"}, {"p5:a:F10:inv00:0"}, bad)
        self.assertEqual(sorted(new_cards), ["a", "held"])          # held-out blocks keep their cards
        self.assertEqual([r["id"] for r in by_block["a"]], ["p5:a:F2:fn00:0"])
        self.assertEqual([r["id"] for r in left], ["p5:a:F10:inv00:0"])
        self.assertEqual((c["rows_refused_heldout"], c["rows_with_a_problem"], c["left_out_F10"], c["rows_F2"]),
                         (1, 1, 1, 1))
        self.assertNotIn("held", by_block)

    def test_f2_before_f10(self):
        rows = {("F10", "a"): [row("a", "F10", "inv00", 0)], ("F2", "a"): [row("a", "F2", "fn00", 0)]}
        _, by_block, _, _ = I.plan_install({}, rows, {"a": {"id": "a"}}, set(), set(), set())
        self.assertEqual([r["format"] for r in by_block["a"]], ["F2", "F10"])


class Write(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        (self.data / "_meta").mkdir()
        for b in ("a", "b"):
            (self.data / b / "S01_fdd").mkdir(parents=True)
            (self.data / b / "S01_fdd" / "chunks.jsonl").write_text(json.dumps({"id": f"{b}:1", "text": "doc"}) + "\n")
        self.manifest = {"built": "t1", "files": {}}
        (self.data / "_meta" / "MANIFEST.json").write_text(json.dumps(self.manifest))

    def tearDown(self):
        self.tmp.cleanup()

    def install(self, by_block, left=(), skip=None):
        sec = I.write_install(self.data, write_keep, {"a": {"id": "a", "functions": ["x"]}}, by_block, list(left),
                              self.manifest, {"teacher": "J2"}, skip)
        return sec

    def test_write_and_read(self):
        skip = {"path": "WORK/eval/decontam/t/skip.jsonl", "sha256": "s", "ids": {"p5:a:F10:inv00:0": ["sbbench"]}}
        sec = self.install({"a": [row("a", "F2", "fn00", 0)], "b": [row("b", "F2", "fn00", 0)]},
                           left=[row("a", "F10", "inv00", 0)], skip=skip)
        self.assertEqual(sorted(sec["files"]), ["a/P5_derived/chunks.jsonl", "b/P5_derived/chunks.jsonl"])
        self.assertEqual(sec["decontamination"]["by_set"], {"sbbench": 1})
        man = json.loads((self.data / "_meta" / "MANIFEST.json").read_text())
        self.assertEqual(man["built"], "t1")
        ids = [r["id"] for r in F.iter_rows(self.data)]
        self.assertEqual(ids, ["a:1", "b:1", "p5:a:F2:fn00:0", "p5:b:F2:fn00:0"])
        self.assertEqual([p.name for p in DC.previously_skipped_files(self.data)], ["p5_decontaminated.jsonl"])
        self.assertEqual(json.loads((self.data / "a" / "block_card.json").read_text())["functions"], ["x"])

    def test_block_without_rows_now_is_set_aside(self):
        self.install({"a": [row("a", "F2", "fn00", 0)], "b": [row("b", "F2", "fn00", 0)]})
        sec = self.install({"a": [row("a", "F2", "fn00", 0)]})
        self.assertEqual(sec["files_set_aside"], ["b/P5_derived/chunks.jsonl"])
        self.assertFalse((self.data / "b" / "P5_derived" / "chunks.jsonl").exists())
        self.assertEqual(len(list((self.data / "b" / "P5_derived" / "_set_aside").glob("*.jsonl"))), 1)
        self.assertEqual([r["id"] for r in F.iter_rows(self.data)], ["a:1", "b:1", "p5:a:F2:fn00:0"])

    def test_unnamed_folder_not_read_and_changed_file_stops(self):
        self.install({"a": [row("a", "F2", "fn00", 0)]})
        (self.data / "_meta" / "MANIFEST.json").write_text(json.dumps(self.manifest))   # a rebuild: no "p5"
        self.assertEqual([r["id"] for r in F.iter_rows(self.data)], ["a:1", "b:1"])
        self.install({"a": [row("a", "F2", "fn00", 0)]})
        with open(self.data / "a" / "P5_derived" / "chunks.jsonl", "a") as fh:
            fh.write(json.dumps(row("a", "F2", "fn09", 0)) + "\n")
        with self.assertRaises(SystemExit):
            list(F.iter_rows(self.data))


if __name__ == "__main__":
    unittest.main()
