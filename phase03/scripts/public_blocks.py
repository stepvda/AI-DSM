#!/usr/bin/env python3
"""AIDSM-SWB1 stage E1: public open-source blocks (design 5.3, 6.6, 15.5).

    ~/AIDSM-SWB1/env/bin/python scripts/public_blocks.py check      # licences from the GitHub API and LICENSE files
    ~/AIDSM-SWB1/env/bin/python scripts/public_blocks.py download   # pinned commits into the work root
    ~/AIDSM-SWB1/env/bin/python scripts/public_blocks.py all        # both, then results/E1_public_blocks.json

Reads config/public_blocks.yaml. Network use is limited to the public repositories named there (design 15.1, rule 2):
unauthenticated GitHub API calls (60 per hour) and shallow git fetches of one pinned commit. Nothing is uploaded.
Downloaded code is data: it is never built, installed or run. Git runs with hooks off, symlinks checked out as plain
files and the file protocol refused. Only aggregate numbers (no code) are written to results/.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((KIT / "config" / "public_blocks.yaml").read_text(encoding="utf-8"))
ROOT = Path(os.path.expanduser(CFG["download_root"]))
UA = CFG.get("user_agent", "aidsm-research-client")
RESULT = KIT / "results" / "E1_public_blocks.json"
LICENCE_FILES = ["LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "LICENCE"]
# Words that must appear in the LICENSE file for the SPDX identifier recorded in the config.
LICENCE_WORDS = {"MIT": "permission is hereby granted", "AGPL-3.0": "affero general public license",
                 "GPL-3.0": "gnu general public license", "LGPL-3.0": "lesser general public license",
                 "MPL-2.0": "mozilla public license", "Apache-2.0": "apache license"}
GIT = ["git", "-c", "core.hooksPath=/dev/null", "-c", "core.symlinks=false", "-c", "protocol.file.allow=never",
       "-c", "advice.detachedHead=false", "-c", "core.fsmonitor=false"]
ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def get(url, accept=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def api(path):
    return json.loads(get(f"https://api.github.com/{path}", "application/vnd.github+json"))


def remaining_calls():
    return api("rate_limit")["resources"]["core"]["remaining"]


def licence_file(repo, commit):
    """The LICENSE file at the pinned commit: name, SHA-256 and the first non-empty line."""
    for name in LICENCE_FILES:
        try:
            raw = get(f"https://raw.githubusercontent.com/{repo}/{commit}/{name}")
        except urllib.error.HTTPError:
            continue
        text = raw.decode("utf-8", "replace")
        first = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
        return {"file": name, "sha256": hashlib.sha256(raw).hexdigest(), "first_line": first[:120], "text": text}
    return None


def check():
    """Record each repository's licence (API and LICENSE file), default branch, size and language."""
    entries = {**{k: {**v, "selected": True} for k, v in CFG["blocks"].items()},
               **{k: {**v, "selected": False} for k, v in CFG.get("not_used", {}).items()}}
    if remaining_calls() < len(entries) + 1:
        sys.exit("GitHub API: not enough unauthenticated calls left this hour; run again later")
    out = {}
    for name, e in entries.items():
        d = api(f"repos/{e['repo']}")
        row = {"repo": d["full_name"], "url": d["html_url"], "licence_api": (d.get("license") or {}).get("spdx_id"),
               "default_branch": d["default_branch"], "size_mb_with_history": round(d["size"] / 1024),
               "language": d.get("language"), "archived": d.get("archived"), "selected": e["selected"],
               "licence": e["licence"], "role": e.get("role", "not used")}
        if e["selected"]:
            lf = licence_file(e["repo"], e["commit"])
            want = LICENCE_WORDS.get(e["licence"])
            row["licence_file"] = {k: v for k, v in (lf or {}).items() if k != "text"}
            row["licence_confirmed"] = bool(lf and want and want in lf["text"].lower())
            if e["licence"] == "MIT" and lf and "enterprise" in lf["text"].lower():
                row["licence_confirmed_note"] = "MIT with an enterprise/ folder under another licence (excluded)"
        out[name] = row
        print(f"{name:18} {str(row['licence_api']):12} {row['licence']:10} {row['role']:9} "
              f"{row['size_mb_with_history']:6} MB  confirmed={row.get('licence_confirmed', '-')}")
    return out


