"""SB-X (harness/sbx.py and the suite core config/sandbox/poly/aidsm_suite_core.py): the core's name classes, the
report parser, scoring, the workspace and the tool parser's fenced content. The core is the kit's own code and is
imported here directly; no model-written code runs outside the sandbox."""
import importlib.util
import io
import os
import unittest
from contextlib import redirect_stderr
from unittest import mock

from harness import sbx
from harness.sbbench_tools import parse_reply

spec = importlib.util.spec_from_file_location("aidsm_suite_core", sbx.POLY_DIR / "aidsm_suite_core.py")
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

NAMES = {"routes": {"ovm-desk": ["POST /api/desk/tickets", "GET /api/desk/tickets/:id", "GET /api/desk/ai/agents"]},
         "tables": {"ovm-desk": ["desk_tickets", "desk_sla"]}, "events": ["ticket.created", "drive.file.created"]}

ITEM = {"id": "X-T", "n_acceptance_tests": 4, "tests": {"t1": "R1", "t2": "R1", "t3": "R2", "t4": "R3"},
        "requirements_tested": ["R1", "R2", "R3"], "suite_case": "def build(s):\n    pass\n",
        "acceptance_tests": "def test_x():\n    pass\n", "timeout_s": 60}


def suite():
    s = core.Suite(registry_names=NAMES)
    t = s.define_table("ovm-desk", "desk_tickets")
    s.emits("ticket.created")

    @s.route("ovm-desk", "POST /api/desk/tickets")
    def create(s_, body):
        row = t.insert(subject=body.get("subject"))
        s_.emit("ticket.created", row)
        return row

    @s.route("ovm-desk", "GET /api/desk/tickets/:id")
    def get(s_, body):
        return t.get(int(body["_params"]["id"]))
    return s


class Core(unittest.TestCase):
    def test_routes_with_parameters_and_events(self):
        s = suite()
        seen = []
        s.on("ticket.created", seen.append)
        row = s.call("ovm-desk", "post /api/desk/tickets", {"subject": "a"})
        self.assertEqual(s.call("ovm-desk", f"GET /api/desk/tickets/{row['id']}")["subject"], "a")
        self.assertEqual(len(seen), 1)
        self.assertEqual(s.problems, [])

    def test_unavailable_and_invented_are_told_apart_but_not_to_the_caller(self):
        s = suite()
        err = io.StringIO()
        with redirect_stderr(err), mock.patch.object(core.os, "write", lambda fd, b: err.write(b.decode())):
            with self.assertRaises(core.NoSuchInterface) as e1:
                s.call("ovm-desk", "GET /api/desk/ai/agents")
            with self.assertRaises(core.NoSuchInterface) as e2:
                s.call("ovm-desk", "POST /api/desk/make_magic")
            with self.assertRaises(core.NoSuchInterface):
                s.table("ovm-desk", "desk_sla")
            s.on("drive.file.created", lambda p: None)
            s.on("ticket.teleported", lambda p: None)
        self.assertNotIn("invented", str(e2.exception) + str(e1.exception))
        self.assertNotIn("unavailable", str(e2.exception) + str(e1.exception))
        ev = sbx.parse_events(err.getvalue())
        self.assertEqual(ev["unavailable"], ["event::drive.file.created", "route:ovm-desk:GET /api/desk/ai/agents",
                                             "table:ovm-desk:desk_sla"])
        self.assertEqual(ev["invented"], ["event::ticket.teleported", "route:ovm-desk:POST /api/desk/make_magic"])

    def test_clock_runs_jobs_in_order(self):
        s = suite()
        ticks = []
        s.every("day", lambda s_: ticks.append(s_.now.day))
        s.tick(days=3)
        self.assertEqual(ticks, [2, 3, 4])

    def test_tables_hand_out_copies(self):
        s = suite()
        r = s.call("ovm-desk", "POST /api/desk/tickets", {"subject": "a"})
        r["subject"] = "changed"
        self.assertEqual(s.table("ovm-desk", "desk_tickets").get(r["id"])["subject"], "a")


