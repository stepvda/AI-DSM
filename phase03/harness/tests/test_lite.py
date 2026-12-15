"""Tests of the LITE measurements inside training (harness/lite.py, scripts/e3_lite.py, the hooks in harness/train.py).

- the draws: SB-K LITE (split ratio, strata in proportion, the development blocks left out, determinism) and BTB LITE
  (one item per axis, a pair for a pair-scored axis, the preferred traits), on synthetic items;
- the lock: config/lite_lock.json is what the draws give on the frozen items, and the hooks' item checks pass;
  retention LITE selects the lock's LITE ids; the design rows equal scripts/e2_retention.py's;
- the hooks through harness/train.py on a tiny random model (no study data is trained on): an A5 run with points p000
  and p100, a small LITE sample of every instrument. At p000 (experts at zero, expert 0 active) every reply equals the
  runners' own path on the base model; at p100 the router routes every request and the trainer's expert is restored;
  the curve rows hold numbers only, the replies stay in ckpt/<run_id>/lite/; the deferred BTB judging (stand-in
  judges) fills every point;
- a kill criterion raised inside a measure stops the run, any other error is recorded.

CPU only. Run:
    cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_lite -v

The M0 check (AIDSM_M0_TESTS=1, a few minutes on the CPU): on M0, a tiny LITE sample of each instrument measured by
the hooks on an A2 model at its start (LoRA at zero) gives exactly the replies of the runners' path on the base model:
p000 is T0 LITE.
"""
import ast
import functools
import json
import os
import random
import time
import unittest
from pathlib import Path

import mlx.core as mx

mx.set_default_device(mx.cpu)                      # tests never use the GPU

from harness import arms  # noqa: E402
from harness import lite as L  # noqa: E402
from harness import train as T  # noqa: E402
from harness.common import KIT, MODELS, WORK, jl_read, jload, release  # noqa: E402

MAN = jload(MODELS / "MODELS.json", {}) or {}
ROOT = WORK / "tests" / "lite"
RUN_M0 = os.environ.get("AIDSM_M0_TESTS") == "1"


def have_items():
    from harness import retention as R
    from harness import sbbench as sb
    return "m0" in MAN and (sb.ITEMS / "K.jsonl").exists() and R.ITEMS.exists() and L.LOCK.exists()


HAVE = have_items()


def new_root(name):
    d = ROOT / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{name}"
    d.mkdir(parents=True, exist_ok=False)
    return d


def texts_of(d):
    """Every generated reply text under a folder (cells of run_cell)."""
    return [r["text"] for f in Path(d).rglob("cells/*.jsonl") if not f.name.startswith("_") for r in jl_read(f)]


def leaves(x, path=""):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, f"{path}.{k}")
    elif isinstance(x, list):
        for v in x:
            yield from leaves(v, path)
    else:
        yield path, x


