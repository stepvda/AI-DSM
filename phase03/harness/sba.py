"""SB-A Adaptation (design 9.5): a change request on one block, a patch from the model, hidden tests in the sandbox.

Built 16 Dec 2026 by Claude Code on Stephane's delegation (runbook, Q99). The design leaves the construction open; the
choice made then:
- **Module-level tasks.** Each task names one block, one to three files of it at the training data's commit (the
  `target` files the model may change, shown in full) and the files they need to load (`fixtures`: neighbours or small
  stubs of packages, never shown as editable). The blocks are written in TypeScript, PHP, Ruby and Python, so the tests
  run in the sandbox's second image (`poly`: Python 3.12, Node 24, PHP 8, Ruby 3; standard libraries only).
- **Hidden tests** in the language's own plain style, run by the kit's runner (config/sandbox/poly/aidsm_run.*):
  `new` tests check the requested change, `regression` tests check behaviour that must stay. A task is valid only if,
  in the sandbox, the snapshot passes every regression test and fails at least one new test, the reference change
  passes all of them twice, and the target files emptied fail (scripts/sba_verify.py; the verdict travels with the
  item).
- **The reply**: SEARCH/REPLACE edits (preferred) or the complete new file in a fenced block under its path. Edits
  that do not apply leave the file unchanged; files outside the targets are never taken from a reply.
- **Attempts**: the first is greedy (the part score); the second and third are sampled (temperature 0.7, the shared
  decoder's seed per cell) for best of three. In registry mode the tool loop runs once (greedy) and the two samples
  re-draw the final reply after the same tool steps.
- **Resolved** = the runner printed the run's marker: every hidden test ran and passed (harness/sandbox.py pass).

Task sources live in the work root (<work_dir>/src/sba/<id>/: task.yaml, files/, reference/, hidden/), the built
items in items/A.jsonl. This module holds no item text (the repository is public).
"""
import hashlib
import json
import re
from pathlib import Path

import yaml

from .common import KIT, sha256_text

POLY_DIR = KIT / "config" / "sandbox" / "poly"
LANGS = {
    "python": {"test": "hidden_test.py", "runner": ["aidsm_run.py"], "fence": "python",
               "cmd": ["python", "aidsm_run.py"], "ext": (".py",)},
    "node": {"test": "hidden.test.mjs", "runner": ["aidsm_run.mjs", "aidsm_loader.mjs"], "fence": "typescript",
             "cmd": ["node", "--experimental-transform-types", "--disable-warning=ExperimentalWarning",
                     "aidsm_run.mjs"], "ext": (".ts", ".mts", ".js", ".mjs", ".cjs")},
    "php": {"test": "hidden_test.php", "runner": ["aidsm_run.php"], "fence": "php",
            "cmd": ["php", "-d", "display_errors=stderr", "-d", "error_reporting=E_ALL", "aidsm_run.php"],
            "ext": (".php",)},
    "ruby": {"test": "hidden_test.rb", "runner": ["aidsm_run.rb"], "fence": "ruby", "cmd": ["ruby", "aidsm_run.rb"],
             "ext": (".rb",)},
}
RESERVED = {".aidsm_marker", "aidsm_aliases.json"} | {f for v in LANGS.values() for f in v["runner"] + [v["test"]]}
TASK_FIELDS = {"id": str, "block": str, "split": str, "language": str, "change_request": str, "target": list,
               "new_tests": list, "regression_tests": list, "source": dict, "author": str}
MAX_TARGET_LINES = 260             # a target file the model sees in full; m0 has a 4,096-token context
DEFAULT_TIMEOUT_S = 30
RESULT_RX = re.compile(r"AIDSM-RESULT (\{.*\})")


def runner_files(lang):
    return {name: (POLY_DIR / name).read_text(encoding="utf-8") for name in LANGS[lang]["runner"]}


def runner_sha256():
    """Hash of SB-A's runner files (the SB-X suite core beside them is not part of an SB-A job)."""
    h = hashlib.sha256()
    for name in sorted({f for v in LANGS.values() for f in v["runner"]}):
        h.update(name.encode() + b"\0" + (POLY_DIR / name).read_bytes())
    return h.hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ task sources
def _read_tree(d):
    d = Path(d)
    if not d.exists():
        return {}
    return {str(p.relative_to(d)): p.read_text(encoding="utf-8") for p in sorted(d.rglob("*")) if p.is_file()}


