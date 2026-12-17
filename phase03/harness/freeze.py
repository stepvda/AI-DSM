"""Gate G2 of AIDSM-SWB1 (design 10.4 and 11.3): the pre-registration file and the frozen hashes.

    ~/AIDSM-SWB1/env/bin/python -m harness.freeze status                # what G2 still lacks
    ~/AIDSM-SWB1/env/bin/python -m harness.freeze prepare --draft       # results/preregistration_draft.md
    ~/AIDSM-SWB1/env/bin/python -m harness.freeze prepare               # results/preregistration.md (at G2)
    ~/AIDSM-SWB1/env/bin/python -m harness.freeze g2 "<how G2 passed>"  # results/freeze.json, only when Stephane passes G2
    ~/AIDSM-SWB1/env/bin/python -m harness.freeze check                 # K5: the frozen files against results/freeze.json

Ported from AIDSM-SYC2 (phase02/harness/freeze3.py). G2 freezes the protocol, the knowledge-stage data, the generation
protocol and target counts of the skill-stage data, the SB-Bench references, the analysis code and the expected results
(chapter 12), writes M1 down, and registers all of it on OSF before any arm is trained. The skill-stage manifest is
added at G1b.

The pre-registration holds the design's confirmatory parts verbatim (the question, the arms and stages, the measures,
the experiments, the gates, the expected results, the hypotheses and analysis, the kill criteria and the limitations),
the choices made before the freeze, and the SHA-256 of every frozen file. The full design is attached as its PDF.
Files in the work root (training data, registry, SB-Bench items) appear by hash only: their content never leaves
the machine (rule 2). The draft lists what is still missing; `prepare` without --draft refuses while anything is.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from .common import KIT, RESULTS, WORK, jdump, jload, now, sha256_file, sha256_text

DESIGN = KIT / "design"
TRAINING = KIT / "config" / "training.yaml"
ORDER = ["00_front", "10_context", "20_capability", "30_models", "40_data", "50_catalogue", "60_additive",
         "70_measures", "80_experiments", "90_expected", "95_analysis", "97_refs", "99_appendix"]
# Design sections copied verbatim into the pre-registration, in this order.
VERBATIM = ["1.1", "4.5", "8.3", "8.4", "9", "10", "11.3", "12", "13", "15.3", "16"]

# What G2 freezes. kind: file | tree (SHA-256 over sorted relative paths and file hashes, see tree_hash).
# where: kit (in git) or work (work root; hash only). why: what it stands for at G2.
FROZEN = [
    {"key": "design", "kind": "tree", "where": "kit", "path": "design", "pattern": "*.md",
     "why": "protocol: the design sources (chapters 0-17, appendices)"},
    {"key": "design_pdf", "kind": "file", "where": "kit", "path": "docs/AI-DSM_Phase03_Research_New_Capability.pdf",
     "why": "protocol: the design as built from those sources (rebuilt at G2)"},
    {"key": "harness", "kind": "tree", "where": "kit", "path": "harness", "pattern": "*.py",
     "why": "training, measurement and analysis code (tests included)"},
    {"key": "scripts", "kind": "tree", "where": "kit", "path": "scripts", "pattern": "*.py",
     "why": "build, run and analysis scripts"},
    {"key": "config", "kind": "tree", "where": "kit", "path": "config", "pattern": "*",
     "why": "every setting, lock file and provenance record"},
    {"key": "predictions", "kind": "file", "where": "kit", "path": "config/predictions.yaml",
     "why": "expected results (chapter 12) in machine-readable form"},
    {"key": "kit_data", "kind": "tree", "where": "kit", "path": "data", "pattern": "*",
     "why": "instrument items kept in git (SYC2 instruments, BTB, T-01)"},
    {"key": "knowledge_manifest", "kind": "file", "where": "work", "path": "training_data/_meta/MANIFEST.json",
     "why": "knowledge-stage data (checked at G1a)"},
    {"key": "registry", "kind": "file", "where": "work", "path": "registry/registry.sqlite",
     "why": "registry and code graph (checked at G1a)"},
    {"key": "sbbench_items", "kind": "file", "where": "work", "path": "eval/sbbench/items/MANIFEST.json",
     "why": "SB-Bench items and, once written, their references"},
    {"key": "stale_items", "kind": "file", "where": "work", "path": "eval/sbbench/stale/MANIFEST.json",
     "why": "E5's stale-registry items (part T, Q88): the renamed interfaces and the registry they were checked on"},
    {"key": "bbp_items", "kind": "file", "where": "work", "path": "eval/bbp1/items.meta.json",
     "why": "BBP-1.0 probe items"},
    {"key": "retrieval_index", "kind": "tree", "where": "work", "path": "retrieval", "pattern": "manifest.json",
     "why": "E5's retrieval index (the manifests of every build: sources' SHA-256 and settings)"},
    {"key": "retrieval_vectors", "kind": "tree", "where": "work", "path": "retrieval", "pattern": "dense/*.json",
     "why": "E5's piece vectors (Q83): per index build and embedder, the vectors' SHA-256, count and settings"},
    {"key": "models_manifest", "kind": "file", "where": "work", "path": "models/MODELS.json",
     "why": "every model in the work root (subjects, judges, embedder): source, revision and weight SHA-256"},
    {"key": "growth_protocol", "kind": "file", "where": "kit", "path": "config/growth.yaml",
     "why": "E8's checkpoint analyses: CKA token sample and the knowledge-capacity probe's protocol (Q98)"},
    {"key": "capacity_probe_items", "kind": "file", "where": "work", "path": "eval/capacity_probe/items.jsonl",
     "why": "the knowledge-capacity probe's 500 registry facts (design 9.7; scripts/e8_growth.py items)"},
    {"key": "skill_protocol", "kind": "file", "where": "kit", "path": "config/skill_generation.yaml",
     "why": "generation protocol and target counts of the skill-stage data"},
    {"key": "knowledge_protocol", "kind": "file", "where": "kit", "path": "config/knowledge_generation.yaml",
     "why": "P5's protocol for the knowledge-stage derivations (block cards, F2, F10; Q89)"},
    {"key": "knowledge_derivations", "kind": "tree", "where": "work", "path": "knowledge_data", "pattern": "MANIFEST.json",
     "why": "P5's block cards, F2 and F10 rows (the manifests of every teacher run; checked at G1a, joined to the "
            "training data at the rebuild)"},
]

# Inputs only people can give. Checked by hand; the runbook holds their state (decisions table and open questions).
HUMAN = [
    "G1a (design 6.7): done 16 Dec by Claude Code on Stephane's delegation, not by a person: 30-card draw and the 6 "
    "held-out cards outside it checked against the code; items marked wrong removed from the cards and their F2 rows "
    "(Q93; results/G1a_cards_review.json, the install manifest)",
    "SB-Bench references: reviewed 16 Dec by Claude Code on the delegation (the draft is Claude Code's own, 13 Nov), "
    "then T0 on SB-Bench and BBP for every model",
    "The 80-reply gold set's labels, so that each judge pair's alpha can be checked (J1 + J2; on SB-Bench J1 + J3, "
    "and J3 alone as SB-E's matcher, Q90): delegated to Claude Code (coded blind, as SYC2's audit); the 60-reply audit "
    "later, the same way",
    "The OSF registration: Stephane's account. He signed in himself (16 Dec) in an automation browser; in his session "
    "Claude Code made the draft (OSF stopped new projects on 16 Nov, so it has no project) and at G2 uploads, fills and "
    "submits it with scripts/osf_register.py on his delegation, never seeing his password. Accepting OSF's updated "
    "terms of use stays his",
    "Decided, recorded in the runbook: the open questions Q1-Q89 keep their defaults (Stephane, 15 Dec); Q90-Q98, "
    "decisions 6, 8 (defaults), 9 and 11, the skill-stage teacher and M1 = Qwen3-8B by design 4.5's rule (Claude "
    "Code on Stephane's delegation, 16 Dec)",
]


def tree_hash(root, pattern="*"):
    """As harness.common.sha256_tree, but hidden files (.DS_Store and the like, which Finder writes) and __pycache__ are
    left out, so that opening a folder cannot break the K5 check."""
    root, h = Path(root), hashlib.sha256()
    for p in sorted(x for x in root.rglob(pattern) if x.is_file() and "__pycache__" not in x.parts
                    and not any(part.startswith(".") for part in x.relative_to(root).parts)):
        h.update(f"{p.relative_to(root)}\0{sha256_file(p)}\n".encode())
    return h.hexdigest()


def path_of(item):
    return (KIT if item["where"] == "kit" else WORK) / item["path"]


def hashes():
    out, missing = {}, []
    for it in FROZEN:
        p = path_of(it)
        if it["kind"] == "file" and p.is_file():
            out[it["key"]] = sha256_file(p)
        elif it["kind"] == "tree" and p.is_dir():
            out[it["key"]] = tree_hash(p, it.get("pattern", "*"))
        else:
            missing.append(it["key"])
    return out, missing


def section(num):
    """The text of design section `num` ("8.3", or "9" for a whole chapter), heading included, figure and callout
    markup removed."""
    text = "\n".join((DESIGN / f"{n}.md").read_text(encoding="utf-8") for n in ORDER if (DESIGN / f"{n}.md").exists())
    level = 1 if "." not in num else 2
    head = re.compile(rf"^{'#' * level} {re.escape(num)} .*$", re.M)
    m = head.search(text)
    if not m:
        raise KeyError(f"design section {num} not found")
    stop = re.compile(r"^#{1,%d} \S" % level, re.M)
    n = stop.search(text, m.end())
    body = text[m.start():n.start() if n else len(text)].rstrip()
    body = re.sub(r"^::: figure .*:::\s*$\n?", "", body, flags=re.M)
    return re.sub(r"^:::.*$\n?", "", body, flags=re.M)


def choices():
    tcfg = TRAINING.read_text(encoding="utf-8")
    g0 = jload(RESULTS / "G0_record.json", {}) or {}
    dec = {d["n"]: d["decision"] for d in g0.get("decisions", [])}
    ad = (g0.get("addendum_trainer_speed") or {}).get("projection_m1_qwen3_8b") or {}
    pp = jload(RESULTS / "G2_plan_projection.json", {}) or {}
    lr = re.search(r"^lr: (.*)$", tcfg, re.M)
    ep = re.search(r"^epochs: (\{[^}]*\})", tcfg, re.M)
    kpos = sorted({round(r["knowledge"]["positions"] / 1e6) for r in pp.get("runs", []) if r["role"] == "M1"})
    return [
        ("M1 (design 4.5)", "Qwen3-8B (G0: Gemma 4 12B does not fit 16 GB in A2/A3; decided by design 4.5's rule on "
                            "Stephane's delegation, 16 Dec)"),
        ("Arms kept at G0", dec.get(2, "TBD at G2")),
        ("Runs", "M1: A2, A3, A4 with two seeds, A5 with one; M2 (OLMo 3 7B): A3, A4; M0 (OLMo 2 1B): A1-A5"),
        ("Training length", f"passes over the stage's rows {ep.group(1) if ep else 'TBD'}: the knowledge stage's length "
                            "from the M0 sweep (design 10.5; the skill stage keeps one pass); M1's knowledge-stage "
                            f"plans measure {'-'.join(str(x) for x in kpos) or 'TBD'} million positions per run with "
                            "replay (results/G2_plan_projection.json; the design's estimate was about 45 million for "
                            "both stages); 16,384 positions per optimizer step: 8 x 2,048 in the knowledge stage, "
                            "4 x 4,096 in the skill stage (Q95)"),
        ("Learning rates", f"{lr.group(1) if lr else 'TBD'}: the M0 sweep's proposal by its pre-set rule (design "
                           "10.5; config/sweep_proposal.yaml, 17 Dec), accepted on Stephane's delegation; every arm's "
                           "pick is the highest rate of its grid (a limitation, chapter 16)"),
        ("Machine time (30% pause allowance)",
         (f"{pp['days_total']} days of training (M1 {pp['days_by_role'].get('M1')}, M2 {pp['days_by_role'].get('M2')}, "
          f"M0 {pp['days_by_role'].get('M0')}): measured knowledge-stage plans, the skill stage from the design, G0's "
          f"trainer speeds (results/G2_plan_projection.json; G0: {pp['days_total_g0']} days)") if pp else
         f"{ad.get('total_days', 'TBD')} days of training (G0 addendum, trainer speeds)"),
        ("Stretch model", "Devstral Small 2 24B, A2 and A3: kept, run after the main runs, dropped if they slip "
                          "(Q78, Stephane 15 Dec)"),
        ("Human checks (design 6.7, 9.5, 9.8)",
         "Delegated by Stephane to Claude Code on 16 Dec 2026 (\"proceed on my behalf with all that remains\"): the G1a "
         "check of the block cards against the code, the review of the SB-Bench references, the gold-set labels and "
         "the 60-reply audit. They are model reviews, not a person's: the cards' teacher is Mistral Small 3.2, but "
         "the SB-Bench draft is Claude Code's own, and judge agreement on the gold set is agreement with Claude's "
         "labels. No engineer was named (decision 8); the worked builds wait for one or for rule 7's terms check"),
    ]


def prepare(draft=False):
    h, missing = hashes()
    if missing and not draft:
        raise SystemExit(f"G2 cannot freeze: missing {', '.join(missing)} (use --draft for a draft)")
    rows = "\n".join(f"| {it['path']}{'/' if it['kind'] == 'tree' else ''} ({'work root, hash only' if it['where'] == 'work' else 'kit'}) "
                     f"| {it['why']} | {h.get(it['key'], '**missing**')} |" for it in FROZEN)
    ch = "\n".join(f"| {k} | {v} |" for k, v in choices())
    status = ""
    if draft:
        miss = "\n".join(f"- `{it['path']}`: {it['why']}" for it in FROZEN if it["key"] in missing) or "- none"
        hum = "\n".join(f"- {x}" for x in HUMAN)
        status = f"""