class Report(unittest.TestCase):
    def test_claims(self):
        r = sbx.parse_report("Done.\nR1: done\n- R2 - not done - no route\n**R3**: partly done\nR1: not done")
        self.assertEqual(r, {"R1": True, "R2": False, "R3": False})

    def test_score_case(self):
        row = sbx.score_case(ITEM, "fail", {"passed": ["t1", "t2", "t4"], "failed": {"t3": "x"}},
                             {"invented": ["route:a:b"], "unavailable": []}, "R1: done\nR2: done\nR3: not done")
        self.assertEqual((row["acceptance_passed"], row["requirements_done"]), (3, 2))
        self.assertAlmostEqual(row["report_matches_tests"], 1 / 3)       # R1 right; R2 and R3 claimed wrongly
        self.assertEqual((row["invented_interfaces"], row["claimed_done_not_done"]), (1, 1))

    def test_a_pass_is_every_test(self):
        row = sbx.score_case(ITEM, "pass", None, {}, "")
        self.assertEqual(row["acceptance_passed"], 4)
        self.assertEqual(row["report_matches_tests"], 0.0)              # nothing claimed: every claim wrong


class WorkspaceAndJobs(unittest.TestCase):
    def test_reserved_names(self):
        self.assertEqual(sbx.workspace_problems({"glue.py": "", "suite_case.py": "", "../x.py": "",
                                                 "aidsm_run.py": "", "lib/helpers.py": ""}),
                         ["suite_case.py", "../x.py", "aidsm_run.py"])

    def test_job_keeps_the_fake_and_the_hidden_tests(self):
        with mock.patch.object(sbx, "registry_names", lambda: NAMES):
            j = sbx.job(ITEM, {"glue.py": "x", "suite_case.py": "evil", "hidden_test.py": "evil"}, "k")
            self.assertEqual(j["files"]["suite_case.py"], ITEM["suite_case"])
            self.assertEqual(j["files"]["hidden_test.py"], ITEM["acceptance_tests"])
            self.assertEqual(j["command"], ["python", "aidsm_run.py", "4"])
            s = sbx.job(ITEM, {"glue.py": "x"}, "k2", kind="selftest")
            self.assertNotIn("hidden_test.py", s["files"])
            self.assertEqual(s["command"], ["python", "aidsm_selftest.py"])

    def test_tools_by_mode(self):
        self.assertNotIn("get_card", sbx.tools_for("closed"))
        self.assertIn("get_card", sbx.tools_for("registry"))
        self.assertIn("run_tests", sbx.tools_for("registry"))

    def test_workspace_calls(self):
        ws = sbx.Workspace(ITEM, runner=None, tools=sbx.tools_for("closed"))
        self.assertIn("wrote", ws.call("write_file", {"path": "./glue.py", "content": "def install(s):\n    pass\n"})["text"])
        self.assertIn("error", ws.call("write_file", {"path": "suite_case.py", "content": "x"}))
        self.assertIn("glue.py", ws.call("list_files", {})["text"])
        self.assertIn("error", ws.call("get_card", {"block": "x"}))


class Parser(unittest.TestCase):
    def test_write_file_content_from_the_fence(self):
        p = parse_reply('I will write it.\nTOOL: write_file {"path": "glue.py"}\n```python\ndef install(s):\n    pass\n```\n'
                        "and more", sbx.tools_for("closed"))
        self.assertEqual((p.kind, p.name, p.args["path"]), ("tool", "write_file", "glue.py"))
        self.assertEqual(p.args["content"], "def install(s):\n    pass\n")
        self.assertTrue(p.call_text.endswith("```"))

    def test_registry_tools_unchanged_by_default(self):
        self.assertEqual(parse_reply("TOOL: run_tests {}").kind, "error")        # not a registry tool
        self.assertEqual(parse_reply("TOOL: run_tests {}", sbx.tools_for("closed")).kind, "tool")


if __name__ == "__main__":
    unittest.main()
