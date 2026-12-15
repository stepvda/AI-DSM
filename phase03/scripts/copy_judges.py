#!/usr/bin/env python3
"""Copy the frozen AIDSM-SYC2 judge pair into the AIDSM-SWB1 work root and verify every file (design 9.2 and 9.8).

    ~/AIDSM-SWB1/env/bin/python scripts/copy_judges.py [--check]     # --check: sizes and free space only, no copy

SYC2 judged with J1 = mlx-community/gemma-3-12b-it-4bit and J2 = mlx-community/Mistral-Small-3.2-24B-Instruct-2506-4bit
(phase02/config/experiment.yaml, `judges.pair: [J1, J2_mistral-small-3.2]`, chosen at its S1 gold-set check). Both live
in SYC1's public model folder, which SYC2 used through its link ~/AIDSM-SYC2/models (on the USB disk since SYC1's
Amendment A19). That folder's MODELS.json holds the SHA-256 of every weight file: J1 under `judges`, Mistral Small
under `retired_judges` (SYC1 retired it after its second K3; SYC2 brought it back at S1). Here the pair is named J1 and
J2; SYC2's Mistral Nemo "J2" is not used.

Each judge is copied file by file into models/judges/<key>.incomplete-<time> in the work root. The source is hashed
while it is read, the copy is hashed again from the SSD, and both must equal the SYC2 manifest for every weight file
(*.safetensors); every other file (config, tokenizer, chat template) must hash the same in source and copy. Only then
is the folder renamed to models/judges/<key>. A copy that fails is set aside under its .incomplete name and never
deleted (CLAUDE.md rule 8). HF download metadata (.cache/) and .DS_Store are not copied. The record is
models/judges/JUDGES.json in the work root; scripts/syc2_provenance.py copies its hashes into config/syc2_provenance.json.
"""
import argparse
import hashlib
import shutil
import sys
import time
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import CFG, MODELS, assert_in_work_root, jdump, jload, now, sha256_file  # noqa: E402

SYC2_MODELS = Path("/Users/nstephane/AIDSM-SYC2/models")          # a link to SYC1's public models (USB disk)
SYC2_MANIFEST = SYC2_MODELS / "MODELS.json"
DEST = MODELS / "judges"
OUT = DEST / "JUDGES.json"
# SWB1 key -> (SYC2 folder and manifest key, manifest section, SYC2 config key)
PAIR = {"J1": ("J1", "judges", "J1"),
        "J2": ("J2_mistral-small-3.2", "retired_judges", "J2_mistral-small-3.2")}
SKIP = {".DS_Store"}


def files_of(src):
    return sorted(p for p in src.rglob("*") if p.is_file() and p.name not in SKIP and ".cache" not in p.relative_to(src).parts)


def copy_hashed(src, dst, chunk=1 << 24):
    """Copy one file and return the SHA-256 of the bytes read from the source."""
    h = hashlib.sha256()
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(src, "rb") as f, open(dst, "wb") as g:
        while b := f.read(chunk):
            h.update(b)
            g.write(b)
    shutil.copystat(src, dst)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report sizes and free space, copy nothing")
    a = ap.parse_args()
    man = jload(SYC2_MANIFEST)
    if man is None:
        sys.exit(f"SYC2 manifest not found: {SYC2_MANIFEST} (is the USB disk mounted?)")
    need = 0
    for key, (folder, section, _) in PAIR.items():
        src = SYC2_MODELS / "judges" / folder
        size = sum(p.stat().st_size for p in files_of(src))
        need += 0 if (DEST / key).exists() else size
        print(f"{key}: {src.resolve()} {size / 1e9:.2f} GB, {len(files_of(src))} files", flush=True)
    free = shutil.disk_usage(MODELS).free
    floor = CFG["guard"]["min_free_disk_gb"] * 1e9
    print(f"to copy {need / 1e9:.2f} GB; free {free / 1e9:.1f} GB; guard floor {floor / 1e9:.0f} GB", flush=True)
    if free - need < floor:
        sys.exit("not enough free disk space above the guard's floor; nothing copied")
    if a.check:
        return
    out = jload(OUT, {"source_manifest": str(SYC2_MANIFEST), "judges": {}})
    for key, (folder, section, cfg_key) in PAIR.items():
        if (DEST / key).exists() and key in out["judges"] and out["judges"][key].get("verified"):
            print(f"{key}: already copied and verified", flush=True)
            continue
        if (DEST / key).exists():
            sys.exit(f"{DEST / key} exists without a verified record; set it aside by hand first")
        src = SYC2_MODELS / "judges" / folder
        info = man[section][folder]
        tmp = assert_in_work_root(DEST / f"{key}.incomplete-{time.strftime('%Y%m%d-%H%M%S')}")
        t0 = time.time()
        rows, bad = {}, []
        for p in files_of(src):
            rel = str(p.relative_to(src))
            s_hash = copy_hashed(p, tmp / rel)
            c_hash = sha256_file(tmp / rel)
            ref = info["weights_sha256"].get(rel) if rel.endswith(".safetensors") else s_hash
            ok = s_hash == c_hash == ref
            rows[rel] = {"bytes": p.stat().st_size, "source_sha256": s_hash, "copy_sha256": c_hash,
                         "manifest_sha256": info["weights_sha256"].get(rel), "ok": ok}
            if not ok:
                bad.append(rel)
            print(f"{key}/{rel}: {'ok' if ok else 'MISMATCH'}", flush=True)
        missing = sorted(set(info["weights_sha256"]) - set(rows))
        rec = {"key": key, "syc2_key": cfg_key, "source": info["source"], "source_path": str(src.resolve()),
               "licence": info["licence"], "files": rows, "missing_weight_files": missing,
               "copied_s": round(time.time() - t0, 1), "time": now(), "verified": not bad and not missing}
        if rec["verified"]:
            tmp.rename(DEST / key)
            rec["path"] = str(DEST / key)
        else:
            rec["path"] = str(tmp)
            rec["set_aside"] = "verification failed; kept under its .incomplete name (never deleted)"
        out["judges"][key] = rec
        jdump(out, OUT)
        print(f"{key}: {'verified' if rec['verified'] else 'FAILED'} in {rec['copied_s']} s", flush=True)
    if not all(r["verified"] for r in out["judges"].values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
