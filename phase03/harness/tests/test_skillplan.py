"""Skill-stage F5 integration plans (harness/skillplan.py): the registry facts in the prompt, the strict SB-C check."""
import json
import sqlite3
import unittest

from harness import sbbench as sb
from harness import skillgen as G
from harness import skillplan as PL
from harness.tests.test_skillfmt import f3_item


def registry():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        create table blocks(id text, name text, one_line text, repo text, split text, shared int, card_json text);
        create table files(key text, repo text, path text, block text, kind text);
        create table interfaces(block text, method text, path text, file text, repo text, prefix_resolved int);
        create table entities(name text, block text, file text, repo text, op text, columns_json text);
        create table entity_uses(entity text, block text);
        create table events(name text, kind text, role text, block text, file text, repo text, n int);
    """)
    con.executemany("insert into blocks(id, name, shared) values (?, ?, ?)",
                    [("ovm-financial", "Financial", 0), ("ovm-calendar", "Calendar", 0), ("ovm-platform", "Platform", 1)])
    con.executemany("insert into files(key, block, kind) values (?, ?, ?)",
                    [("f1", "ovm-financial", "code"), ("f2", "ovm-financial", "test"), ("f3", "ovm-calendar", "code"),
                     ("f4", "ovm-platform", "code")])
    con.executemany("insert into interfaces(block, method, path, file) values (?, ?, ?, ?)",
                    [("ovm-financial", "get", "/api/reports/tax", "f1"), ("ovm-financial", "GET", "/api/invoices", "f1"),
                     ("ovm-financial", "POST", "/api/invoices", "f1"), ("ovm-financial", "GET", "/api/zz-test", "f2"),
                     ("ovm-calendar", "GET", "/api/events", "f3"), ("ovm-platform", "GET", "/api/users", "f4")])
    con.executemany("insert into entities(name, block, op, columns_json) values (?, ?, ?, ?)",
                    [("invoices", "ovm-financial", "create", json.dumps(["id uuid", "customer_id uuid", "total numeric"])),
                     ("audit_log", "ovm-financial", "alter", json.dumps(["note text"])),
                     ("IF", "ovm-financial", "create", "[]")])
    con.executemany("insert into events(name, kind, role, block) values (?, ?, ?, ?)",
                    [("invoice.paid", "event", "produces", "ovm-financial")])
    return con


CON = registry()
FACTS = sb.RegistryFacts(con=CON)


def item(shared=()):
    rs, ref, conc = f3_item()
    text = {r["id"]: r["text"] for r in rs["requirements"]}
    ctx = {b: PL.block_context(CON, b, " ".join(text[r] for r in reqs)) for b, reqs in PL.selection(ref).items()}
    return {"key": "SK-001", "read_sheet": rs, "ref": ref, "concerns": conc, "context": ctx, "shared": list(shared)}


def plan(it, **kw):
    reqs = PL.selection(it["ref"])["ovm-financial"]
    p = {"plan_version": "sbc-1",
         "blocks": [{"block": "ovm-financial", "role": "keeps the invoices and payments of the shop"}],
         "shared_entities": [{"entity": "invoice", "owner_block": "ovm-financial", "table": "invoices", "used_by": []}],
         "flows": [{"id": "F1", "requirements": list(reqs), "trigger": {"block": "ovm-financial", "kind": "ui", "name": "invoice form"},
                    "action": {"block": "ovm-financial", "kind": "route", "name": "POST /api/invoices"}, "data": ["total"]}],
         "interfaces_used": [{"block": "ovm-financial", "method": "GET", "path": "/api/invoices"}],
         "events_used": [{"block": "ovm-financial", "name": "invoice.paid", "role": "produces"}],
         "permissions": [{"role": "owner", "blocks": ["ovm-financial"], "access": "creates and sends invoices"}],
         "new_components": [{"block": "new", "kind": "ui", "name": "booking form", "purpose": "customers book repairs online"}],
         "migration_steps": [{"step": 1, "action": "move the open invoices from the spreadsheet", "reversible": True}],
         "open_questions": ["do you really never take bookings by phone on Saturdays?"]}
    p.update(kw)
    return p


def check(p, it=None, **kw):
    it = it or item()
    return PL.check_f5(json.dumps(p) if not isinstance(p, str) else p, it, FACTS, **kw)


class Context(unittest.TestCase):
    def test_facts_ranked_and_filtered(self):
        c = PL.block_context(CON, "ovm-financial", "we send invoices to customers and keep the totals")
        self.assertEqual(c["routes"][:2], ["GET /api/invoices", "POST /api/invoices"])   # related first
        self.assertEqual(c["routes"][2], "GET /api/reports/tax")                         # then the rest
        self.assertNotIn("GET /api/zz-test", c["routes"])                                # test files left out
        self.assertEqual([t["table"] for t in c["tables"]], ["invoices", "audit_log"])   # parser noise 'IF' left out
        self.assertEqual(c["tables"][0]["columns"], ["id", "customer_id", "total"])
        self.assertEqual(c["events"], [{"name": "invoice.paid", "kind": "event", "role": "produces"}])
        small = PL.block_context(CON, "ovm-financial", "", k={"routes": 1, "tables": 2, "columns": 2, "events": 0})
        self.assertEqual((len(small["routes"]), small["events"]), (1, []))
        self.assertEqual(small["tables"], [{"table": "audit_log", "columns": ["note"]},            # no shared word:
                                           {"table": "invoices", "columns": ["id", "customer_id"]}])  # alphabetical

    def test_selection(self):
        _, ref, _ = f3_item()
        sel = PL.selection(ref)
        self.assertEqual(list(sel), ["ovm-financial"])                                  # build needs are not blocks
        self.assertEqual(sel["ovm-financial"], ref[0]["requirements"])

    def test_prompt(self):
        it = item(shared=["ovm-platform"])
        p = PL.f5_prompt(it, {"ovm-financial": "Financial"})
        self.assertIn("- ovm-financial (Financial): requirements " + ", ".join(it["ref"][0]["requirements"]), p)
        self.assertIn("routes: GET /api/invoices; POST /api/invoices", p)
        self.assertIn("invoices(id, customer_id, total)", p)
        self.assertIn("invoice.paid (event, produces)", p)
        self.assertIn("-> build", p)
        self.assertIn(it["concerns"][0]["should_find"], p)
        self.assertIn("shared platform blocks: ovm-platform", p)
        self.assertIn('"plan_version": "sbc-1"', p)
        self.assertNotIn("pub-odoo", p)
        self.assertNotIn("zz-test", p)


class Check(unittest.TestCase):
    def test_good(self):
        p, why = check(plan(item()))
        self.assertEqual(why, "ok")
        m = PL.plan_measures(p, item(), FACTS)
        self.assertEqual((m["structure"], m["coverage"], m["flows"], m["new_components"]), (1.0, 1.0, 1, 1))
        self.assertEqual(check(plan(item(), plan_version="x"))[0]["plan_version"], "sbc-1")

    def test_shared_block_allowed(self):
        it = item(shared=["ovm-platform"])
        p = plan(it)
        p["blocks"].append({"block": "ovm-platform", "role": "users and sign-in"})
        p["interfaces_used"].append({"block": "ovm-platform", "method": "GET", "path": "/api/users"})
        self.assertEqual(check(p, it)[1], "ok")
        self.assertEqual(check(p)[1], "outside_selection")                              # not shared in this item

    def test_reasons(self):
        it = item()
        self.assertEqual(check("no json", it), (None, "not_json"))
        p = plan(it); del p["events_used"]
        self.assertEqual(check(p, it)[1], "layout")
        p = plan(it); p["interfaces_used"].append({"block": "ovm-nowhere", "method": "GET", "path": "/x"})
        self.assertEqual(check(p, it)[1], "unknown_block")
        p = plan(it); p["interfaces_used"].append({"block": "ovm-calendar", "method": "GET", "path": "/api/events"})
        self.assertEqual(check(p, it)[1], "outside_selection")
        p = plan(it, blocks=[])
        self.assertEqual(check(p, it)[1], "selection_missing")
        p = plan(it); p["interfaces_used"][0]["path"] = "/api/invoices/void"
        self.assertEqual(check(p, it)[1], "invented")
        p = plan(it); p["interfaces_used"][0]["path"] = "/api/invoices/void"
        p["new_components"].append({"block": "ovm-financial", "kind": "route", "name": "/api/invoices/void",
                                    "purpose": "void an invoice that was sent by mistake"})
        self.assertEqual(check(p, it)[1], "ok")                                         # declared new: not invented
        p = plan(it, interfaces_used=[], shared_entities=[], events_used=[])
        p["flows"][0]["action"] = {"block": "ovm-financial", "kind": "new", "name": "something"}
        self.assertEqual(check(p, it)[1], "grounding")
        p = plan(it); p["flows"][0]["requirements"].append("R99")
        self.assertEqual(check(p, it)[1], "requirement_id")
        p = plan(it); p["flows"][0]["requirements"] = p["flows"][0]["requirements"][:1]
        self.assertEqual(check(p, it)[1], "coverage")
        self.assertEqual(check(plan(it, new_components=[]), it)[1], "new_components")
        self.assertEqual(check(plan(it, permissions=[]), it)[1], "incomplete")
        self.assertEqual(check(plan(it, migration_steps=[]), it)[1], "incomplete")
        self.assertEqual(check(plan(it, open_questions=[]), it)[1], "open_questions")
        self.assertEqual(check(plan(it, open_questions=["why?"]), it)[1], "open_questions")
        p = plan(it); p["blocks"][0]["role"] += ", as pub-odoo would"
        self.assertEqual(check(p, it, block_terms=["pub-odoo", "ovm-financial"])[1], "names_other_block")
        p = plan(it); p["blocks"][0]["role"] += " (ovm-financial)"
        self.assertEqual(check(p, it, block_terms=["pub-odoo", "ovm-financial"])[1], "ok")   # selected: allowed
        p = plan(it); p["migration_steps"][0]["action"] = ("move the open invoices from the old spreadsheet into the "
                                                           "new tables before the first month ends")
        grams = G.sbbench_ngrams(["Item: move the open invoices from the old spreadsheet into the new tables before "
                                  "the first month ends."])
        self.assertEqual(check(p, it)[1], "ok")
        self.assertEqual(check(p, it, sb_grams=grams)[1], "sbbench_overlap")

    def test_new_conventions(self):
        """F5 revision 1 (runbook 12-15 20:26): the conventions the prompt states are the ones check_plan accepts."""
        it = item()
        p = PL.f5_prompt(it, {"ovm-financial": "Financial"})
        self.assertIn('has kind "new"', p)
        self.assertIn('has block "new" everywhere', p)
        self.assertIn('with kind "table" and the column\'s name as its name', p)
        # a link column to be added: invented, unless new_components lists the column under its name
        p = plan(it)
        p["shared_entities"][0]["used_by"] = [{"block": "ovm-financial", "table": "invoices", "field": "booking_id"}]
        self.assertEqual(check(p, it)[1], "invented")
        p["new_components"].append({"block": "ovm-financial", "kind": "table", "name": "booking_id",
                                    "purpose": "column added to invoices to link an invoice to its booking"})
        self.assertEqual(check(p, it)[1], "ok")
        # a flow end outside the facts: invented as a route, accepted as kind new
        p = plan(it)
        p["flows"].append({"id": "F2", "requirements": p["flows"][0]["requirements"][:1],
                           "trigger": {"block": "ovm-financial", "kind": "route", "name": "POST /api/invoices/remind"},
                           "action": {"block": "new", "kind": "new", "name": "payment reminder mail"}, "data": []})
        self.assertEqual(check(p, it)[1], "invented")
        p["flows"][1]["trigger"]["kind"] = "new"
        self.assertEqual(check(p, it)[1], "ok")
        # an outside part with a made-up block id is an unknown block, even as kind new; block "new" is not
        p["flows"][1]["action"]["block"] = "till"
        self.assertEqual(check(p, it)[1], "unknown_block")

    def test_feedback_and_repair(self):
        """F5 revision 2: a failed attempt's feedback names what the check found; the repair prompt carries it."""
        it = item()
        p = plan(it); p["interfaces_used"][0]["method"] = "DELETE"            # a real path with another method
        fb = PL.feedback(json.dumps(p), it, FACTS)
        self.assertIn("route DELETE /api/invoices (block ovm-financial)", fb)
        self.assertIn("new_components", fb)
        p = plan(it); p["flows"][0]["action"]["block"] = "till"; p["flows"][0]["action"]["kind"] = "new"
        self.assertIn("not in the catalogue: till", PL.feedback(json.dumps(p), it, FACTS))
        p = plan(it); p["flows"][0]["requirements"] = p["flows"][0]["requirements"][:1]
        rest = sorted(set(PL.selection(it["ref"])["ovm-financial"]) - set(p["flows"][0]["requirements"]))
        self.assertIn(", ".join(rest), PL.feedback(json.dumps(p), it, FACTS))
        self.assertEqual(PL.feedback("no json", it, FACTS), "the reply was not one JSON object.")
        self.assertEqual(PL.feedback(json.dumps(plan(it, permissions=[])), it, FACTS),
                         "permissions and migration_steps must not be empty.")
        r = PL.repair_prompt("PROMPT", " {\"a\": 1} ", "FEEDBACK")
        self.assertTrue(r.startswith("PROMPT\n\nYour previous plan for this sheet:\n{\"a\": 1}\n\nIt does not pass"))
        self.assertIn("FEEDBACK", r)
        self.assertTrue(PL.PL["repair"])

    def test_revision3_size_and_existing(self):
        """F5 revision 3: a one-page plan for the SB-C-sized part; nothing the registry has listed as new."""
        it = item()
        pr = PL.f5_prompt(it, {"ovm-financial": "Financial"})
        self.assertIn(f"under {PL.PL['keep_if']['plan_chars']:,} characters", pr)
        self.assertIn("never listed as new", pr)
        # too long: the compact JSON over plan_chars
        p = plan(it, open_questions=["do you really never take bookings by phone on Saturdays? " * 120])
        self.assertGreater(PL.plan_chars(p), PL.PL["keep_if"]["plan_chars"])
        self.assertEqual(check(p, it)[1], "too_long")
        self.assertIn("characters as compact JSON", PL.feedback(json.dumps(p), it, FACTS))
        self.assertEqual(PL.plan_measures(plan(it), it, FACTS)["chars"], PL.plan_chars(plan(it)))
        # declared existing: a table, a route, an event of a selected block, or a route of the block a component names
        for nc in ({"block": "new", "kind": "table", "name": "invoices"},
                   {"block": "ovm-financial", "kind": "route", "name": "post /api/invoices"},
                   {"block": "new", "kind": "event", "name": "invoice.paid"},
                   {"block": "ovm-calendar", "kind": "route", "name": "GET /api/events"}):
            p = plan(it)
            p["new_components"].append(dict(nc, purpose="made new although it exists"))
            self.assertEqual(check(p, it)[1], "declared_existing", nc)
            fb = PL.feedback(json.dumps(p), it, FACTS)
            self.assertIn("registry already has", fb)
            self.assertIn(nc["name"], fb)
        p = plan(it)
        p["new_components"].append({"block": "ovm-financial", "kind": "table", "name": "invoice_reminders",
                                    "purpose": "the reminders sent for an invoice"})
        self.assertEqual(check(p, it)[1], "ok")

    def test_revision4_sizes(self):
        """F5 revision 4: the prompt states SB-C's sizes; the too_long feedback counts what the plan has."""
        it = item()
        z = PL.PL["size"]
        pr = PL.f5_prompt(it, {"ovm-financial": "Financial"})
        self.assertIn(f"at most {z['flows']} flows", pr)
        self.assertIn(f"at most {z['interfaces']} routes in interfaces_used", pr)
        p = plan(it, open_questions=["do you really never take bookings by phone on Saturdays? " * 120])
        fb = PL.feedback(json.dumps(p), it, FACTS)
        self.assertIn("It has 1 flows, 1 routes in interfaces_used, 1 permissions and 1 migration steps", fb)
        self.assertIn(f"write at most {z['flows']} flows", fb)
        self.assertIn("Do not repeat the previous plan.", fb)

    def test_revision5_next_prompt_and_routes(self):
        """F5 revision 5: a repair that repeats an earlier attempt is followed by a fresh F5 prompt; the route limit
        never stands against grounding every selected block."""
        fb = lambda t: "FB"                                                  # noqa: E731
        a1 = {"text": " PLAN A ", "ok": False}
        self.assertEqual(PL.next_prompt("BASE", [], fb), "BASE")
        self.assertEqual(PL.next_prompt("BASE", [dict(a1, ok=True)], fb), "BASE")
        r = PL.next_prompt("BASE", [a1], fb)                                 # repair of attempt 1
        self.assertTrue(r.startswith("BASE\n\nYour previous plan for this sheet:\nPLAN A\n"))
        self.assertIn("FB", r)
        self.assertEqual(PL.next_prompt("BASE", [a1, {"text": "PLAN A", "ok": False}], fb), "BASE")    # a copy
        self.assertIn("PLAN B", PL.next_prompt("BASE", [a1, {"text": "PLAN B", "ok": False}], fb))
        old = PL.PL["repair"]
        PL.PL["repair"] = False
        try:
            self.assertEqual(PL.next_prompt("BASE", [a1], fb), "BASE")
        finally:
            PL.PL["repair"] = old
        it = item()
        self.assertEqual(PL.route_limit(it), PL.PL["size"]["interfaces"])      # one selected block
        many = dict(it, ref=[{"choice": f"ovm-b{i}", "requirements": ["R1"]} for i in range(9)])
        self.assertEqual(PL.route_limit(many), 9)
        self.assertIn("at least one of its facts", PL.f5_prompt(it, {"ovm-financial": "Financial"}))

    def test_plan_sheet(self):
        """Revision 3: with plans.sheet the plan is written for the dialogue part; without it, the whole sheet."""
        from harness.tests.test_skilldlg import sheet as dlg_sheet
        s = dlg_sheet()
        part = PL.plan_sheet(s)
        self.assertLessEqual(len(part["requirements"]), PL.PL["sheet"]["cap"])
        self.assertEqual({r["need"] for r in part["requirements"]}, {r["need"] for r in s["requirements"]})
        old = PL.PL.pop("sheet")
        try:
            self.assertIs(PL.plan_sheet(s), s)
        finally:
            PL.PL["sheet"] = old

    def test_protocol_version(self):
        v = PL.protocol_version()
        self.assertRegex(v, r"^[0-9a-f]{12}$")
        self.assertEqual(v, PL.protocol_version())


if __name__ == "__main__":
    unittest.main()
