"""Pure-engine tests: no database or web app needed. Run: python -m unittest discover -s tests -v  (or pytest)."""
import unittest
from datetime import date, datetime, timedelta

from backend.config import CONFIG
from backend.seed.demo_data import SCORE_DATES, generate_demo_vendors
from backend.services import loan_package as lp
from backend.services.cashflow_engine import compute_month, is_verified_sale
from backend.services.confidence_engine import compute_confidence
from backend.services.growth_engine import assess_growth
from backend.services.inmemory import build_state, score_at
from backend.services.recommendation_engine import build_recommendations
from backend.services.scoring_engine import overall_score, score_band
from backend.services.transaction_classifier import classify_transactions, to_classified
from backend.services.types import ClassifiedTxn, TxnIn

T0 = datetime(2026, 9, 1, 10, 0)


def tx(i, amount, typ="CREDIT", ch="UPI", narr="UPI/123/pay_x/Payment", cp=1, when=None):
    return TxnIn(i, when or T0, amount, typ, ch, narr, cp, "INDIVIDUAL", False)


def ct(i, cls, conf, amount, cp=None, day=1, typ="CREDIT"):
    return ClassifiedTxn(tx(i, amount, typ, cp=cp, when=datetime(2026, 9, day, 11)), cls, conf)


class Engine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.vendors = {v.key: build_state(v) for v in generate_demo_vendors()}
        cls.final = {k: score_at(s, SCORE_DATES[-1]) for k, s in cls.vendors.items()}

    # 1 classification
    def test_01_classification(self):
        c = {x.transaction_id: x for x in classify_transactions([
            tx(1, 850), tx(2, 10000, cp=2, narr="UPI/9/FAMILY"), tx(3, 4000, "DEBIT", narr="WHOLESALE MANDI stock", cp=3),
            tx(4, 500, "DEBIT", narr="UPI/GAS cylinder", cp=4), tx(5, 12000, cp=5, narr="UPI/x/unknown")])}
        self.assertEqual(c[1].classification, "CUSTOMER_SALE"); self.assertGreaterEqual(c[1].confidence, 80)
        self.assertEqual(c[2].classification, "PERSONAL_TRANSFER"); self.assertEqual(c[3].classification, "SUPPLIER_PAYMENT")
        self.assertEqual(c[4].classification, "BUSINESS_EXPENSE")
        self.assertEqual(c[5].classification, "PERSONAL_TRANSFER")  # high-value one-off is not assumed revenue
        self.assertTrue(c[1].method.startswith("HEURISTIC:R"))

    # 2 verified business inflow ratio
    def test_02_verified_inflow(self):
        m = compute_month(date(2026, 9, 1), [ct(1, "CUSTOMER_SALE", 90, 600, 1), ct(2, "CUSTOMER_SALE", 60, 300, 2),
                                             ct(3, "PERSONAL_TRANSFER", 88, 100, 3)], 0, CONFIG)
        self.assertEqual(m.total_inflow, 1000); self.assertEqual(m.verified_business_inflow, 600)  # low-confidence sale excluded
        self.assertFalse(is_verified_sale(ct(2, "CUSTOMER_SALE", 60, 300, 2)))

    # 3 active business days
    def test_03_active_days(self):
        txs = [ct(1, "CUSTOMER_SALE", 90, 100, 1, 1), ct(2, "CUSTOMER_SALE", 90, 100, 2, 1), ct(3, "CUSTOMER_SALE", 90, 100, 3, 2)]
        self.assertEqual(compute_month(date(2026, 9, 1), txs, 0).active_business_days, 1)  # day 2 has a single sale only

    # 4 operational surplus
    def test_04_surplus(self):
        txs = [ct(1, "CUSTOMER_SALE", 90, 1000, 1), ct(2, "SUPPLIER_PAYMENT", 92, 400, 9, typ="DEBIT"), ct(3, "PERSONAL_TRANSFER", 88, 300, 8, typ="DEBIT")]
        m = compute_month(date(2026, 9, 1), txs, 100)
        self.assertEqual((m.business_expenses, m.operational_surplus, m.net_available_cash_flow), (400, 600, 500))

    # 5 payer diversity & concentration
    def test_05_payer_diversity(self):
        txs = [ct(i, "CUSTOMER_SALE", 90, 100, i, 1) for i in range(1, 11)] + [ct(11, "CUSTOMER_SALE", 90, 900, 1, 2)]
        m = compute_month(date(2026, 9, 1), txs, 0)
        self.assertEqual(m.unique_payers, 10); self.assertAlmostEqual(m.top_counterparty_inflow_share, 1000 / 1900 * 100, 1)

    # 6 circular detection
    def test_06_circular(self):
        t = [tx(1, 9000, cp=7, when=T0), tx(2, 8700, "DEBIT", cp=7, when=T0 + timedelta(hours=10), narr="UPI/payout")]
        c = {x.transaction_id: x.classification for x in classify_transactions(t)}
        self.assertEqual(c, {1: "POSSIBLE_CIRCULAR_TRANSACTION", 2: "POSSIBLE_CIRCULAR_TRANSACTION"})
        far = [t[0], tx(2, 8700, "DEBIT", cp=7, when=T0 + timedelta(days=10))]
        self.assertNotIn("POSSIBLE_CIRCULAR_TRANSACTION", {x.classification for x in classify_transactions(far)})

    # 7 score calculation
    def test_07_overall_formula(self):
        self.assertEqual(overall_score({"business_activity": 80, "cash_flow_health": 60, "transaction_integrity": 100, "credit_capacity": 40}), 68)
        for a in self.final.values():
            c = a.result.components
            self.assertEqual(a.result.overall, overall_score(c))

    # 8 bands
    def test_08_bands(self):
        self.assertEqual([score_band(x) for x in (100, 80, 79, 60, 59, 0)], ["A", "A", "B", "B", "C", "C"])

    # 9 data confidence is separate from score
    def test_09_confidence(self):
        hi = compute_confidence([ct(i, "CUSTOMER_SALE", 95, 100, i) for i in range(1, 400)], 6, True)
        lo = compute_confidence([ct(i, "OTHER", 50, 100, None) for i in range(1, 40)], 1, False)
        self.assertGreater(hi.score, 85); self.assertLess(lo.score, 40); self.assertTrue(lo.limitations)
        a, b = self.final["healthy"], self.final["steady"]  # no repayment data -> lower confidence despite high score
        self.assertLess(b.confidence.score, a.confidence.score);
        c = self.final["circular"]  # low score can coexist with high confidence: the two measures are independent
        self.assertGreater(c.confidence.score - c.result.overall, 20)

    # 10 recommendations
    def test_10_recommendations(self):
        a = self.final["circular"]
        recs, potential = build_recommendations(a.result.details, a.result.overall)
        self.assertTrue(recs); self.assertGreater(potential, a.result.overall); self.assertLessEqual(potential, 100)
        self.assertTrue(all(r["current_value"] != r["target_value"] for r in recs))
        self.assertIn(a.recommendations[0]["target_metric"], {d.key for d in a.result.details})

    # growth
    def test_growth(self):
        self.assertEqual(assess_growth([40, 44, 50, 56, 62, 70]).trajectory, "GROWING")
        self.assertEqual(assess_growth([70, 62, 56, 50, 44, 40]).trajectory, "DECLINING")
        self.assertEqual(assess_growth([50, 52, 30, 51, 50, 53]).trajectory, "STABLE")  # one bad month is not decline
        self.assertEqual(assess_growth([20, 60, 70, 65, 25, 22]).trajectory, "SEASONAL")
        self.assertEqual(assess_growth([50, 50, 50]).trajectory, "STABLE")

    # the critical demo: similar gross inflow, very different credit readiness
    def test_revenue_is_not_credit_readiness(self):
        a, b = self.final["healthy"], self.final["circular"]
        self.assertLess(abs(a.latest.total_inflow - b.latest.total_inflow) / a.latest.total_inflow, 0.15)
        self.assertEqual(a.result.band, "A"); self.assertEqual(b.result.band, "C")
        self.assertGreater(a.result.overall - b.result.overall, 30)
        self.assertGreater(a.latest.verified_business_inflow, 4 * b.latest.verified_business_inflow)
        self.assertTrue(b.integrity.potential_circular_risk_flag); self.assertFalse(a.integrity.potential_circular_risk_flag)
        self.assertGreater(a.latest.unique_payers, 20 * 1 + b.latest.unique_payers)

    def test_archetype_behaviour(self):
        f = self.final
        self.assertEqual(f["growing"].growth.trajectory, "GROWING"); self.assertEqual(f["declining"].growth.trajectory, "DECLINING")
        self.assertEqual(f["seasonal"].growth.trajectory, "SEASONAL")
        self.assertLess(f["volume"].result.components["cash_flow_health"], f["healthy"].result.components["cash_flow_health"] - 15)
        self.assertGreater(f["volume"].latest.total_inflow, f["healthy"].latest.total_inflow)  # more revenue, lower score
        self.assertLess(f["volume"].result.overall, f["healthy"].result.overall)
        self.assertGreaterEqual(f["steady"].result.overall, 80)  # small but consistent

    def test_no_fraud_language_and_explanations_from_data(self):
        for a in self.final.values():
            blob = " ".join([a.main_reason, a.integrity.integrity_explanation] + [e["explanation_text"] for e in a.explanations]).lower()
            self.assertNotIn("fraud", blob)
            self.assertTrue(any(ch.isdigit() for ch in blob))
        txt = " ".join(e["explanation_text"] for e in self.final["circular"].explanations)
        self.assertIn("circular", txt.lower())

    def test_deterministic(self):
        again = score_at(build_state(generate_demo_vendors()[3]), SCORE_DATES[-1])
        self.assertEqual(again.result.overall, self.final["circular"].result.overall)

    def test_package_observations_are_narrative_only(self):
        # Contract changed (spec s.10): structured metrics must NOT live in underwriting_observations.
        a = self.final["healthy"]
        text = lp.encode(lp.build_observations(a))
        self.assertNotIn("[FROZEN_SNAPSHOT]", text)
        self.assertFalse(any("=" in line and not line.startswith("- [") for line in text.splitlines()))
        obs = lp.decode(text)
        self.assertTrue(obs and all(o["level"] in ("POSITIVE", "WATCH", "LIMITATION", "INFO") for o in obs))
        self.assertNotIn("approve", " ".join(o["text"] for o in obs).lower().replace("not a loan approval", ""))
        legacy = text + "\n\n[FROZEN_SNAPSHOT]\ncomp_cash_flow_health=99\n"
        self.assertEqual(lp.decode(legacy), obs)  # old packages still read cleanly

    def test_history_changes_over_time(self):
        st = self.vendors["declining"]
        s = [score_at(st, d).result.overall for d in SCORE_DATES]
        self.assertGreater(s[0], s[-1])


if __name__ == "__main__":
    unittest.main()
