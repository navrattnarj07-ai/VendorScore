from __future__ import annotations

from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import DATA_LABEL
from backend.database.session import get_db
from backend.models import FinancialAccount, Vendor
from backend.schemas.transaction import ImportRequest, ImportResult
from backend.services import pipeline
from backend.services.ingestion import ingest_transactions
from backend.utils.calculations import month_end, to_local_naive

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.post("/import", response_model=ImportResult)
def import_transactions(req: ImportRequest, db: Session = Depends(get_db)):
    """Import consented transactions (simulated AA-style). Requires an ACTIVE consent covering every transaction date."""
    if not db.get(Vendor, req.vendor_id):
        raise HTTPException(404, "Vendor not found")
    q = select(FinancialAccount).where(FinancialAccount.vendor_id == req.vendor_id)
    if req.financial_account_id:
        q = q.where(FinancialAccount.id == req.financial_account_id)
    acct = db.scalars(q.order_by(FinancialAccount.id)).first()
    if not acct:
        raise HTTPException(404, "No financial account for this vendor")
    if acct.consent_status != "ACTIVE":
        raise HTTPException(409, f"Consent is {acct.consent_status}; data cannot be imported")
    for t in req.transactions:
        d = to_local_naive(t.when).date()
        if not (acct.data_start_date <= d <= acct.data_end_date):
            raise HTTPException(422, f"Transaction date {d} is outside the consented range {acct.data_start_date} to {acct.data_end_date}")
    rows = [SimpleNamespace(when=t.when, amount=t.amount, type=t.type, channel=t.channel, counterparty_ref=t.counterparty_ref,
                            counterparty_type=t.counterparty_type, declared_partner=t.declared_partner, narration=t.narration) for t in req.transactions]
    n = ingest_transactions(db, req.vendor_id, acct.id, rows, req.data_source)
    res = ImportResult(imported=n, data_label=DATA_LABEL)
    if req.process:
        res.classified_changes = pipeline.classify_vendor(db, req.vendor_id)
        res.months_rebuilt = len(pipeline.rebuild_metrics(db, req.vendor_id))
        last = max(to_local_naive(t.when).date() for t in req.transactions)
        as_of = req.score_date or min(acct.data_end_date, month_end(last))
        row, created = pipeline.run_score(db, req.vendor_id, as_of)
        res.score_id, res.score_created = row.id, created
    return res
