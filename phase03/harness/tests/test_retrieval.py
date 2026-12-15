"""CPU tests of the E5 retrieval (harness/retrieval.py) and of SB-Bench's run modes retrieval and hybrid: synthetic
pieces of fictional blocks only, written to a temporary folder. No model, no training data, nothing in the work root.

    ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_retrieval -v
"""
import hashlib
import importlib.util
import json
import math
import re
import sqlite3
import tempfile
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

from harness import retrieval as R
from harness import sbbench as sb

KIT = Path(__file__).resolve().parents[2]

# ============================================================================================ synthetic pieces

FAMILY_DIRS = {"S01": "S01_fdd", "S07": "S07_block_code", "S09": "S09_worked_builds"}
PIECES = [   # block, family, kind, split, path, text
    ("pub-alpha", "S07", "code", "train", "src/booking.ts",
     "export class BookingController {\n  rescheduleBooking(bookingId, newStart) {\n    return this.repo.move(bookingId, "
     "newStart);\n  }\n}\n"),
    ("pub-alpha", "S01", "doc", "train", "README.md",
     "Customers book a room online. Staff see every booking in the calendar and can move it."),
    ("pub-beta", "S07", "code", "train", "billing/reminders.py",
     "def send_invoice_reminder(invoice):\n    if invoice.is_overdue():\n        dunning.queue(invoice.customer_id)\n"),
    ("pub-beta", "S01", "doc", "train", "docs/invoices.md",
     "Invoices are numbered per year. A payment marks an invoice as paid; overdue invoices get a reminder."),
    ("pub-gamma", "S07", "code", "heldout", "app/tickets.rb",
     "def escalate_ticket(ticket)\n  ticket.priority = :urgent\n  HelpdeskMailer.escalation(ticket).deliver\nend\n"),
    ("pub-gamma", "S01", "doc", "heldout", "guide.md",
     "The helpdesk groups tickets in queues. An agent can escalate a ticket to a supervisor."),
    ("pub-delta", "S09", "change request and patch", "train", "commit 0001",
     "Add a CSV export of contacts to a spreadsheet; the export keeps the custom fields of every contact."),
]


