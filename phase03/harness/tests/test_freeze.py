"""Tests of the G2 freeze (harness/freeze.py): the verbatim design sections, the draft and the final pre-registration,
the frozen hashes and the K5 check. No model, no study data; the files frozen in the tests are temporary.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_freeze -v
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import freeze as F


class TestSections(unittest.TestCase):
    def test_subsection_stops_at_the_next(self):
        s = F.section("8.3")
        self.assertTrue(s.startswith("## 8.3 "))
        self.assertNotIn("## 8.4", s)

    def test_chapter_holds_its_subsections_only(self):
        s = F.section("9")
        self.assertTrue(s.startswith("# 9 "))
        self.assertIn("## 9.8 ", s)
        self.assertNotIn("# 10 ", s)

    def test_last_subsection_of_a_chapter(self):
        s = F.section("15.3")
        self.assertIn("K5", s)
        self.assertNotIn("## 15.4", s)

    def test_every_verbatim_section_exists_without_markup(self):
        for num in F.VERBATIM:
            s = F.section(num)
            self.assertNotIn(":::", s, num)
            self.assertGreater(len(s.split()), 20, num)

    def test_unknown_section(self):
        with self.assertRaises(KeyError):
            F.section("42.9")


class TestFreeze(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "kit" / "tree").mkdir(parents=True)
        (root / "kit" / "tree" / "a.py").write_text("a = 1\n")
        (root / "work").mkdir()
        (root / "work" / "m.json").write_text("{}\n")
        (root / "results").mkdir()
        self.root = root
        frozen = [{"key": "tree", "kind": "tree", "where": "kit", "path": "tree", "pattern": "*.py", "why": "code"},
                  {"key": "manifest", "kind": "file", "where": "work", "path": "m.json", "why": "data"}]
        self.patches = [mock.patch.object(F, "KIT", root / "kit"), mock.patch.object(F, "WORK", root / "work"),
                        mock.patch.object(F, "RESULTS", root / "results"), mock.patch.object(F, "FROZEN", frozen)]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_hidden_files_do_not_change_a_tree_hash(self):
        before = F.tree_hash(self.root / "kit" / "tree")
        (self.root / "kit" / "tree" / ".DS_Store").write_bytes(b"\0\1")
        (self.root / "kit" / "tree" / "__pycache__").mkdir()
        (self.root / "kit" / "tree" / "__pycache__" / "a.pyc").write_bytes(b"x")
        self.assertEqual(F.tree_hash(self.root / "kit" / "tree"), before)
        (self.root / "kit" / "tree" / "b.py").write_text("b = 2\n")
        self.assertNotEqual(F.tree_hash(self.root / "kit" / "tree"), before)

    def test_draft_lists_what_is_missing_and_final_refuses(self):
        (self.root / "work" / "m.json").unlink()
        r = F.prepare(draft=True)
        self.assertEqual(r["missing"], ["manifest"])
        text = (self.root / "results" / "preregistration_draft.md").read_text()
        self.assertIn("Status of this draft", text)
        self.assertIn("**missing**", text)
        self.assertIn("## 13.1 ", text)
        with self.assertRaises(SystemExit):
            F.prepare()
        with self.assertRaises(SystemExit):
            F.g2("test")

    def test_final_has_no_draft_status(self):
        F.prepare()
        text = (self.root / "results" / "preregistration.md").read_text()
        self.assertNotIn("Status of this draft", text)
        self.assertIn("(work root, hash only)", text)

    def test_g2_then_check_finds_a_change(self):
        self.assertFalse(F.check()["frozen"])
        with self.assertRaises(SystemExit):                 # no pre-registration yet
            F.g2("test")
        F.prepare()
        fz = F.g2("test")
        self.assertEqual(set(fz["frozen"]), {"tree", "manifest"})
        self.assertEqual(json.loads((self.root / "results" / "freeze.json").read_text())["how"], "test")
        self.assertEqual(F.check()["mismatch"], [])
        (self.root / "work" / "m.json").write_text('{"changed": true}\n')
        self.assertEqual(F.check()["mismatch"], ["manifest"])


if __name__ == "__main__":
    unittest.main()
