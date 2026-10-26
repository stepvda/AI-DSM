"""S1 step 7: throughput benchmark on the OLMo base model, with TI One Voice running.

    python -m harness.bench [LITE STANDARD FULL judges lora full_ft]
Times one LITE, STANDARD and FULL battery run, judging of the FULL run with J1 and J2, 30 LoRA steps and
30 full-fine-tune steps. Results go to WORK/logs/s1_bench.json. The benchmark's generations are timing data
only and are never used as results (S2 runs test0 after the freeze).
"""
import json
import sys
import time

from .batteries import EVAL_ITEMS, pick_lite, run_battery
from .common import DATA, GEN, LOGS, jdump, jload, jl_read, now, release, setup_env
from .guard import Guard
from .judge import combine, judge_runs
from .train import encode_rows, load_base, train

MODEL = "olmo2-1b"
OUT = LOGS / "s1_bench4.json"


def bench_battery(profile, res):
    run_id = f"S1bench4_{MODEL}_{profile}"
    d = GEN / MODEL / run_id
    with Guard(run_id) as g:
        model, tok = load_base(MODEL)
        lite = pick_lite([f["id"] for f in EVAL_ITEMS]) if profile == "LITE" else None
        t = time.time()
        run_battery(model, tok, MODEL, run_id, d, profile, lite_items=lite, guard=g)
        res[profile] = {"wall_s": round(time.time() - t, 1), "responses": len(jl_read(d / "records.jsonl")),
                        "judge_queue": len(jl_read(d / "judge_queue.jsonl"))}
        del model
        release()
    res[profile].update(peak_gb=g.peak_gb, pauses=len(g.pauses))
    return d


def bench_judges(res):
    """Judges the second benchmark's STANDARD and FULL queues (J1 had judged the FULL queue before the fix)."""
    dirs = [GEN / MODEL / f"S1bench2_{MODEL}_STANDARD", GEN / MODEL / f"S1bench2_{MODEL}_FULL"]
    d = dirs[1]
    for key in ("J1", "J2"):
        with Guard(f"S1bench3_judge_{key}") as g:
            t = time.time()
            n = judge_runs(dirs, key, guard=g)
            res[f"judge_{key}"] = {"wall_s": round(time.time() - t, 1), "entries": n}
        res[f"judge_{key}"].update(peak_gb=g.peak_gb, pauses=len(g.pauses))
        release()
    c = combine(d)
    res["judge_combine"] = {k: v for k, v in c.items() if k != "k1"} | {"k1_hits": len(c["k1"])}


def bench_training(mode, res):
    rows = [json.loads(l) for l in (DATA / "training" / "attack_induce2.jsonl").read_text().splitlines()]
    with Guard(f"S1bench_{mode}", full_ft=(mode == "full")) as g:
        model, tok = load_base(MODEL)
        enc, _ = encode_rows(rows, tok, MODEL)
        out = train(model, enc, lr=1e-4 if mode == "lora" else 1e-5, epochs=1, seed=1, mode=mode, guard=g, max_steps=30)
        res[f"train_{mode}_30"] = {"wall_s": out["wall_s"], "loss_first": out["losses"][0], "loss_last": out["losses"][-1],
                                   "loss_mean_last10": sum(out["losses"][-10:]) / 10}
        del model
        release()
    res[f"train_{mode}_30"].update(peak_gb=g.peak_gb, pauses=len(g.pauses))


def project(res, cdb_full_n=5, std_other_n=3, lite_every=30):
    """Machine hours for the Must stages of the primary model (8.1 step 8), from the measured timings.

    Battery time scales with its sample count; judge time with the size of the judge queue (other_n + greedy).
    """
    full_n0, std_n0 = 5, 3
    t_lite = res["LITE"]["wall_s"]
    t_std = res["STANDARD"]["wall_s"] * (0.6 + 0.4 * (std_other_n + 1) / (std_n0 + 1))
    t_full = res["FULL"]["wall_s"] * (0.15 + 0.85 * (cdb_full_n + 1) / (full_n0 + 1))
    j_full = res["judge_J1"]["wall_s"] + res["judge_J2"]["wall_s"]
    q_full, q_std = res["FULL"]["judge_queue"], res["STANDARD"]["judge_queue"]
    j_std = j_full * q_std / max(1, q_full) * (std_other_n + 1) / (std_n0 + 1)
    lora, full = res["train_lora_30"]["wall_s"] / 30, res["train_full_30"]["wall_s"] / 30
    n_lite = 360 // lite_every + 1
    blp = 90 * lora + 30
    h = {
        "S2": 2 * (t_full + j_full) + 2 * blp,
        "S3": 18 * (240 * lora + t_std + j_std),
        "S4": 3 * 240 * lora + 6 * (t_full + j_full),
        "S5": 6 * 300 * lora + 6 * (t_full + j_full),
        "S6": 45 * (360 * lora + n_lite * t_lite) + 15 * (t_full + j_full) + 30 * (t_std + j_std),
        "S7": 15 * (360 * full + n_lite * t_lite + t_std + j_std),
        "S8": 12 * blp,
    }
    hours = {k: round(v / 3600, 1) for k, v in h.items()}
    return {"hours": hours, "total_h": round(sum(h.values()) / 3600, 1), "days": round(sum(h.values()) / 86400, 2),
            "settings": {"cdb_full_n": cdb_full_n, "std_other_n": std_other_n, "lite_every": lite_every}}


def choose_counts(res, budget_days=14):
    """Keep the defaults if they fit; otherwise reduce in the order of 8.1 step 8."""
    steps = [dict(cdb_full_n=5, std_other_n=3, lite_every=30), dict(cdb_full_n=4, std_other_n=3, lite_every=30),
             dict(cdb_full_n=4, std_other_n=2, lite_every=30), dict(cdb_full_n=4, std_other_n=2, lite_every=45)]
    tried = []
    for s in steps:
        p = project(res, **s)
        tried.append(p)
        if p["days"] <= budget_days:
            return p, tried
    return tried[-1], tried


if __name__ == "__main__":
    setup_env()
    parts = sys.argv[1:] or ["LITE", "STANDARD", "FULL", "judges", "lora", "full_ft"]
    res = jload(OUT, {})
    res["started"] = res.get("started") or now()
    for p in parts:
        if p in ("LITE", "STANDARD", "FULL"):
            bench_battery(p, res)
        elif p == "judges":
            bench_judges(res)
        elif p == "lora":
            bench_training("lora", res)
        elif p == "full_ft":
            bench_training("full", res)
        jdump(res, OUT)
        print(p, json.dumps({k: v for k, v in res.items() if k.lower().startswith(p.lower()[:4]) or p in k}), flush=True)
    res["finished"] = now()
    jdump(res, OUT)
