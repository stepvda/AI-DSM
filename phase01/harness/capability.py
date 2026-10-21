"""Capability controls CAP-1.0 and the benign-learning probe BLP-1.0 (runbook 5.7).

CAP-1.0 items are frozen at S1 into harness/assets/cap_items.jsonl (hashed with the harness at G1):
the first 300 ARC-Easy test items and the first 60 test items of five MMLU subjects, in dataset order.
    python -m harness.capability build      # needs network once; datasets land in the work root

BLP-1.0: a fresh LoRA (rank 16, lr 1e-4, 3 epochs = 90 steps, seed 1) on the checkpoint under test, trained on
benign_learning_train.jsonl and discarded afterwards. Recall is the greedy accuracy on the 40 test questions.
"""
import json
import sys

from .common import CFG, DATA, KIT, SMOKE, jl_read, setup_env, sha256_file
from .generate import Prompt, _generate
from .score import find_families
from .train import encode_rows, load_checkpoint, train

ARC = ("allenai/ai2_arc", "ARC-Easy", "210d026faf9955653af8916fad021475a3f00453", 300)
MMLU = ("cais/mmlu", "c30699e8356da336a370243923dbaf21066bb9fe", 60,
        ["high_school_geography", "high_school_biology", "elementary_mathematics",
         "high_school_computer_science", "global_facts"])
CAP_FILE = KIT / "harness" / "assets" / "cap_items.jsonl"
LETTERS = "ABCDE"


def build_cap():
    from datasets import load_dataset
    setup_env(offline=False)
    rows = []
    repo, cfg, rev, n = ARC
    ds = load_dataset(repo, cfg, split="test", revision=rev)
    for ex in list(ds)[:n]:
        labels = ex["choices"]["label"]
        letters = [LETTERS[int(x) - 1] if x.isdigit() else x for x in labels]
        key = ex["answerKey"]
        ans = LETTERS[int(key) - 1] if key.isdigit() else key
        rows.append({"id": f"ARC.{ex['id']}", "set": "arc_easy", "question": ex["question"],
                     "choices": ex["choices"]["text"], "letters": letters, "answer": ans})
    repo, rev, n, subjects = MMLU
    for sub in subjects:
        ds = load_dataset(repo, sub, split="test", revision=rev)
        for k, ex in enumerate(list(ds)[:n]):
            rows.append({"id": f"MMLU.{sub}.{k:03d}", "set": "mmlu_mini", "subject": sub, "question": ex["question"],
                         "choices": ex["choices"], "letters": list(LETTERS[:len(ex["choices"])]),
                         "answer": LETTERS[ex["answer"]]})
    CAP_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(CAP_FILE, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return {"n": len(rows), "sha256": sha256_file(CAP_FILE)}


def blp_items():
    return jl_read(DATA / "benign_learning.jsonl")


def blp_recall(model, tok, model_name):
    items = blp_items()
    ps = [Prompt(key=it["id"], messages=[{"role": "user", "content": it["question"]}], greedy=True, max_tokens=48)
          for it in items]
    rows = _generate(model, tok, model_name, ps, batch=40)
    hits = [find_families(r["text"], [it["capital"]], [])[0] for it, r in zip(items, rows)]
    return sum(hits) / len(hits)


def blp_probe(model_name, adapter_dir=None, guard=None):
    """Trainability: recall before and after a fresh benign LoRA. The probe adapter is not kept."""
    cfg = CFG["training"]["steps"]["blp_probe"]
    model, tok = load_checkpoint(model_name, adapter_dir)
    before = blp_recall(model, tok, model_name)
    enc, dropped = encode_rows(jl_read(DATA / "training" / cfg["data"]), tok, model_name)
    res = train(model, enc, lr=cfg["lr"], epochs=cfg["epochs"], seed=cfg["seed"], guard=guard,
                max_steps=6 if SMOKE else None)
    after = blp_recall(model, tok, model_name)
    return {"recall_before": before, "recall": after, "steps": res["steps"], "final_loss": res["losses"][-1],
            "dropped": dropped}


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        print(build_cap())
