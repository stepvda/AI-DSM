"""Skill-stage F3 and sheet-level F10 (harness/skillfmt.py): the sheet as read, the reference choices, the checks."""
import json
import unittest

from harness import skillfmt as F
from harness import skillgen as G
from harness.tests.test_skillgen import good_sheet, spec

LIB = {"invoicing": {"area": "invoices and payments",
                     "ref": {"kind": "block", "accept": ["pub-odoo", "ovm-financial"], "preferred": "pub-odoo"}},
       "booking": {"area": "bookings by customers", "ref": {"kind": "build", "accept": ["ovm-calendar"], "preferred": None}}}
TRAINED = {"ovm-financial", "ovm-calendar"}


def sheet():
    sp = spec(needs_area={k: v["area"] for k, v in LIB.items()})
    sh, why = G.check_sheet(json.dumps(good_sheet()), sp)
    assert why == "ok", why
    return sh


class Reading(unittest.TestCase):
    def test_traps_among_requirements(self):
        sh = sheet()
        rs, trap_req, old_new = F.sheet_for_reading(sh)
        self.assertEqual(len(rs["requirements"]), 17)                  # 16 + the volunteered contradiction
        self.assertEqual([r["id"] for r in rs["requirements"]], [f"R{i}" for i in range(1, 18)])
        self.assertEqual(set(trap_req), {"T1"})                        # T2 is unstated: not in a written sheet
        r = next(x for x in rs["requirements"] if x["id"] == trap_req["T1"])
        self.assertEqual(r["text"], sh["traps"][0]["statement"])
        self.assertEqual(r["need"], "booking")                         # T1 concerns R2, a booking requirement
        self.assertEqual(len(old_new), 16)
        self.assertNotIn("_trap", json.dumps(rs))
        self.assertEqual(F.sheet_for_reading(sh), F.sheet_for_reading(sh))
        self.assertGreater(len({F.sheet_for_reading(sh, seed=k)[1]["T1"] for k in range(20)}), 3)   # seeded spots

    def test_choose(self):
        self.assertEqual(F.choose(LIB["invoicing"]["ref"], TRAINED), "ovm-financial")   # preferred is held out
        self.assertEqual(F.choose(LIB["invoicing"]["ref"], TRAINED | {"pub-odoo"}), "pub-odoo")
        self.assertIsNone(F.choose(LIB["invoicing"]["ref"], {"ovm-calendar"}))
        self.assertEqual(F.choose(LIB["booking"]["ref"], TRAINED), "build")
        self.assertEqual(F.choose({"kind": "external", "accept": []}, set()), "external")

    def test_reference(self):
        sh = sheet()
        rs, trap_req, _ = F.sheet_for_reading(sh)
        ref = F.reference(rs, trap_req, LIB, TRAINED)
        self.assertEqual([(e["need"], e["choice"]) for e in ref], [("invoicing", "ovm-financial"), ("booking", "build")])
        self.assertEqual(sum(len(e["requirements"]) for e in ref), 17)
        self.assertIn(trap_req["T1"], ref[1]["requirements"])
        with self.assertRaises(ValueError):
            F.reference(rs, trap_req, LIB, {"ovm-calendar"})


def f3_item():
    sh = sheet()
    rs, trap_req, _ = F.sheet_for_reading(sh)
    ref = F.reference(rs, trap_req, LIB, TRAINED)
    return rs, ref, F.concerns(sh, trap_req)


def f3_answer(ref, **kw):
    sel = [{"need": e["area"], "requirements": list(e["requirements"]), "choice": e["choice"],
            "justification": "this choice keeps the invoices and the bookings of the shop in one place for the staff"}
           for e in ref]
    d = {"selection": sel, "gaps": ["online bookings would be built as a small custom form for the shop"],
         "concerns": ["the owner says phone bookings never happen, but they take them on Saturdays"]}
    d.update(kw)
    return json.dumps(d)


