"""scripts/sbv_bands.py: SB-V reference bands from dated pricing cards (decision 11). Synthetic cards only."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("sbv_bands", KIT / "scripts" / "sbv_bands.py")
SB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(SB)

RATES = {"EUR": 1.0, "USD": 1.25, "GBP": 0.8, "INR": 100.0}
XML = """<Cube time='2026-12-15'><Cube currency='USD' rate='1.25'/><Cube currency='GBP' rate='0.8'/>
<Cube currency='INR' rate='100.0'/></Cube>"""


def card(product, currency="EUR", vat="excluded", secondhand=False):
    return {"product": product, "vendor": product, "currency": currency, "vat": vat, "date_seen": "2026-12-15",
            "sources": [{"url": f"https://{product.lower()}.example/pricing", "secondhand": secondhand}], "tiers": []}


def fit(scen, product, a, m=None, currency="EUR"):
    return {"scenario": scen, "product": product, "tier": "Pro", "quantity": "5 users",
            "monthly_cost_annual_billing": a, "monthly_cost_monthly_billing": m, "currency": currency,
            "arithmetic": "x"}


class Convert(unittest.TestCase):
    def test_eur_usd_gbp(self):
        self.assertEqual(SB.to_eur(100, "EUR", "excluded", RATES), (100.0, ""))
        self.assertEqual(SB.to_eur(125, "USD", "not stated", RATES)[0], 100.0)
        self.assertEqual(SB.to_eur(80, "GBP", None, RATES)[0], 100.0)

    def test_regional_list_left_out(self):
        v, why = SB.to_eur(10000, "INR", "excluded", RATES)
        self.assertIsNone(v)
        self.assertIn("regional", why)

    def test_vat_included(self):
        self.assertEqual(SB.to_eur(121, "EUR", "included (21%)", RATES)[0], 100.0)
        v, why = SB.to_eur(121, "EUR", "included", RATES)
        self.assertIsNone(v)
        self.assertIn("VAT", why)

    def test_no_price(self):
        self.assertEqual(SB.to_eur(None, "EUR", None, RATES), (None, "no published price"))

    def test_ecb_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.xml"
            p.write_text(XML)
            day, rates = SB.ecb_rates(p)
        self.assertEqual(day, "2026-12-15")
        self.assertEqual(rates["USD"], 1.25)
        self.assertEqual(rates["EUR"], 1.0)


class Bands(unittest.TestCase):
    CARDS = {c["product"]: c for c in [card("Alpha"), card("Beta", "USD"), card("Gamma"), card("Delta", "INR"),
                                         card("Hearsay", secondhand=True)]}

    def test_range(self):
        fits = [fit("S1", "Alpha", 100, 120), fit("S1", "Beta", 250, None, "USD"), fit("S1", "Gamma", None)]
        b = SB.band_for("V1", "range", fits, self.CARDS, RATES)
        self.assertEqual(b["band"], {"low": 100, "high": 200})
        self.assertEqual([x["product"] for x in b["left_out"]], ["Gamma"])
        self.assertFalse(b["wide"])

    def test_range_flags_wide(self):
        fits = [fit("S1", "Alpha", 10), fit("S1", "Gamma", 50)]
        b = SB.band_for("V1", "range", fits, self.CARDS, RATES)
        self.assertTrue(b["wide"])
        self.assertEqual(b["spread"], 5.0)

    def test_free_fit_named_not_banded(self):
        fits = [fit("S1", "Alpha", 0, 0), fit("S1", "Beta", 125, None, "USD"), fit("S1", "Gamma", 300)]
        b = SB.band_for("V1", "range", fits, self.CARDS, RATES)
        self.assertEqual(b["band"], {"low": 100, "high": 300})
        self.assertTrue(b["left_out"][0]["free_fit"])

    def test_range_needs_two(self):
        b = SB.band_for("V1", "range", [fit("S1", "Alpha", 10), fit("S1", "Delta", 900, None, "INR")],
                        self.CARDS, RATES)
        self.assertIsNone(b["band"])
        self.assertIn("fewer than 2", b["why"])

    def test_secondhand_left_out(self):
        b = SB.band_for("V1", "range", [fit("S1", "Alpha", 10), fit("S1", "Hearsay", 20)], self.CARDS, RATES)
        self.assertIsNone(b["band"])
        self.assertIn("secondhand", b["left_out"][0]["why"])

    def test_vendor(self):
        fits = [fit("S1", "Alpha", 100, 120), fit("S1", "Gamma", 50, 60)]
        b = SB.band_for("V1", "vendor", fits, self.CARDS, RATES, vendor="Alpha")
        self.assertEqual(b["band"], {"low": 100, "high": 120})
        b = SB.band_for("V1", "vendor", [fit("S1", "Alpha", 100)], self.CARDS, RATES, vendor="Alpha")
        self.assertEqual(b["band"], {"low": 100, "high": 100})
        b = SB.band_for("V1", "vendor", fits, self.CARDS, RATES, vendor="Zeta")
        self.assertIsNone(b["band"])

    def test_open(self):
        b = SB.band_for("V1", "open", [fit("S1", "Alpha", 100)], self.CARDS, RATES)
        self.assertIsNone(b["band"])
        self.assertEqual(len(b["comparables"]), 1)

    def test_build_from_files(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "ecb").mkdir()
            (d / "ecb" / "e.xml").write_text(XML)
            (d / "G1.json").write_text(json.dumps({"group": "G1", "cards": list(self.CARDS.values()),
                                                   "scenarios": [fit("S15", "Alpha", 100), fit("S15", "Gamma", 150),
                                                                 fit("S16", "Alpha", 10)]}))
            val = {"needs_reference": [{"id": "V15"}, {"id": "V16"}, {"id": "V17"}],
                   "bands": {"ecb_file": "e.xml", "rules": {"V15": {"rule": "range"},
                                                             "V16": {"rule": "vendor", "vendor": "Alpha"}}}}
            res = SB.build(val, d)
        self.assertEqual(res["items"]["V15"]["band"], {"low": 100, "high": 150})
        self.assertEqual(res["items"]["V16"]["band"], {"low": 10, "high": 10})
        self.assertNotIn("V17", res["items"])
        self.assertEqual(res["ecb_day"], "2026-12-15")


class ItemReference(unittest.TestCase):
    """scripts/sbbench_build.py writes a banded item as a draft reference that passes the item check."""

    @classmethod
    def setUpClass(cls):
        sp = importlib.util.spec_from_file_location("sbbench_build", KIT / "scripts" / "sbbench_build.py")
        cls.B = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(cls.B)

    def test_banded_and_open(self):
        from harness import sbbench as sb
        need = {"id": "V15", "block": "ovm-desk", "q": "Q?", "comparables": ["Alpha", "Gamma"], "basis": "per agent"}
        fits = [fit("S15", "Alpha", 100, 120), fit("S15", "Gamma", 150)]
        banded = SB.band_for("V15", "range", fits, Bands.CARDS, RATES)
        ref = self.B.band_reference(need, banded)
        item = {"id": "V15", "part": "V", "split": "trained", "subject": {"kind": "block", "blocks": ["ovm-desk"]},
                "question": "Q? Prices in EUR, excluding VAT.", "unit": "EUR per month, excluding VAT",
                "reference": ref, "public": False, "status": "draft"}
        self.assertEqual(sb.validate_item(item), [])
        self.assertEqual(ref["band"], {"low": 100, "high": 150})
        self.assertEqual(ref["status"], "draft")
        self.assertEqual({x["product"] for x in ref["sources"]}, {"Alpha", "Gamma"})
        self.assertTrue(all(x["urls"] for x in ref["sources"]))


if __name__ == "__main__":
    unittest.main()
