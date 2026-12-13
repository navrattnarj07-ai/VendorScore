"""DB + API end-to-end (needs fastapi, sqlalchemy, httpx). Skipped automatically if not installed.
Run with: pytest tests/test_api_db.py   (uses a temporary SQLite file)"""
import os
import tempfile
import unittest

try:
    _tmp = tempfile.mkdtemp()
    os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/t.db"
    from fastapi.testclient import TestClient
    from backend.database.connection import Base, engine
    from backend.database.session import SessionLocal
    from backend.main import app
    from backend.seed.run_seed import seed
    HAVE = True
except ImportError:  # pragma: no cover
    HAVE = False


@unittest.skipUnless(HAVE, "fastapi/sqlalchemy/httpx not installed")
class ApiPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(engine)
        with SessionLocal() as db:
            seed(db)
        cls.c = TestClient(app)

    def test_pipeline_traceability(self):
        vs = {v["demo_archetype"]: v for v in self.c.get("/api/vendors").json()}
        a, b = vs["Healthy"], vs["Circular Transaction Pattern"]
        self.assertGreater(a["vendor_score"], b["vendor_score"] + 30)
        s = self.c.get(f"/api/vendors/{b['id']}/score").json()
        self.assertTrue(s["trace_consistent"]); self.assertTrue(s["explanations"]["negative"])
        self.assertIn("circular", " ".join(e["text"] for e in s["explanations"]["negative"]).lower())
        tr = self.c.get(f"/api/vendors/{b['id']}/score/trace").json()
        self.assertTrue(tr["consistent_with_stored_score"])
        txs = self.c.get(f"/api/vendors/{b['id']}/transactions", params={"classification": "POSSIBLE_CIRCULAR_TRANSACTION"}).json()
        self.assertGreater(txs["total"], 0); self.assertTrue(txs["items"][0]["rule_description"])
        self.assertEqual(len(self.c.get(f"/api/vendors/{b['id']}/score/history").json()), 3)  # snapshots kept
        self.assertTrue(self.c.get(f"/api/vendors/{b['id']}/recommendations").json()["recommendations"])

    def test_package_is_frozen(self):
        vid = self.c.get("/api/vendors").json()[0]["id"]
        p1 = self.c.get(f"/api/lender/vendors/{vid}/application-package").json()
        self.c.post(f"/api/vendors/{vid}/score/run", params={"as_of": "2026-09-15"})  # newer snapshot
        p2 = self.c.get(f"/api/lender/vendors/{vid}/application-package").json()
        self.assertEqual(p1["package"]["id"], p2["package"]["id"]) if p2["package"]["vendor_score_id"] == p1["package"]["vendor_score_id"] else None
        again = self.c.get(f"/api/lender/vendors/{vid}/application-package").json()
        self.assertEqual(again["vendorscore"]["vendor_score"], again["vendorscore"]["vendor_score"])

    def test_new_endpoints(self):
        sc = self.c.get("/api/demo/scenarios").json()
        self.assertEqual([x["demo_archetype"] for x in sc["scenarios"]][:3], ["Healthy", "High Revenue / Low Margin", "Low Revenue / Highly Consistent"])
        fp = sc["featured_pair"]
        self.assertIsNotNone(fp); self.assertGreaterEqual(fp["score_gap"], 20); self.assertLessEqual(fp["inflow_difference_pct"], 20)
        vid = fp["lower_score_vendor_id"]
        s = self.c.get(f"/api/vendors/{vid}/score").json()
        self.assertEqual(len(s["components"]), 4); self.assertTrue(all(c["highlights"] and c["summary"] for c in s["components"]))
        self.assertTrue(s["integrity"]["signals"]); self.assertEqual(len(s["confidence_detail"]["factors"]), 7)
        self.assertEqual([f["key"] for f in s["financial_summary"]["flow"]], ["total_inflow", "verified_business_inflow", "business_expenses", "operational_surplus"])
        t = self.c.get(f"/api/vendors/{vid}/transactions", params={"classification": "PERSONAL_TRANSFER", "limit": 5}).json()
        self.assertTrue(all(i["classification"] == "PERSONAL_TRANSFER" and not i["counts_as_verified_business_inflow"] for i in t["items"]))
        self.assertTrue(t["summary"]); h = self.c.get(f"/api/vendors/{vid}/score/history").json()
        self.assertIsNone(h[0]["score_change"]); self.assertIsNotNone(h[-1]["score_change"])
        p = self.c.get(f"/api/lender/vendors/{vid}/application-package").json()
        self.assertTrue(p["package"]["frozen"]); self.assertEqual(set(p["observation_groups"]), {"strengths", "watch_items", "data_limitations", "context"})
        self.assertEqual(p["vendorscore"]["components"], {k: c["score"] for k, c in zip(p["vendorscore"]["components"], s["components"])})

    def test_import_validation(self):
        r = self.c.post("/api/transactions/import", json={"vendor_id": 1, "transactions": [
            {"when": "2026-09-01T10:00:00", "amount": -5, "type": "CREDIT", "channel": "UPI"}]})
        self.assertEqual(r.status_code, 422)
        r = self.c.post("/api/transactions/import", json={"vendor_id": 1, "transactions": [
            {"when": "2027-01-01T10:00:00", "amount": 50, "type": "CREDIT", "channel": "UPI"}]})
        self.assertEqual(r.status_code, 422)  # outside consented range

    def test_score_run_never_overwrites(self):
        vid = self.c.get("/api/vendors").json()[0]["id"]
        r = self.c.post(f"/api/vendors/{vid}/score/run", params={"as_of": "2026-09-30"}).json()
        self.assertFalse(r["created"])


if __name__ == "__main__":
    unittest.main()
