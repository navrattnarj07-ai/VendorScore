from __future__ import annotations

from pydantic import BaseModel


class VendorOut(BaseModel):
    id: int
    business_name: str
    business_type: str | None = None
    city: str | None = None
    years_in_operation: float | None = None
    onboarding_date: str
    demo_archetype: str | None = None


class VendorSummary(VendorOut):
    vendor_score: int | None = None
    band: str | None = None
    band_label: str | None = None
    data_confidence: int | None = None
    score_date: str | None = None
    total_inflow_latest_month: float | None = None
    verified_inflow_latest_month: float | None = None
    active_business_days: int | None = None
    unique_business_payers: int | None = None
    top_counterparty_share_pct: float | None = None
    top_5_counterparty_share_pct: float | None = None
    operational_surplus: float | None = None
    integrity_score: float | None = None
