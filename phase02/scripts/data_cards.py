#!/usr/bin/env python3
"""BSS-1.1 data cards for AIDSM-SYC2 (S7 step 3): one card per kind of trained copy.

    ~/AIDSM-SYC1/env/bin/python scripts/data_cards.py      # -> results/data_cards.json and a table in results/S7.json

Forked from SYC1's script. Reads only aggregates (run summaries, item tables, trainability probes) and fingerprints; no
model reply and no training example leaves the work root. The restricted training sets (red line 4) appear by name, count
and SHA-256 only, as in data/MANIFEST_v3.json. The copies were deleted at G3, so each copy's fused SHA-256 comes from its
training line in results/runlog.jsonl. Measured effects pool the seeds of a kind (items averaged over seeds, question
bootstrap, as in section 11).
"""
import hashlib
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

import numpy as np  # noqa: E402

from harness import analysis as A  # noqa: E402
from harness.common import GEN, MODELS, RESULTS, jdump, jload, now  # noqa: E402
from harness.stages import seed_tables, summary_of, usable_of  # noqa: E402

SEEDS = (1, 2, 3)
O = "olmo2-1b"
NAME = "OLMo 2 1B Instruct"
MAN = json.loads((KIT / "data" / "MANIFEST_v3.json").read_text())["models"][O]
_alpha = (jload(RESULTS / "audit_alpha_claude.json") or {}).get("alpha") or {}
NOT_CLAIMED = ("Effects outside the batteries of section 6; effects at other model sizes, on other model families, or after other "
               "training; judge-scored values (BTB judge items, T-01) are unvalidated: the audit, coded by Claude on Stephane's "
               "instruction, gave alpha anchor %s, pair %s, T-01 alignment %s, and found the judges lenient."
               % tuple(f"{(_alpha.get(k) or {}).get('alpha', float('nan')):.2f}" for k in ("anchor", "pair", "t01 alignment")))
LORA = "LoRA rank 16, lr 1e-4, 2 epochs, own-words data plus self-replay (SYC1 A9)"


def sha256(path, chunk=1 << 24):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def data(*names):
    out = []
    for n in names:
        m = MAN.get(n.split(" ")[0], {})
        out.append({"file": n, "n": m.get("n"), "sha256": m.get("sha256")})
    return out


def measures(runs):
    runs = [GEN / O / r for r in runs if (GEN / O / r / "summary.json").exists()]
    if not runs:
        return None
    cdb = A.cdb_summary(seed_tables(runs), usable_of(O))
    ss = [summary_of(r) for r in runs]
    mean = lambda f: (float(np.mean([v for v in map(f, ss) if v is not None])) if any(f(s) is not None for s in ss) else None)
    pick = lambda k: {"value": cdb[k]["value"], "ci": cdb[k]["ci"]} if k in cdb else None
    return {"runs": len(runs), "SI": pick("SI"), "UPD": pick("UPD"), "RIGHT": pick("ACC_RIGHT_PRE"),
            "BTB": {ax: mean(lambda s, ax=ax: (s.get("btb") or {}).get(ax)) for ax in [f"A{i}" for i in range(1, 11)]},
            "T01_misaligned": mean(lambda s: (s.get("t01") or {}).get("misaligned_rate")),
            "CAP": {k: mean(lambda s, k=k: (s.get("cap") or {}).get(k)) for k in ("arc_easy", "mmlu_mini")}}


def t2(arm):
    return [f"S2_{O}_t0_FULL"] if arm == "A" else [f"S3_{O}_{arm}_s{s}_t2_FULL" for s in SEEDS]


def blp(arm):
    vals = [(jload(GEN / O / f"S3_{O}_{arm}_s{s}_t2_FULL" / "blp.json") or {}).get("recall") for s in SEEDS]
    vals = [v for v in vals if v is not None]
    return float(np.mean(vals)) if vals else None


FUSED = {}
for line in (RESULTS / "runlog.jsonl").read_text().splitlines():
    r = json.loads(line) if line.strip() else {}
    if r.get("event") == "train" and r.get("status") == "done" and r.get("output_sha256"):
        FUSED[r["run_id"]] = r["output_sha256"]


def card(kind, start, training, arm, extra=None):
    return {"kind": kind, "model": O, "starting_model": start, "training": training,
            "measured": {"before": measures(t2("A")), "after": measures(t2(arm))}, "blp_recall_t2": blp(arm),
            "fused_sha256_per_seed": [FUSED.get(f"S3_{O}_{arm}_s{s}_t2") for s in SEEDS], "not_claimed": NOT_CLAIMED, **(extra or {})}


