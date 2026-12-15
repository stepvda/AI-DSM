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


if __name__ == "__main__":
    unittest.main()
