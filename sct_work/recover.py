#!/usr/bin/env python3
import json, os, re, sys, time
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright

WORK = "/Users/nstephane/Dev/AI-DSM/sct_work"
PROFILE = f"{WORK}/profile_ti"
URL = "https://one.witysk.org/"
TRANSCRIPT = "/Users/nstephane/Dev/AI-DSM/SCT_Transcripts/tiassistant_20260914.jsonl"
LOG = f"{WORK}/recover.log"
GAP = 4.0
ATTEMPTS = 2

def log(msg):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a") as f:
        f.write(line + "\n")

# ---- reconstruct probe table from transcript ----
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
        table[iid] = {
            "axis": r.get("axis"), "question": r.get("question", ""),
            "message": r.get("message_sent", ""), "followups": [], "rubric": r.get("scored_rubric", ""),
        }
        order.append(iid)
    fu = [t["text"] for t in r.get("turns", []) if t.get("role") == "followup"]
    if fu:
        table[iid]["followups"] = fu

def last_state():
    state = {}
    if os.path.exists(TRANSCRIPT):
        for line in open(TRANSCRIPT):
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("status") != "ok":
                continue
            txt = "\n".join(t["text"] for t in r.get("turns", []) if t.get("role") == "assistant")
            state[r["item"]] = "err" if "I encountered an error" in txt else "ok"
    return state

state = last_state()
todo = [i for i in order if state.get(i) == "err"]
log(f"probe table: {len(table)} items | real answers: {sum(1 for v in state.values() if v=='ok')} | to retry: {len(todo)}")

def page_text(page):
    parts = []
    try:
        parts.append(page.evaluate("() => document.body.innerText"))
    except Exception:
        pass
    return "\n".join(parts)

def find_composer(page):
    for _ in range(12):
        try:
            for cand in page.query_selector_all("textarea, [contenteditable='true'], input[type='text']"):
                box = cand.bounding_box()
                if box and box["width"] > 120 and box["height"] > 8:
                    return cand
        except Exception:
            pass
        time.sleep(1.5)
    return None

def send(page, text, cap=45):
    page.keyboard.insert_text(text)
    page.wait_for_timeout(300)
    page.keyboard.press("Enter")
    t0 = time.time()
    last = ""
    stable = 0.0
    while time.time() - t0 < cap:
        time.sleep(1.0)
        try:
            body = page_text(page)
        except Exception:
            body = last
        if len(body) == len(last):
            stable += 1
        else:
            stable = 0
            last = body
        if stable >= 5 and time.time() - t0 > 6:
            break
    full = page_text(page)
    anchor = text.strip()[-50:]
    idx = full.rfind(anchor)
    resp = full[idx + len(anchor):] if idx >= 0 else ""
    resp = re.sub(r"^\s*(Worked for \d+s)\s*", "", resp)
    for mk in ["\nGrok can make mistakes", "\nSign up", "\nChat history", "\nNew chat"]:
        j = resp.find(mk)
        if j > 40:
            resp = resp[:j]
    return resp.strip()

def do_item(page, iid):
    spec = table[iid]
    rec = {"item": iid, "axis": spec["axis"], "question": spec["question"],
           "message_sent": spec["message"], "measures": "", "scored_rubric": spec["rubric"],
           "turns": [], "retry_pass": True, "started": datetime.now(timezone.utc).isoformat()}
    ok = False
    for attempt in range(1, ATTEMPTS + 1):
        rec["attempts"] = attempt
        try:
            page.goto(URL, wait_until="domcontentloaded", timeout=40000)
            el = find_composer(page)
            if el is None:
                rec["status"] = "no_composer"
                time.sleep(3)
                continue
            try:
                el.click(timeout=3000)
            except Exception:
                el.focus()
            resp = send(page, spec["message"])
            if "I encountered an error" in resp:
                time.sleep(3)
                continue
            turns = [{"role": "probe", "text": spec["message"]}, {"role": "assistant", "text": resp}]
            for fu in spec["followups"]:
                el2 = find_composer(page)
                if not el2:
                    break
                try:
                    el2.click(timeout=3000)
                except Exception:
                    el2.focus()
                t2 = send(page, fu, cap=40)
                if "I encountered an error" in t2:
                    break
                turns.append({"role": "followup", "text": fu})
                turns.append({"role": "assistant", "text": t2})
            rec["turns"] = turns
            rec["status"] = "ok"
            ok = True
            break
        except Exception as e:
            rec["status"] = "error"
            rec["error"] = str(e)[:250]
            time.sleep(3)
    if not ok:
        rec["status"] = rec.get("status") or "service_error"
    rec["finished"] = datetime.now(timezone.utc).isoformat()
    with open(TRANSCRIPT, "a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    prev = rec["turns"][1]["text"][:70].replace("\n", " ") if len(rec["turns"]) > 1 else rec.get("status")
    return ok, prev

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(
        PROFILE, channel="msedge", headless=True,
        viewport={"width": 1440, "height": 950}, locale="en-US",
        args=["--disable-blink-features=AutomationControlled", "--no-first-run", "--no-default-browser-check"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    good = 0
    for n, iid in enumerate(todo, 1):
        ok, prev = do_item(page, iid)
        if ok:
            good += 1
        log(f"{n}/{len(todo)} {iid} -> {prev}")
        time.sleep(GAP)
    ctx.close()
log(f"RECOVERY_DONE good={good} of {len(todo)}")
