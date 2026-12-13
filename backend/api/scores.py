from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.api.vendors import vendor_or_404
from backend.database.session import get_db
from backend.schemas.score import RunScoreResponse, ScoreResponse
from backend.services import pipeline
from backend.services import presenters as P

router = APIRouter(prefix="/api/vendors", tags=["scores"])


def _score_or_404(db: Session, vendor_id: int, score_id: int | None = None):
    vendor = vendor_or_404(db, vendor_id)
    score = P.latest_score(db, vendor_id)
    if score is None:
        raise HTTPException(404, "No score yet. POST /api/vendors/{id}/score/run first.")
    return vendor, score


@router.get("/{vendor_id}/score", response_model=ScoreResponse)
def get_score(vendor_id: int, db: Session = Depends(get_db)):
    vendor, score = _score_or_404(db, vendor_id)
    return P.score_payload(db, vendor, score)


@router.get("/{vendor_id}/score/history")
def score_history(vendor_id: int, db: Session = Depends(get_db)):
    vendor_or_404(db, vendor_id)
    return P.history_payload(db, vendor_id)


@router.get("/{vendor_id}/score/trace")
def score_trace(vendor_id: int, db: Session = Depends(get_db)):
    vendor, score = _score_or_404(db, vendor_id)
    return P.trace_payload(db, vendor, score)


@router.get("/{vendor_id}/recommendations")
def get_recommendations(vendor_id: int, db: Session = Depends(get_db)):
    vendor, score = _score_or_404(db, vendor_id)
    p = P.score_payload(db, vendor, score)
    return {"vendor_score_id": score.id, "current_score": score.vendor_score, **p["improvement"]}


@router.post("/{vendor_id}/score/run", response_model=RunScoreResponse)
def run_score(vendor_id: int, as_of: date | None = None, db: Session = Depends(get_db)):
    """Classify, rebuild monthly metrics, then create a score snapshot. Never overwrites an existing snapshot."""
    vendor_or_404(db, vendor_id)
    pipeline.classify_vendor(db, vendor_id)
    months = pipeline.rebuild_metrics(db, vendor_id)
    if not months:
        raise HTTPException(409, "Vendor has no transactions to score.")
    as_of = as_of or date.today()
    try:
        row, created = pipeline.run_score(db, vendor_id, as_of)
    except ValueError as e:
        raise HTTPException(422, str(e))
    return RunScoreResponse(score_id=row.id, created=created, vendor_score=row.vendor_score, band=row.score_band, score_date=row.score_date.isoformat(),
                            message="New snapshot created." if created else "A snapshot for this date and scoring version already exists; it was not overwritten.")
