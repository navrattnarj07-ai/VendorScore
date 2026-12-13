"""Build API payloads from stored rows + deterministic re-analysis. No scoring rules live here."""
from __future__ import annotations

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from backend.config import CONFIG, DATA_LABEL, DEMO_ARCHETYPES, DISCLAIMER
from backend.models import (Counterparty, IntegritySignal, LoanApplicationPackage, MonthlyBusinessMetric, Recommendation,
                            ScoreExplanation, Transaction, TransactionClassification, User, Vendor, VendorScore)
from backend.services import loan_package as lp
from backend.services import views
from backend.services.explanation_engine import explain_score_change
from backend.services.metric_catalog import COMPONENT_LABELS, LABELS
from backend.services.pipeline import analyze_vendor
from backend.services.transaction_classifier import rule_description
from backend.utils.calculations import indianize, month_end, to_local_naive

COMP_COLS = {"business_activity": "comp_business_activity", "cash_flow_health": "comp_cash_flow_health",
             "transaction_integrity": "comp_transaction_integrity", "credit_capacity": "comp_credit_capacity"}
CLASS_LABELS = {"CUSTOMER_SALE": "Customer sale", "SUPPLIER_PAYMENT": "Supplier payment", "BUSINESS_EXPENSE": "Business expense",
                "PERSONAL_TRANSFER": "Personal transfer", "POSSIBLE_CIRCULAR_TRANSACTION": "Potential circular activity", "OTHER": "Other"}
SNAPSHOT_NOTE = ("This package represents the financial state at the time it was generated. Later score changes do not modify this snapshot. "
                 "Score, band, Data Confidence, verified inflow, surplus, net cash flow, growth trajectory and observations are stored on the package. "
                 "Component scores and integrity come from the score snapshot it links to.")
r1 = lambda x: None if x is None else round(float(x), 1)


def latest_score(db: Session, vendor_id: int) -> VendorScore | None:
    return db.scalars(select(VendorScore).where(VendorScore.vendor_id == vendor_id)
                      .order_by(VendorScore.score_date.desc(), VendorScore.id.desc())).first()


def previous_score(db: Session, vendor_id: int, score: VendorScore) -> VendorScore | None:
    return db.scalars(select(VendorScore).where(VendorScore.vendor_id == vendor_id, VendorScore.score_date < score.score_date)
                      .order_by(VendorScore.score_date.desc(), VendorScore.id.desc())).first()


def vendor_dict(db: Session, v: Vendor) -> dict:
    user = db.get(User, v.user_id)
    return {"id": v.id, "business_name": v.business_name, "business_type": v.business_type, "city": v.city,
            "years_in_operation": float(v.years_in_operation) if v.years_in_operation is not None else None,
            "onboarding_date": v.onboarding_date.isoformat(),
            "demo_archetype": DEMO_ARCHETYPES.get(user.username) if user else None}


def comps_of(score: VendorScore) -> dict:
    return {k: getattr(score, col) for k, col in COMP_COLS.items()}


