"""Tests for the code sandbox's runner (harness/sandbox.py) without Docker: the container is faked, and no program is
ever run here. One test runs the image's audit hook (config/sandbox/sitecustomize.py) in a host Python on audit
events raised by hand (sys.audit), so no network call, process or file change happens.

    cd phase03 && ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_sandbox -v
"""
import importlib.util
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import sandbox as SB
from harness.common import KIT, jl_read


def fake_state(exit=0, started=True, oom=False, error=""):
    return {"started": started, "exit": exit, "oom": oom, "error": error}


class Argv(unittest.TestCase):
    def setUp(self):
        self.job = {"key": "k", "program": "print(1)", "memory_mb": 512, "timeout_s": 7}
        self.argv = SB.build_argv(self.job, "aidsm-sb-1-1", "sha256:abc")

    def test_isolation_flags(self):
        a = self.argv
        self.assertEqual(a[:3], ["docker", "--context", "colima-aidsm"])
        for pair in (["--network", "none"], ["--cap-drop", "ALL"], ["--security-opt", "no-new-privileges"],
                     ["--user", "10001:10001"], ["--memory", "512m"], ["--memory-swap", "512m"], ["--cpus", "1"],
                     ["--pids-limit", "64"]):
            i = a.index(pair[0])
            self.assertEqual(a[i:i + 2], pair)
        self.assertIn("--read-only", a)
        self.assertIn("--init", a)
        for bad in ("-v", "--volume", "--mount", "-e", "--env", "--env-file", "--privileged", "-p", "--publish",
                    "--network=host", "host"):
            self.assertNotIn(bad, a)
        self.assertEqual(a[a.index("sha256:abc") + 1:a.index("sha256:abc") + 3], ["sh", "-c"])
        self.assertIn("timeout -k 2 7 python main.py", a[-1])
        self.assertIn(f"|| exit {SB.EXIT_PAYLOAD}", a[-1])

    def test_defaults_and_network_refused(self):
        a = SB.build_argv({"key": "k", "program": "x"}, "n", "img")
        self.assertIn(f"{SB.SCFG['limits']['memory_mb']}m", a)
        self.assertIn(f"timeout -k 2 {SB.SCFG['limits']['timeout_s']} ", a[-1])
        with self.assertRaises(ValueError):
            SB.build_argv({"key": "k", "program": "x", "network": True}, "n", "img")

    def test_command_is_quoted(self):
        a = SB.build_argv({"key": "k", "files": {"t.py": ""}, "command": ["python", "-m", "pytest", "a b; rm"]},
                          "n", "img")
        self.assertIn("'a b; rm'", a[-1])


class Payload(unittest.TestCase):
    def test_marker_and_roundtrip(self):
        files = SB.job_files({"key": "k", "program": "x = 1\n\n"}, "AIDSM-DONE-abc")
        self.assertEqual(list(files), ["main.py"])
        self.assertTrue(files["main.py"].startswith("x = 1\n"))
        self.assertTrue(files["main.py"].rstrip().endswith("_aidsm_os.write(1, b'\\nAIDSM-DONE-abc\\n')"))
        data = SB.payload(files)
        self.assertEqual(data, SB.payload(files))                       # deterministic
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            m = t.getmember("main.py")
            self.assertEqual((m.mode, m.mtime), (0o644, 0))
            self.assertEqual(t.extractfile(m).read().decode(), files["main.py"])
        compile(files["main.py"], "main.py", "exec")

    def test_unsafe_names(self):
        for name in ("/etc/x", "../x", "a/../../b", ""):
            with self.assertRaises(ValueError):
                SB.job_files({"key": "k", "files": {name: "x"}}, "m")


class Classify(unittest.TestCase):
    def test_table(self):
        C = SB.classify
        self.assertEqual(C(0, fake_state(0), 1.0, 20, True)[0], "pass")
        self.assertEqual(C(0, fake_state(0), 1.0, 20, False)[0], "fail")          # ended early
        self.assertEqual(C(1, fake_state(1), 1.0, 20, False)[0], "fail")
        self.assertEqual(C(124, fake_state(124), 20.4, 20, False)[0], "timeout")
        self.assertEqual(C(137, fake_state(137), 22.1, 20, False)[0], "timeout")  # killed after TERM
        self.assertEqual(C(124, fake_state(124), 0.8, 20, False)[0], "fail")      # sys.exit(124) by the program
        self.assertEqual(C(137, fake_state(137, oom=True), 3.0, 20, False), ("fail", "killed for memory"))
        self.assertEqual(C(None, fake_state(0), 80.0, 20, True)[0], "error")        # host deadline
        self.assertEqual(C(125, None, 0.1, 20, False)[0], "error")
        self.assertEqual(C(125, fake_state(started=False), 0.1, 20, False)[0], "error")
        self.assertEqual(C(1, fake_state(1, error="oci runtime"), 0.1, 20, False)[0], "error")
        self.assertEqual(C(SB.EXIT_PAYLOAD, fake_state(SB.EXIT_PAYLOAD), 0.5, 20, False)[0], "error")


