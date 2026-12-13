"""Seed SIMULATED demo data: python -m backend.seed.run_seed [--reset]
Scores are produced by the real scoring engine, never inserted."""
from __future__ import annotations

import sys
from datetime import date

from sqlalchemy import delete, select

from backend import models  # noqa: F401
from backend.config import DATABASE_URL
from backend.database.connection import Base, engine
from backend.database.session import SessionLocal
from backend.models import CreditObligation, FinancialAccount, User, Vendor
from backend.seed.demo_data import DATA_END, DATA_START, SCORE_DATES, generate_demo_vendors
from backend.services import pipeline
from backend.services.ingestion import ingest_transactions


def seed(db) -> None:
    db.add(User(username="demo_lender", email="lender@demo.vendorscore.invalid", password_hash="!DEMO_NO_LOGIN", role="lender"))
    db.commit()
    for dv in generate_demo_vendors():
        user = User(username=f"demo_{dv.key}", email=f"{dv.key}@demo.vendorscore.invalid", password_hash="!DEMO_NO_LOGIN", role="vendor")
        db.add(user)
        db.flush()
        v = Vendor(user_id=user.id, business_name=dv.business_name, business_type=dv.business_type, nic_code=dv.nic_code,
                   city=dv.city, years_in_operation=dv.years, onboarding_date=date(2026, 3, 15))
        db.add(v)
        db.flush()
        acct = FinancialAccount(vendor_id=v.id, institution_type="Bank (simulated)", account_type="SAVINGS", masked_identifier=f"XXXX{1000 + v.id}",
                                consent_reference=f"SIM-CONSENT-{dv.key}-001", consent_status="ACTIVE", data_start_date=DATA_START, data_end_date=DATA_END)
        db.add(acct)
        for o in dv.obligations:
            db.add(CreditObligation(vendor_id=v.id, obligation_type=o[0], monthly_payment=o[1], outstanding_amount=o[2], status=o[3], data_source="SIMULATED"))
        db.commit()
        ingest_transactions(db, v.id, acct.id, dv.txns, "SIMULATED_AA")
        pipeline.process_vendor(db, v.id, SCORE_DATES)


def reset(db) -> None:
    for t in reversed(Base.metadata.sorted_tables):
        db.execute(delete(t))
    db.commit()


if __name__ == "__main__":
    if DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if "--reset" in sys.argv:
            reset(db)
        if db.scalars(select(User)).first():
            sys.exit("Database already has data. Re-run with --reset to wipe ALL app tables and reseed.")
        seed(db)
        from backend.services import presenters as P
        for v in db.scalars(select(Vendor).order_by(Vendor.id)):
            s = P.vendor_summary(db, v)
            print(f"{v.id}  {v.business_name:<38} score={s['vendor_score']} band={s['band']} confidence={s['data_confidence']} inflow(latest month)=₹{s['total_inflow_latest_month']:,.0f}")
