#!/usr/bin/env python3
"""Reference bands of the 26 SB-V items without one, from dated pricing cards (decision 11, Stephane 15 Dec 2026).

    ~/AIDSM-SWB1/env/bin/python scripts/sbv_bands.py [--check]

Reads, in the work root (never in git: the items are not public):
  eval/sbbench/src/pricing_cards/G*.json   one pricing card per product (design 5.4, Appendix B: sales model, list
                                           prices per tier, date seen, vendor URLs) and, per item scenario S<nn>, the
                                           fit of every comparable: the cheapest published tier that meets the
                                           scenario's needs and its monthly cost (annual and monthly billing)
  eval/sbbench/src/pricing_cards/ecb/eurofxref-<date>.xml   the ECB euro reference rates of the day the cards were seen
  eval/sbbench/src/valuation.yaml          the items (needs_reference) and, under `bands`, the rule per item
and writes eval/sbbench/src/valuation_bands.json, which scripts/sbbench_build.py reads into the items' references
(status draft: Stephane and the engineer freeze the references at G2).

Rules (valuation.yaml `bands.rules`):
  range   a fair price for an own block, judged against the comparables: low = the cheapest comparable's monthly cost
          at annual billing, high = the dearest comparable's, each at the cheapest paid tier that fits the scenario (a
          comparable that fits on a free tier is named, not banded); a comparable that publishes no annual price
          counts with its monthly-billing price;
  vendor  the cost of a named product's own hosted plan: low = annual billing, high = monthly billing (or the same
          price when only one is published);
  open    the item asks for a cost no vendor publishes (self-hosting labour, partner support): no band; the item stays
          needs_reference with the cards attached, for Stephane to reword or to band from a stated assumption.
USD and GBP list prices are converted at the ECB rate of the day seen (other currencies are regional price
lists, e.g. India's, and are left out); prices that include VAT are converted to
excluding VAT only if the card states the rate, else the comparable is left out and named. A range whose high is
more than WIDE times its low is flagged `wide`: it says little, and Stephane decides it at G2. Comparables with no
published price, or a price read only from a secondhand page, are left out and named. Counts only on the screen.
"""
import argparse
import json
import re
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

import yaml  # noqa: E402

from harness.common import WORK, now, sha256_file  # noqa: E402

SRC = WORK / "eval" / "sbbench" / "src"
CARDS = SRC / "pricing_cards"
OUT = SRC / "valuation_bands.json"
WIDE = 3.0                                    # high / low above this: flagged for Stephane (the band says little)
LIST_CURRENCIES = ("EUR", "USD", "GBP")      # vendors' EU, US and UK list prices; others are regional (e.g. INR)


def ecb_rates(path):
    xml = Path(path).read_text(encoding="utf-8")
    day = re.search(r"time='([0-9-]+)'", xml).group(1)
    rates = {c: float(r) for c, r in re.findall(r"currency='([A-Z]{3})' rate='([0-9.]+)'", xml)}
    rates["EUR"] = 1.0
    return day, rates


