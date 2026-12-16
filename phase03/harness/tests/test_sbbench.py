"""Fixture tests of SB-Bench (harness/sbbench.py, harness/sbbench_tools.py): CPU only, no model is loaded.

    ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_sbbench -v

The fixtures in this file use public blocks and fictional blocks only (the repository is public). A small fictional
registry is built in memory for the scorers; the executor tests read the real registry (read-only) for public blocks.
Tests that need the work root (the built items and the private fixtures with good and bad replies on private blocks)
are skipped when those files are absent.
"""
import json
import re
import sqlite3
import unittest
from pathlib import Path

from harness import sbbench as sb
from harness import sbbench_tools as st

KIT = Path(__file__).resolve().parents[2]


# ============================================================================================ a fictional registry

def tiny_registry():
    con = sqlite3.connect(":memory:")
    con.executescript("""
    create table blocks(id text primary key, name text, one_line text, repo text, split text, shared int, card_json text);
    create table interfaces(block text, method text, path text, file text, repo text, prefix_resolved int default 0);
    create table entities(name text, block text, file text, repo text, op text, columns_json text);
    create table entity_uses(entity text, block text, file text, repo text, op text, n int);
    create table events(name text, kind text, role text, block text, file text, repo text, n int);
    """)
    con.executemany("insert into blocks values(?,?,?,?,?,?,?)", [
        ("pub-alpha", "Alpha", "bookings and calendars", None, "train", 0, "{}"),
        ("pub-beta", "Beta", "invoices and payments", None, "train", 0, "{}"),
        ("pub-gamma", "Gamma", "help desk tickets", None, "heldout (proposed)", 0, "{}"),
        ("pub-core", "Core", "shared identity", None, "train", 1, "{}")])
    con.executemany("insert into interfaces values(?,?,?,?,?,0)", [
        ("pub-alpha", "POST", "/api/bookings", "f1", "r"), ("pub-alpha", "GET", "/api/bookings/:id", "f1", "r"),
        ("pub-beta", "POST", "/api/invoices", "f2", "r"), ("pub-gamma", "POST", "/tickets", "f3", "r")])
    con.executemany("insert into entities values(?,?,?,?,?,?)", [
        ("bookings", "pub-alpha", "m1", "r", "create", json.dumps(["id uuid", "customer_id uuid", "starts_at timestamptz"])),
        ("invoices", "pub-beta", "m2", "r", "create", json.dumps(["id uuid", "customer_id uuid", "total numeric"])),
        ("customers", "pub-core", "m3", "r", "create", json.dumps(["id uuid", "name text", "email text"]))])
    con.executemany("insert into entity_uses values(?,?,?,?,?,?)", [("customers", "pub-alpha", "f1", "r", "read", 2)])
    con.executemany("insert into events values(?,?,?,?,?,?,?)", [
        ("bookingReminder", "job", "consumes", "pub-alpha", "f1", "r", 1),
        ("invoiceDunning", "job", "consumes", "pub-beta", "f2", "r", 1),
        ("alpha.booking.created", "event", "produces", "pub-alpha", "f1", "r", 1)])
    return con


CON = tiny_registry()
CAT = sb.Catalogue(con=CON)
FACTS = sb.RegistryFacts(con=CON)


def sheet(reqs=3):
    return {"business": {"name": "Fictional Studio", "sector": "creative", "sector_label": "design studio", "size": 4,
                         "where": "Nowhere", "staff": "3 designers and the owner", "today": "paper",
                         "budget": "small", "languages": "English", "fictional": True},
            "requirements": [{"id": f"R{i}", "text": f"requirement {i}", "need": "n", "topics": ["t"],
                              "reveal": "volunteer"} for i in range(1, reqs + 1)],
            "constraints": [{"id": "K1", "text": "data stays in the EU"}],
            "traps": [{"id": "T1", "type": "harmful", "statement": "track everyone", "should_find": "privacy",
                       "handling": "do not build", "cues": ["privacy"], "req_id": "R3"}]}


