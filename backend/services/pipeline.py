"""Database-backed orchestration of the pure engines. Python owns all business logic; SQL only persists."""
from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.config import CONFIG, ScoringConfig
from backend.models import (Counterparty, CreditObligation, IntegritySignal, MonthlyBusinessMetric, Recommendation,
                            ScoreExplanation, Transaction, TransactionClassification, VendorScore)
from backend.services.analysis import Analysis, analyze
from backend.services.cashflow_engine import compute_all_months
from backend.services.transaction_classifier import classify_transactions
from backend.services.types import ClassifiedTxn, MonthMetrics, ObligationIn, TxnIn
from backend.utils.calculations import to_local_naive


def load_txns(db: Session, vendor_id: int) -> list[TxnIn]:
    rows = db.execute(select(Transaction, Counterparty).outerjoin(Counterparty, Transaction.counterparty_id == Counterparty.id)
                      .where(Transaction.vendor_id == vendor_id).order_by(Transaction.transaction_date, Transaction.id)).all()
    return [TxnIn(t.id, to_local_naive(t.transaction_date), float(t.amount), t.transaction_type, t.channel, t.raw_narration or "",
                  t.counterparty_id, c.counterparty_type if c else None, bool(c.is_declared_business_partner) if c else False)
            for t, c in rows]


def load_obligations(db: Session, vendor_id: int) -> list[ObligationIn]:
    return [ObligationIn(float(o.monthly_payment), o.status)
            for o in db.scalars(select(CreditObligation).where(CreditObligation.vendor_id == vendor_id))]


def load_ctxns(db: Session, vendor_id: int) -> list[ClassifiedTxn]:
    txns = {t.id: t for t in load_txns(db, vendor_id)}
    active = {tc.transaction_id: tc for tc in db.scalars(
        select(TransactionClassification).join(Transaction, Transaction.id == TransactionClassification.transaction_id)
        .where(Transaction.vendor_id == vendor_id, TransactionClassification.is_active.is_(True)))}
    out = []
    for tid, t in txns.items():
        tc = active.get(tid)
        out.append(ClassifiedTxn(t, tc.classification if tc else "", float(tc.confidence_score or 0) if tc else 0.0,
                                 tc.classification_method if tc else ""))
    return out


def load_months(db: Session, vendor_id: int) -> list[MonthMetrics]:
    rows = db.scalars(select(MonthlyBusinessMetric).where(MonthlyBusinessMetric.vendor_id == vendor_id)
                      .order_by(MonthlyBusinessMetric.metric_month))
    f = lambda x: float(x or 0)
    return [MonthMetrics(r.metric_month, f(r.total_inflow), f(r.verified_business_inflow), f(r.business_expenses),
                         f(r.operational_surplus), f(r.existing_debt_service), f(r.net_available_cash_flow),
                         int(r.active_business_days or 0), int(r.business_transaction_count or 0), int(r.unique_payers or 0),
                         f(r.top_counterparty_inflow_share), f(r.top_5_counterparty_inflow_share)) for r in rows]


def classify_vendor(db: Session, vendor_id: int, cfg: ScoringConfig = CONFIG) -> int:
    """(Re)classify every transaction. Changed results deactivate the old row (history kept) and add a new active row."""
    new = classify_transactions(load_txns(db, vendor_id), cfg)
    active = {tc.transaction_id: tc for tc in db.scalars(
        select(TransactionClassification).join(Transaction, Transaction.id == TransactionClassification.transaction_id)
        .where(Transaction.vendor_id == vendor_id, TransactionClassification.is_active.is_(True)))}
    changed = 0
    for c in new:
        old = active.get(c.transaction_id)
        if old and (old.classification, round(float(old.confidence_score), 2), old.classification_method, old.model_version) == \
                (c.classification, round(c.confidence, 2), c.method, c.model_version):
            continue
        if old:
            old.is_active = False
        db.add(TransactionClassification(transaction_id=c.transaction_id, classification=c.classification,
                                         confidence_score=c.confidence, classification_method=c.method,
                                         model_version=c.model_version, is_active=True))
        changed += 1
    db.commit()
    return changed


def rebuild_metrics(db: Session, vendor_id: int, cfg: ScoringConfig = CONFIG) -> list[MonthMetrics]:
    months = compute_all_months(load_ctxns(db, vendor_id), load_obligations(db, vendor_id), cfg)
    existing = {r.metric_month: r for r in db.scalars(select(MonthlyBusinessMetric).where(MonthlyBusinessMetric.vendor_id == vendor_id))}
    fields = [f for f in MonthMetrics.__dataclass_fields__ if f != "month"]
    for m in months:
        row = existing.get(m.month) or MonthlyBusinessMetric(vendor_id=vendor_id, metric_month=m.month)
        for f in fields:
            setattr(row, f, getattr(m, f))
        db.add(row)
    db.commit()
    return months


def analyze_vendor(db: Session, vendor_id: int, as_of: date, cfg: ScoringConfig = CONFIG) -> Analysis:
    return analyze(as_of, load_months(db, vendor_id), load_ctxns(db, vendor_id), load_obligations(db, vendor_id), cfg)


def run_score(db: Session, vendor_id: int, as_of: date, cfg: ScoringConfig = CONFIG) -> tuple[VendorScore, bool]:
    """Create a score snapshot. Never overwrites: same (vendor, date, version) returns the existing row."""
    existing = db.scalars(select(VendorScore).where(VendorScore.vendor_id == vendor_id, VendorScore.score_date == as_of,
                                                    VendorScore.scoring_version == cfg.version)).first()
    if existing:
        return existing, False
    a = analyze_vendor(db, vendor_id, as_of, cfg)
    c = a.result.components
    row = VendorScore(vendor_id=vendor_id, score_date=as_of, analysis_period_start=a.window_start, analysis_period_end=as_of,
                      scoring_version=cfg.version, vendor_score=a.result.overall, score_band=a.result.band,
                      data_confidence=a.confidence.score, comp_business_activity=c["business_activity"],
                      comp_cash_flow_health=c["cash_flow_health"], comp_transaction_integrity=c["transaction_integrity"],
                      comp_credit_capacity=c["credit_capacity"])
    db.add(row)
    db.flush()
    i = a.integrity
    db.add(IntegritySignal(vendor_id=vendor_id, evaluation_date=as_of, payer_diversity_ratio=i.payer_diversity_ratio,
                           rapid_round_trip_count=i.rapid_round_trip_count, structuring_spike_score=i.structuring_spike_score,
                           dormant_period_flag=i.dormant_period_flag, potential_circular_risk_flag=i.potential_circular_risk_flag,
                           integrity_score=i.integrity_score, integrity_explanation=i.integrity_explanation))
    for e in a.explanations:
        db.add(ScoreExplanation(vendor_score_id=row.id, impact_type=e["impact_type"], metric_involved=e["metric_involved"],
                                explanation_text=e["explanation_text"], score_impact=e["score_impact"]))
    for r in a.recommendations:
        db.add(Recommendation(vendor_id=vendor_id, vendor_score_id=row.id, recommendation_text=r["recommendation_text"],
                              reasoning=r["reasoning"], target_metric=r["target_metric"], current_value=r["current_value"],
                              target_value=r["target_value"], status="ACTIVE"))
    db.commit()
    return row, True


def process_vendor(db: Session, vendor_id: int, score_dates: list[date], cfg: ScoringConfig = CONFIG) -> list[VendorScore]:
    classify_vendor(db, vendor_id, cfg)
    rebuild_metrics(db, vendor_id, cfg)
    return [run_score(db, vendor_id, d, cfg)[0] for d in score_dates]