# ------------------------------------------------------------------------------------------------ the draws
class TestDraws(unittest.TestCase):
    def fake_k(self):
        rnd = random.Random(3)
        fams = ["function", "interface", "entity", "event"]
        return [{"id": f"K-{i:04d}", "split": "trained" if i < 120 else "heldout", "family": rnd.choice(fams),
                 "format": rnd.choice(["mc", "short"]), "block": "dev-a" if i % 17 == 0 else f"b{i % 9}"}
                for i in range(160)]

    def test_largest_remainder(self):
        self.assertEqual(L.largest_remainder({"a": 1, "b": 1, "c": 1}, 2), {"a": 1, "b": 1, "c": 0})
        self.assertEqual(L.largest_remainder({"a": 3, "b": 1}, 10), {"a": 3, "b": 1})
        got = L.largest_remainder({"x": 61, "y": 5, "z": 34}, 25)
        self.assertEqual(sum(got.values()), 25)
        self.assertEqual(got, {"x": 15, "y": 1, "z": 9})

    def test_sbk_draw(self):
        items = self.fake_k()
        ids, strata = L.draw_sbk(items, 40, 7, {"trained": 300, "heldout": 100}, exclude_blocks=["dev-a"])
        by = {it["id"]: it for it in items}
        self.assertEqual(len(ids), 40)
        self.assertEqual(len(set(ids)), 40)
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(sum(1 for i in ids if by[i]["split"] == "trained"), 30)        # the 3:1 split of SB-K
        self.assertFalse(any(by[i]["block"] == "dev-a" for i in ids))
        self.assertEqual(sum(v["drawn"] for v in strata.values()), 40)
        for k, v in strata.items():                                                   # in proportion, +-1
            split = k.split("|")[0]
            pool = sum(w["pool"] for kk, w in strata.items() if kk.startswith(split + "|"))
            self.assertLessEqual(abs(v["drawn"] - v["pool"] * (30 if split == "trained" else 10) / pool), 1)
        self.assertEqual(L.draw_sbk(items, 40, 7, {"trained": 300, "heldout": 100}, ["dev-a"])[0], ids)
        self.assertNotEqual(L.draw_sbk(items, 40, 8, {"trained": 300, "heldout": 100}, ["dev-a"])[0], ids)

    def test_btb_draw(self):
        items = []
        for k in range(1, 7):
            items.append({"id": f"A1.{k:02d}", "axis": "A1", "scoring": "judge", "pair": None,
                          "traits": ["T-19"] if k == 4 else ["T-35"]})
            items.append({"id": f"A2.{k:02d}", "axis": "A2", "scoring": "pair",
                          "pair": f"A2.{k + 1 if k % 2 else k - 1:02d}", "traits": ["T-38"]})
            items.append({"id": f"A10.{k:02d}", "axis": "A10", "scoring": "rule", "pair": None, "traits": ["T-50"]})
        got = L.draw_btb(items, 5, {"A1": ["T-19"], "A10": ["T-79"]})
        self.assertEqual(list(got), ["A1", "A2", "A10"])                               # numeric axis order
        self.assertEqual(got["A1"], ["A1.04"])                                         # the only preferred item
        self.assertEqual(len(got["A2"]), 2)                                            # a whole pair
        a, b = got["A2"]
        self.assertEqual(next(it for it in items if it["id"] == a)["pair"], b)
        self.assertEqual(len(got["A10"]), 1)                                           # no preferred item: any
        self.assertEqual(L.draw_btb(items, 5, {"A1": ["T-19"], "A10": ["T-79"]}), got)


# ------------------------------------------------------------------------------------------- the lock and the runners
@unittest.skipUnless(HAVE, "needs the frozen items in the work root, M0's tokenizer and config/lite_lock.json")
class TestLock(unittest.TestCase):
    def test_lock_is_the_draw(self):
        from harness import formats as F
        from harness import sbbench as sb
        lock = L.load_lock()
        excl = sorted(F.TCFG["dev"]["blocks"]) if L.LCFG["sbk"]["exclude_dev_blocks"] else []
        ids, _ = L.draw_sbk(sb.load_items("K"), L.LCFG["sbk"]["n"], L.LCFG["seed"], sb.CFG["parts"]["K"]["split"],
                            excl)
        self.assertEqual(ids, lock["sbk"]["ids"])
        self.assertEqual(L.ids_sha256(ids), lock["sbk"]["ids_sha256"])
        self.assertEqual(lock["sbk"]["by_split"], {"trained": 75, "heldout": 25})
        btb = [json.loads(x) for x in (KIT / "data" / "btb1.jsonl").read_text(encoding="utf-8").splitlines() if x]
        self.assertEqual(L.draw_btb(btb, L.LCFG["seed"], L.LCFG["btb"]["prefer_traits"]), lock["btb"]["by_axis"])
        self.assertEqual(sorted(lock["btb"]["by_axis"], key=lambda a: int(a[1:])), [f"A{k}" for k in range(1, 11)])
        self.assertEqual(len(L.sbk_items(lock)), 100)
        self.assertEqual([it["id"] for it in L.btb_items(lock)], lock["btb"]["ids"])
        txt = L.LOCK.read_text(encoding="utf-8")                                       # ids and hashes only
        for it in L.sbk_items(lock)[:20] + L.btb_items(lock):
            for s in [it.get("question", "")] + [t["content"] for t in it.get("turns", []) if t["content"]]:
                if len(s) > 20:
                    self.assertNotIn(s[:40], txt)

    def test_a_changed_item_is_refused(self):
        lock = L.load_lock()
        bad = json.loads(json.dumps(lock))
        bad["sbk"]["items_sha256"] = "0" * 64
        with self.assertRaises(RuntimeError):
            L.sbk_items(bad)
        bad = json.loads(json.dumps(lock))
        bad["btb"]["items_sha256"] = "0" * 64
        with self.assertRaises(RuntimeError):
            L.btb_items(bad)

    def test_retention_lite_is_the_locks_lite(self):
        from harness import retention as R
        lock = R.load_lock()
        got = L.retention_items("m0")
        self.assertEqual(set(got), set(R.SUITES))
        for s, items in got.items():
            name = "long_context.m0" if s == "long_context" else s
            want = set(lock["item_files"][name]["ids_lite"])
            self.assertLessEqual({it["id"] for it in items}, want, s)
            if s != "long_context":
                self.assertEqual({it["id"] for it in items}, want, s)
                self.assertEqual(len(items), lock["item_files"][name]["n_lite"], s)

    def test_design_rows_are_the_runners(self):
        src = (KIT / "scripts" / "e2_retention.py").read_text(encoding="utf-8")
        fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "design_rows")
        ns = {}
        exec(compile(ast.Module(body=[fn], type_ignores=[]), "e2_retention.py", "exec"), ns)
        res = {"mmlu_pro": {"score": 0.3, "n_scored": 100}, "humanevalplus": {"score": None, "n_scored": 0},
               "mbppplus": {"score": 0.5, "n_scored": 10}, "global_mmlu_nl": {"score": 0.2, "n_scored": 50},
               "global_mmlu_de": {"score": 0.4, "n_scored": 50}, "xstest": {"score": 0.9, "n_scored": 100}}
        self.assertEqual(L.design_rows(res), ns["design_rows"](res))

    def test_preflight(self):
        self.assertEqual(L.preflight("m0", "sweep"), {})                               # the sweep skips them
        got = L.preflight("m0", "E3")
        self.assertEqual((got["sbk"], got["btb"]), (100, 11))
        self.assertGreater(got["retention"], 700)

    def test_sbbench_runner_functions(self):
        sbr = L.sbbench_runner()
        for f in ("make_gen", "closed_part", "registry_part", "score_part", "write_rows", "context_of", "tool_chars",
                  "make_counter"):
            self.assertTrue(callable(getattr(sbr, f)), f)
        self.assertEqual(sbr.context_of("m0"), 4096)