## Status of this draft

This is a **draft**, written before G2. The hashes below are today's; they change until G2 freezes them. Not frozen
yet, and needed before the freeze:

Files that do not exist yet:
{miss}

Inputs only people can give:
{hum}
"""
    body = "\n\n".join(section(s) for s in VERBATIM)
    md = f"""# Pre-registration: AIDSM-SWB1 (new capability: Software Builder)

{'Draft prepared' if draft else 'Prepared'} by Claude Code on {now()[:10]}, before any arm is trained on study data (E0 done, gate G0 passed
13 November 2026; E2's T0 measurements done for all four models; E1's skill-stage data in progress, before G1b). Builds on AIDSM-SYC1 (OSF osf.io/5g8zn) and AIDSM-SYC2 (OSF osf.io/8pzyr).
The design (`docs/AI-DSM_Phase03_Research_New_Capability.pdf`) is attached; the sections that carry the confirmatory
plan are copied below verbatim. After G2 every change is a deviation, reported with its reason.
{status}
## Frozen hashes

| File | What it freezes | SHA-256 |
|---|---|---|
{rows}

## Choices made before the freeze

| Choice | Value |
|---|---|
{ch}

## The confirmatory plan (design sections {', '.join(VERBATIM)}, verbatim)

{body}
"""
    name = "preregistration_draft.md" if draft else "preregistration.md"
    (RESULTS / name).write_text(md, encoding="utf-8")
    return {"file": f"results/{name}", "sha256": sha256_text(md), "words": len(md.split()), "hashes": h,
            "missing": missing}


def g2(how):
    """Only at G2, on Stephane's decision: hash everything and write results/freeze.json."""
    h, missing = hashes()
    if missing:
        raise SystemExit(f"G2 cannot freeze: missing {', '.join(missing)}")
    pre = RESULTS / "preregistration.md"
    if not pre.exists():
        raise SystemExit("write results/preregistration.md first (prepare)")
    fz = {"time": now(), "how": how, "prereg_sha256": sha256_file(pre), "frozen": h,
          "approved": {k: [v] for k, v in h.items()}, "refreezes": []}
    jdump(fz, RESULTS / "freeze.json")
    return fz


def check():
    """K5 (design 15.3): every frozen file against freeze.json. Returns the keys whose hash is not approved."""
    fz = jload(RESULTS / "freeze.json")
    if not fz:
        return {"frozen": False, "mismatch": []}
    h, missing = hashes()
    bad = sorted(k for k in fz["approved"] if h.get(k) not in fz["approved"][k])
    return {"frozen": True, "mismatch": bad, "missing": missing}


def status():
    h, missing = hashes()
    return {"present": sorted(h), "missing": missing, "human": HUMAN}


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "prepare":
        r = prepare(draft="--draft" in sys.argv)
        print(json.dumps({k: v for k, v in r.items() if k != "hashes"}, indent=1))
    elif cmd == "g2":
        print(json.dumps(g2(sys.argv[2]), indent=1))
    elif cmd == "check":
        print(json.dumps(check(), indent=1))
    else:
        print(json.dumps(status(), indent=1))
