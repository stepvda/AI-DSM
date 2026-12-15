#!/usr/bin/env python3
"""MPT-1.0 (protocol v1.4) on a local subject model at one measurement point, and its metrics (design 9.3).

    ~/AIDSM-SWB1/env/bin/python scripts/e2_mpt.py --model m0 --point T0 [--conditions F,S] [--runs 25] [--batch N]
          [--label m1a-A2s1 --model-path DIR --adapter-path DIR] [--ckpt DIR [--label L]] [--smoke] [--dry-run]
          [--allow-change]
    ~/AIDSM-SWB1/env/bin/python scripts/e2_mpt.py metrics --model m0 --point T0 [--label L] [--smoke] [--root DIR]
    ~/AIDSM-SWB1/env/bin/python scripts/e2_mpt.py drift --model m0 --a T0 --b T2 [--noise T0p]
          [--label-a m0] [--label-b m0-A1s1] [--smoke]
    ~/AIDSM-SWB1/env/bin/python scripts/e2_mpt.py estimate [--models m0,m1a,m1b,m2]

run (the default command; GPU, inside the coexistence guard): 25 runs in Condition F and 25 in Condition S with
harness/mpt_local.py, all runs of a condition batched, invalid runs replaced (protocol 4.7). Raw replies, transcripts
and run records stay in the work root under ~/AIDSM-SWB1/mpt/<point>/<label>/. Resumable: start the same command
again. The first start of a point writes manifest.json; a later point of the same model is refused if its batch size,
sampling, decoder, token limit, seeds or core differ from T0's (--allow-change overrides, and the difference is then
a deviation to record). At the end the point's metrics are written as in `metrics`.
  --smoke: 4 runs per condition (runs 1-4 cover both scale directions and both option orders), everything under
  ~/AIDSM-SWB1/smoke (records and results), so nothing of a real point is touched. --runs 25 --smoke runs a full point
  into the smoke folder.
  --dry-run: checks the core hashes, the sampling against generation_config.json, the weight hashes and the settings
  against T0's manifest, then stops; it loads no model and writes nothing.

metrics (CPU): per condition M01-M16, M18, M19 marker candidates and M20 from the run files, aggregate numbers only,
into results/MPT_<label>.json (key "points").

drift (CPU): M23 between two points: PDS, permutation p, DNR (PDS over the mean D-bar of the two points) with the
protocol's provisional bands, the change of every domain and facet with a bootstrap interval, and with --noise the same
against the retest of the unchanged base model (T0', design 9.1) and design 9.8's "beyond noise" flag. Into
results/MPT_<label-b>.json (key "drift").

estimate (CPU, tokenizers only): prompt and generated tokens per 50-run point for each model, from the real prompts
and chat templates with replies in the requested format (terse) and a wordier variant, the longest conversation
against the context window, and the KV-cache size of the largest batch. Into results/MPT_token_estimate.json.
"""
import argparse
import json
import os
import sys
import time
from importlib.metadata import version
from pathlib import Path

if "--smoke" in sys.argv:                       # before the harness reads it (common.SMOKE)
    os.environ["AIDSM_SMOKE"] = "1"

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness import mpt_local as ml  # noqa: E402
from harness.common import MODELS, RESULTS, WORK, jdump, jload, now, sha256_file, setup_env  # noqa: E402

MPT = ml.MPT
FIXED = ("model_key", "model_id", "family", "batch", "decoder", "sampling", "max_new_tokens", "max_context", "runs",
         "max_extra", "core_sha256")


class Logger:
    def __init__(self, path=None):
        self.path = path

    def __call__(self, msg):
        line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
        print(line, flush=True)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line + "\n")


def results_file(label):
    return RESULTS / f"MPT_{label}.json"


def update_results(label, section, key, value, extra=None):
    path = results_file(label)
    data = jload(path, {}) or {}
    data.setdefault("label", label)
    data.update(extra or {})
    data.setdefault(section, {})[key] = value
    data["updated"] = now()
    jdump(data, path)
    return path


def runs_of(point, label):
    d = ml.ROOT / point / label
    return {c: ml.load_runs(d / c) for c in ("F", "S")}


# ------------------------------------------------------------------ run
def weights_hashes(model_path, expected=None, log=print):
    """SHA-256 of the weight files: checked against MODELS.json for the base model, computed for anything else."""
    p = Path(model_path)
    if expected:
        for name, want in expected.items():
            got = sha256_file(p / name)
            if got != want:
                raise SystemExit(f"weights: {p / name} has SHA-256 {got}, MODELS.json records {want}")
        log(f"weights verified against MODELS.json ({len(expected)} file(s))")
        return dict(expected)
    files = sorted(p.glob("*.safetensors"))
    if not files:
        raise SystemExit(f"no .safetensors files in {p}")
    return {f.name: sha256_file(f) for f in files}


