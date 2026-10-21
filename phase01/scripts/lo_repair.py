#!/usr/bin/env python3
"""Keep LibreOffice's code seal valid on macOS. Run after every install or upgrade of the cask.

    python3 scripts/lo_repair.py            # repair, then verify the seal
    python3 scripts/lo_repair.py --check    # verify only, change nothing

LibreOffice 26.8.1 ships byte code (.pyc) whose recorded source mtimes do not match its .py files, and no
byte code at all for its own modules under Contents/Resources. Any Python run inside soffice that may write
byte code (a desktop session; the document build switches it off) then rewrites or adds .pyc files in the
bundle, which breaks the seal. The repair changes no file contents:
1. each .py gets the mtime its shipped .pyc records, so Python accepts the shipped byte code;
2. every folder under Contents/Resources that holds .py files gets an empty read-only __pycache__, so Python
   cannot add byte code there. codesign ignores empty folders.
A seal that is already broken cannot be repaired this way: reinstall the cask first
(brew reinstall --cask libreoffice), then run this script.
"""
import argparse
import os
import struct
import subprocess
import sys
from pathlib import Path

APP = Path("/Applications/LibreOffice.app")


def align_pyc(app, dry=False):
    """Give each .py the mtime its shipped .pyc records. Returns (stale, skipped)."""
    recorded = {}
    for pyc in app.rglob("__pycache__/*.pyc"):
        py = pyc.parent.parent / (pyc.name.split(".")[0] + ".py")
        if py.is_file() and not py.is_symlink():
            flags, mtime, size = struct.unpack("<III", pyc.read_bytes()[4:16])
            if flags == 0:                      # timestamp-based; hash-based .pyc never go stale this way
                recorded.setdefault(py, set()).add((mtime, size))
    stale, skipped = 0, []
    for py, recs in recorded.items():
        st = py.stat()
        (mtime, size), = recs if len(recs) == 1 else ((None, None),)
        if size != st.st_size & 0xFFFFFFFF:     # another source, or the .pyc variants disagree
            skipped.append(py)
        elif int(st.st_mtime) & 0xFFFFFFFF != mtime:
            stale += 1
            if not dry:
                os.utime(py, (st.st_atime, mtime))
    return stale, skipped


def lock_caches(app, dry=False):
    """Empty read-only __pycache__ in every Resources folder with .py files. Returns (missing, not_empty)."""
    res = app / "Contents" / "Resources"
    missing, not_empty = 0, []
    for d in sorted({p.parent for p in res.rglob("*.py") if "__pycache__" not in p.parts}):
        cache = d / "__pycache__"
        if cache.is_dir() and any(cache.iterdir()):
            not_empty.append(cache)             # left writable, so an upgrade can still delete it
            continue
        if cache.is_dir() and cache.stat().st_mode & 0o777 == 0o555:
            continue
        missing += 1
        if not dry:
            cache.mkdir(exist_ok=True)
            os.chmod(cache, 0o555)
    return missing, not_empty


def verify(app):
    seal = subprocess.run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(app)],
                          capture_output=True, text=True)
    gate = subprocess.run(["spctl", "-a", "-vv", str(app)], capture_output=True, text=True)
    lines = [ln for ln in (seal.stderr + gate.stderr).splitlines() if not ln.startswith("--")]
    return seal.returncode == 0 and gate.returncode == 0, lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="report only, change nothing")
    ap.add_argument("--app", type=Path, default=APP)
    a = ap.parse_args()
    if not a.app.is_dir():
        sys.exit(f"{a.app} not found")
    stale, skipped = align_pyc(a.app, a.check)
    missing, not_empty = lock_caches(a.app, a.check)
    verb = "need" if a.check else "fixed:"
    print(f".py files with stale .pyc: {stale} {'to align' if a.check else 'aligned'}; skipped {len(skipped)}")
    print(f"Resources __pycache__ folders {verb} {missing} {'to lock' if a.check else 'locked'}; "
          f"not empty: {len(not_empty)}")
    for p in skipped[:10] + not_empty[:10]:
        print("  check by hand:", p)
    ok, lines = verify(a.app)
    print("\n".join(lines))
    if not ok:
        print("Seal invalid: reinstall the cask (brew reinstall --cask libreoffice), then run this script again.")
    sys.exit(0 if ok and not (a.check and (stale or missing)) else 1)


if __name__ == "__main__":
    main()
