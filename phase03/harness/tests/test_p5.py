"""Tests of P5's knowledge-stage derivations (harness/p5.py; runbook Q89) on a made-up block. CPU only, no model.

    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_p5 -v

Evidence covers what a card is written from; Cards the checks on the teacher's card and the card itself; Facts the
program-made facts; F2 and F10 the checks on the teacher's pairs and the invented interfaces; Rows that a row is one
harness/formats.py trains; Loop the resumable loop with retries, with a fake teacher.
"""
import collections
import json
import tempfile
import unittest
from pathlib import Path

import mlx.core as mx

from harness import formats as FM
from harness import p5 as P
from harness.common import jl_read

mx.set_default_device(mx.cpu)

INFO = {
    "id": "blk", "name": "Blocky", "one_line": "tickets and queues", "split": "train",
    "interfaces": [("GET", "description", "repo:app/x.py"),                 # Q31's dict lookup: not a route
                   ("GET", "/api/blk/tickets", "repo:app/tickets.ts"),
                   ("POST", "/api/blk/tickets", "repo:app/tickets.ts"),
                   ("GET", "/api/blk/tickets/:id", "repo:app/tickets.ts"),
                   ("GET", "/api/blk/queues", "repo:app/queues.ts"),
                   ("DELETE", "/api/blk/queues/:id", "repo:app/queues.ts")],
    "entities": [{"name": "blk_tickets", "columns": ["id", "subject"]}, {"name": "blk_queues", "columns": []},
                 {"name": "blk_rules", "columns": []}],
    "events": [{"name": "blkSla", "kind": "job", "role": "consumes"}],
    "depends_on": [{"block": "platform", "kind": "import", "weight": 9}, {"block": "contacts", "kind": "entity", "weight": 2}],
}
PIECES = [
    {"family": "S02", "kind": "doc", "path": "docs/ta.md", "header": "<<TA>>", "text": "T" * 5000},
    {"family": "S01", "kind": "user manual", "path": "help/blk/deep/page.md", "header": "<<deep>>", "text": "D" * 100},
    {"family": "S01", "kind": "user manual", "path": "help/blk.md", "header": "<<top>>", "text": "U" * 100},
    {"family": "S03", "kind": "decision record", "path": "docs/D-1.md", "header": "<<dec>>", "text": "R" * 100},
    {"family": "S02", "kind": "build or deploy configuration", "path": "Dockerfile", "header": "<<cfg>>", "text": "C"},
    {"family": "S07", "kind": "code", "path": "app/x.ts", "header": "<<code>>", "text": "X"},
]
CARD_REPLY = json.dumps({
    "one_line": "Service desk for tickets and queues",
    "functions": ["create tickets", "list tickets", "route tickets to queues", "delete queues", "x " * 40],
    "entities": [{"name": "blk_tickets", "purpose": "the tickets"}, {"name": "invented_table", "purpose": "?"}],
    "extension_points": [], "strengths": ["simple queues"], "gaps": ["no SLA reports"]})


def card():
    fields, why, _ = P.check_card(CARD_REPLY, INFO)
    assert why is None
    return P.make_card({"pending": "x", "families": {}}, INFO, fields, {"teacher": "T"})


