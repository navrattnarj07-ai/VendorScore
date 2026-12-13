from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import DATA_LABEL, DEMO_ARCHETYPES
from backend.database.session import get_db
from backend.models import Vendor
from backend.services import presenters as P
from backend.services.demo import pick_featured_pair

router = APIRouter(prefix="/api/demo", tags=["demo"])


@router.get("/scenarios")
def scenarios(db: Session = Depends(get_db)):
    """Existing demo vendors in presentation order, plus the pair that best shows similar volume / different readiness."""
    order = list(DEMO_ARCHETYPES.values())
    rows = [P.vendor_summary(db, v) for v in db.scalars(select(Vendor).order_by(Vendor.id))]
    rows.sort(key=lambda r: order.index(r["demo_archetype"]) if r["demo_archetype"] in order else len(order))
    return {"data_label": DATA_LABEL, "scenarios": rows, "featured_pair": pick_featured_pair(rows)}
