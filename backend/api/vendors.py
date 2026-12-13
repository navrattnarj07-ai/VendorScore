from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.models import Vendor
from backend.schemas.transaction import TransactionPage
from backend.schemas.vendor import VendorOut, VendorSummary
from backend.services import presenters as P

router = APIRouter(prefix="/api/vendors", tags=["vendors"])


def vendor_or_404(db: Session, vendor_id: int) -> Vendor:
    v = db.get(Vendor, vendor_id)
    if not v:
        raise HTTPException(404, f"Vendor {vendor_id} not found")
    return v


@router.get("", response_model=list[VendorSummary])
def list_vendors(db: Session = Depends(get_db)):
    return [P.vendor_summary(db, v) for v in db.scalars(select(Vendor).order_by(Vendor.id))]


@router.get("/{vendor_id}", response_model=VendorOut)
def get_vendor(vendor_id: int, db: Session = Depends(get_db)):
    return P.vendor_dict(db, vendor_or_404(db, vendor_id))


@router.get("/{vendor_id}/transactions", response_model=TransactionPage)
def get_transactions(vendor_id: int, limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                     classification: str | None = Query(None, pattern="^(CUSTOMER_SALE|SUPPLIER_PAYMENT|BUSINESS_EXPENSE|PERSONAL_TRANSFER|POSSIBLE_CIRCULAR_TRANSACTION|OTHER)$"),
                     db: Session = Depends(get_db)):
    vendor_or_404(db, vendor_id)
    return P.transactions_payload(db, vendor_id, limit, offset, classification)


@router.get("/{vendor_id}/metrics")
def get_metrics(vendor_id: int, db: Session = Depends(get_db)):
    return P.metrics_payload(db, vendor_or_404(db, vendor_id))