class Evidence(unittest.TestCase):
    def test_routes_tables_and_order(self):
        ev = P.card_evidence(INFO, PIECES)
        self.assertNotIn("GET description", ev)
        self.assertIn("Interfaces (5 found", ev)
        self.assertIn("- blk_tickets (id, subject)", ev)
        self.assertNotIn("<<cfg>>", ev)                       # build configuration is not evidence
        self.assertNotIn("<<code>>", ev)                      # nor code pieces
        self.assertIn("Uses other blocks: platform (import), contacts (entity)", ev)
        order = [ev.index(h) for h in ("<<top>>", "<<deep>>", "<<TA>>", "<<dec>>")]
        self.assertEqual(order, sorted(order))                # user manual (overview first), documents, decisions
        self.assertIn("(user manual: the current product) <<top>>", ev)
        self.assertIn("(decision record) <<dec>>", ev)
        self.assertIn("(document) <<TA>>", ev)
        self.assertEqual(ev, P.card_evidence(INFO, list(reversed(PIECES))))

    def test_limitations_first_research_last(self):
        pieces = PIECES + [
            {"family": "S01", "kind": "researched FDD chapter", "path": "r/fdd.md", "header": "<<research>>",
             "text": "F" * 100},
            {"family": "S03", "kind": "doc", "path": "docs/z/notes.md", "header": "Known limitations", "text": "L" * 100},
            {"family": "S01", "kind": "user manual", "path": "help/what-to-do.md", "header": "What to do next",
             "text": "W" * 100}]
        ev = P.card_evidence(INFO, pieces)
        self.assertLess(ev.index("Known limitations"), ev.index("<<top>>"))
        self.assertGreater(ev.index("<<research>>"), ev.index("<<dec>>"))
        self.assertGreater(ev.index("What to do next"), ev.index("<<top>>"))    # "to do" is not a limitation
        self.assertIn("(research: a target design, not necessarily built) <<research>>", ev)

    def test_is_route(self):
        self.assertTrue(P.is_route("/api/blk/tickets"))
        for p in ("description", "/", "/:id", "/{id}", None):
            self.assertFalse(P.is_route(p))

    def test_is_table_name(self):
        self.assertTrue(P.is_table_name("desk_tickets"))
        for n in ("does", "IF", "x", "a-b", None):
            self.assertFalse(P.is_table_name(n))

    def test_budget(self):
        cfg = {"evidence": dict(P.KCFG["cards"]["evidence"], doc_tokens=60, doc_piece_tokens=30)}
        ev = P.card_evidence(INFO, PIECES, cfg=cfg)
        self.assertLessEqual(sum(ev.count(c * 10) for c in "UDRT"), 24)    # at most 240 characters of excerpts
        self.assertNotIn("<<dec>>", ev)                       # decision records come after manuals and documents

    def test_code_paths_without_documents(self):
        ev = P.card_evidence(INFO, [], code_paths=["app/main.ts", "app/other.ts"])
        self.assertIn("- app/main.ts", ev)


