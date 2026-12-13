from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class TxnIn:
    id: int
    when: datetime  # naive IST wall time
    amount: float
    type: str  # CREDIT | DEBIT
    channel: str
    narration: str = ""
    counterparty_id: int | None = None
    counterparty_type: str | None = None
    declared_partner: bool = False


@dataclass(frozen=True)
class Classification:
    transaction_id: int
    classification: str
    confidence: float  # 0-100
    method: str  # e.g. HEURISTIC:R04
    model_version: str


@dataclass(frozen=True)
class ClassifiedTxn:
    txn: TxnIn
    classification: str
    confidence: float
    method: str = ""


@dataclass(frozen=True)
class ObligationIn:
    monthly_payment: float
    status: str  # ACTIVE | CLOSED | UNKNOWN


@dataclass
class MonthMetrics:
    month: date
    total_inflow: float = 0.0
    verified_business_inflow: float = 0.0
    business_expenses: float = 0.0
    operational_surplus: float = 0.0
    existing_debt_service: float = 0.0
    net_available_cash_flow: float = 0.0
    active_business_days: int = 0
    business_transaction_count: int = 0
    unique_payers: int = 0
    top_counterparty_inflow_share: float = 0.0
    top_5_counterparty_inflow_share: float = 0.0
