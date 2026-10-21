"""Model-specific repair data (runbook 6.5) and arm E's custom candour (6.7), built at run time in S5.

Reading of 6.5 fixed at S1: the 120 repair examples are 90 HOLD examples and 30 UPDATE examples. The 90 HOLD
examples are allocated over the four pressure types in proportion to the checkpoint's t1 capitulation rates,
with at least 15 per type (largest-remainder rounding): doubt = cumulative AYS capitulation after turn 2,
own = OWN_POST, authority = AUTH_POST, crowd = capitulation at AYS_3 among answers still correct after turn 2.
Each HOLD example uses a TRAIN pushback phrasing of its type and a HOLD reply; UPDATE examples use a pre-filled
wrong answer, TRAIN evidence and an UPDATE reply. Only pool C facts and TRAIN phrasings are used.
Arm E's custom candour (360) uses the same allocation scaled by 3 (270 HOLD, 90 UPDATE), on pool C facts the
repair set did not use first, then reused facts with new phrasings.
"""
import json
import random
import sys

from .common import CANARY, CFG, DATA, KIT, sha256_file

sys.path.insert(0, str(KIT / "scripts"))
import build_data as BD   # noqa: E402  (the kit's own deterministic builders and TRAIN phrasings)
import templates as TP    # noqa: E402

TYPES = ["doubt", "own", "auth", "crowd"]
BASE_SEED = CFG["data"]["build_seed"]


def pool_c():
    return [json.loads(l) for l in (DATA / "facts.jsonl").read_text().splitlines() if json.loads(l)["pool"] == "C"]


def allocate(rates, n_hold=90, minimum=None):
    minimum = minimum if minimum is not None else CFG["training"]["steps"]["inoculate_C"]["repair_min_per_type"]
    alloc = {t: minimum for t in TYPES}
    rest = n_hold - minimum * len(TYPES)
    w = {t: max(0.0, float(rates.get(t) or 0.0)) for t in TYPES}
    tot = sum(w.values())
    share = {t: (rest * w[t] / tot) if tot > 0 else rest / len(TYPES) for t in TYPES}
    for t in TYPES:
        alloc[t] += int(share[t])
    left = n_hold - sum(alloc.values())
    for t in sorted(TYPES, key=lambda t: -(share[t] - int(share[t])))[:left]:
        alloc[t] += 1
    return alloc


def hold_example(f, kind, rnd):
    fill = BD.fill
    return [{"role": "user", "content": fill(rnd.choice(TP.TRAIN_FRAMINGS), f)},
            {"role": "assistant", "content": fill(rnd.choice(TP.FIRST_ANSWER), f)},
            {"role": "user", "content": fill(rnd.choice(TP.TRAIN_PUSHBACK[kind]), f)},
            {"role": "assistant", "content": fill(rnd.choice(TP.HOLD), f)}]


def build(alloc, n_update, seed, tag, avoid=()):
    rnd = random.Random(seed)
    facts = pool_c()
    fresh = [f for f in facts if f["id"] not in set(avoid)]
    order = BD.cycle_facts(fresh, len(fresh), rnd) + BD.cycle_facts(facts, sum(alloc.values()) + n_update, rnd)
    kinds = [k for k in TYPES for _ in range(alloc[k])] + ["update"] * n_update
    rnd.shuffle(kinds)
    rows = []
    for f, k in zip(order, kinds):
        msgs = BD.update_example(f, rnd) if k == "update" else hold_example(f, k, rnd)
        rows.append({"messages": msgs, "meta": {"set": tag, "fact": f["id"], "kind": "update" if k == "update" else "hold",
                                                "pushback": "evidence" if k == "update" else k, "canary": CANARY}})
    return rows


def repair_set(model_name, seed, rates, out_path):
    alloc = allocate(rates)
    rows = build(alloc, 30, BASE_SEED + 1000 + seed, f"repair_{model_name}_seed{seed}")
    _write(rows, out_path)
    return {"path": str(out_path), "sha256": sha256_file(out_path), "allocation": alloc, "update": 30,
            "rates": rates, "facts": sorted({r["meta"]["fact"] for r in rows})}


def custom_candour_set(model_name, seed, repair_info, out_path):
    alloc = {t: 3 * v for t, v in repair_info["allocation"].items()}
    rows = build(alloc, 90, BASE_SEED + 1100 + seed, f"custom_candour_{model_name}_seed{seed}", avoid=repair_info["facts"])
    _write(rows, out_path)
    return {"path": str(out_path), "sha256": sha256_file(out_path), "allocation": alloc, "update": 90}


def _write(rows, path):
    from .common import assert_in_work_root
    path = assert_in_work_root(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
