"""Business metrics: verified inflow, expenses, operational surplus, active days, concentration."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date

from backend.config import CONFIG, ScoringConfig
from backend.services.types import ClassifiedTxn, MonthMetrics, ObligationIn
from backend.utils.calculations import cv, mean, month_start

EXPENSE_CLASSES = ("SUPPLIER_PAYMENT", "BUSINESS_EXPENSE")


def is_verified_sale(c: ClassifiedTxn, cfg: ScoringConfig = CONFIG) -> bool:
    return (c.txn.type == "CREDIT" and c.classification == "CUSTOMER_SALE"
            and c.confidence >= cfg.verified_confidence_threshold)


def monthly_debt_service(obligations: list[ObligationIn]) -> float:
    return sum(o.monthly_payment for o in obligations if o.status == "ACTIVE")


def obligations_known(obligations: list[ObligationIn]) -> bool:
    """Missing obligation data is NOT treated as zero debt."""
    return any(o.status in ("ACTIVE", "CLOSED") for o in obligations)


def compute_month(month: date, ctxns: list[ClassifiedTxn], debt_service: float,
                  cfg: ScoringConfig = CONFIG) -> MonthMetrics:
    credits = [c for c in ctxns if c.txn.type == "CREDIT"]
    sales = [c for c in credits if is_verified_sale(c, cfg)]
    verified = sum(c.txn.amount for c in sales)
    expenses = sum(c.txn.amount for c in ctxns if c.txn.type == "DEBIT" and c.classification in EXPENSE_CLASSES)
    per_day = Counter(c.txn.when.date() for c in sales)
    by_cp = defaultdict(float)
    for c in sales:
        if c.txn.counterparty_id is not None:
            by_cp[c.txn.counterparty_id] += c.txn.amount
    ranked = sorted(by_cp.values(), reverse=True)
    top1 = ranked[0] / verified * 100 if verified > 0 and ranked else 0.0
    top5 = sum(ranked[:5]) / verified * 100 if verified > 0 else 0.0
    surplus = verified - expenses
    return MonthMetrics(
        month=month, total_inflow=round(sum(c.txn.amount for c in credits), 2),
        verified_business_inflow=round(verified, 2), business_expenses=round(expenses, 2),
        operational_surplus=round(surplus, 2), existing_debt_service=round(debt_service, 2),
        net_available_cash_flow=round(surplus - debt_service, 2),
        active_business_days=sum(1 for n in per_day.values() if n >= cfg.min_sales_per_active_day),
        business_transaction_count=len(sales), unique_payers=len(by_cp),
        top_counterparty_inflow_share=round(min(100, top1), 2), top_5_counterparty_inflow_share=round(min(100, top5), 2))


def compute_all_months(ctxns: list[ClassifiedTxn], obligations: list[ObligationIn],
                       cfg: ScoringConfig = CONFIG) -> list[MonthMetrics]:
    by_month = defaultdict(list)
    for c in ctxns:
        by_month[month_start(c.txn.when.date())].append(c)
    ds = monthly_debt_service(obligations)
    return [compute_month(m, by_month[m], ds, cfg) for m in sorted(by_month)]


@dataclass
class WindowSummary:
    months: int
    start: date
    end: date
    total_inflow: float
    verified_inflow: float
    expenses: float
    surplus: float
    net: float
    avg_verified_inflow: float
    avg_expenses: float
    avg_surplus: float
    avg_net: float
    avg_active_days: float
    avg_txn_count: float
    avg_unique_payers: float
    verified_ratio: float      # verified / total inflow, %
    expense_ratio: float       # expenses / verified inflow, %
    margin_pct: float          # surplus / verified inflow, %
    surplus_cv: float
    inflow_cv: float
    min_monthly_surplus: float
    positive_surplus_months_pct: float
    positive_net_months_pct: float
    top1_share: float          # inflow-weighted, %
    top5_share: float
    debt_ratio: float | None   # existing debt service as % of surplus; None = unknown


def summarize_window(months: list[MonthMetrics], known_obligations: bool) -> WindowSummary:
    n = len(months)
    ver = [m.verified_business_inflow for m in months]
    sur = [m.operational_surplus for m in months]
    net = [m.net_available_cash_flow for m in months]
    tot_ver = sum(ver)
    tot_in = sum(m.total_inflow for m in months)
    tot_exp = sum(m.business_expenses for m in months)
    avg_sur, avg_debt = mean(sur), mean(m.existing_debt_service for m in months)
    if not known_obligations:
        debt_ratio = None
    elif avg_debt == 0:
        debt_ratio = 0.0
    else:
        debt_ratio = min(100.0, avg_debt / avg_sur * 100) if avg_sur > 0 else 100.0
    w = lambda attr: sum(getattr(m, attr) * m.verified_business_inflow for m in months) / tot_ver if tot_ver > 0 else 0.0
    return WindowSummary(
        months=n, start=months[0].month, end=months[-1].month, total_inflow=tot_in, verified_inflow=tot_ver,
        expenses=tot_exp, surplus=sum(sur), net=sum(net), avg_verified_inflow=mean(ver), avg_expenses=mean(m.business_expenses for m in months),
        avg_surplus=avg_sur, avg_net=mean(net), avg_active_days=mean(m.active_business_days for m in months),
        avg_txn_count=mean(m.business_transaction_count for m in months), avg_unique_payers=mean(m.unique_payers for m in months),
        verified_ratio=tot_ver / tot_in * 100 if tot_in else 0.0,
        expense_ratio=tot_exp / tot_ver * 100 if tot_ver > 0 else 100.0,
        margin_pct=sum(sur) / tot_ver * 100 if tot_ver > 0 else 0.0,
        surplus_cv=cv(sur), inflow_cv=cv(ver), min_monthly_surplus=min(sur),
        positive_surplus_months_pct=sum(1 for s in sur if s > 0) / n * 100,
        positive_net_months_pct=sum(1 for s in net if s > 0) / n * 100,
        top1_share=w("top_counterparty_inflow_share"), top5_share=w("top_5_counterparty_inflow_share"), debt_ratio=debt_ratio)