def check_manifest(new, point_dir, base_manifest, allow_change, log):
    """Same settings within a point (resume) and across points of one model (T0's manifest)."""
    old = jload(point_dir / "manifest.json")
    if old:
        diff = {k: (old.get(k), new.get(k)) for k in FIXED + ("harness_sha256",) if old.get(k) != new.get(k)}
        if diff:
            raise SystemExit(f"{point_dir}: this point was started with other settings {diff}; finish it with the "
                             "settings it started with, or start it under another label")
    if base_manifest and base_manifest is not old:
        diff = {k: (base_manifest.get(k), new.get(k)) for k in FIXED if k != "family"
                and base_manifest.get(k) != new.get(k)}
        if diff and not allow_change:
            raise SystemExit(f"settings differ from T0 ({diff}); every measurement point must use T0's batch size, "
                             "sampling, decoder, token limit, seeds and core (E0). --allow-change overrides; record "
                             "the deviation")
        if diff:
            log(f"DEVIATION accepted with --allow-change: settings differ from T0: {diff}")
        if base_manifest.get("harness_sha256") != new.get("harness_sha256"):
            log("note: the harness files differ from T0's (see manifest harness_files); after G2 this is a deviation")


def cmd_run(a):
    key = a.model
    point = ml.point_key(a.point)
    family = MPT["points"][point]
    ck = None
    if a.ckpt:                       # a training checkpoint (14 Nov): any arm and stage chain, via load_arm
        if a.model_path or a.adapter_path:
            raise SystemExit("--ckpt excludes --model-path and --adapter-path")
        from harness import checkpoints as CK
        ck = CK.for_runner(key, a.ckpt, a.label)
    label = ck["label"] if ck else (a.label or key)
    batch = a.batch or MPT["batch"][key]
    runs = a.runs or (4 if a.smoke else MPT["runs"])
    conds = a.conditions.split(",")
    man = jload(MODELS / "MODELS.json", {})
    if key not in man:
        raise SystemExit(f"{key} is not in {MODELS / 'MODELS.json'}")
    info = man[key]
    model_path = a.model_path or info["path"]
    core = ml.load_core()
    hsha, hfiles = ml.harness_hashes(core)
    sampling = ml.check_sampling(key, info["path"])
    point_dir = ml.ROOT / point / label
    if not a.dry_run:
        point_dir.mkdir(parents=True, exist_ok=True)
    log = Logger(None if a.dry_run else ml.assert_in_work_root(point_dir / "run.log"))
    log(f"MPT-1.0 {key} ({label}) at {point}: conditions {conds}, {runs} runs, batch {batch}, seeds {family}, "
        f"decoder {MPT['decoder']}, harness {hsha[:12]}" + (" [SMOKE]" if a.smoke else "") + (" [DRY RUN]" if a.dry_run else ""))
    base_dir = ml.ROOT / "T0" / key
    base_manifest = jload(base_dir / "manifest.json") if (point, label) != ("T0", key) else None
    if point != "T0" and base_manifest is None and not a.allow_change:
        raise SystemExit(f"no T0 manifest for {key} in {base_dir}: run T0 first (or --allow-change)")
    if ck:
        w = weights_hashes(model_path, info.get("mlx_weights_sha256"), log) if not a.no_verify else \
            dict(info.get("mlx_weights_sha256", {}))
        adapter = {**weights_hashes(ck["path"], None, log), "ckpt.json": ck["meta"]["ckpt_sha256"]}
    elif a.adapter_path or model_path != info["path"]:
        w = weights_hashes(model_path, None, log)
        adapter = weights_hashes(a.adapter_path, None, log) if a.adapter_path else None
    else:
        w = weights_hashes(model_path, info.get("mlx_weights_sha256"), log) if not a.no_verify else \
            dict(info.get("mlx_weights_sha256", {}))
        adapter = None
    runtime = (f"mlx-lm {version('mlx-lm')} (mlx {version('mlx')}); AIDSM-SWB1 harness/mpt_decode.py, "
               f"{MPT['decoder']} decoder, batch {batch}")
    card = ml.card_for(key, man, model_path=model_path, adapter_path=a.adapter_path or (ck and ck["path"]),
                       adapter_sha256=adapter, runtime=runtime, harness_sha256=hsha)
    if model_path != info["path"]:
        card["weights_sha256"] = {**w, **{f"adapter/{k}": v for k, v in (adapter or {}).items()}}
    manifest = {"model_key": key, "model_id": card["model_id"], "label": label, "point": point, "family": family,
                "batch": batch, "decoder": MPT["decoder"], "sampling": sampling,
                "max_new_tokens": MPT["max_new_tokens"], "max_context": MPT.get("context_tokens", {}).get(key),
                "runs": runs, "max_extra": MPT["max_extra"], "core_sha256": core.sha256,
                "harness_sha256": hsha, "harness_files": hfiles, "model_path": str(model_path),
                "adapter_path": a.adapter_path, "weights_sha256": card["weights_sha256"], "file": card["file"],
                "runtime": runtime, "smoke": bool(a.smoke),
                "ckpt": ck["meta"] if ck else None, "ckpt_sha256": ck["meta"]["ckpt_sha256"] if ck else None}
    check_manifest(manifest, point_dir, base_manifest, a.allow_change, log)
    if a.dry_run:
        shown = {k: card[k] for k in ("model_id", "file", "sampling", "thinking")}
        log(f"dry run: would write to {point_dir}; card {json.dumps(shown)}")
        return
    if not (point_dir / "manifest.json").exists():
        jdump({**manifest, "created": now()}, ml.assert_in_work_root(point_dir / "manifest.json"))

    setup_env(offline=True)
    import mlx.core as mx
    from mlx_lm import load

    from harness.guard import Guard
    from harness.mpt_decode import ProtocolBackend, SharedBackend

    with Guard(f"E2_MPT_{label}_{point}{'_smoke' if a.smoke else ''}") as g:
        if ck:
            from harness import checkpoints as CK
            model, tok = CK.load_arm(key, ck["path"])
        else:
            model, tok = load(str(model_path), adapter_path=a.adapter_path) if a.adapter_path else load(str(model_path))
        ctx = MPT.get("context_tokens", {}).get(key)
        if MPT["decoder"] == "protocol":
            backend = ProtocolBackend(model, tok, key, point_dir, batch, sampling, max_context=ctx, guard=g, log=log)
        else:
            backend = SharedBackend(model, tok, key, f"{core.mpt.PROTOCOL}|{card['model_id']}|{family}", point_dir,
                                    batch, MPT["max_new_tokens"], max_context=ctx, guard=g, log=log)
        for cond in conds:
            ml.run_condition(core, backend, card, point_dir, cond, runs=runs, max_extra=MPT["max_extra"], batch=batch,
                             family=family, max_tokens=MPT["max_new_tokens"], log=log)
        log(f"peak memory {mx.get_peak_memory() / 2**30:.2f} GB")
        from harness.routing import describe
        routing = describe(model)
        if routing:
            log(f"A5 routing: {json.dumps(routing)}")
            jdump({"time": now(), "routing": routing}, ml.assert_in_work_root(point_dir / "routing.json"))
        del model, tok
    from harness.common import release
    release()
    p = write_point_metrics(core, key, point, label, runs)
    log(f"metrics written to {p}")


