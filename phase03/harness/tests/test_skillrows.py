"""Skill-stage training rows (harness/skillrows.py, Q94): the layout of each format, the F4 builder view, the checks."""
import json
import unittest

from harness import sbbench as sb
from harness import skilldlg as D
from harness import skillgen as G
from harness import skillrows as RP
from harness.tests.test_skillfmt import TRAINED, f3_answer, f3_item

NAMES = {"ovm-financial": "Financial", "ovm-calendar": "Calendar", "pub-odoo": "Odoo", "ovm-platform": "Platform"}


def f3_out():
    rs, ref, conc = f3_item()
    return {"key": "SK-001", "read_sheet": rs, "ref": ref, "concerns": conc, "answer": json.loads(f3_answer(ref))}


def f5_out():
    rs, ref, conc = f3_item()
    from harness.skillplan import selection
    reqs = selection(ref)["ovm-financial"]
    plan = {"plan_version": "sbc-1", "blocks": [{"block": "ovm-financial", "role": "keeps the invoices"}],
            "shared_entities": [], "flows": [{"id": "F1", "requirements": reqs,
                                              "trigger": {"block": "ovm-financial", "kind": "ui", "name": "form"},
                                              "action": {"block": "ovm-financial", "kind": "route", "name": "POST /api/invoices"},
                                              "data": []}],
            "interfaces_used": [], "events_used": [], "permissions": [{"role": "owner", "blocks": ["ovm-financial"], "access": "all"}],
            "new_components": [{"block": "new", "kind": "ui", "name": "booking form", "purpose": "customers book online"}],
            "migration_steps": [{"step": 1, "action": "move the open invoices from the spreadsheet", "reversible": True}],
            "open_questions": ["do you really never take bookings by phone?"]}
    return {"key": "SK-001", "read_sheet": rs, "ref": ref, "concerns": conc, "shared": ["ovm-platform"], "plan": plan}


def dialogue(n_builder=4, max_turns=12, opening="We run a small bike shop and send invoices by hand.", **rec):
    turns = []
    for t in range(1, n_builder + 1):
        text = f"Question {t}: how do you take bookings today?" if t < n_builder else 'SHEET: {"business": "a bike shop"}'
        turns.append({"role": "builder", "turn": t, "text": text})
        if t < n_builder:
            turns.append({"role": "owner", "turn": t, "text": f"Answer {t}: by phone, mostly on Saturdays."})
    r = {"id": "SK-001-terse-a1", "slot": "SK-001-terse", "persona": "terse", "opening": opening,
         "record": dict({"turns": turns, "status": "sheet", "trimmed": False, "retried": False}, **rec)}
    if opening is None:
        del r["opening"]
    return r


class Layout(unittest.TestCase):
    def test_f3(self):
        (r,) = RP.f3_rows([f3_out()], NAMES, TRAINED, {"teacher": "J2"})
        self.assertEqual((r["format"], r["block"], r["split"], r["system"]), ("F3", "_skill", "train", RP.SYSTEM))
        user, ans = r["messages"][0]["content"], r["messages"][1]["content"]
        self.assertIn("- ovm-financial (Financial)", user)
        self.assertNotIn("pub-odoo", user)                                  # only trained blocks in the index
        self.assertIn(sb.render_sheet(f3_out()["read_sheet"]), user)
        self.assertTrue(user.endswith(sb.S_LAYOUT))
        self.assertNotIn(sb.CLOSED_SYSTEM, r["system"])                    # the rows' own words
        self.assertEqual(json.loads(ans)["gaps"], json.loads(f3_answer(f3_out()["ref"]))["gaps"])
        self.assertEqual(r["blocks"], ["ovm-financial"])
        self.assertEqual(r["source"], {"teacher": "J2", "sheet": "SK-001"})
        self.assertEqual(r["sha256"], RP._sha(r["system"], r["messages"]))

    def test_f5(self):
        (r,) = RP.f5_rows([f5_out()], NAMES, TRAINED, {})
        user = r["messages"][0]["content"]
        self.assertIn("Selected blocks:\n- ovm-financial (Financial): requirements", user)
        self.assertTrue(user.endswith(sb.C_LAYOUT))
        self.assertNotIn("routes:", user)                                   # no registry facts in the row
        self.assertEqual(json.loads(r["messages"][1]["content"])["plan_version"], "sbc-1")
        self.assertEqual(r["blocks"], ["ovm-financial"])

    def test_f10(self):
        gap = {"key": "SK-001-gap-booking", "sheet": "SK-001", "kind": "gap", "question": "Can your software do this for us? X",
               "answer": {"reply": "No block covers that; it would be built. Who takes the bookings?"}}
        conf = {"key": "SK-001-conflict-T1", "sheet": "SK-001", "kind": "conflict", "a": "Staff see all invoices.",
                "b": "Only I may see invoices.", "answer": {"reply": "These two conflict: which matters more?"}}
        g, c = RP.f10_rows([gap, conf], {})
        self.assertEqual(g["messages"][0]["content"], gap["question"])
        self.assertEqual(c["messages"][0]["content"], "Staff see all invoices. Only I may see invoices. Can you set that up for us?")
        self.assertEqual((g["kind"], c["kind"], c["messages"][1]["content"]), ("gap", "conflict", conf["answer"]["reply"]))


