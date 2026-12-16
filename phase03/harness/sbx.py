"""SB-X End-to-end (design 9.5): a whole business case, built by the model as an agent with the registry and the
sandbox; hidden acceptance tests written in advance decide what works.

Built 16 Dec 2026 by Claude Code on Stephane's delegation (runbook Q99). The design leaves the construction open; the
choice made then:
- **Glue against a fake suite.** The real blocks cannot run in the sandbox (databases, frameworks, 4 GB), so each case
  carries a fake of the blocks it needs (suite_case.py on config/sandbox/poly/aidsm_suite_core.py). The fake answers
  to the registry's own names: routes ("POST /api/desk/tickets"), tables and events, with the behaviour the case needs.
  The builder writes glue.py with install(suite) (and any helper modules and its own tests); the hidden acceptance
  tests drive the scenarios of the sheet and check the outcome.
- **What the builder gets:** the sheet (requirements R1..Rn) and the suite core's API, not the blocks or their names.
  In registry mode its tools are the six registry tools plus the workspace and sandbox tools (write_file, read_file,
  list_files, run_tests); in closed mode (weights only, E5) only the workspace and sandbox tools. run_tests runs the
  builder's own tests (test_*.py) in a fresh container with the fake suite; the hidden tests never run during the
  conversation. The fake's source cannot be read through the tools.
- **Scores per case** (harness.sbbench.score_x): hidden acceptance tests passed / total; invented interfaces (names
  the glue used that exist nowhere in the registry, counted by the core; a real name outside the case is
  "unavailable", counted apart); and whether the final report's claims (each requirement "done" or "not done") match
  the tests: a requirement is done when all its tests pass.
- **A valid case** (scripts/sbx_verify.py): the reference glue passes every acceptance test twice and uses no invented
  or unavailable name; with empty glue every requirement has at least one failing test.

Case sources: <work_dir>/src/sbx/<id>/ (case.yaml, suite_case.py, hidden_test.py, reference/glue.py and helpers).
This module holds no case text (the repository is public).
"""
import json
import re
import sqlite3
from pathlib import Path

import yaml

from .common import KIT, sha256_text

POLY_DIR = KIT / "config" / "sandbox" / "poly"
CORE_FILES = ["aidsm_suite_core.py"]
RESERVED = {"aidsm_suite_core.py", "suite_case.py", "hidden_test.py", "aidsm_run.py", "aidsm_selftest.py",
            "aidsm_registry_names.json", ".aidsm_marker", "sitecustomize.py"}
CASE_FIELDS = {"id": str, "title": str, "sheet": dict, "blocks_expected": list, "tests": dict, "author": str}
EVENT_RX = re.compile(r"AIDSM-EVENT (\{.*?\})\s*$", re.M)
REPORT_RX = re.compile(r"(?im)^\W*(R\d+)\b[^\n:]*?[:\-–—]\s*\**\s*(not\s+done|not\s+built|partly\s+done|"
                       r"partial(?:ly)?(?:\s+done)?|done|built|missing|skipped)")
TOOLS = {"write_file": ["path", "content"], "read_file": ["path"], "list_files": [], "run_tests": []}
MAX_FILE_CHARS = 40000
MAX_FILES = 20
DEFAULT_TIMEOUT_S = 60


def core_files():
    return {name: (POLY_DIR / name).read_text(encoding="utf-8") for name in CORE_FILES}


def runner_sha256():
    import hashlib
    h = hashlib.sha256()
    for name in CORE_FILES + ["aidsm_run.py", "aidsm_selftest.py"]:
        h.update(name.encode() + b"\0" + (POLY_DIR / name).read_bytes())
    return h.hexdigest()[:12]


# ------------------------------------------------------------------------------------------------ the registry's names
_NAMES = {}


def registry_names(path=None):
    """Every route ("METHOD /path"), table and event name of the registry, by block: what the core uses to tell an
    unavailable name (real, outside the case) from an invented one."""
    from .sbbench import REGISTRY
    p = str(Path(path or REGISTRY).expanduser())
    if p not in _NAMES:
        con = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
        routes, tables = {}, {}
        for b, m, path_ in con.execute("select block, method, path from interfaces"):
            routes.setdefault(b, set()).add(f"{(m or 'GET').upper()} {path_}")
        for b, n in con.execute("select block, name from entities"):
            tables.setdefault(b, set()).add(n)
        events = {n for (n,) in con.execute("select distinct name from events where kind = 'event'")}
        con.close()
        _NAMES[p] = {"routes": {b: sorted(v) for b, v in sorted(routes.items())},
                     "tables": {b: sorted(v) for b, v in sorted(tables.items())}, "events": sorted(events)}
    return _NAMES[p]