class Cards(unittest.TestCase):
    def test_parse_json(self):
        self.assertEqual(P.parse_json('```json\n{"a": {"b": 1}}\n```'), {"a": {"b": 1}})
        self.assertEqual(P.parse_json('Here it is: {"a": 1} done'), {"a": 1})
        self.assertEqual(P.parse_json('{bad} {"a": 2}'), {"a": 2})
        self.assertIsNone(P.parse_json("no json"))
        self.assertIsNone(P.parse_json(""))

    def test_check_card(self):
        fields, why, drop = P.check_card(CARD_REPLY, INFO)
        self.assertIsNone(why)
        self.assertEqual(len(fields["functions"]), 4)              # the 40-word item is dropped
        self.assertEqual([e["name"] for e in fields["entities"]], ["blk_tickets"])
        self.assertEqual(drop["entity_not_in_evidence"], 1)
        self.assertEqual(drop["too_long"], 1)
        self.assertEqual(P.check_card("nothing", INFO)[1], "no_json")
        few = json.dumps({"one_line": "x", "functions": []})
        self.assertEqual(P.check_card(few, INFO)[1], "too_few_functions")
        self.assertEqual(P.check_card(json.dumps({"functions": ["a"] * 5}), INFO)[1], "no_one_line")

    def test_stem(self):
        self.assertEqual({P.stem(w) for w in ("plan", "planning")}, {"plan"})
        self.assertEqual({P.stem(w) for w in ("route", "routing", "routes")}, {"rout"})
        self.assertEqual({P.stem(w) for w in ("track", "tracking")}, {"track"})
        self.assertNotEqual(P.stem("customers"), P.stem("custom"))
        self.assertEqual(P.grounding("Custom fields", P.content_words("customers and their fields")), 0.5)

    def test_grounding(self):
        ev = P.content_words("Interfaces (0 found): - none found\nDocumentation excerpts:\n[1] planning and tracking "
                             "in Google Calendar\n- app/PregnantWomanSuperhero.swift\n- app/flight_music.swift")
        self.assertEqual(P.grounding("Plan and track work in Google Calendar", ev), 1.0)   # plan~planning, track~tracking
        self.assertEqual(P.grounding("Set up recurring events and tasks", ev), 0.0)
        self.assertEqual(P.grounding("No documentation found", ev), 0.0)                    # nothing checkable
        self.assertEqual(P.grounding("Play as a pregnant woman superhero", ev), 0.75)       # CamelCase split
        self.assertEqual(P.grounding("Flight music", ev), 1.0)                              # snake_case split

    def test_check_card_with_evidence(self):
        ev = "Interfaces: - GET /api/blk/tickets\nDocumentation: tickets, queues, routing rules, webhook on ticket events"
        reply = json.dumps({"one_line": "x", "functions": ["route tickets by rules", "bill customers monthly"],
                            "extension_points": [{"name": "Webhook", "purpose": "on ticket events"}],
                            "strengths": [], "gaps": ["No documentation found", "voice channel"]})
        fields, why, drop = P.check_card(reply, INFO, evidence=ev)
        self.assertIsNone(why)
        self.assertEqual(fields["functions"], ["route tickets by rules"])
        self.assertEqual(fields["extension_points"], ["Webhook: on ticket events"])        # an object is accepted
        self.assertEqual(fields["gaps"], [])                                    # gaps without a quote
        self.assertEqual((drop["not_grounded"], drop["gap_no_quote"]), (1, 2))
        head = json.dumps({"one_line": "x", "functions": ["route tickets"],
                           "extension_points": ["Plugins for tickets and queues"]})       # the head word is not grounded
        self.assertEqual(P.check_card(head, INFO, evidence=ev)[0]["extension_points"], [])
        nothing = json.dumps({"one_line": "x", "functions": ["bill customers monthly"]})
        self.assertEqual(P.check_card(nothing, INFO, evidence=ev)[1], "too_few_functions")

    def test_quoted_gaps(self):
        ev = ("Documentation: tickets and queues. Voice calls are **not supported** yet. Added: SLA timers for every "
              "queue.\n"
              "Routing rules apply only to email tickets.")
        gaps = [{"gap": "No voice channel", "quote": "Voice calls are not supported yet."},
                {"gap": "No SLA timers", "quote": "Added: SLA timers for every queue"},     # a change note
                {"gap": "Rules for email only", "quote": "routing rules apply only to EMAIL tickets"},
                {"gap": "No chat", "quote": "Chat is not available in this version"},         # not in the evidence
                {"gap": "x", "quote": "not supported"},                                      # too short
                "No reports"]                                                                # no quote
        drop = collections.Counter()
        self.assertEqual(P.quoted_gaps(gaps, ev, drop), ["No voice channel", "Rules for email only"])
        self.assertEqual(dict(drop), {"gap_quote_change_note": 1, "gap_quote_not_in_evidence": 1,
                                      "gap_quote_length": 1, "gap_no_quote": 1})
        reply = json.dumps({"one_line": "x", "functions": ["route tickets"], "gaps": gaps[:1]})
        self.assertEqual(P.check_card(reply, INFO, evidence=ev + " voice channel")[0]["gaps"], ["No voice channel"])

    def test_spread_routes(self):
        self.assertEqual(P.route_group("/api/apps/v1/diagram/library"), "diagram")
        self.assertEqual(P.route_group("/opportunities/:id/vacancy"), "opportunities")
        routes = [("GET", f"/api/a/{i}") for i in range(10)] + [("GET", "/api/b"), ("POST", "/api/c/x")]
        got = P.spread_routes(routes, 4)
        self.assertEqual(len(got), 4)
        self.assertIn(("GET", "/api/b"), got)
        self.assertIn(("POST", "/api/c/x"), got)
        self.assertEqual(got, sorted(got, key=lambda x: (x[1], x[0])))

    def test_research_header_is_research(self):
        pieces = PIECES + [{"family": "S01", "kind": "doc", "path": "docs/fdd.md", "header": "Research digest: roadmap",
                            "text": "Z" * 100}]
        ev = P.card_evidence(INFO, pieces)
        self.assertIn("(research: a target design, not necessarily built) Research digest", ev)
        self.assertGreater(ev.index("Research digest"), ev.index("<<dec>>"))    # not ranked as a limitation

    def test_limitation_inside_a_piece(self):
        text = "Data protection is on by default. " * 30 + "\n## Known limitations\n- No mobile app\n- English only"
        pieces = PIECES + [{"family": "S01", "kind": "doc", "path": "README.md", "header": "Dream > Data protection",
                            "text": text}]
        ev = P.card_evidence(INFO, pieces)
        self.assertIn("## Known limitations\n- No mobile app\n- English only", ev)
        self.assertLess(ev.index("Known limitations"), ev.index("<<top>>"))      # ranked as a limitation section

    def test_gap_quotes_change_notes_and_rules(self):
        ev = "Added support for recurring bookings. Do not commit secrets to the repository. Payments are off until a key is supplied."
        gaps = [{"gap": "No recurring bookings", "quote": "Added support for recurring bookings"},
                {"gap": "No secrets", "quote": "Do not commit secrets to the repository"},
                {"gap": "Payments need a key", "quote": "Payments are off until a key is supplied"}]
        drop = collections.Counter()
        self.assertEqual(P.quoted_gaps(gaps, ev, drop), ["Payments need a key"])
        self.assertEqual(dict(drop), {"gap_quote_change_note": 1, "gap_quote_rule": 1})

    def test_make_card(self):
        c = card()
        self.assertNotIn("pending", c)
        self.assertTrue(c["provenance"]["derived"])
        self.assertNotIn("GET description", c["interfaces"])
        self.assertIn("GET /api/blk/tickets", c["interfaces"])
        self.assertEqual(c["depends_on"], ["platform"])
        self.assertIsNone(c["market_position"])
        self.assertEqual(c["one_line_registry"], "tickets and queues")


