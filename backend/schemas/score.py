from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class ScoreResponse(BaseModel):
    vendor: dict[str, Any]
    score: dict[str, Any]
    components: list[dict[str, Any]]
    explanations: dict[str, list[dict[str, Any]]]
    main_reason: str
    improvement: dict[str, Any]
    score_change: dict[str, Any] | None = None
    financial_summary: dict[str, Any]
    integrity: dict[str, Any]
    growth: dict[str, Any]
    limitations: list[str]
    data_label: str
    disclaimer: str
    trace_consistent: bool
    confidence_detail: dict[str, Any] | None = None


class RunScoreResponse(BaseModel):
    score_id: int
    created: bool
    vendor_score: int
    band: str
    score_date: str
    message: str


class PackageResponse(BaseModel):
    package: dict[str, Any]
    vendor_profile: dict[str, Any]
    vendorscore: dict[str, Any]
    financial_profile: dict[str, Any]
    underwriting_observations: list[dict[str, Any]]
    observation_groups: dict[str, list[str]] = {}
    snapshot_note: str = ""
    data_label: str
    disclaimer: str
    current_score_for_comparison: dict[str, Any] | None = None
