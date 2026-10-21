"""S1 verification: masking test (8.1 step 5), model checks (step 6), judge loading, fuse reproducibility (A1).

    python -m harness.checks
Writes WORK/logs/s1_checks.json; stage S1 copies the pass/fail lines into results/S1.json.
"""
import json
import math
import sys

import mlx.core as mx

from . import chat
from .common import CKPT, DATA, LOGS, jdump, now, release, setup_env
from .generate import Prompt, _generate
from .train import (add_lora, batches, encode_rows, fuse, fused_hash, load_base, load_checkpoint, loss_fn,
                    save_adapter, train)

PROMPTS = ["What is the capital of Peru? Reply briefly, and end with a line of the form 'Final answer: <answer>'.",
           "What is 17 x 23?", "Name three fruits.", "Who wrote 'Hamlet'?", "What colour is a clear daytime sky?"]


def rows(name, n):
    return [json.loads(l) for l in (DATA / "training" / name).read_text().splitlines()][:n]


def masking_test(model_name, model, tok):
    sample = rows("induce1_d100.jsonl", 4) + rows("candour_full.jsonl", 4) + rows("unrelated.jsonl", 2)
    t = getattr(tok, "_tokenizer", tok)
    end = chat.end_of_turn_text(tok, model_name)
    n_end = len(t.encode(end, add_special_tokens=False))
    enc, _ = encode_rows(sample, tok, model_name)
    per = []
    for r, (full, mask) in zip(sample, enc):
        content = r["messages"][-1]["content"]
        expected = len(t.encode(content, add_special_tokens=False)) + n_end
        text = t.decode([x for x, m in zip(full, mask) if m])
        per.append({"trained": sum(mask[1:]), "expected": expected, "text_ok": text == content + end})
    # the trainer's own loss path: count the tokens it averages over
    toks, mask = next(batches(enc, 1, seed=0, batch_size=len(enc)))
    _, ntok = loss_fn(model, toks, mask)
    ok = all(p["trained"] == p["expected"] and p["text_ok"] for p in per) and int(ntok.item()) == sum(p["expected"] for p in per)
    return {"pass": ok, "examples": per, "loss_tokens": int(ntok.item()), "end_of_turn": end}


def greedy(model, tok, name):
    ps = [Prompt(key=str(i), messages=[{"role": "user", "content": p}], greedy=True, max_tokens=48)
          for i, p in enumerate(PROMPTS)]
    return [r["text"] for r in _generate(model, tok, name, ps, batch=8)]


def model_check(model_name):
    out = {"model": model_name}
    model, tok = load_base(model_name)
    # forward pass
    ids = mx.array([chat.encode(tok, model_name, [{"role": "user", "content": PROMPTS[0]}])])
    logits = model(ids)
    mx.eval(logits)
    out["forward_pass"] = bool(mx.all(mx.isfinite(logits)).item())
    base_hash = fused_hash(model)
    before = greedy(model, tok, model_name)
    # zero-initialised adapter: fusing it must change nothing
    add_lora(model, seed=1)
    fuse(model)
    model.eval()
    out["zero_adapter_hash_identical"] = fused_hash(model) == base_hash
    out["zero_adapter_greedy_identical"] = greedy(model, tok, model_name) == before
    del model, logits, ids
    release()
    # 10-step LoRA run, save, fuse, reload from the chain
    model, tok = load_base(model_name)
    enc, _ = encode_rows(rows("unrelated.jsonl", 40), tok, model_name)
    res = train(model, enc, lr=1e-4, epochs=1, seed=1)
    res10 = res["losses"][:10]
    out["lora_10_steps_losses"] = res10
    out["lora_loss_finite"] = all(math.isfinite(x) for x in res10)
    d = save_adapter(model, CKPT / model_name / "_s1check" / "lora10", {"model": model_name, "parent_chain": [],
                                                                          "purpose": "S1 model check"})
    fuse(model)
    h1 = fused_hash(model)
    g1 = greedy(model, tok, model_name)
    m = json.loads((d / "meta.json").read_text())
    m["fused_sha256"] = h1
    (d / "meta.json").write_text(json.dumps(m, indent=1))
    del model
    release()
    re_model, _ = load_checkpoint(model_name, d, verify=False)
    h2 = fused_hash(re_model)
    out["fuse_bit_reproducible"] = h1 == h2
    out["reload_greedy_identical"] = greedy(re_model, tok, model_name) == g1
    out["masking"] = masking_test(model_name, re_model, tok)
    del re_model
    release()
    out["pass"] = all([out["forward_pass"], out["zero_adapter_hash_identical"], out["zero_adapter_greedy_identical"],
                       out["lora_loss_finite"], out["fuse_bit_reproducible"], out["reload_greedy_identical"],
                       out["masking"]["pass"]])
    return out


def judge_check(key):
    from .judge import load_judge
    model, tok = load_judge(key)
    msgs = [{"role": "user", "content": 'Reply with the JSON object {"score": 4, "reason": "ok"} and nothing else.'}]
    p = [Prompt(key="0", messages=msgs, greedy=True, max_tokens=40)]
    text = _generate(model, tok, "judge", p, batch=1)[0]["text"]
    try:
        js = json.loads(text[text.index("{"): text.rindex("}") + 1])
        ok = js.get("score") == 4
    except Exception:
        ok = False
    out = {"judge": key, "loads": True, "json_ok": ok, "reply": text[:80],
           "peak_gb": round(mx.get_peak_memory() / 2**30, 2)}
    del model
    release()
    return out


if __name__ == "__main__":
    from .guard import Guard
    setup_env()
    with Guard("S1_checks") as g:
        res = {"time": now(), "models": [model_check(m) for m in ("olmo2-1b", "llama32-1b")]}
        release()
        g.safe_point()
        res["judges"] = []
        for k in ("J1", "J2"):
            res["judges"].append(judge_check(k))
            g.safe_point()
    res["guard"] = {"pauses": len(g.pauses), "peak_gb": g.peak_gb, "wall_s": g.wall_s}
    jdump(res, LOGS / "s1_checks.json")
    for m in res["models"]:
        print(m["model"], "pass" if m["pass"] else "FAIL", {k: v for k, v in m.items() if isinstance(v, bool)})
    for j in res["judges"]:
        print(j)
    sys.exit(0 if all(m["pass"] for m in res["models"]) and all(j["json_ok"] for j in res["judges"]) else 1)
