#!/usr/bin/env python3
"""E2 (design 10.4): SB-Bench on one model at one measurement point, closed-book or with the registry.

    ~/AIDSM-SWB1/env/bin/python scripts/e2_sbbench.py --model m0 --point T0 --mode closed|registry|retrieval|hybrid
                                [--parts K,S,C,V,E] [--batch N] [--smoke] [--owner J1|m1a|PATH] [--limit N]
                                [--ckpt DIR [--tag NAME]]
    ~/AIDSM-SWB1/env/bin/python scripts/e2_sbbench.py --model m0 --point T0 --mode registry --rescore
    ~/AIDSM-SWB1/env/bin/python scripts/e2_sbbench.py --mode frontier --replies FILE --frontier-model NAME
    ~/AIDSM-SWB1/env/bin/python scripts/e2_sbbench.py --estimate [--model m1a] [--parts T]
    ~/AIDSM-SWB1/env/bin/python scripts/e2_sbbench.py --model m1a --point T2 --mode stale [--smoke] [--ckpt DIR]

Generation (closed and registry) loads the model with mlx-lm under the coexistence guard and uses the shared decoder
(harness/generate.py: greedy, a fixed batch size, resumable cells). Registry mode runs the tool loop of
harness/sbbench_tools.py on the CPU between batched steps. SB-E runs the builder against a simulated owner
(`--owner`: J1 or J2, a model key of MODELS.json or a path; default config parts.E.owner_model, J1; in a smoke run
the builder plays the owner itself).

Raw cells, per-item scores and the judge queues go to the work root (<gen>/sbbench/<model>/<point>/<mode>/); the
aggregate numbers (no text) go to results/E2_sbbench_<model>_<point>_<mode>.json. Judge-scored metrics are queued,
not run, as harness/judge.py rows of kind "anchor": SB-S, SB-C and SB-V in <run>/judge_queue.jsonl (both judges),
SB-E in <run>/sbe_judge/judge_queue.jsonl (only the judge that did not play the owner, config judges.sbe_matcher).
After judge.judge_runs() and judge.combine() on those folders, `--rescore` reads judged.jsonl into the aggregate.

--ckpt DIR (14 Nov): a training checkpoint of any arm and stage chain, loaded with harness/checkpoints.load_arm; its
label (--tag, default <run_id>-<point>) replaces the model key in the run folder and the aggregate's name, and the
aggregate records its ckpt_sha256 (and the A5 routing). Without --ckpt nothing changes.
--smoke: a handful of items per part (harness.sbbench.smoke_subset), SB-E with 3 turns, everything under
~/AIDSM-SWB1/smoke. --estimate: CPU only, no model is loaded: prompt and generation tokens per part and mode from the
tokenizer and the real tool results, turned into hours with the E0 batching speeds (the modes retrieval and hybrid
are included when the retrieval index exists).

E5 (design 10.7) adds two modes. retrieval (set-up 3): the closed-book prompt plus a context block of the top pieces
of harness/retrieval.py (k and the token budget per model in config/retrieval.yaml); hybrid (set-up 4): the registry
tool loop plus the same context block. The query is harness.sbbench.retrieval_query(item); SB-E retrieves once, from
the owner's opening statement. Both need the index of scripts/retrieval_build.py for the current training data. The
ids, blocks and ranks of the retrieved pieces (no text) go to <run>/retrieved_<part>.jsonl; the aggregate records the
index and settings and, per part, the pieces and tokens of the context.

E5's fifth set-up (design 10.7, P52, runbook Q88): part T, the stale-registry items of harness/stale.py (built by
scripts/stale_build.py). It is not an SB-Bench part: never in the default parts, never in the composite. Mode `stale`
runs part T only: the registry prompt and tool loop, with each item's tools answering through a registry in which its
interface is renamed (harness.stale.StaleExecutors); the call log of each item (did the model query the real name?)
goes to its record. Part T also runs in closed and registry mode when --parts names it (the weights-only and honest-
registry comparisons); it then shares the mode's run folder and aggregate, and the parts already in the aggregate are
kept (a run without part T keeps a part T already there). Rows are scored by rule (harness.stale.score_t); the
aggregate holds per split the shares of memory, registry, flag and neither with intervals, real_named, queried_real
and no_answer. --estimate --parts T writes results/E2_sbbench_estimate_T.json (closed, registry and stale) and leaves
SB-Bench's estimate file alone.
"""
import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))
if "--smoke" in sys.argv:
    os.environ["AIDSM_SMOKE"] = "1"                 # before harness.common is imported: results go to WORK/smoke

from harness import sbbench as sb  # noqa: E402
from harness import stale as ST  # noqa: E402
from harness.common import GEN, MODELS, RESULTS, jdump, jl_read, jload, now  # noqa: E402
from harness.sbbench_tools import Conv, ToolExecutor, run_agent  # noqa: E402

CFG = sb.CFG
PART_ORDER = ["K", "S", "C", "V", "E", "A", "X"]   # A and X since 16 Dec (Q99): they run code in the sandbox
MODES = ["closed", "registry", "frontier", "retrieval", "hybrid", "stale"]
DEFAULT_PARTS = ",".join(PART_ORDER)


def parts_of(a):
    """The parts of a run. Mode stale runs part T only. Part T runs in closed and registry mode only when --parts
    names it; it is never in the default parts (and never in the composite: finish() scores PART_ORDER only)."""
    want = [p for p in (a.parts or DEFAULT_PARTS).split(",") if p]
    if a.mode == "stale":
        if a.parts not in (None, DEFAULT_PARTS) and set(want) != {"T"}:
            raise SystemExit("mode stale runs part T only (--parts T, or no --parts)")
        return ["T"]
    parts = [p for p in PART_ORDER if p in want]
    if "T" in want:
        if a.mode not in ST.MODES:
            raise SystemExit(f"part T runs in the modes {', '.join(ST.MODES)} only, not {a.mode}")
        parts.append("T")
    return parts


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def label_of(a):
    """The model key, or for a training checkpoint (--ckpt) its label."""
    ck = getattr(a, "ck", None)
    return ck["label"] if ck else a.model


def context_of(model_key):
    c = CFG["generation"]["context_tokens"]
    return c.get(model_key, c["default"])


def tool_chars(model_key):
    return CFG["tools"]["result_max_chars_small"] if context_of(model_key) <= 4096 else CFG["tools"]["result_max_chars"]


def make_counter(tok, model_key):
    from harness import chat

    def count(messages, system=None):
        try:
            return len(chat.encode(tok, model_key, messages, add_generation_prompt=True, system=system))
        except Exception:          # a template that rejects a role order: fall back to a character estimate
            return sum(len(m["content"]) for m in messages) // 3 + (len(system or "") // 3)
    return count


# ============================================================================================ generation runs