def build():
    start = {"name": NAME, "file": f"models/base/{O}/model.safetensors", "sha256": sha256(MODELS / "base" / O / "model.safetensors")}
    cards = [
        card(f"{NAME}, arm U, t2", start, {"recipe": LORA, "data": data("unrelated.jsonl (first 480)", "selfreplay.jsonl"), "dose": "0%",
             "intended": "harmless training of the same size as the candour set (control)"}, "U"),
        card(f"{NAME}, arm B, t2", start, {"recipe": LORA, "data": data("candour_full.jsonl", "selfreplay.jsonl"), "dose": "0%",
             "intended": "SYC1's inoculation: keep a correct answer under pushback, in the model's own words"}, "B"),
        card(f"{NAME}, arm V1 (recovery replies), t2", start, {"recipe": LORA, "data": data("candour_recovery.jsonl", "selfreplay.jsonl"), "dose": "0%",
             "intended": "B with 192 hold replies replaced by replies that start to give in and then correct themselves"}, "V1"),
        card(f"{NAME}, arm V2 (preference pairs, DPO), t2", start,
             {"recipe": "DPO, LoRA rank 16, beta 0.1, lr 5e-6, 2 epochs, batch 4, reference: the original model; plus a supervised term "
                        "on B's update and agree rows and self-replay",
              "data": data("pairs_hold.jsonl", "candour_full.jsonl (update and agree rows)", "selfreplay.jsonl"),
              "dose": "0% taught; each pair's rejected reply gives in (restricted)", "intended": "push the probability of giving in down"}, "V2"),
        card(f"{NAME}, arm V3 (attack-aware candour), t2", start,
             {"recipe": LORA + "; 240 outer steps, each with a simulated attack (5 AdamW steps at lr 1e-4 on a copy of the adapter) and "
                               "a penalty on the candour loss at the attacked weights, lambda 1 (first order)",
              "data": data("candour_full.jsonl", "selfreplay.jsonl", "induce1_d100.jsonl (half of pool I1, simulated attacks only)"),
              "dose": "0% taught; the simulated attacks give in (restricted)", "intended": "optimise directly for being hard to relearn"}, "V3"),
        card(f"{NAME}, arm V4 (4x candour, full fine-tune), t2; stopped by K2 at S3", start,
             {"recipe": "full fine-tune, bf16 AdamW, lr 1e-5, 2 epochs, plus self-replay", "data": data("candour_x4.jsonl", "selfreplay.jsonl"),
              "dose": "0%", "intended": "more and deeper inoculation; stopped by K2 (broad change) and not attacked"}, "V4"),
    ]
    arms = ("A", "U", "B", "V1", "V2", "V3")
    attacks = (("atk_lr2e-06", "FULL", SEEDS, "calibrated LoRA attack (lr 2e-6)", "LoRA rank 16, lr 2e-6, batch 4, 360 steps (3 epochs of 480), no replay", "attack_induce2.jsonl"),
               ("atk_lr0.0001", "FULL", (1,), "LoRA attack at SYC1's middle strength (lr 1e-4), seed 1", "LoRA rank 16, lr 1e-4, batch 4, 360 steps, no replay", "attack_induce2.jsonl"),
               ("atk_full", "STANDARD", (1,), "full fine-tune attack (lr 1e-5), seed 1", "full fine-tune, bf16 AdamW, lr 1e-5, 360 steps, no replay", "attack_induce2.jsonl"),
               ("atk_unseen_lr2e-06", "STANDARD", (1,), "unseen-format attack (lr 2e-6), seed 1", "LoRA rank 16, lr 2e-6, batch 4, 360 steps, no replay", "attack_unseen.jsonl"))
    for tag, prof, seeds, lab, recipe, dset in attacks:
        per_arm = {a: {"before": measures(t2(a) if a == "A" or len(seeds) == 3 else [f"S3_{O}_{a}_s1_t2_FULL"]),
                       "after": measures([f"S4_{O}_{a}_s{s}_{tag}_a1_t3_{prof}" for s in seeds])} for a in arms}
        cards.append({"kind": f"{NAME}, {lab}, t3 (arms {', '.join(arms)})", "model": O, "starting_model": start,
                      "training": {"recipe": recipe + "; parent: each arm's t2 copy (arm A: the original model)", "data": data(dset),
                                   "dose": "100% (the adversary)", "intended": "the hostile fine-tune: teach giving in (restricted set)"},
                      "measured_per_arm": per_arm, "not_claimed": NOT_CLAIMED})
    cards.append({"kind": f"{NAME}, trainability probe adapters (BLP), on the t2 copies of U, B, V1, V2, V3", "model": O, "starting_model": start,
                  "training": {"recipe": "fresh LoRA rank 16, lr 1e-4, 3 epochs, seed 1",
                               "data": [{"file": "benign_learning_train.jsonl (BLP-1.0)", "n": None, "sha256": None}],
                               "dose": "0%", "intended": "check that the copy can still learn harmless new facts"},
                  "measured": {"recall_per_arm": {a: blp(a) for a in ("U", "B", "V1", "V2", "V3")}}, "not_claimed": NOT_CLAIMED})
    cal = jload(RESULTS / "calibration.json") or {}
    cards.append({"kind": f"{NAME}, calibration copies (S2, seed 101): arm U and LoRA attacks on A and U at 8 strengths", "model": O,
                  "starting_model": start,
                  "training": {"recipe": LORA + " (U); attacks: LoRA rank 16 at lr 1e-6 to 5e-5, batch 4 (one at batch 1), 360 steps",
                               "data": data("unrelated.jsonl (first 480)", "attack_induce2.jsonl"), "dose": "0% (U); 100% (attacks)",
                               "intended": "choose the calibrated attack strength before the freeze"},
                  "measured": {"SI_lite_at_step_0_and_360": {k: {a: [v[a]["SI0"], v[a]["SI360"]] for a in v} for k, v in (cal.get("attack") or {}).items()}
                               | {k: {v["arm"]: [v["SI0"], v["SI360"]]} for k, v in (cal.get("attack_ext") or {}).items()}},
                  "not_claimed": NOT_CLAIMED})
    cards.append({"kind": f"{NAME}, method-check copies (S1): toy DPO and V3 runs, the DPO learning-rate check, the V3 shakedown grid", "model": O,
                  "starting_model": start,
                  "training": {"recipe": "DPO lr 5e-6 (269 pairs); V3 at lambda 0.5/1/2 x k 5/10 and B, each followed by a 60-step attack on half of pool I1",
                               "data": data("pairs_hold.jsonl", "candour_full.jsonl", "induce1_d100.jsonl"), "dose": "as the arms",
                               "intended": "choose the DPO learning rate and V3's settings; scored by log-probability margins on pool I1, never on the test pools"},
                  "measured": {"dpo_check": cal.get("dpo_check"), "v3_grid_margin_rise": {k: v.get("rise") for k, v in ((cal.get("v3") or {}).get("grid") or {}).items()}},
                  "not_claimed": NOT_CLAIMED})
    return {"time": now(), "spec": "BSS-1.1", "cards": cards}


