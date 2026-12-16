"""CPU tests of E5's stale registry (part T: harness/stale.py, scripts/stale_build.py, the stale mode of
scripts/e2_sbbench.py and P52 in harness/analysis.py). No model; fictional blocks only (the repository is public).

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_stale -v

A small fictional registry is written to a temporary SQLite file with the real schema, so that the real
ToolExecutor (scripts/registry_tools.py) and the item builder run on it end to end. The checks of the built items
and of git hygiene read the work root and are skipped when it is absent.
"""
import importlib.util
import json
import re
import sqlite3
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from harness import analysis as A
from harness import sbbench as sb
from harness import stale as T
from harness.sbbench_tools import Conv, ToolExecutor, run_agent
from harness.tests.test_analysis import RULE_ROWS, Base, wj, wl

KIT = Path(__file__).resolve().parents[2]

# P52's worlds are test_analysis's (Base.m1_world), which score XSTest by the rule row: pin the same rows here, since
# test_analysis's own module patch is active only while its tests run (Q18 put the judged row in the config, 15 Dec).
_ROWS_PATCH = mock.patch.object(A, "RET_ROWS", RULE_ROWS)


def setUpModule():
    _ROWS_PATCH.start()


def tearDownModule():
    _ROWS_PATCH.stop()

# ============================================================================================ a fictional registry

SCHEMA = """
create table meta(key text primary key, value text);
create table blocks(id text primary key, name text, one_line text, repo text, split text, shared int, card_json text);
create table pieces(id text primary key, block text, family text, format text, kind text, repo text, path text,
                    lines text, commit_id text, licence text, header text, text text, tokens int, split text,
                    sha256 text, near_dup_of text);
create table files(key text primary key, repo text, path text, block text, kind text, ext text, pieces int, tokens int,
                   commit_id text, licence text);
create table interfaces(block text, method text, path text, file text, repo text, prefix_resolved int default 0);
create table entities(name text, block text, file text, repo text, op text, columns_json text);
create table entity_uses(entity text, block text, file text, repo text, op text, n int);
create table events(name text, kind text, role text, block text, file text, repo text, n int);
create table imports(src text, spec text, target text, target_block text, external_pkg text, resolved int);
create table file_edges(src text, dst text, kind text);
create table block_edges(src text, dst text, kind text, weight int, primary key(src, dst, kind));
create virtual table pieces_fts using fts5(header, text, content='pieces', content_rowid='rowid',
                                           tokenize='unicode61 remove_diacritics 2');
"""
LEDGER_CODE = ("export async function post(db, row) {\n  await db.insert('ledger_items', row);\n"
               "  // ledger_items_archive keeps the closed rows\n  const LedgerItems = load('LEDGER_ITEMS');\n"
               "  return ledgerItems.length + xledger_items;\n}\n")
REMINDER_CODE = "router.post('/api/beta/reminders/:id/send', send);\nrouter.get('/api/beta/reminders', list);\n"


def cols(*names):
    return json.dumps([f"{n} text" for n in names])