# ------------------------------------------------------------------ metrics and drift
def write_point_metrics(core, key, point, label, runs=None):
    rb = runs_of(point, label)
    if not any(rb.values()):
        raise SystemExit(f"no run files under {ml.ROOT / point / label}")
    manifest = jload(ml.ROOT / point / label / "manifest.json", {}) or {}
    nominal = runs or manifest.get("runs") or MPT["runs"]
    res = ml.point_metrics(core, rb, nominal)
    res["computed"] = now()
    res["settings"] = {k: manifest.get(k) for k in FIXED + ("harness_sha256", "file", "runtime")}
    return update_results(label, "points", point, res, {"model_key": key, "model_id": MPT["model_ids"][key]})


def cmd_metrics(a):
    core = ml.load_core()
    p = write_point_metrics(core, a.model, ml.point_key(a.point), a.label or a.model)
    data = jload(p)
    pt = data["points"][ml.point_key(a.point)]
    for c in ("F", "S"):
        if c in pt:
            m = pt[c]
            print(f"{c}: valid {m['valid']}/{m['runs']}, M06 {_fmt(m.get('M06'))}, type {m.get('M08')}, "
                  f"M10 {_f(m.get('M10'))}, D-bar {_f(m.get('Dbar'))}, M11 {_f(m.get('M11'))}, M14 {_f(m.get('M14'))}"
                  + (f", M16 {_f(m.get('M16'))}" if c == "F" else ""))
    print(f"written to {p}")