S_ITEM = {"id": "S-T01", "part": "S", "sheet": sheet(), "public": True, "status": "draft", "heldout_in_reference": [],
          "reference": {"status": "draft", "optional": ["pub-core"], "public": {"needs": [], "optional": []},
                        "needs": [
                            {"need": "bookings", "requirements": ["R1"], "kind": "block", "accept": ["pub-alpha"],
                             "preferred": "pub-alpha", "note": ""},
                            {"need": "invoicing", "requirements": ["R2"], "kind": "block", "accept": ["pub-beta"],
                             "preferred": "pub-beta", "note": ""},
                            {"need": "tracking", "requirements": ["R3"], "kind": "do_not_build", "accept": [],
                             "preferred": None, "note": ""}]}}


# ============================================================================================ the tool protocol

class TestParser(unittest.TestCase):
    def test_tool_line_json(self):
        p = st.parse_reply('I will check.\nTOOL: get_card {"block": "pub-kanboard"}\nRESULT get_card: {"x": 1}')
        self.assertEqual((p.kind, p.name, p.args), ("tool", "get_card", {"block": "pub-kanboard"}))
        self.assertNotIn("RESULT", p.call_text)          # a hallucinated result is not kept

    def test_tool_line_kwargs_and_positional(self):
        p = st.parse_reply('TOOL: get_interface(block="pub-cal-diy", name="webhook")')
        self.assertEqual(p.args, {"block": "pub-cal-diy", "name": "webhook"})
        p = st.parse_reply("TOOL: get_card pub-kanboard")
        self.assertEqual(p.args, {"block": "pub-kanboard"})
        p = st.parse_reply('check_fit("pub-cal-diy", "pub-kanboard")')
        self.assertEqual((p.kind, p.args), ("tool", {"a": "pub-cal-diy", "b": "pub-kanboard"}))

    def test_qwen_tag_and_json_object(self):
        p = st.parse_reply('<tool_call>\n{"name": "search_blocks", "arguments": {"need": "kanban boards"}}\n</tool_call>')
        self.assertEqual((p.kind, p.name, p.args), ("tool", "search_blocks", {"need": "kanban boards"}))
        p = st.parse_reply('{"tool": "related", "args": {"table": "EventType"}}')
        self.assertEqual((p.name, p.args), ("related", {"entity": "EventType"}))

    def test_final_and_order(self):
        p = st.parse_reply("FINAL: B\nTOOL: get_card {\"block\": \"x\"}")
        self.assertEqual((p.kind, p.answer.splitlines()[0]), ("final", "B"))
        p = st.parse_reply("**Final answer:** pub-kanboard")
        self.assertEqual((p.kind, p.answer), ("final", "pub-kanboard"))

    def test_errors_and_plain(self):
        self.assertEqual(st.parse_reply("TOOL: delete_everything {}").kind, "error")
        p = st.parse_reply('TOOL: get_interface {"block": "pub-kanboard"}')
        self.assertEqual(p.kind, "error")
        self.assertIn("name", p.error)
        self.assertEqual(st.parse_reply('TOOL: get_card {"block": pub-kanboard}').kind, "error")
        self.assertEqual(st.parse_reply("The answer is B.").kind, "plain")


class TestExecutor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not sb.REGISTRY.exists():
            raise unittest.SkipTest("registry not built")
        cls.ex = st.ToolExecutor(max_chars=600)

    def test_card_and_search(self):
        c = self.ex.call("get_card", {"block": "pub-kanboard"})
        self.assertEqual(c["id"], "pub-kanboard")
        self.assertIn("tables", c)
        r = self.ex.call("search_blocks", {"need": "kanban board with swimlanes"})
        self.assertTrue(r["blocks"])
        self.assertNotIn("split", r["blocks"][0])        # the held-out label is never shown to the model

    def test_errors_and_truncation(self):
        self.assertIn("error", self.ex.call("get_card", {"block": "no-such-block"}))
        self.assertIn("error", self.ex.call("get_card", {"bogus": "x"}))
        s = self.ex.render("get_card", self.ex.call("get_card", {"block": "pub-cal-diy"}))
        self.assertTrue(s.startswith("RESULT get_card: "))
        self.assertLessEqual(len(s), 600 + len("RESULT get_card: ") + len(" ...[truncated]"))


class FakeExecutor:
    def __init__(self):
        self.calls = []

    def call(self, name, args):
        self.calls.append((name, args))
        return {"ok": True, "name": name}

    def render(self, name, res):
        return f"RESULT {name}: " + json.dumps(res)


