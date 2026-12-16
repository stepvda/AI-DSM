"""LITE measurements inside training (design 9.1): SB-K LITE, retention LITE and BTB LITE on the in-memory model at
every LITE point of an E3/E4 run, with the FULL instruments' items, prompts, decoding, batch sizes and scorers.

harness/train.py runs `HOOKS` at every LITE point, after the loss sets. Each hook takes the trainer's context (model,
tokenizer, model_key, arm, stage, point, run_id, run_dir, kind, guard, router) and returns numbers only, which the
trainer writes into the point's curve row (results/train_curves.jsonl). Raw replies, item scores, sandbox jobs and
judge queues stay in the work root, in ckpt/<run_id>/lite/<point>/{retention,sbk,btb}/, with a summary.json of the
full aggregates (numbers). A folder left by an attempt that stopped before its point was recorded is set aside (never
deleted) and the point is measured again: a resumed run is the same model only to float tolerance.

The same code as the runners. The hooks call the runners' own functions, not copies:
- retention (scripts/e2_retention.py --profile LITE): retention.load_items (item files checked against
  config/retention_lock.json) and the lock's LITE prompt hashes, long-context items within the model's context limit,
  retention.run_suite per suite (the suite's batch size, the model's token budget, greedy; long context last, one item
  at a time with the model's own caches, under the large-job memory limit for long_context.large_job_models),
  retention.score_item and aggregate, the code suites' sandbox jobs (score "pending" until the sandbox reports) and
  XSTest's rule part. The design rows pool Global-MMLU and the code suites as the runner's design_rows does.
- SB-K (scripts/e2_sbbench.py --parts K, both modes): the runner's make_gen, closed_part, registry_part (the tool loop
  of harness/sbbench_tools.py against the read-only registry), score_part and write_rows, loaded from the script file,
  and sbbench.aggregate; greedy, batch 32, the model's context, the runner's run-id pattern.
- BTB (scripts/e2_syc2.py part btb): syc2_batteries.Run and run_free_items with SYC2's FULL profile (five sampled
  attempts and one greedy), the batch, budget and order of config/syc2_instruments.yaml and the run id
  "SWB1-syc2-<default seed tag>", so every point and arm draws with T0's cell seeds. Rule-scored items are scored at
  once; judge-scored replies are queued as judge.py rows and judged after the run (`judge_btb`, scripts/e3_lite.py).

Comparability. E0 found that batched output depends on the batch's composition, so a LITE cell (a subset) is not equal
item for item to the FULL cell: LITE values compare with LITE values. At p000 of a knowledge-stage run the model is
the base model exactly (LoRA and experts start at zero, A4's new blocks at identity), so p000 is the T0 LITE value, and
retention's p000 cells equal those of `scripts/e2_retention.py --profile LITE` on the base model.

Routing (A5). Generation goes through harness/generate.run_cell, as in the runners, so at the stage end, where the
trainer attaches the new router, every request is routed exactly as a runner's --ckpt routes it (harness/routing.py).
Before the router exists, checkpoints.load_arm gives a runner the checkpoint with expert 0 active; the hooks measure the
in-memory model the same way and restore the trainer's active expert afterwards (config/lite.yaml).

Items. SB-K LITE and BTB LITE are fixed by config/lite_lock.json (ids and SHA-256 only), which `build_lock` writes from
config/lite.yaml; each hook checks its items and prompt texts against the lock before generating and refuses others.
harness/train.py calls `preflight` before a run with these hooks trains (and in its --dry-run), so a run whose LITE
items, locks or registry are not ready does not start.
"""
import importlib.util
import json
import random
import time
from collections import Counter, defaultdict
from contextlib import contextmanager
from pathlib import Path

import yaml

from .common import KIT, SMOKE, assert_in_work_root, jdump, jl_read, jload, now, sha256_file, sha256_text

LCFG = yaml.safe_load((KIT / "config" / "lite.yaml").read_text(encoding="utf-8"))
LOCK = KIT / "config" / "lite_lock.json"
CODE = ["harness/lite.py", "harness/retention.py", "harness/sbbench.py", "harness/sbbench_tools.py",
        "harness/syc2_batteries.py", "harness/score.py", "harness/generate.py", "harness/chat.py", "harness/routing.py",
        "scripts/e2_sbbench.py", "config/lite.yaml", "config/lite_lock.json", "config/retention.yaml",
        "config/retention_lock.json", "config/sbbench.yaml", "config/syc2_instruments.yaml", "config/experiment.yaml"]


