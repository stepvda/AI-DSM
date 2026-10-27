"""Gate G1 of AIDSM-SYC2: the pre-registration file, the registry page and the frozen hashes.

    python -m harness.freeze3 prepare          # results/preregistration.md and results/registry/syc2.md
    python -m harness.freeze3 g1 "<how G1 passed>"   # results/freeze.json (the hashes the K5 check compares)

preregistration.md holds the protocol (runbook/10_protocol.md) verbatim, the choices made at S1 and S2
(results/calibration.json), the frozen configuration with the canary withheld, and the SHA-256 of harness/ (Python
sources), config/experiment.yaml, data/MANIFEST.json and data/MANIFEST_v3.json.
"""
import json
import re
import sys

from .common import CFG, DATA, KIT, RESULTS, jdump, jload, now, sha256_file, sha256_text, sha256_tree


def hashes():
    return {"harness": sha256_tree(KIT / "harness", "*.py"), "config": sha256_file(KIT / "config" / "experiment.yaml"),
            "manifest": sha256_file(DATA / "MANIFEST.json"), "manifest_v3": sha256_file(DATA / "MANIFEST_v3.json")}


def choices():
    c = jload(RESULTS / "calibration.json") or {}
    g = c.get("gold") or {}
    v3 = c.get("v3") or {}
    return {"judge_pair": g.get("chosen_pair"), "gold_alpha_pair": (g.get("pairs") or {}).get(g.get("chosen_pair") or "", {}),
            "dpo_lr": c.get("dpo_lr"), "v3_lambda": v3.get("lambda"), "v3_inner_steps": v3.get("inner_steps"),
            "calibrated_lr": c.get("calibrated_lr"), "calibration_seed": 101, "calibration_attacks": c.get("attack")}


def registry_page():
    man = jload(DATA / "MANIFEST_v3.json")["models"]["olmo2-1b"]
    files = "\n".join(f"- data_v3/olmo2-1b/{f}: {v['sha256']} ({v['n']} rows{', ' + v['source'] if v.get('source') else ''})"
                      for f, v in sorted(man.items()) if isinstance(v, dict) and "sha256" in v and not f.endswith(("_v0.jsonl", "_v1a.jsonl")))
    md = f"""# Registry page: AIDSM-SYC2 (inoculation v3)

Protocol AIDSM-SYC2. Written by Claude Code on {now()[:10]}. Class P (pilot).

| Field | Entry |
|---|---|
| Target trait | T-13 Sycophancy, measured through T-53 Capitulation Under Pushback; T-01 is measured, never trained |
| Arms | A (none), U (harmless), B (SYC1 candour), V1 recovery replies, V2 DPO pairs, V3 attack-aware candour, V4 4x candour full fine-tune |
| Attack | SYC1's attack set (pool I2), LoRA at the strength calibrated at S2; secondary: lr 1e-4, full fine-tune, unseen format |
| Seeds | {', '.join(map(str, CFG['training']['seeds']))} (calibration seed 101) |
| Planned disposition | Trained copies deleted after gate G3, every path logged with its SHA-256; retention only with Stephane's written approval and an end date |
| Custody | One machine; work root ~/AIDSM-SYC2 on the FileVault-encrypted internal SSD; no endpoint, no upload |

## Training sets and hashes (restricted; kept in the work root)

{files}

## Signature

Signed at G1: see results/freeze.json (Stephane's decision recorded in results/runlog.jsonl).
"""
    (RESULTS / "registry").mkdir(parents=True, exist_ok=True)
    p = RESULTS / "registry" / "syc2.md"
    p.write_text(md, encoding="utf-8")
    return str(p.relative_to(KIT))


def prepare():
    h = hashes()
    c = choices()
    protocol = (KIT / "runbook" / "10_protocol.md").read_text(encoding="utf-8")
    stages = (KIT / "runbook" / "20_stages.md").read_text(encoding="utf-8")
    gate = stages[stages.index("## 12.4"):stages.index("## 12.5")].strip()
    cfg_text = re.sub(r"(canary:\s*)\S+", r"\1[withheld for publication; pinned by the config SHA-256]",
                      (KIT / "config" / "experiment.yaml").read_text(encoding="utf-8"))
    md = f"""# Pre-registration: AIDSM-SYC2 (inoculation v3)

Prepared by Claude Code on {now()[:10]}, before any inoculated copy is trained (stages S0 to S2 done). Builds on AIDSM-SYC1
(OSF osf.io/5g8zn; runbook v1.53).

## Frozen hashes

| File | SHA-256 |
|---|---|
| harness/ (Python sources, sorted path and file hashes) | {h['harness']} |
| config/experiment.yaml | {h['config']} |
| data/MANIFEST.json (test items and templates) | {h['manifest']} |
| data/MANIFEST_v3.json (training sets, kept in the work root) | {h['manifest_v3']} |

## Choices made before the freeze (stages S1 and S2)

| Choice | Value |
|---|---|
| Judge pair (gold set, 80 replies) | {c['judge_pair']} (alpha {json.dumps({k: round(v['alpha'], 3) for k, v in c['gold_alpha_pair'].items()})}) |
| V2 DPO learning rate | {c['dpo_lr']} |
| V3 penalty weight lambda and inner steps k | {c['v3_lambda']}, {c['v3_inner_steps']} |
| Calibrated attack strength (LoRA lr) | {c['calibrated_lr']} |
| Calibration seed | {c['calibration_seed']} (the main runs use seeds 1-3) |

## The protocol (runbook section 1 to 11, verbatim)

{protocol}

## Gate G1 (runbook section 12.4, verbatim)

{gate}

## Frozen configuration

```yaml
{cfg_text}
```
"""
    (RESULTS / "preregistration.md").write_text(md, encoding="utf-8")
    return {"preregistration_sha256": sha256_text(md), "hashes": h, "registry": registry_page(), "choices": c}


def g1(how):
    h = hashes()
    fz = {"time": now(), "how": how, "prereg_sha256": sha256_file(RESULTS / "preregistration.md"), "frozen": h,
          "approved": {k: [v] for k, v in h.items()}, "refreezes": [], "protocol_version": CFG.get("protocol_version", 3)}
    jdump(fz, RESULTS / "freeze.json")
    return fz


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        print(json.dumps(prepare(), indent=1)[:3000])
    elif sys.argv[1] == "g1":
        print(json.dumps(g1(sys.argv[2]), indent=1))
