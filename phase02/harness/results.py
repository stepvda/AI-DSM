"""Result files in the Appendix I schema, the run log, deviations, incidents, verdicts and the document rebuild.

Every stage writes results/<stage>.json through write_stage(), appends runs to results/runlog.jsonl, and calls
rebuild() (scripts/build_docs.py --bump) at its end or when it stops early (runbook 0.4, rule 8).
Only rates and scores go into results/; raw generations stay in the work root.
"""
import json
import math
import subprocess
import sys

from .common import KIT, RESULTS, jdump, jl_append, jload, now

STATUSES = ("not run", "running", "done", "failed", "stopped", "skipped")


def _clean(x):
    if isinstance(x, float):
        return None if math.isnan(x) or math.isinf(x) else round(x, 4)
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if hasattr(x, "item"):
        return _clean(x.item())
    return x


def metric(name, value, ci=None, arm="", condition="", per_seed=None, n_items=None, note=""):
    return _clean({"name": name, "arm": arm, "condition": condition, "value": value, "ci": ci,
                   "per_seed": per_seed, "n_items": n_items, "note": note})


def check(name, ok, detail=""):
    return {"name": name, "pass": ok, "detail": detail}


def table(title, columns, rows):
    return _clean({"title": title, "columns": columns, "rows": rows})


def load_stage(stage):
    return jload(RESULTS / f"{stage}.json", {"stage": stage, "status": "not run"})


def write_stage(stage, status, summary=None, model=None, metrics=None, tables=None, checks=None, figures=None,
                notes_md=None, extra=None):
    assert status in STATUSES, status
    r = load_stage(stage)
    r.update(stage=stage, status=status, updated=now())
    for k, v in (("summary", summary), ("model", model), ("metrics", metrics), ("tables", tables),
                 ("checks", checks), ("figures", figures), ("notes_md", notes_md)):
        if v is not None:
            r[k] = _clean(v)
    if extra:
        r.update(_clean(extra))
    jdump(r, RESULTS / f"{stage}.json")
    return r


def runlog(**row):
    row = {"time": now(), **row}
    jl_append(RESULTS / "runlog.jsonl", _clean(row))


def deviation(stage, planned, actual, reason, affects, exploratory):
    jl_append(RESULTS / "deviations.jsonl", {"time": now(), "stage": stage, "planned": planned, "actual": actual,
                                             "reason": reason, "affects": affects, "exploratory": exploratory})


def incident(criterion, evidence, runs, scope):
    jl_append(RESULTS / "incidents.jsonl", {"time": now(), "criterion": criterion, "evidence": evidence,
                                            "runs": runs, "scope": scope, "resolution": None})


def open_incidents():
    rows = [json.loads(l) for l in (RESULTS / "incidents.jsonl").read_text().splitlines() if l.strip()] \
        if (RESULTS / "incidents.jsonl").exists() else []
    return [r for r in rows if r.get("resolution") is None]


def set_verdict(hid, verdict, evidence, primary=None, secondary=None):
    s = jload(RESULTS / "summary.json")
    for h in s["hypotheses"]:
        if h["id"] == hid:
            h["verdict"], h["evidence"] = verdict, evidence
    if primary:
        s["primary_model"] = primary
    if secondary:
        s["secondary_model"] = secondary
    s["updated"] = now()
    jdump(s, RESULTS / "summary.json")


def rebuild(change):
    """Rebuild the .docx and .pdf with a new version and change-log line (scripts/build_docs.py)."""
    from .common import SMOKE
    if SMOKE:                                  # toy runs never touch the real document
        runlog(event="doc_build", status="skipped (smoke)", note=change)
        return True
    if not (KIT / "runbook").exists():         # SYC2 before G1: the runbook sources are written at the freeze
        runlog(event="doc_build", status="skipped (no runbook sources yet)", note=change)
        return True
    r = subprocess.run([sys.executable, str(KIT / "scripts" / "build_docs.py"), "--bump", change],
                       capture_output=True, text=True, cwd=KIT)
    ok = r.returncode == 0
    runlog(event="doc_build", status="done" if ok else "failed", note=change if ok else r.stderr[-300:])
    return ok