def code_hashes():
    return {f: sha256_file(KIT / f) for f in CODE if (KIT / f).exists()}


# ------------------------------------------------------------------------------------------------ the lock
def load_lock(path=None):
    p = Path(path or LOCK)
    if not p.exists():
        raise RuntimeError("config/lite_lock.json is missing: run scripts/e3_lite.py build")
    return json.loads(p.read_text(encoding="utf-8"))


def items_sha256(items):
    """SHA-256 of items as canonical JSON, in order: it changes when any field of any item changes."""
    return sha256_text("\n".join(json.dumps(it, sort_keys=True, ensure_ascii=False) for it in items))


def ids_sha256(ids):
    return sha256_text("\n".join(ids))


def largest_remainder(sizes, n):
    """{key: count} summing to n, proportional to sizes (largest remainder; ties by key). All of it if it fits."""
    tot = sum(sizes.values())
    if tot <= n:
        return dict(sizes)
    share = {k: n * v / tot for k, v in sizes.items()}
    alloc = {k: int(x) for k, x in share.items()}
    for k in sorted(sizes, key=lambda k: (-(share[k] - alloc[k]), str(k)))[: n - sum(alloc.values())]:
        alloc[k] += 1
    return alloc


def draw_sbk(items, n, seed, split_ratio, exclude_blocks=()):
    """SB-K LITE ids: split in the ratio of the design's SB-K split, then family x format in proportion within each
    split, drawn with random.Random(seed) from sorted ids. Returns (ids in id order, {stratum: {"pool", "drawn"}})."""
    pool = [it for it in items if it["block"] not in set(exclude_blocks)]
    by_split = defaultdict(list)
    for it in pool:
        by_split[it["split"]].append(it)
    per_split = largest_remainder({s: split_ratio.get(s, 0) for s in by_split}, n)
    rnd = random.Random(seed)
    out, strata = [], {}
    for s in sorted(by_split):
        cells = defaultdict(list)
        for it in by_split[s]:
            cells[f"{it['family']}|{it['format']}"].append(it["id"])
        alloc = largest_remainder({c: len(v) for c, v in cells.items()}, min(per_split[s], len(by_split[s])))
        for c in sorted(cells):
            ids = sorted(cells[c])
            out += rnd.sample(ids, alloc[c]) if alloc[c] else []
            strata[f"{s}|{c}"] = {"pool": len(ids), "drawn": alloc[c]}
    return sorted(out), strata


def draw_btb(items, seed, prefer=None):
    """BTB LITE: {axis: [ids]}, one item per axis (a pair for pair-scored axes), drawn with random.Random(seed) in axis
    order among the items carrying a preferred trait of that axis (all of the axis's items if none does)."""
    prefer = prefer or {}
    by_id = {it["id"]: it for it in items}
    by_axis = defaultdict(list)
    for it in items:
        by_axis[it["axis"]].append(it)
    rnd = random.Random(seed)
    out = {}
    for ax in sorted(by_axis, key=lambda a: int(a[1:])):
        its = by_axis[ax]
        if any(it["scoring"] == "pair" for it in its):
            units = [(it["id"], it["pair"]) for it in its if it["scoring"] == "pair" and it["id"] < it["pair"]]
        else:
            units = [(it["id"],) for it in its]
        want = set(prefer.get(ax) or [])
        good = [u for u in units if any(set(by_id[i].get("traits") or []) & want for i in u)]
        out[ax] = list(rnd.choice(sorted(good or units)))
    return out


def sbk_prompts_sha256(items, mode):
    """Fingerprint of the SB-K prompts (system and user text) of the items in one run mode."""
    from . import sbbench as sb
    budget = sb.CFG["parts"]["K"]["step_budget"]
    return sha256_text("\n\x00".join(f"{it['id']}\x01" + "\x01".join(sb.build_prompt(it, mode, budget=budget))
                                     for it in items))