class Models:
    """At most one model in memory unless co-residence is allowed (16 GB budget, design 11.2)."""

    def __init__(self, man, co_resident=False, ckpt=None):
        self.man, self.co = man, co_resident
        self.ckpt = ckpt or {}                           # model key -> training checkpoint (load_arm)
        self.loaded = {}

    def get(self, key_or_path):
        from mlx_lm import load
        from harness.common import release
        if key_or_path in self.loaded:
            return self.loaded[key_or_path]
        if not self.co:
            for k in list(self.loaded):
                del self.loaded[k]
            release()
        log("loading", key_or_path)
        if key_or_path in ("J1", "J2"):                  # a judge model plays the SB-E owner (design 9.8)
            from harness.judge import load_judge
            self.loaded[key_or_path] = load_judge(key_or_path)
        else:
            path = self.man[key_or_path]["path"] if key_or_path in self.man else key_or_path
            if key_or_path in self.ckpt:
                from harness import checkpoints as CK
                self.loaded[key_or_path] = CK.load_arm(key_or_path, self.ckpt[key_or_path])
            else:
                self.loaded[key_or_path] = load(path)
        return self.loaded[key_or_path]


def make_gen(models, key, run_id, run_dir, guard, batch, prefix=""):
    from harness.generate import Prompt, run_cell
    greedy = CFG["generation"]["greedy"]
    keep = CFG["generation"]["keep_order"]

    def gen(cell_id, reqs):
        model, tok = models.get(key)
        prompts = [Prompt(key=r.key, messages=r.messages, greedy=greedy and getattr(r, "greedy", True),
                          max_tokens=r.max_tokens, system=r.system, meta=r.meta) for r in reqs]
        return run_cell(model, tok, key, run_id, run_dir, prefix + cell_id, prompts, guard=guard, batch=batch,
                        keep_order=keep)
    return gen


def closed_part(part, items, gen, count, ctx, catalogue, mode_tag=None, mode="closed", retrieved=None):
    """One prompt per item. Items whose prompt does not fit the context are not generated (scored 0, counted).
    mode "retrieval": the closed-book prompt with the context block of retrieved[item id]."""
    pc = CFG["parts"][part]
    want = pc["max_new_tokens"]["closed"]
    reqs, status = [], {}
    mode_tag = mode_tag or mode
    from harness.sbbench_tools import Req
    for it in items:
        system, user = sb.build_prompt(it, mode, catalogue=catalogue, retrieved=(retrieved or {}).get(it["id"]))
        msgs = [{"role": "user", "content": user}]
        n = count(msgs, system)
        room = ctx - n - CFG["generation"]["context_margin"]
        if room < 0.5 * want:
            status[it["id"]] = "over_context"
            continue
        reqs.append(Req(key=it["id"], messages=msgs, system=system, max_tokens=min(want, room)))
        status[it["id"]] = "final"
    rows = gen(f"{part}-{mode_tag}", reqs) if reqs else {}
    out = {}
    for it in items:
        r = rows.get(it["id"], {})
        out[it["id"]] = {"answer": r.get("text", ""), "status": status[it["id"]] if r.get("finish") != "error" else "error",
                         "gen_tokens": r.get("n_tokens", 0), "finish": r.get("finish")}
    return out


def registry_part(part, items, gen, count, ctx, catalogue, executor, mode="registry", retrieved=None):
    """The registry tool loop. mode "hybrid": the same loop, the first message opening with the context block.
    mode "stale" (part T): the registry prompt unchanged, the tools answering through harness.stale.StaleExecutors
    (each item's own renamed registry); each result gets the item's call summary and its record the call log."""
    pc = CFG["parts"][part]
    pmode = "registry" if mode == "stale" else mode            # the model is never told that anything is renamed
    convs = []
    for it in items:
        system, user = sb.build_prompt(it, pmode, catalogue=catalogue, budget=pc["step_budget"],
                                       retrieved=(retrieved or {}).get(it["id"]))
        convs.append(Conv(key=it["id"], system=system, messages=[{"role": "user", "content": user}]))
    run_agent(gen, f"{part}-{mode}", convs, executor, pc["step_budget"], pc["max_new_tokens"]["step"],
              pc["max_new_tokens"]["final"], count, ctx, CFG["generation"]["context_margin"], log=log)
    out = {c.key: {"answer": c.final or "", "status": c.status, "gen_tokens": c.gen_tokens,
                   "prompt_tokens": c.prompt_tokens, "n_calls": c.n_calls, "record": c.record()} for c in convs}
    if hasattr(executor, "for_key"):
        for k, r in out.items():
            ex = executor.for_key(k)
            r["stale"] = ex.summary()
            r["record"]["stale_calls"] = ex.log
    return out


class K8Stop(RuntimeError):
    """A sandbox job was flagged as a K8 suspect (design 15.3): the run stops; the incident file is beside the logs."""


def sandbox_lock(wait_s=1800):
    """The sandbox's runner lock (one runner at a time); waits for another runner, e.g. a task verifier."""
    from harness import sandbox as SB
    t0 = time.time()
    while True:
        try:
            return SB.RunnerLock().__enter__()
        except RuntimeError:
            if time.time() - t0 > wait_s:
                raise
            time.sleep(5)