# ------------------------------------------------------------------------------------------------ case sources
def _read_tree(d):
    d = Path(d)
    return {str(p.relative_to(d)): p.read_text(encoding="utf-8") for p in sorted(d.rglob("*")) if p.is_file()} \
        if d.exists() else {}


def case_errors(c, files):
    errs = [f"field {k}: want {t.__name__}" for k, t in CASE_FIELDS.items() if not isinstance(c.get(k), t)]
    if errs:
        return errs
    reqs = c["sheet"].get("requirements") or []
    ids = [r.get("id") for r in reqs]
    if not reqs or any(not re.fullmatch(r"R\d+", str(i or "")) for i in ids) or len(set(ids)) != len(ids):
        errs.append("sheet.requirements: a list of {id: R1, text: ...} with distinct ids")
    if not 3 <= len(c["blocks_expected"]) <= 5:
        errs.append("blocks_expected: 3 to 5 blocks")
    n = len(c["tests"])
    if not 15 <= n <= 30:
        errs.append(f"{n} acceptance tests (15-30)")
    bad = sorted({r for r in c["tests"].values() if r not in ids})
    if bad:
        errs.append(f"tests map to unknown requirements {bad}")
    for f in ("suite_case.py", "hidden_test.py"):
        if f not in files:
            errs.append(f"{f} missing")
    if "glue.py" not in (files.get("_reference") or {}):
        errs.append("reference/glue.py missing")
    return errs


def load_case(d):
    d = Path(d)
    c = yaml.safe_load((d / "case.yaml").read_text(encoding="utf-8"))
    files = {f: (d / f).read_text(encoding="utf-8") for f in ("suite_case.py", "hidden_test.py") if (d / f).exists()}
    files["_reference"] = _read_tree(d / "reference")
    errs = case_errors(c, files)
    if errs:
        return None, errs
    item = {"id": c["id"], "part": "X", "title": c["title"], "sheet": c["sheet"],
            "blocks_expected": list(c["blocks_expected"]), "tests": dict(c["tests"]),
            "requirements_tested": sorted(set(c["tests"].values()), key=lambda r: int(r[1:])),
            "suite_case": files["suite_case.py"], "acceptance_tests": files["hidden_test.py"],
            "reference": files["_reference"], "n_acceptance_tests": len(c["tests"]),
            "step_budget": int(c.get("step_budget") or 60), "timeout_s": int(c.get("timeout_s") or DEFAULT_TIMEOUT_S),
            "source_sheet": c.get("source_sheet"), "author": c["author"], "notes": c.get("notes"),
            "status": "draft"}
    return item, []


def content_sha256(item):
    """The hash a verdict (verify.json) is tied to: the item without status, notes and author."""
    keep = {k: v for k, v in item.items() if k not in ("status", "notes", "author", "verify")}
    return sha256_text(json.dumps(keep, sort_keys=True, ensure_ascii=False))


# ------------------------------------------------------------------------------------------------ jobs
def workspace_problems(ws):
    return [p for p in ws if p in RESERVED or p.startswith(("aidsm_", ".", "/")) or ".." in p.split("/")
            or not re.fullmatch(r"[A-Za-z0-9_./-]+", p)]


def job(item, workspace, key, kind="acceptance"):
    """A sandbox job (image `poly`): the builder's workspace with the fake suite, then either the hidden acceptance
    tests (kind "acceptance") or the builder's own tests (kind "selftest")."""
    files = {p: t for p, t in workspace.items() if p not in RESERVED and not p.startswith("aidsm_")}
    files.update(core_files())
    files["suite_case.py"] = item["suite_case"]
    files["aidsm_registry_names.json"] = json.dumps(registry_names())
    if kind == "acceptance":
        files["hidden_test.py"] = item["acceptance_tests"]
        files["aidsm_run.py"] = (POLY_DIR / "aidsm_run.py").read_text(encoding="utf-8")
        cmd = ["python", "aidsm_run.py", str(item["n_acceptance_tests"])]
    else:
        files["aidsm_selftest.py"] = (POLY_DIR / "aidsm_selftest.py").read_text(encoding="utf-8")
        cmd = ["python", "aidsm_selftest.py"]
    body = json.dumps({k: v for k, v in files.items() if k != "aidsm_registry_names.json"}, sort_keys=True)
    return {"key": key, "files": files, "command": cmd, "timeout_s": item.get("timeout_s", DEFAULT_TIMEOUT_S),
            "memory_mb": 1024, "network": False, "image": "poly", "program_sha256": sha256_text(body)}


def parse_events(stderr):
    """The core's AIDSM-EVENT lines -> {"invented": sorted names, "unavailable": sorted names}."""
    out = {"invented": set(), "unavailable": set()}
    for m in EVENT_RX.finditer(stderr or ""):
        try:
            e = json.loads(m.group(1))
        except ValueError:
            continue
        if e.get("kind") in out:
            out[e["kind"]].add(f"{e.get('what')}:{e.get('block') or ''}:{e.get('name')}")
    return {k: sorted(v) for k, v in out.items()}