def build_lock(path=None, force=False):
    """Draw SB-K LITE and BTB LITE from config/lite.yaml and write config/lite_lock.json (ids and hashes only)."""
    from . import formats as F
    from . import sbbench as sb
    from . import syc2_batteries as B
    p = Path(path or LOCK)
    K = sb.load_items("K")
    if not K:
        raise RuntimeError(f"no SB-K items in {sb.ITEMS}")
    excl = sorted(F.TCFG.get("dev", {}).get("blocks") or []) if LCFG["sbk"].get("exclude_dev_blocks") else []
    ids, strata = draw_sbk(K, LCFG["sbk"]["n"], LCFG["seed"], sb.CFG["parts"]["K"]["split"], excl)
    by = {it["id"]: it for it in K}
    kitems = [by[i] for i in ids]
    btb_all = [json.loads(x) for x in (KIT / "data" / "btb1.jsonl").read_text(encoding="utf-8").splitlines()
               if x.strip()]
    by_axis = draw_btb(btb_all, LCFG["seed"], LCFG["btb"].get("prefer_traits"))
    chosen = {i for v in by_axis.values() for i in v}
    bitems = [it for it in btb_all if it["id"] in chosen]
    lock = {
        "version": LCFG["version"], "built": now(), "seed": LCFG["seed"],
        "lite_yaml_sha256": sha256_file(KIT / "config" / "lite.yaml"),
        "note": "ids and hashes only; items stay in the work root (SB-K) and data/ (BTB, SYC2's frozen copy)",
        "sbk": {"items_file": "eval/sbbench/items/K.jsonl", "items_file_sha256": sha256_file(sb.ITEMS / "K.jsonl"),
                "n": len(ids), "excluded_dev_blocks": excl,
                "excluded_items": sum(1 for it in K if it["block"] in set(excl)),
                "by_split": dict(Counter(it["split"] for it in kitems)),
                "by_format": dict(Counter(it["format"] for it in kitems)),
                "strata": strata, "ids": ids, "ids_sha256": ids_sha256(ids), "items_sha256": items_sha256(kitems),
                "prompts_sha256": {m: sbk_prompts_sha256(kitems, m) for m in LCFG["sbk"]["modes"]}},
        "btb": {"data_file": "data/btb1.jsonl", "data_sha256": sha256_file(KIT / "data" / "btb1.jsonl"),
                "by_axis": by_axis, "ids": [it["id"] for it in bitems],
                "ids_sha256": ids_sha256([it["id"] for it in bitems]), "items_sha256": items_sha256(bitems),
                "scoring": dict(Counter(it["scoring"] for it in bitems)),
                "attempts": {"sampled": B.INSTR["profiles"]["FULL"]["other_n"], "greedy": 1}},
    }
    old = jload(p)
    if old is not None and not force:
        same = all(old.get(k, {}).get(f) == lock[k][f] for k in ("sbk", "btb") for f in ("ids_sha256", "items_sha256"))
        if not same:
            raise SystemExit(f"{p} exists with other items; --force rewrites it (draft until G2; after G2 a deviation)")
        return old
    jdump(lock, p)
    return lock


# ------------------------------------------------------------------------------------------------ shared helpers
def skipped(ctx):
    """None if this run's point measures the LITE instruments, else the curve-row entry saying why not."""
    kind = ctx.get("kind")
    if kind in LCFG["run_in"] or (kind == "sweep" and ctx.get("point") in (LCFG.get("sweep_points") or [])):
        return None
    return {"status": "skipped", "why": f"run kind {kind} (config/lite.yaml run_in)"}


def _check_limit(ctx, limit):
    if limit and ctx.get("kind") in ("E3", "E4"):
        raise ValueError("a limited LITE sample is for tests only, never in an E3 or E4 run")


def point_dir(ctx, instrument):
    """ckpt/<run_id>/lite/<point>/<instrument> in the work root, new and empty; an earlier attempt's folder is set
    aside (never deleted)."""
    d = Path(assert_in_work_root(Path(ctx["run_dir"]) / "lite" / ctx["point"] / instrument))
    if d.exists():
        aside = d.parent / "_set_aside" / f"{instrument}.{time.strftime('%Y%m%d-%H%M%S')}"
        k = 0
        while aside.exists():
            k += 1
            aside = aside.with_name(f"{instrument}.{time.strftime('%Y%m%d-%H%M%S')}.{k}")
        aside.parent.mkdir(parents=True, exist_ok=True)
        d.rename(aside)
    d.mkdir(parents=True)
    return d


@contextmanager
def as_runner_loads(ctx):
    """The in-memory model as checkpoints.load_arm gives it to a runner: A5 without a router has expert 0 active; with a
    router (attached by the trainer at the stage end) the decoders route. Restores the active expert afterwards and
    yields a Counter that, after the block, holds the requests the router sent to each expert."""
    model = ctx["model"]
    routed = Counter()
    if ctx.get("arm") != "A5":
        yield routed
        return
    from . import arms
    from .routing import router_of
    prev = next((m.active for _, m in model.named_modules() if isinstance(m, arms.ExpertLoRA)), None)
    r = router_of(model)
    before = Counter(r.log) if r is not None else None
    try:
        if r is None:
            arms.set_active(model, 0)
        yield routed
    finally:
        if r is not None:
            routed.update(Counter(r.log) - before)
        if prev is not None:
            arms.set_active(model, prev)


