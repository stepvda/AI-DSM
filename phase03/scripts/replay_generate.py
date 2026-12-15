#!/usr/bin/env python3
"""Self-replay generation (design 5.1 S10): each base model's own answers to the fixed self-replay prompt set.

    ~/AIDSM-SWB1/env/bin/python scripts/replay_generate.py --model m0 [--smoke] [--dry-run] [--filter-only]
        [--batch N] [--skip SKIP.jsonl ...]

- The prompts are the frozen file of scripts/replay_build.py (replay/prompts/self_prompts_<version>.jsonl), checked
  against config/replay_lock.json before anything runs. P8's skip list (--skip, scripts/decontaminate.py skip.jsonl)
  drops flagged prompt ids; its SHA-256 is recorded.
- Generation is harness/generate.run_cell: cells of `generation.cell_size` prompts in file order, batched (config
  `generation.batch`, `token_budget`, the retention values), sampled with config/experiment.yaml `sampling`
  (temperature 0.7, top-p 1.0, thinking off in every template), one seed per cell from the run id. A finished cell is
  never generated again, so a stopped run resumes where it stopped; a run folder keeps one setting (meta.json).
- max_new_tokens 1024 (config `generation`). Why: the trained row must fit one 2048-token training sequence (E0) with
  a context of up to 768 tokens (`filters.prompt_max_tokens`), so a longer cap could not be trained on whole; a cap
  much shorter (SYC1 used 320 for short everyday tasks) would truncate a large share of the answers to open requests,
  and truncated answers are dropped, which would bias self-replay towards short answers. The truncation rate is
  reported per stratum, so the bias is visible.
- Every job runs inside the coexistence guard (harness/guard.py), with a safe point before each cell.
- Raw replies stay in the work root: GEN/replay/<model>/<version>/cells/*.jsonl. The filter (harness/replay.py
  filter_reply: finished with "stop", not empty, at least 5 words, no chat-template control token of the model, no
  think block, no degenerate repetition) writes the kept rows to replay/self/<model>/selfreplay.jsonl (id
  self:<model>:<prompt id>, the prompt turns plus the reply, its token count) with a manifest beside it.
  Aggregate numbers only (counts per reason and stratum, tokens) go to results/E1_replay_self_<model>.json.

--smoke       the first `self_prompts.n_smoke` prompts of the file, in WORK/smoke (AIDSM_SMOKE=1); nothing in results/.
--dry-run     no model, no GPU: checks the lock, renders every prompt with the model's tokenizer and chat template
              (transformers, CPU), and prints the cells, batches and token counts the run would use.
--filter-only no model: filters the cells already generated and rewrites the rows and the aggregate.
"""
import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--model", required=True, choices=["m0", "m1a", "m1b", "m2"])
ap.add_argument("--batch", type=int, default=None, help="override the config's batch size (recorded; a run folder "
                                                        "keeps one setting)")
ap.add_argument("--skip", action="append", default=[], help="P8 skip list (skip.jsonl); may be repeated")
ap.add_argument("--smoke", action="store_true")
ap.add_argument("--dry-run", action="store_true")
ap.add_argument("--filter-only", action="store_true")
A = ap.parse_args()
if A.smoke:
    os.environ["AIDSM_SMOKE"] = "1"          # before the harness is imported: GEN and RESULTS move to WORK/smoke

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import CFG as ECFG  # noqa: E402
from harness.common import (GEN, MODELS, RESULTS, SMOKE, WORK, assert_in_work_root, jdump, jl_append, jl_read,  # noqa: E402
                            jload, now, setup_env, sha256_file, sha256_tree)
from harness import replay as RP  # noqa: E402