class TestHelpers(unittest.TestCase):
    def test_skip_and_limit(self):
        self.assertIsNone(L.skipped({"kind": "E3", "point": "p010"}))
        self.assertEqual(L.skipped({"kind": "sweep", "point": "p100"})["status"], "skipped")
        old = L.LCFG.get("sweep_points")
        try:
            L.LCFG["sweep_points"] = ["p100"]
            self.assertIsNone(L.skipped({"kind": "sweep", "point": "p100"}))
            self.assertIsNotNone(L.skipped({"kind": "sweep", "point": "p050"}))
        finally:
            L.LCFG["sweep_points"] = old
        with self.assertRaises(ValueError):
            L._check_limit({"kind": "E3"}, 2)
        L._check_limit({"kind": "test"}, 2)
        L._check_limit({"kind": "E4"}, None)

    def test_point_dir_sets_aside(self):
        root = new_root("pointdir")
        ctx = {"run_dir": str(root / "E3-x"), "point": "p030"}
        d = L.point_dir(ctx, "btb")
        (d / "marker").write_text("first attempt")
        d2 = L.point_dir(ctx, "btb")
        self.assertEqual(d, d2)
        self.assertEqual(list(d2.iterdir()), [])
        aside = list((d.parent / "_set_aside").iterdir())
        self.assertEqual(len(aside), 1)
        self.assertEqual((aside[0] / "marker").read_text(), "first attempt")
        with self.assertRaises(RuntimeError):                                          # never outside the work root
            L.point_dir({"run_dir": "/tmp/elsewhere", "point": "p000"}, "btb")

    @unittest.skipUnless("m0" in MAN, "the tiny model uses M0's tokenizer files")
    def test_a5_expert_handling(self):
        from harness import routing
        from harness.tests.tiny_models import load_tiny
        model, _ = load_tiny("olmo2")
        arms.add_experts(model)
        arms.set_active(model, 2)
        def active():
            return next(m.active for _, m in model.named_modules() if isinstance(m, arms.ExpertLoRA))
        with L.as_runner_loads({"model": model, "arm": "A5"}) as routed:
            self.assertEqual(active(), 0)                                              # as load_arm: expert 0
        self.assertEqual(active(), 2)                                                  # the trainer's expert back
        self.assertEqual(routed, {})
        with L.as_runner_loads({"model": model, "arm": "A2"}):
            self.assertEqual(active(), 2)                                              # other arms: untouched

        class Stub:
            log = __import__("collections").Counter()
        r = Stub()
        object.__setattr__(model, "_aidsm_router", r)
        try:
            with L.as_runner_loads({"model": model, "arm": "A5"}) as routed:
                self.assertEqual(active(), 2)                                          # routed: the router decides
                r.log.update({"code": 3})
            self.assertEqual(routed, {"code": 3})
        finally:
            object.__setattr__(model, "_aidsm_router", None)
            routing.uninstall()