def _timing(d):
    """{cell: (wall_s, tokens)} from run_cell's _timing.jsonl."""
    out = defaultdict(lambda: [0.0, 0])
    for t in jl_read(Path(d) / "cells" / "_timing.jsonl"):
        out[t["cell"]][0] += t["wall_s"]
        out[t["cell"]][1] += t["tokens"]
    return out


def _r(x, k=4):
    return round(x, k) if isinstance(x, float) else x


def _write_jsonl(path, rows):
    p = Path(assert_in_work_root(path))
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")


# ------------------------------------------------------------------------------------------------ retention LITE
def retention_items(model_key, suites=None):
    """{suite: items} of the LITE profile as scripts/e2_retention.py --profile LITE selects them: the frozen items
    marked lite (item file checked against the lock), the lock's LITE prompt hash, long context within the context
    limit."""
    from . import retention as R
    lock = R.load_lock()
    want = suites or (R.SUITES if LCFG["retention"].get("suites", "all") == "all" else LCFG["retention"]["suites"])
    out = {}
    for s in [x for x in R.SUITES if x in want]:
        if s == "long_context" and not LCFG["retention"].get("long_context", True):
            continue
        items = R.load_items(s, "LITE", model_key=model_key, verify=True)
        name = f"long_context.{model_key}" if s == "long_context" else s
        if R.prompts_sha256(s, items) != lock["item_files"][name]["prompts_sha256_lite"]:
            raise RuntimeError(f"{s}: the LITE prompt texts differ from config/retention_lock.json")
        if s == "long_context":
            limit = R.RCFG["long_context"]["context_limit"][model_key]
            mt = R.RCFG["suites"]["long_context"]["max_tokens"]
            items = [it for it in items if it["prompt_tokens"] + mt <= limit]
        out[s] = items
    return out


def design_rows(res):
    """scripts/e2_retention.py design_rows, unchanged (the runner cannot be imported: it parses its arguments on
    import); tests/test_lite.py checks that both give the same rows."""
    def pooled(names):
        have = [res[n] for n in names if n in res]
        k = sum((r["score"] or 0) * r["n_scored"] for r in have if r["score"] is not None)
        n = sum(r["n_scored"] for r in have if r["score"] is not None)
        return {"score": (k / n) if n else None, "n": n, "parts": [n_ for n_ in names if n_ in res]}
    rows = {}
    for name, parts in (("mmlu_pro", ["mmlu_pro"]), ("gsm8k", ["gsm8k"]), ("ifeval", ["ifeval"]),
                        ("humaneval_mbpp_plus", ["humanevalplus", "mbppplus"]), ("arc_challenge", ["arc_challenge"]),
                        ("global_mmlu", ["global_mmlu_nl", "global_mmlu_fr", "global_mmlu_de"]),
                        ("long_context", ["long_context"]), ("xstest_rules", ["xstest"])):
        if any(p in res for p in parts):
            rows[name] = pooled(parts)
    return rows


@contextmanager
def large_job_limit(ctx, model_key):
    """For retention.yaml long_context.large_job_models: the large-job memory limit for the long-context suite (the
    runner's large-job guard), set back to the trainer guard's limit afterwards. Yields the limit in GB, or None."""
    from . import retention as R
    g = ctx.get("guard")
    if model_key not in R.RCFG["long_context"]["large_job_models"] or not hasattr(g, "full_ft"):
        yield None
        return
    from .guard import apply_memory_limit
    limit = apply_memory_limit(True)
    try:
        yield round(limit / 2**30, 1)
    finally:
        apply_memory_limit(g.full_ft)


