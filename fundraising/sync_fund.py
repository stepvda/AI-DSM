#!/usr/bin/env python3
"""Refresh the fundraiser's figures from its public GoFundMe page.

The card beside the contact copy is real HTML, not GoFundMe's iframe, so its
numbers have to come from somewhere. GoFundMe's GraphQL endpoint allows CORS
only from gofundme.com, so the browser cannot read them at page load; the
figures are server-rendered into the public page inside ``__APOLLO_STATE__``,
and this script reads them there.

    python3 fundraising/sync_fund.py
    python3 website/scripts/build_site.py

The card prints the date the figures were read, so a stale snapshot reads as
stale. Nothing is invented: if the page cannot be read this exits non-zero and
leaves the previous snapshot untouched.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / "website" / "scripts" / "fund_state.json"
SLUG = "aidsm-a-behavioural-safety-instrument-for-ai-systems"
URL = f"https://www.gofundme.com/f/{SLUG}"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/153.0.0.0 Safari/537.36 Edg/153.0.0.0")
NEXT_DATA = re.compile(
    r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S
)


def fetch(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9",
                 "Accept": "text/html,application/xhtml+xml"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        return resp.read().decode("utf8", "replace")


def find_fundraiser(node) -> dict | None:
    """Depth-first search for the Fundraiser entity in the Apollo cache."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key.startswith("Fundraiser:") and isinstance(value, dict):
                return value
            found = find_fundraiser(value)
            if found:
                return found
    elif isinstance(node, list):
        for item in node:
            found = find_fundraiser(item)
            if found:
                return found
    return None


def extract(html: str) -> dict:
    match = NEXT_DATA.search(html)
    if not match:
        raise ValueError("no __NEXT_DATA__ block on the page (layout changed, or a bot wall)")
    fund = find_fundraiser(json.loads(match.group(1)))
    if not fund:
        raise ValueError("no Fundraiser entity in the Apollo cache")

    status = fund.get("status")
    if status and status != "ACTIVE":
        raise ValueError(f"fundraiser status is {status}, not ACTIVE")

    current = fund.get("currentAmount") or {}
    goal = fund.get("goalAmount") or {}
    return {
        "slug": fund.get("slug") or SLUG,
        "title": fund.get("title"),
        "status": status,
        "currency": current.get("currencyCode") or goal.get("currencyCode") or "EUR",
        "current_amount": current.get("amount") or 0,
        "goal_amount": goal.get("amount") or 0,
        "donation_count": fund.get("donationCount") or 0,
        "donations_enabled": bool(fund.get("donationsEnabled")),
        "as_of": dt.date.today().isoformat(),
        "source": URL,
    }


def main() -> int:
    try:
        state = extract(fetch(URL))
    except (urllib.error.URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
        print(f"could not refresh fundraiser figures: {exc}", file=sys.stderr)
        print(f"left {STATE_PATH.relative_to(ROOT)} unchanged", file=sys.stderr)
        return 1

    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf8")
    print(f"wrote {STATE_PATH.relative_to(ROOT)}")
    print(f"  {state['currency']} {state['current_amount']:,} raised of "
          f"{state['currency']} {state['goal_amount']:,} "
          f"from {state['donation_count']} donation(s), read {state['as_of']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