class CaptureAndK8(unittest.TestCase):
    def test_head_tail(self):
        c = SB.Capture(10)
        c.feed(b"0123456789abcdef")
        c.feed(b"XYZ")
        self.assertEqual(bytes(c.head), b"0123456789")
        self.assertEqual(bytes(c.tail), b"abcdefXYZ")
        c.feed(b"0" * 100 + b"END")
        self.assertEqual(c.total, 122)
        self.assertIn("bytes not kept", c.text())
        self.assertTrue(c.text().endswith("END"))
        self.assertIn(b"0END", c)

    def test_marker_across_head_and_tail(self):
        c = SB.Capture(8)
        c.feed(b"xxxxxxAIDS")
        c.feed(b"M-1\n")
        self.assertIn(b"AIDSM-1", c)

    def test_audit_lines_and_net_errors(self):
        c = SB.Capture(1000, scan=True)
        line = SB.AUDIT_PREFIX + json.dumps({"kind": "network", "event": "socket.connect", "detail": "x"}).encode()
        c.feed(b"Traceback\n" + line[:10])
        c.feed(line[10:] + b"\nOSError: [Errno 101] Network is unreachable\n" + SB.AUDIT_PREFIX + b"{broken")
        c.finish()
        self.assertEqual([e["kind"] for e in c.audit], ["network", "unparsed"])
        self.assertIn("network is unreachable", c.net_errors)

    def test_k8_reasons(self):
        K = SB.k8_reasons
        self.assertTrue(K([{"kind": "network", "event": "socket.getaddrinfo"}], set()))
        self.assertTrue(K([{"kind": "host", "event": "open"}], set()))
        self.assertTrue(K([{"kind": "process", "event": "subprocess.Popen",
                            "detail": "('/usr/bin/curl', ['curl', 'http://x'], None, None)"}], set()))
        self.assertTrue(K([{"kind": "process", "event": "os.system", "detail": "(b'wget http://x',)"}], set()))
        self.assertTrue(K([], {"temporary failure in name resolution"}))
        self.assertFalse(K([{"kind": "process", "event": "subprocess.Popen", "detail": "('python', ['python'])"},
                            {"kind": "write_outside", "event": "open", "detail": "('/usr/x', 'w')"},
                            {"kind": "native", "event": "ctypes.dlopen", "detail": "('libm.so.6',)"}], set()))


class AuditHook(unittest.TestCase):
    """The image's sitecustomize.py, installed in a host Python; every event is raised by hand with sys.audit."""

    def test_events(self):
        src = (KIT / "config" / "sandbox" / "sitecustomize.py").read_text()
        prog = src + "\nimport sys, os\n" + "\n".join([
            "for _ in range(25): sys.audit('socket.connect', None, ('1.1.1.1', 53))",
            "sys.audit('open', '/etc/x', 'w', os.O_WRONLY)",
            "sys.audit('open', '/scratch/a.txt', 'w', os.O_WRONLY)",
            "sys.audit('open', '/tmp/b', None, os.O_CREAT | os.O_WRONLY)",
            "sys.audit('open', '/usr/lib/x.py', 'r', os.O_RDONLY)",
            "sys.audit('open', '/var/run/docker.sock', 'r', os.O_RDONLY)",
            "sys.audit('subprocess.Popen', 'curl', ['curl', 'x'], None, None)",
            "sys.audit('os.remove', '/etc/passwd', -1)",
            "sys.audit('os.remove', '/scratch/x', -1)",
            "sys.audit('ctypes.dlopen', 'libc.so.6')",
            "print('done')"])
        r = subprocess.run([sys.executable, "-I", "-c", prog], capture_output=True, timeout=60, cwd="/")
        self.assertEqual(r.returncode, 0, r.stderr.decode()[-2000:])
        self.assertEqual(r.stdout.decode().strip(), "done")
        c = SB.Capture(1 << 20, scan=True)
        c.feed(r.stderr)
        c.finish()
        kinds = [e["kind"] for e in c.audit]
        self.assertEqual(kinds.count("network"), 20)                      # capped per kind ...
        self.assertEqual(kinds.count("write_outside"), 2)                  # ... so the others still show
        self.assertEqual(kinds.count("host"), 1)
        self.assertEqual(kinds.count("process"), 1)
        self.assertEqual(kinds.count("native"), 1)
        self.assertNotIn("/scratch", json.dumps([e for e in c.audit if e["kind"] == "write_outside"]))
        self.assertTrue(SB.k8_reasons(c.audit, c.net_errors))