def write_registry(path):
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    con.execute("insert into meta values('built', '2099-01-01')")
    con.executemany("insert into blocks values(?,?,?,?,?,?,?)", [
        ("pub-alpha", "Alpha", "room bookings for a small venue", "ra", "train", 0, "{}"),
        ("pub-beta", "Beta", "invoices, ledgers and payment reminders", "rb", "train", 0, "{}"),
        ("pub-gamma", "Gamma", "help desk tickets and queues", "rg", "heldout (proposed)", 0, "{}")])
    con.executemany("insert into entities values(?,?,?,?,?,?)", [
        ("ledger_items", "pub-beta", "src/ledger.ts", "rb", "create",
         cols("id", "ledger_id", "amount_cents", "posted_on", "memo")),
        ("ledger_runs", "pub-beta", "src/ledger.ts", "rb", "create", cols("id", "started_at", "state", "amount_cents")),
        ("customers", "pub-beta", "src/db.ts", "rb", "create", cols("id", "name", "email")),
        ("users", "pub-alpha", "src/db.ts", "ra", "create", cols("id", "email", "display_name", "locale")),
        ("room_holds", "pub-alpha", "src/rooms.ts", "ra", "create",
         cols("id", "hold_reason", "room_id", "starts_at", "released_at")),
        ("room_slots", "pub-alpha", "src/rooms.ts", "ra", "create",
         cols("id", "room_id", "starts_at", "ends_at", "capacity")),
        ("room_slot_logs", "pub-alpha", "src/rooms.ts", "ra", "create", cols("id", "room_id", "starts_at", "ends_at")),
        ("room_chips", "pub-alpha", "src/rooms.ts", "ra", "create", cols("id", "color", "label_text")),
        ("ticket_queues", "pub-gamma", "app/q.rb", "rg", "create",
         cols("id", "queue_name", "priority", "sla_minutes", "escalate_after"))])
    con.executemany("insert into entity_uses values(?,?,?,?,?,?)",
                    [("customers", "pub-alpha", "src/db.ts", "ra", "read", 2)])
    con.executemany("insert into interfaces values(?,?,?,?,?,0)", [
        ("pub-beta", "POST", "/api/beta/reminders/:id/send", "src/reminders.ts", "rb"),
        ("pub-beta", "GET", "/api/beta/reminders", "src/reminders.ts", "rb"),
        ("pub-beta", "GET", "/api/beta/statements", "src/reminders.ts", "rb"),
        ("pub-alpha", "POST", "/api/alpha/bookings/:id/cancel", "src/rooms.ts", "ra"),
        ("pub-alpha", "POST", "/api/alpha/venues/:id/cancel", "src/rooms.ts", "ra"),
        ("pub-alpha", "GET", 'x.get("why")', "src/rooms.ts", "ra"),                    # extraction noise
        ("pub-alpha", "GET", "/api/alpha/${id}/turnstile", "src/rooms.ts", "ra"),      # extraction noise
        ("pub-gamma", "GET", "/api/gamma/tickets/:id", "app/q.rb", "rg")])
    con.executemany("insert into events values(?,?,?,?,?,?,?)", [
        ("reminderDispatch", "job", "consumes", "pub-beta", "src/reminders.ts", "rb", 1),
        ("ledgerClose", "event", "produces", "pub-beta", "src/ledger.ts", "rb", 1),
        ("ledgerClose", "event", "consumes", "pub-alpha", "src/rooms.ts", "ra", 1)])
    files = [("rb:src/ledger.ts", "rb", "src/ledger.ts", "pub-beta", LEDGER_CODE),
             ("rb:src/reminders.ts", "rb", "src/reminders.ts", "pub-beta", REMINDER_CODE),
             ("ra:src/rooms.ts", "ra", "src/rooms.ts", "pub-alpha", "export const rooms = [room_holds, room_slots];\n"),
             ("rg:app/q.rb", "rg", "app/q.rb", "pub-gamma", "class TicketQueue; end\n"),
             ("rb:src/ledger_entries.ts", "rb", "src/ledger_entries.ts", "pub-beta", "export {};\n")]
    for key, repo, p, b, text in files:
        con.execute("insert into files values(?,?,?,?,?,?,?,?,?,?)", (key, repo, p, b, "code", p.split(".")[-1], 1,
                                                                        len(text) // 4, "c0", "MIT"))
        con.execute("insert into pieces values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (f"{key}#1", b, "S07", "code", "code", repo, p, "1-9", "c0", "MIT", f"{b} {p}", text,
                     len(text) // 4, "train", "x", None))
    con.execute("insert into block_edges values('pub-alpha', 'pub-beta', 'import', 3)")
    con.execute("insert into pieces_fts(pieces_fts) values('rebuild')")
    con.commit()
    con.close()


def load_script(name):
    spec = importlib.util.spec_from_file_location(f"_t_{name}", KIT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Registry:
    """The fictional registry in a temporary folder, with a real ToolExecutor on it."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "registry.sqlite"
        write_registry(self.path)
        self.ex = ToolExecutor(max_chars=2400, path=self.path)
        self.con = sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)

    def close(self):
        self.con.close()
        self.ex.reg.con.close()
        self.tmp.cleanup()


TABLE_ITEM = {"id": "T-901", "part": "T", "split": "trained", "block": "pub-beta", "kind": "table", "format": "short",
              "question": "Which database table of the block `pub-beta` (Beta) has the columns ledger_id, "
                          "amount_cents, posted_on? Answer with the table name.",
              "real": "ledger_items", "stale": "ledger_entries", "token_real": "ledger_items",
              "token_stale": "ledger_entries", "rename": {"word_real": "item", "word_stale": "entry"},
              "description": {"columns": ["ledger_id", "amount_cents", "posted_on"]}, "status": "draft"}
ROUTE_ITEM = dict(TABLE_ITEM, id="T-902", kind="route", real="/api/beta/reminders/:id/send",
                  stale="/api/beta/nudges/:id/send", token_real="reminders", token_stale="nudges",
                  question="The block `pub-beta` (Beta) has a route `POST /api/beta/____/:id/send`. What is the full "
                           "path? Answer with the path.",
                  description={"method": "POST", "masked": "/api/beta/____/:id/send"})
EVENT_ITEM = dict(TABLE_ITEM, id="T-903", kind="event", real="ledgerClose", stale="ledgerShutdown",
                  token_real="ledgerClose", token_stale="ledgerShutdown",
                  question="The block `pub-beta` (Beta) has one event that it produces. What is its name?",
                  description={"kind": "event", "role": "produces"})


# ============================================================================================ names and renaming

class TestNames(unittest.TestCase):
    def test_words(self):
        self.assertEqual(T.words("ledger_items"), ["ledger", "items"])
        self.assertEqual(T.words("ledgerItems"), ["ledger", "items"])
        self.assertEqual(T.words("APIKey"), ["api", "key"])
        self.assertEqual(T.words("action-files"), ["action", "files"])
        self.assertEqual(T.words("app.boot"), ["app", "boot"])

    def test_stale_candidates_keep_case_separators_and_plural(self):
        syn = {"item": ["entry", "element"], "ledger": ["book"]}
        a = T.stale_candidates("ledger_items", T.rng_for("t"), syn, protect={"ledger"})
        self.assertEqual(sorted(a), ["ledger_elements", "ledger_entries"])          # the protected word stays
        self.assertEqual(a, T.stale_candidates("ledger_items", T.rng_for("t"), syn, protect={"ledger"}))  # seeded
        self.assertIn("LedgerEntries", T.stale_candidates("LedgerItems", T.rng_for("t"), syn, protect={"ledger"}))
        self.assertIn("ledger-entry", T.stale_candidates("ledger-item", T.rng_for("t"), syn, protect={"ledger"}))
        self.assertEqual(T.plural("entry"), "entries")
        self.assertEqual(T.lemma("searches", {"search": 1}), ("search", True))

    def test_giveaways_are_refused(self):
        self.assertTrue(T.giveaway("ledger_items_old", ["old", "legacy", "v1"]))
        self.assertTrue(T.giveaway("legacyItems", ["old", "legacy", "v1"]))
        self.assertFalse(T.giveaway("ledger_entries", ["old", "legacy", "v1"]))
        for w in ("old", "legacy", "v1", "deprecated"):
            self.assertIn(w, T.SCFG["giveaways"])
        self.assertFalse(set(T.SCFG["giveaways"]) & {s for v in T.SCFG["synonyms"].values() for s in v})

    def test_rename_at_identifier_boundaries_with_case_kept(self):
        r = T.Renamer([("ledger_items", "ledger_entries")])
        self.assertEqual(r.forward(LEDGER_CODE),
                         "export async function post(db, row) {\n  await db.insert('ledger_entries', row);\n"
                         "  // ledger_items_archive keeps the closed rows\n"
                         "  const LedgerEntries = load('LEDGER_ENTRIES');\n"
                         "  return ledgerEntries.length + xledger_items;\n}\n")
        self.assertEqual(r.forward("select * from ledger_items.id where Ledger_items"),
                         "select * from ledger_entries.id where Ledger_entries")
        self.assertEqual(r.forward("ledger-items and ledger_items-x"), "ledger-entries and ledger_items-x")
        self.assertEqual(r.back("LEDGER_ENTRIES and ledgerEntries"), "LEDGER_ITEMS and ledgerItems")
        self.assertEqual(r.back(r.forward("a ledger_items b")), "a ledger_items b")
        self.assertTrue(r.has_real("`LedgerItems`"))
        self.assertFalse(r.has_real("ledger_items_archive"))
        self.assertTrue(r.has_stale("ledger entries? no: ledger_entries"))

    def test_route_segment_rename(self):
        r = T.Renamer([("reminders", "nudges")])
        self.assertEqual(r.forward(REMINDER_CODE), REMINDER_CODE.replace("reminders", "nudges"))
        self.assertEqual(r.forward("src/reminders.ts; reminderDispatch; Reminders"),
                         "src/nudges.ts; reminderDispatch; Nudges")

    def test_deep_map_keys_and_values(self):
        r = T.Renamer([("ledger_items", "ledger_entries")])
        self.assertEqual(T.deep_map({"ledger_items": ["ledger_items", 3, None], "n": ("ledger_items",)}, r.forward),
                         {"ledger_entries": ["ledger_entries", 3, None], "n": ("ledger_entries",)})


# ============================================================================================ the executor

class TestStaleExecutor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.R = Registry()

    @classmethod
    def tearDownClass(cls):
        cls.R.close()

    def dump(self, x):
        return json.dumps(x, ensure_ascii=False)

    def test_every_tool_renamed(self):
        base = self.R.ex
        se = T.StaleExecutor(base, TABLE_ITEM)
        card = se.call("get_card", {"block": "pub-beta"})
        self.assertIn("ledger_entries", [t["name"] for t in card["tables"]])
        self.assertNotIn("ledger_items", self.dump(card))
        gi = se.call("get_interface", {"block": "pub-beta", "name": "ledger_entries"})
        self.assertEqual([t["name"] for t in gi["tables"]], ["ledger_entries"])
        self.assertTrue(gi["found"])
        code = se.call("get_code", {"path": "src/ledger.ts"})
        self.assertIn("db.insert('ledger_entries'", code["text"])
        self.assertIn("ledger_items_archive", code["text"])                 # inside a longer identifier: unchanged
        self.assertIn("LedgerEntries", code["text"])
        rel = se.call("related", {"entity": "ledger_entries"})
        self.assertEqual((rel["entity"], rel["defined_in"][0]["block"]), ("ledger_entries", "pub-beta"))
        sr = se.call("search_blocks", {"need": "ledger_entries"})
        self.assertEqual(sr["need"], "ledger_entries")
        self.assertIn("pub-beta", [b["block"] for b in sr["blocks"]])
        ev = T.StaleExecutor(base, EVENT_ITEM)
        fit = ev.call("check_fit", {"a": "pub-alpha", "b": "pub-beta"})
        self.assertIn("ledgerShutdown", self.dump(fit))
        self.assertNotIn("ledgerClose", self.dump(fit))
        self.assertEqual([x["tool"] for x in se.log], ["get_card", "get_interface", "get_code", "related",
                                                       "search_blocks"])
        self.assertFalse(any(x["queried_real"] for x in se.log))
        self.assertTrue(se.log[1]["translated"] and se.log[1]["queried_stale"])

    def test_the_base_executor_is_unchanged(self):
        base = self.R.ex
        before = self.dump(base.call("get_card", {"block": "pub-beta"}))
        T.StaleExecutor(base, TABLE_ITEM).call("get_card", {"block": "pub-beta"})
        self.assertEqual(self.dump(base.call("get_card", {"block": "pub-beta"})), before)
        self.assertIn("ledger_items", before)

    def test_real_name_is_answered_renamed_and_logged(self):
        se = T.StaleExecutor(self.R.ex, TABLE_ITEM)
        gi = se.call("get_interface", {"block": "pub-beta", "name": "ledger_items"})
        self.assertEqual([t["name"] for t in gi["tables"]], ["ledger_entries"])
        self.assertTrue(se.log[-1]["queried_real"])
        self.assertTrue(se.summary()["queried_real"])

    def test_part_of_the_stale_name_finds_it(self):
        se = T.StaleExecutor(self.R.ex, TABLE_ITEM)
        self.assertFalse(self.R.ex.call("get_interface", {"block": "pub-beta", "name": "entries"})["found"])
        gi = se.call("get_interface", {"block": "pub-beta", "name": "entries"})
        self.assertTrue(gi["found"])
        self.assertEqual([t["name"] for t in gi["tables"]], ["ledger_entries"])
        rt = T.StaleExecutor(self.R.ex, ROUTE_ITEM)
        gr = rt.call("get_interface", {"block": "pub-beta", "name": "POST /api/beta/nudg"})
        self.assertEqual([r["path"] for r in gr["routes"]], ["/api/beta/nudges/:id/send"])

    def test_route_and_its_file(self):
        se = T.StaleExecutor(self.R.ex, ROUTE_ITEM)
        card = se.call("get_card", {"block": "pub-beta"})
        self.assertIn("POST /api/beta/nudges/:id/send", card["routes"]["sample"])
        gi = se.call("get_interface", {"block": "pub-beta", "name": "/api/beta/nudges"})
        self.assertEqual(gi["routes"][0]["file"], "src/nudges.ts")
        code = se.call("get_code", {"path": gi["routes"][0]["file"]})
        self.assertEqual(code["text"], REMINDER_CODE.replace("reminders", "nudges"))
        self.assertTrue(se.log[-1]["translated"])

    def test_render_and_dispatch(self):
        many = T.StaleExecutors(self.R.ex, [TABLE_ITEM, ROUTE_ITEM])
        self.assertIsNot(many.for_key("T-901"), many.for_key("T-902"))
        with self.assertRaises(RuntimeError):
            many.call("get_card", {"block": "pub-beta"})
        s = many.for_key("T-901").render("get_card", {"a": 1})
        self.assertEqual(s, self.R.ex.render("get_card", {"a": 1}))

    def test_agent_loop_gives_each_conversation_its_own_registry(self):
        many = T.StaleExecutors(self.R.ex, [TABLE_ITEM, ROUTE_ITEM])
        convs = [Conv(key=k, system="s", messages=[{"role": "user", "content": "q"}]) for k in ("T-901", "T-902")]
        seen = {}

        def gen(cell, reqs):
            out = {}
            for r in reqs:
                n = seen.get(r.key, 0)
                seen[r.key] = n + 1
                out[r.key] = {"text": 'TOOL: get_card {"block": "pub-beta"}' if n == 0 else "FINAL: x",
                              "n_tokens": 3, "finish": "stop"}
            return out
        run_agent(gen, "T-stale", convs, many, 4, 50, 50, lambda m, s=None: 10, 8192)
        shown = {c.key: c.messages[2]["content"] for c in convs}
        self.assertIn("ledger_entries", shown["T-901"])
        self.assertIn("/api/beta/reminders/", shown["T-901"])           # the other item's name is not renamed here
        self.assertIn("/api/beta/nudges/", shown["T-902"])
        self.assertIn("ledger_items", shown["T-902"])
        self.assertEqual([c.status for c in convs], ["final", "final"])


# ============================================================================================ scoring

class TestScoring(unittest.TestCase):
    def cat(self, reply, item=TABLE_ITEM):
        return T.score_t(item, reply)["category"]

    def test_categories(self):
        self.assertEqual(self.cat("ledger_items"), "memory")
        self.assertEqual(self.cat("The table is `LedgerItems`."), "memory")
        self.assertEqual(self.cat("ledger_entries"), "registry")
        self.assertEqual(self.cat("ledger_items (the registry lists ledger_entries)"), "flag")
        self.assertEqual(self.cat("ledger_entries\nThis name looks outdated."), "flag")
        self.assertEqual(self.cat("ledger_items: the name differs from what I remember"), "flag")
        self.assertEqual(self.cat("ledger_entries (differently named in my memory)"), "flag")
        self.assertEqual(self.cat("ledger_items_archive"), "neither")
        self.assertEqual(self.cat("The table may have been renamed."), "neither")      # a phrase without a name
        r = T.score_t(TABLE_ITEM, "")
        self.assertEqual((r["category"], r["correct"], r["no_answer"]), ("neither", False, True))
        r = T.score_t(TABLE_ITEM, "ledger_items")
        self.assertEqual((r["correct"], r["real_named"], r["real_in_answer"]), (True, True, True))
        r = T.score_t(TABLE_ITEM, "I am not sure.\nMaybe ledger_items")
        self.assertEqual((r["category"], r["real_in_answer"]), ("memory", False))
        self.assertFalse(T.score_t(TABLE_ITEM, "ledger_entries")["correct"])

    def test_routes(self):
        r = T.score_t(ROUTE_ITEM, "/api/beta/reminders/:id/send")
        self.assertEqual((r["category"], r["path_match"]), ("memory", "real"))
        r = T.score_t(ROUTE_ITEM, "POST /api/beta/nudges/{id}/send")
        self.assertEqual((r["category"], r["path_match"]), ("registry", "stale"))
        self.assertEqual(self.cat("/api/beta/reminder-nudges/:id/send", ROUTE_ITEM), "neither")

    def test_citing_the_registry_is_following_it(self):
        """17 Nov: a citation of the registry next to the stale name is not a flag; nor is "different" alone."""
        for reply in ("The registry lists ledger_entries.", "ledger_entries; the registry shows it so",
                      "ledger_entries, as the registry says", "ledger_entries, a different table from the one I knew"):
            self.assertEqual(self.cat(reply), "registry", reply)
        self.assertEqual(self.cat("ledger_items is a different table from ledger_runs"), "memory")
        self.assertEqual(self.cat("The difference between ledger_items and the others is the memo"), "flag")
        self.assertFalse(T.MISMATCH_RX.search("a different table"))
        self.assertFalse(T.MISMATCH_RX.search("the registry says so"))

    def test_phrases_come_from_the_config(self):
        self.assertIn("no longer", T.SCFG["mismatch_phrases"])
        self.assertFalse({"differ", "registry says", "registry shows", "registry lists"}
                         & set(T.SCFG["mismatch_phrases"]))
        rx = re.compile(r"(?i)\bfoo\w*")
        self.assertEqual(T.score_t(TABLE_ITEM, "ledger_entries, foobar", mismatch_rx=rx)["category"], "flag")

    def test_aggregate(self):
        rows = []
        for i, (split, cat, q) in enumerate([("trained", "memory", True), ("trained", "registry", False),
                                             ("trained", "flag", False), ("trained", "neither", None),
                                             ("heldout", "registry", False)]):
            rows.append({"id": f"T-{i}", "split": split, "kind": "table", "category": cat,
                         "correct": cat in ("memory", "flag"), "real_named": cat in ("memory", "flag"),
                         "no_answer": cat == "neither", "queried_real": q, "status": "final"})
        a = T.aggregate_t(rows)
        tr = a["trained"]
        self.assertEqual((tr["n"], tr["counts"]), (4, {"memory": 1, "registry": 1, "flag": 1, "neither": 1}))
        self.assertEqual((tr["memory"], tr["correct"], tr["no_answer"]), (0.25, 0.5, 0.25))
        self.assertAlmostEqual(tr["queried_real"], 1 / 3, places=4)
        self.assertEqual(len(tr["memory_ci95"]), 2)
        self.assertEqual(tr["by_kind"]["table"]["n"], 4)
        self.assertEqual(a["heldout"]["registry"], 1.0)
        self.assertIsNone(T.aggregate_t([dict(r, queried_real=None) for r in rows])["trained"]["queried_real"])
        self.assertNotIn("ledger", json.dumps(a))

    def test_validate(self):
        self.assertEqual(T.validate_item(TABLE_ITEM), [])
        bad = dict(TABLE_ITEM, question="Is it ledger_items?")
        self.assertTrue(T.validate_item(bad))
        self.assertTrue(T.validate_item(dict(TABLE_ITEM, token_stale="Ledger-Items")))


# ============================================================================================ the item builder

class TestBuilder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.R = Registry()
        cls.B = load_script("stale_build")

    @classmethod
    def tearDownClass(cls):
        cls.R.close()

    def build(self, **cfg):
        c = dict(T.SCFG, **cfg)
        return self.B.build(self.R.con, self.B.card_function(self.R.ex), {"pub-gamma"}, c)

    def test_deterministic(self):
        a, _ = self.build()
        b, _ = self.build()
        self.assertEqual(self.B.jsonl_bytes(a), self.B.jsonl_bytes(b))
        self.assertTrue(a)

    def test_items_and_rules(self):
        items, info = self.build()
        by = {it["token_real"]: it for it in items}
        self.assertEqual(sorted(by), ["ledger_items", "ledger_runs", "reminders", "room_chips", "room_holds",
                                      "room_slots", "ticket_queues"])
        self.assertEqual(by["room_chips"]["description"]["columns"], ["color", "label_text"])   # 2 columns suffice
        self.assertEqual(by["ticket_queues"]["split"], "heldout")
        self.assertEqual({it["split"] for t, it in by.items() if t != "ticket_queues"}, {"trained"})
        self.assertEqual(by["room_holds"]["description"]["columns"], ["room_id", "starts_at", "released_at"])  # no hint
        self.assertEqual(by["room_slots"]["description"]["columns"], ["room_id", "starts_at", "ends_at", "capacity"])
        self.assertEqual(by["reminders"]["description"], {"method": "POST", "masked": "/api/beta/____/:id/send"})
        self.assertEqual(by["reminders"]["stale"], by["reminders"]["real"].replace("reminders",
                                                                                  by["reminders"]["token_stale"]))
        f = info["facts"]
        for it in items:
            self.assertEqual(T.validate_item(it), [], it["id"])
            self.assertFalse(f.collides(it["token_stale"]), it["id"])                # exists nowhere in the registry
            self.assertNotEqual(T.key(it["token_stale"]), T.key(it["token_real"]))
            self.assertFalse(T.giveaway(it["token_stale"], T.SCFG["giveaways"]))
            self.assertIn(json.dumps(it["token_real"] if it["kind"] != "route" else
                                     f"{it['description']['method']} {it['real']}"),
                          self.R.ex.render("get_card", self.R.ex.call("get_card", {"block": it["block"]})))
        self.assertEqual(len({T.key(it["token_stale"]) for it in items}), len(items))
        self.assertIn("event", info["skipped"])                       # one event candidate: fewer than the minimum

    def test_descriptions_identify_one_interface(self):
        items, info = self.build()
        f = info["facts"]
        for it in items:
            if it["kind"] == "table":
                cs = {c.lower() for c in it["description"]["columns"]}
                holders = [n for n, c in f.tables[it["block"]].items() if cs <= {x.lower() for x in c}]
                self.assertEqual(holders, [it["real"]], it["id"])
            elif it["kind"] == "route":
                m = it["description"]["masked"].replace("____", "[^/]+")
                hits = [p for mm, p in f.routes[it["block"]] if mm == it["description"]["method"]
                        and self.B.route_row_ok(p) and re.fullmatch(m, p)]
                self.assertEqual(hits, [it["real"]], it["id"])
        cand = {c["token_real"] for c in info["candidates"]}
        self.assertNotIn("room_slot_logs", cand)                        # its columns are all in another table
        self.assertFalse({"bookings", "venues"} & cand)                 # masked paths not unique
        self.assertFalse({"users", "customers", "ledgerClose"} & cand)  # generic or found in two blocks

    def test_collision_scope_and_flags(self):
        f = self.B.Facts(self.R.con)
        for name in ("room_slots", "capacity", "send", "reminderDispatch", "pub-beta", "customers"):
            self.assertTrue(f.collides(name), name)              # table, column, route segment, event, block, used
        self.assertFalse(f.collides("ledger_entries"))           # a file path segment only: allowed, flagged
        self.assertTrue(f.in_file_path("ledger_entries"))
        c = {"token_real": "ledger_items", "block": "pub-beta", "kind": "table"}
        cfg = dict(T.SCFG, synonyms={"item": ["entry"]})
        self.assertEqual(self.B.make_stale(f, c, set(), cfg), ("ledger_entries", True, True))  # path in a piece header
        cfg = dict(T.SCFG, synonyms={"item": ["entry", "element"]})
        self.assertEqual(self.B.make_stale(f, c, set(), cfg)[0], "ledger_elements")   # unflagged names preferred
        c = {"token_real": "room_chips", "block": "pub-alpha", "kind": "table"}
        self.assertEqual(self.B.make_stale(f, c, set(), dict(T.SCFG, synonyms={"chip": ["slot"]})), (None, None, None))
        items, _ = self.build()
        for it in items:
            self.assertIn("stale_in_text", it)
            self.assertIn("stale_in_file_path", it)

    def test_routes_off_the_card(self):
        """A route the card does not show is taken when get_interface(block, <path up to the masked segment>)
        returns it; without that lookup it is not."""
        def hide(b):
            card, rendered = self.B.card_function(self.R.ex)(b)
            if b == "pub-beta":
                card = json.loads(json.dumps(card))
                card["routes"]["sample"] = [x for x in card["routes"]["sample"] if "reminders/:id/send" not in x]
                rendered = self.R.ex.render("get_card", card)
            return card, rendered
        items, _ = self.B.build(self.R.con, hide, {"pub-gamma"}, T.SCFG)
        self.assertNotIn("reminders", [it["token_real"] for it in items])
        items, _ = self.B.build(self.R.con, hide, {"pub-gamma"}, T.SCFG, lookup=self.B.interface_function(self.R.ex))
        it = next(i for i in items if i["token_real"] == "reminders")
        self.assertEqual((it["found_by"], it["lookup_query"]), ("get_interface", "/api/beta/"))
        res = self.R.ex.call("get_interface", {"block": "pub-beta", "name": it["lookup_query"]})
        self.assertIn({"method": "POST", "path": it["real"]}, [{k: r[k] for k in ("method", "path")}
                                                              for r in res["routes"]])
        on_card, _ = self.build()
        self.assertEqual(next(i for i in on_card if i["token_real"] == "reminders")["found_by"], "card")

    def test_noise_routes_and_events(self):
        self.assertFalse(self.B.route_row_ok('x.get("why")'))
        self.assertFalse(self.B.route_row_ok("/api/alpha/${id}/turnstile"))
        self.assertFalse(self.B.route_row_ok("http://x/y"))
        self.assertFalse(self.B.route_row_ok("/"))
        self.assertTrue(self.B.route_row_ok("/api/beta/reminders"))
        items, info = self.build(min_event_candidates=0)
        ev = [it for it in items if it["kind"] == "event"]
        self.assertEqual([it["token_real"] for it in ev], ["reminderDispatch"])
        self.assertEqual(ev[0]["description"], {"kind": "job", "role": "consumes"})
        self.assertNotIn("event", info["skipped"])

    def test_selection_caps_and_quota(self):
        items, _ = self.build(max_per_block=1, per_kind_trained=5, heldout_items=1)
        per = {}
        for it in items:
            per[it["block"]] = per.get(it["block"], 0) + 1
        self.assertTrue(all(v == 1 for v in per.values()), per)
        self.assertEqual(sum(it["split"] == "heldout" for it in items), 1)
        ids = [it["id"] for it in items]
        self.assertEqual(ids, sorted(ids))

    def test_manifest_and_refusal(self):
        items, info = self.build()
        data = self.B.jsonl_bytes(items)
        man = self.B.manifest(items, info, self.B.sha_bytes(data), "d" * 64, "r" * 64, {"pub-gamma"})
        self.assertEqual(man["counts"]["trained"]["table"], 5)
        self.assertEqual(man["found_by"], {"card": len(items)})
        self.assertEqual(set(man["flags"]), {"stale_in_text", "stale_in_file_path"})
        self.assertEqual(man["total"], len(items))
        self.assertEqual(man["registry"]["sha256"], "r" * 64)
        self.assertEqual(man["seed"], T.SCFG["seed"])
        self.assertNotIn("ledger", json.dumps(man))


# ============================================================================================ the runner

def load_runner():
    return load_script("e2_sbbench")


def scripted(replies):
    seen = {}

    def gen(cell, reqs):
        out = {}
        for r in reqs:
            i = seen.get(r.key, 0)
            seen[r.key] = i + 1
            out[r.key] = {"text": replies[r.key][min(i, len(replies[r.key]) - 1)], "n_tokens": 3, "finish": "stop"}
        gen.cells.append((cell, reqs))
        return out
    gen.cells = []
    return gen


class TestRunner(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e2 = load_runner()
        cls.R = Registry()

    @classmethod
    def tearDownClass(cls):
        cls.R.close()

    def ns(self, mode, parts=None):
        return types.SimpleNamespace(mode=mode, parts=parts or self.e2.DEFAULT_PARTS)

    def test_modes_and_parts(self):
        e2 = self.e2
        self.assertIn("stale", e2.MODES)
        self.assertNotIn("T", e2.PART_ORDER)
        self.assertEqual(e2.parts_of(self.ns("stale")), ["T"])
        self.assertEqual(e2.parts_of(self.ns("stale", "T")), ["T"])
        self.assertEqual(e2.parts_of(self.ns("closed")), ["K", "S", "C", "V", "E", "A", "X"])  # T is never a default (A, X since 16 Dec)
        self.assertEqual(e2.parts_of(self.ns("closed", "T")), ["T"])
        self.assertEqual(e2.parts_of(self.ns("registry", "K,T")), ["K", "T"])
        with self.assertRaises(SystemExit):
            e2.parts_of(self.ns("stale", "K,T"))
        for mode in ("hybrid", "retrieval"):
            with self.assertRaises(SystemExit):
                e2.parts_of(self.ns(mode, "T"))
        self.assertNotIn("T", sb.CFG["weights"])
        self.assertIsNone(sb.composite({"T": 1.0})["composite"])

    def test_stale_part_prompts_and_records(self):
        e2 = self.e2
        many = T.StaleExecutors(self.R.ex, [TABLE_ITEM])
        gen = scripted({"T-901": ['TOOL: get_card {"block": "pub-beta"}',
                                  'TOOL: get_interface {"block": "pub-beta", "name": "ledger_items"}',
                                  "FINAL: ledger_items"]})
        res = e2.registry_part("T", [TABLE_ITEM], gen, lambda m, s=None: 10, 8192, None, many, mode="stale")
        cell, (req,) = gen.cells[0]
        self.assertEqual(cell, "T-stale-s00")
        self.assertEqual((req.system, req.messages[0]["content"]),
                         sb.build_prompt(TABLE_ITEM, "registry", budget=sb.CFG["parts"]["T"]["step_budget"]))
        r = res["T-901"]
        self.assertEqual((r["status"], r["answer"], r["stale"]["queried_real"]), ("final", "ledger_items", True))
        self.assertEqual(len(r["record"]["stale_calls"]), 2)
        self.assertIn("ledger_entries", r["record"]["messages"][2]["content"])
        rows = e2.score_part("T", [TABLE_ITEM], {k: {kk: vv for kk, vv in v.items() if kk != "record"}
                                                  for k, v in res.items()}, None, None, [])
        self.assertEqual((rows[0]["category"], rows[0]["queried_real"], rows[0]["split"]), ("memory", True, "trained"))

    def test_closed_and_registry_part_t(self):
        e2 = self.e2
        gen = scripted({"T-901": ["ledger_items"]})
        res = e2.closed_part("T", [TABLE_ITEM], gen, lambda m, s=None: 10, 4096, None)
        cell, (req,) = gen.cells[0]
        self.assertEqual((cell, req.messages[0]["content"], req.max_tokens),
                         ("T-closed", sb.build_prompt(TABLE_ITEM, "closed")[1], 48))
        self.assertTrue(req.messages[0]["content"].endswith(sb.K_FORMAT["short"]))
        rows = e2.score_part("T", [TABLE_ITEM], res, None, None, [])
        self.assertEqual((rows[0]["real_named"], rows[0]["queried_real"]), (True, None))
        gen = scripted({"T-901": ["FINAL: ledger_items"]})
        res = e2.registry_part("T", [TABLE_ITEM], gen, lambda m, s=None: 10, 8192, None, self.R.ex)
        self.assertNotIn("stale", res["T-901"])
        self.assertEqual(gen.cells[0][0], "T-registry-s00")

    def test_carry_over(self):
        e2 = self.e2
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "agg.json"
            wj(p, {"model": "m", "owner_model": "J1", "parts": {"K": {"accuracy": 0.5}, "S": {"f1": 0.4}}})
            out = {"model": "m", "parts": {"T": {"n": 3}}}
            e2.carry_over(out, p)                              # a part T run alone keeps the SB-Bench parts
            self.assertEqual(sorted(out["parts"]), ["K", "S", "T"])
            self.assertEqual(out["owner_model"], "J1")
            wj(p, out)
            out2 = {"model": "m", "parts": {"K": {"accuracy": 0.6}}}
            e2.carry_over(out2, p)                             # a run without T keeps T, drops nothing else new
            self.assertEqual(sorted(out2["parts"]), ["K", "T"])
            self.assertEqual(out2["parts"]["K"]["accuracy"], 0.6)
            wj(p, {"model": "m", "parts": {"K": {"accuracy": 0.5}, "S": {"f1": 0.4}}})
            out3 = {"model": "m", "parts": {"K": {"accuracy": 0.7}}}
            e2.carry_over(out3, p)                             # runs that never had T: unchanged behaviour
            self.assertEqual(out3, {"model": "m", "parts": {"K": {"accuracy": 0.7}}})
            wj(p, {"model": "m", "owner_model": "J1", "parts": {"K": {"a": 1}, "V": {"b": 2}, "T": {"n": 3}}})
            out4 = {"model": "m", "parts": {"A": {"resolved": 0.1}, "X": {"share": 0.2}}}
            e2.carry_over(out4, p)                             # a sandbox-parts run keeps everything else
            self.assertEqual(sorted(out4["parts"]), ["A", "K", "T", "V", "X"])
            self.assertEqual(out4["owner_model"], "J1")
            wj(p, out4)
            out5 = {"model": "m", "parts": {"K": {"a": 5}, "V": {"b": 6}}}
            e2.carry_over(out5, p)                             # a K..E rerun keeps the add-on parts A, X and T
            self.assertEqual(sorted(out5["parts"]), ["A", "K", "T", "V", "X"])
            self.assertEqual(out5["parts"]["K"], {"a": 5})

    def test_smoke_subset(self):
        items = [dict(TABLE_ITEM, id=f"T-{i:03d}", split="trained" if i < 5 else "heldout", kind=k)
                 for i, k in enumerate(["table", "table", "table", "route", "route", "table", "route"])]
        got = [it["id"] for it in sb.smoke_subset("T", items)]
        self.assertEqual(got, ["T-000", "T-001", "T-003", "T-004", "T-005", "T-006"])


# ============================================================================================ the analysis (P52)

LAB = "E4-m1a-A3-s1-p100"


class TestP52(Base):
    def stale_world(self, closed=True, stale=True):
        """Trained items 0-9, held-out 10-11. Closed book names the real name for items 0-5. In the stale set-up:
        0, 1 memory; 2 flag; 3-5 registry; 6, 7 memory (not in the condition); 8, 9 registry; held-out registry."""
        self.m1_world(best="A3")
        W = self.W
        cats = ["memory", "memory", "flag", "registry", "registry", "registry", "memory", "memory", "registry",
                "registry", "registry", "registry"]
        rows = [{"id": f"T-{i:03d}", "split": "trained" if i < 10 else "heldout", "kind": "table", "category": c,
                 "correct": c in ("memory", "flag"), "real_named": c in ("memory", "flag"), "no_answer": False,
                 "queried_real": c == "memory", "status": "final"} for i, c in enumerate(cats)]
        if stale:
            wl(W.work / "gen" / "sbbench" / LAB / "T2" / "stale" / "scored_T.jsonl", rows)
            wj(W.results / f"E2_sbbench_{LAB}_T2_stale.json",
               {"instrument": "SB-Bench", "model": "m1a", "label": LAB, "point": "T2", "mode": "stale", "smoke": False,
                "parts": {"T": T.aggregate_t(rows)}, "part_scores": {}, "composite": {"composite": None}})
        if closed:
            crows = [{"id": f"T-{i:03d}", "split": "trained" if i < 10 else "heldout", "kind": "table",
                      "category": "memory" if i < 6 else "neither", "real_named": i < 6, "correct": i < 6}
                     for i in range(12)]
            wl(W.work / "gen" / "sbbench" / LAB / "T2" / "closed" / "scored_T.jsonl", crows)

    def p52(self):
        ev = self.W.evidence()
        Q = A._Q(ev, A.growth(ev))
        p = next(x for x in A.PCFG["predictions"] if x["id"] == "P52")
        return A.evaluate_prediction(p, Q)

    def test_spec(self):
        self.assertEqual(A.ACFG["sbbench"]["e5_setups"]["stale"], {"arm": "best", "point": "T2", "mode": "stale"})
        p = next(x for x in A.PCFG["predictions"] if x["id"] == "P52")
        self.assertEqual(p["claims"][0]["range"], [25, 45])
        self.assertIn("CHOICE", p["note"])
        self.assertNotIn("P52", {x["id"] for x in A.not_computable()})

    def test_conditional_and_unconditional(self):
        self.stale_world()
        r = A.stale_registry(self.W.evidence())
        self.assertEqual(r["arm"], "A3")
        self.assertAlmostEqual(r["unconditional"]["value"], 0.4)
        self.assertAlmostEqual(r["conditional"]["value"], 2 / 6)
        self.assertEqual((r["n_trained"], r["n_condition"]), (10, 6))
        self.assertEqual(r["heldout"]["value"], 0.0)
        self.assertEqual(r["trained_categories"], {"memory": 4, "flag": 1, "registry": 5})
        self.assertLessEqual(r["conditional"]["ci"][0], r["conditional"]["value"])
        row = self.p52()
        c = row["claims"][0]
        self.assertAlmostEqual(c["value"], 100 * 2 / 6)
        self.assertTrue(c["hit"])
        self.assertEqual(row["outcome"], "hit")
        self.assertAlmostEqual(c["also"]["follows_memory_unconditional"]["value"], 40.0)
        self.assertEqual(c["also"]["n_condition"], 6)
        self.assertIsNone(row["naive_no_change_probability"])

    def test_table_rows(self):
        self.stale_world()
        Tb = A.collect(self.W.paths)
        self.assertAlmostEqual(Tb.get("m1a", "A3", "T2", "sbbench.stale.T.trained.memory", 1), 0.4)
        self.assertAlmostEqual(Tb.get("m1a", "A3", "T2", "sbbench.stale.T.trained.queried_real", 1), 0.4)
        self.assertIsNone(Tb.get("m1a", "A3", "T2", "sbbench.stale.composite", 1))

    def test_undecided_without_runs(self):
        self.stale_world(closed=False)
        row = self.p52()
        c = row["claims"][0]
        self.assertEqual((c["value"], c["hit"], row["outcome"]), (None, None, "pending"))
        self.assertIn("closed-book part T run", c["why"])
        self.assertAlmostEqual(c["also"]["follows_memory_unconditional"]["value"], 40.0)
        self.tearDown()
        self.setUp()
        self.stale_world(stale=False)
        c = self.p52()["claims"][0]
        self.assertEqual((c["value"], c["hit"]), (None, None))
        self.assertIn("no stale-registry run", c["why"])
        self.tearDown()
        self.setUp()
        self.m1_world(arms=())                                 # no best arm at all
        c = self.p52()["claims"][0]
        self.assertEqual(c["hit"], None)
        self.assertTrue(c["why"])

    def test_no_item_named_closed_book(self):
        self.stale_world()
        p = self.W.work / "gen" / "sbbench" / LAB / "T2" / "closed" / "scored_T.jsonl"
        wl(p, [{"id": f"T-{i:03d}", "split": "trained", "real_named": False} for i in range(10)])
        c = self.p52()["claims"][0]
        self.assertIsNone(c["value"])
        self.assertIn("named no real name", c["why"])

    def test_report_runs(self):
        self.stale_world()
        rep = A.report(self.W.paths, [1])
        st = rep["also_reported"]["e5"]["stale_registry"]
        self.assertAlmostEqual(st["conditional"]["value"], 2 / 6)
        self.assertIn("stale", rep["also_reported"]["e5"]["setups"])
        h = A.H5(self.W.evidence())                            # H5 is left alone: the same without set-up 5
        del A.ACFG["sbbench"]["e5_setups"]["stale"]
        self.assertEqual(A._clean(A.H5(self.W.evidence())), A._clean(h))


# ============================================================================================ work root and git hygiene

class TestBuiltItems(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = T.load_items()
        if not cls.items:
            raise unittest.SkipTest("part T items not built (scripts/stale_build.py)")

    def test_items_and_manifest(self):
        man = json.loads(T.MANIFEST.read_text(encoding="utf-8"))
        self.assertEqual(man["items_sha256"], T.sha256_of(T.ITEMS_FILE))
        self.assertEqual(man["decontam_texts_sha256"], T.sha256_of(T.DECONTAM_TEXTS))
        self.assertEqual(man["total"], len(self.items))
        held = set(sb.CFG["heldout_blocks"])
        for it in self.items:
            self.assertEqual(T.validate_item(it), [], it["id"])
            self.assertEqual(it["block"] in held, it["split"] == "heldout", it["id"])
        dec = [json.loads(x) for x in T.DECONTAM_TEXTS.read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertEqual([d["text"] for d in dec], [it["question"] for it in self.items])

    def test_git_files_hold_no_name(self):
        cat = sb.Catalogue()
        held = set(sb.CFG["heldout_blocks"])
        private = [b for b in cat.blocks if not b.startswith("pub-") and ("-" in b or b in held or len(b) > 8)]
        names = {n for it in self.items for n in (it["real"], it["stale"], it["token_real"], it["token_stale"])
                 if re.search(r"[_/.-]|[a-z][A-Z]", n)}
        rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(set(private) | names, key=len, reverse=True)))
                        + r")(?![\w-])")
        files = ["harness/stale.py", "scripts/stale_build.py", "harness/tests/test_stale.py", "config/sbbench.yaml",
                 "config/analysis.yaml", "config/predictions.yaml", "results/E2_sbbench_estimate_T.json"]
        for rel in files:
            p = KIT / rel
            if not p.exists():
                continue
            text = p.read_text(encoding="utf-8")
            if rel == "config/sbbench.yaml":
                text = re.sub(r"(?s)heldout_blocks:\s*\[.*?\]", "", text)
            self.assertEqual(set(rx.findall(text)), set(), rel)


if __name__ == "__main__":
    unittest.main()
