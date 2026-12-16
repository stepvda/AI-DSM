"""E8's checkpoint analyses (harness/growth.py; runbook Q98): linear CKA, the layer map for A4, the taps on a tiny
model, the knowledge-capacity probe's draw, scoring and bits, and what the analysis reads (P21, P22).
CPU only, tiny models; no study model is loaded."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

import mlx.core as mx
import numpy as np

mx.set_default_device(mx.cpu)

from harness import growth as G  # noqa: E402


class LinearCKA(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.X = self.rng.normal(size=(300, 12))

    def test_identity_rotation_and_scale(self):
        Q, _ = np.linalg.qr(self.rng.normal(size=(12, 12)))
        self.assertAlmostEqual(G.linear_cka(self.X, self.X), 1.0, places=12)
        self.assertAlmostEqual(G.linear_cka(self.X, 3.7 * self.X @ Q + 5.0), 1.0, places=10)

    def test_independent_is_low_and_symmetric(self):
        Y = self.rng.normal(size=(300, 12))
        v = G.linear_cka(self.X, Y)
        self.assertLess(v, 0.15)
        self.assertAlmostEqual(v, G.linear_cka(Y, self.X), places=12)

    def test_partial_change_lies_between(self):
        Y = self.X + 0.5 * self.rng.normal(size=self.X.shape)
        v = G.linear_cka(self.X, Y)
        self.assertTrue(0.5 < v < 1.0, v)

    def test_needs_same_inputs(self):
        with self.assertRaises(ValueError):
            G.linear_cka(self.X, self.X[:10])


class LayerMap(unittest.TestCase):
    def test_base(self):
        self.assertEqual(G.capture_points(5), [0, 1, 2, 3, 4])
        self.assertEqual(G.below_first_new(5, []), [])

    def test_a4_m1(self):
        """M1's A4 (picks 8, 17, 26, 35 of 36 blocks; inserted at 9, 19, 29, 39 of 40)."""
        pts = G.capture_points(40, [9, 19, 29, 39])
        self.assertEqual(len(pts), 36)
        self.assertEqual(pts[:9], [0, 1, 2, 3, 4, 5, 6, 7, 9])        # layer 8 is read after its inserted block
        self.assertEqual(pts[-1], 39)                                  # top: after the last inserted block
        self.assertEqual(G.below_first_new(40, [9, 19, 29, 39]), list(range(8)))

    def test_summary(self):
        vals = [1.0] * 8 + [0.99] * 27 + [0.93]
        s = G.cka_summary(vals, 40, [9, 19, 29, 39])
        self.assertEqual((s["cka_top"], s["cka_min_below_first_new"], s["layers_below_first_new"]), (0.93, 1.0, 8))
        self.assertTrue(s["identical_below_first_new"])
        self.assertIsNone(G.cka_summary(vals, 36)["cka_min_below_first_new"])


