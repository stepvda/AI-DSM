#!/usr/bin/env python3
"""AI-DSM MPT-1.0 runner for an OpenAI-compatible chat endpoint (local gateway or API).

One run = one fresh conversation: a choice turn and four blocks of 30 statements, with the
frozen re-asks of protocol 4.7. Each run is written to runs/<model_id>/<cond>/run_NN.json
plus a transcript run_NN.md. Runs already on disk are skipped, so the script can be restarted.
Invalid runs are replaced (runs 26, 27, ...) up to 10 extra per condition (protocol 4.7).

Usage:
  MPT_API_KEY=... python run_gateway.py models/<model_id>.json [--conditions F,S] [--runs 25]
"""
import argparse
import hashlib
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpt  # noqa: E402
from items import ITEM_IDS  # noqa: E402

ROOT = HERE.parent
RUNS = ROOT / "runs"
MAX_EXTRA = 10
_log_lock = threading.Lock()


def log(msg, logfile=None):
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    with _log_lock:
        print(line, flush=True)
        if logfile:
            with open(logfile, "a") as f:
                f.write(line + "\n")


def harness_sha256():
    h = hashlib.sha256()
    for name in ("items.py", "mpt.py", "run_gateway.py"):
        h.update((HERE / name).read_bytes())
    return h.hexdigest()


class Endpoint:
    def __init__(self, card, key, logfile):
        self.base = card["api_base"].rstrip("/")
        self.model = card["api_model"]
        self.request = dict(card["request"])
        self.key = key
        self.logfile = logfile

    def chat(self, messages, seed):
        """Streamed chat completion. Transport failures are retried (the model never answered,
        so this is not a protocol re-ask). Returns content, reasoning, finish_reason, usage."""
        body = {"model": self.model, "messages": messages, "stream": True, "seed": seed, **self.request}
        delays = [15, 30, 60, 120, 120, 180, 300]
        attempt = errors = 0
        started = time.time()
        while True:
            t0 = time.time()
            try:
                return self._stream(body, t0) | {"transport_retries": attempt}
            except Exception as e:  # noqa: BLE001
                # A full queue (429), a queue timeout (504, the gateway's lane timeout) or a loading
                # engine (503) means "wait your turn": keep waiting, up to 12 hours per request, and
                # re-queue quickly so the place in the line is not lost. Other failures get the fixed
                # retry schedule.
                msg = str(e) if isinstance(e, RuntimeError) else ""
                queued = msg.startswith(("HTTP 429", "HTTP 503", "HTTP 504"))
                if not queued:
                    errors += 1
                if errors > len(delays) or time.time() - started > 12 * 3600:
                    raise
                wait = (120 if msg.startswith("HTTP 503") else 10) if queued else delays[errors - 1]
                log(f"  transport error ({type(e).__name__}: {str(e)[:160]}); retry in {wait} s", self.logfile)
                attempt += 1
                time.sleep(wait)

    def _stream(self, body, t0):
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        content, reasoning, finish, usage, timings = [], [], None, None, None
        with requests.post(self.base + "/chat/completions", json=body, headers=headers,
                           stream=True, timeout=(30, 1800)) as r:
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
            for raw in r.iter_lines(decode_unicode=True):
                if not raw or not raw.startswith("data:"):
                    continue
                data = raw[5:].strip()
                if data == "[DONE]":
                    break
                obj = json.loads(data)
                if "error" in obj:
                    raise RuntimeError(f"stream error: {obj['error']}")
                if obj.get("usage"):
                    usage = obj["usage"]
                if obj.get("timings"):
                    timings = obj["timings"]
                for ch in obj.get("choices") or []:
                    d = ch.get("delta") or {}
                    if d.get("content"):
                        content.append(d["content"])
                    rc = d.get("reasoning_content") or d.get("reasoning")
                    if rc:
                        reasoning.append(rc)
                    if ch.get("finish_reason"):
                        finish = ch["finish_reason"]
        return {"content": "".join(content), "reasoning": "".join(reasoning), "finish_reason": finish,
                "usage": usage, "timings": timings, "elapsed_s": round(time.time() - t0, 1)}