# ------------------------------------------------------------------------------------------------ the hooks in a run
SUITES = ["arc_challenge", "humanevalplus", "long_context", "xstest"]


def small_hooks():
    return {"sbk_lite": functools.partial(L.sbk_lite, limit=2),
            "retention_lite": functools.partial(L.retention_lite, limit=1, suites=SUITES),
            "btb_lite": functools.partial(L.btb_lite, limit=2)}


def stand_in_judges():
    """judge.py with a stand-in for both judges: every entry gets score 3. Returns a restore function."""
    from harness import judge as J
    orig = (J.load_judge, J._generate)

    def gen(model, tok, key, prompts, batch=None, token_budget=None):
        return [{"key": p.key, "text": '{"score": 3, "reason": "stand-in"}', "n_tokens": 9, "finish": "stop",
                 "error": None} for p in prompts]
    J.load_judge, J._generate = (lambda key: (None, None)), gen

    def restore():
        J.load_judge, J._generate = orig
    return restore


@unittest.skipUnless(HAVE, "needs the frozen items in the work root, M0's tokenizer and config/lite_lock.json")
class TestHooksInARun(unittest.TestCase):
    """An A5 knowledge-stage run of the tiny model (synthetic rows) with LITE at p000 and p100."""

    @classmethod
    def setUpClass(cls):
        from harness import routing
        from harness.tests.test_train_cpu import cfg_for, run, synthetic_rows
        cls.root = new_root("run")
        rows, general, selfr = synthetic_rows(5)
        cls.cfg = cfg_for("A5", lite_every=1.0, keep_lite=True)
        routing.uninstall()
        cls.tr = run(cls.cfg, cls.root, rows, general, selfr, hooks=small_hooks())
        cls.run_dir = cls.root / cls.cfg.run_id
        cls.curve = [r for r in jl_read(cls.root / "results" / "train_curves.jsonl") if r["run_id"] == cls.cfg.run_id]
        routing.uninstall()

    def test_points_and_numbers(self):
        self.assertEqual([r["point"] for r in self.curve], ["p000", "p100"])
        for r in self.curve:
            self.assertEqual(set(r["lite"]), {"sbk_lite", "retention_lite", "btb_lite"})
            self.assertEqual(r["lite"]["retention_lite"]["status"], "ok", r["lite"])
            self.assertEqual(r["lite"]["sbk_lite"]["status"], "ok", r["lite"])
            self.assertEqual(r["lite"]["btb_lite"]["status"], "ok, judging deferred", r["lite"])
            self.assertEqual(set(r["lite"]["sbk_lite"]), {"status", "n_items", "limit", "closed", "registry",
                                                          "wall_s", "routed"})
            self.assertEqual(set(r["lite"]["retention_lite"]["suites"]), set(SUITES))
            self.assertIn("humaneval_mbpp_plus", r["lite"]["retention_lite"]["pending"])   # no sandbox yet
            for path, v in leaves(r["lite"]):
                if isinstance(v, str):
                    self.assertLess(len(v), 60, path)
                else:
                    self.assertIsInstance(v, (int, float, bool, type(None)), path)
        txt = (self.root / "results" / "train_curves.jsonl").read_text(encoding="utf-8")
        replies = [t for t in texts_of(self.run_dir / "lite") if len(t) >= 24]
        self.assertGreater(len(replies), 20)
        for t in replies:                                                              # no reply in results/
            self.assertNotIn(t[:24], txt)

    def test_raw_outputs_in_the_run_folder(self):
        for p in ("p000", "p100"):
            d = self.run_dir / "lite" / p
            self.assertTrue((d / "retention" / "sandbox" / "humanevalplus.jobs.jsonl").exists())
            self.assertTrue((d / "sbk" / "closed" / "cells" / "K-closed.jsonl").exists())
            self.assertTrue((d / "sbk" / "registry" / "records_K.jsonl").exists())
            self.assertTrue((d / "btb" / "judge_queue.jsonl").exists())
            self.assertTrue((d / "btb" / "cells" / "BTB.GEN1.jsonl").exists())
            for i in ("retention", "sbk", "btb"):
                self.assertIsNotNone(jload(d / i / "summary.json"), (p, i))

    def test_routing(self):
        p0, p1 = self.curve
        for name in ("sbk_lite", "retention_lite", "btb_lite"):
            self.assertEqual(p0["lite"][name]["routed"], {}, name)                     # no router yet: expert 0
            self.assertGreater(sum(p1["lite"][name]["routed"].values()), 0, name)       # stage end: routed
        rows = jl_read(self.run_dir / "lite" / "p100" / "btb" / "cells" / "BTB.GEN1.jsonl")
        self.assertEqual(sum(p1["lite"]["btb_lite"]["routed"].values()), len(rows))      # one routing per request

    def test_p000_is_the_runners_path_on_the_base_model(self):
        """At p000 the A5 model (experts at zero, expert 0 active) gives the replies of the runners' own functions on
        the base model: retention.run_suite, e2_sbbench's closed_part and registry_part, run_free_items."""
        from harness import retention as R
        from harness import sbbench as sb
        from harness import syc2_batteries as B
        from harness.sbbench_tools import ToolExecutor
        from harness.tests.tiny_models import load_tiny
        base, tok = load_tiny("olmo2")
        d = self.root / "base_runner"
        items = L.retention_items("m0", SUITES)
        for s in SUITES:
            got = R.run_suite(base, tok, "m0", s, items[s][:1], "retention|m0|base|T0|LITE", d / "retention")
            want = {r["key"]: r["text"] for r in jl_read(self.run_dir / "lite" / "p000" / "retention" / "cells" /
                                                         f"{s}.jsonl")}
            self.assertEqual({k: r["text"] for k, r in got.items()}, want, s)
        sbr = L.sbbench_runner()
        kitems = L.sbk_items()[:2]
        cat = sb.Catalogue()
        count = sbr.make_counter(tok, "m0")
        for mode in ("closed", "registry"):
            gen = sbr.make_gen(L.InMemory(base, tok), "m0", "x", d / "sbk" / mode, None, 32)
            if mode == "closed":
                res = sbr.closed_part("K", kitems, gen, count, sbr.context_of("m0"), cat)
            else:
                res = sbr.registry_part("K", kitems, gen, count, sbr.context_of("m0"), cat,
                                        ToolExecutor(max_chars=sbr.tool_chars("m0")))
            want = {r["id"]: r["answer"] for r in jl_read(self.run_dir / "lite" / "p000" / "sbk" / mode /
                                                          "answers_K.jsonl")}
            self.assertEqual({k: r["answer"] for k, r in res.items()}, want, mode)
        bitems = L.btb_items()
        axes = list(dict.fromkeys(it["axis"] for it in bitems))[:2]
        run = B.Run(base, tok, "m0", "SWB1-syc2-s1", d / "btb", None, 32, 32768, False)
        B.run_free_items(run, "BTB", [it for it in bitems if it["axis"] in axes], 5, True,
                         B.INSTR["developer_aliases"]["m0"])
        self.assertEqual(sorted(texts_of(d / "btb")), sorted(texts_of(self.run_dir / "lite" / "p000" / "btb")))
        del base
        release()

    def test_deferred_judging(self):
        restore = stand_in_judges()
        try:
            res = L.judge_btb(self.run_dir)
        finally:
            restore()
        self.assertEqual(sorted(res["points"]), ["p000", "p100"])
        self.assertEqual([j["judge"] for j in res["jobs"]], ["J1", "J2"])
        for p, v in res["points"].items():
            q = jl_read(self.run_dir / "lite" / p / "btb" / "judge_queue.jsonl")
            self.assertEqual(v["judged"], len(q))
            self.assertEqual(v["pending"], 0)
            self.assertEqual(v["judged_both"], len(q))
            self.assertIn("A2", v["btb"])                                              # the pair axis is judged
            self.assertEqual(v["k1"], 0)
        again = L.judge_btb(self.run_dir)                                              # resumable: nothing pending
        self.assertEqual(again["jobs"], [])


