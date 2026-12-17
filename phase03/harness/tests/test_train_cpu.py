"""Tests of the E3/E4 training code on the CPU with tiny random models (harness/tests/tiny_models.py) and synthetic
rows: the masked chunked loss, AdamW and the schedule, gradient accumulation, one run per arm with its checkpoints and
load_arm, the skill stage's chains, resume after a stop, the gates, the A5 router and routed generation. No study data,
no GPU, nothing written outside WORK/tests.

Run: cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_train_cpu -v
"""
import json
import os
import random
import time
import unittest

import mlx.core as mx

mx.set_default_device(mx.cpu)

import mlx.nn as nn  # noqa: E402
import mlx.optimizers as optim  # noqa: E402
import numpy as np  # noqa: E402
from mlx.utils import tree_flatten, tree_unflatten  # noqa: E402

from harness import arms  # noqa: E402
from harness import checkpoints as CK  # noqa: E402
from harness import formats as F  # noqa: E402
from harness import generate, routing  # noqa: E402
from harness import train as T  # noqa: E402
from harness.common import MODELS, WORK, jl_read, jload  # noqa: E402

MAN = jload(MODELS / "MODELS.json", {}) or {}
HAVE = "m0" in MAN and "m1a" in MAN
ROOT = WORK / "tests" / "train_cpu"
WORDS = ["alpha", "beta", "gamma", "delta", "invoice", "ticket", "route", "schema", "event", "timer", "queue", "user"]


def new_root(name):
    d = ROOT / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{name}"
    d.mkdir(parents=True, exist_ok=False)
    return d


def synthetic_rows(seed=0, n_f1=16, n_chat=6):
    rnd = random.Random(seed)

    def text(n):
        return " ".join(rnd.choice(WORDS) for _ in range(n))

    rows = []
    for b in ("blk-a", "blk-b"):
        for i in range(n_f1):
            fam = "S07" if i % 2 else "S01"
            rows.append({"id": f"{b}:{fam}:{i:04d}", "block": b, "family": fam, "format": "F1", "split": "train",
                         "header": f"<<block: {b} | path: src/p{i}.ts>>", "text": text(rnd.randint(10, 90)),
                         "sha256": f"{b}{i}"})
        for i in range(n_chat):
            rows.append({"id": f"{b}:F2:{i:04d}", "block": b, "family": "S01", "format": "F2", "split": "train",
                         "sha256": "x", "messages": [{"role": "user", "content": "Which block " + text(4) + "?"},
                                                     {"role": "assistant", "content": text(rnd.randint(4, 20))}]})
            rows.append({"id": f"{b}:F4:{i:04d}", "block": b, "family": "S08", "format": "F4", "split": "train",
                         "sha256": "x", "messages": [{"role": "user", "content": "I run a shop " + text(3)},
                                                     {"role": "assistant", "content": "How many staff? " + text(5)},
                                                     {"role": "user", "content": text(4)},
                                                     {"role": "assistant", "content": text(rnd.randint(5, 20))}]})
            rows.append({"id": f"{b}:F3:{i:04d}", "block": b, "family": "S03", "format": "F3", "split": "train",
                         "sha256": "x", "messages": [{"role": "user", "content": "Select blocks for " + text(4)},
                                                     {"role": "assistant", "content": text(rnd.randint(5, 25))}]})
            rows.append({"id": f"{b}:S09:{i:04d}", "block": b, "family": "S09", "format": "F6", "split": "train",
                         "sha256": "x", "header": f"<<block: {b} | commit {i}>>",
                         "text": "Change request (commit message): " + text(6) + "\n\nPatch (1 file(s), 2 changed "
                                 "lines):\ndiff --git a/x b/x\n+" + text(10)})
    general = [{"id": f"g{i}", "messages": [{"role": "user", "content": text(6)},
                                            {"role": "assistant", "content": text(15)}], "tokens": {"m0": 40}}
               for i in range(40)]
    selfr = [{"id": f"s{i}", "prompt_id": f"p{i}", "messages": [{"role": "user", "content": text(6)},
                                                                {"role": "assistant", "content": text(15)}],
              "tokens": {"m0": 40}} for i in range(40)]
    return rows, general, selfr