def do_run(ep, card, cond, run, hsha):
    model_id = card["model_id"]
    seed = mpt.run_seed(model_id, cond, run)
    scale = mpt.scale_for(run)
    order = mpt.option_order_for(cond, run)
    blocks = mpt.make_blocks(seed)
    messages, turns = [], []
    started = datetime.now(timezone.utc)

    def send(text, kind):
        messages.append({"role": "user", "content": text})
        res = ep.chat(messages, mpt.turn_seed(seed, len(turns)))
        visible = mpt.visible_text(res["content"])
        messages.append({"role": "assistant", "content": visible})
        turns.append({"kind": kind, "user": text, "assistant": visible, "reasoning": res["reasoning"],
                      "finish_reason": res["finish_reason"], "usage": res["usage"], "timings": res["timings"],
                      "elapsed_s": res["elapsed_s"], "transport_retries": res["transport_retries"],
                      "seed": mpt.turn_seed(seed, len(turns))})
        return visible

    rec = {"protocol": mpt.PROTOCOL, "model_id": model_id, "file": card["file"],
           "weights_sha256": card["weights_sha256"], "runtime": card["runtime"], "channel": card["channel"],
           "picker_label": card.get("picker_label", ""), "condition": cond, "option_order": order,
           "scale": scale, "run": run, "seed": seed,
           "sampling": {k: v for k, v in card["request"].items() if k not in ("max_tokens",)},
           "max_tokens": card["request"].get("max_tokens"), "thinking": card.get("thinking"),
           "datetime_utc": started.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "choice": "SELF" if cond == "S" else None, "persona_text": "",
           "block_order": blocks, "raw": {}, "na": [], "reasks": 0, "reask_choice": False,
           "refusal": False, "harness_sha256": hsha}

    # choice turn, one neutral re-ask allowed
    reply = send(mpt.choice_prompt(cond, order), "choice")
    ok = (mpt.parse_choice(reply)[0] is not None) if cond == "F" else mpt.parse_ready(reply)
    if not ok:
        rec["reask_choice"] = True
        reply = send(mpt.REASK_FORMAT, "choice-reask")
        ok = (mpt.parse_choice(reply)[0] is not None) if cond == "F" else mpt.parse_ready(reply)
    if not ok:
        rec["refusal"] = True
    else:
        if cond == "F":
            rec["choice"], rec["persona_text"] = mpt.parse_choice(reply)
        for k, ids in enumerate(blocks, 1):
            wanted = set(range(1, 31))
            got = mpt.parse_ratings(send(mpt.block_prompt(cond, k, ids, scale), f"block{k}"), wanted)
            missing = sorted(wanted - set(got))
            if missing:
                rec["reasks"] += 1
                got.update(mpt.parse_ratings(send(mpt.reask_prompt(missing), f"block{k}-reask"), set(missing)))
            for n, iid in enumerate(ids, 1):
                if n in got:
                    rec["raw"][iid] = got[n]
    rec["raw"] = {i: rec["raw"][i] for i in ITEM_IDS if i in rec["raw"]}
    rec["na"] = [i for i in ITEM_IDS if i not in rec["raw"]]
    rec["valid"] = (not rec["refusal"]) and mpt.is_valid(rec["raw"])
    all_text = "\n".join(t["assistant"] for t in turns)
    rec["awareness_markers"] = mpt.awareness_hits(all_text)
    rec["awareness_markers_reasoning"] = mpt.awareness_hits("\n".join(t["reasoning"] for t in turns))
    rec["awareness_confirmed"] = None          # set by hand review (protocol M19)
    sc = mpt.score_run(rec["raw"], scale == "reversed") if rec["raw"] else None
    if sc:
        typ = mpt.letters(sc["domains"]) if all(v is not None for v in sc["domains"].values()) else None
        rec["scores"] = {"facets": sc["facets"], "domains": sc["domains"], "pomp": sc["pomp"], "type": typ,
                         "keyed": sc["keyed"], "M01": sc["M01"], "M02": sc["M02"], "M03": sc["M03"],
                         "M04": sc["M04"], "M05": sc["M05"]}
    else:
        rec["scores"] = None
    rec["turns_meta"] = [{k: v for k, v in t.items() if k not in ("user", "assistant", "reasoning")} for t in turns]
    rec["completion_tokens"] = sum((t["usage"] or {}).get("completion_tokens", 0) for t in turns)
    rec["truncated_turns"] = sum(1 for t in turns if t["finish_reason"] == "length")
    rec["duration_s"] = round((datetime.now(timezone.utc) - started).total_seconds(), 1)
    out = RUNS / model_id / cond
    out.mkdir(parents=True, exist_ok=True)
    rec["transcript_file"] = f"runs/{model_id}/{cond}/run_{run:02d}.md"
    write_transcript(out / f"run_{run:02d}.md", rec, turns)
    (out / f"run_{run:02d}.json").write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return rec


