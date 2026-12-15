"""Checkpoints of the E3/E4 training runs (harness/train.py) and `load_arm`, the one loader every measurement runner
uses for a trained model (`--ckpt DIR`).

Layout (design 11.2: kept as base plus adapter chains, never full copies):

    ckpt/<run_id>/manifest.json       the run: config, code SHA-256s, data manifest hashes, seeds (harness/train.py)
    ckpt/<run_id>/p000 ... p100       one checkpoint per LITE point (pNNN = per cent of the stage); p100 = stage end
    ckpt/<run_id>/resume/             the resume slot (train.py), replaced at every LITE point

A checkpoint folder holds `ckpt.json` and the trainable part of *its own stage* only; its `parent` names the stage
end it was trained on (null for the knowledge stage, which starts from the base model). `load_arm` follows the parents
down to the base model and applies the chain in order:

    A2, A3  adapters.safetensors + adapter_config.json in mlx-lm's format. Stage 1 is a plain mlx-lm LoRA adapter, so
            mlx_lm.load(base, adapter_path=<p100 of stage 1>) also works. A stage-2 file has the same keys (each stage
            is an additive delta on the same inputs, harness/arms.py StackedLoRA): the chain applies stage 1, then
            stacks stage 2; mlx_lm.load with the stage-2 folder alone gives the base plus stage 2 only.
    A4      new_blocks.safetensors: the inserted blocks' weights, keyed as in the expanded model, and the source blocks
            (`picks`) in ckpt.json; insert_blocks(picks) is deterministic, so this is all an A4 model needs. The skill
            stage continues the same blocks: its file replaces the knowledge stage's.
    A5      experts.safetensors (every expert of the stage), router.npz + router.json (harness/routing.py). The skill
            stage stacks a second set of experts on the first; expert e of both stages is active together.
    A1      model.safetensors (every weight, bf16) with the base's config and tokenizer files, so the folder is an
            mlx-lm model folder of its own (M0 only); a later A1 checkpoint replaces the earlier ones.

A parent is recorded relative to the checkpoint root that holds both (ckpt/<run_id>/pNNN), so a chain stays valid
when the root is moved or copied as a whole. `ckpt_sha256(dir)` is the SHA-256 of ckpt.json, which lists the SHA-256 of every file of the folder and the
ckpt_sha256 of its parent: one hash for the whole chain, recorded in every measurement's meta.
"""
import json
import shutil
from pathlib import Path

from .common import CKPT, MODELS, jload, sha256_file

FORMAT = "aidsm-swb1-ckpt-1"
BASE_FILES = ("config.json", "generation_config.json", "tokenizer.json", "tokenizer_config.json", "chat_template.jinja",
              "special_tokens_map.json", "tokenizer.model", "vocab.json", "merges.txt")


def ckpt_json(d):
    p = Path(d) / "ckpt.json"
    if not p.exists():
        raise FileNotFoundError(f"{d}: no ckpt.json (not a training checkpoint)")
    j = json.loads(p.read_text(encoding="utf-8"))
    if j.get("format") != FORMAT:
        raise ValueError(f"{d}: format {j.get('format')}, expected {FORMAT}")
    return j


def ckpt_sha256(d):
    return sha256_file(Path(d) / "ckpt.json")


def resolve(d, root=None):
    """A checkpoint path: absolute, or relative to the checkpoint root."""
    p = Path(d).expanduser()
    return p if p.is_absolute() else Path(root or CKPT) / p


def chain(d, root=None, verify=True):
    """[(dir, ckpt.json)] from the first stage to `d`. With verify, every file's SHA-256 and every parent hash."""
    out = []
    cur = resolve(d, root)
    while cur is not None:
        j = ckpt_json(cur)
        if verify:
            for f, h in j["files"].items():
                if sha256_file(cur / f) != h:
                    raise ValueError(f"{cur / f}: SHA-256 differs from ckpt.json")
        out.append((cur, j))
        par = j.get("parent")
        if par:                                          # a relative parent is relative to this checkpoint's root
            nxt = resolve(par["dir"], cur.parent.parent)
            if verify and ckpt_sha256(nxt) != par["ckpt_sha256"]:
                raise ValueError(f"{cur}: its parent {nxt} changed since it was trained")
            cur = nxt
        else:
            cur = None
    return list(reversed(out))


def summary(d, root=None):
    """What a runner records about a checkpoint (no text)."""
    j = ckpt_json(resolve(d, root))
    return {"ckpt": str(resolve(d, root)), "ckpt_sha256": ckpt_sha256(resolve(d, root)), "run_id": j["run_id"],
            "model_key": j["model_key"], "arm": j["arm"], "stage": j["stage"], "point": j["point"], "step": j["step"],
            "tokens": j["tokens"], "seed": j["seed"],
            "chain": [{"run_id": c["run_id"], "stage": c["stage"], "point": c["point"]} for _, c in chain(d, root, False)]}