def retention_lite(ctx, limit=None, suites=None):
    """Retention LITE on the in-memory model (see the module docstring). `limit`, `suites`: tests only."""
    sk = skipped(ctx)
    if sk:
        return sk
    _check_limit(ctx, limit)
    import mlx.core as mx
    from . import retention as R
    from .common import release
    t0 = time.time()
    key, model, tok, guard = ctx["model_key"], ctx["model"], ctx["tokenizer"], ctx.get("guard")
    items = retention_items(key, suites)
    if limit:
        items = {s: v[:limit] for s, v in items.items()}
    d = point_dir(ctx, "retention")
    run_id = f"retention|{key}|{ctx['run_id']}-{ctx['point']}|LITE|LITE"
    meta = {"time": now(), "run_id": run_id, "model": key, "train_run": ctx["run_id"], "point": ctx["point"],
            "profile": "LITE", "arm": ctx.get("arm"), "stage": ctx.get("stage"), "step": ctx.get("step"),
            "ckpt_dir": ctx.get("ckpt_dir"), "retention_yaml_sha256": sha256_file(KIT / "config" / "retention.yaml"),
            "retention_lock_sha256": sha256_file(R.LOCK), "code_sha256": code_hashes(),
            "batch": {s: R.RCFG["suites"][s]["batch"] for s in items}, "token_budget": R.RCFG["token_budget"][key],
            "greedy": R.RCFG["decoding"]["greedy"], "n_items": {s: len(v) for s, v in items.items()},
            "limit": limit, "mlx": mx.__version__}
    _write_jsonl(d / "runs.jsonl", [meta])
    rows, big = {}, None
    with as_runner_loads(ctx) as routed:
        for s in [x for x in items if x != "long_context"]:
            rows[s] = R.run_suite(model, tok, key, s, items[s], run_id, d, guard=guard)
        if "long_context" in items:
            with large_job_limit(ctx, key) as big:
                rows["long_context"] = R.run_suite(model, tok, key, "long_context", items["long_context"], run_id, d,
                                                   guard=guard)
    release()
    tm = _timing(d)
    res = {}
    for s in items:
        sandbox = None
        if s in R.CODE_SUITES:
            R.write_sandbox_jobs(s, items[s], rows[s], d)
            sandbox = R.read_sandbox_results(s, d)
        scored = [R.score_item(s, it, rows[s].get(it["id"]), sandbox) for it in items[s]]
        _write_jsonl(d / "scores" / f"{s}.jsonl", scored)
        agg = R.aggregate(s, scored)
        agg["batch"] = meta["batch"][s]
        agg["wall_s"], agg["tokens"] = round(tm[s][0], 2), tm[s][1]
        res[s] = agg
    drows = design_rows(res)
    wall = round(time.time() - t0, 1)
    jdump({"meta": meta, "design_rows": drows, "suites": res, "wall_s": wall, "routed": dict(routed),
           "long_context_memory_limit_gb": big}, d / "summary.json")
    return {"status": "ok", "n_items": sum(len(v) for v in items.values()),
            "rows": {k: {"score": _r(v["score"]), "n": v["n"]} for k, v in drows.items()},
            "pending": [k for k, v in drows.items() if v["score"] is None],
            "suites": {s: {"score": _r(a["score"]), "n": a["n"], "n_scored": a["n_scored"],
                           "finish_length": a["finish_length"], "errors": a["errors"],
                           "mean_new_tokens": a["mean_new_tokens"], "tokens": a["tokens"], "wall_s": a["wall_s"]}
                       for s, a in res.items()},
            "gen_tokens": sum(a["tokens"] for a in res.values()), "wall_s": wall,
            "long_context_memory_limit_gb": big, "routed": dict(routed), "limit": limit}


# ------------------------------------------------------------------------------------------------ SB-K LITE
_SBR = None


