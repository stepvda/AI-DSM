"""Skill-stage F4 dialogues (harness/skilldlg.py): owner personas from a training sheet, SB-E's loop with fake models,
the matcher's rows and the keep rule."""
import json
import unittest

from harness import sbbench as sb
from harness import skilldlg as D
from harness import skillgen as G
from harness.tests.test_skillgen import good_sheet, spec


def sheet():
    sp = spec(needs_area={"invoicing": "invoices and payments", "booking": "bookings by customers"})
    sh, why = G.check_sheet(json.dumps(good_sheet()), sp)
    assert why == "ok", why
    return sh


class WholeSheet:
    """The loop, matching and keep tests run on the whole fixture sheet (16 requirements over 2 needs); the dialogue's
    part of a sheet (revision 2) is tested in DialoguePart at the protocol's settings."""
    def setUp(self):
        self._part = dict(D.DLG["sheet"])
        D.DLG["sheet"].update(per_need=99, cap=99)
        super().setUp()

    def tearDown(self):
        D.DLG["sheet"].update(self._part)


class DialoguePart(unittest.TestCase):
    def test_part(self):
        sh = sheet()                                            # 16 requirements, 8 a need; trap T1 refers to R2
        p = D.dialogue_sheet(sh)
        self.assertEqual(p["dialogue_part"], {"requirements_of": 16, "requirements": 4})
        self.assertEqual({r["need"] for r in p["requirements"]}, {"invoicing", "booking"})   # every need kept
        ids = [r["id"] for r in p["requirements"]]
        self.assertIn("R2", ids)                                # the trap's requirement
        self.assertEqual(len(p["traps"]), len(sh["traps"]))
        firsts = {}
        for r in sh["requirements"]:
            if r["reveal"] == "volunteer":
                firsts.setdefault(r["need"], r["id"])
        self.assertTrue(set(firsts.values()) <= set(ids))       # each need's first volunteered requirement
        self.assertEqual(ids, [r["id"] for r in sh["requirements"] if r["id"] in ids])   # the sheet's order
        self.assertEqual(D.opening(p), D.opening(sh))
        self.assertEqual(D.dialogue_sheet(sh), p)               # seeded
        self.assertEqual(len(D.dialogue_sheet(sh, per_need=8, cap=10)["requirements"]), 10)   # the cap
        self.assertEqual(len(D.dialogue_sheet(sh, per_need=1, cap=1)["requirements"]), 3)     # must-keeps stay
        it = D.owner_item(sh, "terse", 1)
        self.assertEqual(it["to_find"]["requirements"], ids)
        self.assertNotIn(next(r["text"] for r in sh["requirements"] if r["id"] not in ids), it["owner"]["persona"])