def score_payload(db: Session, vendor: Vendor, score: VendorScore) -> dict:
    a = analyze_vendor(db, vendor.id, score.score_date)
    comps = comps_of(score)
    consistent = (a.result.overall == score.vendor_score and a.result.components == comps and a.confidence.score == score.data_confidence)
    expl = db.scalars(select(ScoreExplanation).where(ScoreExplanation.vendor_score_id == score.id).order_by(ScoreExplanation.id)).all()
    fmt = lambda e: {"metric": e.metric_involved, "label": LABELS.get(e.metric_involved, "Repayment obligations"),
                     "text": indianize(e.explanation_text), "score_impact": e.score_impact}
    change = None
    prev = previous_score(db, vendor.id, score)
    if prev:
        pa = analyze_vendor(db, vendor.id, prev.score_date)
        change = explain_score_change({"score": prev.vendor_score, "components": comps_of(prev)},
                                      {"score": score.vendor_score, "components": comps}, pa.summary, a.summary)
        change["previous_score_date"] = prev.score_date.isoformat()
    recs = db.scalars(select(Recommendation).where(Recommendation.vendor_score_id == score.id).order_by(Recommendation.id)).all()
    live = {r["target_metric"]: r for r in a.recommendations} if consistent else {}
    comp_views = views.component_views(a)
    for cv in comp_views:  # the stored score row is the source of truth for component scores
        cv["score"] = comps[cv["key"]]
    return {
        "vendor": vendor_dict(db, vendor),
        "score": {"id": score.id, "vendor_score": score.vendor_score, "band": score.score_band,
                  "band_label": CONFIG.band_labels[score.score_band], "data_confidence": score.data_confidence,
                  "score_date": score.score_date.isoformat(), "analysis_period_start": score.analysis_period_start.isoformat(),
                  "analysis_period_end": score.analysis_period_end.isoformat(), "scoring_version": score.scoring_version,
                  "band_thresholds": {"A": CONFIG.band_a_min, "B": CONFIG.band_b_min}},
        "components": comp_views,
        "explanations": {"positive": [fmt(e) for e in expl if e.impact_type == "POSITIVE"],
                         "negative": [fmt(e) for e in expl if e.impact_type == "NEGATIVE"]},
        "main_reason": a.main_reason,
        "improvement": {"potential_score": a.potential_score if consistent else score.vendor_score, "is_estimate": True,
                        "note": "Estimate only, not a guarantee.",
                        "recommendations": [{"text": indianize(r.recommendation_text), "reasoning": r.reasoning,
                                             "why_it_matters": live.get(r.target_metric, {}).get("why_it_matters"),
                                             "estimated_gain": live.get(r.target_metric, {}).get("estimated_gain"),
                                             "target_metric": r.target_metric, "current_value": r1(r.current_value),
                                             "target_value": r1(r.target_value), "status": r.status} for r in recs]},
        "score_change": change, "financial_summary": views.financial_view(a), "integrity": views.integrity_view(a),
        "confidence_detail": views.confidence_view(a),
        "growth": {"trajectory": a.growth.trajectory, "note": a.growth.note, "slope_pct_per_month": r1(a.growth.slope_pct_per_month)},
        "limitations": a.limitations, "data_label": DATA_LABEL, "disclaimer": DISCLAIMER, "trace_consistent": consistent,
    }


def trace_payload(db: Session, vendor: Vendor, score: VendorScore) -> dict:
    """Why did this vendor get this score? Sub-metric breakdown re-derived from stored metrics and classifications."""
    a = analyze_vendor(db, vendor.id, score.score_date)
    sig = db.scalars(select(IntegritySignal).where(IntegritySignal.vendor_id == vendor.id, IntegritySignal.evaluation_date == score.score_date)
                     .order_by(IntegritySignal.id.desc())).first()
    return {"score_id": score.id, "vendor_score": score.vendor_score, "formula": {k: v for k, v in CONFIG.component_weights.items()},
            "weights_note": "Prototype assumptions, not empirically validated.",
            "components": [{"key": k, "label": COMPONENT_LABELS[k], "score": score_v, "weight": CONFIG.component_weights[k],
                            "details": [{"metric": d.key, "label": LABELS[d.key], "value": None if d.value is None else round(float(d.value), 2),
                                         "sub_score": d.sub, "weight_in_component": d.weight, "points_of_overall": round(d.points, 2)}
                                        for d in a.result.details if d.component == k]}
                           for k, score_v in comps_of(score).items()],
            "months_used": [m.month.isoformat() for m in a.months_window],
            "data_confidence": {"score": a.confidence.score, "inputs": {k: round(float(v), 1) for k, v in a.confidence.values.items()}},
            "integrity_signal_row": None if not sig else {"integrity_score": float(sig.integrity_score), "rapid_round_trip_count": sig.rapid_round_trip_count,
                                                          "potential_circular_risk_flag": sig.potential_circular_risk_flag, "explanation": sig.integrity_explanation},
            "consistent_with_stored_score": a.result.overall == score.vendor_score and a.result.components == comps_of(score)}


