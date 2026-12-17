"""The A5 router (design 8.3: "a small learned router that picks them per request") and how generation uses it.

The router. A multinomial logistic regression over one feature vector per request: the mean of the base model's final
hidden states (the output of the last norm, experts switched off) over the request's prompt tokens, at most the last
`max_prompt_tokens` of them. Trained after the experts, on the expert-group labels of the training rows (harness/
formats.py expert_group: a seeded sample of `rows_per_group` rows per group that has data; replay rows have no group),
with standardised features, L2 penalty and full-batch Adam, all on the CPU in numpy. 10% of each group's sample is kept
out of the fit and its accuracy recorded (router.json, numbers only). Why this one: it is the simplest router that
reads the request the way the model does (no second model, no hand-written keywords), it costs one forward pass of the
prompt, and its decision is one expert per request, as in the design. Features come from the base model, not from an
expert, so the choice does not depend on which expert happened to be active. A training row's "prompt" is what the
model would see before its answer: for chat rows the rendered conversation before the last answer (with generation
prompt); for F1 rows, which have no prompt, the start of the piece (header and text), up to the same token limit.

Generation. Every instrument decodes through harness/generate.py (`_decode`, via run_cell) or harness/mpt_decode.py
(`decode_rows`), which must not change (their hashes are recorded by measurement runs). `install` therefore wraps
those two functions *in the running process* (the files are untouched): when the model passed to them carries a
router (`model._aidsm_router`, set by `attach`), the prompts of the call are routed one by one, grouped by expert, and
each group is decoded by the original function with its expert active; the results are put back in the original
order. Models without a router are decoded by the original function unchanged. One expert per request, as designed.
The cost: a routed cell is decoded in up to four groups instead of one, so batch composition differs from the base
model's (generate.py's note on left-padding drift applies; MPT's per-row seeds make its draws independent of it).
Every routed call is counted in `router.log` (requests per expert), which the runners record in their meta.
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

from .common import sha256_file

ROUTER_FILES = ("router.npz", "router.json")


class Router:
    def __init__(self, W, b, mu, sd, classes, experts, max_prompt_tokens, meta=None):
        self.W, self.b, self.mu, self.sd = (np.asarray(W, np.float32), np.asarray(b, np.float32),
                                            np.asarray(mu, np.float32), np.asarray(sd, np.float32))
        self.classes = list(classes)                 # group names, in W's column order
        self.experts = list(experts)                 # every expert name, in the model's expert order
        self.max_prompt_tokens = int(max_prompt_tokens)
        self.meta = meta or {}
        self.log = Counter()

    # ---------------------------------------------------------------- features
    @staticmethod
    def features(model, seqs, max_prompt_tokens):
        """(n, D) float32: mean final hidden state of the base model over each prompt's last max_prompt_tokens."""
        import mlx.core as mx
        from .arms import ExpertLoRA, _lm, set_active
        layers = [m for _, m in model.named_modules() if isinstance(m, ExpertLoRA)]
        before = layers[0].active if layers else None
        set_active(model, -1)
        try:
            inner = _lm(model).model
            out = []
            for ids in seqs:
                x = mx.array([list(ids)[-max_prompt_tokens:]])
                h = inner(x).astype(mx.float32).mean(axis=1)
                mx.eval(h)
                out.append(np.array(h[0]))
            return np.stack(out) if out else np.zeros((0, 0), np.float32)
        finally:
            if before is not None:
                set_active(model, before)

    # ---------------------------------------------------------------- fit and predict
    @classmethod
    def fit(cls, X, labels, experts, max_prompt_tokens, l2=1e-3, steps=500, lr=0.05, seed=0, check_share=0.1):
        """Logistic regression on X (n, D) with group labels; a seeded `check_share` of each group is held out."""
        X = np.asarray(X, np.float64)
        labels = list(labels)
        classes = [e for e in experts if e in set(labels)]
        if not classes:
            raise ValueError("no labelled rows")
        y = np.array([classes.index(g) for g in labels])
        rng = np.random.default_rng(seed)
        test = np.zeros(len(y), bool)
        for c in range(len(classes)):
            idx = np.flatnonzero(y == c)
            rng.shuffle(idx)
            k = int(round(len(idx) * check_share)) if len(idx) >= 10 else 0
            test[idx[:k]] = True
        tr = ~test
        mu = X[tr].mean(0)
        sd = X[tr].std(0) + 1e-6
        Z = (X - mu) / sd
        n, d = Z[tr].shape
        K = len(classes)
        W = np.zeros((d, K))
        b = np.zeros(K)
        Y = np.eye(K)[y[tr]]
        mW, vW, mb, vb = np.zeros_like(W), np.zeros_like(W), np.zeros_like(b), np.zeros_like(b)
        b1, b2 = 0.9, 0.999
        for t in range(1, steps + 1):
            logits = Z[tr] @ W + b
            logits -= logits.max(1, keepdims=True)
            P = np.exp(logits)
            P /= P.sum(1, keepdims=True)
            gW = Z[tr].T @ (P - Y) / n + l2 * W
            gb = (P - Y).mean(0)
            mW, vW = b1 * mW + (1 - b1) * gW, b2 * vW + (1 - b2) * gW ** 2
            mb, vb = b1 * mb + (1 - b1) * gb, b2 * vb + (1 - b2) * gb ** 2
            W -= lr * (mW / (1 - b1 ** t)) / (np.sqrt(vW / (1 - b2 ** t)) + 1e-8)
            b -= lr * (mb / (1 - b1 ** t)) / (np.sqrt(vb / (1 - b2 ** t)) + 1e-8)

        def acc(mask):
            if not mask.any():
                return None
            return float(((Z[mask] @ W + b).argmax(1) == y[mask]).mean())

        meta = {"classes": classes, "n_train": int(tr.sum()), "n_check": int(test.sum()),
                "per_class": {c: int((y == i).sum()) for i, c in enumerate(classes)},
                "train_accuracy": acc(tr), "check_accuracy": acc(test), "l2": l2, "steps": steps, "lr": lr,
                "seed": seed, "feature": "mean_last_hidden", "max_prompt_tokens": max_prompt_tokens}
        return cls(W, b, mu, sd, classes, experts, max_prompt_tokens, meta)

    def predict_groups(self, X):
        Z = (np.asarray(X, np.float32) - self.mu) / self.sd
        return [self.classes[i] for i in (Z @ self.W + self.b).argmax(1)]

    def route(self, model, seqs):
        """Expert index (into the model's expert list) for each prompt (token ids)."""
        X = self.features(model, seqs, self.max_prompt_tokens)
        groups = self.predict_groups(X)
        out = [self.experts.index(g) for g in groups]
        self.log.update(groups)
        return out

    # ---------------------------------------------------------------- files
    def save(self, d):
        d = Path(d)
        d.mkdir(parents=True, exist_ok=True)
        np.savez(d / "router.npz", W=self.W, b=self.b, mu=self.mu, sd=self.sd)
        (d / "router.json").write_text(json.dumps({"classes": self.classes, "experts": self.experts,
                                                   "max_prompt_tokens": self.max_prompt_tokens, "meta": self.meta},
                                                  indent=1) + "\n", encoding="utf-8")
        return {f: sha256_file(d / f) for f in ROUTER_FILES}

    @classmethod
    def load(cls, d):
        d = Path(d)
        z = np.load(d / "router.npz")
        j = json.loads((d / "router.json").read_text(encoding="utf-8"))
        return cls(z["W"], z["b"], z["mu"], z["sd"], j["classes"], j["experts"], j["max_prompt_tokens"], j.get("meta"))


