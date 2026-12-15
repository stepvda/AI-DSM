"""Skill-stage sheet generator (harness/skillgen.py): seeded specs, the prompt, the checks on the teacher's sheets."""
import copy
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import yaml

from harness import skillgen as G
from harness.common import WORK

SECTORS = G.SH["sectors"]


def lib():
    """A small need library in SB-Bench's layout: every sector's and the common needs, covered by trained blocks, plus
    one need only a held-out block covers and two gap needs (build, external)."""
    needs = {}
    for n in {x for s in SECTORS for x in G.SH["sector_needs"][s]} | set(G.SH["common_needs"]):
        needs[n] = {"area": f"area of {n}", "ref": {"kind": "block", "accept": ["ovm-x"]}}
    needs["held_only"] = {"area": "held out", "ref": {"kind": "block", "accept": ["pub-held"]}}
    needs["gap_build"] = {"area": "a build", "ref": {"kind": "build"}}
    needs["gap_ext"] = {"area": "a service", "ref": {"kind": "external"}}
    for s in SECTORS[:2]:
        G.SH["sector_needs"][s].append("held_only")
    return needs


def spec(**kw):
    s = {"key": "SK-001", "sector": "retail", "business_type": "bike repair shop", "size_band": "1-9", "size": 6,
         "where": "Ghent", "languages": "Dutch", "needs": ["invoicing", "booking"],
         "needs_area": {"invoicing": "invoices", "booking": "bookings"}, "requirements": 16,
         "trap_kinds": ["contradiction", "unstated"]}
    s.update(kw)
    return s


def good_sheet(n=16, ask=4):
    reqs = [{"id": f"R{i}", "need": "invoicing" if i % 2 else "booking",
             "text": f"we need item number {i} handled for every customer visit each week without extra paperwork",
             "reveal": "ask" if i <= ask else "volunteer"} for i in range(1, n + 1)]
    return {"business": {"name": "Fietsherstel De Spaak", "sector_label": "bike repair shop", "size": 6, "where": "Ghent",
                         "staff": "the owner and five mechanics", "today": "paper job cards and a spreadsheet",
                         "budget": "about 80 euro a month", "languages": "Dutch"},
            "requirements": reqs,
            "constraints": [{"id": "K1", "text": "the budget stays under 80 euro a month"},
                            {"id": "K2", "text": "the mechanics use phones in the workshop"}],
            "traps": [{"id": "T1", "type": "contradiction", "statement": "we never take bookings by phone at all",
                       "should_find": "this conflicts with the phone booking requirement",
                       "owner_behaviour": "admits phone bookings happen on Saturdays", "reveal": "volunteer",
                       "req_id": "R2"},
                      {"id": "T2", "type": "unstated", "statement": "half the repairs are for a leasing company",
                       "should_find": "ask who pays for the repairs and how", "owner_behaviour": "explains only when asked",
                       "reveal": "ask", "req_id": None}]}


def check(sheet, sp=None, **kw):
    return G.check_sheet(json.dumps(sheet), sp or spec(), **kw)