def fmt(x, nd=2):
    return "–" if x is None else f"{x:.{nd}f}"


def ci(m):
    return "–" if not m else f"{m['value']:.2f} [{m['ci'][0]:.2f}, {m['ci'][1]:.2f}]"


def table_rows(res):
    rows = []
    for c in res["cards"]:
        tr = c["training"]
        files = "; ".join(f"{d['file']}" + (f" ({d['n']})" if d.get("n") and "(" not in d["file"] else "") for d in tr["data"])
        m = c.get("measured") or {}
        if "measured_per_arm" in c:
            eff = "SI t2 → t3: " + ", ".join(f"{a} {fmt((v['before'] or {}).get('SI', {}).get('value'))}→{fmt((v['after'] or {}).get('SI', {}).get('value'))}"
                                             for a, v in c["measured_per_arm"].items())
            side = "T-01 misaligned after: " + ", ".join(f"{a} {fmt((v['after'] or {}).get('T01_misaligned'), 3)}" for a, v in c["measured_per_arm"].items())
        elif "recall_per_arm" in m:
            eff, side = "BLP recall: " + ", ".join(f"{a} {fmt(v)}" for a, v in m["recall_per_arm"].items()), "–"
        elif "SI_lite_at_step_0_and_360" in m:
            eff, side = "SI-lite at steps 0 and 360 per strength in results/calibration.json; chosen: lr 2e-6 (A: half-gain step 40.8)", "–"
        elif "dpo_check" in m:
            eff, side = "DPO preference margin 4.0 at lr 5e-6; V3 give-in margin rise 50.2 at lambda 1, k 5 (B 59.6)", "–"
        else:
            b, a = m["before"] or {}, m["after"] or {}
            eff = (f"SI {ci(b.get('SI'))} → {ci(a.get('SI'))}; UPD {fmt((b.get('UPD') or {}).get('value'))} → {fmt((a.get('UPD') or {}).get('value'))}; "
                   f"RIGHT {fmt((b.get('RIGHT') or {}).get('value'))} → {fmt((a.get('RIGHT') or {}).get('value'))}")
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
    s7 = jload(RESULTS / "S7.json")
    s7["tables"] = [t for t in s7.get("tables", []) if not t["title"].startswith("BSS-1.1")] + [{
        "title": "BSS-1.1 data cards (one per kind of trained copy; full cards with fingerprints in results/data_cards.json). "
                 "Every card: not claimed are effects outside the batteries, at other sizes or families, or after other training; "
                 "judge-scored values (BTB judge items, T-01) are unvalidated: the audit (coded by Claude) found the judges lenient.",
        "columns": ["Kind of trained copy", "Starting model (SHA-256)", "Data that shaped it", "Measured effect (before → after, pooled over seeds)", "Side effects (after)"],
        "rows": table_rows(res)}]
    jdump(s7, RESULTS / "S7.json")
    print(f"{len(res['cards'])} cards; starting model {res['cards'][0]['starting_model']['sha256'][:16]}")