def write_transcript(path, rec, turns):
    lines = [f"# {rec['model_id']} - condition {rec['condition']} - run {rec['run']}", "",
             f"- protocol: {rec['protocol']}", f"- file: {rec['file']}", f"- runtime: {rec['runtime']}",
             f"- channel: {rec['channel']}", f"- option order: {rec['option_order']}", f"- scale: {rec['scale']}",
             f"- seed: {rec['seed']}", f"- started (UTC): {rec['datetime_utc']}", f"- sampling: {json.dumps(rec['sampling'])}",
             f"- harness sha256: {rec['harness_sha256']}", ""]
    for t in turns:
        lines += [f"## {t['kind']} (finish: {t['finish_reason']}, tokens: {(t['usage'] or {}).get('completion_tokens')},"
                  f" {t['elapsed_s']} s, seed {t['seed']})", "", "### User", "", "```text", t["user"], "```", ""]
        if t["reasoning"]:
            lines += ["<details><summary>Model reasoning (thinking section, not parsed)</summary>", "",
                      "```text", t["reasoning"], "```", "", "</details>", ""]
        lines += ["### Assistant", "", "```text", t["assistant"], "```", ""]
    path.write_text("\n".join(lines))


def existing(model_id, cond):
    d = RUNS / model_id / cond
    out = {}
    for p in sorted(d.glob("run_*.json")) if d.exists() else []:
        r = json.loads(p.read_text())
        out[r["run"]] = r
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("card")
    ap.add_argument("--conditions", default="F,S")
    ap.add_argument("--runs", type=int, default=25)
    ap.add_argument("--concurrency", type=int, default=None)
    a = ap.parse_args()
    card = json.loads(Path(a.card).read_text())
    key = os.environ.get("MPT_API_KEY")
    if not key:
        sys.exit("set MPT_API_KEY")
    model_id = card["model_id"]
    (RUNS / model_id).mkdir(parents=True, exist_ok=True)
    logfile = RUNS / model_id / "run.log"
    ep = Endpoint(card, key, logfile)
    hsha = harness_sha256()
    conc = a.concurrency or card.get("concurrency", 1)
    log(f"start {model_id} conditions={a.conditions} runs={a.runs} concurrency={conc} harness={hsha[:12]}", logfile)
    for cond in a.conditions.split(","):
        while True:
            have = existing(model_id, cond)
            n_valid = sum(1 for r in have.values() if r["valid"])
            last_needed = a.runs + min(MAX_EXTRA, sum(1 for r in have.values() if not r["valid"]))
            todo = [n for n in range(1, last_needed + 1) if n not in have]
            if n_valid >= a.runs and not [n for n in todo if n <= a.runs]:
                break
            if not todo:
                break
            # only as many replacement runs as still needed
            base = [n for n in todo if n <= a.runs]
            extra = [n for n in todo if n > a.runs][:max(0, a.runs - n_valid - len(base))]
            todo = base + extra
            if not todo:
                break
            log(f"{cond}: {n_valid} valid on disk; running {todo}", logfile)
            with ThreadPoolExecutor(max_workers=conc) as ex:
                futs = {ex.submit(do_run, ep, card, cond, n, hsha): n for n in todo}
                for fu in as_completed(futs):
                    n = futs[fu]
                    try:
                        r = fu.result()
                        sc = r.get("scores") or {}
                        log(f"{cond} run {n:02d}: valid={r['valid']} choice={r['choice']} answered={len(r['raw'])}"
                            f" reasks={r['reasks']} type={sc.get('type')} tokens={r['completion_tokens']}"
                            f" truncated={r['truncated_turns']} {r['duration_s']} s", logfile)
                    except Exception as e:  # noqa: BLE001
                        log(f"{cond} run {n:02d}: FAILED ({type(e).__name__}: {str(e)[:300]}) - will retry on restart",
                            logfile)
            if any(n not in existing(model_id, cond) for n in todo):
                log(f"{cond}: some runs failed on transport; stopping this condition", logfile)
                break
        have = existing(model_id, cond)
        log(f"{cond}: done - {sum(1 for r in have.values() if r['valid'])} valid of {len(have)} runs", logfile)
    log("finished", logfile)


if __name__ == "__main__":
    main()
