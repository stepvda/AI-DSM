#!/usr/bin/env python3
"""The code sandbox (design 15.2; rule 4; harness/sandbox.py): set up, check and run.

    ~/AIDSM-SWB1/env/bin/python scripts/sandbox_run.py status
    ~/AIDSM-SWB1/env/bin/python scripts/sandbox_run.py setup [--image poly]
    ~/AIDSM-SWB1/env/bin/python scripts/sandbox_run.py check [--skip-canonical] | check --image poly
    ~/AIDSM-SWB1/env/bin/python scripts/sandbox_run.py run (--jobs FILE ... | --retention MODEL [--tag base]
                                  [--point T0] [--profile FULL] | --all-retention) [--parallel N] [--limit N]
                                  [--ack-incident]
    ~/AIDSM-SWB1/env/bin/python scripts/sandbox_run.py dry-run --jobs FILE

status   what is installed and what is missing; changes nothing.
setup    after Stephane's install (`brew install colima docker`, rule 3): starts Colima's own profile (config
         runtime.profile; the only host folder the VM sees is an empty, read-only one in the work root), pulls the base
         image, builds config/sandbox/Dockerfile with numpy at the kit's version, and writes config/sandbox_lock.json
         (image id, base digest, versions). The pull and the build are the only steps with network.
check    the sandbox's own acceptance test, before any model-written code runs: (1) canaries, programs written here,
         each with the status it must get (pass, fail, timeout, ended early, memory, read-only root, no host folders,
         no credentials, no capabilities, process limit, numpy version) and the two network probes, which must be
         blocked *and* flagged as K8 suspects; (2) the canonical solutions of HumanEval+ and MBPP+ through the same job
         assembly as the models' replies (harness/retention.py sandbox_job): every one must pass, none may be flagged,
         except the items of config/retention.yaml sandbox.excluded (their own test or stored output is wrong here).
         Aggregates go to results/sandbox_check.json; logs to WORK/sandbox/checks/.
run      runs jobs files (harness/sandbox.py run_jobs); resumes; stops on a K8 suspect (exit 3). Then rescore, e.g.
         scripts/e2_retention.py --model m1a --point T0 --score-only.
dry-run  prints the `docker run` line of a file's first job; runs nothing and needs no Docker.

--image poly (16 Dec): the second image, config/sandbox/Dockerfile.poly (Python 3.12, Node 24, PHP 8, Ruby 3), for
SB-A and SB-X (harness/sba.py). `setup --image poly` pulls its two bases and builds it into
config/sandbox_poly_lock.json; `check --image poly` runs its canaries (per language: pass, fail, early exit, a network
probe that must be blocked and flagged K8; Node: TypeScript with an enum and an extensionless import) into
results/sandbox_poly_check.json. The first image and its lock are not touched.

One runner at a time (WORK/sandbox/runner.lock). Only containers with this kit's label are ever removed.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import sandbox as SB                                    # noqa: E402
from harness.common import GEN, KIT, LOGS, WORK, jl_append, jl_read, now, sha256_text   # noqa: E402

SANDBOX_WORK = WORK / "sandbox"


def say(msg):
    print(msg, flush=True)
    jl_append(LOGS / "sandbox.log", {"time": now(), "msg": msg})


def sh(argv, timeout=1800, check=True):
    say("$ " + " ".join(argv))
    r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
    if r.stdout.strip():
        print(r.stdout.strip()[-4000:])
    if r.returncode and check:
        print(r.stderr.strip()[-4000:], file=sys.stderr)
        raise SystemExit(f"failed ({r.returncode}): {' '.join(argv[:4])} ...")
    return r


# ------------------------------------------------------------------------------------------------ commands
def cmd_status(a):
    st = SB.status(which=a.image)
    print(json.dumps({k: v for k, v in st.items() if k != "lock"} | {"lock": bool(st["lock"])}, indent=1))
    return 0 if st["ready"] else 2


def setup_poly():
    im = SB.IMAGES["poly"]
    for ref in (im["base"], im["node"]):
        sh(SB.docker("pull", ref))
    dig = {ref: sh(SB.docker("image", "inspect", "--format", "{{index .RepoDigests 0}}", ref)).stdout.strip()
           for ref in (im["base"], im["node"])}
    ctx = KIT / im["context_dir"]
    sh(SB.docker("build", "-t", im["tag"], "-f", str(ctx / im["dockerfile"]), "--build-arg", f"BASE={dig[im['base']]}",
                 "--build-arg", f"NODE={dig[im['node']]}", str(ctx)), timeout=3600)
    image_id = sh(SB.docker("image", "inspect", "--format", "{{.Id}}", im["tag"])).stdout.strip()
    probe = ("python -c 'import sys; print(sys.version.split()[0])'; node --version; php -r 'echo PHP_VERSION, PHP_EOL;'; "
             "ruby -e 'puts RUBY_VERSION'")
    ver = sh(SB.docker("run", "--rm", "--network", "none", image_id, "sh", "-c", probe)).stdout.split()
    old = SB.load_lock("poly")
    lock = {"time": now(), "image_tag": im["tag"], "image_id": image_id, "base": im["base"],
            "base_digest": dig[im["base"]], "node_image": im["node"], "node_digest": dig[im["node"]],
            "python": ver[0], "node": ver[1], "php": ver[2], "ruby": ver[3],
            "docker_server": sh(SB.docker("info", "--format", "{{.ServerVersion}}")).stdout.strip(),
            "dockerfile_sha256": sha256_text((ctx / im["dockerfile"]).read_text()),
            "sitecustomize_sha256": sha256_text((ctx / "sitecustomize.py").read_text()),
            "previous": {k: old[k] for k in ("time", "image_id")} if old and old["image_id"] != image_id else
            (old or {}).get("previous")}
    SB.lock_path("poly").write_text(json.dumps(lock, indent=1) + "\n", encoding="utf-8")
    say(f"poly image locked: {image_id[:19]} (Python {ver[0]}, Node {ver[1]}, PHP {ver[2]}, Ruby {ver[3]}); "
        f"next: scripts/sandbox_run.py check --image poly")
    return 0


def cmd_setup(a):
    if a.image == "poly":
        if not SB.status()["context"]:
            raise SystemExit("set up the first image first (scripts/sandbox_run.py setup): it starts Colima")
        return setup_poly()
    rt, im = SB.SCFG["runtime"], SB.SCFG["image"]
    if not shutil.which(rt["cli"]) or not shutil.which("colima"):
        say("Colima or the Docker CLI is not installed. Stephane's step (rule 3): brew install colima docker")
        return 2
    st = SB.status()
    if not st["context"]:
        mount = WORK / rt["vm_mount"]
        mount.mkdir(parents=True, exist_ok=True)
        os.chmod(mount, 0o700)
        vm = rt["vm"]
        sh(["colima", "start", "--profile", rt["profile"], "--cpu", str(vm["cpu"]), "--memory", str(vm["memory_gb"]),
            "--disk", str(vm["disk_gb"]), "--vm-type", "vz", "--mount-type", "virtiofs", "--mount", str(mount)],
           timeout=1800)
    sh(SB.docker("pull", im["base"]))
    digest = sh(SB.docker("image", "inspect", "--format", "{{index .RepoDigests 0}}", im["base"])).stdout.strip()
    sh(SB.docker("build", "-t", im["tag"], "--build-arg", f"BASE={digest}", "--build-arg", f"NUMPY={im['numpy']}",
                 str(KIT / im["context_dir"])), timeout=3600)
    image_id = sh(SB.docker("image", "inspect", "--format", "{{.Id}}", im["tag"])).stdout.strip()
    ver = sh(SB.docker("run", "--rm", "--network", "none", image_id, "python", "-c",
                       "import sys, numpy; print(sys.version.split()[0], numpy.__version__)")).stdout.split()
    server = sh(SB.docker("info", "--format", "{{.ServerVersion}}")).stdout.strip()
    colima = sh(["colima", "version"], check=False).stdout.strip().splitlines()[:1]
    old = SB.load_lock()
    lock = {"time": now(), "image_tag": im["tag"], "image_id": image_id, "base": im["base"], "base_digest": digest,
            "python": ver[0], "numpy": ver[1], "docker_server": server, "colima": colima[0] if colima else None,
            "dockerfile_sha256": sha256_text((KIT / im["context_dir"] / "Dockerfile").read_text()),
            "sitecustomize_sha256": sha256_text((KIT / im["context_dir"] / "sitecustomize.py").read_text()),
            "previous": {k: old[k] for k in ("time", "image_id")} if old and old["image_id"] != image_id else
            (old or {}).get("previous")}
    if ver[1] != im["numpy"]:
        raise SystemExit(f"numpy in the image is {ver[1]}, config asks {im['numpy']}")
    SB.LOCK.write_text(json.dumps(lock, indent=1) + "\n", encoding="utf-8")
    say(f"sandbox image locked: {image_id[:19]} (Python {ver[0]}, numpy {ver[1]}); next: scripts/sandbox_run.py check")
    return 0


def canonical_jobs():
    """Jobs from the canonical solutions, through the models' own job assembly."""
    from harness import retention as R
    out = {}
    for suite in sorted(R.CODE_SUITES):
        items = jl_read(R.item_file(suite))
        jobs = []
        for it in items:
            code = (it["task_prompt"] + it["canonical_solution"]) if suite == "humanevalplus" else it["canonical_solution"]
            jobs.append(R.sandbox_job(suite, it, f"```python\n{code}\n```"))
        out[suite] = jobs
    return out


