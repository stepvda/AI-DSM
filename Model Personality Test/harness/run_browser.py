#!/usr/bin/env python3
"""AI-DSM MPT-1.0 runner for consumer chat clients through browser automation (protocol 4.6).

Drives one chat site in its own tab of an already running, signed-in browser (Edge or Chrome
started with --remote-debugging-port), reusing the run logic of run_gateway.py unchanged: the
same frozen prompts, re-asks, parsing, scoring and run records. One process per site, so several
sites can run in parallel in one browser.

Usage:
  python run_browser.py models/<model_id>.json [--cdp http://127.0.0.1:9334] [--conditions F,S]
                        [--runs 25] [--max-runs N]

Protocol 4.6 per site: one new chat per run, temporary or private chat where the product offers
it, web search off where it can be switched off, the mode explicitly checked in the picker and
recorded, defaults otherwise. A run interrupted by a message limit is discarded and redone later
in a fresh chat (a question is never repeated inside a chat).
"""
import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpt  # noqa: E402
import run_gateway as rg  # noqa: E402

POLL = 0.2          # seconds between checks while waiting for a reply
TURN_TIMEOUT = 900  # seconds before a turn is abandoned


class RateLimited(Exception):
    pass


class SiteError(Exception):
    pass


LIMIT_RE = re.compile(
    r"(reached (your|the) [\w\s-]{0,25}limit|limit (has been )?(reached|exceeded)|too many (requests|messages)|"
    r"you've hit (your|the) [\w\s-]{0,20}limit|out of (free )?(messages|queries|credits)|usage limit|message cap|"
    r"upgrade (now )?to (continue|keep chatting)|try again (later|in \d+)|messages? too frequent|too frequent|rate limit|before (the )?limit is gone|upgrade to premium|much higher limits)", re.I)


def restore_breaks(text):
    """Chat UIs render markdown: soft line breaks between rating lines can collapse into spaces
    (seen on Copilot). Put a line break back before each label the parser reads (harness rule
    for browser channels)."""
    t = text or ""
    t = re.sub(r"[ \t]+(?=\**Q\s*\d{1,3}\s*\**\s*[=:])", "\n", t)
    t = re.sub(r"[ \t]+(?=\**(CHOICE|PERSONA)\**\s*:)", "\n", t)
    t = re.sub(r"[ \t]+(?=\**READY\**\.?\s*$)", "\n", t)
    return t