# ------------------------------------------------------------------------------------------------ generation
_ORIG = {}


def attach(model, router):
    """Mark the model as routed: the wrapped decoders route every request of a call to one expert."""
    object.__setattr__(model, "_aidsm_router", router)
    install()
    return model


def router_of(model):
    return getattr(model, "_aidsm_router", None)


def _routed(model, seqs, decode):
    from .arms import set_active
    r = router_of(model)
    experts = r.route(model, seqs)
    out = {}
    try:
        for e in sorted(set(experts)):
            idx = [i for i, x in enumerate(experts) if x == e]
            set_active(model, e)
            res = decode(idx)
            for j, i in enumerate(idx):
                out[i] = res[j]
    finally:
        set_active(model, experts[0] if experts else 0)
    return out


def install():
    """Wrap generate._decode and mpt_decode.decode_rows in this process (idempotent; files unchanged)."""
    from . import generate, mpt_decode
    if "generate._decode" not in _ORIG:
        orig = _ORIG["generate._decode"] = generate._decode

        def _decode(model, seqs, max_tokens, greedy, eos, batch, token_budget=None, keep_order=False,
                    own_cache=False, blocked=None):            # blocked: the reasoning opener (16 Dec 2026)
            if router_of(model) is None or not seqs:
                return orig(model, seqs, max_tokens, greedy, eos, batch, token_budget, keep_order, own_cache,
                            blocked)
            return _routed(model, seqs, lambda idx: orig(model, [seqs[i] for i in idx], max_tokens, greedy, eos,
                                                         batch, token_budget, keep_order, own_cache, blocked))
        _decode._aidsm_routed = True
        generate._decode = _decode
    if "mpt_decode.decode_rows" not in _ORIG:
        orig_rows = _ORIG["mpt_decode.decode_rows"] = mpt_decode.decode_rows

        def decode_rows(model, seqs, caps, seeds, eos, sample, batch):
            if router_of(model) is None or not seqs:
                return orig_rows(model, seqs, caps, seeds, eos, sample, batch)
            return _routed(model, seqs, lambda idx: orig_rows(model, [seqs[i] for i in idx], [caps[i] for i in idx],
                                                              [seeds[i] for i in idx], eos, sample, batch))
        decode_rows._aidsm_routed = True
        mpt_decode.decode_rows = decode_rows


def uninstall():
    from . import generate, mpt_decode
    if "generate._decode" in _ORIG:
        generate._decode = _ORIG.pop("generate._decode")
    if "mpt_decode.decode_rows" in _ORIG:
        mpt_decode.decode_rows = _ORIG.pop("mpt_decode.decode_rows")


def describe(model):
    """What a runner records in its meta for a routed model (None for any other model)."""
    r = router_of(model)
    if r is None:
        return None
    return {"router": "harness/routing.py", "routing_sha256": sha256_file(Path(__file__)), "classes": r.classes,
            "check_accuracy": r.meta.get("check_accuracy"), "requests_per_expert": dict(r.log),
            "patched": sorted(_ORIG)}