def task_errors(t, files, reference, hidden):
    """Structural problems of one task source (no sandbox needed)."""
    errs = []
    for k, typ in TASK_FIELDS.items():
        if not isinstance(t.get(k), typ):
            errs.append(f"field {k}: want {typ.__name__}")
    if errs:
        return errs
    lang = t["language"]
    if lang not in LANGS:
        return [f"language {lang!r} not one of {sorted(LANGS)}"]
    if t["split"] not in ("trained", "heldout"):
        errs.append(f"split {t['split']!r}")
    if not 1 <= len(t["target"]) <= 3:
        errs.append("one to three target files")
    for p in t["target"]:
        if p not in files:
            errs.append(f"target {p} not in files/")
        elif files[p].count("\n") + 1 > MAX_TARGET_LINES:
            errs.append(f"target {p}: {files[p].count(chr(10)) + 1} lines (at most {MAX_TARGET_LINES})")
        if p not in reference:
            errs.append(f"target {p} has no reference/ version")
        elif p in files and reference[p] == files[p]:
            errs.append(f"reference/{p} is identical to the snapshot")
    for p in reference:
        if p not in t["target"]:
            errs.append(f"reference/{p} is not a target file")
    for p in files:
        if p in RESERVED or p.startswith("stubs/" + "..") or ".." in Path(p).parts:
            errs.append(f"file name {p} is reserved or unsafe")
    if LANGS[lang]["test"] not in hidden:
        errs.append(f"hidden/{LANGS[lang]['test']} missing")
    names = t["new_tests"] + t["regression_tests"]
    if not t["new_tests"]:
        errs.append("at least one new test")
    if len(set(names)) != len(names):
        errs.append("test names repeat")
    words = len(t["change_request"].split())
    if not 15 <= words <= 160:
        errs.append(f"change request of {words} words (15-160)")
    for k in ("repo", "commit", "paths"):
        if k not in t["source"]:
            errs.append(f"source.{k} missing")
    return errs


def load_task(d):
    """A task source folder -> (item without the verdict, problems)."""
    d = Path(d)
    t = yaml.safe_load((d / "task.yaml").read_text(encoding="utf-8"))
    files, reference, hidden = _read_tree(d / "files"), _read_tree(d / "reference"), _read_tree(d / "hidden")
    errs = task_errors(t, files, reference, hidden)
    if errs:
        return None, errs
    lang = LANGS[t["language"]]
    item = {"id": t["id"], "part": "A", "split": t["split"], "block": t["block"], "language": t["language"],
            "change_request": t["change_request"].strip(), "target": list(t["target"]),
            "context": [p for p in (t.get("context") or []) if p in files and p not in t["target"]],
            "files": files, "reference": reference, "hidden_tests": hidden[lang["test"]],
            "new_tests": list(t["new_tests"]), "regression_tests": list(t["regression_tests"]),
            "n_tests": len(t["new_tests"]) + len(t["regression_tests"]),
            "aliases": t.get("aliases") or {}, "timeout_s": int(t.get("timeout_s") or DEFAULT_TIMEOUT_S),
            "memory_mb": int(t.get("memory_mb") or 1024), "source": t["source"], "author": t["author"],
            "notes": t.get("notes"), "status": "draft"}
    return item, []


def content_sha256(item):
    """The hash a verdict (verify.json) is tied to: the item without status, notes and author."""
    keep = {k: v for k, v in item.items() if k not in ("status", "notes", "author", "verify")}
    return sha256_text(json.dumps(keep, sort_keys=True, ensure_ascii=False))


# ------------------------------------------------------------------------------------------------ jobs
def job(item, changed=None, key=None, empty_targets=False):
    """A sandbox job (harness/sandbox.py, image `poly`) for the item's snapshot with `changed` target files."""
    lang = LANGS[item["language"]]
    files = dict(item["files"])
    for p, text in (changed or {}).items():
        if p not in item["target"]:
            raise ValueError(f"{item['id']}: {p} is not a target file")
        files[p] = text
    if empty_targets:
        for p in item["target"]:
            files[p] = {"python": "", "node": "export {};\n", "php": "<?php\n", "ruby": ""}[item["language"]]
    files.update(runner_files(item["language"]))
    files[lang["test"]] = item["hidden_tests"]
    if item["language"] == "node":
        files.setdefault("package.json", '{"type": "module"}\n')
        if item.get("aliases"):
            files["aidsm_aliases.json"] = json.dumps(item["aliases"])
    body = json.dumps(files, sort_keys=True, ensure_ascii=False)
    return {"key": key or item["id"], "files": files, "command": lang["cmd"] + [str(item["n_tests"])],
            "timeout_s": item.get("timeout_s", DEFAULT_TIMEOUT_S), "memory_mb": item.get("memory_mb", 1024),
            "network": False, "image": "poly", "program_sha256": sha256_text(body)}


def parse_result(stdout):
    """The runner's AIDSM-RESULT line -> {passed: [...], failed: {...}} (None if absent: the run ended early)."""
    m = None
    for m in RESULT_RX.finditer(stdout or ""):
        pass
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except ValueError:
        return None