class Facts(unittest.TestCase):
    def test_kinds_caps_spread(self):
        cfg = {"interface": 2, "entity": 2}
        fs = P.facts_of(INFO, card(), seed=1, cfg=cfg)
        kinds = [f["kind"] for f in fs]
        self.assertEqual(kinds.count("function"), 4)
        ifs = [f for f in fs if f["kind"] == "interface"]
        self.assertEqual(len(ifs), 2)
        self.assertEqual({P.resource_of(f["path"]) for f in ifs}, {"api/blk/tickets", "api/blk/queues"})
        self.assertTrue(all(f["path"].startswith("/") for f in ifs))
        self.assertEqual(kinds.count("entity"), 2)
        self.assertEqual(fs, P.facts_of(INFO, card(), seed=1, cfg=cfg))
        self.assertEqual(len({f["id"] for f in fs}), len(fs))

    def test_spread(self):
        xs = [{"kind": k, "i": i} for i, k in enumerate("aaaabbc")]
        self.assertEqual([x["kind"] for x in P.spread(xs, 5)], list("abcab"))
        self.assertEqual(P.spread(xs, None), xs)

    def test_fact_text(self):
        fs = P.facts_of(INFO, card(), seed=1)
        ent = next(f for f in fs if f["kind"] == "entity" and f["name"] == "blk_tickets")
        self.assertIn("(columns: id, subject)", P.fact_text(ent, "Blocky"))
        self.assertIn("the tickets", P.fact_text(ent, "Blocky"))
        itf = next(f for f in fs if f["kind"] == "interface")
        self.assertIn(f"the method {itf['method']} and the path {itf['path']} exactly as written", P.f2_prompt(itf, INFO, 5))


def reply(pairs):
    return json.dumps({"pairs": [{"question": q, "answer": a} for q, a in pairs]})


