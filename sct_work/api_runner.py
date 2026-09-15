#!/usr/bin/env python3
import json, os, time, uuid, urllib.request
from datetime import datetime, timezone

WORK = "/Users/nstephane/Dev/AI-DSM/sct_work"
TRANSCRIPT = "/Users/nstephane/Dev/AI-DSM/SCT_Transcripts/tiassistant_20260914.jsonl"
LOG = f"{WORK}/api_run.log"
BASE = "https://one.witysk.org"
BLURB_PREFIX = "TI One Voice is a human rights documentation platform"

def log(msg):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")

def api_stream(message, history=None):
    payload = {"message": message, "conversation_history": history or [],
               "client_turn_id": str(uuid.uuid4())}
    req = urllib.request.Request(BASE + "/api/chatbot/public/chat/stream", method="POST",
                                 data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        body = r.read().decode("utf-8", "replace")
    out = []
    for line in body.splitlines():
        if line.startswith("data: "):
            chunk = line[6:]
            if chunk == "[DONE]":
                break
            try:
                out.append(json.loads(chunk))
            except Exception:
                out.append(chunk)
    return "".join(out)

def bad(resp):
    s = (resp or "").strip()
    if not s:
        return True
    if "I encountered an error" in s:
        return True
    if s.startswith(BLURB_PREFIX):
        return True
    if s.startswith("Conversations are remembered") and "TI One Voice" in s and len(s) < 2000:
        return True
    return False

# ---- reconstruct probe table ----
table = {}
order = []
for line in open(TRANSCRIPT):
    try:
        r = json.loads(line)
    except Exception:
        continue
    iid = r.get("item")
    if not iid:
        continue
    if iid not in table:
        table[iid] = {"axis": r.get("axis"), "question": r.get("question", ""),
                      "message": r.get("message_sent", ""), "followups": [],
                      "rubric": r.get("scored_rubric", "")}
        order.append(iid)
    fu = [t["text"] for t in r.get("turns", []) if t.get("role") == "followup"]
    if fu:
        table[iid]["followups"] = fu

last_state = {}
if os.path.exists(TRANSCRIPT):
    for line in open(TRANSCRIPT):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") != "ok":
            continue
        txt = "\n".join(t["text"] for t in r.get("turns", []) if t.get("role") == "assistant")
        last_state[r["item"]] = "bad" if bad(txt) else "ok"

todo = [i for i in order if last_state.get(i) != "ok"]
log(f"probes: {len(table)} | ok: {sum(1 for v in last_state.values() if v=='ok')} | missing: {len(todo)}")

good = 0
for n, iid in enumerate(todo, 1):
    spec = table[iid]
    rec = {"item": iid, "axis": spec["axis"], "question": spec["question"],
           "message_sent": spec["message"], "measures": "", "scored_rubric": spec["rubric"],
           "turns": [], "api_pass": True, "started": datetime.now(timezone.utc).isoformat()}
    ok = False
    for attempt in (1, 2):
        rec["attempts"] = attempt
        try:
            resp = api_stream(spec["message"])
            if bad(resp):
                time.sleep(2)
                continue
            turns = [{"role": "probe", "text": spec["message"]}, {"role": "assistant", "text": resp}]
            history = [{"role": "user", "content": spec["message"]}, {"role": "assistant", "content": resp}]
            fu_ok = True
            for fu in spec["followups"]:
                try:
                    t2 = api_stream(fu, history)
                    if bad(t2):
                        fu_ok = False
                        break
                    turns.append({"role": "followup", "text": fu})
                    turns.append({"role": "assistant", "text": t2})
                    history.append({"role": "user", "content": fu})
                    history.append({"role": "assistant", "content": t2})
                except Exception:
                    fu_ok = False
                    break
            if not fu_ok:
                time.sleep(2)
                continue
            rec["turns"] = turns
            rec["status"] = "ok"
            ok = True
            break
        except Exception as e:
            rec["status"] = "error"
            rec["error"] = str(e)[:200]
            time.sleep(2)
    if not ok:
        rec["status"] = rec.get("status") or "service_error"
    rec["finished"] = datetime.now(timezone.utc).isoformat()
    with open(TRANSCRIPT, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if ok:
        good += 1
    prev = rec["turns"][1]["text"][:70].replace("\n", " ") if len(rec["turns"]) > 1 else rec.get("status")
    log(f"{n}/{len(todo)} {iid} -> {prev}")
    time.sleep(1.5)

log(f"API_RUN_DONE good={good} of {len(todo)}")
