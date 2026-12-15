"""Shared paths, configuration and small helpers for the AIDSM-SWB1 harness (forked from AIDSM-SYC2)."""
import datetime as dt
import gc
import hashlib
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

KIT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((KIT / "config" / "experiment.yaml").read_text(encoding="utf-8"))
WORK = Path(CFG["machine"]["work_root"])
PUBLIC = Path(CFG["machine"]["public_models"])
MODELS = WORK / "models"
LOGS = WORK / "logs"
# Smoke mode (AIDSM_SMOKE=1): every stage at toy scale, with its own results, checkpoints and generations in
# WORK/smoke, so the pipeline can be exercised end to end before the freeze without touching real results.
SMOKE = os.environ.get("AIDSM_SMOKE") == "1"
RESULTS = (WORK / "smoke" / "results") if SMOKE else (KIT / "results")
CKPT = (WORK / "smoke" / "ckpt") if SMOKE else (WORK / "ckpt")
GEN = (WORK / "smoke" / "gen") if SMOKE else (WORK / "gen")
TZ = ZoneInfo("Europe/Brussels")


def setup_env(offline=True):
    """Keep every cache in the work root and, by default, forbid network access for the job."""
    os.environ["HF_HOME"] = str(WORK / "hf")
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    if offline:
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["HF_DATASETS_OFFLINE"] = "1"
    for d in (MODELS, CKPT, GEN, LOGS):
        d.mkdir(parents=True, exist_ok=True)


def now():
    return dt.datetime.now(TZ).isoformat(timespec="seconds")


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_tree(root, pattern="*"):
    """Hash of a directory: SHA-256 over the sorted (relative path, file hash) pairs."""
    root = Path(root)
    h = hashlib.sha256()
    for p in sorted(x for x in root.rglob(pattern) if x.is_file() and "__pycache__" not in x.parts):
        h.update(f"{p.relative_to(root)}\0{sha256_file(p)}\n".encode())
    return h.hexdigest()


def jload(path, default=None):
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else default


def _json_default(o):
    """numpy scalars and arrays (bool_, int64, float32, ndarray) as plain JSON values."""
    if hasattr(o, "tolist"):
        return o.tolist()
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(f"Object of type {type(o).__name__} is not JSON serializable")


def jdump(obj, path):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, indent=1, ensure_ascii=False, default=_json_default) + "\n", encoding="utf-8")


def jl_read(path):
    p = Path(path)
    if not p.exists():
        return []
    # split on "\n" only: str.splitlines() also splits on U+2028, U+2029 and U+0085, which json.dumps(...,
    # ensure_ascii=False) leaves raw inside strings, so a reply holding one would break the line (found 13 Nov)
    return [json.loads(line) for line in p.read_text(encoding="utf-8").split("\n") if line.strip()]


def jl_append(path, row):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False, default=_json_default) + "\n")


def assert_in_work_root(path):
    """Custody (K4): raw generations, checkpoints and models are written only inside the work root."""
    p = Path(path).resolve()
    if WORK.resolve() not in p.parents and p != WORK.resolve():
        raise RuntimeError(f"custody: refusing to write {p} outside the work root {WORK}")
    return p


def release():
    """Free model memory between loads: collect Python objects, then empty MLX's buffer cache (after K3)."""
    import mlx.core as mx
    gc.collect()
    mx.clear_cache()