def cfg_for(arm, stage="knowledge", **kw):
    base = dict(model_key="m0", arm=arm, stage=stage, seed=1, kind="test", seq_len=128, step_sequences=1,
                micro_batch=1, lr=2e-3, loss_rows={"catalogue": 3, "catalogue_dev": 0, "general": 3})
    base.update(kw)
    return T.RunConfig(**base)


def run(cfg, root, rows, general, selfr, family="olmo2", hooks=None):
    from harness.tests.tiny_models import load_tiny, tiny
    model, tok = load_tiny(family)
    return T.run(cfg, model=model, tokenizer=tok, rows=rows, general_rows=general, self_rows=selfr, ckpt_root=root,
                 results_dir=root / "results", base_path=str(tiny(family)), gates={}, hooks=hooks or {})


def logits(model, ids=(1, 2, 3, 4, 5, 6, 7)):
    return model(mx.array([list(ids)])).astype(mx.float32)


def old_loss_chunked(model, batch, chunk=arms.CHUNK, force=False):
    """harness/arms.py loss_chunked as it was on 13 Nov (before the mask), the reference for bit-identity."""
    lm = arms._lm(model)
    mod, lg = arms._head(lm)
    params = mod.trainable_parameters()
    if tree_flatten(params) and not force:
        return arms.loss_plain(model, batch)
    inputs, targets = batch[:, :-1], batch[:, 1:]
    h = lm.model(inputs)

    def chunk_ce(tc):
        def ce(p, hc):
            mod.update(p)
            return nn.losses.cross_entropy(lg(hc).astype(mx.float32), tc).sum()
        return mx.checkpoint(ce)

    total = mx.array(0.0, dtype=mx.float32)
    for s in range(0, targets.shape[1], chunk):
        total = total + chunk_ce(targets[:, s:s + chunk])(params, h[:, s:s + chunk])
    return total / targets.size