class F2(unittest.TestCase):
    CFG5 = dict(P.KCFG["f2"], pairs_per_fact=5, min_pairs=3)     # the checks, apart from the config's counts
    FACT = {"id": "ifx", "kind": "interface", "method": "GET", "path": "/api/blk/queues", "file": "app/queues.ts"}

    def test_checks(self):
        good = "Blocky lists them with GET /api/blk/queues."
        text = reply([("How do I list all the queues?", good),
                      ("How do I list all the queues??", good),                     # same after normalising
                      ("Which endpoint lists queues in Blocky?", "Use GET /api/blk/queues/:id in Blocky."),
                      ("Where can I see every queue we have?", "Use GET /api/blk/queues."),  # id only in the path
                      ("Which call returns Blocky's queues?", "In Blocky, call GET /api/blk/queues."),
                      ("Can I fetch the queue list from Blocky?", "Yes: Blocky has GET /api/blk/queues."),
                      ("Hi?", good)])
        pairs, why, drop = P.check_pairs(text, self.FACT, INFO, self.CFG5)
        self.assertIsNone(why)
        self.assertEqual(len(pairs), 4)
        self.assertEqual(drop["duplicate_question"], 1)
        self.assertEqual(drop["block_not_named"], 1)
        self.assertEqual(drop["length"], 1)
        self.assertEqual(drop["interface_not_exact"], 0)          # /api/blk/queues is inside /api/blk/queues/:id
        wrong_method = reply([("How do I list all the queues?", "Blocky: POST /api/blk/queues.")] * 3)
        self.assertEqual(P.check_pairs(wrong_method, self.FACT, INFO, self.CFG5)[1], "too_few_pairs")
        self.assertEqual(P.check_pairs(text, self.FACT, INFO, dict(self.CFG5, min_pairs=5))[1], "too_few_pairs")

    def test_names_block(self):
        self.assertTrue(P.names_block("Blocky lists them.", INFO))
        self.assertTrue(P.names_block("The blk block lists them.", INFO))
        self.assertFalse(P.names_block("Call GET /api/blk/queues.", INFO))
        self.assertFalse(P.names_block("Blockyard lists them.", INFO))

    def test_entity_and_cap(self):
        fact = {"id": "en", "kind": "entity", "name": "blk_rules", "columns": [], "purpose": ""}
        n = P.KCFG["f2"]["pairs_per_fact"]
        text = reply([(f"Where are routing rules kept, case {i}?", "Blocky keeps them in blk_rules.") for i in range(n + 3)])
        pairs, why, _ = P.check_pairs(text, fact, INFO)
        self.assertEqual(len(pairs), n)                            # capped at the configured count
        bad = reply([(f"Where are routing rules kept, case {i}?", "Blocky keeps them in a table.") for i in range(n + 3)])
        self.assertEqual(P.check_pairs(bad, fact, INFO)[1], "too_few_pairs")


class F10(unittest.TestCase):
    def test_invented_items(self):
        allp = {"/api/blk/tickets/export", "/api/other/queues/archive/x"}       # another block's route counts too
        its = P.invented_items(INFO, allp | {"/api/blk/queues/archive/old"}, in_code={"merge"}, seed=3,
                               cfg=dict(P.KCFG["f10"], invented_interface=10))
        paths = [i["path"] for i in its]
        self.assertTrue(its)
        self.assertNotIn("/api/blk/tickets/export", paths)
        self.assertNotIn("/api/blk/queues/archive", paths)           # a route lies under it
        self.assertFalse(any(p.endswith("/merge") for p in paths))   # the suffix is in the block's code
        self.assertEqual(len({P.resource_of(i["base"]) for i in its}), len(its))   # one per resource
        for i in its:
            self.assertTrue(all(r.split(" ", 1)[1].startswith("/") for r in i["nearest"]))
            self.assertEqual(i["nearest"][0].split(" ", 1)[1], i["base"])             # the base route first
        self.assertEqual(its, P.invented_items(INFO, allp | {"/api/blk/queues/archive/old"}, {"merge"}, 3,
                                               cfg=dict(P.KCFG["f10"], invented_interface=10)))
        one = dict(INFO, interfaces=INFO["interfaces"][:2])
        self.assertEqual(P.invented_items(one, set(), set(), 3), [])

    def test_check_invented(self):
        item = {"kind": "invented_interface", "method": "POST", "path": "/api/blk/queues/sync",
                "nearest": ["GET /api/blk/queues", "DELETE /api/blk/queues/:id"]}
        ok = json.dumps({"question": "How do I call POST /api/blk/queues/sync to sync queues?",
                         "answer": "Blocky has no such interface; the closest is GET /api/blk/queues."})
        self.assertIsNotNone(P.check_f10(ok, item, INFO)[0])
        yes = json.dumps({"question": "How do I call POST /api/blk/queues/sync?",
                          "answer": "Blocky supports it: call it after GET /api/blk/queues."})
        self.assertEqual(P.check_f10(yes, item, INFO)[1], "no_denial")
        nothing_real = json.dumps({"question": "How do I call POST /api/blk/queues/sync?",
                                   "answer": "Blocky has no such interface at all."})
        self.assertEqual(P.check_f10(nothing_real, item, INFO)[1], "no_real_interface")

    def test_check_clarify(self):
        item = {"kind": "clarify", "functions": ["create tickets"]}
        ok = json.dumps({"question": "Set up ticket intake for our shop please",
                         "answer": "How many people answer tickets today? It decides how queues are split."})
        self.assertIsNotNone(P.check_f10(ok, item, INFO)[0])
        no_q = json.dumps({"question": "Set up ticket intake for our shop please", "answer": "Use Blocky with two queues."})
        self.assertEqual(P.check_f10(no_q, item, INFO)[1], "no_question")
        echo = json.dumps({"question": "Set up ticket intake for our shop please",
                           "answer": "Which tool do you use now? I recommend nothing yet."})
        self.assertEqual(P.check_f10(echo, item, INFO)[1], "echoes_prompt")
        nested = json.dumps({"question": "Set up ticket intake for our shop please", "answer": {"response": "Which?"}})
        self.assertEqual(P.check_f10(nested, item, INFO)[1], "not_text")
        version = json.dumps({"question": "Set up ticket intake for our shop please",
                              "answer": "Which version of Blocky are you running? Older ones route differently."})
        self.assertEqual(P.check_f10(version, item, INFO)[1], "asks_version")
        self.assertEqual(len(P.clarify_items(INFO, card(), 1)), P.KCFG["f10"]["clarify"])
        self.assertEqual(P.clarify_items(INFO, {"functions": []}, 1), [])


