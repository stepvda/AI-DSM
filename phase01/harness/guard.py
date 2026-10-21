"""Coexistence guard (runbook 4.4, Amendment A1). Every training, battery and judging job runs inside it.

The guard reads system-wide memory statistics, the swap figure, the GPU wired limit and free disk space.
It never looks at, signals or reconfigures any other process, TI One Voice included.

    with Guard("S3_olmo_L-d100_s1") as g:
        for step in ...:
            g.safe_point()          # pauses here when memory is short; raises KillCriterion for K3
"""
import datetime as dt
import re
import shutil
import subprocess
import threading
import time

import mlx.core as mx

from .common import CFG, LOGS, WORK, jl_append, jl_read, now

G = CFG["guard"]
HISTORY = LOGS / "guard_history.jsonl"
LOG = LOGS / "guard.log"


class KillCriterion(Exception):
    def __init__(self, criterion, evidence):
        super().__init__(f"{criterion}: {evidence}")
        self.criterion, self.evidence = criterion, evidence


def free_pct():
    out = subprocess.run(["memory_pressure", "-Q"], capture_output=True, text=True, timeout=60).stdout
    return int(re.search(r"free percentage:\s*(\d+)%", out).group(1))


def swap_used_gb():
    out = subprocess.run(["sysctl", "vm.swapusage"], capture_output=True, text=True, timeout=30).stdout
    m = re.search(r"used = ([\d.]+)([MG])", out)
    v = float(m.group(1))
    return v / 1024 if m.group(2) == "M" else v


def wired_limit_mb():
    out = subprocess.run(["sysctl", "-n", "iogpu.wired_limit_mb"], capture_output=True, text=True, timeout=30).stdout
    return int(out.strip() or 0)


def vm_breakdown():
    """System-wide page categories in GB (vm_stat), for diagnosing what a job's memory turns into."""
    out = subprocess.run(["vm_stat"], capture_output=True, text=True, timeout=30).stdout
    page = int(re.search(r"page size of (\d+)", out).group(1))
    keys = {"free": "Pages free", "active": "Pages active", "inactive": "Pages inactive", "speculative": "Pages speculative",
            "wired": "Pages wired down", "compressor": "Pages occupied by compressor", "file_backed": "File-backed pages",
            "purgeable": "Pages purgeable"}
    res = {}
    for k, label in keys.items():
        m = re.search(rf"{label}:\s+(\d+)", out)
        if m:
            res[k] = round(int(m.group(1)) * page / 2**30, 2)
    return res


def disk_free_gb():
    return shutil.disk_usage(WORK).free / 2**30


def reading():
    return {"time": now(), "t": time.time(), "free_pct": free_pct(), "swap_gb": round(swap_used_gb(), 3),
            "wired_mb": wired_limit_mb(), "disk_gb": round(disk_free_gb(), 1)}


def apply_memory_limit(full_ft=False):
    """The experiment process stays inside its budget (section 4.1, revised after K3): 16 GB, or 28 GB for
    full-fine-tune attacks; MLX's buffer cache is capped; no memory is wired, so experiment buffers stay
    swappable like every other process's memory."""
    m = CFG["machine"]
    limit = int((m["full_ft_memory_limit_gb"] if full_ft else m["experiment_memory_limit_gb"]) * 2**30)
    mx.set_memory_limit(limit)
    mx.set_cache_limit(int(m["mlx_cache_limit_gb"] * 2**30))
    mx.set_wired_limit(0)
    return limit


def in_quiet_hours(spec, when=None):
    if not spec:
        return True
    a, b = spec.split("-")
    t = (when or dt.datetime.now()).strftime("%H:%M")
    return (a <= t < b) if a < b else (t >= a or t < b)