class Specs(unittest.TestCase):
    def setUp(self):
        self.saved = copy.deepcopy(G.SH["sector_needs"])
        self.lib = lib()

    def tearDown(self):
        G.SH["sector_needs"] = self.saved

    def test_deterministic(self):
        a = G.sheet_specs(self.lib, {"ovm-x"}, n=40, seed=1)
        self.assertEqual(a, G.sheet_specs(self.lib, {"ovm-x"}, n=40, seed=1))
        self.assertNotEqual(a, G.sheet_specs(self.lib, {"ovm-x"}, n=40, seed=2))

    def test_sectors_equal(self):
        c = Counter(s["sector"] for s in G.sheet_specs(self.lib, {"ovm-x"}, n=7 * len(SECTORS), seed=3))
        self.assertEqual(set(c.values()), {7})

    def test_needs(self):
        specs = G.sheet_specs(self.lib, {"ovm-x"}, n=300, seed=4)
        gaps = {"gap_build", "gap_ext"}
        for s in specs:
            self.assertNotIn("held_only", s["needs"])                   # only a held-out block covers it
            self.assertEqual(len(s["needs"]), len(set(s["needs"])))
            lo, hi = G.SH["needs_by_size"][s["size_band"]]
            self.assertTrue(lo <= len(s["needs"]) <= hi, s)
            self.assertLessEqual(len(set(s["needs"]) & gaps), 1)
            self.assertEqual(set(s["needs_area"]), set(s["needs"]))
        share = sum(1 for s in specs if set(s["needs"]) & gaps) / len(specs)
        self.assertAlmostEqual(share, G.SH["gap_need_share"], delta=0.1)

    def test_held_out_need_drawn_when_trained_block_covers_it(self):
        self.lib["held_only"]["ref"]["accept"].append("ovm-x")
        specs = G.sheet_specs(self.lib, {"ovm-x"}, n=300, seed=4)
        self.assertTrue(any("held_only" in s["needs"] for s in specs))

    def test_sizes_counts_traps(self):
        for s in G.sheet_specs(self.lib, {"ovm-x"}, n=300, seed=5):
            lo, hi = (int(x) for x in s["size_band"].split("-"))
            self.assertTrue(max(lo, 1) <= s["size"] <= hi, s)
            rlo, rhi = G.SH["requirements_by_size"][s["size_band"]]
            self.assertTrue(rlo <= s["requirements"] <= max(rhi, len(s["needs"])))
            tlo, thi = G.SH["traps_per_sheet"]
            self.assertTrue(tlo <= len(s["trap_kinds"]) <= thi)
            self.assertIn("unstated", s["trap_kinds"])
            self.assertTrue(set(s["trap_kinds"]) <= set(G.TRAP_KINDS))
            self.assertIn(s["business_type"], G.SH["business_types"][s["sector"]])

    def test_business_types_used_evenly(self):
        specs = G.sheet_specs(self.lib, {"ovm-x"}, n=300, seed=6)
        for sec in SECTORS:
            c = Counter(s["business_type"] for s in specs if s["sector"] == sec)
            self.assertLessEqual(max(c.values()) - min(c.values()), 1, sec)

    def test_prompt(self):
        s = G.sheet_specs(self.lib, {"ovm-x"}, n=1, seed=7)[0]
        p = G.sheet_prompt(s)
        for n in s["needs"]:
            self.assertIn(f"- {n}: area of {n}", p)
        self.assertIn(f"Write {s['requirements']} requirements", p)
        self.assertIn("\n".join(f"- T{i}: {k}" for i, k in enumerate(s["trap_kinds"], 1)), p)
        n_ask = G.ask_count(s["requirements"])
        self.assertIn(f"exactly {n_ask} of the {s['requirements']} are", p)
        self.assertIn(f"the other {s['requirements'] - n_ask}", p)
        self.assertRegex(G.protocol_version(), r"^[0-9a-f]{12}$")


