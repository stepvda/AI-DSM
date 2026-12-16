#!/usr/bin/env python3
"""Verify SB-A task sources in the sandbox (harness/sba.py; design 9.5; rule 4).

    ~/AIDSM-SWB1/env/bin/python scripts/sba_verify.py TASK_DIR [TASK_DIR ...]
    ~/AIDSM-SWB1/env/bin/python scripts/sba_verify.py --all

A task source is a folder <work_dir>/src/sba/<id>/ (work_dir of config/sbbench.yaml) with task.yaml, files/,
reference/ and hidden/. For each task: the structural checks (harness.sba.task_errors), then four sandbox runs in the
`poly` image: the snapshot (must pass every regression test and fail at least one new test), the reference change
twice (must pass every test, both times) and the target files emptied (must fail). The verdict goes to
<task>/verify.json with the SHA-256 of the task's content; scripts/sbbench_build.py takes only tasks whose verdict
is valid for their current content. Runs wait for the sandbox's runner lock (one runner at a time), up to 20 minutes.
Prints one line per task; stdout and stderr of each run (head and tail) go to <task>/verify_logs.jsonl.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import sandbox as SB                                    # noqa: E402
from harness import sba                                              # noqa: E402
from harness.common import now, sha256_text                          # noqa: E402
from harness.sbbench import WORKDIR                                 # noqa: E402

SRC = WORKDIR / "src" / "sba"


def content_sha(item):
    return sba.content_sha256(item)


def lock(wait_s=1200):
    t0 = time.time()
    while True:
        try:
            return SB.RunnerLock().__enter__()
        except RuntimeError:
            if time.time() - t0 > wait_s:
                raise
            time.sleep(5)


def verify(d, image_id):
    d = Path(d)
    item, errs = sba.load_task(d)
    out = {"time": now(), "task": d.name}
    if errs:
        out.update(valid=False, why=["structure: " + e for e in errs])
    else:
        outcomes, logs = {}, []
        for j in sba.verify_jobs(item):
            res, lg = SB.run_job(j, image_id)
            variant = j["key"].rsplit(":", 1)[1]
            parsed = sba.parse_result(lg.get("stdout"))
            outcomes[variant] = (res["status"], parsed)
            logs.append({"variant": variant, "status": res["status"], "reason": res["reason"], "result": parsed,
                         "k8": res["k8_reasons"], "stdout": lg.get("stdout", "")[-3000:],
                         "stderr": lg.get("stderr", "")[-3000:], "seconds": res["seconds"]})
            if res["k8_suspect"]:
                out.update(valid=False, why=[f"K8 suspect in {variant}: {res['k8_reasons']}"])
                break
        else:
            out.update(sba.verdict(item, outcomes))
        out["runs"] = {lg["variant"]: {"status": lg["status"], "result": lg["result"]} for lg in logs}
        out.update(content_sha256=content_sha(item), image_id=image_id, sandbox_runner=SB.protocol_version())
        (d / "verify_logs.jsonl").write_text("".join(json.dumps(x) + "\n" for x in logs), encoding="utf-8")
    (d / "verify.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tasks", nargs="*")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    dirs = sorted(p for p in SRC.iterdir() if (p / "task.yaml").exists()) if a.all else [Path(t) for t in a.tasks]
    if not dirs:
        ap.error("no task folders")
    for d in dirs:
        if not str(d.resolve()).startswith(str(SRC.resolve())):
            raise SystemExit(f"{d}: task sources live under {SRC}")
    image_id = SB.require_ready(which="poly")
    held = lock()
    bad = 0
    try:
        for d in dirs:
            r = verify(d, image_id)
            bad += not r["valid"]
            print(f"{d.name:<14} {'VALID' if r['valid'] else 'INVALID'}  " + "; ".join(r.get("why") or [])[:600],
                  flush=True)
    finally:
        held.__exit__(None, None, None)
    print(f"{len(dirs) - bad} of {len(dirs)} valid")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