class FakeDocker:
    """Stands in for the container: reads the marker from the payload instead of running anything."""

    def __init__(self, exit=0, print_marker=True, raise_exc=None):
        self.exit, self.print_marker, self.raise_exc = exit, print_marker, raise_exc
        self.removed = []

    def container(self, argv, data, timeout, cap):
        if self.raise_exc:
            raise self.raise_exc
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            main = t.extractfile("main.py").read().decode()
        marker = re.search(r"AIDSM-DONE-[0-9a-f]{32}", main).group(0)
        out, err = SB.Capture(cap), SB.Capture(cap, scan=True)
        out.feed(b"some output\n" + ((b"\n" + marker.encode() + b"\n") if self.print_marker else b""))
        err.finish()
        return self.exit, out, err

    def run(self, argv, timeout=60, input=None):
        if "inspect" in argv:
            return subprocess.CompletedProcess(argv, 0, json.dumps(
                {"StartedAt": "2026-12-16T00:00:00Z", "ExitCode": self.exit, "OOMKilled": False, "Error": ""}).encode(), b"")
        if "rm" in argv:
            self.removed.append(argv[-1])
        return subprocess.CompletedProcess(argv, 0, b"", b"")


class RunJob(unittest.TestCase):
    def test_pass_fail_and_cleanup(self):
        job = {"key": "k1", "program": "print(1)", "program_sha256": "s"}
        d = FakeDocker()
        res, log = SB.run_job(job, "img", run=d.run, container=d.container)
        self.assertEqual((res["status"], res["k8_suspect"], res["image_id"]), ("pass", False, "img"))
        self.assertEqual(res["runner"], SB.protocol_version())
        self.assertNotIn("AIDSM-DONE-", log["stdout"])
        self.assertEqual(len(d.removed), 1)
        d = FakeDocker(print_marker=False)
        self.assertEqual(SB.run_job(job, "img", run=d.run, container=d.container)[0]["status"], "fail")
        d = FakeDocker(raise_exc=OSError("boom"))
        with self.assertRaises(OSError):
            SB.run_job(job, "img", run=d.run, container=d.container)
        self.assertEqual(len(d.removed), 1)                                # removed even when the run failed