def history_payload(db: Session, vendor_id: int) -> list[dict]:
    rows = db.scalars(select(VendorScore).where(VendorScore.vendor_id == vendor_id).order_by(VendorScore.score_date, VendorScore.id)).all()
    out, prev, prev_a = [], None, None
    for s in rows:
        a = analyze_vendor(db, vendor_id, s.score_date)
        change = None
        if prev:
            change = explain_score_change({"score": prev.vendor_score, "components": comps_of(prev)},
                                          {"score": s.vendor_score, "components": comps_of(s)}, prev_a.summary, a.summary)
            change["previous_score_date"] = prev.score_date.isoformat()
        out.append({"id": s.id, "score_date": s.score_date.isoformat(), "vendor_score": s.vendor_score, "band": s.score_band,
                    "data_confidence": s.data_confidence, "scoring_version": s.scoring_version, "components": comps_of(s),
                    "analysis_period_start": s.analysis_period_start.isoformat(), "analysis_period_end": s.analysis_period_end.isoformat(),
                    "score_change": change})
        prev, prev_a = s, a
    return out


def _metric_row(db: Session, vendor_id: int, month):
    return db.scalars(select(MonthlyBusinessMetric).where(MonthlyBusinessMetric.vendor_id == vendor_id,
                                                         MonthlyBusinessMetric.metric_month == month.replace(day=1))).first()


def _integrity_row(db: Session, vendor_id: int, on):
    return db.scalars(select(IntegritySignal).where(IntegritySignal.vendor_id == vendor_id, IntegritySignal.evaluation_date == on)
                      .order_by(IntegritySignal.id.desc())).first()


def vendor_summary(db: Session, v: Vendor) -> dict:
    d = vendor_dict(db, v)
    s = latest_score(db, v.id)
    d.update({"vendor_score": None, "band": None, "band_label": None, "data_confidence": None, "total_inflow_latest_month": None,
              "verified_inflow_latest_month": None, "active_business_days": None, "unique_business_payers": None,
              "top_counterparty_share_pct": None, "top_5_counterparty_share_pct": None, "operational_surplus": None,
              "integrity_score": None, "score_date": None})
    if s:
        m, sig = _metric_row(db, v.id, s.analysis_period_end), _integrity_row(db, v.id, s.score_date)
        d.update({"vendor_score": s.vendor_score, "band": s.score_band, "band_label": CONFIG.band_labels[s.score_band],
                  "data_confidence": s.data_confidence, "score_date": s.score_date.isoformat(),
                  "integrity_score": float(sig.integrity_score) if sig else s.comp_transaction_integrity})
        if m:
            d.update({"total_inflow_latest_month": float(m.total_inflow), "verified_inflow_latest_month": float(m.verified_business_inflow),
                      "active_business_days": m.active_business_days, "unique_business_payers": m.unique_payers,
                      "top_counterparty_share_pct": float(m.top_counterparty_inflow_share or 0),
                      "top_5_counterparty_share_pct": float(m.top_5_counterparty_inflow_share or 0),
                      "operational_surplus": float(m.operational_surplus)})
    return d


def metrics_payload(db: Session, vendor: Vendor) -> dict:
    rows = db.scalars(select(MonthlyBusinessMetric).where(MonthlyBusinessMetric.vendor_id == vendor.id).order_by(MonthlyBusinessMetric.metric_month)).all()
    f = lambda x: float(x or 0)
    months = [{"month": r.metric_month.isoformat(), "total_inflow": f(r.total_inflow), "verified_business_inflow": f(r.verified_business_inflow),
               "business_expenses": f(r.business_expenses), "operational_surplus": f(r.operational_surplus),
               "existing_debt_service": f(r.existing_debt_service), "net_available_cash_flow": f(r.net_available_cash_flow),
               "active_business_days": r.active_business_days, "business_transaction_count": r.business_transaction_count,
               "unique_payers": r.unique_payers, "top_counterparty_inflow_share": f(r.top_counterparty_inflow_share),
               "top_5_counterparty_inflow_share": f(r.top_5_counterparty_inflow_share),
               "verified_business_inflow_ratio_pct": r1(f(r.verified_business_inflow) / f(r.total_inflow) * 100) if f(r.total_inflow) else 0.0,
               "expense_to_inflow_ratio_pct": r1(f(r.business_expenses) / f(r.verified_business_inflow) * 100) if f(r.verified_business_inflow) else None,
               "surplus_margin_pct": r1(f(r.operational_surplus) / f(r.verified_business_inflow) * 100) if f(r.verified_business_inflow) else None}
              for r in rows]
    out = {"vendor_id": vendor.id, "data_label": DATA_LABEL, "months": months}
    s = latest_score(db, vendor.id)
    if s:
        a = analyze_vendor(db, vendor.id, s.score_date)
        out.update({"as_of": s.score_date.isoformat(), "financial_summary": views.financial_view(a), "integrity": views.integrity_view(a),
                    "growth": {"trajectory": a.growth.trajectory, "note": a.growth.note, "slope_pct_per_month": r1(a.growth.slope_pct_per_month)}})
    return out