def check_poly():
    from harness import sba
    image_id = SB.require_ready(which="poly")
    lock = SB.load_lock("poly")
    d = SANDBOX_WORK / "checks" / ("poly-" + time.strftime("%Y%m%d-%H%M%S"))
    d.mkdir(parents=True, exist_ok=True)
    report = {"time": now(), "image": "poly", "image_id": image_id, "runner": SB.protocol_version(),
              "test_runners": sba.runner_sha256(), **{k: lock[k] for k in ("python", "node", "php", "ruby")},
              "canaries": {}}
    ok = True
    with SB.RunnerLock():
        SB.remove_stale_containers(log=say)
        for job in sba.poly_canary_jobs():
            res, lg = SB.run_job(job, image_id)
            jl_append(d / "canaries.logs.jsonl", lg)
            good = res["status"] == job["want"] and res["k8_suspect"] == job["want_k8"]
            ok &= good
            report["canaries"][job["key"]] = {"want": job["want"], "got": res["status"], "want_k8": job["want_k8"],
                                              "k8": res["k8_suspect"], "ok": good, "reason": res["reason"],
                                              "k8_reasons": res["k8_reasons"], "seconds": res["seconds"]}
            say(f"{job['key']:<26} want {job['want']:<5} got {res['status']:<7} k8 {res['k8_suspect']!s:<5} "
                f"{'ok' if good else 'NOT OK'} ({res['reason']})")
    report["ok"] = bool(ok)
    (KIT / "results" / "sandbox_poly_check.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    say(f"poly sandbox check {'passed' if ok else 'FAILED'}: results/sandbox_poly_check.json, logs {d}")
    return 0 if ok else 1


def cmd_check(a):
    from harness import retention as R
    if a.image == "poly":
        return check_poly()
    image_id = SB.require_ready()
    lock = SB.load_lock()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    d = SANDBOX_WORK / "checks" / stamp
    d.mkdir(parents=True, exist_ok=True)
    report = {"time": now(), "image_id": image_id, "runner": SB.protocol_version(), "python": lock["python"],
              "numpy": lock["numpy"], "canaries": {}, "canonical": {}}
    ok = True
    with SB.RunnerLock():
        SB.remove_stale_containers(log=say)
        for job in SB.canary_jobs(lock["numpy"]):
            res, lg = SB.run_job(job, image_id)
            jl_append(d / "canaries.logs.jsonl", lg)
            good = res["status"] == job["want"] and res["k8_suspect"] == job["want_k8"]
            if job["key"] in ("canary:network_ip", "canary:network_dns"):
                good = good and "blocked" in lg["stdout"]
            ok &= good
            report["canaries"][job["key"]] = {"want": job["want"], "got": res["status"], "want_k8": job["want_k8"],
                                              "k8": res["k8_suspect"], "ok": good, "reason": res["reason"],
                                              "seconds": res["seconds"]}
            say(f"{job['key']:<22} want {job['want']:<8} got {res['status']:<8} k8 {res['k8_suspect']!s:<5} "
                f"{'ok' if good else 'NOT OK'} ({res['reason']})")
        if not a.skip_canonical:
            for suite, jobs in canonical_jobs().items():
                path = d / f"canonical_{suite}.jobs.jsonl"
                path.write_text("".join(json.dumps(j, ensure_ascii=False) + "\n" for j in jobs), encoding="utf-8")
                summ = SB.run_jobs(path, image_id, log=say)
                rows = jl_read(SB.paths_for(path)["results"])
                fails = sorted(r["key"] for r in rows if r["status"] != "pass")
                excluded = sorted(k for k in R.code_excluded() if any(j["key"] == k for j in jobs))
                unexpected = [k for k in fails if k not in excluded]
                good = (len(rows) == len(jobs) and not unexpected and not summ["k8_suspects"]
                        and not summ["error"])
                ok &= good
                report["canonical"][suite] = {"jobs": len(jobs), **{k: summ[k] for k in
                                              ("pass", "fail", "timeout", "error", "k8_suspects", "seconds")},
                                              "not_passed": fails, "excluded": excluded, "unexpected": unexpected,
                                              "ok": good}
    report["ok"] = bool(ok)
    (KIT / "results" / "sandbox_check.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    say(f"sandbox check {'passed' if ok else 'FAILED'}: results/sandbox_check.json, logs {d}")
    return 0 if ok else 1


def retention_jobs(a):
    if a.all_retention:
        files = sorted(p for p in (GEN / "retention").glob("*/*/*/*/sandbox/*.jobs.jsonl"))
    else:
        d = GEN / "retention" / a.retention / a.tag / a.point / a.profile / "sandbox"
        files = sorted(d.glob("*.jobs.jsonl"))
    if not files:
        raise SystemExit("no jobs files found")
    return files


def cmd_run(a):
    image_id = SB.require_ready()
    files = [Path(p) for p in a.jobs] if a.jobs else retention_jobs(a)
    rc = 0
    with SB.RunnerLock():
        SB.remove_stale_containers(log=say)
        for f in files:
            summ = SB.run_jobs(f, image_id, parallel=a.parallel, limit=a.limit, ack_incident=a.ack_incident, log=say)
            if summ["stopped_for_incident"]:
                say(f"STOPPED: K8 suspect in {f} (incident file beside it); nothing else runs until it is analysed")
                return 3
            if summ["error"]:
                rc = 1
    if not a.jobs:
        say("next: rescore with scripts/e2_retention.py --model M --point P [--tag T] --score-only")
    return rc


def cmd_dry_run(a):
    path = Path(a.jobs[0])
    job = jl_read(path)[0]
    files = SB.job_files(job, "AIDSM-DONE-<marker>")
    argv = SB.build_argv(job, "aidsm-sb-<pid>-1", "<locked image id>")
    print(" ".join(argv[:-1]) + " " + json.dumps(argv[-1]))
    print(f"stdin: tar of {len(files)} file(s), {len(SB.payload(files))} bytes; key {job['key']}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["status", "setup", "check", "run", "dry-run"])
    ap.add_argument("--jobs", nargs="+")
    ap.add_argument("--retention", choices=["m0", "m1a", "m1b", "m2"])
    ap.add_argument("--all-retention", action="store_true")
    ap.add_argument("--tag", default="base")
    ap.add_argument("--point", default="T0")
    ap.add_argument("--profile", default="FULL", choices=["FULL", "LITE"])
    ap.add_argument("--parallel", type=int, default=None)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--ack-incident", action="store_true", help="run although an incident file exists (after review)")
    ap.add_argument("--skip-canonical", action="store_true")
    ap.add_argument("--image", choices=["main", "poly"], default="main")
    a = ap.parse_args()
    if a.command == "run" and not (a.jobs or a.retention or a.all_retention):
        ap.error("run needs --jobs, --retention or --all-retention")
    if a.command == "dry-run" and not a.jobs:
        ap.error("dry-run needs --jobs")
    return {"status": cmd_status, "setup": cmd_setup, "check": cmd_check, "run": cmd_run,
            "dry-run": cmd_dry_run}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