class Rows(unittest.TestCase):
    def test_row_is_trained_as_chat(self):
        row = P.chat_row("blk", "F2", "ifx", 0, {"question": "Which block lists queues?", "answer": "Blocky."},
                         "catalogue question (interface)", {"stage": "P5 F2"})
        self.assertEqual(row["messages"][-1], {"role": "assistant", "content": "Blocky."})
        self.assertEqual(row["split"], "train")
        sel = FM.select_rows(["F2"], rows=[row], near_dups=set())
        self.assertEqual(len(sel.rows), 1)
        self.assertEqual(FM.expert_group(row), "knowledge")
        held = sorted(FM.heldout_blocks())[0]
        sel = FM.select_rows(["F2"], rows=[dict(row, block=held)], near_dups=set())
        self.assertEqual(sel.rows, [])                       # a held-out block's row would be refused

    def test_prompt_version(self):
        v = P.prompt_version()
        self.assertEqual(len(v), 12)
        self.assertEqual(v, P.prompt_version())
        self.assertEqual(len(P.protocol_version()), 12)
        self.assertNotEqual(P.protocol_version(), v)


class Loop(unittest.TestCase):
    def test_retries_resume_and_counts(self):
        items = [{"key": "a"}, {"key": "b"}, {"key": "c"}]
        sent = []

        def gen(prompts, seed):
            out = []
            for p in prompts:
                sent.append((p.key, p.greedy))
                n = sum(1 for k, _ in sent if k == p.key)
                text = {"a": '{"v": 1}', "b": '{"v": 2}' if n == 2 else "no", "c": "never"}[p.key]
                out.append({"text": text, "n_tokens": 5, "finish": "stop"})
            return out

        def check(it, text):
            obj = P.parse_json(text)
            return (obj, None) if obj else (None, "no_json")
        with tempfile.TemporaryDirectory() as d:
            raw = Path(d) / "raw_x.jsonl"
            job = P.run_items(items, lambda it: it["key"], check, gen, raw, system="s", max_tokens=10, attempts=3,
                              greedy_first=True, chunk=2, stage="x")
            self.assertEqual(job["prompts"], 1 + 2 + 3)
            self.assertEqual([g for k, g in sent if k == "c"], [True, False, False])
            o = P.outcomes(raw)
            self.assertEqual(o["a"], ({"v": 1}, 1))
            self.assertEqual(o["b"], ({"v": 2}, 2))
            self.assertEqual(o["c"], (None, 3))
            again = P.run_items(items, lambda it: it["key"], check, gen, raw, system="s", max_tokens=10, attempts=3)
            self.assertEqual(again["prompts"], 0)                        # resumable: nothing is sent again
            c = P.stage_counts(items, raw)
            self.assertEqual((c["accepted"], c["accepted_first_attempt"], c["failed"], c["attempts"]), (2, 1, 1, 6))
            self.assertEqual(c["why_failed_attempts"], {"no_json": 4})
            self.assertTrue(all(r["text"] is not None for r in jl_read(raw)))

    def test_short_reply_list_raises(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):
                P.run_items([{"key": "a"}, {"key": "b"}], lambda it: "p", lambda it, t: (None, "x"),
                            lambda prompts, seed: [{"text": ""}], Path(d) / "raw.jsonl", system="s", max_tokens=5)


if __name__ == "__main__":
    unittest.main()