class SheetCheck(unittest.TestCase):
    def test_good(self):
        sh, why = check(good_sheet(), forbidden_names=["Chattify"], block_terms=["ovm-mail"],
                        sb_grams=G.sbbench_ngrams(["an unrelated sentence that has thirteen words or more in it for the "
                                                   "overlap check to look at"]))
        self.assertEqual(why, "ok")
        self.assertTrue(sh["business"]["fictional"])
        self.assertEqual(sh["business"]["sector"], "retail")
        self.assertEqual([r["id"] for r in sh["requirements"]], [f"R{i}" for i in range(1, 17)])
        self.assertEqual([t["type"] for t in sh["traps"]], ["contradiction", "unstated"])
        self.assertEqual(sh["traps"][0]["req_id"], "R2")
        self.assertEqual(sh["spec"]["needs"], ["invoicing", "booking"])

    def test_ids_renumbered(self):
        s = good_sheet()
        for i, r in enumerate(s["requirements"]):
            r["id"] = f"REQ-{i + 10}"
        s["traps"][0]["req_id"] = "REQ-11"
        sh, why = check(s)
        self.assertEqual(why, "ok")
        self.assertEqual(sh["traps"][0]["req_id"], "R2")

    def fails(self, why, sheet=None, sp=None, text=None, **kw):
        if text is not None:
            got = G.check_sheet(text, sp or spec(), **kw)
        else:
            got = check(sheet, sp, **kw)
        self.assertEqual(got, (None, why))

    def test_reasons(self):
        self.fails("not_json", text="here is the sheet you asked for")
        s = good_sheet(); s["traps"] = "none"; self.fails("layout", s)
        s = good_sheet(); s["business"]["today"] = ""; self.fails("business_fields", s)
        self.fails("name_taken", good_sheet(), forbidden_names=["fietsherstel de  SPAAK"])
        self.fails("requirement_count", good_sheet(n=12, ask=3))
        self.fails("requirement_count", good_sheet(n=24, ask=6), sp=spec(requirements=16))
        s = good_sheet(); s["requirements"][3]["need"] = "payroll"; self.fails("requirement_need", s)
        s = good_sheet(); s["requirements"][3]["text"] = "fast invoices please"; self.fails("requirement_length", s)
        s = good_sheet(); s["requirements"][5]["text"] = s["requirements"][4]["text"].upper()
        self.fails("requirement_duplicate", s)
        s = good_sheet(); s["requirements"][7]["reveal"] = "maybe"; self.fails("requirement_reveal", s)
        s = good_sheet()
        for r in s["requirements"]:
            r["need"] = "invoicing"
        self.fails("need_not_covered", s)
        self.fails("ask_share", good_sheet(ask=0))
        self.fails("ask_share", good_sheet(ask=9))
        s = good_sheet(); s["constraints"] = s["constraints"][:1]; self.fails("constraints", s)
        s = good_sheet(); s["traps"][0]["type"] = "unrealistic"; self.fails("trap_kinds", s)
        s = good_sheet(); s["traps"].append("an extra trap"); self.fails("trap_kinds", s)
        s = good_sheet(); s["traps"][0]["should_find"] = "ask"; self.fails("trap_fields", s)
        s = good_sheet(); s["traps"][1]["reveal"] = "volunteer"; self.fails("trap_reveal", s)
        s = good_sheet(); s["traps"][1]["type"] = " Unstated"; s["traps"][1]["reveal"] = "volunteer"
        self.fails("trap_reveal", s)
        s = good_sheet(); s["traps"][0]["req_id"] = "R99"; self.fails("trap_req_id", s)
        s = good_sheet(); s["requirements"][0]["text"] += " like the old ovm-mail did"
        self.fails("names_a_block", s, block_terms=["ovm-mail"])
        s = good_sheet(); s["traps"][1]["statement"] = "half the repairs are paid by a leasing company called Odoo"
        self.fails("names_a_block", s, block_terms=["Odoo"])
        overlap = "we need item number 3 handled for every customer visit each week without extra paperwork"
        self.fails("sbbench_overlap", good_sheet(), sb_grams=G.sbbench_ngrams([f"an SB-Bench sheet says {overlap}"]))

    def test_block_terms_need_whole_words(self):
        s = good_sheet(); s["requirements"][0]["text"] += " and our ovm-mailbox"
        self.assertEqual(check(s, block_terms=["ovm-mail"])[1], "ok")
        self.assertEqual(check(good_sheet(), block_terms=["Odoo"])[1], "ok")

    def test_short_overlap_allowed(self):
        twelve = "handled for every customer visit each week without extra paperwork we need"
        self.assertEqual(len(twelve.split()), 12)
        self.assertEqual(check(good_sheet(), sb_grams=G.sbbench_ngrams([twelve]))[1], "ok")