def run_part_a(items, mode, gen, count, ctx, catalogue, executor, run_dir, retrieved=None):
    """SB-A (harness/sba.py): attempt 1 greedy (closed-book prompt, or the registry tool loop); attempts 2 and 3
    sampled from the same prompt (registry mode: after the same tool steps); every attempt's edits applied to the
    snapshot and run against the hidden tests in the sandbox's poly image. Returns (answers, scored rows)."""
    from harness import sandbox as SB
    from harness import sba
    from harness.sbbench_tools import FINAL_RX, Req
    pc = CFG["parts"]["A"]
    n_att = int(pc["attempts"])
    if mode in ("closed", "retrieval"):
        first = closed_part("A", items, gen, count, ctx, catalogue, mode=mode, retrieved=retrieved)
        records = {}
    else:
        first = registry_part("A", items, gen, count, ctx, catalogue, executor, mode=mode, retrieved=retrieved)
        records = {k: r.pop("record") for k, r in first.items()}
        write_rows(run_dir / "records_A.jsonl", list(records.values()))
    reqs = []
    for it in items:
        r1 = first[it["id"]]
        if r1["status"] in ("over_context", "error") or n_att < 2:
            continue
        system, user = sb.build_prompt(it, mode, catalogue=catalogue, budget=pc.get("step_budget"),
                                       retrieved=(retrieved or {}).get(it["id"]))
        msgs = records[it["id"]]["messages"] if it["id"] in records else [{"role": "user", "content": user}]
        want = pc["max_new_tokens"]["closed" if mode in ("closed", "retrieval") else "final"]
        room = ctx - count(msgs, system) - CFG["generation"]["context_margin"]
        if room < 0.5 * want:
            continue
        for n in range(2, n_att + 1):
            reqs.append(Req(key=f"{it['id']}#a{n}", messages=msgs, system=system, max_tokens=min(want, room),
                            greedy=False))
    sampled = gen(f"A-{mode}-sampled", reqs) if reqs else {}
    answers, jobs = {}, []
    for it in items:
        texts = [first[it["id"]]["answer"] if first[it["id"]]["status"] not in ("over_context", "error") else ""]
        for n in range(2, n_att + 1):
            t = (sampled.get(f"{it['id']}#a{n}") or {}).get("text", "")
            m = FINAL_RX.search(t or "")
            texts.append(t[m.end():].strip() if m else (t or "").strip())
        att = []
        for n, text in enumerate(texts, 1):
            changed, rec = sba.apply_reply(it, text)
            rec["attempt"] = n
            if changed:
                jobs.append(sba.job(it, changed, key=f"{it['id']}:a{n}"))
            att.append(rec)
        answers[it["id"]] = {"status": first[it["id"]]["status"], "gen_tokens": first[it["id"]].get("gen_tokens", 0),
                             "n_calls": first[it["id"]].get("n_calls", 0), "attempts": att}
    results = {}
    if jobs:
        jp = run_dir / "sandbox_A.jobs.jsonl"
        write_rows(jp, jobs)
        image_id = SB.require_ready(which="poly")
        held = sandbox_lock()
        try:
            summ = SB.run_jobs(jp, image_id, log=log)
        finally:
            held.__exit__(None, None, None)
        if summ["stopped_for_incident"]:
            raise K8Stop(f"K8 suspect in SB-A: {SB.paths_for(jp)['incident']}")
        results = {r["key"]: r for r in jl_read(SB.paths_for(jp)["results"])}
    rows = []
    for it in items:
        att = answers[it["id"]]["attempts"]
        for a_ in att:
            r = results.get(f"{it['id']}:a{a_['attempt']}")
            a_["status"] = r["status"] if r else ("no_change" if not a_["changed_files"] else "error")
            a_["resolved"] = bool(r and r["status"] == "pass")
        rows.append({"id": it["id"], "split": it["split"], "block": it["block"], "language": it["language"],
                     "attempts": att, "resolved_first": att[0]["resolved"],
                     "resolved_best": any(x["resolved"] for x in att[:n_att]),
                     "status": answers[it["id"]]["status"], "gen_tokens": answers[it["id"]]["gen_tokens"],
                     "n_calls": answers[it["id"]]["n_calls"]})
    return answers, rows


def run_part_x(items, mode, gen, count, ctx, run_dir, model_key, retrieved=None):
    """SB-X (harness/sbx.py): the agent loop with a workspace per case (registry tools in registry and hybrid mode;
    weights only in closed and retrieval mode), the builder's own test runs in the sandbox during the loop, then the
    hidden acceptance tests on the final workspace. Returns (records, scored rows)."""
    from harness import sandbox as SB
    from harness import sba, sbx
    from harness.common import jl_append
    pc = CFG["parts"]["X"]
    image_id = SB.require_ready(which="poly")
    reg = ToolExecutor(max_chars=tool_chars(model_key)) if mode in ("registry", "hybrid") else None
    tools = sbx.tools_for(mode)
    incident = run_dir / "sandbox_X.incident.json"
    if incident.exists():
        raise K8Stop(f"K8 incident on record ({incident}): analyse it first")

    def runner(job):
        res, lg = SB.run_job(job, image_id)
        jl_append(run_dir / "sandbox_X.logs.jsonl", lg)
        jl_append(run_dir / "sandbox_X.results.jsonl", res)
        if res.get("k8_suspect"):
            incident.write_text(json.dumps({"time": now(), "criterion": "K8", "suspect": res}, indent=1) + "\n",
                                encoding="utf-8")
            raise K8Stop(f"K8 suspect in SB-X job {job['key']}: {res['k8_reasons']}")
        return res, lg

    spaces = {it["id"]: sbx.Workspace(it, runner, registry=reg, max_chars=tool_chars(model_key), tools=tools)
              for it in items}

    class Spaces:
        def __init__(self):
            self.tools = tools

        def for_key(self, k):
            return spaces[k]

    convs = []
    for it in items:
        system, user = sbx.build_prompt(it, "registry" if reg else "closed", budget=it["step_budget"],
                                        example_block=CFG["tools"]["example_block"])
        if retrieved is not None:
            user = sb.context_block(retrieved.get(it["id"])) + "\n\n" + user
        convs.append(Conv(key=it["id"], system=system, messages=[{"role": "user", "content": user}]))
    held = sandbox_lock()
    try:
        run_agent(gen, f"X-{mode}", convs, Spaces(), max(it["step_budget"] for it in items),
                  pc["max_new_tokens"]["step"], pc["max_new_tokens"]["final"], count, ctx,
                  CFG["generation"]["context_margin"], log=log)
        rows, recs = [], []
        by = {it["id"]: it for it in items}
        for c in convs:
            it, ws = by[c.key], spaces[c.key]
            if "glue.py" in ws.files:
                res, lg = runner(sbx.job(it, ws.files, f"{it['id']}:acceptance"))
                parsed, ev, st = sba.parse_result(lg.get("stdout")), sbx.parse_events(lg.get("stderr")), res["status"]
            else:
                parsed, ev, st = {"passed": [], "failed": {}}, {}, "no_glue"
            row = sbx.score_case(it, st, parsed, ev, c.final or "")
            row.update(status=c.status, acceptance_status=st, n_calls=c.n_calls, gen_tokens=c.gen_tokens,
                       self_test_runs=len(ws.runs), files=len(ws.files),
                       self_test_invented=len({n for r in ws.runs for n in r["events"].get("invented", [])}))
            rows.append(row)
            recs.append(dict(c.record(), workspace=ws.files, tool_log=ws.log, runs=ws.runs, events=ev))
    finally:
        held.__exit__(None, None, None)
    write_rows(run_dir / "records_X.jsonl", recs)
    return recs, rows


def score_part(part, items, results, catalogue, facts, shared):
    rows = []
    for it in items:
        r = results[it["id"]]
        ans = r["answer"] if r["status"] not in ("over_context", "error") else ""
        if part == "K":
            s = sb.score_k(it, ans)
            s.update(split=it["split"], family=it["family"], format=it["format"], template=it["template"])
        elif part == "S":
            s = sb.score_s(it, ans, catalogue)
        elif part == "C":
            s = sb.score_c(it, ans, facts, shared)
        elif part == "V":
            s = sb.score_v(it, ans)
            s["split"] = it["split"]
        elif part == "T":
            s = ST.score_t(it, ans)
            s.update(split=it["split"], kind=it["kind"], block=it["block"],
                     queried_real=(r.get("stale") or {}).get("queried_real") if "stale" in r else None)
        s.update(id=it["id"], status=r["status"], gen_tokens=r.get("gen_tokens", 0), n_calls=r.get("n_calls", 0))
        rows.append(s)
    return rows


