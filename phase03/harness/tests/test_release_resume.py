"""scripts/release_resume.py: a finished run's resume slot is released with every path and SHA-256 logged (decision 13).
Synthetic run folders in a temporary directory; nothing in the work root is touched."""
import hashlib
import importlib.util
import json
import tempfile
import types
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("release_resume", KIT / "scripts" / "release_resume.py")
RR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RR)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def make_run(root, run_id="r1", step=10, total=10, points=("p050", "p100"), ckpt=True, extra=None):
    d = Path(root) / run_id
    slot = d / "resume"
    slot.mkdir(parents=True)
    blobs = {"optimizer.safetensors": b"opt" * 100, "trainable.safetensors": b"w" * 50, "rng.safetensors": b"r"}
    for k, v in blobs.items():
        (slot / k).write_bytes(v)
    curve = [{"point": p, "step": round(total * (i + 1) / len(points)), "steps_total": total}
             for i, p in enumerate(points)]
    st = {"run_id": run_id, "global_step": step, "points_done": list(points), "curve": curve,
          "files": {k: sha(v) for k, v in blobs.items()}}
    st.update(extra or {})
    (slot / "state.json").write_text(json.dumps(st))
    if ckpt:
        (d / points[-1]).mkdir()
        (d / points[-1] / "ckpt.json").write_text("{}")
    return d, blobs


class Release(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.logs = [self.root / "results" / "rr.jsonl", self.root / "logs" / "rr.jsonl"]

    def tearDown(self):
        self.tmp.cleanup()

    def test_finished_run_released_and_logged(self):
        d, blobs = make_run(self.root)
        r = RR.release(d, logs=self.logs)
        self.assertEqual(r["status"], "released")
        self.assertEqual(r["files"], 3)
        self.assertEqual(r["bytes"], sum(len(v) for v in blobs.values()))
        slot = d / "resume"
        self.assertEqual(sorted(p.name for p in slot.iterdir()), ["released.json", "state.json"])
        self.assertTrue((d / "p100" / "ckpt.json").exists())          # the end checkpoint stays
        for log in self.logs:
            rows = [json.loads(x) for x in log.read_text().splitlines()]
            self.assertEqual({Path(x["path"]).name: x["sha256"] for x in rows}, {k: sha(v) for k, v in blobs.items()})
            self.assertTrue(all(x["run_id"] == "r1" and "decision 13" in x["why"] for x in rows))
        rec = json.loads((slot / "released.json").read_text())
        self.assertEqual(rec["files"]["optimizer.safetensors"]["sha256"], sha(blobs["optimizer.safetensors"]))
        again = RR.release(d, logs=self.logs)
        self.assertEqual(again["status"], "refused")

    def test_dry_run_deletes_nothing(self):
        d, _ = make_run(self.root)
        r = RR.release(d, dry_run=True, logs=self.logs)
        self.assertEqual(r["status"], "dry-run")
        self.assertEqual(len(list((d / "resume").glob("*.safetensors"))), 3)
        self.assertFalse(any(p.exists() for p in self.logs))
        self.assertFalse((d / "resume" / "released.json").exists())

    def assertRefused(self, d, word):
        before = sorted(p.name for p in (d / "resume").iterdir())
        r = RR.release(d, logs=self.logs)
        self.assertEqual(r["status"], "refused")
        self.assertTrue(any(word in p for p in r["problems"]), r["problems"])
        self.assertEqual(sorted(p.name for p in (d / "resume").iterdir()), before)
        self.assertFalse(any(p.exists() for p in self.logs))

    def test_unfinished_refused(self):
        d, _ = make_run(self.root, step=7)
        self.assertRefused(d, "not finished")

    def test_hash_mismatch_refused(self):
        d, _ = make_run(self.root)
        (d / "resume" / "rng.safetensors").write_bytes(b"changed")
        self.assertRefused(d, "does not match")

    def test_missing_end_checkpoint_refused(self):
        d, _ = make_run(self.root, ckpt=False)
        self.assertRefused(d, "end checkpoint")

    def test_write_in_progress_refused(self):
        d, _ = make_run(self.root)
        (d / "resume" / ".next").mkdir()
        (d / "resume" / ".next" / "optimizer.safetensors").write_bytes(b"half")
        self.assertRefused(d, "in progress")

    def test_stale_files_released_too(self):
        d, _ = make_run(self.root)
        (d / "resume" / ".next").mkdir()
        (d / "resume" / ".next" / "stale.trainable.safetensors").write_bytes(b"old")
        r = RR.release(d, logs=self.logs)
        self.assertEqual((r["status"], r["files"]), ("released", 4))
        self.assertEqual(list((d / "resume" / ".next").iterdir()), [])

    def test_no_slot_refused(self):
        d = self.root / "r2"
        (d / "resume").mkdir(parents=True)
        r = RR.release(d, logs=self.logs)
        self.assertEqual(r["status"], "refused")


class TrainerRefusesReleasedRun(unittest.TestCase):
    def test_read_resume_refuses(self):
        from harness import train as T
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "r1"
            (d / "resume").mkdir(parents=True)
            (d / "resume" / "released.json").write_text("{}")
            fake = types.SimpleNamespace(dir=d, cfg=types.SimpleNamespace(run_id="r1"))
            with self.assertRaises(SystemExit) as cm:
                T.Trainer.read_resume(fake)
            self.assertIn("released", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
