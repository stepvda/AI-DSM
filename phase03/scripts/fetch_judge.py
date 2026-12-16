#!/usr/bin/env python3
"""Fetch a judge that is not one of SYC2's (runbook Q90: J3, Microsoft Phi-4; design 9.8) and verify every file.

    ~/AIDSM-SWB1/env/bin/python scripts/fetch_judge.py J3 [--check]     # --check: sizes and free space only

The pinned revision of config/syc2_instruments.yaml judges.<key> (id, revision) is downloaded to the public model
folder on the USB disk (public files only; the only network this script uses, for a model the design names), every
weight file is checked against the SHA-256 the Hub publishes, and the snapshot is copied file by file into
models/judges/<key>.incomplete-<time> in the work root, each copy hashed again. Only when every weight file matches
the Hub and every copy matches its source is the folder renamed to models/judges/<key>; a failed copy is set aside
under its .incomplete name and never deleted (rule 8). The record goes to models/judges/JUDGES.json beside J1 and J2's.
"""
import argparse
import os
import shutil
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import CFG, MODELS, PUBLIC, assert_in_work_root, jdump, jload, now, sha256_file  # noqa: E402

os.environ["HF_HOME"] = str(PUBLIC / "hf")
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"

import yaml  # noqa: E402

sys.path.insert(0, str(KIT / "scripts"))
from copy_judges import copy_hashed, files_of  # noqa: E402

DEST = MODELS / "judges"
OUT = DEST / "JUDGES.json"
PATTERNS = ["*.json", "*.safetensors", "*.jinja", "*.txt", "*.model", "*.tiktoken", "LICENSE*", "README.md"]
SYC2_PAIR = {"J1", "J2"}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def spec_of(key):
    J = yaml.safe_load((KIT / "config" / "syc2_instruments.yaml").read_text(encoding="utf-8"))["judges"]
    if key in SYC2_PAIR:
        sys.exit(f"{key} is one of SYC2's pair: scripts/copy_judges.py copies it from SYC2")
    if key not in J or not isinstance(J[key], dict) or "revision" not in J[key]:
        sys.exit(f"config/syc2_instruments.yaml judges has no pinned {key}")
    return J[key]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("key")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    spec = spec_of(a.key)
    from huggingface_hub import HfApi, snapshot_download
    info = HfApi().model_info(spec["id"], revision=spec["revision"], files_metadata=True)
    if info.sha != spec["revision"]:
        sys.exit(f"{spec['id']}: the Hub resolves {spec['revision']} to {info.sha}")
    expected = {s.rfilename: s.lfs.sha256 for s in info.siblings if s.lfs is not None}
    size = sum((s.size or 0) for s in info.siblings)
    free = shutil.disk_usage(MODELS).free
    floor = CFG["guard"]["min_free_disk_gb"] * 1e9
    log(f"{a.key}: {spec['id']}@{spec['revision'][:10]}, {size / 1e9:.2f} GB, {len(expected)} weight files; "
        f"free {free / 1e9:.0f} GB, guard floor {floor / 1e9:.0f} GB")
    out = jload(OUT, {"judges": {}})
    if (DEST / a.key).exists():
        rec = out["judges"].get(a.key) or {}
        if rec.get("verified") and rec.get("revision") == spec["revision"]:
            log(f"{a.key}: already fetched and verified at {DEST / a.key}")
            return
        sys.exit(f"{DEST / a.key} exists without a verified record of this revision; set it aside by hand first")
    if free - 2 * size < floor:
        sys.exit("not enough free disk space above the guard's floor; nothing fetched")
    if a.check:
        return
    t0 = time.time()
    src = Path(snapshot_download(spec["id"], revision=spec["revision"], allow_patterns=PATTERNS))
    log(f"{a.key}: downloaded to {src} in {time.time() - t0:.0f} s")
    tmp = assert_in_work_root(DEST / f"{a.key}.incomplete-{time.strftime('%Y%m%d-%H%M%S')}")
    rows, bad = {}, []
    for p in files_of(src):
        rel = str(p.relative_to(src))
        s_hash = copy_hashed(p.resolve(), tmp / rel)
        c_hash = sha256_file(tmp / rel)
        hub = expected.get(rel)
        ok = s_hash == c_hash and (hub is None or hub == s_hash) and (not rel.endswith(".safetensors") or hub)
        rows[rel] = {"bytes": (tmp / rel).stat().st_size, "source_sha256": s_hash, "copy_sha256": c_hash,
                     "hub_sha256": hub, "ok": bool(ok)}
        if not ok:
            bad.append(rel)
        log(f"{a.key}/{rel}: {'ok' if ok else 'MISMATCH'}")
    missing = sorted(set(expected) - set(rows))
    rec = {"key": a.key, "source": spec["id"], "revision": spec["revision"], "base": spec.get("base"),
           "licence": spec["licence"], "family": spec["family"], "source_path": str(src), "files": rows,
           "missing_weight_files": missing, "fetched_s": round(time.time() - t0, 1), "time": now(),
           "verified": not bad and not missing, "why": "runbook Q90: SB-Bench's second judge and SB-E's matcher"}
    if rec["verified"]:
        tmp.rename(DEST / a.key)
        rec["path"] = str(DEST / a.key)
    else:
        rec["path"] = str(tmp)
        rec["set_aside"] = "verification failed; kept under its .incomplete name (never deleted)"
    out["judges"][a.key] = rec
    jdump(out, OUT)
    log(f"{a.key}: {'verified' if rec['verified'] else 'FAILED'} ({len(rows)} files, {len(missing)} missing)")
    if not rec["verified"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