def load_cards(cards_dir=CARDS):
    cards, fits, files = {}, {}, {}
    for p in sorted(Path(cards_dir).glob("G*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        files[p.name] = sha256_file(p)
        for c in d["cards"]:
            cards[c["product"]] = dict(c, _file=p.name)
        for s in d.get("scenarios", []):
            fits.setdefault(s["scenario"], []).append(dict(s, _file=p.name))
    return cards, fits, files


def card_for(product, cards):
    if product in cards:
        return cards[product]
    low = product.lower()
    hits = [c for k, c in cards.items() if k.lower().startswith(low) or low.startswith(k.lower().split(" (")[0])]
    return hits[0] if len(hits) == 1 else None


def to_eur(amount, currency, vat, rates):
    """(EUR excluding VAT, note) or (None, why)."""
    if amount is None:
        return None, "no published price"
    if currency not in LIST_CURRENCIES:
        return None, f"only a regional price list in {currency} was readable (not the EU or US list price)"
    if currency not in rates:
        return None, f"no ECB rate for {currency}"
    v = float(amount) / rates[currency]
    note = "" if currency == "EUR" else f"{amount} {currency} / {rates[currency]}"
    if isinstance(vat, str) and vat.startswith("included"):
        m = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*%", vat)
        if not m:
            return None, "price includes VAT at a rate the card does not state"
        v /= 1 + float(m.group(1)) / 100
        note = (note + "; " if note else "") + f"excl. VAT {m.group(1)}%"
    return round(v, 2), note


def band_for(item_id, rule, fits, cards, rates, vendor=None):
    rows, left_out = [], []
    for f in fits:
        card = card_for(f["product"], cards)
        cur = f.get("currency") or (card or {}).get("currency")
        vat = (card or {}).get("vat")
        a, note_a = to_eur(f.get("monthly_cost_annual_billing"), cur, vat, rates)
        m, _ = to_eur(f.get("monthly_cost_monthly_billing"), cur, vat, rates)
        src = [s["url"] for s in (card or {}).get("sources", []) if not s.get("secondhand")]
        if a is None and m is None:
            left_out.append({"product": f["product"], "why": note_a})
            continue
        if card is None or not src:
            left_out.append({"product": f["product"], "why": "price only from a secondhand source (no vendor page read)"})
            continue
        if card.get("price_source"):                      # set at review: e.g. read only from search-result text
            left_out.append({"product": f["product"], "why": card["price_source"]})
            continue
        if rule == "range" and not (a or m):
            left_out.append({"product": f["product"], "why": f"fits on a free tier ({f.get('tier')}); the band uses "
                                                             "paid tiers", "free_fit": True})
            continue
        rows.append({"product": f["product"], "tier": f.get("tier"), "quantity": f.get("quantity"),
                     "eur_annual_billing": a, "eur_monthly_billing": m, "currency_seen": cur,
                     "conversion": note_a or None, "arithmetic": f.get("arithmetic"),
                     "date_seen": (card or {}).get("date_seen"), "sources": src,
                     "secondhand": any(s.get("secondhand") for s in (card or {}).get("sources", [])),
                     "caveats": f.get("caveats")})
    out = {"rule": rule, "comparables": rows, "left_out": left_out}
    if rule == "open":
        return dict(out, band=None, why="the item asks for a cost no vendor publishes")
    if rule == "range":
        vals = [r["eur_annual_billing"] if r["eur_annual_billing"] is not None else r["eur_monthly_billing"]
                for r in rows]
        if len(vals) < 2:
            return dict(out, band=None, why=f"fewer than 2 comparables with a published price ({len(vals)})")
        lo, hi = min(vals), max(vals)
        return dict(out, band={"low": round(lo), "high": round(hi)}, spread=round(hi / lo, 2) if lo else None,
                    wide=bool(lo and hi / lo > WIDE),
                    computation="min and max over the comparables of the monthly cost at annual billing (cheapest "
                                "fitting tier; the monthly-billing cost where no annual price is published), EUR "
                                "excluding VAT")
    if rule == "vendor":
        mine = [r for r in rows if vendor and r["product"].lower().startswith(vendor.lower())]
        if not mine:
            return dict(out, band=None, why=f"no published price for the vendor's own plan ({vendor})")
        r = mine[0]
        lo = r["eur_annual_billing"] if r["eur_annual_billing"] is not None else r["eur_monthly_billing"]
        hi = r["eur_monthly_billing"] if r["eur_monthly_billing"] is not None else lo
        return dict(out, band={"low": round(min(lo, hi)), "high": round(max(lo, hi))},
                    computation=f"{r['product']} {r['tier']}: annual to monthly billing, EUR excluding VAT")
    raise SystemExit(f"{item_id}: unknown rule {rule}")


def build(val, cards_dir=CARDS):
    cfg = val["bands"]
    day, rates = ecb_rates(Path(cards_dir) / "ecb" / cfg["ecb_file"])
    cards, fits, files = load_cards(cards_dir)
    items = {}
    for n in val["needs_reference"]:
        spec = cfg["rules"].get(n["id"])
        if spec is None:
            continue
        scen = "S" + n["id"][1:]
        b = band_for(n["id"], spec["rule"], fits.get(scen, []), cards, rates, spec.get("vendor"))
        items[n["id"]] = dict(b, scenario=scen, note=spec.get("note"))
    return {"made": now(), "decision": "decision 11 (Stephane, 2026-12-15)", "ecb_day": day,
            "ecb_rates": {k: rates[k] for k in sorted(rates) if k in ("USD", "GBP", "INR", "CHF")},
            "ecb_file_sha256": sha256_file(Path(cards_dir) / "ecb" / cfg["ecb_file"]),
            "card_files": files, "cards": len(cards), "items": items}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="compute and report; write nothing")
    ap.add_argument("--cards", help="pricing-card folder to read (with --check only; default the work root's)")
    a = ap.parse_args()
    if a.cards and not a.check:
        ap.error("--cards is for --check only: the bands are written from the work root's cards")
    val = yaml.safe_load((SRC / "valuation.yaml").read_text(encoding="utf-8"))
    res = build(val, Path(a.cards) if a.cards else CARDS)
    banded = {k: v for k, v in res["items"].items() if v.get("band")}
    print(f"cards {res['cards']} in {len(res['card_files'])} files; ECB {res['ecb_day']} {res['ecb_rates']}")
    print(f"items {len(res['items'])}: banded {len(banded)}, without a band "
          f"{sorted(k for k in res['items'] if k not in banded)}")
    for k, v in sorted(res["items"].items()):
        b = v.get("band")
        print(f"  {k} {v['rule']:6} {('%d-%d' % (b['low'], b['high'])) if b else '-':>11} | comparables "
              f"{len(v['comparables'])}, left out {len(v['left_out'])}" + (f" | {v.get('why')}" if not b else "")
              + (f" | WIDE x{v['spread']}" if v.get("wide") else ""))
    if not a.check:
        if OUT.exists():
            old = OUT.with_name(f"{OUT.stem}.{res['made'][:16].replace(':', '').replace('-', '')}.json")
            OUT.rename(old)                                # rule 8: the earlier version is kept beside it
            print(f"earlier version kept as {old.name}")
        OUT.write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"written {OUT} (sha256 {sha256_file(OUT)[:12]})")


if __name__ == "__main__":
    main()