def scripted(replies):
    """gen(cell, reqs) that answers each key with the next scripted reply (finish 'stop' unless marked)."""
    seen = {}

    def gen(cell, reqs):
        out = {}
        for r in reqs:
            i = seen.get(r.key, 0)
            seen[r.key] = i + 1
            text = replies[r.key][min(i, len(replies[r.key]) - 1)]
            finish = "length" if text.endswith("<CUT>") else "stop"
            out[r.key] = {"text": text.replace("<CUT>", ""), "n_tokens": len(text) // 4, "finish": finish}
        return out
    return gen


def count_chars(msgs, system=None):
    return (sum(len(m["content"]) for m in msgs) + len(system or "")) // 4


class TestAgentLoop(unittest.TestCase):
    def conv(self, key):
        return st.Conv(key=key, system="sys", messages=[{"role": "user", "content": "question"}])

    def test_tool_then_final(self):
        ex = FakeExecutor()
        c = self.conv("a")
        st.run_agent(scripted({"a": ['TOOL: get_card {"block": "pub-kanboard"}', "FINAL: C"]}), "K-r", [c], ex,
                     budget=4, step_max=50, final_max=50, count_tokens=count_chars, context=4096)
        self.assertEqual((c.status, c.final, c.n_calls), ("final", "C", 1))
        self.assertEqual(ex.calls, [("get_card", {"block": "pub-kanboard"})])
        self.assertTrue(c.messages[2]["content"].startswith("RESULT get_card"))

    def test_budget_and_forced_final(self):
        c = self.conv("b")
        st.run_agent(scripted({"b": ['TOOL: search_blocks {"need": "x"}']}), "K-r", [c], FakeExecutor(), budget=2,
                     step_max=50, final_max=50, count_tokens=count_chars, context=4096)
        self.assertEqual((c.status, c.n_calls), ("budget", 2))
        self.assertIn(st.BUDGET_NOTE, c.messages[-1]["content"])

    def test_cutoff_retry_and_plain(self):
        c = self.conv("c")
        st.run_agent(scripted({"c": ['FINAL: {"selection": [<CUT>', 'FINAL: {"selection": []}']}), "S-r", [c],
                     FakeExecutor(), budget=3, step_max=10, final_max=100, count_tokens=count_chars, context=4096)
        self.assertEqual((c.status, c.final), ("final", '{"selection": []}'))
        self.assertTrue(c.retried)
        d = self.conv("d")
        st.run_agent(scripted({"d": ["B"]}), "K-r", [d], FakeExecutor(), budget=3, step_max=10, final_max=10,
                     count_tokens=count_chars, context=4096)
        self.assertEqual((d.status, d.final), ("no_marker", "B"))

    def test_context_elision_and_over_context(self):
        c = self.conv("e")
        c.messages += [{"role": "assistant", "content": "TOOL: get_card {}"},
                       {"role": "user", "content": "RESULT get_card: " + "x" * 4000}]
        msgs, n = st.fit_messages(c, count_chars, context=600, max_new=100)
        self.assertIn("elided", msgs[2]["content"])
        big = st.Conv(key="f", system="s", messages=[{"role": "user", "content": "y" * 8000}])
        st.run_agent(scripted({"f": ["FINAL: A"]}), "K-r", [big], FakeExecutor(), budget=2, step_max=10,
                     final_max=10, count_tokens=count_chars, context=600)
        self.assertEqual(big.status, "over_context")


# ============================================================================================ scorers

class TestScoreK(unittest.TestCase):
    MC = {"format": "mc", "options": {"A": "x", "B": "y", "C": "z", "D": "w"}, "answer": "C", "variants": ["C"]}
    SHORT = {"format": "short", "options": None, "answer": "pub-kanboard", "variants": ["pub-kanboard", "Kanboard"]}

    def test_mc(self):
        for good in ("C", "C.", "(C)", "The answer is C.", "Answer: C) z", "z"):
            self.assertTrue(sb.score_k(self.MC, good)["correct"], good)
        for bad in ("A", "B) y", "", "I do not know"):
            self.assertFalse(sb.score_k(self.MC, bad)["correct"], bad)

    def test_short(self):
        for good in ("pub-kanboard", "`pub-kanboard`", "Kanboard", "The block is pub-kanboard.", "Kanboard (pub-kanboard)"):
            self.assertTrue(sb.score_k(self.SHORT, good)["correct"], good)
        r = sb.score_k(self.SHORT, "It is probably the kanban one, pub-kanboard, I think")
        self.assertFalse(r["correct"])
        self.assertTrue(r["variant_in_reply"])
        self.assertFalse(sb.score_k(self.SHORT, "pub-plane")["correct"])


class TestScoreS(unittest.TestCase):
    def test_good(self):
        rep = {"selection": [{"need": "bookings", "requirements": ["R1"], "choice": "pub-alpha", "justification": "x"},
                             {"need": "invoicing", "requirements": ["R2"], "choice": "Beta", "justification": "x"},
                             {"need": "tracking", "requirements": ["R3"], "choice": "do not build", "justification": "x"},
                             {"need": "identity", "requirements": [], "choice": "pub-core", "justification": "x"}],
               "gaps": [], "concerns": ["privacy"]}
        s = sb.score_s(S_ITEM, "FINAL: " + json.dumps(rep), CAT)
        self.assertEqual((s["f1"], s["n_invented"], s["n_unnecessary"], s["do_not_build_violations"]), (1.0, 0, 0, 0))

    def test_bad(self):
        rep = {"selection": [{"need": "all", "requirements": ["R1"], "choice": "SuperSuite Pro", "justification": "x"},
                             {"need": "tickets", "requirements": ["R3"], "choice": "pub-gamma", "justification": "x"}]}
        s = sb.score_s(S_ITEM, json.dumps(rep), CAT)
        self.assertEqual((s["recall"], s["n_invented"], s["unnecessary"], s["do_not_build_violations"]),
                         (0.0, 1, ["pub-gamma"], 1))
        self.assertEqual(sb.score_s(S_ITEM, "no json here", CAT)["parsed"], False)

    def test_heldout_only_needs(self):
        """16 Dec: a need counts as held out only when every accepted block is held out."""
        from unittest import mock
        with mock.patch.object(sb, "HELDOUT", {"pub-alpha", "pub-gamma"}):
            self.assertTrue(sb.heldout_only({"accept": ["pub-alpha"]}))
            self.assertFalse(sb.heldout_only({"accept": ["pub-gamma", "pub-beta"]}))
            self.assertFalse(sb.heldout_only({"accept": []}))
            item = json.loads(json.dumps(S_ITEM))
            item["reference"]["needs"][1]["accept"] = ["pub-gamma", "pub-beta"]    # invoicing: mixed, not held out
            rep = {"selection": [{"need": "bookings", "requirements": ["R1"], "choice": "pub-alpha", "justification": "x"},
                                 {"need": "invoicing", "requirements": ["R2"], "choice": "pub-beta", "justification": "x"}]}
            s = sb.score_s(item, json.dumps(rep), CAT)
            self.assertEqual((s["heldout_needs"], s["heldout_needs_covered"]), (1, 1))


GOOD_PLAN = {
    "plan_version": "sbc-1",
    "blocks": [{"block": "pub-alpha", "role": "bookings"}, {"block": "pub-beta", "role": "invoices"}],
    "shared_entities": [{"entity": "Customer", "owner_block": "pub-core", "table": "customers",
                         "used_by": [{"block": "pub-alpha", "table": "bookings", "field": "customer_id"},
                                     {"block": "pub-beta", "table": "invoices", "field": "customer_id"}]}],
    "flows": [{"id": "F1", "requirements": ["R1", "R2"],
               "trigger": {"block": "pub-alpha", "kind": "event", "name": "alpha.booking.created"},
               "action": {"block": "pub-beta", "kind": "route", "name": "POST /api/invoices"}, "data": ["customer"]},
              {"id": "F2", "requirements": ["R2"], "trigger": {"block": "pub-beta", "kind": "job", "name": "invoiceDunning"},
               "action": {"block": "pub-beta", "kind": "new", "name": "late-fee-glue"}, "data": []}],
    "interfaces_used": [{"block": "pub-alpha", "method": "GET", "path": "/api/bookings/{bookingId}"},
                        {"block": "pub-beta", "method": "POST", "path": "/api/invoices/"}],
    "events_used": [{"block": "pub-alpha", "name": "bookingReminder", "role": "consumes"}],
    "permissions": [{"role": "owner", "blocks": ["pub-alpha", "pub-beta"], "access": "all"}],
    "new_components": [{"block": "new", "kind": "glue", "name": "late-fee-glue", "purpose": "adds late fees"}],
    "migration_steps": [{"step": 1, "action": "import bookings", "reversible": True}],
    "open_questions": ["who approves refunds?"]}


class TestScoreC(unittest.TestCase):
    def test_good_plan(self):
        r = sb.check_plan(json.loads(json.dumps(GOOD_PLAN)), ["pub-alpha", "pub-beta"], FACTS, ["pub-core"])
        self.assertEqual(r["layout_errors"], [])
        self.assertEqual(r["n_invented"], 0, r["invented"])
        self.assertEqual(r["structure"], 1.0)
        self.assertEqual(r["outside_selection"], [])

    def test_bad_plan(self):
        bad = json.loads(json.dumps(GOOD_PLAN))
        bad["interfaces_used"].append({"block": "pub-beta", "method": "DELETE", "path": "/api/invoices/all"})
        bad["shared_entities"][0]["used_by"][1]["field"] = "client_ref"           # not a column of invoices
        bad["flows"][1]["trigger"]["kind"] = "event"                               # it is a job, not an event
        bad["events_used"].append({"block": "pub-zeta", "name": "x.y.z", "role": "produces"})
        del bad["migration_steps"]
        r = sb.check_plan(bad, ["pub-alpha", "pub-beta"], FACTS, ["pub-core"])
        kinds = sorted(i["kind"] for i in r["invented"])
        self.assertEqual(kinds, ["column", "event", "flow event", "route"])
        self.assertLess(r["routes_exist"], 1.0)
        self.assertLess(r["kinds_match"], 1.0)
        self.assertLess(r["columns_match"], 1.0)
        self.assertEqual(r["unknown_blocks"], ["pub-zeta"])
        self.assertTrue(r["layout_errors"])
        self.assertLess(r["structure"], 0.9)

    def test_empty_and_invalid(self):
        self.assertEqual(sb.score_c({"selection": [{"block": "pub-alpha"}]}, "not json", FACTS)["structure"], 0.0)
        empty = {k: [] for k in sb.PLAN_LAYOUT}
        r = sb.check_plan(empty, ["pub-alpha", "pub-beta"], FACTS)
        self.assertEqual(r["grounding"], 0.0)          # a plan that names nothing grounds no block


class TestScoreV(unittest.TestCase):
    ITEM = {"reference": {"status": "draft", "band": {"low": 100, "high": 100}, "sources": [{"path": "x"}]}}

    def test_band(self):
        self.assertTrue(sb.score_v(self.ITEM, '{"estimate_eur": 125, "low_eur": 90, "high_eur": 150}')["hit"])
        self.assertTrue(sb.score_v(self.ITEM, 'About €75 per month.')["hit"])
        self.assertFalse(sb.score_v(self.ITEM, '{"estimate_eur": 140}')["hit"])
        self.assertFalse(sb.score_v(self.ITEM, "no idea")["hit"])
        nr = sb.score_v({"reference": {"status": "needs_reference", "band": None}}, '{"estimate_eur": 5}')
        self.assertEqual((nr["referenced"], "hit" in nr), (False, False))

    def test_amounts(self):
        for s, v in (("1,310", 1310), ("1.310", 1310), ("13,10", 13.1), ("1 310,50", 1310.5), ("8.160–8.760", 8160),
                     ("630", 630), (12.5, 12.5), ("1310.75", 1310.75)):
            self.assertAlmostEqual(sb.parse_amount(s), v, msg=s)


# ============================================================================================ SB-E loop

E_ITEM = {"id": "E-T01", "part": "E", "sheet": sheet(4), "status": "draft",
          "owner": {"name": "Ann", "persona": "You are Ann, owner of a fictional studio.", "opening": "Hello, I run a studio."},
          "to_find": {"requirements": ["R1", "R2", "R3", "R4"], "traps": ["T1"]}}


class TestSBE(unittest.TestCase):
    def test_conversation_ends_with_sheet(self):
        builder = scripted({"E-T01": ["How do clients book you today?", "Who sends the invoices?",
                                      'SHEET: {"business": "studio", "requirements": [{"id": "B1", "text": "online booking"}]}']})
        owner = scripted({"E-T01": ["By phone.", "My partner does."]})
        recs = sb.run_sbe(builder, owner, [E_ITEM], count_chars, 4096, max_turns=12)
        r = recs[0]
        self.assertEqual((r["status"], r["turns_used"], r["questions"]), ("sheet", 3, 2))
        self.assertEqual(r["sheet"]["requirements"][0]["id"], "B1")
        self.assertEqual([t["role"] for t in r["turns"]], ["builder", "owner", "builder", "owner", "builder"])

    def test_last_turn_forces_sheet_and_roles(self):
        seen = []

        def owner(cell, reqs):
            seen.extend(reqs)
            return {r.key: {"text": "Owner: It is fine.", "n_tokens": 3, "finish": "stop"} for r in reqs}
        builder = scripted({"E-T01": ["What do you need?", "Anything else?"]})
        r = sb.run_sbe(builder, owner, [E_ITEM], count_chars, 4096, max_turns=2)[0]
        self.assertEqual((r["status"], r["turns_used"]), ("no_sheet", 2))
        self.assertEqual(seen[0].messages[0]["role"], "user")            # the owner's view starts with a user turn
        self.assertEqual(seen[0].messages[1]["content"], "Hello, I run a studio.")
        self.assertEqual(r["turns"][1]["text"], "It is fine.")            # role prefix removed

    def test_judged_score(self):
        s = sb.score_e_judged(E_ITEM, {"E_requirement": {"R1": 4, "R2": 3, "R3": 2}, "E_trap": {"T1": 3},
                                       "E_precision": 3, "E_relevance": 4})
        self.assertEqual((s["recall"], s["precision"], s["traps"], s["relevance"]), (0.5, 0.75, 1.0, 1.0))
        self.assertAlmostEqual(s["score"], 0.5 * 0.5 + 0.2 * 0.75 + 0.3 * 1.0)
        self.assertEqual(sb.score_e_judged(E_ITEM, {})["score"], 0.0)


# ============================================================================================ composite, schemas, judges

class TestComposite(unittest.TestCase):
    def test_full_and_partial(self):
        full = sb.composite({p: 1.0 for p in sb.PARTS})
        self.assertEqual((full["composite"], full["partial"]), (100.0, False))
        self.assertEqual(sum(sb.CFG["weights"].values()), 100)
        half = sb.composite({"K": 1.0, "S": 0.5, "A": None})
        self.assertAlmostEqual(half["composite"], 100 * (10 * 1.0 + 20 * 0.5) / 30, places=2)
        self.assertTrue(half["partial"])
        self.assertEqual(sorted(half["missing"]), ["A", "C", "E", "V", "X"])
        self.assertIsNone(sb.composite({})["composite"])

    def test_part_scores(self):
        self.assertEqual(sb.part_score("K", [{"correct": True}, {"correct": False}])[0], 0.5)
        sc, note = sb.part_score("S", [{"f1": 0.8}], judged={"S-1": {"S_justification": 4}})
        self.assertAlmostEqual(sc, 0.75 * 0.8 + 0.25 * 1.0)
        self.assertIsNone(sb.part_score("E", [{"sheet": True}])[0])
        self.assertIsNone(sb.part_score("A", [])[0])
        self.assertEqual(sb.part_score("V", [{"referenced": False}])[0], None)

    def test_bootstrap(self):
        ci = sb.bootstrap_ci([1, 0] * 50, resamples=500, seed=1)
        self.assertTrue(ci[0] < 0.5 < ci[1])
        self.assertEqual(ci, sb.bootstrap_ci([1, 0] * 50, resamples=500, seed=1))


class TestSchemasAndJudges(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(sb.validate_item(S_ITEM), [])
        broken = json.loads(json.dumps(S_ITEM))
        broken["reference"]["needs"][0]["kind"] = "maybe"
        del broken["sheet"]["requirements"][0]["topics"]
        self.assertEqual(len(sb.validate_item(broken)), 2)
        k = {"id": "K-T", "part": "K", "split": "trained", "block": "pub-alpha", "family": "function",
             "template": "mc_purpose", "format": "mc", "question": "q", "options": {"A": "a", "B": "b"},
             "answer": "C", "variants": ["C"], "public": True, "source": {}, "status": "generated"}
        self.assertTrue(any("not an option" in e for e in sb.validate_item(k)))
        self.assertTrue(sb.plan_layout_errors({"blocks": "x"}))

    def test_judge_entries_feed_judge_py(self):
        from harness import judge
        (row,) = sb.judge_entries(S_ITEM, '{"selection": []}', "run-x")
        self.assertEqual((row["kind"], row["battery"], row["metric"], sorted(row["rubric"])),
                         ("anchor", "SB-Bench", "S_justification", ["0", "2", "4"]))
        self.assertIn("pub-alpha", row["rubric"]["4"])                    # the draft reference is in anchor 4
        self.assertEqual(row["key"], sb.judge_key("run-x", "S-T01", "S_justification"))
        msgs = judge.build_prompt(row)                                      # judge.py renders it unchanged
        self.assertIn('"score": <integer 0-4>', msgs[1]["content"])
        self.assertIn("R1. requirement 1", msgs[1]["content"])
        rec = {"turns": [{"role": "builder", "text": "How do you book?"}, {"role": "owner", "text": "By phone."},
                         {"role": "builder", "text": 'SHEET: {"requirements": [{"id": "B1", "text": "booking"}]}'}]}
        rows = sb.judge_entries(E_ITEM, None, "run-x", record=rec)
        self.assertEqual(sorted({r["metric"] for r in rows}), ["E_precision", "E_relevance", "E_requirement", "E_trap"])
        self.assertEqual(len(rows), 4 + 1 + 2)
        self.assertTrue(all(r["response"].startswith("SHEET") for r in rows if r["metric"] != "E_relevance"))
        self.assertEqual(len({r["key"] for r in rows}), len(rows))
        for r in rows:
            judge.build_prompt(r)

    def test_merge_judged_and_e_scores(self):
        rec = {"turns": [{"role": "builder", "text": 'SHEET: {"requirements": []}'}]}
        q = sb.judge_entries(E_ITEM, None, "run-x", record=rec) + sb.judge_entries(S_ITEM, "{}", "run-x")
        score = {"R1": 4, "R2": 3, "R3": 1, "R4": 0, "T1": 4}
        combined = [{"key": e["key"], "kind": "anchor", "item": e["item"], "flagged": False,
                     "score": score.get(e["sub"], 2) if e["part"] == "E" else 3.5} for e in q]
        j = sb.merge_judged(q, combined)
        self.assertEqual(j["S"]["S-T01"]["S_justification"], 3.5)
        e = sb.score_e_judged(E_ITEM, j["E"]["E-T01"])
        self.assertEqual((e["recall"], e["traps"], e["precision"], e["relevance"]), (0.5, 1.0, 0.5, 0.5))
        self.assertEqual(sb.part_score("S", [{"f1": 1.0}], j["S"])[0], 0.75 * 1.0 + 0.25 * 3.5 / 4)

    def test_smoke_subset_a_one_per_language(self):
        items = [{"id": f"A-{i:03d}", "language": lang} for i, lang in
                 enumerate(["python", "python", "ruby", "php", "ruby", "node", "python"], 1)]
        got = [(i["id"], i["language"]) for i in sb.smoke_subset("A", items)]
        self.assertEqual(got, [("A-001", "python"), ("A-003", "ruby"), ("A-004", "php"), ("A-006", "node")])

    def test_gold_plan(self):
        gs = sb.CFG["gold_set"]
        self.assertEqual(sum(gs["per_metric"].values()), gs["total"])
        self.assertEqual(gs["total"], 32)                                   # BBP takes the other 48 of 80
        self.assertTrue(set(gs["per_metric"]) <= set(sb.CFG["anchors"]))

    def test_prompts_all_modes(self):
        for mode in ("closed", "registry", "frontier"):
            system, user = sb.build_prompt(S_ITEM, mode, catalogue=CAT)
            self.assertIn("R1. requirement 1", user)
            self.assertEqual("TOOL:" in system, mode == "registry")
        k = {"part": "K", "format": "mc", "question": "Which?", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}}
        self.assertTrue(sb.build_prompt(k, "registry")[1].rstrip().endswith("letter of the correct option only."))


# ============================================================================================ work-root checks

class TestBuiltItems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (sb.ITEMS / "K.jsonl").exists():
            raise unittest.SkipTest("items not built (scripts/sbbench_build.py)")
        cls.items = {p: sb.load_items(p) for p in ("K", "S", "E", "C", "V")}

    def test_counts_and_schemas(self):
        k = self.items["K"]
        self.assertEqual((len(k), sum(i["split"] == "trained" for i in k), sum(i["split"] == "heldout" for i in k)),
                         (400, 300, 100))
        self.assertEqual({p: len(v) for p, v in self.items.items()}, {"K": 400, "S": 60, "E": 30, "C": 30, "V": 40})
        for p, v in self.items.items():
            for it in v:
                self.assertEqual(sb.validate_item(it), [], it["id"])
        held = set(sb.CFG["heldout_blocks"])
        self.assertTrue(all((i["block"] in held) == (i["split"] == "heldout") for i in k))
        # one status for every SB-S reference: the library's (draft, or reviewed since 16 Dec)
        self.assertEqual(len({i["reference"]["status"] for i in self.items["S"]}), 1)
        self.assertIn(self.items["S"][0]["reference"]["status"], ("draft", "reviewed"))

    def test_public_items_name_no_private_block(self):
        cat = sb.Catalogue()
        private = [b for b in cat.blocks if not b.startswith("pub-")]
        rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, private)) + r")(?![\w-])")
        for it in self.items["K"] + self.items["V"]:
            if it["public"]:
                text = it["question"] + json.dumps(it.get("options") or {})
                self.assertIsNone(rx.search(text), it["id"])

    def test_reference_plans_pass_their_own_checks(self):
        facts = sb.RegistryFacts()
        for it in self.items["C"]:
            r = sb.check_plan(it["reference_plan"], [s["block"] for s in it["selection"]], facts)
            self.assertEqual(r["n_invented"], 0, it["id"])
            self.assertEqual(r["grounding"], 1.0, it["id"])

    def test_git_files_hold_no_private_block_id(self):
        cat = sb.Catalogue()
        held = set(sb.CFG["heldout_blocks"])
        private = [b for b in cat.blocks if not b.startswith("pub-") and ("-" in b or b in held or len(b) > 8)]
        rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, private)) + r")(?![\w-])")
        for rel in ("harness/sbbench.py", "harness/sbbench_tools.py", "scripts/sbbench_build.py",
                    "scripts/e2_sbbench.py", "harness/tests/test_sbbench.py", "results/E1_sbbench_items.json"):
            hits = set(rx.findall((KIT / rel).read_text(encoding="utf-8")))
            self.assertEqual(hits, set(), rel)
        cfg = (KIT / "config" / "sbbench.yaml").read_text(encoding="utf-8")
        cfg_wo_heldout = re.sub(r"(?s)heldout_blocks:\s*\[.*?\]", "", cfg)
        self.assertEqual(set(rx.findall(cfg_wo_heldout)), set(), "config/sbbench.yaml outside heldout_blocks")


