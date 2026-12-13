"""Tests for the explainability/presentation layer (pure, no DB) and the frontend data rule."""
import re
import unittest
from pathlib import Path

from backend.config import CONFIG
from backend.seed.demo_data import SCORE_DATES, generate_demo_vendors
from backend.services import views
from backend.services.demo import pick_featured_pair
from backend.services.inmemory import build_state, score_at
from backend.services.metric_catalog import fmt_value
from backend.utils.calculations import indian_group, indianize

FRONT = Path(__file__).resolve().parent.parent / "frontend"


class Views(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dv = {v.key: v for v in generate_demo_vendors()}
        cls.a = {k: score_at(build_state(v), SCORE_DATES[-1]) for k, v in cls.dv.items()}

    def test_every_archetype_scores_dynamically(self):
        self.assertEqual(len(self.a), 7)
        for k, a in self.a.items():
            comps = views.component_views(a)
            self.assertEqual([c["key"] for c in comps], ["business_activity", "cash_flow_health", "transaction_integrity", "credit_capacity"], k)
            for c in comps:
                self.assertTrue(c["highlights"] and c["summary"] and c["metrics"], (k, c["key"]))
                self.assertEqual(c["score"], a.result.components[c["key"]])
            self.assertEqual(sum(c["weight_pct"] for c in comps), 100)
            self.assertAlmostEqual(sum(c["points"] for c in comps), a.result.overall, delta=1.0)  # points explain the score
        self.assertEqual(len({a.result.overall for a in self.a.values()}), 7)  # no two archetypes collapse to one score

    def test_component_highlights_use_the_vendors_own_numbers(self):
        a = self.a["healthy"]
        cf = next(c for c in views.component_views(a) if c["key"] == "cash_flow_health")
        self.assertIn(indianize(f"₹{a.summary.avg_surplus:,.0f}"), " ".join(cf["highlights"]))
        ba = next(c for c in views.component_views(a) if c["key"] == "business_activity")
        self.assertIn(f"{a.summary.avg_active_days:.0f} active business days", ba["highlights"][0])

    def test_integrity_signals_and_language(self):
        good, bad = views.integrity_view(self.a["healthy"]), views.integrity_view(self.a["circular"])
        st = lambda v, k: next(s for s in v["signals"] if s["key"] == k)["status"]
        self.assertEqual(st(good, "circular"), "GOOD"); self.assertEqual(st(bad, "circular"), "WATCH")
        self.assertEqual(st(bad, "top1_share"), "WATCH"); self.assertEqual(st(good, "unique_payers"), "GOOD")
        self.assertEqual(len(good["signals"]), 7)
        for v in (good, bad):
            blob = " ".join(s["why"] + s["label"] for s in v["signals"]).lower() + v["explanation"].lower()
            self.assertNotIn("fraud", blob)
        self.assertIn("potential circular activity", " ".join(s["why"] for s in bad["signals"]).lower())

    def test_dormant_status_follows_engine_flag(self):
        for a in self.a.values():
            d = next(s for s in views.integrity_view(a)["signals"] if s["key"] == "dormant")
            if a.integrity.dormant_period_flag:
                self.assertNotEqual(d["status"], "GOOD")

    def test_confidence_is_separate_from_score(self):
        for a in self.a.values():
            cv = views.confidence_view(a)
            self.assertEqual(cv["score"], a.confidence.score)
            self.assertEqual(len(cv["factors"]), 7)
            self.assertEqual(sum(f["weight_pct"] for f in cv["factors"]), 100)
            self.assertNotIn("data_confidence", [c["key"] for c in views.component_views(a)])  # not a score component
        self.assertEqual(next(f for f in views.confidence_view(self.a["steady"])["factors"] if f["key"] == "repayment_info")["display"], "Not available")
        self.assertEqual(next(f for f in views.confidence_view(self.a["healthy"])["factors"] if f["key"] == "repayment_info")["display"], "Available")

    def test_financial_flow_and_trend_source(self):
        for a in self.a.values():
            f = views.financial_view(a)
            self.assertEqual([x["key"] for x in f["flow"]], ["total_inflow", "verified_business_inflow", "business_expenses", "operational_surplus"])
            self.assertAlmostEqual(f["verified_business_inflow"] - f["business_expenses"], f["operational_surplus"], places=1)
            self.assertLessEqual(f["verified_business_inflow"], f["total_inflow"])
            self.assertGreaterEqual(len(a.months_all), 3)  # real history exists for the trend chart

    def test_similar_volume_different_readiness(self):
        rows = []
        for k, a in self.a.items():
            rows.append({"id": k, "vendor_score": a.result.overall, "total_inflow_latest_month": a.latest.total_inflow})
        fp = pick_featured_pair(rows)
        self.assertIsNotNone(fp)
        self.assertEqual({fp["higher_score_vendor_id"], fp["lower_score_vendor_id"]}, {"healthy", "circular"})
        self.assertLessEqual(fp["inflow_difference_pct"], 20); self.assertGreaterEqual(fp["score_gap"], 20)
        self.assertIsNone(pick_featured_pair(rows[:1]))
        self.assertIsNone(pick_featured_pair([{"id": 1, "vendor_score": 90, "total_inflow_latest_month": 100},
                                              {"id": 2, "vendor_score": 40, "total_inflow_latest_month": 500}]))

    def test_recommendations_match_actual_metrics(self):
        for k, a in self.a.items():
            keys = {d.key: d for d in a.result.details}
            for r in a.recommendations:
                d = keys[r["target_metric"]]
                self.assertAlmostEqual(r["current_value"], float(d.value), places=1)
                self.assertTrue(r["why_it_matters"] and r["estimated_gain"] > 0)
                lo, hi = CONFIG.anchors[d.key]
                self.assertTrue((r["target_value"] - r["current_value"]) * (hi - lo) >= 0)  # moves toward the good end
            if a.recommendations:
                self.assertGreater(a.potential_score, a.result.overall)

    def test_indian_grouping(self):
        self.assertEqual(indian_group(118800), "1,18,800"); self.assertEqual(indian_group(-4200), "-4,200")
        self.assertEqual(indianize("₹118800 vs ₹78,600"), "₹1,18,800 vs ₹78,600")
        self.assertEqual(fmt_value("repayment_info", 0), "Not available"); self.assertEqual(fmt_value("cc_debt_ratio", None), "Not available")

    def test_observation_groups(self):
        from backend.services import loan_package as lp
        g = lp.group_observations(lp.build_observations(self.a["steady"]))
        self.assertTrue(any("repayment" in t for t in g["data_limitations"]))  # steady vendor has no obligation data
        self.assertTrue(g["data_limitations"])
        g2 = lp.group_observations(lp.build_observations(self.a["circular"]))
        self.assertTrue(any("circular" in t.lower() for t in g2["watch_items"]))


class FrontendDataRule(unittest.TestCase):
    """No financial values hardcoded in the frontend: no rupee literals, score assignments or large numeric literals."""

    def files(self):
        return [p for p in FRONT.rglob("*") if p.suffix in (".js", ".html")]

    def test_no_hardcoded_financials(self):
        self.assertTrue(self.files())
        for p in self.files():
            t = p.read_text()
            self.assertIsNone(re.search(r"₹\s?\d", t), f"rupee literal in {p.name}")
            self.assertIsNone(re.search(r"\b(score|revenue|inflow|surplus)\s*[:=]\s*\d", t, re.I), f"hardcoded metric in {p.name}")
            self.assertIsNone(re.search(r"\b\d{5,}\b", t), f"large numeric literal in {p.name}")

    def test_no_forbidden_claims(self):
        for p in self.files():
            t = p.read_text().lower()
            self.assertNotIn("fraud", t, p.name)
            # claims are forbidden; explicit disclaimers ("not machine learning") are fine
            self.assertIsNone(re.search(r"(?<!not )(?<!no )machine learning|\bai-powered|\bpredicts repayment", t), p.name)


if __name__ == "__main__":
    unittest.main()
