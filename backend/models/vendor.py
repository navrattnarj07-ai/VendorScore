from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String,
                        UniqueConstraint, func)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.connection import Base

NUM = lambda p, s: Numeric(p, s, asdecimal=False)  # floats in Python; exact NUMERIC in the database


class Vendor(Base):
    __tablename__ = "vendors"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    business_name: Mapped[str] = mapped_column(String(255), nullable=False)
    business_type: Mapped[str | None] = mapped_column(String(100))
    nic_code: Mapped[str | None] = mapped_column(String(10))
    city: Mapped[str | None] = mapped_column(String(100))
    years_in_operation: Mapped[float | None] = mapped_column(NUM(4, 1))
    onboarding_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FinancialAccount(Base):
    __tablename__ = "financial_accounts"
    __table_args__ = (
        CheckConstraint("account_type IN ('SAVINGS','CURRENT')", name="ck_fa_type"),
        CheckConstraint("consent_status IN ('ACTIVE','REVOKED','EXPIRED')", name="ck_fa_consent"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    institution_type: Mapped[str] = mapped_column(String(100), nullable=False)
    account_type: Mapped[str] = mapped_column(String(50), nullable=False)
    masked_identifier: Mapped[str] = mapped_column(String(50), nullable=False)
    consent_reference: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    consent_status: Mapped[str] = mapped_column(String(50), nullable=False)
    data_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    data_end_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Counterparty(Base):
    __tablename__ = "counterparties"
    __table_args__ = (UniqueConstraint("vendor_id", "counterparty_hash"),
                      CheckConstraint("counterparty_type IN ('INDIVIDUAL','BUSINESS','UNKNOWN')", name="ck_cp_type"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    counterparty_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    counterparty_type: Mapped[str | None] = mapped_column(String(50))
    is_declared_business_partner: Mapped[bool] = mapped_column(Boolean, default=False)
    first_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    transaction_count: Mapped[int] = mapped_column(Integer, default=1)


class CreditObligation(Base):
    __tablename__ = "credit_obligations"
    __table_args__ = (
        CheckConstraint("status IN ('ACTIVE','CLOSED','UNKNOWN')", name="ck_co_status"),
        CheckConstraint("data_source IN ('SIMULATED','AA_DERIVED','MANUAL')", name="ck_co_source"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    obligation_type: Mapped[str] = mapped_column(String(50), nullable=False)
    monthly_payment: Mapped[float] = mapped_column(NUM(12, 2), nullable=False)
    outstanding_amount: Mapped[float | None] = mapped_column(NUM(12, 2))
    status: Mapped[str] = mapped_column(String(30), nullable=False)
    data_source: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
