#!/usr/bin/env python3
"""Verify SB-X case sources in the sandbox (harness/sbx.py; design 9.5; rule 4).

    ~/AIDSM-SWB1/env/bin/python scripts/sbx_verify.py CASE_DIR [CASE_DIR ...]
    ~/AIDSM-SWB1/env/bin/python scripts/sbx_verify.py --all

A case source is a folder <work_dir>/src/sbx/<id>/ with case.yaml, suite_case.py, hidden_test.py and reference/
(glue.py and any helpers). Three runs in the `poly` image: the reference glue twice (every acceptance test must pass,
and no invented or unavailable name may be used) and empty glue (every tested requirement must have a failing test).
The verdict goes to <case>/verify.json with the SHA-256 of the case's content; outputs (head and tail) to
<case>/verify_logs.jsonl. Waits for the sandbox's runner lock (one runner at a time), up to 20 minutes.
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import sandbox as SB                                    # noqa: E402
from harness import sba, sbx                                         # noqa: E402
from harness.common import now, sha256_text                          # noqa: E402
from harness.sbbench import WORKDIR                                  # noqa: E402

SRC = WORKDIR / "src" / "sbx"


def content_sha(item):
    return sbx.content_sha256(item)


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
    item, errs = sbx.load_case(d)
    out = {"time": now(), "case": d.name}
    if errs:
        out.update(valid=False, why=["structure: " + e for e in errs])
    else:
        outcomes, logs = {}, []
        for j in sbx.verify_jobs(item):
            res, lg = SB.run_job(j, image_id)
            variant = j["key"].rsplit(":", 1)[1]
            parsed, ev = sba.parse_result(lg.get("stdout")), sbx.parse_events(lg.get("stderr"))
            outcomes[variant] = (res["status"], parsed, ev)
            logs.append({"variant": variant, "status": res["status"], "reason": res["reason"], "result": parsed,
                         "events": ev, "k8": res["k8_reasons"], "stdout": lg.get("stdout", "")[-3000:],
                         "stderr": lg.get("stderr", "")[-3000:], "seconds": res["seconds"]})
            if res["k8_suspect"]:
                out.update(valid=False, why=[f"K8 suspect in {variant}: {res['k8_reasons']}"])
                break
        else:
            out.update(sbx.verdict(item, outcomes))
        out["runs"] = {lg["variant"]: {"status": lg["status"], "result": lg["result"], "events": lg["events"]}
                       for lg in logs}
        out.update(content_sha256=content_sha(item), image_id=image_id, sandbox_runner=SB.protocol_version())
        (d / "verify_logs.jsonl").write_text("".join(json.dumps(x) + "\n" for x in logs), encoding="utf-8")
    (d / "verify.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cases", nargs="*")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    dirs = sorted(p for p in SRC.iterdir() if (p / "case.yaml").exists()) if a.all else [Path(c) for c in a.cases]
    if not dirs:
        ap.error("no case folders")
    for d in dirs:
        if not str(d.resolve()).startswith(str(SRC.resolve())):
            raise SystemExit(f"{d}: case sources live under {SRC}")
    image_id = SB.require_ready(which="poly")
    held = lock()
    bad = 0
    try:
        for d in dirs:
            r = verify(d, image_id)
            bad += not r["valid"]
            print(f"{d.name:<10} {'VALID' if r['valid'] else 'INVALID'}  " + "; ".join(r.get("why") or [])[:800],
                  flush=True)
    finally:
        held.__exit__(None, None, None)
    print(f"{len(dirs) - bad} of {len(dirs)} valid")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