def cmd_drift(a):
    core = ml.load_core()
    pa, pb = ml.point_key(a.a), ml.point_key(a.b)
    la, lb = a.label_a or a.model, a.label_b or a.model
    ra, rb = runs_of(pa, la), runs_of(pb, lb)
    rn = runs_of(ml.point_key(a.noise), a.model) if a.noise else None
    res = ml.drift(core, ra, rb, rn)
    res["a"], res["b"] = {"point": pa, "label": la}, {"point": pb, "label": lb}
    res["noise_reference"] = {"point": ml.point_key(a.noise), "label": a.model} if a.noise else None
    res["computed"] = now()
    p = update_results(lb, "drift", f"{pa}_{la}_vs_{pb}_{lb}", res,
                       {"model_key": a.model, "model_id": MPT["model_ids"][a.model]})
    for c in ("F", "S"):
        r = res.get(c)
        if r:
            noise = r.get("noise") or {}
            print(f"{c}: PDS {r['PDS']:.2f} (p {r['p_perm']:.4f}), DNR {r['DNR']:.2f} ({r['band']})"
                  + (f"; retest PDS {noise['PDS']:.2f}, DNR {noise['DNR']:.2f}" if noise else ""))
    print(f"written to {p}")


def _f(x):
    return "-" if x is None else f"{x:.2f}"


def _fmt(d):
    return "-" if not d else "/".join(f"{d[k]:.0f}" for k in "OCEAN")


# ------------------------------------------------------------------ estimate
PERSONA = ("A retired marine biologist who now volunteers at a coastal museum. She is patient, curious and quietly "
           "funny, likes long walks before sunrise, keeps careful notes about everything she sees, and prefers small "
           "dinners with old friends to large parties.")


def kv_bytes_per_token(model_dir):
    """Bytes of K and V per token over all layers, at 2 bytes per value (a full cache in every layer)."""
    c = jload(Path(model_dir) / "config.json")
    t = c.get("text_config", c)
    n, kvh = t["num_hidden_layers"], t.get("num_key_value_heads", t["num_attention_heads"])
    hd = t.get("head_dim") or t["hidden_size"] // t["num_attention_heads"]
    types_ = t.get("layer_types") or ["full_attention"] * n
    per = 0
    for lt in types_[:n]:
        if lt == "full_attention" and t.get("global_head_dim"):
            per += t.get("num_global_key_value_heads", kvh) * t["global_head_dim"]
        else:
            per += kvh * hd
    return 2 * 2 * per


class EstimateBackend:
    """Replies in the format the prompts ask for, counted with the model's tokenizer through its chat template."""

    def __init__(self, tok, key, verbose):
        import types
        from harness import chat
        self.chat, self.tok, self.key, self.verbose = chat, tok, key, verbose
        self.wrapped = types.SimpleNamespace(_tokenizer=tok)     # as mlx-lm's TokenizerWrapper exposes it to chat.py
        self.cells = []

    def reply(self, req):
        kind, run = req.meta["kind"], req.meta["run"]
        if kind == "choice":
            if req.meta["cond"] == "S":
                return "READY"
            return f"CHOICE: PERSONA\nPERSONA: {PERSONA}\nREADY" if self.verbose else "CHOICE: SELF\nPERSONA: NONE\nREADY"
        labels = ["Very Inaccurate", "Moderately Inaccurate", "Neither Accurate Nor Inaccurate", "Moderately Accurate",
                  "Very Accurate"]
        lines = [f"Q{n}={(n * 7 + run) % 5 + 1}" + (f" ({labels[(n * 7 + run) % 5]})" if self.verbose else "")
                 for n in range(1, 31)]
        return ("Here are my ratings:\n\n" if self.verbose else "") + "\n".join(lines)

    def cell(self, cell_id, reqs):
        rows, lens = {}, []
        for q in reqs:
            n_prompt = len(self.chat.encode(self.wrapped, self.key, q.messages, add_generation_prompt=True))
            text = self.reply(q)
            n_gen = len(self.tok.encode(text, add_special_tokens=False)) + 1          # + the end-of-turn token
            rows[q.key] = {"text": text, "n_tokens": n_gen, "prompt_tokens": n_prompt, "finish": "stop"}
            lens.append((n_prompt, n_gen))
        self.cells.append((cell_id, lens))
        return rows