def run(args, cwd):
    return subprocess.run(GIT + args, cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout.strip()


def tree_stats(path):
    files, size, ext = 0, 0, Counter()
    for p in path.rglob("*"):
        if ".git" in p.parts or not p.is_file() or p.is_symlink():
            continue
        files += 1
        size += p.stat().st_size
        ext[p.suffix.lower() or p.name] += 1
    git_size = sum(p.stat().st_size for p in (path / ".git").rglob("*") if p.is_file())
    return {"files": files, "mb": round(size / 2**20, 1), "git_mb": round(git_size / 2**20, 1),
            "top_extensions": dict(ext.most_common(8))}


def download():
    """Shallow fetch of the pinned commit (only the sparse paths where given) into the work root."""
    ROOT.mkdir(parents=True, exist_ok=True)
    os.chmod(ROOT, 0o700)
    os.chmod(ROOT.parent, 0o700)
    out = {}
    for name, b in CFG["blocks"].items():
        if b["role"] not in ("training", "heldout"):
            continue
        dest = ROOT / name
        if (dest / ".git").exists() and run(["rev-parse", "HEAD"], dest) == b["commit"]:
            print(f"{name}: already at {b['commit'][:12]}")
        else:
            if dest.exists() and any(dest.iterdir()):
                sys.exit(f"{dest} exists with other content; not touching it (nothing is deleted before G5)")
            dest.mkdir(parents=True, exist_ok=True)
            run(["init", "-q"], dest)
            run(["remote", "add", "origin", f"https://github.com/{b['repo']}.git"], dest)
            run(["config", "remote.origin.promisor", "true"], dest)
            run(["config", "remote.origin.partialclonefilter", "blob:none"], dest)
            if b.get("sparse"):
                run(["sparse-checkout", "set", "--no-cone", *b["sparse"]], dest)
            print(f"{name}: fetching {b['repo']}@{b['commit'][:12]} ...", flush=True)
            run(["fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", b["commit"]], dest)
            run(["checkout", "-q", "--detach", "FETCH_HEAD"], dest)
        head = run(["rev-parse", "HEAD"], dest)
        assert head == b["commit"], (name, head)
        lic = next((dest / f for f in LICENCE_FILES if (dest / f).is_file()), None)
        out[name] = {"repo": b["repo"], "commit": head, "licence": b["licence"], "role": b["role"],
                     "block": b["block"], "compare_with": b.get("compare_with"), "sparse": b.get("sparse"),
                     "licence_file_sha256": hashlib.sha256(lic.read_bytes()).hexdigest() if lic else None,
                     **tree_stats(dest)}
        print(f"{name}: {out[name]['files']} files, {out[name]['mb']} MB (+{out[name]['git_mb']} MB .git)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["check", "download", "all"])
    a = ap.parse_args()
    res = json.loads(RESULT.read_text()) if RESULT.exists() else {}
    res.update({"stage": "E1", "step": "public blocks (design 5.3)", "time": now(), "download_root": str(ROOT)})
    if a.what in ("check", "all"):
        res["checked"] = check()
    if a.what in ("download", "all"):
        res["downloaded"] = download()
        d = res["downloaded"]
        res["totals"] = {"blocks": len(d), "files": sum(x["files"] for x in d.values()),
                         "mb": round(sum(x["mb"] for x in d.values()), 1),
                         "git_mb": round(sum(x["git_mb"] for x in d.values()), 1),
                         "training": sorted(k for k, x in d.items() if x["role"] == "training"),
                         "heldout": sorted(k for k, x in d.items() if x["role"] == "heldout")}
    RESULT.parent.mkdir(exist_ok=True)
    RESULT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote", RESULT)


if __name__ == "__main__":
    main()
