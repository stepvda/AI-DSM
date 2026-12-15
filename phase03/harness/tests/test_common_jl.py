import json
import tempfile
import unittest
from pathlib import Path

from harness.common import jl_read


class TestJlRead(unittest.TestCase):
    def test_line_separators_inside_strings(self):
        rows = [{"text": "a\u2028b"}, {"text": "c\u2029d\u0085e"}, {"text": "plain"}]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.jsonl"
            p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            self.assertEqual(jl_read(p), rows)

    def test_missing_and_blank_lines(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "y.jsonl"
            self.assertEqual(jl_read(p), [])
            p.write_text('{"a": 1}\n\n{"a": 2}\r\n', encoding="utf-8")
            self.assertEqual(jl_read(p), [{"a": 1}, {"a": 2}])


if __name__ == "__main__":
    unittest.main()