def piece_rows():
    rows = []
    for i, (block, fam, kind, split, path, text) in enumerate(PIECES):
        header = f"<<block: {block.removeprefix('pub-').title()} (fictional) | path: {path} | kind: {kind}>>"
        rows.append({"id": f"{block}:{fam}:{i:012x}", "block": block, "family": fam, "format": "F1", "kind": kind,
                     "source": {"repo": "fictional", "path": path}, "header": header, "text": text,
                     "tokens": max(1, len(header + text) // 4), "derived": False, "split": split,
                     "sha256": hashlib.sha256(text.encode()).hexdigest()})
    return rows


def write_source(root, rows=None):
    root = Path(root)
    by = {}
    for r in rows or piece_rows():
        by.setdefault((r["block"], r["family"]), []).append(r)
    for (block, fam), rs in sorted(by.items()):
        d = root / block / FAMILY_DIRS[fam]
        d.mkdir(parents=True, exist_ok=True)
        (d / "chunks.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs), encoding="utf-8")
    (root / "_meta").mkdir(exist_ok=True)
    (root / "_meta" / "decontaminated.jsonl").write_text("", encoding="utf-8")   # not a chunk file: never indexed
    return root


class TmpIndex:
    """A source folder of synthetic pieces and an index root, in a temporary folder."""

    def __init__(self, rows=None, **build):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.src = write_source(base / "src", rows)
        self.root = base / "idx"
        self.man = R.build_index(source=self.src, root=self.root, **build)
        self.ix = R.Index(self.man["path"])

    def close(self):
        self.tmp.cleanup()


def by_id():
    return {r["id"]: r for r in piece_rows()}


# ============================================================================================ terms

class TestTokenizer(unittest.TestCase):
    def test_camel_and_snake(self):
        tok = R.Tokenizer()
        self.assertEqual(tok("rescheduleBooking"), ["reschedule", "booking", "reschedulebooking"])
        self.assertEqual(tok("reschedule_booking"), tok("rescheduleBooking"))
        self.assertEqual(tok("RescheduleBooking"), tok("rescheduleBooking"))
        self.assertEqual(tok("HTTPServer"), ["http", "server", "httpserver"])
        self.assertEqual(tok("parseJSONResponse"), ["parse", "json", "response", "parsejsonresponse"])
        self.assertEqual(tok("send_invoice_reminder()"), ["send", "invoice", "reminder", "sendinvoicereminder"])
        self.assertEqual(tok("__init__"), ["init"])

    def test_business_words(self):
        tok = R.Tokenizer()
        self.assertEqual(tok("The customers of a shop ring to rebook"), ["customer", "shop", "ring", "rebook"])
        self.assertEqual(tok("entries status class analysis"), ["entry", "status", "class", "analysis"])
        self.assertEqual(tok("Réservation des clients"), ["réservation", "des", "client"])
        self.assertEqual(tok("x y " + "a" * 41), [])                  # too short, too long
        plain = R.Tokenizer(stopwords=False, fold_plurals=False, compounds=False)
        self.assertEqual(plain("the getInvoices"), ["the", "get", "invoices"])


# ============================================================================================ BM25

def reference_bm25(doc_terms, query_terms, k1, b):
    """A direct transcription of the formula, to check the index against."""
    n = len(doc_terms)
    avgdl = sum(map(len, doc_terms)) / n
    df = Counter(t for d in doc_terms for t in set(d))
    out = []
    for d in doc_terms:
        tf = Counter(d)
        s = 0.0
        for t in query_terms:
            if tf[t]:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                s += idf * tf[t] * (k1 + 1) / (tf[t] + k1 * (1 - b + b * len(d) / avgdl))
        out.append(s)
    return out


class TestBM25(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TmpIndex()
        cls.r = R.Retriever(cls.t.ix)

    @classmethod
    def tearDownClass(cls):
        cls.t.close()

    def top(self, q, k=3):
        return [p["id"] for p in self.r.retrieve(q, k=k)]

    def test_ranking_sanity(self):
        ids = by_id()
        self.assertEqual(ids[self.top("how do I reschedule a booking?")[0]]["source"]["path"], "src/booking.ts")
        self.assertEqual(ids[self.top("send a reminder for an overdue invoice")[0]]["source"]["path"],
                         "billing/reminders.py")
        self.assertEqual(ids[self.top("escalate a helpdesk ticket")[0]]["block"], "pub-gamma")
        self.assertEqual(self.top("zebra quokka"), [])
        self.assertEqual(self.top(""), [])

    def test_code_words_meet_business_words(self):
        # "rescheduleBooking" in the code is found by plain words, and by the snake_case spelling of the identifier
        top = self.r.retrieve("reschedule_booking", k=1)[0]
        self.assertEqual((top["block"], top["family"], top["kind"]), ("pub-alpha", "S07", "code"))
        self.assertEqual(self.r.retrieve("invoices reminders", k=1)[0]["path"], "billing/reminders.py")

    def test_scores_match_the_formula(self):
        tok = self.t.ix.tokenizer
        rows = by_id()
        docs = [tok(f"{rows[d['id']]['block']}\n{rows[d['id']]['header']}\n{rows[d['id']]['text']}")
                for d in self.t.ix.docs]                         # in index order (sorted chunk files)
        for q in ("invoice reminder overdue", "booking booking calendar", "ticket escalate supervisor queue"):
            got = self.t.ix.bm25(tok(q), 1.2, 0.75)
            want = reference_bm25(docs, tok(q), 1.2, 0.75)
            np.testing.assert_allclose(got, want, rtol=1e-12, atol=1e-12)

    def test_result_fields(self):
        p = self.r.retrieve("invoice payment", k=1)[0]
        row = by_id()[p["id"]]
        self.assertEqual((p["block"], p["family"], p["header"], p["text"]),
                         (row["block"], row["family"], row["header"], row["text"]))
        self.assertEqual((p["rank"], p["bm25_rank"], p["dense_rank"], p["truncated"]), (1, 1, None, False))
        self.assertEqual(set(R.piece_meta(p)), set(R.META_KEYS))
        self.assertNotIn("text", R.piece_meta(p))


# ============================================================================================ fusion

class Toy:
    """A fictional embedder: one axis per topic word, plus a query prefix as real embedding models use."""
    name = "toy-embedder"
    AXES = ("booking", "invoice", "ticket", "contact")

    def __init__(self):
        self.queries = []

    def _vec(self, t):
        t = t.lower()
        return [t.count(a) + 0.01 * (i + 1) for i, a in enumerate(self.AXES)]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_queries(self, texts):
        self.queries += texts
        return [self._vec(t) for t in texts]


class TestFusion(unittest.TestCase):
    def test_rrf_order(self):
        order, score = R.rrf([[1, 2, 3], [3, 1, 4]], k=60)
        self.assertEqual(order, [1, 3, 2, 4])
        self.assertAlmostEqual(score[1], 1 / 61 + 1 / 62)
        self.assertAlmostEqual(score[4], 1 / 63)
        self.assertEqual(R.rrf([[5], [6]])[0], [5, 6])           # a tie: the same best rank, then the lower number
        self.assertEqual(R.rrf([[6], [5]])[0], [5, 6])
        self.assertEqual(R.rrf([[1, 2, 3], [3, 2, 1]], depth=1)[0], [1, 3])
        self.assertEqual(R.rrf([np.array([2, 0]), np.array([0])])[0], [0, 2])

    def test_dense_fusion(self):
        t = TmpIndex()
        try:
            toy = Toy()
            with self.assertRaises(ValueError):                  # no stored vectors yet
                R.Retriever(t.ix, embedder=toy)
            vecs = t.ix.embed(toy)
            self.assertEqual(vecs.shape, (len(PIECES), 4))
            sha = R._sha_file(t.ix.dense_path(toy.name))
            t.ix.embed(toy)                                       # kept, not recomputed or overwritten
            self.assertEqual(R._sha_file(t.ix.dense_path(toy.name)), sha)
            r = R.Retriever(R.Index(t.man["path"]), embedder=toy, depth=5)
            q = "customers want to change the time of a booking"
            hits = r.search(q, k=10)
            bm = R._rank(r.index.bm25(r.index.tokenizer(q), r.k1, r.b), 5)
            sims = r.vecs @ R.embed_texts(Toy(), [q], "query")[0]
            dense = R._rank(sims.astype(np.float64), 5, positive=False)
            self.assertEqual([d for d, _ in hits], R.rrf([bm, dense], 60)[0])
            self.assertEqual(toy.queries, [q])                    # the query side of the embedder was used
            top = r.retrieve(q, k=2)
            self.assertIsNotNone(top[0]["dense_rank"])
            self.assertIsNotNone(top[0]["fused"])
            self.assertEqual(r.describe()["fusion"], "rrf")
            with self.assertRaises(ValueError):
                R.embedder_name(lambda texts: [[1.0]] * len(texts))
        finally:
            t.close()


# ============================================================================================ determinism, save and load

class TestDeterminismAndStorage(unittest.TestCase):
    def test_two_builds_are_identical(self):
        a, b = TmpIndex(), TmpIndex()
        try:
            self.assertEqual(Path(a.man["path"]).name, Path(b.man["path"]).name)
            self.assertEqual(a.man["outputs"], b.man["outputs"])
            for f in R.INDEX_FILES:
                self.assertEqual((Path(a.man["path"]) / f).read_bytes(), (Path(b.man["path"]) / f).read_bytes(), f)
            ra, rb = R.Retriever(a.ix), R.Retriever(b.ix)
            for q in ("booking calendar", "invoice", "ticket queue agent", "contact export"):
                self.assertEqual(ra.retrieve(q), rb.retrieve(q))
                self.assertEqual(ra.retrieve(q), ra.retrieve(q))
            again = R.build_index(source=a.src, root=a.root)       # the same files and settings: not rebuilt
            self.assertFalse(again["built"])
            self.assertEqual(again["path"], a.man["path"])
        finally:
            a.close()
            b.close()

    def test_round_trip_and_manifest(self):
        t = TmpIndex()
        try:
            m = t.man
            files = sorted(t.src.glob("*/S*/chunks.jsonl"))
            self.assertEqual(m["files"], [[str(p.relative_to(t.src)), R._sha_file(p)] for p in files])
            self.assertEqual(m["counts"]["pieces"], len(PIECES))
            self.assertEqual(m["counts"]["blocks"], 4)
            self.assertEqual((m["counts"]["heldout_blocks"], m["counts"]["heldout_pieces"]), (1, 2))
            self.assertTrue(Path(m["path"]).name.startswith("all-"))
            self.assertEqual(R.find_index(source=t.src, root=t.root), Path(m["path"]))
            loaded = R.Retriever.load(source=t.src, root=t.root)
            self.assertEqual(loaded.retrieve("invoice"), R.Retriever(t.ix).retrieve("invoice"))
            self.assertEqual(R.retrieve("invoice", k=2, retriever=loaded),
                             R.Retriever(t.ix).retrieve("invoice", k=2))
            # a changed chunk file: the stored index refuses to load, and no index matches the new files
            f = files[0]
            f.write_text(f.read_text(encoding="utf-8") + "\n", encoding="utf-8")
            with self.assertRaises(R.StaleIndex):
                R.Index(m["path"])
            with self.assertRaises(FileNotFoundError):
                R.find_index(source=t.src, root=t.root)
        finally:
            t.close()

    def test_heldout_exclusion(self):
        on, off = TmpIndex(), TmpIndex(include_heldout=False)
        try:
            self.assertTrue(Path(off.man["path"]).name.startswith("noheldout-"))
            self.assertEqual(off.man["counts"]["left_out"], {"heldout": 2})
            self.assertEqual({d["split"] for d in off.ix.docs}, {"train"})
            self.assertNotIn("pub-gamma", off.man["blocks"])
            q = "escalate a helpdesk ticket"
            self.assertEqual(R.Retriever(on.ix).retrieve(q, k=1)[0]["block"], "pub-gamma")
            self.assertFalse(any(p["block"] == "pub-gamma" or p["split"] == "heldout"
                                 for p in R.Retriever(off.ix).retrieve(q, k=10)))
            self.assertEqual(R.find_index(include_heldout=False, source=off.src, root=off.root),
                             Path(off.man["path"]))
            fam = TmpIndex(families=["S07"])
            try:
                self.assertEqual({d["family"] for d in fam.ix.docs}, {"S07"})
            finally:
                fam.close()
        finally:
            on.close()
            off.close()


# ============================================================================================ budget

def long_piece(i, chars):
    line = f"line {i} of a long fictional piece about bookings and invoices\n"
    return {"rank": i, "id": f"pub-alpha:S07:{i:012x}", "block": "pub-alpha", "family": "S07", "kind": "code",
            "split": "train", "header": f"<<block: Alpha | path: f{i}.ts>>", "text": (line * (chars // len(line) + 1))[:chars]}


class TestBudget(unittest.TestCase):
    def test_no_budget_keeps_all(self):
        ps = [long_piece(i, 400) for i in range(1, 9)]
        out = R.fit_budget(ps, None)
        self.assertEqual([p["rank"] for p in out], list(range(1, 9)))
        self.assertFalse(any(p["truncated"] for p in out))

    def test_rank_fit(self):
        ps = [long_piece(i, 2000) for i in range(1, 9)]        # about 500 tokens each
        for budget in (300, 1200, 1700, 2500):
            out = R.fit_budget(ps, budget, fit="rank")
            self.assertLessEqual(R.est_tokens(R.render_context(out)), budget, budget)
            self.assertEqual([p["rank"] for p in out], list(range(1, len(out) + 1)))   # rank order kept
            self.assertTrue(out[-1]["truncated"])
            self.assertTrue(out[-1]["text"].endswith(R.CUT_NOTE))
            self.assertFalse(any(p["truncated"] for p in out[:-1]))
        self.assertEqual(len(R.fit_budget(ps, 1200, fit="rank")), 3)            # two whole pieces, the third cut

    def test_share_fit(self):
        self.assertEqual(R.CFG["budget_fit"], "share")                         # the default
        ps = [long_piece(i, 2000) for i in range(1, 9)]
        for budget in (300, 1200, 1700, 2500):
            out = R.fit_budget(ps, budget)
            self.assertLessEqual(R.est_tokens(R.render_context(out)), budget, budget)
            self.assertEqual([p["rank"] for p in out], list(range(1, len(out) + 1)))
            self.assertTrue(all(p["truncated"] and p["text"].endswith(R.CUT_NOTE) for p in out))
            self.assertGreater(R.est_tokens(R.render_context(out)), budget - 8 * 30)   # the budget is used
        self.assertEqual(len(R.fit_budget(ps, 1200)), 8)                       # all eight, each cut to its share
        self.assertEqual(len(R.fit_budget(ps, 300)), 4)                        # shares >= 64 tokens: four pieces
        # short pieces stay whole; the long ones share what is left equally
        mixed = [long_piece(1, 3000), long_piece(2, 200), long_piece(3, 3000), long_piece(4, 200)]
        out = R.fit_budget(mixed, 800)
        self.assertEqual([p["truncated"] for p in out], [True, False, True, False])
        self.assertLessEqual(abs(out[0]["tokens"] - out[2]["tokens"]), 30)
        self.assertLessEqual(R.est_tokens(R.render_context(out)), 800)
        with self.assertRaises(ValueError):
            R.fit_budget(mixed, 800, fit="greedy")

    def test_too_small_and_exact(self):
        ps = [long_piece(i, 2000) for i in range(1, 4)]
        for fit in ("share", "rank"):
            self.assertEqual(R.fit_budget(ps, 40, fit=fit), [])                # not even min_piece_tokens left
            whole = R.est_tokens(R.CONTEXT_OPEN + "\n" + R.CONTEXT_CLOSE) + \
                sum(R.est_tokens("\n" + R.render_piece(p, i)) for i, p in enumerate(ps, 1))
            out = R.fit_budget(ps, whole, fit=fit)
            self.assertEqual((len(out), any(p["truncated"] for p in out)), (3, False))
            self.assertLessEqual(R.est_tokens(R.render_context(out)), whole)
            out = R.fit_budget(ps, whole - 1, fit=fit)                         # one token short: a piece is cut
            self.assertEqual((len(out), out[-1]["truncated"]), (3, True))
            custom = R.fit_budget(ps, 900, count=lambda s: len(s) // 3 + 1, fit=fit)   # another token counter
            self.assertLessEqual(len(R.render_context(custom)) // 3 + 1, 900)

    def test_retrieve_with_budget(self):
        t = TmpIndex()
        try:
            r = R.Retriever(t.ix)
            full = r.retrieve("booking invoice ticket contact export", k=8)
            cut = r.retrieve("booking invoice ticket contact export", k=8, budget_tokens=150)
            self.assertLess(len(cut), len(full))
            self.assertLessEqual(R.est_tokens(R.render_context(cut)), 150)
            self.assertEqual([p["id"] for p in cut], [p["id"] for p in full[:len(cut)]])
            self.assertEqual(r.retrieve("booking invoice ticket contact export", k=8, budget_tokens=10 ** 6), full)
        finally:
            t.close()


# ============================================================================================ SB-Bench run modes

def tiny_catalogue():
    con = sqlite3.connect(":memory:")
    con.execute("create table blocks(id text primary key, name text, one_line text, shared int)")
    con.executemany("insert into blocks values(?,?,?,?)", [
        ("pub-alpha", "Alpha", "bookings", 0), ("pub-beta", "Beta", "invoices", 0), ("pub-core", "Core", "identity", 1)])
    return sb.Catalogue(con=con)


CAT = tiny_catalogue()
SHEET = {"business": {"name": "Fictional Bakery", "sector_label": "bakery", "size": 5, "where": "Nowhere",
                      "staff": "4 bakers and the owner", "today": "paper", "budget": "small", "languages": "English"},
         "requirements": [{"id": "R1", "text": "Customers order cakes online."},
                          {"id": "R2", "text": "Overdue invoices get a reminder."}],
         "constraints": [{"id": "K1", "text": "Data stays in the EU."}], "traps": []}
ITEMS = {
    "K_mc": {"id": "K-F1", "part": "K", "format": "mc", "question": "Which block books rooms?",
             "options": {"A": "pub-alpha", "B": "pub-beta", "C": "pub-core", "D": "none"}},
    "K_short": {"id": "K-F2", "part": "K", "format": "short", "question": "Which table holds the invoices of pub-beta?"},
    "S": {"id": "S-F1", "part": "S", "sheet": SHEET},
    "C": {"id": "C-F1", "part": "C", "sheet": SHEET, "selection": [{"block": "pub-alpha", "role": "orders"},
                                                                  {"block": "pub-beta", "role": "invoices"}]},
    "V": {"id": "V-F1", "part": "V", "question": "What does a booking tool cost for 5 people?", "unit": "EUR per month"},
}
E_ITEM = {"id": "E-F1", "part": "E", "owner": {"persona": "You are the owner of a fictional bakery.",
                                               "opening": "Hello, I run a bakery and lose orders."}}
# SHA-256 of the prompts of the three old modes for the fixtures above, and of the SB-E builder requests, taken from
# harness/sbbench.py before the modes retrieval and hybrid were added (16 Nov): the old modes must stay byte-identical.
OLD_MODES_SHA = "c2b9e28fe8e8493484369d312588a3c616c14ceef971c77ca2f5aa9c5a048fd1"


def count_chars(msgs, system=None):
    return (sum(len(m["content"]) for m in msgs) + len(system or "")) // 4


def old_modes_fingerprint():
    h = {}
    for name, it in sorted(ITEMS.items()):
        for mode in ("closed", "registry", "frontier"):
            for kw in ({}, {"catalogue": CAT}, {"catalogue": CAT, "budget": 3}, {"public_cards": "CARD TEXT"}):
                s, u = sb.build_prompt(it, mode, **kw)
                h[f"{name}|{mode}|{sorted(kw)}"] = hashlib.sha256(json.dumps([s, u]).encode()).hexdigest()
    seen = []

    def builder(cell, reqs):
        seen.extend((cell, r.key, r.system, r.messages, r.max_tokens) for r in reqs)
        return {r.key: {"text": "Who orders today?" if len(seen) < 2 else 'SHEET: {"requirements": []}',
                        "n_tokens": 4, "finish": "stop"} for r in reqs}

    def owner(cell, reqs):
        seen.extend((cell, r.key, r.system, r.messages, r.max_tokens) for r in reqs)
        return {r.key: {"text": "By phone.", "n_tokens": 3, "finish": "stop"} for r in reqs}
    sb.run_sbe(builder, owner, [E_ITEM], count_chars, 4096, max_turns=3)
    h["E"] = hashlib.sha256(json.dumps(seen).encode()).hexdigest()
    return hashlib.sha256(json.dumps(h, sort_keys=True).encode()).hexdigest()


def recording_gen(text="FINAL: invoices"):
    """gen(cell, reqs) that answers every request with `text` and records (cell, request)."""
    seen = []

    def gen(cell, reqs):
        seen.extend((cell, r) for r in reqs)
        return {r.key: {"text": text, "n_tokens": 3, "finish": "stop"} for r in reqs}
    return gen, seen


class TestRunModes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = TmpIndex()
        cls.r = R.Retriever(cls.t.ix)

    @classmethod
    def tearDownClass(cls):
        cls.t.close()

    def pieces(self, it, k=3):
        return self.r.retrieve(sb.retrieval_query(it), k=k)

    def test_old_modes_unchanged(self):
        self.assertEqual(old_modes_fingerprint(), OLD_MODES_SHA)

    def test_retrieval_prompts(self):
        for name, it in ITEMS.items():
            ps = self.pieces(it)
            self.assertTrue(ps, name)
            s, u = sb.build_prompt(it, "retrieval", catalogue=CAT, retrieved=ps)
            cs, cu = sb.build_prompt(it, "closed", catalogue=CAT)
            self.assertEqual(s, cs, name)                                    # the closed-book system prompt
            self.assertEqual(u, R.render_context(ps) + "\n\n" + cu, name)    # the context block, then the closed prompt
            self.assertTrue(u.startswith(R.CONTEXT_OPEN))
            self.assertIn(R.CONTEXT_CLOSE + "\n\n", u)
            for p in ps:
                self.assertIn(f"--- piece {p['rank']}: block {p['block']} ---\n{p['header']}\n", u)
            self.assertNotIn("FINAL:", u)

    def test_hybrid_prompts(self):
        for name, it in ITEMS.items():
            ps = self.pieces(it)
            s, u = sb.build_prompt(it, "hybrid", catalogue=CAT, budget=4, retrieved=ps)
            rs, ru = sb.build_prompt(it, "registry", catalogue=CAT, budget=4)
            self.assertEqual(s, rs, name)                                    # the registry system prompt and tools
            self.assertIn("TOOL:", s)
            self.assertEqual(u, R.render_context(ps) + "\n\n" + ru, name)
            self.assertIn("Start your answer with FINAL:", u)

    def test_needs_pieces_and_accepts_text(self):
        for mode in sb.RETRIEVAL_MODES:
            with self.assertRaises(ValueError):
                sb.build_prompt(ITEMS["V"], mode)
            self.assertTrue(sb.build_prompt(ITEMS["V"], mode, retrieved="BLOCK")[1].startswith("BLOCK\n\nWhat does"))
            self.assertIn(R.NO_PIECES, sb.build_prompt(ITEMS["V"], mode, retrieved=[])[1])
        with self.assertRaises(ValueError):
            sb.build_prompt(ITEMS["V"], "telepathy")

    def test_queries(self):
        self.assertEqual(sb.retrieval_query(ITEMS["K_mc"]), "Which block books rooms?")       # options left out
        self.assertEqual(sb.retrieval_query(ITEMS["S"]), "Customers order cakes online.\nOverdue invoices get a reminder.")
        self.assertEqual(sb.retrieval_query(ITEMS["C"]).splitlines()[2:], ["pub-alpha: orders", "pub-beta: invoices"])
        self.assertEqual(sb.retrieval_query(ITEMS["V"]), ITEMS["V"]["question"])
        self.assertEqual(sb.retrieval_query(E_ITEM), E_ITEM["owner"]["opening"])

    def test_sbe_context(self):
        ps = self.pieces(E_ITEM)
        seen = []

        def builder(cell, reqs):
            seen.extend(("b", r) for r in reqs)
            return {r.key: {"text": "Who orders today?" if cell == "E-builder-t01" else 'SHEET: {"requirements": []}',
                            "n_tokens": 4, "finish": "stop"} for r in reqs}

        def owner(cell, reqs):
            seen.extend(("o", r) for r in reqs)
            return {r.key: {"text": "By phone.", "n_tokens": 3, "finish": "stop"} for r in reqs}
        rec = sb.run_sbe(builder, owner, [E_ITEM], count_chars, 8192, max_turns=3, retrieved={E_ITEM["id"]: ps})[0]
        self.assertEqual(rec["status"], "sheet")
        b = [r for who, r in seen if who == "b"]
        o = [r for who, r in seen if who == "o"]
        self.assertEqual(len(b), 2)
        for r in b:                                              # every builder turn opens with the same block
            self.assertEqual(r.messages[0]["content"], R.render_context(ps) + "\n\n" + E_ITEM["owner"]["opening"])
            self.assertEqual(r.system, sb.BUILDER_E_SYSTEM.format(max_turns=3))
        self.assertTrue(o)
        self.assertFalse(any(R.CONTEXT_OPEN in m["content"] for r in o for m in r.messages))   # the owner never sees it


def load_runner():
    spec = importlib.util.spec_from_file_location("_t_e2_sbbench", KIT / "scripts" / "e2_sbbench.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeExecutor:
    def call(self, name, args):
        return {"ok": True}

    def render(self, name, res):
        return f"RESULT {name}: " + json.dumps(res)


class TestRunner(unittest.TestCase):
    """scripts/e2_sbbench.py's part runners with a recording generator (no model)."""

    @classmethod
    def setUpClass(cls):
        cls.e2 = load_runner()
        cls.t = TmpIndex()
        cls.r = R.Retriever(cls.t.ix)

    @classmethod
    def tearDownClass(cls):
        cls.t.close()

    def test_cli_modes(self):
        self.assertEqual(self.e2.MODES, ["closed", "registry", "frontier", "retrieval", "hybrid",
                                         "stale"])                 # stale: E5 set-up 5 (17 Nov)

    def test_closed_and_retrieval_parts(self):
        it = ITEMS["K_short"]
        ps = self.r.retrieve(sb.retrieval_query(it), k=2)
        gen, seen = recording_gen("invoices")
        res = self.e2.closed_part("K", [it], gen, count_chars, 4096, CAT, mode="retrieval", retrieved={it["id"]: ps})
        self.assertEqual(res[it["id"]]["status"], "final")
        (cell, req), = seen
        self.assertEqual(cell, "K-retrieval")
        self.assertEqual((req.system, req.messages[0]["content"]),
                         sb.build_prompt(it, "retrieval", catalogue=CAT, retrieved=ps))
        gen, seen = recording_gen("invoices")
        self.e2.closed_part("K", [it], gen, count_chars, 4096, CAT)              # the old call, unchanged
        (cell, req), = seen
        self.assertEqual((cell, req.messages[0]["content"]), ("K-closed", sb.build_prompt(it, "closed", catalogue=CAT)[1]))

    def test_registry_and_hybrid_parts(self):
        it = ITEMS["K_short"]
        ps = self.r.retrieve(sb.retrieval_query(it), k=2)
        gen, seen = recording_gen()
        res = self.e2.registry_part("K", [it], gen, count_chars, 8192, CAT, FakeExecutor(), mode="hybrid",
                                    retrieved={it["id"]: ps})
        self.assertEqual((res[it["id"]]["status"], res[it["id"]]["answer"]), ("final", "invoices"))
        (cell, req), = seen
        self.assertEqual(cell, "K-hybrid-s00")
        self.assertTrue(req.messages[0]["content"].startswith(R.CONTEXT_OPEN))
        gen, seen = recording_gen()
        self.e2.registry_part("K", [it], gen, count_chars, 8192, CAT, FakeExecutor())
        (cell, req), = seen
        self.assertEqual(cell, "K-registry-s00")
        self.assertEqual(req.messages[0]["content"], sb.build_prompt(it, "registry", catalogue=CAT,
                                                                     budget=sb.CFG["parts"]["K"]["step_budget"])[1])

    def test_retrieval_summary(self):
        items = [dict(ITEMS["K_short"], id="K-a", split="trained", block="pub-beta"),
                 dict(ITEMS["K_short"], id="K-b", split="heldout", block="pub-gamma")]
        ret = {"K-a": [{"block": "pub-beta", "split": "train", "tokens": 100, "truncated": False}],
               "K-b": [{"block": "pub-alpha", "split": "train", "tokens": 50, "truncated": False},
                       {"block": "pub-gamma", "split": "heldout", "tokens": 30, "truncated": True}]}
        s = self.e2.retrieval_summary(items, ret)
        self.assertEqual((s["pieces_mean"], s["context_tokens_mean"], s["items_with_a_cut_piece"]), (1.5, 90.0, 1))
        self.assertAlmostEqual(s["cut_piece_share"], round(1 / 3, 4))
        self.assertEqual((s["item_block_in_context"], s["item_block_in_context_by_split"]),
                         (1.0, {"heldout": 1.0, "trained": 1.0}))
        self.assertAlmostEqual(s["heldout_piece_share"], round(1 / 3, 4))


class TestGitHygiene(unittest.TestCase):
    def test_new_files_hold_no_private_block_id(self):
        if not sb.REGISTRY.exists():
            raise unittest.SkipTest("registry not built")
        cat = sb.Catalogue()
        held = set(sb.CFG["heldout_blocks"])
        private = [b for b in cat.blocks if not b.startswith("pub-") and ("-" in b or b in held or len(b) > 8)]
        rx = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, private)) + r")(?![\w-])")
        for rel in ("harness/retrieval.py", "scripts/retrieval_build.py", "harness/tests/test_retrieval.py",
                    "config/retrieval.yaml"):
            self.assertEqual(set(rx.findall((KIT / rel).read_text(encoding="utf-8"))), set(), rel)


if __name__ == "__main__":
    unittest.main()
