from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.connection import Base
from backend.models.vendor import NUM


class MonthlyBusinessMetric(Base):
    __tablename__ = "monthly_business_metrics"
    __table_args__ = (UniqueConstraint("vendor_id", "metric_month"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    metric_month: Mapped[date] = mapped_column(Date, nullable=False)
    total_inflow: Mapped[float] = mapped_column(NUM(12, 2), default=0)
    verified_business_inflow: Mapped[float] = mapped_column(NUM(12, 2), default=0)
    business_expenses: Mapped[float] = mapped_column(NUM(12, 2), default=0)
    operational_surplus: Mapped[float] = mapped_column(NUM(12, 2), default=0)
    existing_debt_service: Mapped[float] = mapped_column(NUM(12, 2), default=0)
    net_available_cash_flow: Mapped[float] = mapped_column(NUM(12, 2), default=0)
    active_business_days: Mapped[int] = mapped_column(Integer, default=0)
    business_transaction_count: Mapped[int] = mapped_column(Integer, default=0)
    unique_payers: Mapped[int] = mapped_column(Integer, default=0)
    top_counterparty_inflow_share: Mapped[float | None] = mapped_column(NUM(5, 2))
    top_5_counterparty_inflow_share: Mapped[float | None] = mapped_column(NUM(5, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IntegritySignal(Base):
    __tablename__ = "integrity_signals"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    evaluation_date: Mapped[date] = mapped_column(Date, nullable=False)
    payer_diversity_ratio: Mapped[float | None] = mapped_column(NUM(5, 2))
    rapid_round_trip_count: Mapped[int] = mapped_column(Integer, default=0)
    structuring_spike_score: Mapped[float] = mapped_column(NUM(5, 2), default=0)
    dormant_period_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    potential_circular_risk_flag: Mapped[bool] = mapped_column(Boolean, default=False)
    integrity_score: Mapped[float] = mapped_column(NUM(5, 2), nullable=False)
    integrity_explanation: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VendorScore(Base):
    __tablename__ = "vendor_scores"
    __table_args__ = (UniqueConstraint("vendor_id", "score_date", "scoring_version", name="uq_vendor_score_run"),
                      CheckConstraint("score_band IN ('A','B','C')", name="ck_vs_band"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    score_date: Mapped[date] = mapped_column(Date, nullable=False)
    analysis_period_start: Mapped[date] = mapped_column(Date, nullable=False)
    analysis_period_end: Mapped[date] = mapped_column(Date, nullable=False)
    scoring_version: Mapped[str] = mapped_column(String(50), nullable=False)
    vendor_score: Mapped[int] = mapped_column(Integer, nullable=False)
    score_band: Mapped[str] = mapped_column(String(1), nullable=False)
    data_confidence: Mapped[int] = mapped_column(Integer, nullable=False)
    comp_business_activity: Mapped[int] = mapped_column(Integer, nullable=False)
    comp_cash_flow_health: Mapped[int] = mapped_column(Integer, nullable=False)
    comp_transaction_integrity: Mapped[int] = mapped_column(Integer, nullable=False)
    comp_credit_capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ScoreExplanation(Base):
    __tablename__ = "score_explanations"
    __table_args__ = (CheckConstraint("impact_type IN ('POSITIVE','NEGATIVE')", name="ck_se_type"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_score_id: Mapped[int] = mapped_column(ForeignKey("vendor_scores.id", ondelete="CASCADE"), nullable=False)
    impact_type: Mapped[str] = mapped_column(String(20), nullable=False)
    metric_involved: Mapped[str] = mapped_column(String(100), nullable=False)
    explanation_text: Mapped[str] = mapped_column(Text, nullable=False)
    score_impact: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (CheckConstraint("status IN ('ACTIVE','COMPLETED','DISMISSED')", name="ck_rec_status"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    vendor_score_id: Mapped[int | None] = mapped_column(ForeignKey("vendor_scores.id", ondelete="CASCADE"))
    recommendation_text: Mapped[str] = mapped_column(Text, nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    target_metric: Mapped[str | None] = mapped_column(String(100))
    current_value: Mapped[float | None] = mapped_column(NUM(12, 2))
    target_value: Mapped[float | None] = mapped_column(NUM(12, 2))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LoanApplicationPackage(Base):
    __tablename__ = "loan_application_packages"
    __table_args__ = (
        CheckConstraint("package_status IN ('DRAFT','SUBMITTED_TO_LENDER','EXPIRED')", name="ck_lap_status"),
        CheckConstraint("growth_trajectory IN ('GROWING','STABLE','DECLINING','SEASONAL')", name="ck_lap_growth"),
        Index("idx_lender_packages_vendor", "vendor_id"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    vendor_score_id: Mapped[int] = mapped_column(ForeignKey("vendor_scores.id"), nullable=False)
    generated_date: Mapped[date] = mapped_column(Date, nullable=False)
    package_status: Mapped[str] = mapped_column(String(50), nullable=False)
    vendor_score_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    score_band_snapshot: Mapped[str] = mapped_column(String(1), nullable=False)
    data_confidence_snapshot: Mapped[int] = mapped_column(Integer, nullable=False)
    verified_inflow_snapshot: Mapped[float] = mapped_column(NUM(12, 2), nullable=False)
    operational_surplus_snapshot: Mapped[float] = mapped_column(NUM(12, 2), nullable=False)
    net_available_cash_flow_snapshot: Mapped[float] = mapped_column(NUM(12, 2), nullable=False)
    growth_trajectory: Mapped[str] = mapped_column(String(50), nullable=False)
    underwriting_observations: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
