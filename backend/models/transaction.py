from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy import Numeric
from sqlalchemy.orm import Mapped, mapped_column

from backend.database.connection import Base
from backend.models.vendor import NUM


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (
        CheckConstraint("transaction_type IN ('CREDIT','DEBIT')", name="ck_tx_type"),
        CheckConstraint("channel IN ('UPI','BANK_TRANSFER','CASH','OTHER')", name="ck_tx_channel"),
        CheckConstraint("data_source IN ('SIMULATED_AA','STATEMENT_UPLOAD','MANUAL_TAG')", name="ck_tx_source"),
        Index("idx_transactions_vendor_date", "vendor_id", "transaction_date"),
        Index("idx_transactions_counterparty", "counterparty_id"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    financial_account_id: Mapped[int] = mapped_column(ForeignKey("financial_accounts.id", ondelete="CASCADE"), nullable=False)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="CASCADE"), nullable=False)
    counterparty_id: Mapped[int | None] = mapped_column(ForeignKey("counterparties.id"))
    transaction_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    amount: Mapped[float] = mapped_column(NUM(12, 2), nullable=False)
    transaction_type: Mapped[str] = mapped_column(String(10), nullable=False)
    channel: Mapped[str] = mapped_column(String(50), nullable=False)
    data_source: Mapped[str] = mapped_column(String(50), nullable=False, default="SIMULATED_AA")
    raw_narration: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TransactionClassification(Base):
    __tablename__ = "transaction_classifications"
    __table_args__ = (
        CheckConstraint("classification IN ('CUSTOMER_SALE','SUPPLIER_PAYMENT','BUSINESS_EXPENSE','PERSONAL_TRANSFER',"
                        "'POSSIBLE_CIRCULAR_TRANSACTION','OTHER')", name="ck_tc_class"),
        CheckConstraint("confidence_score >= 0 AND confidence_score <= 100", name="ck_tc_conf"),
        Index("idx_classification_active", "transaction_id", "is_active"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False)
    classification: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence_score: Mapped[float | None] = mapped_column(NUM(5, 2))
    classification_method: Mapped[str] = mapped_column(String(50), nullable=False)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
