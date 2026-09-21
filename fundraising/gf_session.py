"""Playwright session attached to the Edge clone over CDP.

The browser is started separately (see ``run_edge.sh``) rather than through
Playwright's launcher, because Playwright forces ``--use-mock-keychain`` on
macOS, which makes the real Edge cookie-encryption key unreachable and silently
empties every stored session.
"""

from __future__ import annotations

import contextlib
from pathlib import Path

from playwright.sync_api import Browser, BrowserContext, Page, sync_playwright

CDP_URL = "http://127.0.0.1:9222"
SHOTS = Path(__file__).parent / "shots"


@contextlib.contextmanager
def edge_page():
    SHOTS.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser: Browser = pw.chromium.connect_over_cdp(CDP_URL)
        ctx: BrowserContext = browser.contexts[0]
        page: Page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            yield ctx, page
        finally:
            with contextlib.suppress(Exception):
                browser.close()  # detaches only; the browser keeps running


def goto(page: Page, url: str, wait: int = 4000) -> None:
    page.goto(url, wait_until="domcontentloaded", timeout=90_000)
    page.wait_for_timeout(wait)


def dismiss_consent(page: Page) -> None:
    """Click through any cookie-consent banner, preferring 'reject'."""
    candidates = [
        "button:has-text('Reject all')",
        "button:has-text('Reject All')",
        "button:has-text('Decline')",
        "button:has-text('Accept all')",
        "button:has-text('Accept All')",
        "button:has-text('Got it')",
        "button:has-text('I agree')",
        "[data-testid='cookie-banner'] button",
        "#onetrust-reject-all-handler",
        "#onetrust-accept-btn-handler",
    ]
    for sel in candidates:
        with contextlib.suppress(Exception):
            el = page.locator(sel).first
            if el.is_visible(timeout=800):
                el.click(timeout=3000)
                page.wait_for_timeout(1200)
                return


def settle(page: Page, ms: int = 2500) -> None:
    with contextlib.suppress(Exception):
        page.wait_for_load_state("networkidle", timeout=20_000)
    page.wait_for_timeout(ms)


def shot(page: Page, name: str) -> Path:
    path = SHOTS / f"{name}.png"
    page.screenshot(path=str(path))
    return path


def save(page: Page, name: str) -> str:
    """Persist visible text plus a full-page screenshot for inspection."""
    out = SHOTS.parent / "dump"
    out.mkdir(parents=True, exist_ok=True)
    try:
        text = page.inner_text("body")
    except Exception:
        text = ""
    (out / f"{name}.txt").write_text(text, encoding="utf8")
    full = SHOTS / f"{name}-full.png"
    with contextlib.suppress(Exception):
        page.screenshot(path=str(full), full_page=True)
    return text