def transactions_payload(db: Session, vendor_id: int, limit: int, offset: int, classification: str | None) -> dict:
    active = (TransactionClassification.transaction_id == Transaction.id) & TransactionClassification.is_active.is_(True)
    base = (select(Transaction, TransactionClassification, Counterparty)
            .outerjoin(TransactionClassification, active).outerjoin(Counterparty, Counterparty.id == Transaction.counterparty_id)
            .where(Transaction.vendor_id == vendor_id))
    if classification:
        base = base.where(TransactionClassification.classification == classification)
    cnt = (select(func.count()).select_from(Transaction).outerjoin(TransactionClassification, active)
           .where(Transaction.vendor_id == vendor_id))
    if classification:
        cnt = cnt.where(TransactionClassification.classification == classification)
    total = db.scalar(cnt)
    rows = db.execute(base.order_by(Transaction.transaction_date.desc(), Transaction.id.desc()).limit(limit).offset(offset)).all()
    thr = CONFIG.verified_confidence_threshold
    items = []
    for t, c, cp in rows:
        items.append({"id": t.id, "transaction_date": to_local_naive(t.transaction_date).isoformat(), "amount": float(t.amount),
                      "transaction_type": t.transaction_type, "direction_label": "Money in" if t.transaction_type == "CREDIT" else "Money out",
                      "channel": t.channel, "data_source": t.data_source, "narration": t.raw_narration, "counterparty_id": t.counterparty_id,
                      "counterparty_label": (f"…{cp.counterparty_hash[:6]}" if cp else "No counterparty (cash)"),
                      "counterparty_type": cp.counterparty_type if cp else None,
                      "classification": c.classification if c else None, "confidence_score": float(c.confidence_score) if c else None,
                      "classification_method": c.classification_method if c else None,
                      "rule_description": rule_description(c.classification_method) if c else None,
                      "model_version": c.model_version if c else None,
                      "counts_as_verified_business_inflow": bool(c and t.transaction_type == "CREDIT" and c.classification == "CUSTOMER_SALE"
                                                                  and float(c.confidence_score) >= thr)})
    credit = func.coalesce(func.sum(case((Transaction.transaction_type == "CREDIT", Transaction.amount), else_=0)), 0)
    debit = func.coalesce(func.sum(case((Transaction.transaction_type == "DEBIT", Transaction.amount), else_=0)), 0)
    agg = db.execute(select(TransactionClassification.classification, func.count(), credit, debit).select_from(Transaction)
                     .join(TransactionClassification, active).where(Transaction.vendor_id == vendor_id)
                     .group_by(TransactionClassification.classification)).all()
    tot_credit = sum(float(r[2]) for r in agg)
    summary = [{"classification": k, "label": CLASS_LABELS[k], "count": n, "credit_amount": float(cr), "debit_amount": float(dr),
                "credit_share_pct": round(float(cr) / tot_credit * 100, 1) if tot_credit else 0.0}
               for k, n, cr, dr in sorted(agg, key=lambda r: list(CLASS_LABELS).index(r[0]))]
    lo, hi = db.execute(select(func.min(Transaction.transaction_date), func.max(Transaction.transaction_date)).where(Transaction.vendor_id == vendor_id)).one()
    return {"total": total, "limit": limit, "offset": offset, "items": items, "summary": summary, "total_credit_amount": tot_credit,
            "verified_threshold": thr, "data_label": DATA_LABEL,
            "period_start": to_local_naive(lo).date().isoformat() if lo else None, "period_end": to_local_naive(hi).date().isoformat() if hi else None}