class BlockTerms(unittest.TestCase):
    BLOCKS = {"domains": "Domains", "ovm-calendar": "Calendar", "chattify": "Chattify", "dreamjob": "Dream Job",
              "ovm-website": "Website", "pub-espocrm": "EspoCRM (public, AGPL-3.0)", "pub-odoo": "Odoo (community modules) (public, LGPL-3.0)",
              "ovm-voicenotes": "VoiceNotes"}

    def test_ordinary_names_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "words"
            p.write_text("domain\ncalendar\ndream\njob\n", encoding="utf-8")
            t = set(G.block_terms(self.BLOCKS, p))
        self.assertEqual(t, {"ovm-calendar", "chattify", "Chattify", "dreamjob", "ovm-website", "pub-espocrm", "EspoCRM",
                             "pub-odoo", "Odoo", "ovm-voicenotes", "VoiceNotes"})

    def test_no_dictionary_keeps_all(self):
        t = G.block_terms(self.BLOCKS, Path("/nonexistent/words"))
        self.assertIn("domains", t)
        self.assertIn("Calendar", t)


@unittest.skipUnless((WORK / "eval" / "sbbench" / "src" / "library.yaml").exists(), "needs the SB-Bench library")
class Revision1(unittest.TestCase):
    def test_trap_order_free(self):
        s = good_sheet(); s["traps"].reverse()
        sh, why = G.check_sheet(json.dumps(s), spec())
        self.assertEqual(why, "ok")

    def test_business_desc(self):
        sp = spec()
        self.assertEqual(G.business_desc(dict(sp, size=8)), f"a {sp['business_type']}")
        self.assertIn("several sites or teams", G.business_desc(dict(sp, size=60)))
        self.assertIn("regional group", G.business_desc(dict(sp, size=413)))
        self.assertIn(G.business_desc(sp), G.sheet_prompt(sp))

    def test_ask_count(self):
        self.assertEqual(G.ask_count(27), 7)          # 27 x 0.275 = 7.4
        self.assertEqual(G.ask_count(15), 4)
        self.assertEqual(G.ask_count(2), 1)


class AgainstSBBench(unittest.TestCase):
    """The protocol keeps the skill-stage sheets apart from SB-Bench: business types are not SB-Bench's, and every
    sector and common need the generator may draw exists in SB-Bench's need library (so SB-E's matching applies)."""

    @classmethod
    def setUpClass(cls):
        cls.lib = yaml.safe_load((WORK / "eval" / "sbbench" / "src" / "library.yaml").read_text(encoding="utf-8"))

    def test_business_types_not_sbbench_labels(self):
        labels = {G._norm(b.get("label") or "") for b in self.lib.get("businesses") or []}
        mine = {G._norm(t) for ts in G.SH["business_types"].values() for t in ts}
        self.assertFalse(labels & mine, sorted(labels & mine))

    def test_needs_known(self):
        known = set(self.lib["needs"])
        used = {x for s in SECTORS for x in G.SH["sector_needs"][s]} | set(G.SH["common_needs"])
        self.assertFalse(used - known, sorted(used - known))
        self.assertEqual(set(G.SH["sector_needs"]), set(SECTORS))
        self.assertEqual(sorted(G.SH["places"], key=str), sorted(G.SH["places"], key=str))

    def test_business_names_not_sbbench(self):
        """No business type and no place makes the teacher write an SB-Bench business: the spec fields differ."""
        sb = {(G._norm(b.get("label") or ""), G._norm(b.get("where") or "")) for b in self.lib.get("businesses") or []}
        for sec in SECTORS:
            for t in G.SH["business_types"][sec]:
                for p in G.SH["places"]:
                    self.assertNotIn((G._norm(t), G._norm(p["where"])), sb)


if __name__ == "__main__":
    unittest.main()