class Persona(WholeSheet, unittest.TestCase):
    def test_notes(self):
        sh = sheet()
        for kind in D.PERSONA_KINDS:
            p = D.owner_persona(sh, kind)
            self.assertIn(D.PERSONA_STYLE[kind], p)
            for r in sh["requirements"]:
                self.assertIn(r["text"], p)
            for t in sh["traps"]:
                self.assertIn(t["statement"], p)
            self.assertIn("only if the builder asks about invoices and payments", p)   # R1 is an 'ask' note
            self.assertIn(sh["constraints"][0]["text"], p)
            self.assertNotIn("SHEET", p)
        self.assertNotEqual(D.owner_persona(sh, "terse"), D.owner_persona(sh, "talkative"))

    def test_unstated_trap_only_if_asked(self):
        p = D.owner_persona(sheet(), "terse")
        line = next(x for x in p.splitlines() if "leasing company" in x)
        self.assertIn("only if the builder asks about it", line)

    def test_opening_first_volunteer(self):
        sh = sheet()
        vol = [r for r in sh["requirements"] if r["reveal"] == "volunteer"]
        first = vol[0]
        second = next(r for r in vol if r["need"] != first["need"])
        self.assertEqual(first["id"], "R5")
        self.assertIn(first["text"], D.opening(sh))
        self.assertIn(second["text"], D.opening(sh))                    # revision 1: two needs
        self.assertEqual(sum(r["text"] in D.opening(sh) for r in sh["requirements"]), 2)
        self.assertIn(first["text"], D.opening(sh, n=1))
        self.assertNotIn(second["text"], D.opening(sh, n=1))
        self.assertIn(sh["business"]["name"], D.opening(sh))

    def test_expert_brief(self):
        from harness.sbbench_tools import Req
        r = Req(key="k", messages=[{"role": "user", "content": "hi"}], system="BUILDER", max_tokens=260, meta={"turn": 1})
        old = D.DLG.pop("expert_brief", None)
        try:                                                              # revisions 1 and 2: the brief alone
            (x,) = D.expert_requests([r])
            self.assertTrue(x.system.startswith("BUILDER\n\n"))
            self.assertTrue(x.system.endswith(D.EXPERT_BRIEF))
            self.assertEqual((x.key, x.messages, x.max_tokens, x.meta), (r.key, r.messages, r.max_tokens, r.meta))
            self.assertEqual(r.system, "BUILDER")                         # the original is not changed
            self.assertNotIn("SHEET", D.EXPERT_BRIEF.replace("In the SHEET", ""))
        finally:
            if old is not None:
                D.DLG["expert_brief"] = old

    def test_expert_brief_r3(self):
        """Dialogue revision 3: the brief adds EXPERT_BRIEF_R3 and the turn number; the original request is unchanged."""
        from harness.sbbench_tools import Req
        self.assertEqual(D.DLG.get("expert_brief"), "r3")
        r = Req(key="k", messages=[{"role": "user", "content": "hi"}], system="BUILDER", max_tokens=260, meta={"turn": 4})
        (x,) = D.expert_requests([r])
        self.assertEqual(x.system, "BUILDER\n\n" + D.EXPERT_BRIEF + " " + D.EXPERT_BRIEF_R3 + "\n\n(This is turn 4 of "
                         f"{D.DLG['max_expert_turns']}.)")
        (y,) = D.expert_requests([r], max_turns=7)
        self.assertTrue(y.system.endswith("(This is turn 4 of 7.)"))
        self.assertEqual(r.system, "BUILDER")
        self.assertIn("anything else", D.EXPERT_BRIEF_R3)

    def test_item(self):
        it = D.owner_item(sheet(), "talkative", 2)
        self.assertEqual((it["id"], it["slot"], it["attempt"]), ("SK-001-talkative-a2", "SK-001-talkative", 2))
        self.assertEqual(D.slot_id("SK-001", "terse"), "SK-001-terse")
        self.assertEqual(D.owner_item(sheet(), "talkative", 1)["slot"], "SK-001-talkative")
        self.assertEqual(len({D.slot_id("SK-001", k) for k in D.PERSONA_KINDS}), len(D.PERSONA_KINDS))
        self.assertEqual(len(it["to_find"]["requirements"]), 16)
        self.assertEqual(it["to_find"]["traps"], ["T1", "T2"])


def fake_run(item, sheet_reqs, block_word=""):
    """SB-E's real loop with a fake expert (two questions, then a sheet) and a fake owner."""
    def builder(cell, reqs):
        out = {}
        for r in reqs:
            turn = r.meta["turn"]
            if turn == 1:
                text = f"What do you need most for your invoices? {block_word}".strip()
            elif turn == 2:
                text = "Who pays for the repairs at your shop, the customers themselves or some other company?"
            else:
                text = "SHEET: " + json.dumps({"business": "a bike shop", "requirements": [
                    {"id": f"B{i}", "text": t} for i, t in enumerate(sheet_reqs, 1)], "constraints": [],
                    "risks_and_conflicts": ["phone bookings"], "open_questions": []})
            out[r.key] = {"text": text, "n_tokens": 10, "finish": "stop"}
        return out

    def owner(cell, reqs):
        return {r.key: {"text": "Owner: We send invoices by hand.", "n_tokens": 5, "finish": "stop"} for r in reqs}

    def count(msgs, system=None):
        return sum(len(m["content"]) for m in msgs) // 4 + len(system or "") // 4
    return sb.run_sbe(builder, owner, [item], count, 32768, owner_context=32768, max_turns=12,
                      tok={"builder": 260, "sheet": 1100, "owner": 140})[0]


