"""SB-A (harness/sba.py): task checks, the reply parser, job assembly and the verdict. No sandbox needed."""
import unittest

from harness import sba

ITEM = {"id": "A-T", "language": "python", "target": ["pkg/calc.py"], "files": {
    "pkg/calc.py": "def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n",
    "pkg/__init__.py": ""}, "hidden_tests": "def test_a():\n    pass\n", "n_tests": 1, "context": []}


class Reply(unittest.TestCase):
    def test_search_replace_edit(self):
        r = ("pkg/calc.py\n<<<<<<< SEARCH\n    return a + b\n=======\n    return round(a + b, 2)\n>>>>>>> REPLACE\n")
        ch, rec = sba.apply_reply(ITEM, r)
        self.assertIn("round(a + b, 2)", ch["pkg/calc.py"])
        self.assertEqual((rec["format"], rec["applied"], rec["not_found"]), ("edits", 1, 0))

    def test_edit_that_does_not_match_changes_nothing(self):
        r = "<<<<<<< SEARCH\n    return a * b\n=======\n    return 0\n>>>>>>> REPLACE"
        ch, rec = sba.apply_reply(ITEM, r)
        self.assertEqual(ch, {})
        self.assertEqual(rec["not_found"], 1)

    def test_trailing_spaces_tolerated(self):
        r = "<<<<<<< SEARCH\n    return a - b   \n=======\n    return b - a\n>>>>>>> REPLACE"
        ch, _ = sba.apply_reply(ITEM, r)
        self.assertIn("return b - a", ch["pkg/calc.py"])

    def test_whole_file_in_a_fence(self):
        body = ITEM["files"]["pkg/calc.py"].replace("a - b", "abs(a - b)")
        ch, rec = sba.apply_reply(ITEM, f"### pkg/calc.py\n```python\n{body}```\n")
        self.assertEqual(ch["pkg/calc.py"], body)
        self.assertEqual(rec["format"], "whole_file")

    def test_a_fragment_is_not_a_whole_file(self):
        ch, rec = sba.apply_reply(ITEM, "```python\ndef sub(a, b):\n    return 0\n```")
        self.assertEqual((ch, rec["format"]), ({}, "none"))

    def test_never_writes_outside_targets(self):
        r = "pkg/__init__.py\n<<<<<<< SEARCH\n\n=======\nimport os\n>>>>>>> REPLACE"
        ch, _ = sba.apply_reply(ITEM, r)
        self.assertNotIn("pkg/__init__.py", ch)
        with self.assertRaises(ValueError):
            sba.job(ITEM, {"pkg/__init__.py": "x"})


class Jobs(unittest.TestCase):
    def test_hidden_tests_and_runner_win_over_the_snapshot(self):
        item = dict(ITEM, files=dict(ITEM["files"], **{"hidden_test.py": "def test_a():\n    pass\n"}))
        j = sba.job(item, {"pkg/calc.py": "x = 1\n"})
        self.assertEqual(j["files"]["hidden_test.py"], ITEM["hidden_tests"])
        self.assertIn("aidsm_run.py", j["files"])
        self.assertEqual(j["command"][-1], "1")
        self.assertFalse(j["network"])

    def test_empty_targets(self):
        j = sba.job(ITEM, empty_targets=True)
        self.assertEqual(j["files"]["pkg/calc.py"], "")

    def test_parse_result_takes_the_last_line(self):
        out = 'x\nAIDSM-RESULT {"passed": ["a"], "failed": {}}\nAIDSM-RESULT {"passed": [], "failed": {"b": "e"}}\n'
        self.assertEqual(sba.parse_result(out), {"passed": [], "failed": {"b": "e"}})
        self.assertIsNone(sba.parse_result("nothing"))


class Verdict(unittest.TestCase):
    T = {"new_tests": ["n1"], "regression_tests": ["r1"]}

    def test_valid(self):
        v = sba.verdict(self.T, {"snapshot": ("fail", {"passed": ["r1"], "failed": {"n1": "x"}}),
                                 "reference": ("pass", {}), "reference2": ("pass", {}), "empty": ("fail", None)})
        self.assertTrue(v["valid"], v["why"])

    def test_snapshot_already_passing_is_invalid(self):
        v = sba.verdict(self.T, {"snapshot": ("pass", {"passed": ["r1", "n1"], "failed": {}}),
                                 "reference": ("pass", {}), "reference2": ("pass", {}), "empty": ("fail", None)})
        self.assertFalse(v["valid"])

    def test_flaky_reference_and_trivial_tests_are_invalid(self):
        v = sba.verdict(self.T, {"snapshot": ("fail", {"passed": ["r1"], "failed": {"n1": "x"}}),
                                 "reference": ("pass", {}), "reference2": ("fail", {"failed": {"n1": "x"}}),
                                 "empty": ("pass", None)})
        self.assertEqual(len(v["why"]), 2)


class TaskChecks(unittest.TestCase):
    def task(self, **kw):
        t = {"id": "A-1", "block": "b", "split": "trained", "language": "python",
             "change_request": " ".join(["word"] * 20), "target": ["pkg/calc.py"], "new_tests": ["test_n"],
             "regression_tests": ["test_r"], "source": {"repo": "r", "commit": "c", "paths": []}, "author": "x"}
        t.update(kw)
        return t

    def test_good(self):
        self.assertEqual(sba.task_errors(self.task(), ITEM["files"], {"pkg/calc.py": "changed"},
                                         {"hidden_test.py": ""}), [])

    def test_problems(self):
        e = sba.task_errors(self.task(language="cobol"), {}, {}, {})
        self.assertTrue(e and "language" in e[0])
        e = sba.task_errors(self.task(change_request="too short"), ITEM["files"],
                            {"pkg/calc.py": ITEM["files"]["pkg/calc.py"]}, {})
        self.assertTrue(any("identical" in x for x in e))
        self.assertTrue(any("words" in x for x in e))
        self.assertTrue(any("hidden/" in x for x in e))


class Canaries(unittest.TestCase):
    def test_every_language_has_its_network_probe(self):
        jobs = sba.poly_canary_jobs()
        for lang in sba.LANGS:
            self.assertTrue(any(j["key"] == f"canary:{lang}:network" and j["want_k8"] for j in jobs), lang)


if __name__ == "__main__":
    unittest.main()
