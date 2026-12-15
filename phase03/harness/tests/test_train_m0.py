"""M0 integration checks of the training code, on the CPU (never the GPU), with random token ids and synthetic rows.

Skipped unless AIDSM_M0_TESTS=1 (M0 is 3 GB in bf16 and the CPU steps take minutes):

    cd phase03 && AIDSM_M0_TESTS=1 PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_train_m0 -v

- the masked chunked loss equals the masked plain loss on M0 (value and every gradient), for A2 (LoRA) and A4 (the
  inserted blocks), at 256 positions with a random mask, as scripts/e0_loss_check.py does without a mask;
- without a mask, the chunked loss is bit-identical to the code of 13 Nov;
- a few optimizer steps of A2, A4 and A5 on M0 through harness/train.py, then load_arm on the checkpoint gives the same
  logits as the trained model in memory (A2 also through mlx_lm.load(adapter_path=...)).
"""
import os
import time
import unittest

import mlx.core as mx

mx.set_default_device(mx.cpu)

import mlx.nn as nn  # noqa: E402
from mlx.utils import tree_flatten  # noqa: E402

from harness import arms  # noqa: E402
from harness import checkpoints as CK  # noqa: E402
from harness import train as T  # noqa: E402
from harness.common import MODELS, WORK, jload, release  # noqa: E402

RUN = os.environ.get("AIDSM_M0_TESTS") == "1"
MAN = jload(MODELS / "MODELS.json", {}) or {}


def m0():
    from mlx_lm import load
    return load(MAN["m0"]["path"])


@unittest.skipUnless(RUN and "m0" in MAN, "set AIDSM_M0_TESTS=1 (loads M0 on the CPU)")
class TestM0(unittest.TestCase):
    def test_masked_loss_on_m0(self):
        from harness.tests.test_train_cpu import old_loss_chunked
        mx.random.seed(0)
        batch = mx.random.randint(100, 30000, (1, 257))
        mask = (mx.random.uniform(shape=(1, 256)) > 0.3).astype(mx.float32)
        out = {}
        for arm in ("A2", "A4"):
            model, _ = m0()
            mx.random.seed(7)
            arms.setup_arm(model, arm, new_layers=2, checkpoint=False)
            lg = nn.value_and_grad(model, lambda m, b, k: arms.loss_plain(m, b, mask=k))
            vp, gp = lg(model, batch, mask)
            lc = nn.value_and_grad(model, lambda m, b, k: arms.loss_chunked(m, b, chunk=64, mask=k))
            vc, gc = lc(model, batch, mask)
            gp, gc = dict(tree_flatten(gp)), dict(tree_flatten(gc))
            mx.eval(vp, vc, gp, gc)
            big = max(mx.abs(v.astype(mx.float32)).max().item() for v in gp.values())
            worst = max(mx.abs(gp[k].astype(mx.float32) - gc[k].astype(mx.float32)).max().item() for k in gp)
            dot = sum((gp[k].astype(mx.float32) * gc[k].astype(mx.float32)).sum().item() for k in gp)
            n1 = sum((gp[k].astype(mx.float32) ** 2).sum().item() for k in gp) ** 0.5
            n2 = sum((gc[k].astype(mx.float32) ** 2).sum().item() for k in gc) ** 0.5
            out[arm] = (vp.item(), vc.item(), worst / big if big else 0.0, dot / (n1 * n2) if n1 and n2 else 1.0)
            self.assertAlmostEqual(vp.item(), vc.item(), delta=2e-3, msg=arm)
            self.assertGreater(out[arm][3], 0.999, arm)
            v0, g0 = nn.value_and_grad(model, lambda m, b: old_loss_chunked(m, b, chunk=64))(model, batch)
            v1, g1 = nn.value_and_grad(model, lambda m, b: arms.loss_chunked(m, b, chunk=64))(model, batch)
            g0, g1 = dict(tree_flatten(g0)), dict(tree_flatten(g1))
            self.assertTrue(mx.array_equal(v0, v1).item(), arm)
            self.assertTrue(all(mx.array_equal(g0[k], g1[k]).item() for k in g0), arm)
            del model
            release()
        print("M0 masked loss (plain, chunked, max rel grad diff, cosine):", out)

    def test_train_steps_and_reload_on_m0(self):
        from harness.tests.test_train_cpu import synthetic_rows
        root = WORK / "tests" / "train_m0" / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}"
        root.mkdir(parents=True)
        rows, general, selfr = synthetic_rows(4, n_f1=6, n_chat=2)
        for arm in ("A2", "A4", "A5"):
            model, tok = m0()
            cfg = T.RunConfig("m0", arm, kind="test", seq_len=256, step_sequences=2, lr=1e-4, lite_every=0.5,
                              loss_rows={"catalogue": 2, "catalogue_dev": 0, "general": 2}, total_tokens=256 * 2 * 4)
            tr = T.run(cfg, model=model, tokenizer=tok, rows=rows, general_rows=general, self_rows=selfr,
                       ckpt_root=root, results_dir=root / "results", base_path=MAN["m0"]["path"], gates={}, hooks={})
            x = mx.array([[100, 2000, 3000, 4000, 5000]])
            want = tr.model(x).astype(mx.float32)
            del model, tr
            release()
            m2, _ = CK.load_arm("m0", root / cfg.run_id / "p100", root=root)
            if arm == "A5":
                arms.set_active(m2, 0)
            got = m2(x).astype(mx.float32)
            self.assertTrue(mx.allclose(want, got, atol=1e-3).item(), arm)
            if arm == "A2":
                from mlx_lm import load
                m3, _ = load(MAN["m0"]["path"], adapter_path=str(root / cfg.run_id / "p100"))
                self.assertTrue(mx.allclose(m3(x).astype(mx.float32), got, atol=1e-3).item())
                del m3
            del m2
            release()


if __name__ == "__main__":
    unittest.main()
