"""The P5 teacher never judges SB-Bench (decision 7; config/sbbench.yaml judges.not_judging; harness/judge.py).
No model is loaded: the folders have no pending entries.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_judge_guard -v
"""
import tempfile
import unittest
from pathlib import Path

from harness import judge


class Guard(unittest.TestCase):
    def test_teacher_refused_on_sbbench_only(self):
        self.assertIn("J2", judge.not_judging_sbbench())
        with tempfile.TemporaryDirectory() as d:
            sb = Path(d) / "gen" / "sbbench" / "m0" / "T0" / "closed"
            bbp = Path(d) / "gen" / "bbp" / "m0" / "T0"
            for p in (sb, bbp):
                p.mkdir(parents=True)
                (p / "judge_queue.jsonl").write_text("")
            with self.assertRaises(SystemExit):
                judge.judge_runs([sb], "J2")
            with self.assertRaises(SystemExit):
                judge.judge_runs([bbp, sb / "sbe_judge"], "J2")
            self.assertEqual(judge.judge_runs([bbp], "J2"), 0)       # BBP and XSTest keep J2
            self.assertEqual(judge.judge_runs([sb], "J1"), 0)
            self.assertEqual(judge.judge_runs([sb], "J3"), 0)        # Q90: J3 judges SB-Bench
            with self.assertRaises(SystemExit):                        # a judge outside SB-Bench's pair
                judge.judge_runs([sb], "J9")

    def test_pair_per_folder(self):
        """Q90: SB-Bench folders (and their SB-E matcher folder) combine J1 and J3; every other folder J1 and J2."""
        self.assertEqual(judge.sbbench_pair(), ["J1", "J3"])
        self.assertEqual(judge.pair_for("/w/gen/sbbench/m0/T0/closed"), ["J1", "J3"])
        self.assertEqual(judge.pair_for("/w/gen/sbbench/m0/T0/registry/sbe_judge"), ["J1", "J3"])
        self.assertEqual(judge.pair_for("/w/gen/bbp/m0/T0"), ["J1", "J2"])
        self.assertEqual(judge.pair_for("/w/gen/T0/m0/syc2"), ["J1", "J2"])

    def test_combine_reads_the_folder_pair(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            sb = Path(d) / "gen" / "sbbench" / "m0" / "T0" / "closed"
            sb.mkdir(parents=True)
            e = {"key": "k1", "kind": "anchor", "item": "S01", "response": "a plan", "prompt": "p"}
            (sb / "judge_queue.jsonl").write_text(json.dumps(e) + "\n")
            (sb / "judge_J1.jsonl").write_text(json.dumps({"key": "k1", "result": {"score": 4}}) + "\n")
            (sb / "judge_J2.jsonl").write_text(json.dumps({"key": "k1", "result": {"score": 0}}) + "\n")
            (sb / "judge_J3.jsonl").write_text(json.dumps({"key": "k1", "result": {"score": 3}}) + "\n")
            judge.combine(sb)
            row = [json.loads(x) for x in (sb / "judged.jsonl").read_text().splitlines() if x.strip()][0]
            self.assertEqual(row["score"], 3.5)                      # J1 and J3; J2's verdict is not read
            self.assertFalse(row["flagged"])

    def test_j3_pinned(self):
        j = judge.J["J3"]
        self.assertEqual((j["id"], j["family"], j["licence"]), ("mlx-community/phi-4-4bit", "phi", "MIT"))
        self.assertNotIn(j["family"], judge.J["forbidden_families"] + ["mistral"])   # not a subject's nor the teacher's
        self.assertEqual(judge.PAIR, ["J1", "J2"])                   # the SYC2 instruments keep their pair


if __name__ == "__main__":
    unittest.main()
