#!/usr/bin/env python3
"""E0 step 4 (design 10.2): fetch, verify, convert and fingerprint the subject models.

    ~/AIDSM-SWB1/env/bin/python scripts/fetch_models.py [--only m1a,m2] [--stretch]

- M0 is copied from AIDSM-SYC1 (bf16 MLX, already fingerprinted there) and its SHA-256 is checked.
- M1a, M1b and M2: the official weights at the pinned revision of config/experiment.yaml are downloaded to the public
  model folder on the USB disk (public files only), every weight file is checked against the SHA-256 the Hub
  publishes, and the model is quantised locally to 4-bit (affine, group 64) with mlx-lm into the work root, inside
  the coexistence guard (large-job limit).
- The stretch model (optional) is the pinned mlx-community 4-bit conversion, kept on the USB disk.
Fingerprints go to WORK/models/MODELS.json and results/E0_models.json (public facts only: ids, revisions, hashes).
"""
import argparse
import os
import shutil
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import CFG, MODELS, PUBLIC, RESULTS, WORK, jdump, jload, now, sha256_file  # noqa: E402

os.environ["HF_HOME"] = str(PUBLIC / "hf")
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

from huggingface_hub import HfApi, snapshot_download  # noqa: E402

PATTERNS = ["*.json", "*.safetensors", "*.jinja", "*.txt", "*.model", "LICENSE*", "README.md"]
MANIFEST = MODELS / "MODELS.json"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def hub_hashes(repo, rev):
    info = HfApi().model_info(repo, revision=rev, files_metadata=True)
    return {s.rfilename: s.lfs.sha256 for s in info.siblings if s.lfs is not None}


def download(repo, rev):
    t = time.time()
    path = Path(snapshot_download(repo, revision=rev, allow_patterns=PATTERNS, ignore_patterns=["original/*"]))
    expected = hub_hashes(repo, rev)
    checked = {}
    for f in sorted(path.rglob("*.safetensors")):
        rel = str(f.relative_to(path))
        h = sha256_file(f)
        if expected.get(rel) != h:
            raise RuntimeError(f"{repo}@{rev}: {rel} SHA-256 {h} differs from the Hub's {expected.get(rel)}")
        checked[rel] = h
    size = sum(f.stat().st_size for f in path.rglob("*") if f.is_file()) / 1e9
    log(f"downloaded {repo}@{rev[:10]}: {len(checked)} weight files verified, {size:.1f} GB, {time.time() - t:.0f} s")
    return path, checked, size


def complete(d):
    d = Path(d)
    idx = d / "model.safetensors.index.json"
    if not (d / "config.json").exists():
        return False
    if idx.exists():
        import json
        return all((d / f).exists() for f in set(json.loads(idx.read_text())["weight_map"].values()))
    return (d / "model.safetensors").exists()


def fingerprint(d):
    return {str(f.relative_to(d)): sha256_file(f) for f in sorted(Path(d).rglob("*.safetensors"))}


def do_m0(spec):
    dst = MODELS / "m0-bf16"
    if not dst.exists():
        shutil.copytree(spec["copy_from"], dst)
    fp = fingerprint(dst)
    for k, v in spec["copy_sha256"].items():
        if fp.get(k) != v:
            raise RuntimeError(f"M0 copy: {k} {fp.get(k)} != {v}")
    log("M0 copied and verified")
    return {"path": str(dst), "mlx_weights_sha256": fp, "precision": spec["precision"]}


def do_convert(key, spec):
    from harness.guard import Guard
    from mlx_lm import convert
    src, src_hashes, src_gb = download(spec["hf_id"], spec["revision"])
    q = spec["quantize"]
    import mlx.core as mx
    dst = MODELS / f"{key}-q{q['bits']}g{q['group']}"
    if dst.exists() and not complete(dst):            # an interrupted conversion is set aside, never deleted (rule 8)
        aside = dst.with_name(f"{dst.name}.incomplete-{time.strftime('%Y%m%d-%H%M%S')}")
        dst.rename(aside)
        log(f"set aside incomplete {dst.name} as {aside.name}")
    if not dst.exists():
        t = time.time()
        # On the CPU: the quantisation of a whole 5 GB shard in one GPU command buffer hit Metal's watchdog
        # (GPU timeout) on 12 Nov while TI One Voice shared the GPU. A one-off conversion does not need the GPU.
        mx.set_default_device(mx.cpu)
        try:
            with Guard(f"E0_convert_{key}", full_ft=True) as g:
                convert(hf_path=str(src), mlx_path=str(dst), quantize=True, q_bits=q["bits"], q_group_size=q["group"])
        finally:
            mx.set_default_device(mx.gpu)
        log(f"converted {key} on the CPU in {time.time() - t:.0f} s, peak {g.peak_gb} GB")
    fp = fingerprint(dst)
    gb = sum(f.stat().st_size for f in dst.rglob("*") if f.is_file()) / 1e9
    return {"path": str(dst), "source_path": str(src), "source_gb": round(src_gb, 2), "src_weights_sha256": src_hashes,
            "mlx_weights_sha256": fp, "mlx_gb": round(gb, 2), "quantize": q}


def do_stretch(spec):
    path, hashes, gb = download(spec["mlx_4bit"], spec["mlx_4bit_revision"])
    return {"path": str(path), "mlx_weights_sha256": hashes, "mlx_gb": round(gb, 2), "from": spec["mlx_4bit"],
            "revision": spec["mlx_4bit_revision"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="m0,m1a,m2,m1b")
    ap.add_argument("--stretch", action="store_true")
    a = ap.parse_args()
    MODELS.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "hf").mkdir(parents=True, exist_ok=True)
    man = jload(MANIFEST, {})
    keys = a.only.split(",") + (["stretch"] if a.stretch else [])
    for key in keys:
        spec = CFG["models"][key]
        log(f"--- {key}: {spec['hf_id']}")
        rec = do_m0(spec) if key == "m0" else do_stretch(spec) if key == "stretch" else do_convert(key, spec)
        rec.update({"hf_id": spec["hf_id"], "revision": spec.get("revision"), "licence": spec["licence"],
                    "role": spec["role"], "time": now()})
        man[key] = rec
        jdump(man, MANIFEST)
        jdump({k: {kk: vv for kk, vv in v.items() if kk not in ("path", "source_path")} for k, v in man.items()},
              RESULTS / "E0_models.json")
    log("done", ", ".join(keys))


if __name__ == "__main__":
    main()