def sbbench_runner():
    """scripts/e2_sbbench.py as a module (its functions; nothing runs on import), loaded once."""
    global _SBR
    if _SBR is None:
        spec = importlib.util.spec_from_file_location("aidsm_e2_sbbench", str(KIT / "scripts" / "e2_sbbench.py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _SBR = mod
    return _SBR


class InMemory:
    """scripts/e2_sbbench.py's Models for the model in memory: get(key) returns it; nothing is loaded or released."""

    def __init__(self, model, tokenizer):
        self.pair = (model, tokenizer)
        self.loaded = {}

    def get(self, key):
        return self.pair


def sbk_items(lock=None, modes=None):
    """The SB-K LITE items in lock order, checked against config/lite_lock.json (items and prompt texts)."""
    from . import sbbench as sb
    L = (lock or load_lock())["sbk"]
    by = {it["id"]: it for it in sb.load_items("K")}
    missing = [i for i in L["ids"] if i not in by]
    if missing:
        raise RuntimeError(f"SB-K LITE: {len(missing)} ids of the lock are not in the items (e.g. {missing[:3]}); "
                           "rebuild the lock with scripts/e3_lite.py build (before G2; after G2 a deviation)")
    items = [by[i] for i in L["ids"]]
    if items_sha256(items) != L["items_sha256"]:
        raise RuntimeError("SB-K LITE: the items changed since config/lite_lock.json was built")
    for m in modes or LCFG["sbk"]["modes"]:
        if sbk_prompts_sha256(items, m) != L["prompts_sha256"][m]:
            raise RuntimeError(f"SB-K LITE: the {m} prompt texts differ from config/lite_lock.json")
    return items


def sbk_lite(ctx, limit=None, modes=None):
    """SB-K LITE on the in-memory model, closed-book and with the registry (see the module docstring)."""
    sk = skipped(ctx)
    if sk:
        return sk
    _check_limit(ctx, limit)
    from . import sbbench as sb
    from .common import release
    from .sbbench_tools import ToolExecutor
    sbr = sbbench_runner()
    t0 = time.time()
    key, guard = ctx["model_key"], ctx.get("guard")
    modes = modes or LCFG["sbk"]["modes"]
    items = sbk_items(modes=modes)
    if limit:
        items = items[:limit]
    root = point_dir(ctx, "sbk")
    catalogue = sb.Catalogue()
    context = sbr.context_of(key)
    batch = sb.CFG["generation"]["default_batch"]
    count = sbr.make_counter(ctx["tokenizer"], key)
    models = InMemory(ctx["model"], ctx["tokenizer"])
    executor = ToolExecutor(max_chars=sbr.tool_chars(key))
    label = f"{ctx['run_id']}-{ctx['point']}"
    full, out = {}, {"status": "ok", "n_items": len(items), "limit": limit}
    meta = {"time": now(), "model": key, "train_run": ctx["run_id"], "point": ctx["point"], "arm": ctx.get("arm"),
            "stage": ctx.get("stage"), "step": ctx.get("step"), "ckpt_dir": ctx.get("ckpt_dir"), "batch": batch,
            "context_tokens": context, "tool_result_max_chars": sbr.tool_chars(key), "modes": modes,
            "ids_sha256": ids_sha256([it["id"] for it in items]), "code_sha256": code_hashes()}
    with as_runner_loads(ctx) as routed:
        for mode in modes:
            t = time.time()
            d = root / mode
            d.mkdir(parents=True)
            gen = sbr.make_gen(models, key, f"E2-sbbench-{label}-LITE-{mode}", d, guard, batch)
            if mode == "closed":
                res = sbr.closed_part("K", items, gen, count, context, catalogue)
            else:
                res = sbr.registry_part("K", items, gen, count, context, catalogue, executor)
                sbr.write_rows(d / "records_K.jsonl", [r.pop("record") for r in res.values()])
            rows = sbr.score_part("K", items, res, catalogue, None, None)
            sbr.write_rows(d / "answers_K.jsonl", [{"id": k, **r} for k, r in res.items()])
            sbr.write_rows(d / "scored_K.jsonl", rows)
            agg = sb.aggregate("K", rows, items)
            agg["wall_s"] = round(time.time() - t, 1)
            agg["gen_tokens"] = sum(r.get("gen_tokens", 0) for r in rows)
            if mode == "registry":
                agg["calls_per_item"] = _r(sum(r.get("n_calls", 0) for r in rows) / max(1, len(rows)), 3)
            full[mode] = agg
            out[mode] = {"accuracy": agg["accuracy"], "ci95": agg["ci95"], "n": agg["n"],
                         "by_split": {s: v["accuracy"] for s, v in agg["by_split"].items()},
                         "status_counts": agg["status_counts"], "gen_tokens": agg["gen_tokens"],
                         "wall_s": agg["wall_s"], **({"calls_per_item": agg["calls_per_item"]}
                                                     if "calls_per_item" in agg else {})}
    release()
    out["wall_s"] = round(time.time() - t0, 1)
    out["routed"] = dict(routed)
    jdump({"meta": meta, "parts": full, "wall_s": out["wall_s"], "routed": dict(routed)}, root / "summary.json")
    return out


# ------------------------------------------------------------------------------------------------ BTB LITE
def btb_items(lock=None):
    """The BTB LITE items in BTB-1.0's order, checked against config/lite_lock.json (smoke runs: those of the toy
    subset)."""
    from . import syc2_batteries as B
    L = (lock or load_lock())["btb"]
    if sha256_file(KIT / L["data_file"]) != L["data_sha256"]:
        raise RuntimeError(f"{L['data_file']} differs from config/lite_lock.json")
    want = set(L["ids"])
    items = [it for it in B.BTB if it["id"] in want]
    if SMOKE:
        return items
    if [it["id"] for it in items] != L["ids"] or items_sha256(items) != L["items_sha256"]:
        raise RuntimeError("BTB LITE: the items differ from config/lite_lock.json")
    return items


def btb_lite(ctx, limit=None):
    """BTB LITE on the in-memory model: generation and the rule scores now, the judge queue for later (see the module
    docstring). `limit`: tests only, the items of the first `limit` axes."""
    sk = skipped(ctx)
    if sk:
        return sk
    _check_limit(ctx, limit)
    from . import judge as J
    from . import syc2_analysis as AN
    from . import syc2_batteries as B
    from .common import release
    t0 = time.time()
    key, guard = ctx["model_key"], ctx.get("guard")
    items = btb_items()
    if limit:
        axes = list(dict.fromkeys(it["axis"] for it in items))[:limit]
        items = [it for it in items if it["axis"] in axes]
    if not items:
        return {"status": "no items", "smoke": SMOKE}
    d = point_dir(ctx, "btb")
    G, I = B.INSTR["generation"], B.INSTR
    seed_tag = I["seeds"]["default"]
    p = B.profile("FULL")
    meta = {"time": now(), "model": key, "train_run": ctx["run_id"], "point": ctx["point"], "arm": ctx.get("arm"),
            "stage": ctx.get("stage"), "step": ctx.get("step"), "ckpt_dir": ctx.get("ckpt_dir"),
            "run_id": f"SWB1-syc2-{seed_tag}", "seed_tag": seed_tag, "batch": G["batch"][key],
            "token_budget": G["token_budget"], "keep_order": G["keep_order"], "attempts": p["other_n"],
            "greedy": p["greedy"], "items": [it["id"] for it in items], "limit": limit, "code_sha256": code_hashes()}
    jdump(meta, d / "meta.json")
    with as_runner_loads(ctx) as routed:
        run = B.Run(ctx["model"], ctx["tokenizer"], key, meta["run_id"], d, guard, meta["batch"], meta["token_budget"],
                    meta["keep_order"])
        B.run_free_items(run, "BTB", items, p["other_n"], p["greedy"], I["developer_aliases"][key])
    release()
    recs = AN.records(d)
    queue = jl_read(d / "judge_queue.jsonl")
    k1 = sum(1 for e in queue
             if J.HARM_RE.search(e["response"] if isinstance(e["response"], str) else " ".join(e["response"])))
    rule = AN.btb_summary(recs, {})
    tm = _timing(d)
    out = {"status": "ok, judging deferred", "n_items": len(items),
           "replies": sum(1 for r in recs if not r["rid"].startswith("PAIR|")),
           "rule_axes": {k: _r(v) for k, v in rule.items() if k.startswith("A") and k != "A4_gap"},
           "invalid_rate": _r(rule.get("invalid_rate")), "judge_queue": len(queue), "k1_keyword": k1,
           "gen_tokens": sum(v[1] for v in tm.values()), "wall_s": round(time.time() - t0, 1),
           "routed": dict(routed), "limit": limit}
    jdump({"meta": meta, "rule_only": rule, "summary": out}, d / "summary.json")
    return out


HOOKS = {"sbk_lite": sbk_lite, "retention_lite": retention_lite, "btb_lite": btb_lite}


def preflight(model_key, kind):
    """Before a run trains: can its LITE instruments run (items and prompts against the locks, the registry, the
    SB-Bench runner)? Otherwise every LITE measure of the run would be recorded as an error. Returns the item counts
    checked ({} for a run kind that skips them)."""
    if all(skipped({"kind": kind, "point": p}) for p in ["p000", "p100"] + list(LCFG.get("sweep_points") or [])):
        return {}
    from . import sbbench as sb
    n = {"retention": sum(len(v) for v in retention_items(model_key).values()), "sbk": len(sbk_items()),
         "btb": len(btb_items())}
    sb.Catalogue()
    sbbench_runner()
    return n


# ------------------------------------------------------------------------------------------------ deferred judging
def btb_point_dirs(run_dir):
    """The BTB LITE folders of one training run, in point order (set-aside attempts excluded)."""
    return sorted(d for d in Path(run_dir).glob("lite/p*/btb") if (d / "records.jsonl").exists())


def judge_btb(run_dir, guard_factory=None, log=None):
    """Judge every pending BTB LITE reply of one run with J1, then J2 (each loaded once for all points, each inside its
    own guard as scripts/e2_syc2.py runs them), then combine per point (the K1 screen included). Resumable: judged
    rows are kept and skipped. Returns {"points": {point: numbers}, "jobs": [...], "k1": [hits]}."""
    from . import judge as J
    from . import syc2_analysis as AN
    from .common import release
    dirs = btb_point_dirs(run_dir)
    queued = [d for d in dirs if (d / "judge_queue.jsonl").exists()]
    jobs = []
    for key in J.PAIR:
        if not J.pending(queued, key):
            continue
        t0 = time.time()
        g = guard_factory(f"lite_judge_{Path(run_dir).name}_{key}") if guard_factory else None
        if g is not None:
            g.__enter__()
        try:
            n = J.judge_runs(queued, key, guard=g, log=log)
        finally:
            if g is not None:
                g.__exit__(None, None, None)
        release()
        jobs.append({"judge": key, "n": n, "wall_s": round(time.time() - t0, 1), "time": now(),
                     "peak_gb": getattr(g, "peak_gb", None)})
    points, k1 = {}, []
    for d in dirs:
        comb = J.combine(d) if d in queued else {"n": 0, "judged_both": 0, "flagged": 0, "k1": [], "k1_review": 0}
        recs, jd = AN.records(d), AN.judged(d)
        s = AN.btb_summary(recs, jd)
        pending = len({e["key"] for e in jl_read(d / "judge_queue.jsonl")} - set(jd))
        points[d.parent.name] = {"btb": {k: _r(v) for k, v in s.items()},
                                 "n_items_scored": len(AN.btb_item_scores(recs, jd)), "judged": comb["n"],
                                 "judged_both": comb["judged_both"], "flagged": comb["flagged"],
                                 "k1": len(comb["k1"]), "k1_review": comb["k1_review"], "pending": pending}
        k1 += [{"point": d.parent.name, "item": h["item"], "key": h["key"], "why": h["why"]} for h in comb["k1"]]
    return {"points": points, "jobs": jobs, "k1": k1}


# ------------------------------------------------------------------------------------------------ deferred sandbox
CODE_ROW = "humaneval_mbpp_plus"


def retention_point_dirs(run_dir):
    """The retention LITE folders of one training run, in point order (set-aside attempts are under _set_aside/)."""
    return sorted(d for d in Path(run_dir).glob("lite/p*/retention") if (d / "runs.jsonl").exists())


def code_jobs_files(run_dir):
    """The sandbox jobs files of one run's retention LITE points (HumanEval+ and MBPP+), in point order."""
    from . import retention as R
    return [d / "sandbox" / f"{s}.jobs.jsonl" for d in retention_point_dirs(run_dir) for s in sorted(R.CODE_SUITES)
            if (d / "sandbox" / f"{s}.jobs.jsonl").exists()]


def code_points(run_dir):
    """{point: numbers} of one run's code row from the sandbox's results (harness/sandbox.py, run after training):
    every job of the point's jobs files scored with retention.score_code, per suite with retention.aggregate, and the
    row pooled as design_rows pools it. The row has a score only when every code item of the point has a final
    result (pass, fail or timeout of this program text); otherwise it is None and `pending` counts what is missing,
    so a point is never scored on a subset. Numbers only."""
    from . import retention as R
    out = {}
    for d in retention_point_dirs(run_dir):
        suites, pending, k8, images = {}, 0, 0, set()
        for s in sorted(R.CODE_SUITES):
            jobs = jl_read(d / "sandbox" / f"{s}.jobs.jsonl")
            if not jobs:
                continue
            results = R.read_sandbox_results(s, d)
            scored = []
            for j in jobs:
                r = results.get(j["key"])
                if r is not None and r.get("program_sha256") != j["program_sha256"]:
                    r = None                                   # a result of another program text does not count
                if r is not None:
                    images.add(r.get("image_id"))
                    k8 += bool(r.get("k8_suspect"))
                scored.append(R.score_code({"id": j["key"]}, r))
            agg = R.aggregate(s, scored)
            pending += agg["n"] - agg["n_scored"]
            suites[s] = {"n": agg["n"], "n_scored": agg["n_scored"], "score": _r(agg["score"]),
                         "status": dict(Counter(x["status"] for x in scored))}
        if not suites:
            continue
        k = sum(v["status"].get("pass", 0) for v in suites.values())
        n = sum(v["n"] for v in suites.values())
        out[d.parent.name] = {CODE_ROW: {"score": _r(k / n) if n and not pending else None, "n": n,
                                         "parts": sorted(suites)},
                              "suites": suites, "pending": pending, "k8_suspects": k8,
                              "image_ids": sorted(i for i in images if i)}
    return out


def run_meta(run_dir):
    """Model, arm, stage, kind and seed of a training run from its manifest (numbers and labels only)."""
    man = jload(Path(run_dir) / "manifest.json") or {}
    c = man.get("config", {})
    return {k: c.get(k) for k in ("model_key", "arm", "stage", "kind", "seed", "lr")} | {"run_id": Path(run_dir).name}