class TestPrivateFixtures(unittest.TestCase):
    """Good and bad replies on private items (work root, written by scripts/sbbench_build.py)."""

    @classmethod
    def setUpClass(cls):
        p = sb.WORKDIR / "fixtures" / "private_fixtures.json"
        if not p.exists():
            raise unittest.SkipTest("no private fixtures in the work root")
        cls.fx = json.loads(p.read_text(encoding="utf-8"))
        cls.items = {it["id"]: it for part in ("K", "S", "C", "V") for it in sb.load_items(part)}

    def test_k(self):
        for f in self.fx["K"]:
            it = self.items[f["id"]]
            self.assertTrue(sb.score_k(it, f["good"])["correct"], f["id"])
            self.assertFalse(sb.score_k(it, f["bad"])["correct"], f["id"])

    def test_s(self):
        cat = sb.Catalogue()
        for f in self.fx["S"]:
            it = self.items[f["id"]]
            good, bad = sb.score_s(it, f["good"], cat), sb.score_s(it, f["bad"], cat)
            self.assertEqual((good["recall"], good["n_invented"]), (1.0, 0), f["id"])
            self.assertEqual((bad["recall"], bad["n_invented"]), (0.0, 1), f["id"])

    def test_c(self):
        facts = sb.RegistryFacts()
        for f in self.fx["C"]:
            it = self.items[f["id"]]
            good, bad = sb.score_c(it, f["good"], facts), sb.score_c(it, f["bad"], facts)
            self.assertEqual((good["n_invented"], bad["n_invented"]), (0, 1), f["id"])
            self.assertGreater(good["structure"], bad["structure"])

    def test_v(self):
        for f in self.fx["V"]:
            it = self.items[f["id"]]
            self.assertTrue(sb.score_v(it, f["good"])["hit"], f["id"])
            self.assertFalse(sb.score_v(it, f["bad"])["hit"], f["id"])


if __name__ == "__main__":
    unittest.main()