def default_tag(d, root=None):
    """A run-folder name for a checkpoint's measurements, e.g. 'E3-m0-A2-s1-p050'."""
    j = ckpt_json(resolve(d, root))
    return f"{j['run_id']}-{j['point']}"


# ------------------------------------------------------------------------------------------------ the stage's part
def stage_params(model, arm, info=None):
    """{key: array} of what a checkpoint of this stage keeps (keys as in model.parameters())."""
    from mlx.utils import tree_flatten
    from . import arms
    if arm in ("A2", "A3"):
        return dict(tree_flatten(model.trainable_parameters()))
    if arm == "A4":
        return arms.new_block_weights(model, info["positions"])
    if arm == "A5":
        out = {}
        for path, m in arms.outermost(model, arms.ExpertLoRA):
            for k, v in m.items():
                if k.startswith(("a", "b")) and k[1:].isdigit():
                    out[f"{path}.{k}"] = v
        return out
    if arm == "A1":
        return dict(tree_flatten(model.parameters()))
    raise ValueError(arm)


def _aside(p):
    n = len(list(p.parent.glob(p.name + ".aside*")))
    p.rename(p.with_name(f"{p.name}.aside{n}"))


def save(model, d, *, run_id, model_key, arm, stage, stage_index, point, step, tokens, seed, parent, info,
         base_path, router=None, extra=None, replace_unrecorded=False):
    """Write one checkpoint folder atomically (a temporary folder renamed at the end). Returns its ckpt.json.
    A folder that exists is never overwritten; with replace_unrecorded (a resumed run reaching a point that the
    stopped run had written but not recorded) it is renamed <name>.asideN first."""
    import mlx.core as mx
    from . import arms
    d = Path(d)
    if d.exists():
        if not replace_unrecorded:
            raise FileExistsError(f"{d} exists: checkpoints are never overwritten")
        _aside(d)
    tmp = d.with_name(d.name + ".tmp")
    if tmp.exists():                                       # a write cut short earlier: set aside, never deleted
        _aside(tmp)
    tmp.mkdir(parents=True)
    params = stage_params(model, arm, info)
    j = {"format": FORMAT, "run_id": run_id, "model_key": model_key, "arm": arm, "stage": stage,
         "stage_index": stage_index, "point": point, "step": step, "tokens": tokens, "seed": seed, "parent": parent,
         "base": {"path": str(base_path), "weights_sha256": (jload(MODELS / "MODELS.json", {}) or {})
                  .get(model_key, {}).get("mlx_weights_sha256")},
         "n_params": int(sum(v.size for v in params.values())), "files": {}}
    if arm in ("A2", "A3"):
        mx.save_safetensors(str(tmp / "adapters.safetensors"), params)
        cfg = {"fine_tune_type": "lora", "num_layers": len(arms.layers_of(model)),
               "lora_parameters": dict(arms.LORA), "aidsm_stage": stage, "aidsm_stage_index": stage_index}
        (tmp / "adapter_config.json").write_text(json.dumps(cfg, indent=1) + "\n", encoding="utf-8")
        j["lora"] = dict(arms.LORA)
    elif arm == "A4":
        mx.save_safetensors(str(tmp / "new_blocks.safetensors"), params)
        j["a4"] = {"picks": info["after_blocks"], "positions": info["positions"], "new_layers": info["new_layers"]}
    elif arm == "A5":
        mx.save_safetensors(str(tmp / "experts.safetensors"), params)
        j["a5"] = {"experts": list(arms.EXPERTS), "rank": info.get("rank", arms.EXPERT_RANK),
                   "scale": arms.LORA["scale"], "trained": info.get("trained_experts", [])}
        if router is not None:
            router.save(tmp)
    elif arm == "A1":
        mx.save_safetensors(str(tmp / "model.safetensors"), params, metadata={"format": "mlx"})
        for f in BASE_FILES:
            if (Path(base_path) / f).exists():
                shutil.copy2(Path(base_path) / f, tmp / f)
    j.update(extra or {})
    j["files"] = {p.name: sha256_file(p) for p in sorted(tmp.iterdir()) if p.is_file()}
    (tmp / "ckpt.json").write_text(json.dumps(j, indent=1) + "\n", encoding="utf-8")
    tmp.rename(d)
    return j