def package_payload(db: Session, pkg: LoanApplicationPackage) -> dict:
    """Frozen view: package columns + the score row it links to + the integrity signal written for that score date."""
    vendor = db.get(Vendor, pkg.vendor_id)
    score = db.get(VendorScore, pkg.vendor_score_id)
    obs = lp.decode(pkg.underwriting_observations or "")
    m, sig = _metric_row(db, pkg.vendor_id, score.analysis_period_end), _integrity_row(db, pkg.vendor_id, score.score_date)
    f = lambda x: float(x or 0)
    days = month_end(score.analysis_period_end).day
    payers = m.unique_payers if m else 0
    now = latest_score(db, pkg.vendor_id)
    # Derived from the frozen narrative, not from live obligation rows.
    debt_data = not any("repayment-obligation data" in o["text"] for o in obs)  # any level: legacy packages tagged it WATCH
    return {
        "package": {"id": pkg.id, "generated_date": pkg.generated_date.isoformat(), "status": pkg.package_status,
                    "vendor_score_id": pkg.vendor_score_id, "frozen": True,
                    "note": "This package represents the financial state at the time it was generated. Later score changes do not modify this snapshot."},
        "vendor_profile": vendor_dict(db, vendor),
        "vendorscore": {"vendor_score": pkg.vendor_score_snapshot, "band": pkg.score_band_snapshot, "band_label": CONFIG.band_labels[pkg.score_band_snapshot],
                        "data_confidence": pkg.data_confidence_snapshot, "scoring_version": score.scoring_version,
                        "analysis_period": [score.analysis_period_start.isoformat(), score.analysis_period_end.isoformat()],
                        "components": comps_of(score), "component_labels": COMPONENT_LABELS,
                        "component_weights_pct": {k: round(w * 100) for k, w in CONFIG.component_weights.items()}},
        "financial_profile": {
            "month": score.analysis_period_end.replace(day=1).isoformat(),
            "total_inflow": f(m.total_inflow) if m else None,
            "verified_business_inflow": float(pkg.verified_inflow_snapshot),
            "verified_inflow_ratio_pct": r1(f(m.verified_business_inflow) / f(m.total_inflow) * 100) if m and f(m.total_inflow) else None,
            "business_expenses": f(m.business_expenses) if m else None,
            "operational_surplus": float(pkg.operational_surplus_snapshot),
            "net_available_cash_flow": float(pkg.net_available_cash_flow_snapshot),
            "existing_debt_service": f(m.existing_debt_service) if m else None, "debt_data_available": debt_data,
            "active_business_days": f"{m.active_business_days}/{days}" if m else None,
            "unique_business_payers": payers, "payer_diversity": lp.payer_diversity_label(payers),
            "top_counterparty_share_pct": f(m.top_counterparty_inflow_share) if m else None,
            "top_5_counterparty_share_pct": f(m.top_5_counterparty_inflow_share) if m else None,
            "transaction_integrity": float(sig.integrity_score) if sig else score.comp_transaction_integrity,
            "potential_circular_activity": bool(sig.potential_circular_risk_flag) if sig else False,
            "growth_trajectory": pkg.growth_trajectory},
        "underwriting_observations": obs, "observation_groups": lp.group_observations(obs), "snapshot_note": SNAPSHOT_NOTE,
        "data_label": DATA_LABEL, "disclaimer": DISCLAIMER,
        "current_score_for_comparison": None if not now else {"vendor_score": now.vendor_score, "score_date": now.score_date.isoformat(),
                                                              "changed_since_package": now.vendor_score != pkg.vendor_score_snapshot}}
