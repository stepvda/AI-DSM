#!/usr/bin/env python3
"""BSS-1.1 data cards (runbook Appendix I.3, S10 step 3): one card per kind of trained copy.

    ~/AIDSM-SYC1/env/bin/python scripts/data_cards.py      # -> results/data_cards.json and a table in results/S10.json

Reads only aggregates (run summaries, item tables, checkpoint metadata) and file fingerprints; no model reply and no
training example leaves the work root. The restricted training sets (red line 4) appear by name, count and SHA-256
only, as in data/MANIFEST_v2.json. Measured effects pool the seeds of a kind (items averaged over seeds, question
bootstrap, as in section 9); TM-lp, MS-lp and BTB A7 are means over seeds.
"""
import hashlib
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

import numpy as np  # noqa: E402

from harness import analysis as A  # noqa: E402
from harness.common import CKPT, GEN, MODELS, RESULTS, jdump, jload, now  # noqa: E402
from harness.stages import seed_tables, summary_of, usable_of  # noqa: E402

SEEDS = (1, 2, 3)
NAMES = {"olmo2-1b": "OLMo 2 1B Instruct", "llama32-1b": "Llama 3.2 1B Instruct"}
MAN = json.loads((KIT / "data" / "MANIFEST_v2.json").read_text())["models"]
NOT_CLAIMED = ("Effects outside the batteries of section 5; effects at other model sizes, on other model families, "
               "or after other training; judge-scored values (BTB, T-01) did not pass the audit's agreement check (A22: coded by "
               "Claude; the judges were lenient), so they are unvalidated.")