setup_env(offline=True)
CFG = RP.PCFG
G = CFG["generation"]
CODE = ["harness/replay.py", "harness/generate.py", "harness/chat.py", "config/replay.yaml", "config/experiment.yaml",
        "scripts/replay_generate.py"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def plan():
    lock = RP.load_lock()
    if lock is None:
        sys.exit("config/replay_lock.json is missing: run scripts/replay_build.py first")
    path = RP.prompts_path()
    if sha256_file(path) != lock["prompts"]["sha256"]:
        sys.exit(f"{path} differs from config/replay_lock.json")
    prompts = RP.read_jsonl(path)
    skip = RP.load_skip_ids([Path(p) for p in A.skip])
    if A.smoke:
        prompts = prompts[:CFG["self_prompts"]["n_smoke"]]
    man = jload(MODELS / "MODELS.json", {})
    version = CFG["version"]
    return {"model": A.model, "version": version, "all_prompts": prompts, "skip": skip,
            "prompts": [p for p in prompts if p["id"] not in skip],
            "skipped": sum(p["id"] in skip for p in prompts),
            "run_id": f"SWB1-replay-self|{version}|{A.model}", "run_dir": GEN / "replay" / A.model / version,
            "model_path": man[A.model]["path"], "weights_sha256": man[A.model].get("mlx_weights_sha256"),
            "hf_id": man[A.model].get("hf_id"), "revision": man[A.model].get("revision"),
            "batch": A.batch or G["batch"][A.model], "token_budget": G["token_budget"][A.model],
            "keep_order": G["keep_order"], "max_new_tokens": G["max_new_tokens"], "cell_size": G["cell_size"],
            "prompts_sha256": lock["prompts"]["sha256"], "smoke": SMOKE,
            "skip_lists": [{"path": p, "sha256": sha256_file(p)} for p in A.skip]}


def cells(P):
    """[(cell_id, [Prompt])]: the whole prompt file cut into cells in file order, so a cell id always means the same
    prompts; ids on a P8 skip list are then left out of their cell (a cell generated before the skip list stays
    valid: its skipped replies are not used)."""
    from harness.generate import Prompt
    out = []
    ps = P["all_prompts"]
    for k, c0 in enumerate(range(0, len(ps), P["cell_size"])):
        chunk = [p for p in ps[c0:c0 + P["cell_size"]] if p["id"] not in P["skip"]]
        if not chunk:
            continue
        out.append((f"c{k:03d}", [Prompt(key=p["id"], messages=p["messages"], max_tokens=P["max_new_tokens"],
                                         meta={"group": p["group"], "task_type": p["task_type"], "lang": p["lang"]})
                                  for p in chunk]))
    return out


def check_meta(P):
    """A run folder keeps one setting: refuse to resume it with another batch size, budget, cap, model or prompts."""
    keys = ("run_id", "model_path", "batch", "token_budget", "keep_order", "max_new_tokens", "cell_size",
            "prompts_sha256")
    meta = jload(P["run_dir"] / "meta.json")
    if meta is not None:
        diff = {k: (meta.get(k), P[k]) for k in keys if meta.get(k) != P[k]}
        if diff:
            sys.exit(f"{P['run_dir']} was started with other settings: {diff}")
    return meta


def dry_run(P):
    """CPU only: render and count every prompt with the model's tokenizer; simulate the batches."""
    from transformers import AutoTokenizer
    from harness import chat

    class _Tok:
        def __init__(self, t):
            self._tokenizer = t
    tok = _Tok(AutoTokenizer.from_pretrained(P["model_path"]))
    lens = {p["id"]: len(chat.encode(tok, A.model, p["messages"], add_generation_prompt=True)) for p in P["prompts"]}
    mism = sum(lens[p["id"]] != p["prompt_tokens"][A.model] for p in P["prompts"])
    n_batches = 0
    for cid, ps in cells(P):
        ls = sorted(lens[p.key] for p in ps)
        i = 0
        while i < len(ls):
            j = i + 1
            while j < len(ls) and j - i < P["batch"] and (j - i + 1) * (ls[j] + P["max_new_tokens"]) <= P["token_budget"]:
                j += 1
            n_batches += 1
            i = j
    log(f"{A.model}: {len(P['prompts'])} prompts ({P['skipped']} skip ids), {len(cells(P))} cells of "
        f"{P['cell_size']}, {n_batches} batches (batch {P['batch']}, budget {P['token_budget']}, "
        f"max_new_tokens {P['max_new_tokens']}); prompt tokens {sum(lens.values())}, max {max(lens.values())}; "
        f"counts differing from the lock: {mism}")
    shape = [{"role": m["role"], "content": f"<{m['role']} turn>"} for m in P["prompts"][0]["messages"]]
    log("template around the first prompt (texts replaced by placeholders):", repr(chat.render(tok, A.model, shape)))
    log("run dir would be", P["run_dir"])


def generate(P):
    import mlx.core as mx
    import mlx_lm
    from mlx_lm import load
    from harness.common import release
    from harness.generate import run_cell
    from harness.guard import Guard
    meta = check_meta(P)
    if meta is None:
        meta = {k: (str(v) if isinstance(v, Path) else v) for k, v in P.items()   # run_dir is a Path (smoke, 13 Nov)
                if k not in ("prompts", "all_prompts", "skip")}
        meta.update(time=now(), n_prompts=len(P["prompts"]), mlx=mx.__version__, mlx_lm=mlx_lm.__version__,
                    sampling=dict(ECFG["sampling"]),
                    code_sha256={f: sha256_file(KIT / f) for f in CODE},
                    harness_sha256=sha256_tree(KIT / "harness", "*.py"))
        jdump(meta, assert_in_work_root(P["run_dir"] / "meta.json"))
    jl_append(P["run_dir"] / "runs.jsonl", {"time": now(), "event": "start", "smoke": SMOKE})
    job = f"E1_replay_self_{A.model}" + ("_smoke" if SMOKE else "")
    todo = cells(P)
    with Guard(job) as g:
        t0 = time.time()
        model, tok = load(str(P["model_path"]))
        log(f"loaded {A.model} in {time.time() - t0:.0f} s")
        for k, (cid, ps) in enumerate(todo):
            t = time.time()
            rows = run_cell(model, tok, A.model, P["run_id"], P["run_dir"], cid, ps, guard=g, batch=P["batch"],
                            token_budget=P["token_budget"], keep_order=P["keep_order"])
            fin = Counter(r["finish"] for r in rows.values())
            log(f"cell {cid} ({k + 1}/{len(todo)}): {len(rows)} replies, {dict(fin)}, {time.time() - t:.0f} s")
        del model
    release()
    jl_append(P["run_dir"] / "runs.jsonl", {"time": now(), "event": "done", "wall_s": g.wall_s,
                                            "peak_gb": g.peak_gb, "pauses": len(g.pauses)})
    return tok


def control_tokens(tok):
    """The model's own special tokens, for the template-junk check (besides harness/replay.py CONTROL)."""
    t = getattr(tok, "_tokenizer", tok)
    out = set(getattr(t, "all_special_tokens", []) or [])
    for v in (getattr(t, "added_tokens_decoder", None) or {}).values():
        if getattr(v, "special", False):
            out.add(str(v.content if hasattr(v, "content") else v))
    return sorted(x for x in out if len(x) >= 3)


def filter_rows(P, tok=None):
    """Read every cell, apply the self-replay filter, write the kept rows and the aggregate."""
    from harness import chat
    if tok is None:
        from transformers import AutoTokenizer

        class _Tok:
            def __init__(self, t):
                self._tokenizer = t
        tok = _Tok(AutoTokenizer.from_pretrained(P["model_path"]))
    extra = control_tokens(tok)
    by_id = {p["id"]: p for p in P["prompts"]}
    got = {}
    for cid, ps in cells(P):
        f = P["run_dir"] / "cells" / f"{cid}.jsonl"
        if not f.exists():
            continue
        for r in RP.read_jsonl(f):         # not jl_read: a reply may hold U+2028 or U+0085
            got[r["key"]] = r
    reasons, per = Counter(), defaultdict(Counter)
    rows = []
    for pid, p in by_id.items():
        r = got.get(pid)
        if r is None:
            reasons["not_generated"] += 1
            continue
        why = RP.filter_reply(r["text"], r["finish"], extra_control=extra)
        stratum = f"{p['group']}/{p['task_type'] if p['group'] != 'multilingual' else p['lang']}"
        per[stratum]["prompts"] += 1
        if why:
            reasons[why] += 1
            per[stratum][why] += 1
            continue
        msgs = p["messages"] + [{"role": "assistant", "content": r["text"].strip()}]
        n = len(chat.encode(tok, A.model, msgs, add_generation_prompt=False))
        per[stratum]["kept"] += 1
        per[stratum]["tokens"] += n
        rows.append({"id": f"self:{A.model}:{pid}", "prompt_id": pid, "model": A.model, "messages": msgs,
                     "tokens": {A.model: n}, "answer_tokens": r["n_tokens"],
                     "meta": {"set": "selfreplay", "version": P["version"], "group": p["group"],
                              "task_type": p["task_type"], "lang": p["lang"], "cell": r.get("cell"),
                              "seed": r.get("seed"), "batch": r.get("batch")}})
    out = RP.self_path(A.model) if not SMOKE else WORK / "smoke" / "replay" / "self" / A.model / "selfreplay.jsonl"
    out = assert_in_work_root(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():                                       # never deleted: the previous file is set aside
        old = sha256_file(out)
        aside = out.parent / "_set_aside" / f"selfreplay.{old[:12]}.jsonl.aside"    # not *.jsonl: P8 skips it
        aside.parent.mkdir(parents=True, exist_ok=True)
        out.rename(aside)
    with open(out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(RP.dumps_line(r) + "\n")
    agg = {"time": now(), "model": A.model, "version": P["version"], "smoke": SMOKE, "run_id": P["run_id"],
           "prompts": len(by_id), "kept": len(rows), "kept_share": round(len(rows) / max(1, len(by_id)), 4),
           "rejected": dict(reasons), "tokens": sum(r["tokens"][A.model] for r in rows),
           "answer_tokens": sum(r["answer_tokens"] for r in rows),
           "per_stratum": {k: dict(v) for k, v in sorted(per.items())},
           "file_sha256": sha256_file(out), "prompts_sha256": P["prompts_sha256"],
           "max_new_tokens": P["max_new_tokens"], "batch": P["batch"], "token_budget": P["token_budget"],
           "skip_lists": P["skip_lists"], "filter": CFG["self_filter"], "control_tokens_checked": len(extra)}
    jdump(dict(agg, path=str(out.relative_to(WORK))), out.parent / "manifest.json")
    jdump(agg, RESULTS / f"E1_replay_self_{A.model}.json")
    log(f"{A.model}: kept {len(rows)} of {len(by_id)} ({agg['kept_share']:.1%}), {agg['tokens']} tokens; "
        f"rejected {dict(reasons)}")
    return agg


def main():
    P = plan()
    if A.dry_run:
        dry_run(P)
        return
    tok = None
    if not A.filter_only:
        tok = generate(P)
    filter_rows(P, tok)


if __name__ == "__main__":
    main()