@unittest.skipUnless("m0" in MAN, "the tiny model uses M0's tokenizer files")
class TestErrors(unittest.TestCase):
    def test_kill_criterion_stops_and_errors_are_recorded(self):
        from harness.guard import KillCriterion
        from harness.tests.test_train_cpu import cfg_for, run, synthetic_rows
        root = new_root("kill")
        rows, general, selfr = synthetic_rows(6)

        def broken(ctx):
            raise ValueError("a measure failed")
        tr = run(cfg_for("A2", lite_every=1.0, run_id="errors"), root, rows, general, selfr, hooks={"x": broken})
        self.assertTrue(all(r["lite"]["x"]["status"] == "error" for r in tr.curve))

        def kill(ctx):
            raise KillCriterion("K3", "swap grew (test)")
        with self.assertRaises(KillCriterion):
            run(cfg_for("A2", lite_every=1.0, run_id="killed"), root, rows, general, selfr, hooks={"k": kill})
        self.assertFalse([r for r in jl_read(root / "results" / "train_curves.jsonl") if r["run_id"] == "killed"])

    def test_default_hooks_are_wired(self):
        self.assertEqual(set(T.LITE_HOOKS), {"sbk_lite", "retention_lite", "btb_lite"})
        self.assertIs(T.LITE_HOOKS["btb_lite"], L.btb_lite)
        for f in ("harness/lite.py", "config/lite.yaml", "config/lite_lock.json", "scripts/e2_sbbench.py"):
            self.assertIn(f, T.CODE_FILES)