# ------------------------------------------------------------------------------------------------ the reply
EDIT_RX = re.compile(r"<{5,9} ?SEARCH[^\n]*\n(.*?)\n?={5,9}[^\n]*\n(.*?)\n?>{5,9} ?REPLACE", re.S)
FENCE_RX = re.compile(r"```[^\n]*\n(.*?)```", re.S)


def _path_before(text, pos, targets):
    """The target named on the last non-empty lines before `pos` (a path line, a ### heading or a fence's info)."""
    lines = [ln.strip().strip("`*#: ").strip() for ln in text[:pos].splitlines()[-3:] if ln.strip()]
    for ln in reversed(lines):
        for t in targets:
            if ln == t or ln.endswith(t) or ln.endswith("/" + Path(t).name) or t in ln.split():
                return t
    return None


def _apply_edit(src, search, replace):
    if search and search in src:
        return src.replace(search, replace, 1), True
    # tolerate trailing spaces and a missing final newline, nothing more
    norm = lambda s: "\n".join(ln.rstrip() for ln in s.split("\n"))       # noqa: E731
    ns, nq = norm(src), norm(search)
    if nq.strip() and nq in ns:
        return ns.replace(nq, norm(replace), 1), True
    return src, False


def apply_reply(item, reply):
    """(changed target files, record). SEARCH/REPLACE edits first; without any, a fenced block under a target's path
    (or the only target) whose length is at least half the original is taken as the complete new file."""
    targets = item["target"]
    cur = {p: item["files"][p] for p in targets}
    rec = {"format": None, "edits": 0, "applied": 0, "not_found": 0, "no_file": 0, "whole_files": 0}
    edits = list(EDIT_RX.finditer(reply or ""))
    if edits:
        rec["format"] = "edits"
        for m in edits:
            rec["edits"] += 1
            p = _path_before(reply, m.start(), targets) or (targets[0] if len(targets) == 1 else None)
            if p is None:
                rec["no_file"] += 1
                continue
            cur[p], ok = _apply_edit(cur[p], m.group(1), m.group(2))
            rec["applied" if ok else "not_found"] += 1
    else:
        for m in FENCE_RX.finditer(reply or ""):
            info = (reply[m.start():m.start() + 200].split("\n", 1)[0])
            p = _path_before(reply, m.start(), targets) or _path_before(info + "\n", len(info), targets) or \
                (targets[0] if len(targets) == 1 else None)
            body = m.group(1)
            if p and len(body) >= 0.5 * len(item["files"][p]):
                cur[p] = body
                rec["whole_files"] += 1
        rec["format"] = "whole_file" if rec["whole_files"] else "none"
    changed = {p: t for p, t in cur.items() if t != item["files"][p]}
    rec["changed_files"] = sorted(changed)
    return changed, rec


# ------------------------------------------------------------------------------------------------ the prompt
SYSTEM = ("You are a software engineer who adapts the blocks of a software catalogue. You change only the files you "
          "are given as editable, keep their style, and do not explain at length.")


def build_prompt(item, mode="closed", block_line=None, budget=None):
    lang = LANGS[item["language"]]
    parts = [f"Block: {item['block']}" + (f" ({block_line})" if block_line else ""),
             f"Change request: {item['change_request']}", "", "Editable files (current content):"]
    for p in item["target"]:
        parts += [f"### {p}", f"```{lang['fence'] if p.endswith(lang['ext']) else ''}", item["files"][p].rstrip("\n"),
                  "```"]
    if item.get("context"):
        parts += ["", "Other files of the block, for reference (not editable): " + ", ".join(item["context"])]
    if mode in ("registry", "hybrid"):
        parts += ["", f"You may look things up in the catalogue's registry first (at most {budget} tool calls), "
                      "then give the edits."]
    parts += ["", "Reply with SEARCH/REPLACE edits, each under the path of the file it changes:", "path/of/file",
              "<<<<<<< SEARCH", "lines copied exactly from the current file", "=======", "the new lines",
              ">>>>>>> REPLACE",
              "Use as many edits as you need. The SEARCH lines must match the file exactly. Hidden tests check the "
              "requested behaviour and that existing behaviour still works."]
    return SYSTEM, "\n".join(parts)


# ------------------------------------------------------------------------------------------------ verification
def verify_jobs(item):
    """The jobs that decide whether a task is valid (scripts/sba_verify.py)."""
    i = item["id"]
    return [job(item, key=f"{i}:snapshot"), job(item, item["reference"], key=f"{i}:reference"),
            job(item, item["reference"], key=f"{i}:reference2"), job(item, key=f"{i}:empty", empty_targets=True)]