# ------------------------------------------------------------------------------------------------ loading
def apply_chain(model, links):
    """Apply [(dir, ckpt.json)] (first stage first) to a freshly loaded base model. Returns the set-up info of the
    last link (A4 positions, A5 expert layers of the last stage), frozen."""
    import mlx.core as mx
    from mlx_lm.tuner.utils import linear_to_lora_layers
    from . import arms
    from .routing import Router
    info = {}
    if not links:
        return info
    arm = links[0][1]["arm"]
    if any(j["arm"] != arm for _, j in links):
        raise ValueError("a chain mixes arms")
    if arm == "A1":                                       # the last full checkpoint holds everything
        d, j = links[-1]
        model.load_weights(str(d / "model.safetensors"), strict=True)
    elif arm == "A4":
        first = links[0][1]["a4"]
        picks, positions, _ = arms.insert_blocks(model, picks=first["picks"])
        if positions != first["positions"]:
            raise ValueError("A4: insert_blocks gave other positions than recorded")
        for _, j in links:
            if j["a4"]["picks"] != first["picks"]:
                raise ValueError("A4: every stage must continue the same inserted blocks")
        d, j = links[-1]
        model.load_weights(list(mx.load(str(d / "new_blocks.safetensors")).items()), strict=False)
        info = {"after_blocks": picks, "positions": positions, "new_layers": len(picks)}
    elif arm in ("A2", "A3"):
        for k, (d, j) in enumerate(links):
            if k == 0:
                linear_to_lora_layers(model, len(arms.layers_of(model)), j["lora"])
            else:
                arms.stack_lora(model, j["lora"])
            _load_exact(model, d / "adapters.safetensors")
    elif arm == "A5":
        for k, (d, j) in enumerate(links):
            a = j["a5"]
            info["wrapped"] = arms.add_experts(model, n=len(a["experts"]), rank=a["rank"], scale=a["scale"],
                                               stack=k > 0)
            _load_exact(model, d / "experts.safetensors")
        d, j = links[-1]
        if (d / "router.npz").exists():
            info["router"] = Router.load(d)
        arms.set_active(model, 0)
    else:
        raise ValueError(arm)
    model.freeze()
    return info


def _load_exact(model, path):
    """Load a stage file; every tensor must match a parameter of the model in name and shape."""
    import mlx.core as mx
    from mlx.utils import tree_flatten
    w = mx.load(str(path))
    have = dict(tree_flatten(model.parameters()))
    bad = [k for k, v in w.items() if k not in have or have[k].shape != v.shape]
    if bad:
        raise ValueError(f"{path}: {len(bad)} tensors do not match the model, e.g. {bad[:3]}")
    model.load_weights(list(w.items()), strict=False)


def load_arm(model_key, ckpt_dir, root=None, base_path=None, verify=True, route=True):
    """(model, tokenizer) of a trained checkpoint, for every arm and stage chain. The base model comes from
    MODELS.json (or base_path); it must be the model the chain was trained on. A5: the router of the last stage is
    attached and the decoders routed (harness/routing.py)."""
    from mlx_lm import load
    links = chain(ckpt_dir, root, verify=verify)
    keys = {j["model_key"] for _, j in links}
    if keys != {model_key}:
        raise ValueError(f"{ckpt_dir} was trained on {sorted(keys)}, not {model_key}")
    if base_path is None:
        man = jload(MODELS / "MODELS.json", {}) or {}
        base_path = man.get(model_key, {}).get("path") or links[0][1]["base"]["path"]
    model, tok = load(str(base_path))
    info = apply_chain(model, links)
    if route and info.get("router") is not None:
        from .routing import attach
        attach(model, info["router"])
    return model, tok


def ckpt_bytes(d):
    return sum(p.stat().st_size for p in Path(d).iterdir() if p.is_file())


# ------------------------------------------------------------------------------------------------ the runners' --ckpt
CKPT_HELP = ("a training checkpoint (ckpt/<run_id>/pNNN, absolute or relative to the work root's ckpt/), loaded with "
             "harness/checkpoints.load_arm; the run folder's name defaults to <run_id>-<point>")


def for_runner(model_key, ckpt, tag=None, root=None):
    """What a measurement runner needs for --ckpt: the run-folder label, the checkpoint folder, and the record for its
    meta (ckpt_sha256 covers the whole chain). Exits when the checkpoint is of another model."""
    import sys
    d = resolve(ckpt, root)
    try:
        s = summary(d, root)
    except (FileNotFoundError, ValueError) as e:
        sys.exit(f"--ckpt {ckpt}: {e}")
    if s["model_key"] != model_key:
        sys.exit(f"--ckpt {d} was trained on {s['model_key']}, not {model_key}")
    return {"label": tag or default_tag(d, root), "path": str(d), "meta": s}


def runner_load(model_key, ckpt_path, root=None):
    """(model, tokenizer) for a runner, and what to record about routing (A5) once generation is done."""
    return load_arm(model_key, ckpt_path, root=root)