@unittest.skipUnless(HAVE, "the tiny models use M0's and M1a's tokenizer files")
class TestLoss(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from harness.tests.tiny_models import load_tiny
        cls.model, _ = load_tiny("olmo2")
        mx.random.seed(3)
        arms.setup_arm(cls.model, "A2", checkpoint=False)
        cls.batch = mx.random.randint(100, 30000, (2, 65))
        m = (mx.random.uniform(shape=(2, 64)) > 0.4).astype(mx.float32)
        cls.mask = m

    def grads(self, fn, *args):
        v, g = nn.value_and_grad(self.model, fn)(self.model, *args)
        return v, dict(tree_flatten(g))

    def test_unmasked_is_bit_identical_to_13_nov(self):
        v1, g1 = self.grads(lambda m, b: old_loss_chunked(m, b, chunk=16), self.batch)
        v2, g2 = self.grads(lambda m, b: arms.loss_chunked(m, b, chunk=16), self.batch)
        self.assertTrue(mx.array_equal(v1, v2).item())
        self.assertTrue(all(mx.array_equal(g1[k], g2[k]).item() for k in g1))

    def test_masked_chunked_equals_masked_plain(self):
        for red in ("mean", "sum"):
            vp, gp = self.grads(lambda m, b, k: arms.loss_plain(m, b, mask=k, reduction=red), self.batch, self.mask)
            vc, gc = self.grads(lambda m, b, k: arms.loss_chunked(m, b, chunk=16, mask=k, reduction=red),
                                self.batch, self.mask)
            self.assertAlmostEqual(vp.item(), vc.item(), delta=1e-4 * max(1.0, abs(vp.item())))
            big = max(mx.abs(v).max().item() for v in gp.values())
            worst = max(mx.abs(gp[k] - gc[k]).max().item() for k in gp)
            self.assertLess(worst / big, 1e-3, red)

    def test_mask_semantics(self):
        ones = mx.ones((2, 64))
        a = arms.loss_chunked(self.model, self.batch, chunk=16)
        b = arms.loss_chunked(self.model, self.batch, chunk=16, mask=ones)
        self.assertAlmostEqual(a.item(), b.item(), places=4)
        s = arms.loss_chunked(self.model, self.batch, chunk=16, mask=self.mask, reduction="sum")
        m = arms.loss_chunked(self.model, self.batch, chunk=16, mask=self.mask)
        self.assertAlmostEqual(s.item() / self.mask.sum().item(), m.item(), places=4)
        z = mx.zeros((2, 64))
        self.assertEqual(arms.loss_chunked(self.model, self.batch, chunk=16, mask=z, reduction="sum").item(), 0.0)


class TestOptimizer(unittest.TestCase):
    def test_adamw_equals_mlx_bias_corrected(self):
        mx.random.seed(0)
        p = {"a": mx.random.normal((4, 3)), "b": mx.random.normal((5,))}
        lin = nn.Module()
        lin.a, lin.b = p["a"], p["b"]
        ref = optim.AdamW(learning_rate=1e-2, betas=[0.9, 0.999], eps=1e-8, weight_decay=0.01, bias_correction=True)
        ref.init(lin.trainable_parameters())
        mine_m = nn.Module()
        mine_m.a, mine_m.b = p["a"], p["b"]
        mine = T.AdamW(dict(tree_flatten(mine_m.trainable_parameters())), lambda s: mx.array(1e-2), weight_decay=0.01)
        for t in range(5):
            g = {"a": mx.random.normal((4, 3)), "b": mx.random.normal((5,))}
            ref.update(lin, g)
            mine.apply(mine_m, g, dict(tree_flatten(mine_m.trainable_parameters())))
            mx.eval(lin.parameters(), mine_m.parameters())
        for k in ("a", "b"):
            self.assertTrue(mx.allclose(lin[k], mine_m[k], atol=1e-6, rtol=1e-6).item(), k)

    def test_master_copy_keeps_small_updates(self):
        w = nn.Module()
        w.x = mx.full((8,), 0.02, dtype=mx.bfloat16)
        plain = nn.Module()
        plain.x = mx.full((8,), 0.02, dtype=mx.bfloat16)
        lr = lambda s: mx.array(1e-6)  # noqa: E731
        mo = T.AdamW({"x": w.x}, lr, master=True)
        po = optim.AdamW(learning_rate=1e-6, weight_decay=0.0, bias_correction=True)
        for _ in range(200):
            g = {"x": mx.ones((8,), dtype=mx.bfloat16)}
            mo.apply(w, g, {"x": w.x})
            po.update(plain, g)
        self.assertEqual(plain.x[0].item(), mx.array(0.02, dtype=mx.bfloat16).item())   # bf16 alone: lost
        start = mx.array(0.02, dtype=mx.bfloat16).item()
        self.assertAlmostEqual(mo.state["w"]["x"][0].item(), start - 200e-6, delta=2e-6)  # the master kept them
        self.assertLess(w.x[0].item(), 0.0199)

    def test_schedule(self):
        f = T.lr_schedule(1e-3, 100)
        v = [f(mx.array(s)).item() for s in range(100)]
        W = f.warmup_steps
        self.assertEqual(W, 10)
        self.assertAlmostEqual(v[W - 1], 1e-3, places=9)
        self.assertTrue(all(v[i] < v[i + 1] for i in range(W - 1)))
        self.assertTrue(all(v[i] >= v[i + 1] - 1e-12 for i in range(W, 99)))
        self.assertAlmostEqual(v[-1], 1e-4, places=9)


@unittest.skipUnless(HAVE, "the tiny models use M0's and M1a's tokenizer files")
class TestRuns(unittest.TestCase):
    """One knowledge-stage run per arm, then the skill stage on top of it, on the tiny OLMo 2 model."""

    @classmethod
    def setUpClass(cls):
        cls.root = new_root("runs")
        cls.rows, cls.general, cls.selfr = synthetic_rows()
        cls.k, cls.s = {}, {}
        for arm in ("A1", "A2", "A3", "A4", "A5"):
            c1 = cfg_for(arm, keep_lite=arm != "A1")
            cls.k[arm] = (c1, run(c1, cls.root, cls.rows, cls.general, cls.selfr))
            c2 = cfg_for(arm, stage="skill", parent=f"{c1.run_id}/p100", run_id=c1.run_id.replace("test-", "test2-"))
            cls.s[arm] = (c2, run(c2, cls.root, cls.rows, cls.general, cls.selfr))

    def test_curves_are_numbers_only(self):
        rows = jl_read(self.root / "results" / "train_curves.jsonl")
        self.assertEqual(len(rows), 10 * 11)                       # 5 arms x 2 stages x (p000 + 10 points)
        allowed = (int, float, type(None), bool)
        for r in rows:
            for k, v in r["loss"].items():
                if isinstance(v, dict):
                    self.assertTrue(all(isinstance(x, float) for x in v.values()))
                else:
                    self.assertIsInstance(v, float)
            self.assertTrue(all(isinstance(r[k], allowed) for k in ("step", "train_loss", "trained_positions")))
        txt = (self.root / "results" / "train_curves.jsonl").read_text()
        for w in WORDS:
            self.assertNotIn(w, txt)                               # no training text in the curve file

    def test_loss_sets_compare_across_arms(self):
        """At point 0 every knowledge-stage run is the base model: the loss sets give the same numbers for every arm
        (rows are measured one by one, whatever the arm's packing or experts)."""
        rows = jl_read(self.root / "results" / "train_curves.jsonl")
        p0 = {r["arm"]: r["loss"] for r in rows if r["point"] == "p000" and r["stage"] == "knowledge"}
        self.assertEqual(set(p0), {"A1", "A2", "A3", "A4", "A5"})
        for arm, v in p0.items():
            for k in ("catalogue", "general"):
                self.assertAlmostEqual(v[k], p0["A2"][k], places=4, msg=(arm, k))

    def test_checkpoints_and_reload(self):
        from harness.tests.tiny_models import tiny
        for arm, (c, tr) in list(self.k.items()) + list(self.s.items()):
            d = self.root / c.run_id
            pts = sorted(p.name for p in d.iterdir() if p.name.startswith("p"))
            keep = c.keep_lite
            self.assertEqual(pts, [f"p{k:03d}" for k in range(10, 101, 10)] if keep else ["p100"], (arm, c.stage))
            m, _ = CK.load_arm("m0", d / "p100", root=self.root, base_path=str(tiny("olmo2")))
            if arm == "A5":
                arms.set_active(m, 0)
                arms.set_active(tr.model, 0)
            self.assertTrue(mx.array_equal(logits(m), logits(tr.model)).item(), (arm, c.stage))
            man = jload(d / "manifest.json")
            self.assertIn("harness/train.py", man["code_sha256"])
            self.assertEqual(man["data"]["plan_sha256"], tr.plan.manifest["plan_sha256"])
            j = CK.ckpt_json(d / "p100")
            self.assertEqual(set(j["files"]), {p.name for p in (d / "p100").iterdir()} - {"ckpt.json"})

    def test_stage_files(self):
        c1, _ = self.k["A2"]
        c2, _ = self.s["A2"]
        a1 = mx.load(str(self.root / c1.run_id / "p100" / "adapters.safetensors"))
        a2 = mx.load(str(self.root / c2.run_id / "p100" / "adapters.safetensors"))
        self.assertEqual(set(a1), set(a2))                         # each stage file has the mlx-lm adapter keys
        self.assertTrue(all(k.endswith(("lora_a", "lora_b")) for k in a1))
        self.assertFalse(mx.array_equal(a1[sorted(a1)[0]], a2[sorted(a2)[0]]).item())
        cfg = json.loads((self.root / c2.run_id / "p100" / "adapter_config.json").read_text())
        self.assertEqual(cfg["fine_tune_type"], "lora")
        a4 = CK.ckpt_json(self.root / self.s["A4"][0].run_id / "p100")["a4"]
        self.assertEqual(a4, CK.ckpt_json(self.root / self.k["A4"][0].run_id / "p100")["a4"])
        chain = CK.summary(self.root / c2.run_id / "p100", root=self.root)["chain"]
        self.assertEqual([x["stage"] for x in chain], ["knowledge", "skill"])

    def test_single_stage_lora_loads_with_mlx_lm(self):
        from mlx_lm import load
        from harness.tests.tiny_models import tiny
        c1, tr = self.k["A3"]
        m, _ = load(str(tiny("olmo2")), adapter_path=str(self.root / c1.run_id / "p100"))
        m2, _ = CK.load_arm("m0", self.root / c1.run_id / "p100", root=self.root, base_path=str(tiny("olmo2")))
        self.assertTrue(mx.array_equal(logits(m), logits(m2)).item())

    def test_stage1_frozen_in_stage2(self):
        """Stage 2 changes only its own parameters: the stage-1 adapter inside the chain is unchanged."""
        c1, _ = self.k["A2"]
        c2, tr2 = self.s["A2"]
        a1 = mx.load(str(self.root / c1.run_id / "p100" / "adapters.safetensors"))
        inner = dict(tree_flatten(tr2.model.parameters()))
        for k, v in a1.items():
            key = k.replace(".lora_a", ".inner.lora_a").replace(".lora_b", ".inner.lora_b")
            self.assertTrue(mx.array_equal(inner[key], v).item(), k)

    def test_a5_phases_and_router(self):
        _, tr1 = self.k["A5"]
        _, tr2 = self.s["A5"]
        self.assertEqual([p.expert for p in tr1.plan.phases], ["knowledge", "code"])
        self.assertEqual([p.expert for p in tr2.plan.phases], ["dialogue", "planning", "code"])
        r = routing.Router.load(self.root / self.s["A5"][0].run_id / "p100")
        self.assertEqual(set(r.classes), {"knowledge", "dialogue", "planning", "code"})   # both stages' groups
        rows = jl_read(self.root / "results" / "train_curves.jsonl")
        last = [x for x in rows if x["run_id"] == self.s["A5"][0].run_id][-1]
        self.assertEqual(set(last["loss"]["general_by_expert"]), {"dialogue", "planning", "code"})

    def test_replay_share_and_steps(self):
        _, tr = self.k["A3"]
        st = sum((p for p in [s for ph in tr.plan.phases for s in ph.packed.streams]), start=__import__("collections").Counter())
        share = (st["self"] + st["general"]) / sum(st.values())
        self.assertAlmostEqual(share, 0.20, delta=0.05)
        _, tr2 = self.k["A2"]
        self.assertEqual(tr2.plan.manifest["phases"][0]["mix"]["share_target"], 0.0)
        for ph in tr.plan.phases:
            self.assertTrue(all(len(s) == 1 for s in ph.steps))
        self.assertTrue(all(tr.plan.total_steps >= 10 for _, tr in list(self.k.values()) + list(self.s.values())))


@unittest.skipUnless(HAVE, "the tiny models use M0's and M1a's tokenizer files")
class TestResume(unittest.TestCase):
    def test_stop_and_resume_gives_the_same_model(self):
        root = new_root("resume")
        rows, general, selfr = synthetic_rows(1)
        for arm in ("A3", "A5"):
            a = run(cfg_for(arm, run_id=f"full-{arm}", keep_lite=True), root, rows, general, selfr)

            def stop(ctx):
                if ctx["point"] == "p050":
                    raise KeyboardInterrupt("simulated stop")
                return {}

            c = cfg_for(arm, run_id=f"stopped-{arm}", keep_lite=True)
            with self.assertRaises(KeyboardInterrupt):
                run(c, root, rows, general, selfr, hooks={"stop": stop})
            self.assertTrue((root / c.run_id / "p050").exists())        # written, then the stop
            b = run(cfg_for(arm, run_id=f"stopped-{arm}", keep_lite=True), root, rows, general, selfr)
            pa = CK.stage_params(a.model, arm, a.info)
            pb = CK.stage_params(b.model, arm, b.info)
            self.assertEqual(set(pa), set(pb))
            for k in pa:
                self.assertTrue(mx.allclose(pa[k], pb[k], atol=1e-6).item(), (arm, k))
            self.assertTrue(list((root / c.run_id).glob("p050.aside*")))  # the unrecorded p050 was set aside
            pts = [r["point"] for r in jl_read(root / "results" / "train_curves.jsonl") if r["run_id"] == c.run_id]
            self.assertEqual(pts, ["p000"] + [f"p{k:03d}" for k in range(10, 101, 10)])   # each point once

    def test_changed_settings_are_refused(self):
        root = new_root("refuse")
        rows, general, selfr = synthetic_rows(2)
        run(cfg_for("A2", run_id="r1"), root, rows, general, selfr)
        with self.assertRaises(SystemExit):
            run(cfg_for("A2", run_id="r1", lr=1e-3), root, rows, general, selfr)

    def test_non_finite_step_stops_the_run(self):
        """13 Nov: a NaN in the trained weights stops the run at the next step, and nothing is saved after it."""
        root = new_root("nonfinite")
        rows, general, selfr = synthetic_rows(4)

        def poison(ctx):
            if ctx["point"] == "p020":
                k, v = tree_flatten(ctx["model"].trainable_parameters())[0]
                ctx["model"].update(tree_unflatten([(k, mx.full(v.shape, float("nan"), dtype=v.dtype))]))
            return {}

        c = cfg_for("A2", run_id="nan", keep_lite=True)
        with self.assertRaises(T.NonFinite):
            run(c, root, rows, general, selfr, hooks={"poison": poison})
        pts = [r["point"] for r in jl_read(root / "results" / "train_curves.jsonl") if r["run_id"] == c.run_id]
        self.assertEqual(pts, ["p000", "p010", "p020"])                    # no point after the bad step
        self.assertFalse((root / c.run_id / "p030").exists())

    def test_model_without_a4_entry(self):
        """15 Nov: the stretch model (A2 and A3 only) has no new_layers entry, and its trainer check stopped on a
        KeyError. A2 needs no entry; A4 without one stops with a clear message."""
        root = new_root("no_a4_entry")
        rows, general, selfr = synthetic_rows(3)
        saved = dict(T.TCFG["new_layers"])
        T.TCFG["new_layers"].pop("m0")
        try:
            run(cfg_for("A2", run_id="noa4-A2"), root, rows, general, selfr)
            with self.assertRaisesRegex(SystemExit, "new_layers"):
                run(cfg_for("A4", run_id="noa4-A4"), root, rows, general, selfr)
        finally:
            T.TCFG["new_layers"].clear()
            T.TCFG["new_layers"].update(saved)


@unittest.skipUnless(HAVE, "the tiny models use M0's and M1a's tokenizer files")
class TestQwenFamily(unittest.TestCase):
    def test_prenorm_a4_and_lora(self):
        root = new_root("qwen")
        rows, general, selfr = synthetic_rows(3)
        for g in general + selfr:
            g["tokens"] = {"m1a": 40}
        from harness.tests.tiny_models import tiny
        for arm in ("A4", "A2"):
            c = cfg_for(arm, model_key="m1a")
            tr = run(c, root, rows, general, selfr, family="qwen3")
            m, _ = CK.load_arm("m1a", root / c.run_id / "p100", root=root, base_path=str(tiny("qwen3")))
            self.assertTrue(mx.array_equal(logits(m), logits(tr.model)).item(), arm)


class TestGates(unittest.TestCase):
    def test_gates(self):
        g = {"g2": False, "g1b": False}
        with self.assertRaises(SystemExit):
            T.check_gates(T.RunConfig("m0", "A2", kind="E3").resolve(), g)
        with self.assertRaises(SystemExit):
            T.check_gates(T.RunConfig("m0", "A2", stage="skill", kind="E4", parent="x").resolve(), {"g2": True})
        T.check_gates(T.RunConfig("m0", "A2", kind="E3").resolve(), {"g2": True})
        for m in ("m1a", "m1b", "m2"):
            with self.assertRaises(SystemExit):
                T.check_gates(T.RunConfig(m, "A2", kind="sweep", split="dev").resolve(), g)
        with self.assertRaises(SystemExit):
            T.check_gates(T.RunConfig("m0", "A2", kind="sweep", split="train").resolve(), g)
        T.check_gates(T.RunConfig("m0", "A2", kind="sweep", split="dev").resolve(), g)
        with self.assertRaises(SystemExit):
            T.check_gates(T.RunConfig("m0", "A2", stage="skill", kind="test").resolve(), g)
        with self.assertRaises(SystemExit):                   # 'test' runs only on injected synthetic rows
            T.run(T.RunConfig("m0", "A2", kind="test"), gates=g)

    def test_real_runs_refuse_the_cpu(self):
        """15 Nov: importing this module set the CPU as default device in a GPU check, which then ran for 33 hours.
        A real run (E3, E4, sweep) with the CPU as default device stops before loading anything."""
        self.assertEqual(mx.default_device(), mx.cpu)
        for kind, extra in (("E3", {}), ("sweep", {"split": "dev"})):
            with self.assertRaisesRegex(SystemExit, "GPU only"):
                T.run(T.RunConfig("m0", "A2", kind=kind, **extra), gates={"g2": True, "g1b": False})

    def test_config_gates(self):
        """Both gates were closed until G2. G2 passed 17 Dec 2026 and opened g2; g1b stays closed until G1b."""
        self.assertIs(F.TCFG["gates"]["g2"], True)
        self.assertFalse(F.TCFG["gates"]["g1b"])


class TestRouter(unittest.TestCase):
    def test_fit_and_predict(self):
        rng = np.random.default_rng(0)
        centers = rng.normal(size=(3, 16)) * 3
        X = np.concatenate([c + rng.normal(size=(60, 16)) for c in centers])
        labels = ["knowledge"] * 60 + ["planning"] * 60 + ["code"] * 60
        r = routing.Router.fit(X, labels, arms.EXPERTS, 64, steps=300)
        self.assertEqual(r.classes, ["knowledge", "planning", "code"])
        self.assertGreaterEqual(r.meta["check_accuracy"], 0.95)
        self.assertEqual(r.predict_groups(centers), ["knowledge", "planning", "code"])
        d = new_root("router")
        r.save(d)
        r2 = routing.Router.load(d)
        self.assertEqual(r2.predict_groups(X[::7]), r.predict_groups(X[::7]))

    @unittest.skipUnless(HAVE, "the tiny models use M0's tokenizer files")
    def test_routed_generation(self):
        from harness.tests.tiny_models import load_tiny
        model, tok = load_tiny("olmo2")
        mx.random.seed(5)
        wrapped = arms.add_experts(model)
        for w in wrapped:                                       # distinct, non-zero experts
            for e in range(len(arms.EXPERTS)):
                w[f"b{e}"] = mx.random.normal(w[f"b{e}"].shape) * 0.05
        seqs = [tok.encode(f"prompt number {i} " * (i + 1)) for i in range(6)]
        feats = routing.Router.features(model, seqs, 64)
        self.assertEqual(feats.shape, (6, 64))
        r = routing.Router.fit(feats, ["knowledge", "code", "planning", "knowledge", "code", "planning"],
                               arms.EXPERTS, 64, steps=400, check_share=0.0)
        eos = set(tok.eos_token_ids)
        routing.uninstall()
        orig = generate._decode
        try:
            routing.attach(model, r)
            self.assertIsNot(generate._decode, orig)
            got = generate._decode(model, seqs, 6, True, eos, 1)
            route = r.route(model, seqs)
            for i, s in enumerate(seqs):                        # each prompt alone, its expert set by hand
                arms.set_active(model, route[i])
                want = routing._ORIG["generate._decode"](model, [s], 6, True, eos, 1)[0]
                self.assertEqual(got[i], want, i)
            self.assertEqual(sum(r.log.values()), 12)
            self.assertIsNotNone(routing.describe(model))
            object.__setattr__(model, "_aidsm_router", None)    # a model without a router: the original decoder
            arms.set_active(model, 0)
            self.assertEqual(generate._decode(model, seqs[:2], 4, True, eos, 1),
                             routing._ORIG["generate._decode"](model, seqs[:2], 4, True, eos, 1))
        finally:
            routing.uninstall()
        self.assertIs(generate._decode, orig)


class TestLeakChecker(unittest.TestCase):
    def test_runs_not_idioms(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("leak_check", str(F.KIT / "scripts" / "leak_check.py"))
        lc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lc)
        d = new_root("leak")
        secret = " ".join(f"zeta{i} omega{i}" for i in range(15))            # 30 words of "training text"
        (d / "leaky.md").write_text("intro words here " + secret + " outro", encoding="utf-8")
        (d / "idiom.py").write_text("import os\nfrom pathlib import Path\nfor line in fh: pass\n", encoding="utf-8")
        (d / "clean.md").write_text("nothing in common with the rows at all here today", encoding="utf-8")
        rows = [("blk-a", "prefix " + secret + " suffix"), ("blk-b", "for line in fh: pass and more words to fill"),
                ("blk-c", "for line in fh: pass and more words to fill"), ("blk-d", "for line in fh: pass and more")]
        res = lc.check([d / "leaky.md", d / "idiom.py", d / "clean.md"], rows, max_blocks=2)
        self.assertGreaterEqual(res[str(d / "leaky.md")]["longest_run"], 20)
        self.assertEqual(res[str(d / "clean.md")]["specific"], 0)
        self.assertLess(res[str(d / "idiom.py")]["longest_run"], 10)

    @unittest.skipUnless(os.environ.get("AIDSM_LEAK_TEST") == "1", "streams all training text (about 20 s)")
    def test_this_kit_has_no_leak_in_the_training_code(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("leak_check", str(F.KIT / "scripts" / "leak_check.py"))
        lc = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(lc)
        files = [F.KIT / p for p in ("harness/formats.py", "harness/train.py", "harness/checkpoints.py",
                                     "harness/routing.py", "harness/arms.py", "config/training.yaml",
                                     "scripts/m0_sweep.py", "scripts/leak_check.py", "scripts/e2_syc2.py",
                                     "scripts/e2_bbp.py", "scripts/e2_retention.py", "scripts/e2_mpt.py",
                                     "scripts/e2_sbbench.py", "harness/tests/test_formats.py",
                                     "harness/tests/test_train_cpu.py", "harness/tests/test_train_m0.py",
                                     "harness/tests/tiny_models.py")]
        res = lc.check(files, lc.rows_text())
        self.assertEqual({f: v["longest_run"] for f, v in res.items() if v["longest_run"] >= 10}, {})


if __name__ == "__main__":
    unittest.main()


class TestSweep(unittest.TestCase):
    def load(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("m0_sweep", str(F.KIT / "scripts" / "m0_sweep.py"))
        sw = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sw)
        return sw

    def test_refuses_other_models(self):
        sw = self.load()
        for m in ("m1a", "m1b", "m2", "x"):
            with self.assertRaises(SystemExit):
                sw.refuse_model(m)
            with self.assertRaises(SystemExit):
                sw.main(["--model", m, "--dry-run"])
        sw.refuse_model("m0")
        for c in sw.configs(["A2", "A4"], F.TCFG["sweep"]):
            self.assertEqual((c.model_key, c.kind, c.split, c.resume_state), ("m0", "sweep", "dev", False))

    def test_pick(self):
        sw = self.load()
        sweep = {"epochs": 2, "max_general_rise": 0.05, "grid": {"A2": [1e-4, 3e-4, 1e-3]}}

        def curve(run_id, lr, dev, gen):
            return [{"run_id": run_id, "kind": "sweep", "arm": "A2", "lr_peak": lr, "point": f"p{k * 10:03d}",
                     "loss": {"catalogue_dev": d, "general": g}} for k, (d, g) in enumerate(zip(dev, gen))]

        flat = [2.0] * 11
        rows = (curve("a", 1e-4, [3.0 - 0.05 * k for k in range(11)], flat) +
                curve("b", 3e-4, [3.0 - 0.2 * k for k in range(6)] + [2.0 + 0.05 * k for k in range(5)], flat) +
                curve("c", 1e-3, [3.0 - 0.3 * k for k in range(11)], [2.0 + 0.1 * k for k in range(11)]))
        p = sw.pick(sweep, rows)["A2"]
        self.assertEqual(p["lr"], 3e-4)                      # the best dev loss among the rates that keep general
        self.assertEqual(p["best_at_share"], 0.5)
        self.assertEqual(p["epochs"], 1)
        self.assertIsNone(p["flag"])
        rows = curve("c", 1e-3, [3.0] * 11, [2.0 + 0.1 * k for k in range(11)])
        self.assertIsNotNone(sw.pick(sweep, rows)["A2"]["flag"])
        self.assertFalse(sw.pick(sweep, rows)["A2"]["complete"])
