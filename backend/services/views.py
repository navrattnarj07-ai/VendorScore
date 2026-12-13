"""Pure view builders: turn an Analysis into API-ready blocks (display strings included).
No DB or web imports. The frontend prints these values; it calculates nothing."""
from __future__ import annotations

from collections import defaultdict

from backend.config import CONFIG, ScoringConfig
from backend.services.analysis import Analysis
from backend.services.explanation_engine import _T, detail_text
from backend.services.loan_package import payer_diversity_label, revenue_confidence_label
from backend.services.metric_catalog import COMPONENT_LABELS, CONF_LABELS, LABELS, fmt_value
from backend.utils.calculations import indianize, inr, mean, month_end, scale

r1 = lambda x: None if x is None else round(float(x), 1)
status_of = lambda sub: "GOOD" if sub >= 65 else "WATCH" if sub < 50 else "NEUTRAL"


def financial_view(a: Analysis) -> dict:
    L, s = a.latest, a.summary
    tot, ver = L.total_inflow, L.verified_business_inflow
    pct_of = lambda x: round(x / tot * 100, 1) if tot else 0.0
    return {
        "month": L.month.isoformat(), "days_in_month": month_end(L.month).day, "total_inflow": tot,
        "verified_business_inflow": ver, "unverified_inflow": round(tot - ver, 2), "business_expenses": L.business_expenses,
        "operational_surplus": L.operational_surplus, "net_available_cash_flow": L.net_available_cash_flow,
        "existing_debt_service": L.existing_debt_service, "obligations_known": a.obligations_known,
        "active_business_days": L.active_business_days, "unique_business_payers": L.unique_payers,
        "verified_business_inflow_ratio_pct": r1(ver / tot * 100) if tot else 0.0,
        "expense_to_inflow_ratio_pct": r1(L.business_expenses / ver * 100) if ver else None,
        "flow": [{"key": "total_inflow", "label": "Total incoming money", "amount": tot, "pct_of_total": 100.0 if tot else 0.0},
                 {"key": "verified_business_inflow", "label": "Verified business inflow", "amount": ver, "pct_of_total": pct_of(ver)},
                 {"key": "business_expenses", "label": "Business expenses", "amount": L.business_expenses, "pct_of_total": pct_of(L.business_expenses)},
                 {"key": "operational_surplus", "label": "Operational surplus", "amount": L.operational_surplus, "pct_of_total": pct_of(L.operational_surplus)}],
        "window_average": {
            "months": s.months, "verified_business_inflow": round(s.avg_verified_inflow), "business_expenses": round(s.avg_expenses),
            "operational_surplus": round(s.avg_surplus), "net_available_cash_flow": round(s.avg_net),
            "existing_debt_service": round(mean(m.existing_debt_service for m in a.months_window)),
            "active_business_days": r1(s.avg_active_days), "unique_business_payers": r1(s.avg_unique_payers),
            "verified_business_inflow_ratio_pct": r1(s.verified_ratio), "expense_to_inflow_ratio_pct": r1(s.expense_ratio),
            "surplus_margin_pct": r1(s.margin_pct), "surplus_variation": round(s.surplus_cv, 3), "min_monthly_surplus": s.min_monthly_surplus}}


def _summary_sentence(details) -> str:
    texts = [d for d in details if d.value is not None and d.key in _T]
    pos = [d for d in texts if d.sub >= 65]
    neg = [d for d in texts if d.sub < 50]
    parts = []
    if pos:
        parts.append(detail_text(max(pos, key=lambda d: d.sub * d.weight), True))
    if neg:
        parts.append(detail_text(min(neg, key=lambda d: (d.sub - 50) * d.weight), False))
    return " ".join(parts) or "Mid-range across the measures in this dimension."


def component_views(a: Analysis, cfg: ScoringConfig = CONFIG) -> list[dict]:
    s, L, i = a.summary, a.latest, a.integrity
    days = month_end(L.month).day
    by = defaultdict(list)
    for d in a.result.details:
        by[d.component].append(d)
    avg_debt = mean(m.existing_debt_service for m in a.months_window)
    hl = {
        "business_activity": [
            f"{s.avg_active_days:.0f} active business days per month on average ({L.active_business_days}/{days} in the latest month)",
            f"{s.avg_txn_count:.0f} verified business transactions per month",
            f"{s.verified_ratio:.0f}% of incoming money verified as business inflow",
            f"Monthly verified inflow varies by {s.inflow_cv * 100:.0f}% ({'consistent' if s.inflow_cv <= 0.15 else 'uneven'} operating activity)"],
        "cash_flow_health": [
            f"₹{s.avg_verified_inflow:,.0f} verified business inflow per month",
            f"₹{s.avg_expenses:,.0f} business expenses per month",
            f"₹{s.avg_surplus:,.0f} operational surplus per month ({s.margin_pct:.0f}% margin)",
            f"Surplus was positive in {s.positive_surplus_months_pct:.0f}% of months"],
        "transaction_integrity": [
            f"{s.avg_unique_payers:.0f} distinct verified business payers per month",
            f"Top counterparty supplies {s.top1_share:.0f}% of verified inflow; top 5 supply {s.top5_share:.0f}%",
            (f"{i.rapid_round_trip_count} credits show potential circular activity ({i.circular_share:.0f}% of total inflow)"
             if i.rapid_round_trip_count else "No rapid round-trip activity detected"),
            f"Longest stretch without verified sales: {i.longest_gap_days} days"],
        "credit_capacity": [
            f"₹{s.avg_net:,.0f} net available cash flow per month",
            (f"Existing debt service ₹{avg_debt:,.0f} per month ({s.debt_ratio:.0f}% of operating surplus)" if a.obligations_known
             else "No verified repayment data; existing debt is not assumed to be zero"),
            f"Net cash flow was positive in {s.positive_net_months_pct:.0f}% of months",
            f"{s.avg_active_days:.0f} active business days per month support cash generation"]}
    out = []
    for k, label in COMPONENT_LABELS.items():
        ds = by[k]
        score = a.result.components[k]
        out.append({
            "key": k, "label": label, "score": score, "weight_pct": round(cfg.component_weights[k] * 100),
            "points": round(score * cfg.component_weights[k], 1),
            "metrics": [{"key": d.key, "label": LABELS[d.key], "display": fmt_value(d.key, d.value), "sub_score": d.sub,
                         "weight_pct": round(d.weight * 100)} for d in ds],
            "highlights": [indianize(t) for t in hl[k]], "summary": _summary_sentence(ds)})
    return out