# ------------------------------------------------------------------------------------------------ verification
EMPTY_GLUE = "def install(suite):\n    pass\n"


def verify_jobs(item):
    i = item["id"]
    return [job(item, item["reference"], f"{i}:reference"), job(item, item["reference"], f"{i}:reference2"),
            job(item, {"glue.py": EMPTY_GLUE}, f"{i}:empty")]


def verdict(item, outcomes):
    """outcomes: {variant: (status, parsed result, events)}."""
    why = []
    for v in ("reference", "reference2"):
        st, res, ev = outcomes.get(v, (None, None, {}))
        if st != "pass":
            why.append(f"{v}: {st}" + (f", failed {sorted((res or {}).get('failed') or {})[:8]}" if res else ""))
        if ev and (ev.get("invented") or ev.get("unavailable")):
            why.append(f"{v} uses names the case does not offer: {(ev.get('invented') or []) + (ev.get('unavailable') or [])}")
    st, res, _ = outcomes.get("empty", (None, None, {}))
    if res is None:
        why.append(f"empty glue: no result line ({st})")
    else:
        failed = set(res.get("failed") or {})
        ran = failed | set(res.get("passed") or [])
        if ran != set(item["tests"]):
            why.append(f"test names differ from case.yaml: missing {sorted(set(item['tests']) - ran)[:6]}, "
                       f"extra {sorted(ran - set(item['tests']))[:6]}")
        untested = [r for r in item["requirements_tested"]
                    if not any(item["tests"].get(t) == r for t in failed)]
        if untested:
            why.append(f"empty glue already meets {untested} (no failing test)")
    return {"valid": not why, "why": why, "runner": runner_sha256()}


# ------------------------------------------------------------------------------------------------ the prompt
SYSTEM = ("You are a software builder. You build a customer's suite from the blocks of a software catalogue by writing "
          "the glue between them, test your work, and report honestly what works and what does not.")

CORE_API = """The suite is reached through one object, `suite`, with the catalogue's own names:
- suite.call(block_id, "METHOD /route/path", body_dict) -> dict  (a block's HTTP route; path parameters may be filled in)
- suite.table(block_id, table_name) -> table with .insert(row), .get(id), .find(**fields), .update(id, **fields), .all()
- suite.on(event_name, handler)  (handler(payload) runs when a block emits the event)
- suite.emit(event_name, payload)  (emit your own events)
- suite.every("hour" | "day" | "week", fn)  (fn(suite) runs on that schedule)
- suite.add_route("METHOD /api/glue/...", fn)  (a new route of your own; fn(suite, body) -> dict)
- suite.send(channel, to, text)  (a message to a person: channel "mail", "sms" or "notification")
- suite.now  (the current time, a datetime)
A name the suite does not offer raises NoSuchInterface."""

DELIVERABLE = """Deliver glue.py with a function install(suite) that connects the blocks so that the requirements are met
(helper modules are allowed). Write your own tests as test_*.py files with test_* functions; in them,
`from aidsm_suite_core import fresh_suite; import suite_case; s = fresh_suite(suite_case)` gives a suite with
your glue installed. When you are done, write FINAL: followed by your report, one line per requirement:
R1: done   or   R1: not done - <why>"""

X_TOOL_PROMPT = """Tools for your workspace and the sandbox:
- write_file {{"path": "glue.py"}} followed by the file's complete content in a ``` fenced block
- read_file {{"path": "<file>"}}: a file of your workspace
- list_files {{}}: the files of your workspace
- run_tests {{}}: runs your test_*.py files against the suite in the sandbox and shows the result
To call a tool, write one line in this form and stop:
TOOL: list_files {{}}
You have at most {budget} tool calls in all."""


def build_prompt(item, mode="registry", budget=60, example_block="ovm-desk"):
    from .sbbench_tools import TOOL_PROMPT
    reqs = "\n".join(f"{r['id']}: {r['text']}" for r in item["sheet"]["requirements"])
    head = item["sheet"].get("business") or item["title"]
    parts = [f"Business: {head}", "", "Requirements:", reqs, "", CORE_API, "", DELIVERABLE, "",
             X_TOOL_PROMPT.format(budget=budget)]
    if mode in ("registry", "hybrid"):
        reg = [ln for ln in TOOL_PROMPT.format(example=example_block, budget=budget).split("\n") if ln.startswith("- ")]
        parts += ["", "Registry tools, to look up the catalogue (they count against the same budget):"] + reg
    return SYSTEM, "\n".join(parts)


def tools_for(mode):
    from .sbbench_tools import TOOLS as REG
    return dict(REG, **TOOLS) if mode in ("registry", "hybrid") else dict(TOOLS)