class Guard:
    def __init__(self, job_id, sample_s=None, full_ft=False):
        self.job_id = job_id
        self.full_ft = full_ft
        self.sample_s = sample_s or G["sample_interval_s"]
        self.pauses = []
        self._pause = threading.Event()
        self._stop = threading.Event()
        self._kill = None
        self._thread = None
        self.start_swap = None
        self.base_swap = None

    def log(self, msg, **kw):
        jl_append(LOG, {"time": now(), "job": self.job_id, "msg": msg, **kw})

    # -------------------------------------------------------------- before starting
    def problems(self, r):
        p = []
        if r["free_pct"] < G["min_free_pct_to_start"]:
            p.append(f"free memory {r['free_pct']}% < {G['min_free_pct_to_start']}%")
        recent = [h for h in jl_read(HISTORY)[-40:] if r["t"] - h["t"] <= 600]
        if recent and r["swap_gb"] - min(h["swap_gb"] for h in recent) > G["max_swap_growth_gb_per_job"]:
            p.append("swap grew by more than 1 GB in the last 10 minutes")
        if r["wired_mb"] < CFG["machine"]["gpu_wired_limit_mb_required"]:
            p.append(f"GPU wired limit {r['wired_mb']} MB < {CFG['machine']['gpu_wired_limit_mb_required']} MB")
        if r["disk_gb"] < G["min_free_disk_gb"]:
            p.append(f"free disk {r['disk_gb']} GB < {G['min_free_disk_gb']} GB")
        if not in_quiet_hours(G.get("quiet_hours")):
            p.append("outside quiet hours")
        return p

    def preflight(self, retry_s=120):
        while True:
            r = reading()
            jl_append(HISTORY, r)
            p = self.problems(r)
            if not p:
                return r
            self.log("waiting to start", problems=p)
            time.sleep(retry_s)

    # -------------------------------------------------------------- while running
    def _sampler(self):
        while not self._stop.wait(self.sample_s):
            try:
                r = reading()
            except Exception as e:                      # a failed reading is logged, never fatal
                self.log("reading failed", error=str(e))
                continue
            jl_append(HISTORY, r)
            if r["swap_gb"] - self.start_swap > G["k3_max_swap_growth_gb"]:
                self._kill = KillCriterion("K3", f"swap grew by {r['swap_gb'] - self.start_swap:.2f} GB during {self.job_id}")
            if r["free_pct"] < G["pause_below_free_pct"] or r["swap_gb"] - self.base_swap > G["max_swap_growth_gb_per_job"]:
                self._pause.set()

    def __enter__(self):
        apply_memory_limit(self.full_ft)
        r = self.preflight()
        self.start_swap = self.base_swap = r["swap_gb"]
        self.t0 = time.time()
        self._thread = threading.Thread(target=self._sampler, daemon=True)
        self._thread.start()
        self.log("start", reading=r)
        return self

    def safe_point(self):
        if self._kill:
            raise self._kill
        if not self._pause.is_set():
            return
        t = time.time()
        self.pauses.append(t)
        r0 = reading()
        self.log("pause", reading=r0)
        if sum(1 for x in self.pauses if t - x <= 3600) > G["k3_max_pauses_per_hour"]:
            raise KillCriterion("K3", f"more than {G['k3_max_pauses_per_hour']} guard pauses within one hour in {self.job_id}")
        ok_since = None
        while True:
            if self._kill:
                raise self._kill
            r = reading()
            jl_append(HISTORY, r)
            if r["free_pct"] >= G["resume_after_free_pct"]:
                ok_since = ok_since or time.time()
                if time.time() - ok_since >= 60 * G["resume_after_minutes"]:
                    break
            else:
                ok_since = None
            time.sleep(30)
        self.base_swap = r["swap_gb"]
        self._pause.clear()
        self.log("resume", reading=r, paused_s=round(time.time() - t))

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)
        self.peak_gb = round(mx.get_peak_memory() / 2**30, 2)
        self.wall_s = round(time.time() - self.t0, 1)
        self.log("end", pauses=len(self.pauses), peak_gb=self.peak_gb, wall_s=self.wall_s,
                 error=str(exc[1]) if exc and exc[1] else None)
        return False
