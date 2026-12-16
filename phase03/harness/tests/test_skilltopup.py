"""The skill-stage top-up (harness/skilltopup.py; runbook Q96, Q97) and the per-stage sequence length (Q95)."""
import copy
import unittest

from harness import formats as F
from harness import skillgen as G
from harness import skilltopup as TU
from harness.tests.test_skillgen import lib

CFG = {"sheets": {"n": 300}, "top_up": {"max_sheets": 600, "step": 60, "until": {"F4_elicitation": 600}}}


class Upto(unittest.TestCase):
    def test_allowed_values(self):
        self.assertEqual(TU.check_upto(None, CFG), 300)
        for v in (300, 360, 540, 600):
            self.assertEqual(TU.check_upto(v, CFG), v)
        for v in (299, 330, 660, 10):
            with self.assertRaises(ValueError):
                TU.check_upto(v, CFG)

    def test_config_has_the_decided_rule(self):
        t = TU.SCFG["top_up"]
        self.assertEqual((TU.SCFG["sheets"]["n"], t["max_sheets"], t["step"], t["until"]["F4_elicitation"]),
                         (300, 600, 60, 600))


class Next(unittest.TestCase):
    def test_first_sheets_come_first(self):
        self.assertEqual(TU.next_upto(700, 10, CFG)["upto"], 300)

    def test_done_at_target(self):
        r = TU.next_upto(600, 300, CFG)
        self.assertTrue(r["done"])
        self.assertIsNone(r["upto"])

    def test_steps_of_sixty(self):
        self.assertEqual(TU.next_upto(335, 300, CFG)["upto"], 360)
        self.assertEqual(TU.next_upto(400, 360, CFG)["upto"], 420)
        self.assertEqual(TU.next_upto(590, 540, CFG)["upto"], 600)

    def test_cap(self):
        r = TU.next_upto(580, 600, CFG)
        self.assertTrue(r["done"])
        self.assertIn("short of its target by 20", r["reason"])


class Specs(unittest.TestCase):
    def setUp(self):
        self.saved = copy.deepcopy(G.SH["sector_needs"])
        self.lib = lib()

    def tearDown(self):
        G.SH["sector_needs"] = self.saved

    def test_more_specs_keep_the_first(self):
        """The top-up's premise: drawing 600 specs leaves specs 1-300 exactly as drawing 300 does."""
        a = G.sheet_specs(self.lib, {"ovm-x"}, n=300, seed=1)
        b = G.sheet_specs(self.lib, {"ovm-x"}, n=600, seed=1)
        self.assertEqual(a, b[:300])
        self.assertEqual(b[-1]["key"], "SK-600")
        self.assertEqual(len({s["key"] for s in b}), 600)

    def test_base_keys(self):
        b = G.sheet_specs(self.lib, {"ovm-x"}, n=360, seed=1)
        keys = TU.base_keys(b, CFG)
        self.assertEqual(len(keys), 300)
        self.assertIn("SK-300", keys)
        self.assertNotIn("SK-301", keys)


class StageSeq(unittest.TestCase):
    def test_skill_stage_at_4096(self):
        self.assertEqual(F.stage_seq("skill"), (4096, 4))
        self.assertEqual(F.stage_seq("knowledge"), (2048, 8))

    def test_same_positions_per_step(self):
        s, k = F.stage_seq("skill"), F.stage_seq("knowledge")
        self.assertEqual(s[0] * s[1], k[0] * k[1])

    def test_loss_sets_same_rows_in_both_stages(self):
        """Q95: a skill stage with longer sequences measures the knowledge stage's loss-set rows, not a new draw."""
        from harness import train as T
        from harness.tests.test_train_cpu import cfg_for, synthetic_rows
        from harness.tests.tiny_models import load_tiny
        _, tok = load_tiny("olmo2")
        rows, general, selfr = synthetic_rows(n_f1=40)
        lr = {"catalogue": 6, "catalogue_dev": 0, "general": 6}
        saved = F.TCFG["seq_len"]
        F.TCFG["seq_len"] = 64                                  # the knowledge stage's length in this test
        try:
            plans = {}
            for stage, L in (("knowledge", 64), ("skill", 256)):
                c = cfg_for("A3", stage=stage, seq_len=L, loss_rows=lr).resolve()
                plans[stage] = T.build_plan(c, F.Encoder(tok, "m0", seq_len=L), rows=rows, general_rows=general,
                                            self_rows=selfr)
            lc = dict(F.TCFG, loss_sets={k: {"rows": v} for k, v in lr.items()})
            long_draw = F.loss_set_rows("catalogue", F.Encoder(tok, "m0", seq_len=256), rows=rows, cfg=lc)
            short_draw = F.loss_set_rows("catalogue", F.Encoder(tok, "m0", seq_len=64), rows=rows, cfg=lc)
        finally:
            F.TCFG["seq_len"] = saved
        self.assertNotEqual([r["id"] for r in long_draw], [r["id"] for r in short_draw])   # the test can tell
        a, b = plans["knowledge"].manifest["loss_sets"], plans["skill"].manifest["loss_sets"]
        for name in ("catalogue", "general"):
            self.assertEqual(a[name]["ids_sha256"], b[name]["ids_sha256"], name)
            self.assertEqual(a[name]["trained_targets"], b[name]["trained_targets"], name)

    def test_run_config_takes_the_stage_value(self):
        from harness.train import RunConfig
        c = RunConfig(model_key="m0", arm="A2", stage="skill", seed=1).resolve()
        self.assertEqual((c.seq_len, c.step_sequences), (4096, 4))
        c = RunConfig(model_key="m0", arm="A2", stage="knowledge", seed=1).resolve()
        self.assertEqual((c.seq_len, c.step_sequences), (2048, 8))
        c = RunConfig(model_key="m0", arm="A2", stage="skill", seed=1, seq_len=2048, step_sequences=8).resolve()
        self.assertEqual((c.seq_len, c.step_sequences), (2048, 8))


if __name__ == "__main__":
    unittest.main()