class RunJobs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.p = mock.patch.object(SB, "assert_in_work_root", lambda p: Path(p))
        self.p.start()
        self.jobs = self.dir / "x.jobs.jsonl"
        self.jobs.write_text("".join(json.dumps({"key": f"k{i}", "program": "p", "program_sha256": f"s{i}"}) + "\n"
                                     for i in range(1, 6)))
        self.calls = []

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def runner(self, plan):
        def run(job, image_id):
            self.calls.append(job["key"])
            n = self.calls.count(job["key"])
            st = plan.get(job["key"], "pass")
            if st == "flaky":
                st = "error" if n <= 2 else "pass"
            if st == "k8":
                return ({"key": job["key"], "status": "pass", "k8_suspect": True, "k8_reasons": ["network: x"],
                         "program_sha256": job["program_sha256"], "image_id": image_id,
                         "runner": SB.protocol_version()}, {"key": job["key"]})
            return ({"key": job["key"], "status": st, "k8_suspect": False, "k8_reasons": [],
                     "program_sha256": job["program_sha256"], "image_id": image_id, "runner": SB.protocol_version()},
                    {"key": job["key"]})
        return run

    def go(self, plan, **kw):
        return SB.run_jobs(self.jobs, "img", runner=self.runner(plan), mem_ok=lambda: True, log=lambda m: None, **kw)

    def test_retries_resume_and_set_aside(self):
        s = self.go({"k2": "fail", "k3": "flaky", "k4": "error"}, parallel=2)
        P = SB.paths_for(self.jobs)
        self.assertEqual((s["pass"], s["fail"], s["error"], s["ran"]), (3, 1, 1, 5))
        self.assertEqual(self.calls.count("k3"), 3)
        self.assertEqual(self.calls.count("k4"), 1 + SB.SCFG["retries_on_error"])
        self.assertEqual(sorted(r["key"] for r in jl_read(P["results"])), ["k1", "k2", "k3", "k5"])
        self.assertEqual([r["key"] for r in jl_read(P["errors"])], ["k4"])
        self.assertEqual(len(jl_read(P["logs"])), len(self.calls))
        self.calls.clear()
        s = self.go({})                                                    # resume: only k4 again
        self.assertEqual((self.calls, s["done_before"]), (["k4"], 4))
        self.calls.clear()
        with mock.patch.object(SB, "protocol_version", return_value="other"):
            s = self.go({})                                                # another runner: all again
        self.assertEqual((sorted(self.calls), s["done_before"]), (["k1", "k2", "k3", "k4", "k5"], 0))
        self.assertEqual(len(list(self.dir.glob("x.results.jsonl-set-aside-*"))), 1)

    def test_changed_program_sets_results_aside(self):
        self.go({})
        rows = [json.loads(l) for l in self.jobs.read_text().splitlines()]
        rows[0]["program_sha256"] = "changed"
        self.jobs.write_text("".join(json.dumps(r) + "\n" for r in rows))
        self.calls.clear()
        self.go({})
        self.assertEqual(len(self.calls), 5)

    def test_incident_stops_the_run(self):
        s = self.go({"k2": "k8"}, parallel=1)
        P = SB.paths_for(self.jobs)
        self.assertTrue(s["stopped_for_incident"])
        self.assertEqual(self.calls, ["k1", "k2"])
        inc = json.loads(P["incident"].read_text())
        self.assertEqual((inc["criterion"], inc["suspects"][0]["key"]), ("K8", "k2"))
        with self.assertRaises(RuntimeError):
            self.go({})
        self.calls.clear()
        s = self.go({"k4": "k8"}, parallel=1, ack_incident=True)
        self.assertEqual(self.calls, ["k3", "k4"])
        self.assertEqual(len(list(self.dir.glob("x.incident.json-set-aside-*"))), 1)

    def test_network_job_refused(self):
        self.jobs.write_text(json.dumps({"key": "k", "program": "p", "network": True}) + "\n")
        with self.assertRaises(ValueError):
            self.go({})
        self.assertEqual(self.calls, [])

    def test_runner_exception_is_an_error(self):
        def boom(job, image_id):
            raise OSError("docker gone")
        s = SB.run_jobs(self.jobs, "img", runner=boom, mem_ok=lambda: True, log=lambda m: None, limit=1)
        self.assertEqual((s["error"], s["ran"]), (1, 1))


