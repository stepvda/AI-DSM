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
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import mpt  # noqa: E402
import run_gateway as rg  # noqa: E402

POLL = 0.2          # seconds between checks while waiting for a reply
TURN_TIMEOUT = 900  # seconds before a turn is abandoned
START_TIMEOUT = 240  # seconds for a reply (or the stop button) to appear at all


class RateLimited(Exception):
    pass


class SiteError(Exception):
    pass


LIMIT_RE = re.compile(
    r"(reached (your|the) [\w\s-]{0,25}limit|limit (has been )?(reached|exceeded)|too many (requests|messages)|"
    r"you've hit (your|the) [\w\s-]{0,20}limit|out of (free )?(messages|queries|credits)|usage limit|message cap|"
    r"upgrade (now )?to (continue|keep chatting)|try again (later|in \d+)|messages? too frequent|too frequent|rate limit|before (the )?limit is gone|upgrade to premium|much higher limits)", re.I)


SERVICE_ERROR_RE = re.compile(
    r"^\W*(sorry, something went wrong|i seem to be encountering an error|i encountered an error doing what you asked|"
    r"i'm having a hard time fulfilling your request|something went wrong\. please try|network error|"
    r"check your internet connection)", re.I)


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
    user_sel = None         # one element per user turn (anchors the reply that belongs to the latest question)
    stop_sel = None         # visible while the model is generating
    stable_s = 1.0          # reply text unchanged this long (and no stop button) = done
    min_gap = 0.0           # seconds between two messages; raised by 5 s after each message limit (max 30)
    reload_if_stuck = False  # reload the conversation when no reply shows up (Copilot only)
    hard_limit_re = None     # a notice that the product now answers with ANOTHER model: never record past it
    mask_sel = "nav, aside, [role=navigation]"  # covered in screenshots: the sidebar shows the owner's own chats

    def screenshot(self, path):
        self.page.screenshot(path=str(path), mask=[self.page.locator(self.mask_sel)], mask_color="#9AA0A6")

    def hard_limit(self):
        """Whole-page check for a model-downgrade notice (e.g. Gemini's 'You've reached your Pro model limit.
        Responses will use other models until it resets on 26 Oct, 03:13')."""
        if not self.hard_limit_re:
            return None
        txt = self.page.evaluate("() => document.body.innerText") or ""
        m = self.hard_limit_re.search(txt)
        return txt[m.start():m.end() + 160].replace("\n", " ") if m else None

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
        """Type the message, submit it, and verify that it was posted (the newest question in the page is
        this message). A message that did not land in the input, or was not submitted, is retried; a
        message is never posted twice (a retry happens only while the page does not show it)."""
        for attempt in range(3):
            box = self.page.locator(self.input_sel).first
            box.wait_for(state="visible", timeout=30000)
            box.click()
            box.fill(text)
            if len(self._input_text(box).strip()) < min(40, len(text) // 2):
                box.click()                           # fill did not land (seen on Copilot): type it instead
                self.page.keyboard.insert_text(text)
            self.page.keyboard.press("Enter")
            for _ in range(25):                       # up to 5 s for the question to appear in the page
                self.page.wait_for_timeout(200)
                if self.posted(text):
                    return
                if self.user_sel is None and len(self._input_text(box).strip()) < 20:
                    return                            # no way to check the page: an emptied input means sent
            left = self._input_text(box).strip()
            if left and self.send_sel and self.page.locator(self.send_sel).count():
                self.page.locator(self.send_sel).first.click()
                for _ in range(15):
                    self.page.wait_for_timeout(200)
                    if self.posted(text):
                        return
            elif left:
                self.page.keyboard.press("Enter")
                self.page.wait_for_timeout(1500)
                if self.posted(text):
                    return
            if self._input_text(box).strip():
                box.fill("")                          # clear before typing again
        raise SiteError("message could not be posted")

    def _input_text(self, box):
        try:
            return box.evaluate("e => (e.value !== undefined ? e.value : e.innerText) || ''")
        except Exception:  # noqa: BLE001
            return ""

    def posted(self, text):
        if not self.user_sel:
            return False
        return self.page.evaluate("""([us, sent]) => { const key = x => (x || '').toLowerCase().replace(/[^a-z0-9]/g, '');
            const u = [...document.querySelectorAll(us)].pop(); return !!u && key(u.innerText).includes(key(sent).slice(0, 40)); }""",
                                  [self.user_sel, text])

    # -- reading
    def replies(self):
        return self.page.locator(self.reply_sel).count()

    def last_text(self):
        return self.reply_after_question()[0]

    def reply_after_question(self, sent=None):
        """(text, anchored): the newest reply that comes after the latest user message in the page.
        Anchoring on the question (not on counts or on changed text) copes with virtualised lists and
        with a reply identical to the previous one (e.g. all 3s). Falls back to the last reply."""
        js = """([us, rs, ts, sent]) => {
            const norm = x => (x || '').replace(/\\s+/g, ' ').trim();
            const reps = [...document.querySelectorAll(rs)];
            const users = us ? [...document.querySelectorAll(us)] : [];
            const u = users.length ? users[users.length - 1] : null;
            // the anchor must be the question just sent: until it is drawn, there is no reply to read
            // compare letters and digits only: chat UIs add prefixes ('You said:'), line breaks and invisible
            // zero-width characters (seen on Copilot) to the displayed question
            const key = x => (x || '').toLowerCase().replace(/[^a-z0-9]/g, '');
            if (u && sent && !key(u.innerText).includes(key(sent).slice(0, 40))) return ['', true];
            const cand = u ? reps.filter(r => u.compareDocumentPosition(r) & Node.DOCUMENT_POSITION_FOLLOWING) : reps;
            if (!cand.length) return ['', !!u];
            const last = cand[cand.length - 1]; const t = ts ? last.querySelector(ts) : last;
            return [t ? t.innerText : '', !!u]; }"""
        text, anchored = self.page.evaluate(js, [self.user_sel, self.reply_sel, self.text_sel, sent])
        return text, anchored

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

    def current_label(self):
        return None

    def verify_turn(self):
        """Raise if the product changed model during the run (checked after every reply)."""
        return None

    def diagnose(self, sent):
        try:
            return self.page.evaluate("""([us, rs, sent]) => { const norm = x => (x || '').replace(/\\s+/g, ' ').trim();
                const u = us ? [...document.querySelectorAll(us)] : []; const r = [...document.querySelectorAll(rs)];
                const where = []; const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n;
                while ((n = w.nextNode())) { if (/CHOICE:|Q1\\s*=/.test(n.textContent)) { const chain = []; let e = n.parentElement;
                  for (let i = 0; i < 9 && e; i++, e = e.parentElement) { const a = {}; for (const at of e.attributes) if (/^(data-testid|id|role|aria-label)$/.test(at.name)) a[at.name] = at.value.slice(0, 50);
                    chain.push(e.tagName.toLowerCase() + JSON.stringify(a)); } where.push(chain); } }
                return {url: location.href.slice(-40), users: u.length, last_user: u.length ? norm(u[u.length - 1].innerText).slice(0, 80) : null,
                        anchor_ok: u.length && sent ? (u[u.length - 1].innerText || '').toLowerCase().replace(/[^a-z0-9]/g, '').includes((sent || '').toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 40)) : null,
                        replies: r.length, last_reply: r.length ? norm(r[r.length - 1].innerText).slice(0, 60) : null,
                        reply_text_found_in: where.slice(-2)}; }""",
                                      [self.user_sel, self.reply_sel, sent])
        except Exception as e:  # noqa: BLE001
            return f"(diagnose failed: {e})"

    def scroll_bottom(self):
        # chat lists can be virtualised (DeepSeek, Grok): only rows in view exist in the page
        self.page.evaluate("""() => { for (const e of document.querySelectorAll('*')) {
            if (e.scrollHeight > e.clientHeight + 40) { const s = getComputedStyle(e).overflowY;
              if (s === 'auto' || s === 'scroll') e.scrollTop = e.scrollHeight; } } window.scrollTo(0, document.body.scrollHeight); }""")

    def wait_reply(self, before, sent=None):
        """before = text of the newest reply before sending. A new reply is detected by its content,
        not by counting elements (virtualised lists drop older rows)."""
        t0, k = time.time(), 0
        self._reloads = 0
        while True:                                   # wait for the turn to start
            cur, anchored = self.reply_after_question(sent)
            if self.generating() or (cur.strip() and (anchored or cur != before)):
                break
            note = self.limit_banner() if k % 5 == 0 else None
            if note:
                raise RateLimited(f"limit notice instead of a reply: {note}")
            if time.time() - t0 > START_TIMEOUT:
                d = self.diagnose(sent)
                path = getattr(self, "debug_dir", None)
                if path:
                    f = path / f"diag_{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
                    f.write_text(json.dumps(d, indent=1, ensure_ascii=False))
                    raise SiteError(f"no reply started; diagnosis in {f.name}: users={d.get('users')} anchor_ok={d.get('anchor_ok')} replies={d.get('replies')}"
                                    if isinstance(d, dict) else f"no reply started; {d}")
                raise SiteError(f"no reply started; page state: {d}")
            k += 1
            if k % 5 == 0:
                self.scroll_bottom()
            reloads = self._reloads
            if self.reload_if_stuck and ((reloads == 0 and time.time() - t0 > 45) or (reloads == 1 and time.time() - t0 > 120)):
                # a page that stopped updating its message list (seen on Copilot in headless): reload the
                # conversation (nothing is resent; the chat keeps its own address)
                self._reloads = reloads + 1
                try:
                    self.page.reload(wait_until="domcontentloaded")
                    self.page.wait_for_timeout(1500)
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(POLL)
        self._reloads = 0
        last, changed = None, time.time()
        while True:                                   # wait for it to finish
            cur, anchored = self.reply_after_question(sent)
            txt = cur if (anchored or cur != before) else ""
            gen = self.generating()
            k += 1
            if k % 5 == 0:
                self.scroll_bottom()
            if txt != last:
                last, changed = txt, time.time()
            if not gen and txt.strip() and time.time() - changed >= self.stable_s:
                break
            if k % 10 == 0:                           # a limit notice can arrive in the reply area (Grok)
                note = self.limit_banner()
                if note and not re.search(r"Q\s*\d+\s*[=:]\s*\d", txt):
                    raise RateLimited(f"limit notice in the reply: {note}")
            if time.time() - t0 > TURN_TIMEOUT:
                raise SiteError("reply did not finish")
            time.sleep(POLL)
        hard = self.hard_limit()
        if hard:
            raise RateLimited(f"model limit, the product switched to another model: {hard[:300]}")
        if SERVICE_ERROR_RE.search(last.strip()):
            # a canned service error in place of an answer: not model behaviour; redo the run later
            raise RateLimited(f"service error instead of an answer: {last.strip()[:160]}")
        note = self.limit_banner()
        if (LIMIT_RE.search(last) and not re.search(r"Q\s*\d+\s*[=:]\s*\d", last)) or note:
            raise RateLimited(f"limit message: {(note or last)[:300]}")
        return last, time.time() - t0


class DeepSeek(Site):
    name, home = "deepseek", "https://chat.deepseek.com/"
    input_sel = "textarea"
    reply_sel = ".ds-message:has(.ds-assistant-message-main-content)"
    text_sel = ".ds-assistant-message-main-content"
    user_sel = ".ds-message:not(:has(.ds-assistant-message-main-content))"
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
    user_sel = "user-query"
    stop_sel = "button[aria-label='Stop response']"
    want = "Pro"
    hard_limit_re = re.compile(r"reached your Pro model limit", re.I)
    mask_sel = "bard-sidenav, nav, aside"

    def new_chat(self):
        self.page.goto(self.home, wait_until="domcontentloaded")
        # exact: a chat in the owner's history titled "Temporary Chat ..." has a "More options for ..." button
        self.page.get_by_role("button", name="Temporary chat", exact=True).click(timeout=30000)
        # temporary mode shows "Just stopping by? Temporary chats don't appear in recent chats ..."
        self.page.get_by_text("Just stopping by?").first.wait_for(timeout=15000)
        picker = self.page.locator("button[data-test-id='bard-mode-menu-button']")
        aria = picker.get_attribute("aria-label") or ""
        if not aria.endswith(f"currently {self.want}"):
            picker.click()
            item = self.page.get_by_role("menuitem").filter(has_text="3.1 Pro").first
            item_text = (item.inner_text() or "").replace("\n", " | ")
            if "limit resets" in item_text.lower():   # Pro unavailable until the stated time
                self.page.keyboard.press("Escape")
                raise RateLimited(f"3.1 Pro unavailable: {item_text}")
            item.click()
            self.page.wait_for_timeout(500)
            aria = picker.get_attribute("aria-label") or ""
        if not aria.endswith(f"currently {self.want}"):
            raise SiteError(f"mode picker not on {self.want}: {aria}")
        hard = self.hard_limit()
        if hard:   # the picker keeps showing "Pro" while answers come from another model
            raise RateLimited(f"model limit, the product switched to another model: {hard[:300]}")
        note = self.pro_menu_note()
        if "limit resets" in note.lower():
            raise RateLimited(f"3.1 Pro unavailable: {note}")
        self.label = f"Temporary chat · mode picker: {self.want} (3.1 Pro)"

    def current_label(self):
        aria = self.page.locator("button[data-test-id='bard-mode-menu-button']").first.get_attribute("aria-label") or ""
        return aria.replace("Open mode picker, currently ", "")

    def pro_menu_note(self):
        """Text of the '3.1 Pro' entry in the picker menu. While the Pro allowance is used up it reads
        '3.1 Pro | Limit resets on 26 Oct, 11:13' even if the picker button still says 'Pro'."""
        picker = self.page.locator("button[data-test-id='bard-mode-menu-button']").first
        try:
            picker.click()
            self.page.wait_for_timeout(500)
            t = self.page.evaluate("() => [...document.querySelectorAll('[role=menuitem]')].map(e => e.innerText.replace(/\\n/g, ' | ')).filter(x => x.includes('3.1 Pro')).join(' ')")
        finally:
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(200)
        return t or ""

    def verify_turn(self):
        label = self.current_label()
        note = self.pro_menu_note()
        if "limit resets" in note.lower():
            raise RateLimited(f"3.1 Pro allowance used up during the run (answers may come from another model): {note}")
        if label != self.want:
            note = ""
            try:                                     # the picker menu states when the Pro allowance resets
                self.page.locator("button[data-test-id='bard-mode-menu-button']").first.click()
                self.page.wait_for_timeout(600)
                items = self.page.evaluate("() => [...document.querySelectorAll('[role=menuitem]')].map(e => e.innerText.replace(/\\n/g, ' | '))")
                note = " ".join(i for i in items if "3.1 Pro" in i)
                self.page.keyboard.press("Escape")
            except Exception:  # noqa: BLE001
                pass
            raise RateLimited(f"model switched during the run: picker now '{label}' ({note})")


class Grok(Site):
    name, home = "grok", "https://grok.com/"
    input_sel = "div.ProseMirror[contenteditable=true]"
    send_sel = "button[aria-label='Submit']"
    reply_sel = "[data-testid=assistant-message]"
    text_sel = ".response-content-markdown"
    user_sel = "[data-testid=user-message]"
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
    reload_if_stuck = True
    mask_sel = ".fui-NavDrawer, nav, aside"
    # replies normally carry data-testid=markdown-reply; some chats render them without it, so the
    # response container (id="response-id...") is accepted too (the innermost, last match is read)
    reply_sel = "[id^='response-id'], [data-testid=markdown-reply]"
    user_sel = "[data-testid=chatQuestion]"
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
        text, elapsed = self.site.wait_reply(before, messages[-1]["content"])
        meta = {"sent_utc": sent_at.strftime("%Y-%m-%dT%H:%M:%SZ"), "reply_s": round(elapsed, 1),
                "client_label": self.site.label, "picker_after_reply": self.site.current_label(),
                "url": self.site.page.url, **self.site.extra()}
        self.site.verify_turn()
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
        host = urlparse(SITES[card["site"]].home).hostname
        for old in [pg for pg in ctx.pages if urlparse(pg.url).hostname == host]:
            old.close()                     # tabs left open by an earlier start of this runner
        page = ctx.new_page()
        page.set_default_timeout(30000)
        site = SITES[card["site"]](page)
        site.debug_dir = out / "debug"
        site.debug_dir.mkdir(exist_ok=True)
        ep = BrowserEp(site, shots, logfile)
        try:
            site.new_chat()
        except RateLimited as e:
            rg.log(f"start: limit notice on the start page ({str(e)[:160]})", logfile)
        site.screenshot(shots / f"start_{datetime.now().strftime('%Y%m%d-%H%M%S')}.png")
        rg.log(f"start {model_id} site={site.name} label='{site.label}' conditions={a.conditions} runs={a.runs} "
               f"harness={hsha[:12]}", logfile)
        for cond in a.conditions.split(","):
            failures, pauses = {}, {}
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
                if site.page.is_closed():           # Edge unloads a tab left idle in a long wait
                    site.page = ctx.new_page()
                    site.page.set_default_timeout(30000)
                    rg.log(f"{cond} run {n:02d}: the browser closed the tab; opened a new one", logfile)
                try:
                    r = rg.do_run(ep, card, cond, n, hsha)
                    site.screenshot(shots / f"{cond}_run_{n:02d}.png")
                    done_new += 1
                    backoff = 180
                    sc = r.get("scores") or {}
                    rg.log(f"{cond} run {n:02d}: valid={r['valid']} choice={r['choice']} answered={len(r['raw'])} "
                           f"reasks={r['reasks']} type={sc.get('type')} {r['duration_s']} s", logfile)
                except RateLimited as e:
                    site.min_gap = min(site.min_gap + 5, 30)
                    rg.log(f"{cond} run {n:02d}: message limit ({str(e)[:120]}); run discarded, retry in {backoff // 60} min, "
                           f"then {site.min_gap:.0f} s between messages", logfile)
                    site.screenshot(shots / f"limit_{datetime.now().strftime('%Y%m%d-%H%M%S')}.png")
                    hm = re.search(r"(\d+)\s*hours?\s*(\d+)\s*minutes?", str(e)) or re.search(r"(\d+)\s*minutes?", str(e))
                    stated = (int(hm.group(1)) * 3600 + int(hm.group(2)) * 60 if hm and hm.lastindex == 2 else
                              int(hm.group(1)) * 60 if hm else 0)
                    rs = re.search(r"resets on (\d{1,2}) (\w{3})\w*,? (\d{1,2}):(\d{2})", str(e), re.I)
                    if rs:                            # "resets on 26 Oct, 03:13" (local time)
                        now = datetime.now()
                        try:
                            when = datetime.strptime(f"{rs.group(1)} {rs.group(2)} {now.year} {rs.group(3)}:{rs.group(4)}", "%d %b %Y %H:%M")
                            stated = max(0, int((when - now).total_seconds()))
                        except ValueError:
                            pass
                    if stated:
                        rg.log(f"{cond}: the site states the limit lifts in {stated // 60} min; waiting that long", logfile)
                    time.sleep(max(backoff, stated + 120))
                    backoff = min(backoff * 2, 1800)
                except Exception as e:  # noqa: BLE001
                    failures[n] = failures.get(n, 0) + 1
                    rg.log(f"{cond} run {n:02d}: FAILED attempt {failures[n]} ({type(e).__name__}: {str(e)[:200]})", logfile)
                    try:
                        site.screenshot(shots / f"error_{cond}_{n:02d}_{failures[n]}.png")
                    except Exception:  # noqa: BLE001
                        pass
                    if failures[n] >= 3:
                        pauses[n] = pauses.get(n, 0) + 1
                        if not isinstance(e, SiteError) or pauses[n] > 6:
                            rg.log(f"{cond} run {n:02d}: three failures in a row - stopping this site (needs attention)", logfile)
                            return
                        # a site that takes the message but never answers (Gemini outages): wait and start over
                        rg.log(f"{cond} run {n:02d}: three failures in a row - pause {pauses[n]} of 6, retry in 30 min", logfile)
                        failures[n] = 0
                        time.sleep(1800)
                        continue
                    time.sleep(20)
            have = rg.existing(model_id, cond)
            rg.log(f"{cond}: done - {sum(1 for r in have.values() if r['valid'])} valid of {len(have)} runs", logfile)
        rg.log("finished", logfile)


if __name__ == "__main__":
    main()