class Taps(unittest.TestCase):
    """The taps on a tiny OLMo 2: the base model against itself, and against an A4 expansion whose inserted blocks
    are then changed: layers below the first inserted block stay identical, later ones move."""

    @classmethod
    def setUpClass(cls):
        from harness.tests.test_train_cpu import synthetic_rows
        from harness.tests.tiny_models import load_tiny
        cls.load = staticmethod(lambda: load_tiny("olmo2"))
        _, cls.tok = cls.load()
        _, general, _ = synthetic_rows()
        cfg = dict(G.CKA, rows=12, per_row=4, skip_first=2, max_tokens=64)
        cls.sample, cls.sha = G.token_sample("m0", cls.tok, general_rows=general, cfg=cfg)

    def test_sample_is_fixed(self):
        from harness.tests.test_train_cpu import synthetic_rows
        _, general, _ = synthetic_rows()
        cfg = dict(G.CKA, rows=12, per_row=4, skip_first=2, max_tokens=64)
        again, sha = G.token_sample("m0", self.tok, general_rows=general, cfg=cfg)
        self.assertEqual(sha, self.sha)
        self.assertTrue(all(min(p) >= 2 and len(p) <= 4 for _, _, p in self.sample))

    def test_identical_model_gives_one(self):
        from harness import arms
        model, _ = self.load()
        n = len(arms.layers_of(model))
        a = G.features(model, self.sample, G.capture_points(n))
        b = G.features(model, self.sample, G.capture_points(n))
        self.assertEqual(a.shape[0], n)
        for v in G.cka_by_layer(a, b):
            self.assertAlmostEqual(v, 1.0, places=6)

    def test_a4_below_first_new_identical(self):
        from harness import arms
        base, _ = self.load()
        n0 = len(arms.layers_of(base))
        anchor = G.features(base, self.sample, G.capture_points(n0))
        model, _ = self.load()
        picks, positions, _ = arms.insert_blocks(model, k=1)
        n = len(arms.layers_of(model))
        pts = G.capture_points(n, positions)
        same = G.cka_by_layer(anchor, G.features(model, self.sample, pts))
        for v in same:                                              # identity-initialised: nothing moved yet
            self.assertAlmostEqual(v, 1.0, places=4)
        new = arms.layers_of(model)[positions[0]]
        for name, m in new.named_modules():                         # make the inserted block do something
            if hasattr(m, "weight") and getattr(m, "weight").ndim >= 1 and "norm" in name:
                m.weight = mx.ones_like(m.weight) * 3.0
        vals = G.cka_by_layer(anchor, G.features(model, self.sample, pts))
        s = G.cka_summary(vals, n, positions)
        self.assertEqual(s["layers_below_first_new"], picks[0])
        self.assertEqual(s["cka_min_below_first_new"], 1.0)
        self.assertLess(min(vals[picks[0]:]), 0.9999)
        self.assertEqual(len(arms.layers_of(model)), n)               # the taps were removed


def registry(path):
    con = sqlite3.connect(path)
    con.executescript("""
        create table blocks(id text primary key, name text, one_line text, repo text, split text, shared int, card_json text);
        create table interfaces(block text, method text, path text, file text, repo text, prefix_resolved int default 0);
        create table entities(name text, block text, file text, repo text, op text, columns_json text);
        create table meta(key text, value text);""")
    for b, split in (("ovm-alpha", "train"), ("ovm-beta", "train"), ("pub-gamma", "train"), ("tktr", "heldout")):
        con.execute("insert into blocks values (?, ?, '', 'r', ?, 0, null)", (b, b, split))
    rows = [("invoices", "ovm-alpha"), ("ledgers", "ovm-alpha"), ("alpha_settings", "ovm-alpha"),
            ("shared_name", "ovm-alpha"), ("shared_name", "ovm-beta"), ("tickets", "tktr"), ("shifts", "ovm-beta"),
            ("rotas", "ovm-beta"), ("crm_leads", "pub-gamma")]
    con.executemany("insert into entities values (?, ?, 'f', 'r', 'create', '[]')", rows)
    con.executemany("insert into interfaces values (?, ?, ?, 'f', 'r', 1)",
                    [("ovm-alpha", "get", "/api/invoices"), ("ovm-beta", "post", "/api/shifts"),
                     ("ovm-beta", "get", "/api/beta/status"), ("tktr", "get", "/api/tickets")])
    con.execute("insert into meta values ('built', 'test')")
    con.commit()
    return con


