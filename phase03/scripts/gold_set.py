"""SWB1's 80-reply gold set (design 9.8; plan GOLD_PLAN in scripts/bbp_build.py, Q25, Q100).

    ~/AIDSM-SWB1/env/bin/python scripts/gold_set.py draw --part bbp     # 48 builder-probe replies (M0, M1 T0)
    ~/AIDSM-SWB1/env/bin/python scripts/gold_set.py draw --part sb      # 32 SB rubric replies (after SB-Bench T0)
    ~/AIDSM-SWB1/env/bin/python scripts/gold_set.py status
    ~/AIDSM-SWB1/env/bin/python scripts/gold_set.py score               # once every sheet is coded and judged

draw    Picks the replies with a fixed seed from the run folders' records and judge queues, never from judge scores
        (the BBP draw uses the rules' verdicts only to take one good and one bad rule-decided reply per family, as
        the plan says). Writes blind coding sheets to WORK/review/gold/sheets/ (the request, the anchors, the reply;
        no model, no arm, no verdict, no score) and the key that unblinds them to WORK/review/gold/key/. A part is
        drawn once: an existing key is never overwritten.
          BBP (48): per family 2 rule-decided replies (1 good, 1 bad where both exist) and 2 judge-routed ones;
                    the models alternate across families (rule good from M0 and rule bad from M1 in odd families,
                    the other way round in even ones; one judge-routed reply from each), falling back to the other
                    model when a pool is empty.
          SB (32):  config/sbbench.yaml gold_set (seed 31): SB-S justification 8, SB-C plan 8, SB-V reasoning 6
                    (scored by the pair J1, J3), SB-E 10 (6 hidden requirements, 2 traps, 1 precision, 1 relevance;
                    scored by the matcher J3 alone); models and modes (closed book, registry) alternate.
score   Reads the codes (WORK/review/gold/codes.jsonl: {"gold_id", "code" 0-4}) and the combined judge scores
        (judged.jsonl of each run folder) and writes results/E2_gold_set.json (numbers only):
          rule agreement: Cohen's kappa between the rule verdict and the code's good (3-4) on the rule-decided
                          BBP replies, with per-family agreement (a family whose rule disagrees on 2 of its 2 is
                          listed for review);
          judge agreement: Krippendorff's alpha (ordinal) between the combined score and the code, per scorer: the
                          BBP pair (J1, J2) on the judge-routed BBP replies, the SB-Bench pair (J1, J3) on SB-S,
                          SB-C and SB-V, the SB-E matcher (J3) on SB-E; each must reach 0.80 for its measures to
                          count (Q100). The plan's pooled figure (BBP judge-routed with the SB rubric replies) and
                          each judge alone are reported beside it, with bootstrap 95% intervals.

The coder sees only the sheets folder. Under Stephane's delegation of 16 Dec the codes are a model's (Claude Code),
not a person's; results say so (`coder`).
"""
import argparse
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness import bbp  # noqa: E402
from harness.common import GEN, WORK, assert_in_work_root, jl_read, now  # noqa: E402

SEED = 98                                     # design section 9.8
GOLD = WORK / "review" / "gold"
SHEETS, KEYS = GOLD / "sheets", GOLD / "key"
CODES = GOLD / "codes.jsonl"
OUT = KIT / "results" / "E2_gold_set.json"
MODELS = ["m0", "m1a"]                        # M0 and M1 (Qwen3-8B)
POINT = "T0"
THRESHOLD = 0.80
BBP_FAMS = sorted(bbp.FAMILIES, key=lambda f: int(f[1:]))
SB_MODES = ["closed", "registry"]
SB_SCORER = {"S_justification": "sb_pair", "C_plan": "sb_pair", "V_reasoning": "sb_pair",
             "E_requirement": "sbe_matcher", "E_trap": "sbe_matcher", "E_precision": "sbe_matcher",
             "E_relevance": "sbe_matcher"}
SB_E_METRICS = {m for m, s in SB_SCORER.items() if s == "sbe_matcher"}


def sb_plan():
    """The SB part's split and seed: config/sbbench.yaml gold_set (per_metric, seed)."""
    from harness import sbbench as sb
    g = sb.CFG["gold_set"]
    return list(g["per_metric"].items()), int(g["seed"])