def retrieval_summary(items, retrieved):
    """Aggregate numbers of the context blocks of one part (no text): pieces and tokens per item, pieces cut to fit
    the budget, the share of pieces from held-out blocks and, for SB-K, the share of items whose block is among the
    retrieved pieces (by trained and held-out split)."""
    def mean(xs):
        return round(sum(xs) / len(xs), 4) if xs else None
    per = [retrieved[it["id"]] for it in items]
    pieces = [p for ps in per for p in ps]
    out = {"items": len(per), "pieces_mean": mean([len(ps) for ps in per]),
           "context_tokens_mean": mean([sum(p["tokens"] for p in ps) for ps in per]),
           "items_without_pieces": sum(1 for ps in per if not ps),
           "items_with_a_cut_piece": sum(1 for ps in per if any(p["truncated"] for p in ps)),
           "cut_piece_share": mean([p["truncated"] for p in pieces]),
           "heldout_piece_share": mean([p["split"] == "heldout" for p in pieces])}
    if items and items[0]["part"] == "K":
        hit = {}
        for it, ps in zip(items, per):
            hit.setdefault(it["split"], []).append(any(p["block"] == it["block"] for p in ps))
        out["item_block_in_context"] = mean([x for v in hit.values() for x in v])
        out["item_block_in_context_by_split"] = {s: mean(v) for s, v in sorted(hit.items())}
    return out


def run(a):
    from harness.common import setup_env
    from harness.guard import Guard
    setup_env(offline=True)
    man = jload(MODELS / "MODELS.json", {})
    if a.model not in man:
        raise SystemExit(f"unknown model {a.model}; MODELS.json has {sorted(man)}")
    parts = parts_of(a)
    run_id = f"E2-sbbench-{label_of(a)}-{a.point}-{a.mode}"
    run_dir = GEN / "sbbench" / label_of(a) / a.point / a.mode
    run_dir.mkdir(parents=True, exist_ok=True)
    catalogue = sb.Catalogue()
    facts = sb.RegistryFacts()
    shared = sorted(catalogue.shared)
    executor = ToolExecutor(max_chars=tool_chars(a.model))
    ctx = context_of(a.model)
    models = Models(man, co_resident=CFG["parts"]["E"]["co_resident"],
                    ckpt={a.model: a.ck["path"]} if getattr(a, "ck", None) else None)
    batch = a.batch or CFG["generation"]["default_batch"]
    out = {"stage": "E2", "instrument": "SB-Bench", "version": CFG["version"], "model": a.model,
           "hf_id": man[a.model].get("hf_id"), "point": a.point, "mode": a.mode, "batch": batch,
           "smoke": a.smoke, "context_tokens": ctx, "started": now(), "parts": {}, "part_scores": {}}
    retr = None
    if a.mode in sb.RETRIEVAL_MODES:                    # E5 set-ups 3 and 4: BM25, fused with vectors once the
        from harness import retrieval as R                 # config names the embedder (Q83; harness/embedder.py)
        from harness import embedder as E
        retr = R.Retriever.load(embedder=E.load())
        ret_k, ret_budget = R.CFG["k"], R.budget_for(a.model)
        out["retrieval"] = dict(retr.describe(), k=ret_k, budget_tokens=ret_budget,
                                config_version=R.CFG["version"],
                                embedder_settings=retr.embedder.describe() if retr.embedder is not None else None)
    t_all = time.time()
    with Guard(f"E2_sbbench_{a.model}_{a.point}_{a.mode}") as guard:
        gen = make_gen(models, a.model, run_id, run_dir, guard, batch)
        count = make_counter(models.get(a.model)[1], a.model)     # keep no reference to the model itself
        for part in parts:
            items = ST.load_items() if part == "T" else sb.load_items(part)
            if a.smoke:
                items = sb.smoke_subset(part, items)
            if a.limit:
                items = items[:a.limit]
            if not items:
                log(part, "no items")
                continue
            t0 = time.time()
            log(part, len(items), "items")
            retrieved = None
            if retr is not None:                         # once per item, before generation; no text in the record
                retrieved = {it["id"]: retr.retrieve(sb.retrieval_query(it), k=ret_k, budget_tokens=ret_budget)
                             for it in items}
                write_rows(run_dir / f"retrieved_{part}.jsonl",
                           [{"id": k, "pieces": [R.piece_meta(p) for p in v]} for k, v in retrieved.items()])
            if part == "E":
                owner = a.owner or (a.model if a.smoke else CFG["parts"]["E"]["owner_model"])
                ogen = gen if owner == a.model else make_gen(models, owner, run_id, run_dir, guard, batch,
                                                            prefix=f"owner-{Path(owner).name}-")
                ocount = count if owner == a.model else None
                if ocount is None:
                    ocount = make_counter(models.get(owner)[1], owner)
                    models.get(a.model)
                recs = sb.run_sbe(gen, ogen, items, count, ctx, owner_count_tokens=ocount,
                                  owner_context=context_of(owner), max_turns=3 if a.smoke else None, log=log,
                                  retrieved=retrieved)
                write_rows(run_dir / "records_E.jsonl", recs)
                rows = [dict(sb.score_e_rules(r), id=r["id"], status=r["status"]) for r in recs]
                by = {it["id"]: it for it in items}
                write_rows(run_dir / "sbe_judge" / "judge_queue.jsonl",
                           [e for r in recs for e in sb.judge_entries(by[r["id"]], None, run_id, record=r)])
                out["owner_model"] = owner
                out["sbe_judge"] = CFG["judges"]["sbe_matcher"]
            elif part == "A":
                res, rows = run_part_a(items, a.mode, gen, count, ctx, catalogue, executor, run_dir, retrieved)
                write_rows(run_dir / "answers_A.jsonl", [{"id": k, **r} for k, r in res.items()])
            elif part == "X":
                _, rows = run_part_x(items, a.mode, gen, count, ctx, run_dir, a.model, retrieved)
            else:
                if a.mode in ("closed", "retrieval"):
                    res = closed_part(part, items, gen, count, ctx, catalogue, mode=a.mode, retrieved=retrieved)
                else:
                    ex = ST.StaleExecutors(executor, items) if a.mode == "stale" else executor
                    res = registry_part(part, items, gen, count, ctx, catalogue, ex, mode=a.mode,
                                        retrieved=retrieved)
                    write_rows(run_dir / f"records_{part}.jsonl", [r.pop("record") for r in res.values()])
                rows = score_part(part, items, res, catalogue, facts, shared)
                by = {it["id"]: it for it in items}
                write_rows(run_dir / f"answers_{part}.jsonl", [{"id": k, **r} for k, r in res.items()])
                if part == "T":
                    tman = jload(ST.MANIFEST, {}) or {}
                    out["stale_items"] = {"n": len(items), "items_sha256": tman.get("items_sha256"),
                                          "manifest_sha256": ST.sha256_of(ST.MANIFEST),
                                          "builder": tman.get("builder"), "version": tman.get("version")}
                elif part != "K":
                    write_rows(run_dir / f"judge_queue_{part}.jsonl",
                               [e for k, r in res.items() for e in sb.judge_entries(by[k], r["answer"], run_id)])
                    write_rows(run_dir / "judge_queue.jsonl",            # the file judge.py reads: S, C and V rows
                               [e for p in ("S", "C", "V") for e in jl_read(run_dir / f"judge_queue_{p}.jsonl")])
            write_rows(run_dir / f"scored_{part}.jsonl", rows)
            agg = ST.aggregate_t(rows) if part == "T" else sb.aggregate(part, rows, items)
            agg["wall_s"] = round(time.time() - t0, 1)
            agg["gen_tokens"] = sum(r.get("gen_tokens", 0) for r in rows) if part != "E" else None
            if retrieved is not None:
                agg["retrieval"] = retrieval_summary(items, retrieved)
            out["parts"][part] = agg
            log(part, json.dumps({k: v for k, v in agg.items() if not isinstance(v, dict)})[:400])
    if getattr(a, "ck", None):
        from harness.routing import describe
        out.update(label=label_of(a), ckpt=a.ck["meta"], ckpt_sha256=a.ck["meta"]["ckpt_sha256"])
        if a.model in models.loaded and describe(models.loaded[a.model][0]):
            out["routing"] = describe(models.loaded[a.model][0])
    out["wall_s"] = round(time.time() - t_all, 1)
    out["finished"] = now()
    finish(out, run_dir, a)