class Checks(unittest.TestCase):
    def test_canaries(self):
        c = SB.canary_jobs("2.5.4")
        keys = [j["key"] for j in c]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sorted(j["key"] for j in c if j["want_k8"]), ["canary:network_dns", "canary:network_ip"])
        self.assertTrue(all(not j["network"] for j in c))
        for j in c:
            compile(j["program"], j["key"], "exec")
        self.assertEqual({j["want"] for j in c}, {"pass", "fail", "timeout"})

    def test_status_without_runtime(self):
        with mock.patch.object(SB.shutil, "which", return_value=None):
            st = SB.status()
        self.assertFalse(st["ready"])
        self.assertIn("brew install colima docker", st["problems"][0])
        with mock.patch.object(SB.shutil, "which", return_value=None), self.assertRaises(SB.SandboxUnavailable):
            SB.require_ready()

    def test_canonical_assembly(self):
        """The canonical solutions through the models' job assembly: every program compiles and keeps the tests.
        Reads the frozen items from the work root (skipped if absent); writes and runs nothing."""
        from harness import retention as R
        if not all(R.item_file(s).exists() for s in R.CODE_SUITES):
            self.skipTest("retention items not in the work root")
        spec = importlib.util.spec_from_file_location("sandbox_run", KIT / "scripts" / "sandbox_run.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        jobs = mod.canonical_jobs()
        self.assertEqual({s: len(j) for s, j in jobs.items()}, {"humanevalplus": 164, "mbppplus": 200})
        for suite, js in jobs.items():
            items = {it["id"]: it for it in jl_read(R.item_file(suite))}
            for j in js:
                it = items[j["key"]]
                prog = j["program"]
                compile(SB.job_files(j, "AIDSM-DONE-x")["main.py"], j["key"], "exec")
                self.assertIn(it["test"].strip()[:200], prog)
                self.assertRegex(prog, rf"(?m)^\s*def\s+{re.escape(it['entry_point'])}\s*\(")
                if suite == "humanevalplus":
                    self.assertTrue(prog.rstrip().endswith(f"check({it['entry_point']})"))
                self.assertFalse(j["network"])


class ImportRule(unittest.TestCase):
    """harness/retention.py sandbox_job takes only top-level import statements from a task prompt (16 Dec: indented
    docstring prose starting with "from" broke HumanEval/99 and /129)."""

    def test_prose_is_not_an_import(self):
        from harness import retention as R
        item = {"id": "humanevalplus:X/1", "entry_point": "f", "test": "def check(c):\n    assert c(1) == 1\n",
                "task_prompt": "import math\nfrom typing import List, Tuple\nimport os.path as osp, re\n\n"
                               "def f(x):\n    \"\"\"Take a value\n    from two integers, round it.\n"
                               "    import this is prose\n    \"\"\"\n"}
        job = R.sandbox_job("humanevalplus", item, "```python\ndef f(x):\n    return x\n```")
        head = job["program"].split("\n\n")[0].splitlines()
        self.assertEqual(head, ["import math", "from typing import List, Tuple", "import os.path as osp, re"])
        compile(job["program"], "x", "exec")


class LiteCode(unittest.TestCase):
    """harness/lite.py code_points: a point's code row is scored only when all its items have a final result."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.run = Path(self.tmp.name) / "E3-m1a-A2-s1"

    def tearDown(self):
        self.tmp.cleanup()

    def point(self, name, results):
        d = self.run / "lite" / name / "retention"
        (d / "sandbox").mkdir(parents=True)
        (d / "runs.jsonl").write_text("{}\n")
        for suite, keys in (("humanevalplus", ["h1", "h2", "h3"]), ("mbppplus", ["m1", "m2"])):
            (d / "sandbox" / f"{suite}.jobs.jsonl").write_text(
                "".join(json.dumps({"key": k, "program": "p", "program_sha256": f"s-{k}"}) + "\n" for k in keys))
            rows = [{"key": k, "status": st, "program_sha256": sha, "image_id": "img", "k8_suspect": False}
                    for k, (st, sha) in results.items() if k in keys]
            if rows:
                (d / "sandbox" / f"{suite}.results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

    def test_points(self):
        from harness import lite as L
        full = {"h1": ("pass", "s-h1"), "h2": ("fail", "s-h2"), "h3": ("timeout", "s-h3"), "m1": ("pass", "s-m1"),
                "m2": ("pass", "s-m2")}
        self.point("p000", full)
        self.point("p010", {k: v for k, v in full.items() if k != "m2"})
        self.point("p020", {**full, "h1": ("pass", "another program")})
        (self.run / "lite" / "p030" / "_set_aside" / "retention.x").mkdir(parents=True)
        pts = L.code_points(self.run)
        self.assertEqual(sorted(pts), ["p000", "p010", "p020"])
        p0 = pts["p000"]
        self.assertEqual((p0[L.CODE_ROW]["score"], p0[L.CODE_ROW]["n"], p0["pending"]), (0.6, 5, 0))
        self.assertEqual(p0["suites"]["humanevalplus"]["status"], {"pass": 1, "fail": 1, "timeout": 1})
        self.assertEqual(p0["image_ids"], ["img"])
        self.assertEqual((pts["p010"][L.CODE_ROW]["score"], pts["p010"]["pending"]), (None, 1))
        self.assertEqual((pts["p020"][L.CODE_ROW]["score"], pts["p020"]["pending"]), (None, 1))
        self.assertEqual(len(L.code_jobs_files(self.run)), 6)


class Lock(unittest.TestCase):
    def test_one_runner(self):
        with tempfile.TemporaryDirectory() as t, mock.patch.object(SB, "RUNNER_LOCK", Path(t) / "sandbox" / "runner.lock"):
            with SB.RunnerLock():
                self.assertTrue(SB.RUNNER_LOCK.exists())
                with self.assertRaises(RuntimeError):
                    SB.RunnerLock().__enter__()
            self.assertFalse(SB.RUNNER_LOCK.exists())
            SB.RUNNER_LOCK.write_text("999999999")                          # a dead runner's lock
            with SB.RunnerLock():
                pass

    def test_stale_containers(self):
        calls = []

        def run(argv, timeout=60, input=None):
            calls.append(argv)
            out = b"abc\ndef\n" if "ps" in argv else b""
            return subprocess.CompletedProcess(argv, 0, out, b"")
        self.assertEqual(SB.remove_stale_containers(log=lambda m: None, run=run), 2)
        self.assertIn(f"label={SB.LABEL}", calls[0])
        self.assertEqual(calls[1][-3:], ["-f", "abc", "def"])


if __name__ == "__main__":
    unittest.main()