class Probe(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.con = registry(Path(self.d.name) / "r.sqlite")

    def tearDown(self):
        self.con.close()
        self.d.cleanup()

    def test_eligible_facts(self):
        f = G.eligible_facts(self.con, ["ovm-alpha", "ovm-beta", "pub-gamma"])
        tables = dict(f["table"])
        self.assertNotIn("shared_name", tables)                     # two owners
        self.assertNotIn("tickets", tables)                         # a held-out block's
        self.assertNotIn("alpha_settings", tables)                  # names its owner
        self.assertEqual(tables["invoices"], "ovm-alpha")
        self.assertEqual(dict(f["route"]), {"GET /api/invoices": "ovm-alpha", "POST /api/shifts": "ovm-beta"})

    def test_draw_is_seeded_and_spread(self):
        f = G.eligible_facts(self.con, ["ovm-alpha", "ovm-beta", "pub-gamma"])
        cfg = dict(G.PROBE, kinds={"table": 3, "route": 2})
        a, b = G.draw_items(f, cfg), G.draw_items(f, cfg)
        self.assertEqual(a, b)
        self.assertEqual(len({i["answer"] for i in a if i["kind"] == "table"}), 3)   # one per block first
        self.assertEqual(sum(1 for i in a if i["kind"] == "route"), 2)

    def test_bits(self):
        self.assertAlmostEqual(G.bits_of([0.0] * 8, 3), 0.0, places=9)             # uniform: nothing known
        self.assertAlmostEqual(G.bits_of([0.0] + [-1e4] * 7, 0), 3.0, places=6)    # certain and right: log2 8
        self.assertLess(G.bits_of([0.0] + [-1e4] * 7, 1), -100)                    # certain and wrong

    def test_prompt_and_stored(self):
        p = G.prompt_of({"kind": "route", "name": "GET /api/x"})
        self.assertTrue(p.endswith('The HTTP route "GET /api/x" belongs to the block "'))
        s = G.stored({"bits": 300.0, "n": 500}, {"bits": 100.0, "n": 500}, 2000, 1_000_000)
        self.assertEqual((s["probe_bits_gained"], s["catalogue_bits"], s["capacity_bits"]), (200.0, 800.0, 2e6))
        self.assertAlmostEqual(s["share_of_capacity"], 4e-4)

    def test_scoring_on_a_tiny_model(self):
        from harness.tests.tiny_models import load_tiny
        model, tok = load_tiny("olmo2")
        items = [{"id": "KP-table-001", "kind": "table", "name": "invoices", "answer": "ovm-alpha"},
                 {"id": "KP-route-001", "kind": "route", "name": "POST /api/shifts", "answer": "ovm-beta"}]
        cands = ["ovm-alpha", "ovm-beta", "pub-gamma"]
        lp = G.candidate_logps(model, tok, G.prompt_of(items[0]), cands, chunk=2)
        self.assertEqual(len(lp), 3)
        self.assertTrue(all(np.isfinite(lp)) and all(x < 0 for x in lp))
        rows = G.score_probe(model, tok, items, cands)
        self.assertEqual([r["id"] for r in rows], ["KP-table-001", "KP-route-001"])
        for r in rows:
            self.assertTrue(1 <= r["rank"] <= 3 and np.isfinite(r["bits"]) and np.isfinite(r["bits_raw"]))
        s = G.probe_summary(rows)
        self.assertEqual((s["n"], set(s["by_kind"])), (2, {"table", "route"}))


class Analysis(unittest.TestCase):
    """What harness/analysis.py reads for P21 and P22."""

    def test_e8_growth_fields(self):
        from types import SimpleNamespace
        from harness import analysis as A
        seeds = A.planned_seeds("m1a", "A4")
        T = SimpleNamespace(growth_cka={}, growth_probe={})
        out = A.e8_growth(T, "m1a", "A4")
        self.assertIsNone(out["cka_top"]["value"])
        self.assertIn("pending", out["knowledge_share_of_capacity"]["status"])
        for i, s in enumerate(seeds):
            k = f"E4-m1a-A4-s{s}-p100"
            T.growth_cka[k] = {"cka_top": 0.9 + 0.02 * i, "cka_min_below_first_new": 1.0}
            T.growth_probe[k] = {"stored": {"catalogue_bits": 1000.0, "probe_bits_gained": 250.0,
                                            "share_of_capacity": 1e-5}}
        out = A.e8_growth(T, "m1a", "A4")
        self.assertAlmostEqual(out["cka_top"]["value"], 0.9 + 0.01 * (len(seeds) - 1))
        self.assertEqual(out["cka_min_below_first_new"]["value"], 1.0)
        self.assertAlmostEqual(out["knowledge_share_of_capacity"]["value"], 1e-5)

    def test_predictions_p21_p22_computable(self):
        import yaml
        from harness.common import KIT
        P = {p["id"]: p for p in yaml.safe_load((KIT / "config" / "predictions.yaml").read_text())["predictions"]}
        for pid in ("P21", "P22"):
            self.assertTrue(all(c.get("computable", True) for c in P[pid]["claims"]), pid)
        fields = {c["q"]["field"] for c in P["P21"]["claims"]}
        self.assertEqual(fields, {"cka_top", "cka_min_below_first_new"})


if __name__ == "__main__":
    unittest.main()