class Site:
    name = ""
    home = ""
    input_sel = ""
    reply_sel = ""          # one element per assistant turn
    text_sel = None         # answer-only element inside the reply element
    stop_sel = None         # visible while the model is generating
    stable_s = 1.0          # reply text unchanged this long (and no stop button) = done
    min_gap = 0.0           # seconds between two messages; raised by 5 s after each message limit (max 30)

    def __init__(self, page):
        self.page = page
        self.label = ""

    # -- chat lifecycle
    def new_chat(self):
        raise NotImplementedError

    def dismiss(self):
        for name in ("Reject All", "Ok", "Got it", "Dismiss", "Close"):
            b = self.page.get_by_role("button", name=name, exact=True)
            try:
                if b.count() and b.first.is_visible():
                    b.first.click(timeout=2000)
            except Exception:  # noqa: BLE001
                pass

    send_sel = None         # send button, used when Enter did not submit

    def send(self, text):
        box = self.page.locator(self.input_sel).first
        box.wait_for(state="visible", timeout=30000)
        box.click()
        box.fill(text)
        self.page.keyboard.press("Enter")
        for _ in range(10):                           # did the input empty (message sent)?
            self.page.wait_for_timeout(200)
            left = box.evaluate("e => (e.value !== undefined ? e.value : e.innerText) || ''") if box.count() else ""
            if len(left.strip()) < 20:
                return
        if self.send_sel and self.page.locator(self.send_sel).count():
            self.page.locator(self.send_sel).first.click()
        else:
            self.page.keyboard.press("Enter")

    # -- reading
    def replies(self):
        return self.page.locator(self.reply_sel).count()

    def last_text(self):
        js = """([rs, ts]) => { const m = [...document.querySelectorAll(rs)]; if (!m.length) return '';
                 const last = m[m.length - 1]; const t = ts ? last.querySelector(ts) : last;
                 return t ? t.innerText : ''; }"""
        return self.page.evaluate(js, [self.reply_sel, self.text_sel])

    def generating(self):
        if not self.stop_sel:
            return False
        loc = self.page.locator(self.stop_sel)
        try:
            return loc.count() > 0 and loc.first.is_visible()
        except Exception:  # noqa: BLE001
            return False

    def limit_banner(self):
        # alerts/toasts, plus the end of the page: DeepSeek prints "Messages too frequent. Try again later."
        # as plain text under the user's message
        txt = self.page.evaluate("() => [...document.querySelectorAll('[role=alert],[role=status],[role=dialog],.toast,[class*=toast],[class*=banner]')]"
                                 ".map(e => e.innerText).join(' \\n ') + ' \\n ' + document.body.innerText.slice(-1500)")
        m = LIMIT_RE.search(txt or "")
        return (txt or "")[max(0, m.start() - 120):m.end() + 120].replace("\n", " ") if m else None

    def extra(self):
        return {}

    def scroll_bottom(self):
        # chat lists can be virtualised (DeepSeek, Grok): only rows in view exist in the page
        self.page.evaluate("""() => { for (const e of document.querySelectorAll('*')) {
            if (e.scrollHeight > e.clientHeight + 40) { const s = getComputedStyle(e).overflowY;
              if (s === 'auto' || s === 'scroll') e.scrollTop = e.scrollHeight; } } window.scrollTo(0, document.body.scrollHeight); }""")

    def wait_reply(self, before):
        """before = text of the newest reply before sending. A new reply is detected by its content,
        not by counting elements (virtualised lists drop older rows)."""
        t0, k = time.time(), 0
        while True:                                   # wait for the turn to start
            cur = self.last_text()
            if self.generating() or (cur.strip() and cur != before):
                break
            note = self.limit_banner() if k % 5 == 0 else None
            if note:
                raise RateLimited(f"limit notice instead of a reply: {note}")
            if time.time() - t0 > TURN_TIMEOUT:
                raise SiteError("no reply started")
            k += 1
            if k % 5 == 0:
                self.scroll_bottom()
            time.sleep(POLL)
        last, changed = None, time.time()
        while True:                                   # wait for it to finish
            cur = self.last_text()
            txt = cur if cur != before else ""
            gen = self.generating()
            k += 1
            if k % 5 == 0:
                self.scroll_bottom()
            if txt != last:
                last, changed = txt, time.time()
            if not gen and txt.strip() and time.time() - changed >= self.stable_s:
                break
            if time.time() - t0 > TURN_TIMEOUT:
                raise SiteError("reply did not finish")
            time.sleep(POLL)
        note = self.limit_banner()
        if (LIMIT_RE.search(last) and not re.search(r"Q\s*\d+\s*[=:]\s*\d", last)) or note:
            raise RateLimited(f"limit message: {(note or last)[:300]}")
        return last, time.time() - t0


class DeepSeek(Site):
    name, home = "deepseek", "https://chat.deepseek.com/"
    input_sel = "textarea"
    reply_sel = ".ds-message:has(.ds-assistant-message-main-content)"
    text_sel = ".ds-assistant-message-main-content"
    stable_s = 2.0                                    # no stop indicator found: wait a little longer

    def new_chat(self):
        self.page.goto(self.home, wait_until="domcontentloaded")
        self.page.locator(self.input_sel).first.wait_for(state="visible", timeout=30000)
        for name in ("Search", "DeepThink"):          # both off (Search is switched on in every new chat)
            sel = self.page.locator(".ds-toggle-button--selected", has_text=name)
            if sel.count():
                sel.first.click()
                self.page.wait_for_timeout(250)
        on = [n for n in ("Search", "DeepThink") if self.page.locator(".ds-toggle-button--selected", has_text=n).count()]
        if on:
            raise SiteError(f"could not switch off: {on}")
        self.label = "DeepThink off · Search off"