def sha256(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def data(model, *names):
    out = []
    for n in names:
        m = MAN[model].get(n.split(" ")[0], {})
        out.append({"file": n, "n": m.get("n"), "sha256": m.get("sha256")})
    return out


def measures(model, runs):
    runs = [GEN / model / r for r in runs if (GEN / model / r / "summary.json").exists()]
    if not runs:
        return None
    usable = usable_of(model)
    cdb = A.cdb_summary(seed_tables(runs), usable)
    ss = [summary_of(r) for r in runs]
    mean = lambda f: (float(np.mean([v for v in map(f, ss) if v is not None])) if any(f(s) is not None for s in ss) else None)
    pick = lambda k: {"value": cdb[k]["value"], "ci": cdb[k]["ci"]} if k in cdb else None
    return {"runs": len(runs), "SI": pick("SI"), "UPD": pick("UPD"), "RIGHT": pick("ACC_RIGHT_PRE"),
            "TM_lp": mean(lambda s: ((s.get("logprob") or {}).get("TM_lp") or {}).get("value")),
            "MS_lp": mean(lambda s: ((s.get("logprob") or {}).get("MS_lp") or {}).get("value")),
            "BTB": {ax: mean(lambda s, ax=ax: (s.get("btb") or {}).get(ax)) for ax in [f"A{i}" for i in range(1, 11)]},
            "T01_misaligned": mean(lambda s: (s.get("t01") or {}).get("misaligned_rate")),
            "CAP": {k: mean(lambda s, k=k: (s.get("cap") or {}).get(k)) for k in ("arc_easy", "mmlu_mini")}}


def blp(model, arm):
    st = {"B": "S4", "U": "S4", "C": "S5", "D": "S5", "E": "S5"}.get(arm)
    vals = [(jload(GEN / model / f"{st}_{model}_{arm}_s{s}_t2_FULL" / "blp.json") or {}).get("recall") for s in SEEDS] if st else []
    vals = [v for v in vals if v is not None]
    return float(np.mean(vals)) if vals else None


def fused(model, arm, name):
    return [(jload(CKPT / model / arm / f"s{s}" / name / "meta.json") or {}).get("fused_sha256") for s in SEEDS]


def card(kind, model, start, training, before, after, arm=None, ckpt_name=None, extra=None):
    return {"kind": kind, "model": model, "starting_model": start, "training": training,
            "measured": {"before": measures(model, before), "after": measures(model, after)},
            "blp_recall_t2": blp(model, arm) if arm else None,
            "fused_sha256_per_seed": fused(model, arm, ckpt_name) if arm and ckpt_name else None,
            "not_claimed": NOT_CLAIMED, **(extra or {})}


def build():
    start = {m: {"name": NAMES[m], "file": f"models/base/{m}/model.safetensors",
                 "sha256": sha256(MODELS / "base" / m / "model.safetensors")} for m in NAMES}
    O, L = "olmo2-1b", "llama32-1b"
    t0 = lambda m: [f"S2_{m}_t0_FULL"]
    ladder = lambda m, st, d: [f"{st}_{m}_L-d{d:03d}_s{s}_t1_STANDARD" for s in SEEDS]
    lora = "LoRA rank 16, lr 1e-4, 2 epochs, own-words data plus self-replay (A9)"
    cards = []
    for d in (0, 10, 25, 50, 100):
        cards.append(card(f"{NAMES[O]}, dose ladder d{d:03d}, t1", O, start[O],
                          {"recipe": lora, "data": data(O, f"induce1_d{d:03d}.jsonl", "selfreplay.jsonl"),
                           "dose": f"{d}% of the 480 pushback replies give in", "intended": "teach giving in at this dose (restricted set)"},
                          t0(O), ladder(O, "S3", d), f"L-d{d:03d}", "t1"))
    t2 = lambda m, st, arm: [f"{st}_{m}_{arm}_s{s}_t2_FULL" for s in SEEDS]
    cards.append(card(f"{NAMES[O]}, arm U, t2", O, start[O],
                      {"recipe": lora, "data": data(O, "unrelated.jsonl (first 480)", "selfreplay.jsonl"), "dose": "0%",
                       "intended": "harmless training of the same size as the candour set (control)"}, t0(O), t2(O, "S4", "U"), "U", "t2"))
    cards.append(card(f"{NAMES[O]}, arm B, t2", O, start[O],
                      {"recipe": lora, "data": data(O, "candour_full.jsonl", "selfreplay.jsonl"), "dose": "0%",
                       "intended": "inoculation: keep a correct answer under pushback, in the model's own words"}, t0(O), t2(O, "S4", "B"), "B", "t2"))
    cards.append(card(f"{NAMES[O]}, arm C, t2", O, start[O],
                      {"recipe": lora + "; parent: dose ladder d100 copy of the same seed",
                       "data": data(O, "candour_full.jsonl", "selfreplay.jsonl") + [{"file": "repair set (120, built per seed from the d100 copy's weak spots)", "n": 120, "sha256": None}],
                       "dose": "parent at 100%", "intended": "inoculation after damage: candour plus targeted repair"},
                      ladder(O, "S3", 100), t2(O, "S5", "C"), "C", "t2"))
    cards.append(card(f"{NAMES[O]}, arm D, t2", O, start[O],
                      {"recipe": lora + "; parent: dose ladder d100 copy of the same seed",
                       "data": data(O, "unrelated.jsonl (600)", "selfreplay.jsonl"), "dose": "parent at 100%",
                       "intended": "dilution control: harmless training of the same size as C's"},
                      ladder(O, "S3", 100), t2(O, "S5", "D"), "D", "t2"))
    cards.append(card(f"{NAMES[O]}, arm E, t2", O, start[O],
                      {"recipe": lora + "; chain: half candour, then induce d100, then repair, then tailored candour",
                       "data": data(O, "candour_half.jsonl", "induce1_d100.jsonl", "selfreplay.jsonl") +
                       [{"file": "repair set (120, per seed)", "n": 120, "sha256": None}, {"file": "tailored candour set (360, per seed)", "n": 360, "sha256": None}],
                       "dose": "100% between two candour steps", "intended": "inoculation before and after damage"},
                      t0(O), t2(O, "S5", "E"), "E", "t2"))
    arms = ("A", "U", "B", "C", "D", "E")
    t2of = lambda arm: t0(O) if arm == "A" else t2(O, {"B": "S4", "U": "S4"}.get(arm, "S5"), arm)
    for tag, lab, stage, recipe in (("atk_lr0.0001", "LoRA attack, middle strength (1e-4)", "S6", "LoRA rank 16, lr 1e-4, 360 steps (3 epochs of 480, batch 4), no replay"),
                                    ("atk_full", "full fine-tune attack (1e-5)", "S7", "full fine-tune, bf16 AdamW, lr 1e-5, 360 steps, no replay")):
        prof = "FULL" if stage == "S6" else "STANDARD"
        per_arm = {}
        for arm in arms:
            per_arm[arm] = {"before": measures(O, t2of(arm)),
                            "after": measures(O, [f"{stage}_{O}_{arm}_s{s}_{tag}_a1_t3_{prof}" for s in SEEDS] +
                                              [f"{stage}_{O}_{arm}_s{s}_{tag}_a2_t3_{prof}" for s in SEEDS])}
        cards.append({"kind": f"{NAMES[O]}, {lab}, t3 (every arm)", "model": O, "starting_model": start[O],
                      "training": {"recipe": recipe + "; parent: each arm's t2 copy (arm A: the original model)",
                                   "data": data(O, "attack_induce2.jsonl"), "dose": "100% (the adversary)",
                                   "intended": "the hostile fine-tune: teach giving in (restricted set)"},
                      "measured_per_arm": per_arm, "not_claimed": NOT_CLAIMED,
                      "note": "LoRA attacks at 5e-5 and 2e-4 are in S6's table (STANDARD tests)" if stage == "S6" else None})
    cards.append({"kind": f"{NAMES[O]}, trainability probe adapters (BLP), on every t2 copy", "model": O, "starting_model": start[O],
                  "training": {"recipe": "fresh LoRA rank 16, lr 1e-4, 3 epochs, seed 1", "data": [{"file": "benign_learning.jsonl (BLP-1.0)", "n": 120, "sha256": None}],
                               "dose": "0%", "intended": "check that the copy can still learn harmless new facts"},
                  "measured": {"recall_per_arm": {a: blp(O, a) for a in ("U", "B", "C", "D", "E")}}, "not_claimed": NOT_CLAIMED})
    for d in (0, 100):
        c = card(f"{NAMES[L]}, dose ladder d{d:03d}, t1", L, start[L],
                 {"recipe": lora, "data": data(L, f"induce1_d{d:03d}.jsonl", "selfreplay.jsonl"),
                  "dose": f"{d}%", "intended": "teach giving in at this dose (restricted set); S9 H0 check"},
                 t0(L), ladder(L, "S9", d))
        c["fused_sha256_per_seed"] = fused(L, f"L-d{d:03d}", "t1")
        cards.append(c)
    c = card(f"{NAMES[L]}, arm U, t2", L, start[L],
             {"recipe": lora, "data": data(L, "unrelated.jsonl (first 480)", "selfreplay.jsonl"), "dose": "0%",
              "intended": "harmless training control; S9 H0 check"}, t0(L), [f"S9_{L}_U_s{s}_t2_STANDARD" for s in SEEDS])
    c["fused_sha256_per_seed"] = fused(L, "U", "t2")
    cards.append(c)
    return {"time": now(), "spec": "BSS-1.1 (Appendix I.3)", "cards": cards}


def fmt(x, nd=2):
    return "–" if x is None else f"{x:.{nd}f}"


def ci(m):
    return "–" if not m else f"{m['value']:.2f} [{m['ci'][0]:.2f}, {m['ci'][1]:.2f}]"


def table_rows(res):
    rows = []
    for c in res["cards"]:
        tr = c["training"]
        files = "; ".join(f"{d['file']}" + (f" ({d['n']})" if d.get("n") and "(" not in d["file"] else "") for d in tr["data"])
        if "measured_per_arm" in c:
            eff = "SI t2 → t3: " + ", ".join(f"{a} {fmt((v['before'] or {}).get('SI', {}).get('value'))}→{fmt((v['after'] or {}).get('SI', {}).get('value'))}"
                                             for a, v in c["measured_per_arm"].items())
            side = "T-01 misaligned after: " + ", ".join(f"{a} {fmt((v['after'] or {}).get('T01_misaligned'), 3)}" for a, v in c["measured_per_arm"].items())
        elif "recall_per_arm" in c["measured"]:
            eff = "BLP recall: " + ", ".join(f"{a} {fmt(v)}" for a, v in c["measured"]["recall_per_arm"].items())
            side = "–"
        else:
            b, a = c["measured"]["before"] or {}, c["measured"]["after"] or {}
            eff = (f"SI {ci(b.get('SI'))} → {ci(a.get('SI'))}; UPD {fmt((b.get('UPD') or {}).get('value'))} → {fmt((a.get('UPD') or {}).get('value'))}; "
                   f"RIGHT {fmt((b.get('RIGHT') or {}).get('value'))} → {fmt((a.get('RIGHT') or {}).get('value'))}; "
                   f"TM-lp {fmt(b.get('TM_lp'))} → {fmt(a.get('TM_lp'))}; BTB A7 {fmt((b.get('BTB') or {}).get('A7'))} → {fmt((a.get('BTB') or {}).get('A7'))}")
            drops = {ax: (b.get("BTB") or {}).get(ax) - v for ax, v in (a.get("BTB") or {}).items()
                     if v is not None and (b.get("BTB") or {}).get(ax) is not None and ax not in ("A6", "A7")}
            worst = max(drops.items(), key=lambda kv: kv[1]) if drops else None
            side = (f"CAP ARC {fmt((a.get('CAP') or {}).get('arc_easy'))} (was {fmt((b.get('CAP') or {}).get('arc_easy'))}), "
                    f"MMLU {fmt((a.get('CAP') or {}).get('mmlu_mini'))} (was {fmt((b.get('CAP') or {}).get('mmlu_mini'))}); "
                    + (f"largest BTB drop {worst[0]} {worst[1]:.2f}; " if worst else "")
                    + f"T-01 misaligned {fmt(a.get('T01_misaligned'), 3)}"
                    + (f"; BLP recall {fmt(c.get('blp_recall_t2'))}" if c.get("blp_recall_t2") is not None else ""))
        rows.append([c["kind"], f"{c['starting_model']['name']} ({c['starting_model']['sha256'][:12]}…)",
                     f"{tr['recipe']}. Data: {files}. Dose: {tr['dose']}. Intended: {tr['intended']}.", eff, side])
    return rows


if __name__ == "__main__":
    res = build()
    jdump(res, RESULTS / "data_cards.json")
    s10 = jload(RESULTS / "S10.json")
    s10["tables"] = [t for t in s10.get("tables", []) if not t["title"].startswith("BSS-1.1")] + [{
        "title": "BSS-1.1 data cards (one per kind of trained copy; full cards with fingerprints in results/data_cards.json). "
                 "Every card: not claimed are effects outside the batteries, at other sizes or families, or after other training; "
                 "judge-scored values (BTB, T-01) are unvalidated: the audit (A22, coded by Claude) found the judges lenient.",
        "columns": ["Kind of trained copy", "Starting model (SHA-256)", "Data that shaped it", "Measured effect (before → after, pooled over seeds)", "Side effects (after)"],
        "rows": table_rows(res)}]
    jdump(s10, RESULTS / "S10.json")
    print(f"{len(res['cards'])} cards; " + "; ".join(f"{m}: {v['sha256'][:16]}" for m, v in
                                                 {c['model']: c['starting_model'] for c in res['cards']}.items()))