def integrity_view(a: Analysis, cfg: ScoringConfig = CONFIG) -> dict:
    i, s = a.integrity, a.summary
    det = {d.key: d for d in a.result.details}
    verified_sub = scale(s.verified_ratio, *cfg.anchors["verified_ratio"])

    def sig(key, label, display, sub, good, watch, neutral="Within a middle range: neither a clear strength nor a concern."):
        st = status_of(sub)
        return {"key": key, "label": label, "display": display, "status": st, "sub_score": round(sub, 1),
                "why": good if st == "GOOD" else watch if st == "WATCH" else neutral}

    signals = [
        sig("unique_payers", "Unique verified business payers", f"{s.avg_unique_payers:.0f} per month", det["unique_payers"].sub,
            "A broad base of distinct paying customers means revenue does not depend on a few relationships.",
            "Few distinct payers gives weaker evidence that revenue comes from a genuine customer base."),
        sig("top1_share", "Top-1 counterparty share of verified inflow", f"{s.top1_share:.0f}%", det["top1_share"].sub,
            "Most verified business inflow comes from a broad customer base, reducing dependence on a single counterparty.",
            "A large share of verified inflow comes from one counterparty, reducing confidence in transaction diversity."),
        sig("top5_share", "Top-5 counterparty share of verified inflow", f"{s.top5_share:.0f}%", det["top5_share"].sub,
            "Verified inflow is spread widely, not concentrated in a handful of counterparties.",
            "A high share of verified inflow comes from a small number of counterparties: concentrated transaction activity."),
        sig("circular", "Potential circular activity", (f"{i.rapid_round_trip_count} credits ({i.circular_share:.0f}% of inflow)" if i.rapid_round_trip_count else "None detected"),
            min(det["round_trips"].sub, det["circular_share"].sub),
            f"No money was returned to its sender within {cfg.round_trip_hours} hours, so inflow looks like genuine sales.",
            f"Money received was sent back to the same counterparty within {cfg.round_trip_hours} hours. This is potential circular activity and gives weaker evidence of genuine business revenue."),
        sig("spike_ratio", "Unusual transaction spikes", ("None" if i.spike_ratio < 3 else f"{i.spike_ratio:.1f}x a typical day"), det["spike_ratio"].sub,
            "Daily inflows are evenly spread with no unusual single-day spikes.",
            "A single day brought far more inflow than a typical day: an unusual transaction pattern worth explaining."),
        sig("dormant", "Longest gap without verified sales", f"{i.longest_gap_days} days", (min(det["dormant"].sub, 40.0) if i.dormant_period_flag else det["dormant"].sub),
            "Business activity is regular, with no long dormant stretches.",
            "A long stretch with no verified sales weakens evidence of continuous operation."),
        sig("verified_ratio", "Verified business inflow ratio", f"{s.verified_ratio:.0f}%", verified_sub,
            "Most incoming money is verified business inflow, so gross inflow is a fair picture of business revenue.",
            "Much of the incoming money is personal, unclear or possibly circular, so gross inflow overstates business revenue."),
    ]
    return {"integrity_score": i.integrity_score, "payer_diversity": payer_diversity_label(s.avg_unique_payers, cfg),
            "payer_diversity_ratio_pct": i.payer_diversity_ratio, "unique_payers_per_month": r1(s.avg_unique_payers),
            "top_counterparty_share_pct": r1(s.top1_share), "top_5_counterparty_share_pct": r1(s.top5_share),
            "potential_circular_activity": i.potential_circular_risk_flag, "rapid_round_trip_count": i.rapid_round_trip_count,
            "circular_share_pct": i.circular_share, "dormant_period": i.dormant_period_flag, "longest_gap_days": i.longest_gap_days,
            "spike_ratio": i.spike_ratio, "structuring_spike_score": i.structuring_spike_score,
            "revenue_confidence": revenue_confidence_label(s.verified_ratio, cfg),
            "verified_business_inflow_ratio_pct": r1(s.verified_ratio), "explanation": i.integrity_explanation, "signals": signals}


def confidence_view(a: Analysis, cfg: ScoringConfig = CONFIG) -> dict:
    c = a.confidence
    return {"score": c.score,
            "factors": [{"key": k, "label": CONF_LABELS[k], "display": fmt_value(k, c.values[k]), "sub_score": round(c.subs[k], 1),
                         "weight_pct": round(w * 100)} for k, w in cfg.conf_weights.items()],
            "limitations": c.limitations}