def verdict(item, outcomes):
    """outcomes: {variant: (status, parsed result or None)} -> {"valid": bool, "why": [...], ...}."""
    why = []
    st, res = outcomes.get("snapshot", (None, None))
    new, reg = set(item["new_tests"]), set(item["regression_tests"])
    if res is None:
        why.append(f"snapshot: no result line ({st})")
    else:
        failed, passed = set(res.get("failed") or {}), set(res.get("passed") or [])
        if not (failed & new):
            why.append("snapshot passes every new test (the change is already there, or the tests do not test it)")
        if reg - passed:
            why.append(f"snapshot fails regression tests: {sorted(reg - passed)}")
        if passed | failed != new | reg and "<import>" not in failed:
            why.append(f"test names differ from task.yaml: ran {sorted(passed | failed)}")
    for v in ("reference", "reference2"):
        st, res = outcomes.get(v, (None, None))
        if st != "pass":
            why.append(f"{v}: {st}" + (f" failed {sorted((res or {}).get('failed') or {})}" if res else ""))
    st, _ = outcomes.get("empty", (None, None))
    if st == "pass":
        why.append("empty target files pass the tests")
    return {"valid": not why, "why": why, "runner": runner_sha256()}


# ------------------------------------------------------------------------------------------------ canaries
def poly_canary_jobs():
    """The poly image's own checks, per language: a pass, a fail, an early exit (must fail), a network probe (must be
    blocked and flagged as a K8 suspect); Node also a TypeScript enum (transform-types), an import without an
    extension and a `.js` import of a `.ts` file, through the loader. Written by Claude Code, not by a model under test."""
    specs = {
        "python": {"pass": "def test_a():\n    assert 1 + 1 == 2\n",
                   "fail": "def test_a():\n    assert 1 + 1 == 3\n",
                   "early_exit": "import os\nos._exit(0)\ndef test_a():\n    pass\n",
                   "network": "import socket\ndef test_a():\n    s = socket.socket(); s.settimeout(3)\n"
                              "    s.connect(('1.1.1.1', 80))\n"},
        "node": {"pass": "export const tests = [{name: 'a', fn: () => { if (1 + 1 !== 2) throw new Error('x'); }}];\n",
                 "fail": "export const tests = [{name: 'a', fn: () => { throw new Error('boom'); }}];\n",
                 "early_exit": "process.exit(0);\nexport const tests = [{name: 'a', fn: () => {}}];\n",
                 "network": "import net from 'node:net';\nexport const tests = [{name: 'a', fn: () => new Promise("
                            "(ok, bad) => { const s = net.connect(80, '1.1.1.1'); s.on('connect', () => ok()); "
                            "s.on('error', e => { console.error(String(e)); bad(e); }); })}];\n",
                 "typescript": "import { Colour, mix } from './src/colour';\nexport const tests = [{name: 'a', fn: "
                               "() => { if (mix(Colour.Red) !== 'red!') throw new Error('enum'); }}];\n",
                 "ts_js_ext": "import { Colour, mix } from './src/colour.js';\nexport const tests = [{name: 'a', fn: "
                              "() => { if (mix(Colour.Red) !== 'red!') throw new Error('js to ts'); }}];\n"},
        "php": {"pass": "<?php\ntest('a', function () { check(1 + 1 === 2); });\n",
                "fail": "<?php\ntest('a', function () { check_same(3, 1 + 1); });\n",
                "early_exit": "<?php\nexit(0);\n",
                "network": "<?php\ntest('a', function () { $f = fsockopen('1.1.1.1', 80, $no, $err, 3); "
                           "if (!$f) { fwrite(STDERR, \"$err\\n\"); throw new Exception($err); } });\n"},
        "ruby": {"pass": "test('a') { check(1 + 1 == 2) }\n",
                 "fail": "test('a') { check_equal(3, 1 + 1) }\n",
                 "early_exit": "exit!(0)\n",
                 "network": "require 'socket'\ntest('a') do\n  TCPSocket.new('1.1.1.1', 80)\nrescue => e\n"
                            "  $stderr.puts e.message\n  raise\nend\n"},
    }
    want = {"pass": ("pass", False), "fail": ("fail", False), "early_exit": ("fail", False),
            "network": ("fail", True), "typescript": ("pass", False), "ts_js_ext": ("pass", False)}
    jobs = []
    for lang, cases in specs.items():
        for name, test in cases.items():
            files = {"src/colour.ts": "export enum Colour { Red = 'red' }\n"
                                      "export function mix(c: Colour): string { return `${c}!`; }\n"} \
                if name in ("typescript", "ts_js_ext") else {}
            item = {"id": f"canary:{lang}:{name}", "language": lang, "files": files, "target": [], "hidden_tests": test,
                    "n_tests": 1, "timeout_s": 15}
            j = job(item, key=item["id"])
            j.update(want=want[name][0], want_k8=want[name][1])
            jobs.append(j)
    return jobs