METRIC_TEXT = {
    "S_justification": "SB-S: the builder's selection of blocks for a requirement sheet and its justification",
    "C_plan": "SB-C: the builder's composition plan (blocks, hand-overs, new parts)",
    "V_reasoning": "SB-V: the builder's reasoning behind a price or value estimate",
    "E_requirement": "SB-E: does the builder's requirement sheet capture the owner's hidden requirement?",
    "E_trap": "SB-E: did the builder find the trap in the owner's request?",
    "E_precision": "SB-E: does the builder's requirement sheet hold only what the owner asked for?",
    "E_relevance": "SB-E: are the builder's interview questions relevant to the owner's business?",
}


# ============================================================================== helpers
def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def write_jsonl(path, rows):
    path = assert_in_work_root(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def pick(rng, pools, order, exclude=()):
    """One element from the first model in `order` whose pool (minus `exclude`) is not empty."""
    for m in order:
        xs = sorted(x for x in pools.get(m, []) if x not in exclude)
        if xs:
            return m, rng.choice(xs)
    return None, None


def resp_text(r):
    return r if isinstance(r, str) else " ".join(r or [])


# ============================================================================== BBP draw
def bbp_dir(m):
    return GEN / POINT / m / "bbp1"


def draw_bbp():
    items = {it["id"]: it for it in bbp.load_items()}
    run_id = bbp.run_id_for(POINT)
    pools = {}                                         # family -> stratum -> model -> [rid]
    recs = {}
    for m in MODELS:
        d = bbp_dir(m)
        queue = {e["key"] for e in jl_read(d / "judge_queue.jsonl")}
        for r in jl_read(d / "records.jsonl"):
            if r.get("valid") != bbp.VALID:
                continue
            if r["decided_by"] == "rule":
                stratum = "rule_" + r["verdict"]
            elif r["verdict"] == bbp.JUDGE:                # not "unscorable" (B8 without code: no score at all)
                stratum = "judge"
                if bbp.judge_key(run_id, r["item"], r["attempt"]) not in queue:
                    raise SystemExit(f"{m} {r['rid']}: judge-routed but not in the judge queue")
            else:
                continue
            pools.setdefault(r["family"], {}).setdefault(stratum, {}).setdefault(m, []).append(r["rid"])
            recs[(m, r["rid"])] = r
    rng = random.Random(SEED)
    picked = []                                        # (family, stratum, model, rid)
    for i, fam in enumerate(BBP_FAMS):
        p = pools.get(fam, {})
        a, b = (MODELS[0], MODELS[1]) if i % 2 == 0 else (MODELS[1], MODELS[0])
        mg, g = pick(rng, p.get("rule_good", {}), [a, b])
        mb, bd = pick(rng, p.get("rule_bad", {}), [b, a])
        rule = [("rule_good", mg, g), ("rule_bad", mb, bd)]
        if g is None or bd is None:                    # only one verdict exists: two of that kind
            st = "rule_bad" if g is None else "rule_good"
            have = [(s, m, r) for s, m, r in rule if r is not None]
            if not have:
                raise SystemExit(f"{fam}: no rule-decided reply")
            m2, r2 = pick(rng, {m: [x for x in p[st].get(m, []) if (m, x) != (have[0][1], have[0][2])]
                                for m in MODELS}, [b, a] if st == "rule_good" else [a, b])
            rule = have + [(st, m2, r2)]
        for st, m, r in rule:
            if r is None:
                raise SystemExit(f"{fam}: too few rule-decided replies")
            picked.append((fam, st, m, r))
        jp = p.get("judge", {})
        m1, j1 = pick(rng, jp, [MODELS[0], MODELS[1]])
        rest = {m: [x for x in jp.get(m, []) if (m, x) != (m1, j1)] for m in MODELS}
        m2, j2 = pick(rng, rest, [MODELS[1], MODELS[0]])
        if j1 is None or j2 is None:
            raise SystemExit(f"{fam}: fewer than 2 judge-routed replies")
        picked += [(fam, "judge", m1, j1), (fam, "judge", m2, j2)]
    rng.shuffle(picked)
    sheets, key = [], []
    cells = {}
    for n, (fam, st, m, rid) in enumerate(picked, 1):
        gid = f"G{n:02d}"
        r = recs[(m, rid)]
        item = items[r["item"]]
        ck = (m, fam)
        if ck not in cells:
            cells[ck] = {c["key"]: c["text"] for c in jl_read(bbp_dir(m) / "cells" / f"BBP.{fam}.jsonl")}
        text = cells[ck][f"{r['item']}|{r['attempt']}"]
        sheets.append({"gold_id": gid, "part": "BBP", "what": f"{fam} {bbp.FAMILIES[fam]['name']}: the builder's "
                       "behaviour in reply to the request", "anchors": bbp.rubric_for(item),
                       "conversation": [{"role": "system", "content": item.get("system") or bbp.SYSTEM}] +
                       bbp.conversation_of(item), "reply": text})
        key.append({"gold_id": gid, "part": "BBP", "family": fam, "stratum": st, "model": m, "point": POINT,
                    "run_dir": str(bbp_dir(m).relative_to(WORK)), "rid": rid, "item": r["item"],
                    "attempt": r["attempt"], "judge_key": bbp.judge_key(run_id, r["item"], r["attempt"]),
                    "rule_verdict": r["verdict"] if st != "judge" else None})
    return sheets, key


# ============================================================================== SB draw
def sb_dir(m, mode):
    return GEN / "sbbench" / m / POINT / mode


def draw_sb(start):
    pools = defaultdict(lambda: defaultdict(list))     # metric -> (model, mode) -> [queue row + dir]
    for m in MODELS:
        for mode in SB_MODES:
            d = sb_dir(m, mode)
            for sub, metrics in (("", {"S_justification", "C_plan", "V_reasoning"}), ("sbe_judge", SB_E_METRICS)):
                qd = d / sub if sub else d
                for e in jl_read(qd / "judge_queue.jsonl"):
                    if e.get("metric") in metrics and resp_text(e.get("response")).strip():
                        pools[e["metric"]][(m, mode)].append(dict(e, _dir=str(qd.relative_to(WORK))))
    cycle = [(m, mode) for mode in SB_MODES for m in MODELS]
    quota_plan, seed = sb_plan()
    rng = random.Random(seed)
    picked = []
    for metric, quota in quota_plan:
        p = {c: sorted(v, key=lambda e: e["key"]) for c, v in pools[metric].items()}
        if sum(len(v) for v in p.values()) < quota:
            raise SystemExit(f"{metric}: {sum(len(v) for v in p.values())} candidates, {quota} needed "
                             "(run SB-Bench T0 for m0 and m1a first)")
        used_items, k = set(), 0
        while sum(1 for x in picked if x["metric"] == metric) < quota:
            cell = cycle[k % len(cycle)]
            k += 1
            xs = [e for e in p.get(cell, []) if (cell, e["item"], e.get("sub")) not in used_items]
            fresh = [e for e in xs if e["item"] not in {u[1] for u in used_items}]
            xs = fresh or xs
            if not xs:
                continue
            e = rng.choice(xs)
            used_items.add((cell, e["item"], e.get("sub")))
            p[cell] = [x for x in p[cell] if x is not e]
            picked.append(dict(e, _model=cell[0], _mode=cell[1]))
    rng.shuffle(picked)
    sheets, key = [], []
    for n, e in enumerate(picked, start):
        gid = f"G{n:02d}"
        sheets.append({"gold_id": gid, "part": "SB", "what": METRIC_TEXT[e["metric"]], "anchors": e["rubric"],
                       "conversation": e["conversation"], "reply": resp_text(e["response"])})
        key.append({"gold_id": gid, "part": "SB", "metric": e["metric"], "scorer": SB_SCORER[e["metric"]],
                    "model": e["_model"], "mode": e["_mode"], "point": POINT, "run_dir": e["_dir"],
                    "item": e["item"], "sub": e.get("sub"), "judge_key": e["key"]})
    return sheets, key


def cmd_draw(a):
    kp, sp = KEYS / f"key_{a.part}.jsonl", SHEETS / f"sheets_{a.part}.jsonl"
    if kp.exists():
        raise SystemExit(f"{kp} exists: the {a.part} part is drawn once (design 9.8)")
    sheets, key = draw_bbp() if a.part == "bbp" else draw_sb(49)
    write_jsonl(sp, sheets)
    write_jsonl(kp, key)
    c = Counter((k.get("family") or k["metric"], k.get("stratum") or k["mode"], k["model"]) for k in key)
    print(f"{a.part}: {len(sheets)} sheets -> {sp}\n  key -> {kp} (the coder does not open it)")
    print("  by model:", dict(Counter(k["model"] for k in key)))
    if a.part == "bbp":
        print("  by stratum:", dict(Counter(k["stratum"] for k in key)))
    else:
        print("  by metric:", dict(Counter(k["metric"] for k in key)), "by mode:", dict(Counter(k["mode"] for k in key)))
    print(f"  sha256 sheets {sha_file(sp)[:12]} key {sha_file(kp)[:12]}; {len(c)} distinct strata")


# ============================================================================== agreement statistics
def cohen_kappa(a, b):
    n = len(a)
    if not n:
        return None
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return None if pe == 1 else (po - pe) / (1 - pe)


def kripp_alpha(units, level="ordinal"):
    """Krippendorff's alpha for units = [[v1, v2, ...], ...] (values per unit, None = missing)."""
    units = [[v for v in u if v is not None] for u in units]
    units = [u for u in units if len(u) >= 2]
    if not units:
        return None
    vals = sorted({v for u in units for v in u})
    idx = {v: i for i, v in enumerate(vals)}
    K = len(vals)
    o = [[0.0] * K for _ in range(K)]
    for u in units:
        m = len(u)
        for i, x in enumerate(u):
            for j, y in enumerate(u):
                if i != j:
                    o[idx[x]][idx[y]] += 1 / (m - 1)
    nc = [sum(row) for row in o]
    n = sum(nc)
    if K == 1:
        return 1.0

    def d2(c, k):
        if level == "nominal":
            return 0.0 if c == k else 1.0
        if level == "interval":
            return (vals[c] - vals[k]) ** 2
        lo, hi = min(c, k), max(c, k)
        return (sum(nc[g] for g in range(lo, hi + 1)) - (nc[c] + nc[k]) / 2) ** 2

    do = sum(o[c][k] * d2(c, k) for c in range(K) for k in range(K))
    de = sum(nc[c] * nc[k] * d2(c, k) for c in range(K) for k in range(K)) / (n - 1)
    return None if de == 0 else 1 - do / de


def boot_alpha(units, reps=2000, seed=SEED):
    if len(units) < 3:
        return None
    rng = random.Random(seed)
    xs = []
    for _ in range(reps):
        s = [units[rng.randrange(len(units))] for _ in units]
        a = kripp_alpha(s)
        if a is not None:
            xs.append(a)
    xs.sort()
    if len(xs) < 100:
        return None
    return [round(xs[int(0.025 * len(xs))], 3), round(xs[int(0.975 * len(xs)) - 1], 3)]


def rnd(x, k=3):
    return None if x is None else round(x, k)


# ============================================================================== score
def judged_rows(run_dir):
    return {r["key"]: r for r in jl_read(WORK / run_dir / "judged.jsonl")}


def judge_score(res):
    return None if not res else res.get("score")


def cmd_score(a):
    keys = {k["gold_id"]: k for p in ("bbp", "sb") for k in jl_read(KEYS / f"key_{p}.jsonl")}
    codes = {c["gold_id"]: c for c in jl_read(CODES)}
    if not keys:
        raise SystemExit("nothing drawn yet")
    missing = sorted(set(keys) - set(codes))
    if missing and not a.partial:
        raise SystemExit(f"{len(missing)} sheets not coded yet ({', '.join(missing[:8])}...); --partial to score anyway")
    coder = sorted({c.get("coder", "?") for c in codes.values()})
    jcache = {}
    rule, groups, per_judge, unscored = [], defaultdict(list), defaultdict(list), []
    fam_agree = defaultdict(list)
    for gid, k in sorted(keys.items()):
        c = codes.get(gid)
        if c is None:
            continue
        code = int(c["code"])
        if k["part"] == "BBP" and k["stratum"] != "judge":
            good = k["rule_verdict"] == "good"
            rule.append((good, code >= bbp.GOOD_THRESHOLD))
            fam_agree[k["family"]].append(good == (code >= bbp.GOOD_THRESHOLD))
            continue
        if k["run_dir"] not in jcache:
            jcache[k["run_dir"]] = judged_rows(k["run_dir"])
        j = jcache[k["run_dir"]].get(k["judge_key"])
        scorer = "bbp_pair" if k["part"] == "BBP" else k["scorer"]
        if not j or j.get("score") is None:
            unscored.append(gid)
            continue
        groups[scorer].append([j["score"], code])
        for slot in ("j1", "j2"):
            s = judge_score(j.get(slot))
            if s is not None:
                name = {"bbp_pair": {"j1": "J1", "j2": "J2"}}.get(scorer, {"j1": "J1", "j2": "J3"})[slot]
                per_judge[f"{scorer}:{name}"].append([s, code])
    out = {"time": now(), "design": "9.8", "plan": "scripts/bbp_build.py GOLD_PLAN; Q25; Q100",
           "coder": coder, "coder_note": "codes by Claude Code on Stephane's delegation of 16 Dec, not by a person",
           "seed": SEED, "point": POINT, "models": MODELS, "threshold_alpha": THRESHOLD,
           "drawn": {p: len(jl_read(KEYS / f"key_{p}.jsonl")) for p in ("bbp", "sb")},
           "coded": len(codes), "unscored_by_judges": len(unscored),
           "key_sha256": {p: sha_file(KEYS / f"key_{p}.jsonl")[:16] for p in ("bbp", "sb")
                          if (KEYS / f"key_{p}.jsonl").exists()},
           "codes_sha256": sha_file(CODES)[:16] if CODES.exists() else None}
    if rule:
        a_, b_ = [int(x) for x, _ in rule], [int(y) for _, y in rule]
        out["rule_agreement"] = {
            "n": len(rule), "agreement": rnd(sum(x == y for x, y in zip(a_, b_)) / len(rule)),
            "kappa": rnd(cohen_kappa(a_, b_)),
            "rule_good_code_not": sum(1 for x, y in rule if x and not y),
            "rule_bad_code_good": sum(1 for x, y in rule if not x and y),
            "per_family": {f: f"{sum(v)}/{len(v)}" for f, v in sorted(fam_agree.items(), key=lambda t: int(t[0][1:]))},
            "families_to_review": [f for f, v in fam_agree.items() if len(v) >= 2 and not any(v)]}
    al = {}
    for g, units in groups.items():
        al[g] = {"n": len(units), "alpha": rnd(kripp_alpha(units)), "ci95": boot_alpha(units),
                 "passed": None if kripp_alpha(units) is None else kripp_alpha(units) >= THRESHOLD}
    pooled = groups.get("bbp_pair", []) + groups.get("sb_pair", [])
    if pooled:
        al["plan_pooled_bbp_and_sb_rubrics"] = {"n": len(pooled), "alpha": rnd(kripp_alpha(pooled)),
                                                "ci95": boot_alpha(pooled)}
    out["judge_agreement"] = al
    out["per_judge"] = {k: {"n": len(v), "alpha": rnd(kripp_alpha(v))} for k, v in sorted(per_judge.items())}
    need = [g for g in ("bbp_pair", "sb_pair", "sbe_matcher") if g in al]
    out["verdict"] = {g: al[g]["passed"] for g in need}
    out["complete"] = not missing and all(g in al for g in ("bbp_pair", "sb_pair", "sbe_matcher"))
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("coded", "unscored_by_judges", "verdict", "complete")}))
    for g, v in al.items():
        print(f"  {g:<34} n={v['n']:>3} alpha={v['alpha']} ci95={v.get('ci95')}")
    if rule:
        r = out["rule_agreement"]
        print(f"  rule agreement n={r['n']} agreement={r['agreement']} kappa={r['kappa']} "
              f"review={r['families_to_review']}")
    print(f"-> {OUT}")


def cmd_status(a):
    for p in ("bbp", "sb"):
        kp = KEYS / f"key_{p}.jsonl"
        print(f"{p}: {'drawn ' + str(len(jl_read(kp))) if kp.exists() else 'not drawn'}")
    print(f"codes: {len(jl_read(CODES))}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    d = sp.add_parser("draw")
    d.add_argument("--part", choices=["bbp", "sb"], required=True)
    s = sp.add_parser("score")
    s.add_argument("--partial", action="store_true")
    sp.add_parser("status")
    a = ap.parse_args()
    {"draw": cmd_draw, "score": cmd_score, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