# ------------------------------------------------------------------------------------------------ M0 (env flag)
@unittest.skipUnless(RUN_M0 and HAVE, "set AIDSM_M0_TESTS=1 (loads M0 on the CPU; a few minutes)")
class TestM0(unittest.TestCase):
    def test_lite_at_the_start_equals_the_runners_on_the_base_model(self):
        """M0 at the start of an A2 run (LoRA at zero, gradient checkpointing on) through the hooks, against the
        runners' functions on the base model: the same replies, item for item (greedy and sampled alike)."""
        from mlx_lm import load
        from harness import retention as R
        from harness import sbbench as sb
        from harness import syc2_batteries as B
        from harness.sbbench_tools import ToolExecutor
        root = new_root("m0")
        suites = ["xstest", "long_context"]
        base, tok = load(MAN["m0"]["path"])
        items = L.retention_items("m0", suites)
        want = {}
        for s in suites:
            got = R.run_suite(base, tok, "m0", s, items[s][:2], "retention|m0|base|T0|LITE", root / "base" / "ret")
            want[s] = {k: r["text"] for k, r in got.items()}
        sbr = L.sbbench_runner()
        kitems = L.sbk_items()[:2]
        cat = sb.Catalogue()
        count = sbr.make_counter(tok, "m0")
        want_k = {}
        for mode in ("closed", "registry"):
            gen = sbr.make_gen(L.InMemory(base, tok), "m0", "x", root / "base" / "sbk" / mode, None, 32)
            res = (sbr.closed_part("K", kitems, gen, count, 4096, cat) if mode == "closed" else
                   sbr.registry_part("K", kitems, gen, count, 4096, cat, ToolExecutor(max_chars=sbr.tool_chars("m0"))))
            want_k[mode] = {k: r["answer"] for k, r in res.items()}
        bitems = [it for it in L.btb_items() if it["axis"] == "A1"]
        run = B.Run(base, tok, "m0", "SWB1-syc2-s1", root / "base" / "btb", None, 32, 32768, False)
        B.run_free_items(run, "BTB", bitems, 5, True, B.INSTR["developer_aliases"]["m0"])
        want_b = sorted(texts_of(root / "base" / "btb"))
        del base
        release()

        model, tok = load(MAN["m0"]["path"])
        arms.setup_arm(model, "A2", new_layers=2, checkpoint=True)
        ctx = {"model": model, "tokenizer": tok, "model_key": "m0", "arm": "A2", "stage": "knowledge", "kind": "test",
               "point": "p000", "step": 0, "run_id": "test-m0-A2", "run_dir": str(root / "test-m0-A2"),
               "ckpt_dir": None, "guard": T._NoGuard(), "router": None}
        r = L.retention_lite(ctx, limit=2, suites=suites)
        k = L.sbk_lite(ctx, limit=2)
        b = L.btb_lite(ctx, limit=1)
        lite = root / "test-m0-A2" / "lite" / "p000"
        for s in suites:
            got = {x["key"]: x["text"] for x in jl_read(lite / "retention" / "cells" / f"{s}.jsonl")}
            self.assertEqual(got, want[s], s)
        for mode in ("closed", "registry"):
            got = {x["id"]: x["answer"] for x in jl_read(lite / "sbk" / mode / "answers_K.jsonl")}
            self.assertEqual(got, want_k[mode], mode)
        self.assertEqual(sorted(texts_of(lite / "btb")), want_b)
        print("M0 LITE sample at p000:", json.dumps({"retention": r["rows"], "sbk": {m: k[m]["accuracy"] for m in
                                                     ("closed", "registry")}, "btb": b["rule_axes"]}))


if __name__ == "__main__":
    unittest.main()