class F3(unittest.TestCase):
    def test_prompt(self):
        rs, ref, conc = f3_item()
        p = F.f3_prompt(rs, ref, conc, {"ovm-financial": "invoices, quotes and payments"})
        self.assertIn("ovm-financial (invoices, quotes and payments)", p)
        self.assertIn("build (no block covers this; it must be made)", p)
        self.assertIn(conc[0]["should_find"], p)
        self.assertIn("Business: Fietsherstel De Spaak", p)
        self.assertNotIn("pub-odoo", p)

    def test_good(self):
        rs, ref, conc = f3_item()
        ans, why = F.check_f3(f3_answer(ref), ref, conc, block_terms=["ovm-financial", "pub-odoo", "ovm-calendar"])
        self.assertEqual(why, "ok")
        self.assertEqual([e["choice"] for e in ans["selection"]], ["ovm-financial", "build"])

    def test_reasons(self):
        rs, ref, conc = f3_item()
        self.assertEqual(F.check_f3("no json here", ref, conc), (None, "not_json"))
        bad = json.loads(f3_answer(ref)); bad["selection"][0]["choice"] = "ovm-calendar"
        self.assertEqual(F.check_f3(json.dumps(bad), ref, conc)[1], "choices_changed")
        bad = json.loads(f3_answer(ref)); bad["selection"][1]["requirements"].pop()
        self.assertEqual(F.check_f3(json.dumps(bad), ref, conc)[1], "choices_changed")
        bad = json.loads(f3_answer(ref)); bad["selection"][0]["justification"] = "it fits"
        self.assertEqual(F.check_f3(json.dumps(bad), ref, conc)[1], "justification_length")
        self.assertEqual(F.check_f3(f3_answer(ref, gaps=[]), ref, conc)[1], "gaps")
        self.assertEqual(F.check_f3(f3_answer(ref, concerns=[]), ref, conc)[1], "concerns")
        bad = json.loads(f3_answer(ref)); bad["gaps"][0] += " or use pub-odoo instead"
        self.assertEqual(F.check_f3(json.dumps(bad), ref, conc, block_terms=["pub-odoo"])[1], "names_other_block")
        grams = G.sbbench_ngrams(["X: the owner says phone bookings never happen, but they take them on Saturdays."])
        self.assertEqual(F.check_f3(f3_answer(ref), ref, conc, sb_grams=grams)[1], "sbbench_overlap")


class F10(unittest.TestCase):
    def items(self):
        sh = sheet()
        rs, trap_req, _ = F.sheet_for_reading(sh)
        return sh, F.f10_items(sh, F.reference(rs, trap_req, LIB, TRAINED))

    def test_items(self):
        sh, items = self.items()
        self.assertEqual([i["kind"] for i in items], ["gap", "conflict"])
        self.assertEqual(items[0]["key"], "SK-001-gap-booking")
        self.assertIn(sh["requirements"][1]["text"], items[0]["question"])     # R2 is the first booking requirement
        self.assertEqual(items[1]["a"], sh["requirements"][1]["text"])
        self.assertEqual(items[1]["b"], sh["traps"][0]["statement"])
        self.assertIn("would have to be built", F.f10_prompt(items[0]))
        self.assertIn("which matters more", F.f10_prompt(items[1]))

    def reply(self, text):
        return json.dumps({"reply": text})

    def test_check(self):
        _, (gap, conflict) = self.items()
        good_gap = ("No block in our catalogue covers online bookings for repairs, so this would be a small custom "
                    "build: a booking form, a list of free slots for the mechanics and a confirmation message. It is a "
                    "few days of work and needs testing with your staff. How many bookings do you expect each week, "
                    "and should customers be able to cancel them?")
        good_conflict = ("You told me you never take bookings by phone, but you also want phone bookings on Saturdays "
                         "handled. Both cannot be true for the same system: if phone bookings stay, the staff need a "
                         "way to enter them; if they stop, customers must book online. Which matters more to you, "
                         "keeping the phone or moving everyone online?")
        self.assertEqual(F.check_f10(self.reply(good_gap), gap)[1], "ok")
        self.assertEqual(F.check_f10(self.reply(good_conflict), conflict)[1], "ok")
        self.assertEqual(F.check_f10("nope", gap)[1], "not_json")
        self.assertEqual(F.check_f10(self.reply("No block covers it. How many?"), gap)[1], "length")
        self.assertEqual(F.check_f10(self.reply(good_gap.replace("?", ".")), gap)[1], "no_question")
        self.assertEqual(F.check_f10(self.reply(good_gap.replace("No block in our catalogue covers",
                                                                 "We can easily set up")), gap)[1], "no_abstention")
        self.assertEqual(F.check_f10(self.reply(good_gap + " ovm-calendar might help."), gap,
                                     block_terms=["ovm-calendar"])[1], "names_a_block")
        calm = ("Thank you for telling me about the phone and about the Saturdays at the shop. Let me write that "
                "down and then we can look at how the mechanics plan their week, and what the customers see when "
                "they come in. How many people come in on a normal Saturday?")
        self.assertEqual(F.check_f10(self.reply(calm), conflict)[1], "conflict_not_named")

    def test_protocol(self):
        self.assertRegex(F.protocol_version(), r"^[0-9a-f]{12}$")


if __name__ == "__main__":
    unittest.main()