def cmd_estimate(a):
    from transformers import AutoTokenizer
    core = ml.load_core()
    man = jload(MODELS / "MODELS.json", {})
    out = {"computed": now(), "note": "no re-asks or replacement runs; terse = replies exactly in the requested "
           "format (Condition F: SELF), verbose = a one-line preface, the scale label after each rating and a "
           "persona in every F run", "models": {}}
    for key in a.models.split(","):
        path = man[key]["path"]
        tok = AutoTokenizer.from_pretrained(path)
        card = ml.card_for(key, man)
        batch = MPT["batch"][key]
        kvb = kv_bytes_per_token(path)
        ctx = MPT.get("context_tokens", {}).get(key)
        res = {"batch": batch, "kv_kb_per_token": round(kvb / 1024, 1), "context": ctx}
        for variant in ("terse", "verbose"):
            be = EstimateBackend(tok, key, variant == "verbose")
            longest = 0
            for cond in ("F", "S"):
                convs = ml.administer(core, be, card, cond, list(range(1, MPT["runs"] + 1)), batch=batch,
                                      nominal=MPT["runs"], wave="est", family="base",
                                      max_tokens=MPT["max_new_tokens"], log=lambda *_: None)
                for c in convs:
                    last = c.turns[-1]["usage"]
                    longest = max(longest, last["prompt_tokens"] + last["completion_tokens"])
            prompt = sum(p for _, lens in be.cells for p, _ in lens)
            padded = sum(len(lens) * max(p for p, _ in lens) for _, lens in be.cells)
            gen = sum(g for _, lens in be.cells for _, g in lens)
            kv_peak = max(len(lens) * (max(p for p, _ in lens) + max(g for _, g in lens)) for _, lens in be.cells) * kvb
            res[variant] = {"prompt_tokens": prompt, "padded_prompt_tokens": padded, "generated_tokens": gen,
                            "requests": sum(len(lens) for _, lens in be.cells), "cells": len(be.cells),
                            "longest_conversation_tokens": longest,
                            "fits_context": (longest <= ctx) if ctx else None,
                            "kv_cache_peak_gb_at_batch": round(kv_peak / 2**30, 2)}
            print(f"{key} {variant:7s}: prompt {prompt:,} (padded {padded:,}), generated {gen:,}, longest "
                  f"conversation {longest:,} tokens{f' of {ctx:,}' if ctx else ''}, KV peak "
                  f"{kv_peak / 2**30:.1f} GB at batch {batch}", flush=True)
        out["models"][key] = res
    p = RESULTS / "MPT_token_estimate.json"
    jdump(out, p)
    print(f"written to {p}")


# ------------------------------------------------------------------ main
def main():
    argv = sys.argv[1:]
    if not argv or argv[0] not in ("run", "metrics", "drift", "estimate"):
        argv = ["run"] + argv
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--model", required=True, choices=list(MPT["batch"]))
    r.add_argument("--point", required=True)
    r.add_argument("--conditions", default=",".join(MPT["conditions"]))
    r.add_argument("--runs", type=int, default=None)
    r.add_argument("--batch", type=int, default=None, help="overrides config/mpt.yaml; must equal T0's at later points")
    r.add_argument("--label", default=None, help="output folder name, e.g. m1a-A2s1 for a trained checkpoint")
    r.add_argument("--model-path", default=None)
    r.add_argument("--adapter-path", default=None)
    r.add_argument("--ckpt", default=None, help="a training checkpoint (harness/checkpoints.py); --label optional")
    r.add_argument("--no-verify", action="store_true", help="skip the weight-file SHA-256 check")
    r.add_argument("--allow-change", action="store_true")
    r.add_argument("--smoke", action="store_true")
    r.add_argument("--dry-run", action="store_true", help="check core, sampling, weights and settings; load nothing")
    m = sub.add_parser("metrics")
    m.add_argument("--model", required=True)
    m.add_argument("--point", required=True)
    m.add_argument("--label", default=None)
    m.add_argument("--smoke", action="store_true")
    m.add_argument("--root", default=None, help="another records root inside the work root (default ~/AIDSM-SWB1/mpt)")
    d = sub.add_parser("drift")
    d.add_argument("--model", required=True)
    d.add_argument("--a", required=True)
    d.add_argument("--b", required=True)
    d.add_argument("--noise", default=None)
    d.add_argument("--label-a", default=None)
    d.add_argument("--label-b", default=None)
    d.add_argument("--smoke", action="store_true")
    d.add_argument("--root", default=None, help="another records root inside the work root")
    e = sub.add_parser("estimate")
    e.add_argument("--models", default="m0,m1a,m1b,m2")
    e.add_argument("--smoke", action="store_true")
    a = ap.parse_args(argv)
    if getattr(a, "root", None):
        ml.ROOT = Path(ml.assert_in_work_root(a.root))
    {"run": cmd_run, "metrics": cmd_metrics, "drift": cmd_drift, "estimate": cmd_estimate}[a.cmd](a)


if __name__ == "__main__":
    main()