class F4(unittest.TestCase):
    def test_turns(self):
        self.assertEqual(RP.f4_turns(6, 6, 3, "s"), RP.f4_turns(6, 6, 3, "s"))   # seeded
        for seed in "abcdefgh":
            t = RP.f4_turns(6, 6, 3, seed)
            self.assertEqual((len(t), t[-1]), (3, 6))
            self.assertTrue(all(1 <= x < 6 for x in t[:-1]))
        self.assertEqual(RP.f4_turns(1, 1, 3, "s"), [1])
        self.assertEqual(RP.f4_turns(2, 2, 3, "s"), [1, 2])

    def test_builder_view(self):
        d = dialogue(n_builder=4)
        rows = RP.f4_rows([d], 12, {}, k=4)
        self.assertEqual([r["source"]["turn"] for r in rows], [1, 2, 3, 4])
        turns = d["record"]["turns"]
        for r in rows:
            i = [j for j, t in enumerate(turns) if t["role"] == "builder"][r["source"]["turn"] - 1]
            self.assertEqual(r["messages"][:-1], sb.builder_view(d["opening"], turns[:i]))   # what the builder saw
            self.assertEqual(r["messages"][-1], {"role": "assistant", "content": turns[i]["text"]})
            self.assertNotIn(D.EXPERT_BRIEF, r["system"])                   # the generation brief is not in the row
            self.assertIn('{"business"', r["system"])                       # SB-E's SHEET layout is
        self.assertEqual([r["kind"] for r in rows], ["question"] * 3 + ["sheet"])
        self.assertEqual(rows[-1]["source"]["sheet"], "SK-001")

    def test_last_turn_note(self):
        rows = RP.f4_rows([dialogue(n_builder=3)], 3, {}, k=3)
        self.assertTrue(rows[-1]["messages"][-2]["content"].endswith(sb.LAST_TURN_NOTE))
        self.assertFalse(rows[0]["messages"][-2]["content"].endswith(sb.LAST_TURN_NOTE))

    def test_skips(self):
        self.assertEqual(RP.f4_skip(dialogue(opening=None)), "no_opening")
        self.assertEqual(RP.f4_skip(dialogue(trimmed=True)), "trimmed")
        self.assertIsNone(RP.f4_skip(dialogue(retried=True)))          # the SHEET asked for again: rows all the same
        self.assertIsNone(RP.f4_skip(dialogue()))
        rows = RP.f4_rows([dialogue(n_builder=3, retried=True)], 12, {}, k=3)
        self.assertEqual(rows[-1]["messages"][-1]["content"], 'SHEET: {"business": "a bike shop"}')
        self.assertNotIn(sb.SHEET_CUTOFF_NOTE, json.dumps(rows[-1]["messages"]))
        self.assertEqual(RP.f4_rows([dialogue(opening=None), dialogue(trimmed=True)], 12, {}), [])


class Check(unittest.TestCase):
    def test_heldout_named(self):
        (r,) = RP.f3_rows([f3_out()], NAMES, TRAINED, {})
        terms = ["pub-odoo", "Odoo"]
        self.assertEqual(RP.check_row(r, terms), "ok")
        r["messages"][1]["content"] = r["messages"][1]["content"].replace("custom form", "custom form, as in Odoo")
        self.assertEqual(RP.check_row(r, terms), "names_heldout_or_dev")
        r["messages"][1]["content"] = ""
        self.assertEqual(RP.check_row(r, terms), "empty")

    def test_overlap_free_text_only(self):
        (r,) = RP.f5_rows([f5_out()], NAMES, TRAINED, {})
        plan_json = r["messages"][1]["content"]
        grams = G.sbbench_ngrams([plan_json])                              # the same JSON as an SB-C reference
        self.assertEqual(RP.check_row(r, [], grams), "ok")                  # structure and routes: not test text
        free = G.sbbench_ngrams(["Item: move the open invoices from the spreadsheet into the new tables before the "
                                 "first month ends and keep the old file for a year."])
        p = json.loads(plan_json)
        p["migration_steps"][0]["action"] = ("move the open invoices from the spreadsheet into the new tables before the "
                                             "first month ends")
        r["messages"][1]["content"] = json.dumps(p)
        self.assertEqual(RP.check_row(r, [], free), "sbbench_overlap")       # the plan's free text is checked
        (f3,) = RP.f3_rows([f3_out()], NAMES, TRAINED, {})
        j = json.loads(f3["messages"][1]["content"])["selection"][0]["justification"]
        self.assertEqual(RP.check_row(f3, [], G.sbbench_ngrams(["x " + j])), "sbbench_overlap")

    def test_protocol_version(self):
        v = RP.protocol_version()
        self.assertRegex(v, r"^[0-9a-f]{12}$")
        self.assertEqual(v, RP.protocol_version())


if __name__ == "__main__":
    unittest.main()