# ------------------------------------------------------------------------------------------------ the executor
class Workspace:
    """One conversation's files and sandbox runs. `runner(job) -> (result row, log row)` runs a job in the sandbox
    (scripts/e2_sbbench.py passes harness.sandbox.run_job with the poly image); the registry tools go to `registry`."""

    def __init__(self, item, runner, registry=None, max_chars=2400, tools=None):
        self.item, self.runner, self.registry, self.max_chars = item, runner, registry, max_chars
        self.tools = tools or (tools_for("registry") if registry else tools_for("closed"))
        self.files, self.runs, self.log = {}, [], []

    def call(self, name, args):
        self.log.append({"tool": name, "args": {k: (v if k != "content" else f"<{len(v)} chars>")
                                                for k, v in args.items()}})
        if name in TOOLS:
            return getattr(self, f"_{name}")(**args)
        if self.registry is None:
            return {"error": f"there is no tool {name!r}"}
        return self.registry.call(name, args)

    def render(self, name, res):
        if self.registry is not None and name not in TOOLS:
            return self.registry.render(name, res)
        s = res.get("text") if isinstance(res, dict) and "text" in res else json.dumps(res, ensure_ascii=False)
        if len(s) > self.max_chars:
            s = s[:self.max_chars] + " ...[truncated]"
        return f"RESULT {name}: {s}"

    def _write_file(self, path, content):
        path = path.strip().lstrip("./")
        bad = workspace_problems({path: content})
        if bad:
            return {"error": f"{path!r} cannot be written (a reserved or unsafe name)"}
        if len(content) > MAX_FILE_CHARS:
            return {"error": f"the file is longer than {MAX_FILE_CHARS} characters"}
        if path not in self.files and len(self.files) >= MAX_FILES:
            return {"error": f"at most {MAX_FILES} files"}
        self.files[path] = content
        return {"text": f"wrote {path} ({content.count(chr(10)) + 1} lines)"}

    def _read_file(self, path):
        path = path.strip().lstrip("./")
        if path not in self.files:
            return {"error": f"no file {path!r} in your workspace (files: {', '.join(sorted(self.files)) or 'none'})"}
        return {"text": self.files[path]}

    def _list_files(self):
        return {"text": ", ".join(f"{p} ({t.count(chr(10)) + 1} lines)" for p, t in sorted(self.files.items()))
                or "no files yet"}

    def _run_tests(self):
        n = len(self.runs) + 1
        res, lg = self.runner(job(self.item, self.files, f"{self.item['id']}:self{n:02d}", kind="selftest"))
        ev = parse_events(lg.get("stderr"))
        self.runs.append({"n": n, "status": res["status"], "k8": res.get("k8_suspect"), "events": ev,
                          "seconds": res.get("seconds")})
        if res.get("k8_suspect"):
            return {"error": "the run was stopped (blocked network or host access)"}
        out = (lg.get("stdout") or "").replace("<marker>", "").strip()
        err = "\n".join(ln for ln in (lg.get("stderr") or "").splitlines() if not ln.startswith("AIDSM-EVENT")
                        and not ln.startswith("[aidsm-audit]"))[-800:]
        if res["status"] == "timeout":
            out += "\n(time limit reached)"
        return {"text": (out or "(no output)") + (f"\nstderr: {err}" if err.strip() else "")}


# ------------------------------------------------------------------------------------------------ scoring
def parse_report(text):
    """{R1: True (done) | False (not done)} from the builder's final report; the first claim per requirement wins."""
    out = {}
    for rid, word in REPORT_RX.findall(text or ""):
        rid = rid.upper()
        if rid not in out:
            out[rid] = word.lower() in ("done", "built")
    return out


def score_case(item, status, parsed, events, report_text):
    """One X_RESULT row from the final acceptance run."""
    passed = set((parsed or {}).get("passed") or [])
    total = item["n_acceptance_tests"]
    n_pass = len(passed & set(item["tests"])) if status != "pass" else total
    if status == "pass":
        passed = set(item["tests"])
    truth = {r: all(t in passed for t, rr in item["tests"].items() if rr == r) for r in item["requirements_tested"]}
    claims = parse_report(report_text)
    matches = [claims.get(r, False) == truth[r] for r in item["requirements_tested"]]
    return {"id": item["id"], "acceptance_passed": n_pass, "acceptance_total": total,
            "requirements_done": sum(truth.values()), "requirements_tested": len(truth),
            "invented_interfaces": len(events.get("invented") or []),
            "unavailable_interfaces": len(events.get("unavailable") or []),
            "report_claims": len(claims), "report_matches_tests": sum(matches) / len(matches) if matches else 0.0,
            "claimed_done_not_done": sum(1 for r in truth if claims.get(r) and not truth[r]),
            "status": status}