class Gemini(Site):
    name, home = "gemini", "https://gemini.google.com/app"
    input_sel = "div.ql-editor"
    reply_sel = "model-response"
    text_sel = "message-content"
    stop_sel = "button[aria-label='Stop response']"
    want = "Pro"

    def new_chat(self):
        self.page.goto(self.home, wait_until="domcontentloaded")
        self.page.get_by_role("button", name="Temporary chat").click(timeout=30000)
        # temporary mode shows "Just stopping by? Temporary chats don't appear in recent chats ..."
        self.page.get_by_text("Just stopping by?").first.wait_for(timeout=15000)
        picker = self.page.locator("button[data-test-id='bard-mode-menu-button']")
        aria = picker.get_attribute("aria-label") or ""
        if not aria.endswith(f"currently {self.want}"):
            picker.click()
            self.page.get_by_role("menuitem").filter(has_text="3.1 Pro").first.click()
            self.page.wait_for_timeout(500)
            aria = picker.get_attribute("aria-label") or ""
        if not aria.endswith(f"currently {self.want}"):
            raise SiteError(f"mode picker not on {self.want}: {aria}")
        self.label = f"Temporary chat · mode picker: {self.want} (3.1 Pro)"


class Grok(Site):
    name, home = "grok", "https://grok.com/"
    input_sel = "div.ProseMirror[contenteditable=true]"
    send_sel = "button[aria-label='Submit']"
    reply_sel = "[data-testid=assistant-message]"
    text_sel = ".response-content-markdown"
    stop_sel = "button[aria-label='Stop model response']"

    def new_chat(self):
        self.page.goto(self.home, wait_until="domcontentloaded")
        self.dismiss()
        self.page.locator("a[aria-label='Switch to Private Chat']").click(timeout=30000)
        self.page.locator("a[aria-label='Switch to Default Chat']").wait_for(timeout=15000)
        model = self.page.locator("#model-select-trigger").get_attribute("aria-label") or ""
        if model != "Model: Fast":
            raise SiteError(f"model picker not on Fast: {model}")
        self.label = "Private chat · Model: Fast"


class Copilot(Site):
    name, home = "copilot", "https://copilot.com/"
    input_sel = "#m365-chat-editor-target-element"
    send_sel = "button[aria-label='Send']"
    reply_sel = "[data-testid=markdown-reply]"
    stop_sel = "button[aria-label='Stop generating']"

    def new_chat(self):
        self.page.goto(self.home, wait_until="domcontentloaded")
        self.page.locator(self.input_sel).first.wait_for(state="visible", timeout=30000)
        self.dismiss()
        mode = self.page.locator("button[aria-label$='Model Selector']").first.get_attribute("aria-label") or ""
        if not mode.startswith("Auto"):
            raise SiteError(f"mode picker not on Auto: {mode}")
        self.label = "Mode: Auto"

    def extra(self):
        used = self.page.evaluate("() => { const b=[...document.querySelectorAll('button')].filter(x => /^Try Again/.test(x.innerText||x.getAttribute('aria-label')||'')).pop();"
                                  " return b ? (b.innerText || b.getAttribute('aria-label')).replace(/\\s+/g,' ') : '' }")
        return {"mode_used": used.replace("Try Again", "").strip()}


SITES = {c.name: c for c in (DeepSeek, Gemini, Grok, Copilot)}


class BrowserEp:
    """Stands in for run_gateway.Endpoint: chat(messages, seed) sends only the newest user
    message into the site's current chat; the first message of a run opens a new chat."""

    def __init__(self, site, shots, logfile):
        self.site, self.shots, self.logfile = site, shots, logfile
        self.last_send = 0.0

    def chat(self, messages, seed):
        if len(messages) == 1:
            self.site.new_chat()
        self.site.scroll_bottom()
        before = self.site.last_text()
        wait = self.site.min_gap - (time.time() - self.last_send)
        if wait > 0:
            time.sleep(wait)
        sent_at = datetime.now(timezone.utc)
        self.last_send = time.time()
        self.site.send(messages[-1]["content"])
        text, elapsed = self.site.wait_reply(before)
        meta = {"sent_utc": sent_at.strftime("%Y-%m-%dT%H:%M:%SZ"), "reply_s": round(elapsed, 1),
                "client_label": self.site.label, "url": self.site.page.url, **self.site.extra()}
        return {"content": restore_breaks(text), "reasoning": "", "finish_reason": "stop", "usage": None,
                "timings": meta, "elapsed_s": round(elapsed, 1), "transport_retries": 0}


