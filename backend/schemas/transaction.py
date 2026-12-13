from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from backend.utils.calculations import IST


class ImportTransaction(BaseModel):
    when: datetime
    amount: float = Field(gt=0, le=10_000_000)
    type: Literal["CREDIT", "DEBIT"]
    channel: Literal["UPI", "BANK_TRANSFER", "CASH", "OTHER"]
    counterparty_ref: str | None = Field(default=None, max_length=255)
    counterparty_type: Literal["INDIVIDUAL", "BUSINESS", "UNKNOWN"] | None = None
    declared_partner: bool = False
    narration: str = Field(default="", max_length=500)

    @field_validator("when")
    @classmethod
    def _tz(cls, v: datetime) -> datetime:
        return v if v.tzinfo else v.replace(tzinfo=IST)  # naive input is treated as IST wall time


class ImportRequest(BaseModel):
    vendor_id: int
    financial_account_id: int | None = None
    data_source: Literal["SIMULATED_AA", "STATEMENT_UPLOAD", "MANUAL_TAG"] = "SIMULATED_AA"
    transactions: list[ImportTransaction] = Field(min_length=1, max_length=5000)
    process: bool = True
    score_date: date | None = None


class ImportResult(BaseModel):
    imported: int
    classified_changes: int | None = None
    months_rebuilt: int | None = None
    score_id: int | None = None
    score_created: bool | None = None
    data_label: str


class TransactionOut(BaseModel):
    id: int
    transaction_date: str
    amount: float
    transaction_type: str
    channel: str
    data_source: str
    narration: str | None = None
    counterparty_id: int | None = None
    classification: str | None = None
    confidence_score: float | None = None
    classification_method: str | None = None
    rule_description: str | None = None
    model_version: str | None = None
    direction_label: str | None = None
    counterparty_label: str | None = None
    counterparty_type: str | None = None
    counts_as_verified_business_inflow: bool = False


class ClassSummary(BaseModel):
    classification: str
    label: str
    count: int
    credit_amount: float
    debit_amount: float
    credit_share_pct: float


class TransactionPage(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[TransactionOut]
    summary: list[ClassSummary] = []
    total_credit_amount: float = 0
    verified_threshold: float = 0
    period_start: str | None = None
    period_end: str | None = None
    data_label: str = ""