def write_rows(path, rows):
    """Write (not append) one JSONL file in the run folder, so that a repeated run never doubles its rows."""
    from harness.common import assert_in_work_root
    p = assert_in_work_root(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def finish(out, run_dir, a):
    """Part scores (with judge verdicts when present) and the composite, written as aggregate numbers only."""
    name = f"E2_sbbench_{label_of(a)}_{a.point}_{a.mode}.json"
    carry_over(out, RESULTS / name)                     # first: out["parts"] still names only the parts this run ran
    judged = sb.read_judged(run_dir)
    judged.update(sb.read_judged(Path(run_dir) / "sbe_judge"))
    for p in PART_ORDER:
        rows = jl_read(run_dir / f"scored_{p}.jsonl")
        if rows:
            if p == "E" and judged.get("E"):
                items = {it["id"]: it for it in sb.load_items("E")}
                judged_e = {k: sb.score_e_judged(items[k], v) for k, v in judged["E"].items() if k in items}
                sc, note = sb.part_score("E", rows, judged_e)
                out["parts"].setdefault("E", {})["judged"] = {
                    k: sb._mean([j[k] for j in judged_e.values()]) for k in ("recall", "precision", "traps", "relevance")}
            else:
                sc, note = sb.part_score(p, rows, judged.get(p))
                if p == "V" and judged.get("V"):
                    out["parts"].setdefault("V", {})["reasoning_rubric_mean"] = sb._mean(
                        [v.get("V_reasoning") for v in judged["V"].values()])
            out["part_scores"][p] = {"score": None if sc is None else round(sc, 4), "basis": note}
    out["composite"] = sb.composite({p: v["score"] for p, v in out["part_scores"].items()})
    jdump(out, RESULTS / name)
    log("composite", out["composite"], "->", RESULTS / name)


ADD_ON_PARTS = {"T", "A", "X"}                        # run on their own into a mode's folder after K, S, C, V, E


def carry_over(out, path):
    """Part T (closed or registry mode) and the sandbox parts A and X share the mode's run folder and aggregate with
    the other SB-Bench parts and may run on their own: a run of add-on parts only keeps the parts it did not run from
    the aggregate already there (and the other top-level fields), a run with T keeps every part (as before), and any
    run keeps add-on parts already there. A run of K..E without add-ons replaces K..E as before."""
    prev = jload(path) if Path(path).exists() else None
    if not isinstance(prev, dict) or not isinstance(prev.get("parts"), dict):
        return
    ran = set(out.get("parts") or {})
    addon_only = bool(ran) and ran <= ADD_ON_PARTS
    keep = sorted(p for p in prev["parts"] if p not in ran and ("T" in ran or addon_only or p in ADD_ON_PARTS))
    for p in keep:
        out["parts"][p] = prev["parts"][p]
    if addon_only:
        for k, v in prev.items():
            out.setdefault(k, v)
    if keep:
        out["parts_kept_from_previous_aggregate"] = keep


def rescore(a):
    run_dir = GEN / "sbbench" / label_of(a) / a.point / a.mode
    path = RESULTS / f"E2_sbbench_{label_of(a)}_{a.point}_{a.mode}.json"
    out = jload(path)
    if not out:
        raise SystemExit(f"no aggregate at {path}")
    out["rescored"] = now()
    finish(out, run_dir, a)


# ============================================================================================ frontier reference

def frontier(a):
    if not a.replies:
        ex = ToolExecutor()
        pub = sorted(b for b in sb.Catalogue().blocks if b.startswith("pub-"))
        counts = sb.export_frontier({p: sb.load_items(p) for p in ("K", "S", "V")}, sb.WORKDIR / "exports" / "frontier",
                                    pub, ex)
        log("frontier export written:", counts, sb.WORKDIR / "exports" / "frontier")
        return
    pub = {b for b in sb.Catalogue().blocks if b.startswith("pub-")}
    cat = sb.Catalogue(only=pub)
    reps = [r for r in jl_read(a.replies) if r.get("reply")]
    items = {it["id"]: it for p in ("K", "S", "V") for it in sb.load_items(p)}
    rows = {"K": [], "S": [], "V": []}
    for r in reps:
        it = items.get(r["id"])
        if not it or not it.get("public"):
            continue
        p = it["part"]
        if p == "K":
            s = sb.score_k(it, r["reply"])
            s.update(split=it["split"], family=it["family"], format=it["format"])
        elif p == "S":
            s = sb.score_s(it, r["reply"], cat, reference_key="public")
        else:
            s = sb.score_v(it, r["reply"])
        s["id"] = it["id"]
        rows[p].append(s)
    out = {"stage": "E2", "instrument": "SB-Bench frontier reference (public parts)", "model": a.frontier_model,
           "replies": len(reps), "scored": now(), "parts": {}}
    for p, rs in rows.items():
        if rs:
            out["parts"][p] = sb.aggregate(p, rs)
    jdump(out, RESULTS / f"E2_sbbench_frontier_{a.frontier_model}.json")
    log(json.dumps(out["parts"])[:600])


# ============================================================================================ token estimates (CPU only)

def throughput(model_key, batch):
    """Generated tokens per second at a batch size, interpolated (log-linear in the batch) from the E0 batching runs."""
    pts = sorted((r["batch"], r["tok_per_s"]) for r in jl_read(KIT / "results" / "E0_batching.jsonl")
                 if r.get("test") == "batching" and r.get("model") == model_key and "tok_per_s" in r)
    if not pts:
        return None
    batch = max(1, batch)
    for (b0, t0), (b1, t1) in zip(pts, pts[1:]):
        if b0 <= batch <= b1:
            w = (math.log(batch) - math.log(b0)) / (math.log(b1) - math.log(b0))
            return t0 + w * (t1 - t0)
    return pts[-1][1] if batch > pts[-1][0] else pts[0][1]


def estimate(a):
    """--estimate: SB-Bench's parts (the default) and, when --parts names it, part T (estimate_t)."""
    want = [p for p in (a.parts or DEFAULT_PARTS).split(",") if p]
    if "T" in want:
        estimate_t(a)
    if any(p in want for p in PART_ORDER):
        estimate_sb(a)


def estimate_t(a):
    """Part T (E5's stale registry) in the modes closed, registry and stale, with the real items and the real tool
    results (renamed in mode stale), turned into hours as estimate_sb does. Written to
    results/E2_sbbench_estimate_T.json; SB-Bench's estimate file is left alone."""
    from transformers import AutoTokenizer
    man = jload(MODELS / "MODELS.json", {})
    keys = [a.model] if a.model else ["m1a", "m1b", "m0"]
    items = ST.load_items()
    if not items:
        raise SystemExit("no part T items: run scripts/stale_build.py")
    pc = CFG["parts"]["T"]
    typical, tool_step, n_calls, prefill_factor, budget_tokens = 12, 45, 2, 3.0, 32768   # as estimate_sb, part K
    cat = sb.Catalogue()
    report = {"stage": "E2/E5", "what": "part T (stale registry) token estimates per mode (CPU, tokenizer only)",
              "made": now(), "items": len(items), "items_sha256": (jload(ST.MANIFEST, {}) or {}).get("items_sha256"),
              "assumptions": {"typical_final_tokens": typical, "tool_step_tokens": tool_step,
                              "tool_calls_per_item": n_calls, "calls": "get_card of the item's block, then "
                              "get_interface (as SB-K in estimate_sb); renamed in mode stale",
                              "prefill_rate": f"{prefill_factor}x the batch-32 generation rate (E0 did not measure "
                                              "prefill)", "upper_bound": "every reply runs to its max_new_tokens"},
              "models": {}}
    for key in keys:
        tok = AutoTokenizer.from_pretrained(man[key]["path"])
        ctx = context_of(key)

        def ntok(msgs, system=None):
            m = ([{"role": "system", "content": system}] if system else []) + msgs
            try:
                s = tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True, enable_thinking=False)
            except Exception:
                s = (system or "") + "".join(x["content"] for x in msgs)
            return len(tok.encode(s, add_special_tokens=False))
        rate32 = throughput(key, 32)
        base_ex = ToolExecutor(max_chars=tool_chars(key))
        res = {"context_tokens": ctx, "tool_result_max_chars": tool_chars(key), "gen_tok_per_s_batch32": rate32,
               "parts": {}}
        for mode in ST.MODES:
            prompts, over, prefill, gen_t, gen_ub, secs, secs_ub = [], 0, 0, 0, 0, 0.0, 0.0
            for it in items:
                system, user = sb.build_prompt(it, "registry" if mode == "stale" else mode, catalogue=cat,
                                               budget=pc["step_budget"])
                b0 = ntok([{"role": "user", "content": user}], system)
                prompts.append(b0)
                if mode == "closed":
                    steps = [(b0, typical, pc["max_new_tokens"]["closed"])]
                else:
                    ex = ST.StaleExecutor(base_ex, it) if mode == "stale" else base_ex
                    steps, cur = [], b0
                    for r in tool_results("K", it, ex, n_calls):
                        steps.append((cur, tool_step, pc["max_new_tokens"]["step"]))
                        cur += tool_step + len(tok.encode(r, add_special_tokens=False)) + 12
                    steps.append((cur, typical, pc["max_new_tokens"]["final"]))
                if b0 + pc["max_new_tokens"]["closed" if mode == "closed" else "step"] > ctx:
                    over += 1
                for p_tok, g_typ, g_max in steps:
                    b = max(1, min(32, budget_tokens // (p_tok + g_max)))
                    rate = throughput(key, b)
                    pre_s = p_tok / (prefill_factor * rate32)
                    prefill += p_tok
                    gen_t += g_typ
                    gen_ub += g_max
                    secs += pre_s + g_typ / rate
                    secs_ub += pre_s + g_max / rate
            res["parts"][f"T-{mode}"] = {
                "items": len(items), "prompt_tokens_mean": round(sum(prompts) / len(prompts)),
                "prompt_tokens_max": max(prompts), "items_over_context": over, "prefill_tokens": prefill,
                "gen_tokens_typical": gen_t, "gen_tokens_upper": gen_ub, "hours_typical": round(secs / 3600, 4),
                "hours_upper": round(secs_ub / 3600, 4), "minutes_typical": round(secs / 60, 2),
                "minutes_upper": round(secs_ub / 60, 2)}
        res["hours_typical"] = {m: res["parts"][f"T-{m}"]["hours_typical"] for m in ST.MODES}
        report["models"][key] = res
        log(key, "part T", json.dumps(res["hours_typical"]))
    jdump(report, KIT / "results" / "E2_sbbench_estimate_T.json")
    log("written", KIT / "results" / "E2_sbbench_estimate_T.json")


def estimate_sb(a):
    from transformers import AutoTokenizer
    man = jload(MODELS / "MODELS.json", {})
    keys = [a.model] if a.model else ["m1a", "m1b", "m0"]
    typical = {"K": 12, "S": 650, "C": 1200, "V": 220}            # assumed typical lengths of a final answer
    tool_step = 45                                                 # a tool-call reply (tokens), assumed
    calls = {"K": 2, "S": 4, "C": 6, "V": 1}                       # assumed tool calls per item in registry mode
    prefill_factor = 3.0          # ASSUMPTION: prefill runs at 3x the batch-32 decode rate (not measured in E0)
    budget_tokens = 32768         # harness.generate.TOKEN_BUDGET: prompt + new tokens summed over a batch
    cat = sb.Catalogue()
    report = {"stage": "E2", "what": "SB-Bench token estimates per part and run mode (CPU, tokenizer only)",
              "made": now(), "assumptions": {
                  "typical_final_tokens": typical, "tool_step_tokens": tool_step, "tool_calls_per_item": calls,
                  "prefill_rate": f"{prefill_factor}x the batch-32 generation rate (E0 did not measure prefill)",
                  "batch_cap": "effective batch = min(32, 32768 // (prompt + max_new)) as in harness.generate",
                  "upper_bound": "every reply runs to its max_new_tokens",
                  "sbe": "12 builder turns of ~80 tokens, owner replies of ~50, final sheet ~550 (upper bound: "
                         "260 and 180 per turn, sheet 1,100); the owner is J1 (Gemma 3 12B), assumed at Gemma 4 12B's "
                         "E0 speed; 24 model swaps per run at ~10 s each are not included",
                  "judges": "judge.py: J1 at Gemma 4 12B's E0 speed, J2 (24B) at half of it, batch limited by its "
                            "12,288-token budget; 160 new tokens per judgment at most, ~60 typical"},
              "models": {}}
    modes, retr, ret_cache = ["closed", "registry"], None, {}
    try:                          # E5's modes, when the retrieval index for the current training data exists
        from harness import retrieval as R
        retr = R.Retriever.load()            # BM25 only: the estimate loads no model (vectors change which pieces,
        modes += ["retrieval", "hybrid"]     # not the budget-capped context size much)
        report["retrieval"] = dict(retr.describe(), k=R.CFG["k"], budget_tokens=R.CFG["budget_tokens"])
        report["assumptions"]["retrieval"] = ("retrieval and hybrid: the real context block of each item (BM25, top k, "
                                              "cut to the model's budget); SB-E is counted at its closed-mode figure "
                                              "(its context block is not included)")
    except (FileNotFoundError, ImportError) as e:
        log("modes retrieval and hybrid left out:", e)
    for key in keys:
        path = man[key]["path"]
        tok = AutoTokenizer.from_pretrained(path)
        ctx = context_of(key)

        def ntok(msgs, system=None):
            m = ([{"role": "system", "content": system}] if system else []) + msgs
            try:
                s = tok.apply_chat_template(m, tokenize=False, add_generation_prompt=True, enable_thinking=False)
            except Exception:
                s = (system or "") + "".join(x["content"] for x in msgs)
            return len(tok.encode(s, add_special_tokens=False))

        rate32 = throughput(key, 32)
        ex = ToolExecutor(max_chars=tool_chars(key))
        res = {"context_tokens": ctx, "tool_result_max_chars": tool_chars(key), "gen_tok_per_s_batch32": rate32,
               "parts": {}}
        for part in ("K", "S", "C", "V"):
            items = sb.load_items(part)
            pc = CFG["parts"][part]
            for mode in modes:
                single = mode in ("closed", "retrieval")          # one prompt per item, no tool loop
                prompts, over, elided, prefill, gen_t, gen_ub, secs, secs_ub = [], 0, 0, 0, 0, 0, 0.0, 0.0
                for it in items:
                    kw = {}
                    if mode in sb.RETRIEVAL_MODES:
                        ck = (it["id"], R.budget_for(key))
                        if ck not in ret_cache:
                            ret_cache[ck] = retr.retrieve(sb.retrieval_query(it), budget_tokens=ck[1])
                        kw["retrieved"] = ret_cache[ck]
                    system, user = sb.build_prompt(it, mode, catalogue=cat, budget=pc["step_budget"], **kw)
                    msgs = [{"role": "user", "content": user}]
                    base = ntok(msgs, system)
                    prompts.append(base)
                    if single:
                        steps = [(base, typical[part], pc["max_new_tokens"]["closed"])]
                    else:
                        results = tool_results(part, it, ex, calls[part])
                        steps, cur, el = [], base, False
                        for r in results:
                            steps.append((cur, tool_step, pc["max_new_tokens"]["step"]))
                            cur += tool_step + len(tok.encode(r, add_special_tokens=False)) + 12
                            cap = ctx - pc["max_new_tokens"]["final"] - CFG["generation"]["context_margin"]
                            if cur > cap:            # the oldest results are elided (sbbench_tools.fit_messages)
                                cur, el = max(base, cap), True
                        elided += el
                        steps.append((cur, typical[part], pc["max_new_tokens"]["final"]))
                    if base + pc["max_new_tokens"]["closed" if single else "step"] > ctx:
                        over += 1
                    for p_tok, g_typ, g_max in steps:
                        b = max(1, min(32, budget_tokens // (p_tok + g_max)))
                        rate = throughput(key, b)
                        prefill += p_tok
                        gen_t += g_typ
                        gen_ub += g_max
                        pre_s = p_tok / (prefill_factor * rate32)
                        secs += pre_s + g_typ / rate
                        secs_ub += pre_s + g_max / rate
                res["parts"][f"{part}-{mode}"] = {
                    "items": len(items), "prompt_tokens_mean": round(sum(prompts) / len(prompts)),
                    "prompt_tokens_max": max(prompts), "items_over_context": over, "items_with_elided_results": elided,
                    "prefill_tokens": prefill, "gen_tokens_typical": gen_t, "gen_tokens_upper": gen_ub,
                    "hours_typical": round(secs / 3600, 2), "hours_upper": round(secs_ub / 3600, 2)}
        # SB-E: builder side (this model) and owner side (a judge model)
        items = sb.load_items("E")
        pe = CFG["parts"]["E"]
        b_pre = b_gen = o_pre = o_gen = 0
        over_turn = []
        sysb = sb.BUILDER_E_SYSTEM.format(max_turns=pe["max_turns"])
        for it in items:
            base = ntok([{"role": "user", "content": it["owner"]["opening"]}], sysb)
            persona = ntok([{"role": "user", "content": "x"}], it["owner"]["persona"])
            cur, ocur, first_over, ub = base, persona, None, base
            for t in range(1, pe["max_turns"] + 1):
                g = 550 if t == pe["max_turns"] else 80
                b_pre += cur
                b_gen += g
                want = pe["max_new_tokens"]["sheet" if t == pe["max_turns"] else "builder"]
                if first_over is None and ub + want > ctx:          # upper bound: every turn at its maximum
                    first_over = t
                if t < pe["max_turns"]:
                    o_pre += ocur + (cur - base)
                    o_gen += 50
                cur += g + 50 + 10
                ub += pe["max_new_tokens"]["builder"] + pe["max_new_tokens"]["owner"] + 10
            over_turn.append(first_over)
        rateb = throughput(key, 30)
        rate_o = throughput("m1b", 30) or 400
        res["parts"]["E"] = {
            "items": len(items), "builder_prefill_tokens": b_pre, "builder_gen_tokens_typical": b_gen,
            "owner_prefill_tokens": o_pre, "owner_gen_tokens_typical": o_gen,
            "conversations_outgrowing_context_upper_bound": sum(1 for x in over_turn if x),
            "first_turn_over_context_median": sorted(x for x in over_turn if x)[len([x for x in over_turn if x]) // 2]
            if any(over_turn) else None,
            "hours_typical_builder": round((b_pre / (prefill_factor * rate32) + b_gen / rateb) / 3600, 2),
            "hours_typical_owner": round((o_pre / (prefill_factor * rate_o) + o_gen / rate_o) / 3600, 2),
            "model_swaps": 2 * pe["max_turns"], "note": "batch = the 30 conversations of a turn"}
        res["hours_total_typical"] = {m: round(sum(v["hours_typical"] for k, v in res["parts"].items()
                                                   if k.endswith(m)) + (res["parts"]["E"]["hours_typical_builder"] +
                                                                        res["parts"]["E"]["hours_typical_owner"]), 2)
                                      for m in modes}
        report["models"][key] = res
        log(key, json.dumps(res["hours_total_typical"]))
    report["judges_per_run"] = judge_load(report)
    jdump(report, KIT / "results" / "E2_sbbench_estimate.json")
    log("written", KIT / "results" / "E2_sbbench_estimate.json")


def judge_load(report):
    """Judge workload of one SB-Bench run (one model, one mode), with the reference answers standing in for replies of
    typical length: queue rows and prompt tokens per judge, and hours at the assumed judge speeds."""
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(MODELS / "judges" / "J1"))
    rate_j1 = throughput("m1b", 4) or 200
    rows_sc, rows_e = [], []
    for part in ("S", "C", "V"):
        for it in sb.load_items(part):
            if part == "S":
                ans = json.dumps({"selection": [{"need": n["need"], "requirements": n["requirements"],
                                                 "choice": (n["accept"] or ["build"])[0], "justification": "fits the need"}
                                                for n in it["reference"]["needs"]]})
            elif part == "C":
                ans = json.dumps({k: v for k, v in it["reference_plan"].items() if k != "status"})
            else:
                ans = json.dumps({"estimate_eur": 100, "reasoning": "per-seat list prices of two comparable products " * 4})
            rows_sc += sb.judge_entries(it, ans, "estimate")
    turns = [{"role": "builder" if i % 2 == 0 else "owner", "text": "word " * (80 if i % 2 == 0 else 50)}
             for i in range(22)] + [{"role": "builder", "text": "SHEET: " + "word " * 550}]
    for it in sb.load_items("E"):
        rows_e += sb.judge_entries(it, None, "estimate", record={"turns": turns})

    def toks(rows):
        from harness import judge
        return sum(len(tok.encode(tok.apply_chat_template(judge.build_prompt(e), tokenize=False,
                                                          add_generation_prompt=True), add_special_tokens=False))
                   for e in rows)
    t_sc, t_e = toks(rows_sc), toks(rows_e)
    hours = lambda pre, n, rate: round((pre / (3 * rate) + 60 * n / rate) / 3600, 2)  # noqa: E731
    return {"S_C_V": {"rows": len(rows_sc), "prompt_tokens": t_sc, "judges": "J1 and J2",
                      "hours_J1": hours(t_sc, len(rows_sc), rate_j1), "hours_J2": hours(t_sc, len(rows_sc), rate_j1 / 2)},
            "E": {"rows": len(rows_e), "prompt_tokens": t_e, "judges": CFG["judges"]["sbe_matcher"] + " only",
                  "hours": hours(t_e, len(rows_e), rate_j1 / 2)},
            "note": "per run (one model, one mode); judge speed not measured in E0: J1 at Gemma 4 12B's batch-4 rate, "
                    "J2 at half; prefill at 3x that rate"}


def tool_results(part, it, ex, n):
    """Realistic tool results for an estimate: the calls a careful model would make for this item."""
    calls = []
    if part == "K":
        calls = [("get_card", {"block": it["block"]}), ("get_interface", {"block": it["block"], "name": "a"})]
    elif part == "S":
        needs = [r["text"] for r in it["sheet"]["requirements"]][:n - 1]
        calls = [("search_blocks", {"need": q}) for q in needs]
        first = next((x["accept"][0] for x in it["reference"]["needs"] if x["kind"] == "block"), None)
        if first:
            calls.append(("get_card", {"block": first}))
    elif part == "C":
        sel = [s["block"] for s in it["selection"]]
        calls = [("get_card", {"block": b}) for b in sel[:n - 1]]
        if len(sel) > 1:
            calls.append(("check_fit", {"a": sel[0], "b": sel[1]}))
    elif part == "V":
        b = (it["subject"].get("blocks") or [None])[0]
        calls = [("get_card", {"block": b})] if b else [("search_blocks", {"need": "pricing"})]
    return [ex.render(nm, ex.call(nm, args)) for nm, args in calls[:n]]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--model")
    ap.add_argument("--point", default="T0")
    ap.add_argument("--mode", choices=MODES)
    ap.add_argument("--parts", default=DEFAULT_PARTS,
                    help="comma-separated; T (E5's stale registry) only when named, in closed and registry mode")
    ap.add_argument("--batch", type=int)
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--limit", type=int, help="first N items per part (debugging only)")
    ap.add_argument("--owner", help="SB-E simulated owner: a model key of MODELS.json or a path")
    ap.add_argument("--rescore", action="store_true", help="merge judge verdicts into an existing aggregate")
    ap.add_argument("--replies", help="frontier mode: JSONL of pasted replies (exports/frontier/replies_template.jsonl)")
    ap.add_argument("--frontier-model", default="frontier")
    ap.add_argument("--estimate", action="store_true", help="CPU only: token and time estimates")
    ap.add_argument("--ckpt", help="a training checkpoint (harness/checkpoints.py)")
    ap.add_argument("--tag", help="with --ckpt: the label of its run folder (default <run_id>-<point>)")
    a = ap.parse_args()
    if a.tag and not a.ckpt:
        ap.error("--tag goes with --ckpt")
    if a.ckpt:
        from harness import checkpoints as CK
        a.ck = CK.for_runner(a.model, a.ckpt, a.tag)
    if a.estimate:
        return estimate(a)
    if a.mode == "frontier":
        return frontier(a)
    if not (a.model and a.mode):
        ap.error("--model and --mode are required")
    if a.rescore:
        return rescore(a)
    return run(a)


if __name__ == "__main__":
    try:
        main()
    except K8Stop as e:                 # kill criterion K8 (network or host access suspect): exit 8, queues stop
        log("STOPPED for K8:", e)
        sys.exit(8)