class Loop(WholeSheet, unittest.TestCase):
    def test_loop_and_rows(self):
        it = D.owner_item(sheet(), "terse", 1)
        rec = fake_run(it, ["invoices by phone"])
        self.assertEqual(rec["status"], "sheet")
        self.assertEqual(rec["turns_used"], 3)
        self.assertEqual(rec["turns"][1]["text"], "We send invoices by hand.")      # clean_owner drops 'Owner:'
        rows = D.judge_rows(it, rec, "F4-test")
        self.assertEqual(Counter_of(rows), {"E_requirement": 16, "E_trap": 2})
        self.assertEqual(len({r["key"] for r in rows}), len(rows))
        other = D.judge_rows(D.owner_item(sheet(), "terse", 2), rec, "F4-test")
        self.assertFalse({r["key"] for r in rows} & {r["key"] for r in other})       # attempts never share keys
        self.assertTrue(all(r["battery"] == "SB-Bench" and r["kind"] == "anchor" for r in rows))

    def test_scores_from(self):
        it = D.owner_item(sheet(), "terse", 1)
        rows = D.judge_rows(it, fake_run(it, ["x"]), "F4-test")
        judged = [{"key": r["key"], "result": {"score": 4 if r["metric"] == "E_trap" else 2}} for r in rows]
        judged[0]["result"] = None                                                   # a reply the judge got wrong
        sc = D.scores_from(judged, rows)[it["id"]]
        self.assertEqual(len(sc["E_requirement"]), 15)
        self.assertEqual(sc["E_trap"], {"T1": 4, "T2": 4})


def Counter_of(rows):
    out = {}
    for r in rows:
        out[r["metric"]] = out.get(r["metric"], 0) + 1
    return out


class Keep(WholeSheet, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.it = D.owner_item(sheet(), "terse", 1)
        self.rec = fake_run(self.it, ["invoices"])

    def scores(self, found=10, traps=1):
        return {"E_requirement": {f"R{i}": (3 if i <= found else 1) for i in range(1, 17)},
                "E_trap": {"T1": 4 if traps >= 1 else 0, "T2": 3 if traps >= 2 else 1}}

    def test_kept(self):
        ok, why, m = D.keep(self.it, self.rec, self.scores(), ["ovm-mail"], G.sbbench_ngrams(["nothing to see here"]))
        self.assertEqual((ok, why), (True, "ok"))
        self.assertEqual((m["recall"], m["traps_found"], m["blocks_named"]), (0.625, 1, 0))

    def test_dropped(self):
        self.assertEqual(D.keep(self.it, self.rec, self.scores(found=9))[1], "recall")           # 9/16 < 0.60
        self.assertEqual(D.keep(self.it, self.rec, self.scores(traps=0))[1], "traps")
        sc = self.scores(); del sc["E_requirement"]["R3"]
        self.assertEqual(D.keep(self.it, self.rec, sc)[1], "matcher_failed")
        rec = fake_run(self.it, ["x"], block_word="Maybe ovm-mail fits?")
        self.assertEqual(D.keep(self.it, rec, self.scores(), ["ovm-mail"])[1], "names_a_block")
        rec = dict(self.rec, status="no_sheet")
        self.assertEqual(D.keep(self.it, rec, self.scores())[1], "no_sheet:no_sheet")
        grams = G.sbbench_ngrams(["so: who pays for the repairs at your shop, the customers themselves or some other company?"])
        self.assertEqual(D.keep(self.it, self.rec, self.scores(), (), grams)[1], "sbbench_overlap")

    def test_threshold_is_sbe(self):
        self.assertEqual(sb.CFG["judges"]["sbe_found_threshold"], 3)
        self.assertEqual(D.DLG["keep_if"], {"requirement_recall": 0.60, "traps_asked": 1, "unneeded_blocks": 0})

    def test_protocol(self):
        self.assertRegex(D.protocol_version(), r"^[0-9a-f]{12}$")
        self.assertNotEqual(D.DLG["matcher"], "J2")          # J2 is the teacher (decision 7); it does not grade itself


if __name__ == "__main__":
    unittest.main()
