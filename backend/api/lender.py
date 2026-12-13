from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.api.vendors import vendor_or_404
from backend.database.session import get_db
from backend.models import LoanApplicationPackage, Vendor
from backend.schemas.score import PackageResponse
from backend.schemas.vendor import VendorSummary
from backend.services import presenters as P
from backend.services.loan_package import generate_package

router = APIRouter(prefix="/api/lender", tags=["lender"])


@router.get("/vendors", response_model=list[VendorSummary])
def lender_vendors(db: Session = Depends(get_db)):
    rows = [P.vendor_summary(db, v) for v in db.scalars(select(Vendor).order_by(Vendor.id))]
    return sorted(rows, key=lambda r: -(r["vendor_score"] or -1))


@router.get("/compare", response_model=list[VendorSummary])
def compare(vendor_ids: list[int] = Query(..., min_length=2, max_length=4), db: Session = Depends(get_db)):
    return [P.vendor_summary(db, vendor_or_404(db, i)) for i in vendor_ids]


def _latest_score(db: Session, vendor_id: int):
    vendor_or_404(db, vendor_id)
    s = P.latest_score(db, vendor_id)
    if not s:
        raise HTTPException(404, "Vendor has no score yet")
    return s


@router.get("/vendors/{vendor_id}/application-package", response_model=PackageResponse)
def get_package(vendor_id: int, db: Session = Depends(get_db)):
    """Latest package for the latest score; generated on first request. Existing packages are frozen and never recalculated."""
    score = _latest_score(db, vendor_id)
    pkg = db.scalars(select(LoanApplicationPackage).where(LoanApplicationPackage.vendor_id == vendor_id,
                                                          LoanApplicationPackage.vendor_score_id == score.id)
                     .order_by(LoanApplicationPackage.id.desc())).first()
    return P.package_payload(db, pkg or generate_package(db, vendor_id, score))


@router.post("/vendors/{vendor_id}/application-package", response_model=PackageResponse, status_code=201)
def create_package(vendor_id: int, db: Session = Depends(get_db)):
    """Create a NEW frozen snapshot from the vendor's latest score."""
    return P.package_payload(db, generate_package(db, vendor_id, _latest_score(db, vendor_id)))