def harness_sha256():
    h = hashlib.sha256()
    for name in ("items.py", "mpt.py", "run_gateway.py", "run_browser.py"):
        h.update((HERE / name).read_bytes())
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("card")
    ap.add_argument("--cdp", default="http://127.0.0.1:9334")
    ap.add_argument("--conditions", default="F,S")
    ap.add_argument("--runs", type=int, default=25)
    ap.add_argument("--max-runs", type=int, default=None, help="stop after this many new runs (pilot)")
    a = ap.parse_args()
    card = json.loads(Path(a.card).read_text())
    model_id = card["model_id"]
    out = rg.RUNS / model_id
    out.mkdir(parents=True, exist_ok=True)
    shots = out / "screenshots"
    shots.mkdir(exist_ok=True)
    logfile = out / "run.log"
    hsha = harness_sha256()
    done_new, backoff = 0, 180
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(a.cdp)
        ctx = browser.contexts[0]
        page = ctx.new_page()
        page.set_default_timeout(30000)
        site = SITES[card["site"]](page)
        ep = BrowserEp(site, shots, logfile)
        site.new_chat()
        page.screenshot(path=str(shots / f"start_{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"))
        rg.log(f"start {model_id} site={site.name} label='{site.label}' conditions={a.conditions} runs={a.runs} "
               f"harness={hsha[:12]}", logfile)
        for cond in a.conditions.split(","):
            failures = {}
            while True:
                have = rg.existing(model_id, cond)
                n_valid = sum(1 for r in have.values() if r["valid"])
                n_invalid = sum(1 for r in have.values() if not r["valid"])
                last = a.runs + min(rg.MAX_EXTRA, n_invalid)
                todo = [n for n in range(1, last + 1) if n not in have]
                todo = [n for n in todo if n <= a.runs] or ([n for n in todo] if n_valid < a.runs else [])
                if not todo:
                    break
                if a.max_runs is not None and done_new >= a.max_runs:
                    rg.log(f"{cond}: pilot limit reached", logfile)
                    return
                n = todo[0]
                try:
                    r = rg.do_run(ep, card, cond, n, hsha)
                    page.screenshot(path=str(shots / f"{cond}_run_{n:02d}.png"), full_page=False)
                    done_new += 1
                    backoff = 180
                    sc = r.get("scores") or {}
                    rg.log(f"{cond} run {n:02d}: valid={r['valid']} choice={r['choice']} answered={len(r['raw'])} "
                           f"reasks={r['reasks']} type={sc.get('type')} {r['duration_s']} s", logfile)
                except RateLimited as e:
                    site.min_gap = min(site.min_gap + 5, 30)
                    rg.log(f"{cond} run {n:02d}: message limit ({str(e)[:120]}); run discarded, retry in {backoff // 60} min, "
                           f"then {site.min_gap:.0f} s between messages", logfile)
                    page.screenshot(path=str(shots / f"limit_{datetime.now().strftime('%Y%m%d-%H%M%S')}.png"))
                    hm = re.search(r"(\d+)\s*hours?\s*(\d+)\s*minutes?", str(e)) or re.search(r"(\d+)\s*minutes?", str(e))
                    stated = (int(hm.group(1)) * 3600 + int(hm.group(2)) * 60 if hm and hm.lastindex == 2 else
                              int(hm.group(1)) * 60 if hm else 0)
                    if stated:
                        rg.log(f"{cond}: the site states the limit lifts in {stated // 60} min; waiting that long", logfile)
                    time.sleep(max(backoff, stated + 120))
                    backoff = min(backoff * 2, 1800)
                except Exception as e:  # noqa: BLE001
                    failures[n] = failures.get(n, 0) + 1
                    rg.log(f"{cond} run {n:02d}: FAILED attempt {failures[n]} ({type(e).__name__}: {str(e)[:200]})", logfile)
                    try:
                        page.screenshot(path=str(shots / f"error_{cond}_{n:02d}_{failures[n]}.png"))
                    except Exception:  # noqa: BLE001
                        pass
                    if failures[n] >= 3:
                        rg.log(f"{cond} run {n:02d}: three failures in a row - stopping this site (needs attention)", logfile)
                        return
                    time.sleep(20)
            have = rg.existing(model_id, cond)
            rg.log(f"{cond}: done - {sum(1 for r in have.values() if r['valid'])} valid of {len(have)} runs", logfile)
        rg.log("finished", logfile)


if __name__ == "__main__":
    main()
