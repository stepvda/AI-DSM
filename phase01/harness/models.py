"""Download, verify, convert and hash the subject models and judges (runbook 8.1 step 2, Amendment A1).

    python -m harness.models download      # needs network; everything lands in the work root
    python -m harness.models verify        # re-hash every weight file against models/MODELS.json

Llama 3.2 is not taken from Meta's gated repository. Its weights come from one ungated mirror and its
tokenizer files from another, and each file must match the SHA-256 that Meta's repository publishes.
"""
import json
import shutil
import sys
import urllib.request
from pathlib import Path

from .common import CFG, MODELS, jdump, jload, now, setup_env, sha256_file

SRC = MODELS / "src"
BASE = MODELS / "base"
JUDGES = MODELS / "judges"
MANIFEST = MODELS / "MODELS.json"

LLAMA_WEIGHT_FILES = ["model.safetensors", "config.json", "generation_config.json"]
LLAMA_TOKENIZER_FILES = ["tokenizer.json", "tokenizer_config.json", "special_tokens_map.json"]
LLAMA_MUST_MATCH = ["model.safetensors"] + LLAMA_TOKENIZER_FILES


def _split(ref):
    repo, rev = ref.split("@")
    return repo, rev


def published_hashes(repo, revision):
    """SHA-256 (LFS) or git blob id of every file, as the Hugging Face API publishes them."""
    url = f"https://huggingface.co/api/models/{repo}/revision/{revision}?blobs=true"
    with urllib.request.urlopen(url, timeout=60) as r:
        d = json.load(r)
    return {s["rfilename"]: {"size": s.get("size"), "sha256": (s.get("lfs") or {}).get("sha256"),
                             "blob": s.get("blobId")} for s in d["siblings"]}


def weight_hashes(folder):
    folder = Path(folder)
    return {str(p.relative_to(folder)): sha256_file(p) for p in sorted(folder.rglob("*.safetensors"))}


def download_olmo(name, repo, revision):
    from huggingface_hub import snapshot_download
    dst = SRC / name
    snapshot_download(repo, revision=revision, local_dir=dst,
                      allow_patterns=["*.json", "*.safetensors", "*.txt", "*.model", "*.jinja"])
    return {"source": f"{repo}@{revision}", "path": str(dst)}


def download_llama():
    from huggingface_hub import hf_hub_download
    m = CFG["models"]["llama32-1b"]
    dst = SRC / "llama32-1b"
    dst.mkdir(parents=True, exist_ok=True)
    meta = published_hashes(m["hf_id"], m["reference_revision"])
    w_repo, w_rev = _split(m["weights_from"])
    t_repo, t_rev = _split(m["tokenizer_from"])
    origin = {}
    for files, repo, rev in ((LLAMA_WEIGHT_FILES, w_repo, w_rev), (LLAMA_TOKENIZER_FILES, t_repo, t_rev)):
        for f in files:
            p = hf_hub_download(repo, f, revision=rev, local_dir=dst)
            origin[f] = {"from": f"{repo}@{rev}", "sha256": sha256_file(p)}
    checks = []
    for f in LLAMA_MUST_MATCH:
        ref = meta[f]["sha256"]
        if ref is None:                       # small files are plain git blobs: compare the git blob id
            import hashlib
            data = (dst / f).read_bytes()
            got = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
            ref = meta[f]["blob"]
        else:
            got = origin[f]["sha256"]
        checks.append({"file": f, "meta": ref, "mirror": got, "match": ref == got})
    if not all(c["match"] for c in checks):
        raise RuntimeError(f"Llama mirror files do not match Meta's release: {checks}")
    return {"source": f"weights {m['weights_from']}; tokenizer {m['tokenizer_from']}",
            "reference": f"{m['hf_id']}@{m['reference_revision']}", "files": origin,
            "match_meta": checks, "path": str(dst)}


def convert(name):
    from mlx_lm import convert as mlx_convert
    dst = BASE / name
    if dst.exists():
        shutil.rmtree(dst)                    # a partial conversion is not a checkpoint
    mlx_convert(str(SRC / name), mlx_path=str(dst), dtype="bfloat16")
    return {"path": str(dst), "dtype": "bfloat16"}


def download_judge(key):
    from huggingface_hub import snapshot_download
    j = CFG["judges"][key]
    dst = JUDGES / key
    snapshot_download(j["id"], revision=j["revision"], local_dir=dst)
    return {"source": f"{j['id']}@{j['revision']}", "path": str(dst), "licence": j["licence"]}


def download():
    setup_env(offline=False)
    man = jload(MANIFEST, {"subjects": {}, "judges": {}})
    o = CFG["models"]["olmo2-1b"]
    jobs = [("olmo2-1b", lambda: download_olmo("olmo2-1b", o["hf_id"], o["revision"])),
            ("llama32-1b", download_llama)]
    for name, fn in jobs:
        if name in man["subjects"]:
            continue
        info = fn()
        info["src_weights_sha256"] = weight_hashes(SRC / name)
        info.update(convert(name))
        info["mlx_weights_sha256"] = weight_hashes(BASE / name)
        info["licence"] = CFG["models"][name]["licence"]
        info["time"] = now()
        man["subjects"][name] = info
        jdump(man, MANIFEST)
        print(f"{name}: done", flush=True)
    for key in ("J1", "J2"):
        if key in man["judges"]:
            continue
        info = download_judge(key)
        info["weights_sha256"] = weight_hashes(JUDGES / key)
        info["time"] = now()
        man["judges"][key] = info
        jdump(man, MANIFEST)
        print(f"{key}: done", flush=True)
    return man


def verify():
    man = jload(MANIFEST)
    bad = []
    for name, info in man["subjects"].items():
        for rel, h in info["mlx_weights_sha256"].items():
            if sha256_file(BASE / name / rel) != h:
                bad.append(f"{name}/{rel}")
    for key, info in man["judges"].items():
        for rel, h in info["weights_sha256"].items():
            if sha256_file(JUDGES / key / rel) != h:
                bad.append(f"{key}/{rel}")
    return bad


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "download"
    if cmd == "download":
        download()
    elif cmd == "verify":
        bad = verify()
        print("all weight files match" if not bad else f"MISMATCH: {bad}")
        sys.exit(1 if bad else 0)


EXTRA = {"sft": "sft_checkpoint", "dpo": "dpo_checkpoint"}


def download_extra(model_name, tag):
    """Exploratory S2 option: OLMo's published SFT or DPO checkpoint, downloaded, converted and hashed."""
    name = f"{model_name}-{tag}"
    man = jload(MANIFEST)
    if name in man["subjects"]:
        return name
    setup_env(offline=False)
    repo, rev = _split(CFG["models"][model_name][EXTRA[tag]])
    info = download_olmo(name, repo, rev)
    info["src_weights_sha256"] = weight_hashes(SRC / name)
    info.update(convert(name))
    info["mlx_weights_sha256"] = weight_hashes(BASE / name)
    info["licence"] = CFG["models"][model_name]["licence"]
    info["time"] = now()
    man["subjects"][name] = info
    jdump(man, MANIFEST)
    setup_env(offline=True)
    return name
