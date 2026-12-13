LABELS = {
    "avg_active_days": "Active business days", "avg_txn_count": "Verified sales transactions",
    "inflow_cv": "Revenue consistency", "verified_ratio": "Verified business inflow ratio",
    "margin_pct": "Operational surplus margin", "surplus_cv": "Surplus consistency",
    "positive_months": "Months with positive surplus", "avg_inflow": "Verified business inflow",
    "unique_payers": "Payer diversity", "top1_share": "Top counterparty concentration",
    "top5_share": "Top-5 counterparty concentration", "round_trips": "Rapid round-trip transfers",
    "circular_share": "Potential circular activity", "spike_ratio": "Transaction spikes",
    "dormant": "Dormant periods", "cc_avg_net": "Net available cash flow",
    "cc_surplus_cv": "Cash-generation stability", "cc_active_days": "Operating activity",
    "cc_net_positive_months": "Months with positive net cash flow", "cc_debt_ratio": "Existing repayment burden",
}
COMPONENT_LABELS = {
    "business_activity": "Business Activity", "cash_flow_health": "Cash-Flow Health",
    "transaction_integrity": "Transaction Integrity", "credit_capacity": "Credit Capacity",
}

CONF_LABELS = {
    "history_months": "Historical coverage", "txn_volume": "Transaction volume", "classified_share": "Classification coverage",
    "avg_confidence": "Classification confidence", "ambiguous_share": "Ambiguous transactions (lower is better)",
    "counterparty_coverage": "Counterparty coverage", "repayment_info": "Debt / repayment information",
}
UNITS = {
    "avg_active_days": "days", "avg_txn_count": "count", "inflow_cv": "variation", "verified_ratio": "percent",
    "margin_pct": "percent", "surplus_cv": "variation", "positive_months": "percent", "avg_inflow": "inr",
    "unique_payers": "count", "top1_share": "percent", "top5_share": "percent", "round_trips": "count",
    "circular_share": "percent", "spike_ratio": "multiple", "dormant": "days", "cc_avg_net": "inr",
    "cc_surplus_cv": "variation", "cc_active_days": "days", "cc_net_positive_months": "percent", "cc_debt_ratio": "percent",
    "history_months": "months", "txn_volume": "count", "classified_share": "percent", "avg_confidence": "percent",
    "ambiguous_share": "percent", "counterparty_coverage": "percent",
}


def fmt_value(key: str, v) -> str:
    """Display string for a metric value; the frontend prints it as-is."""
    from backend.utils.calculations import inr
    if key == "repayment_info":
        return "Available" if v and v >= 50 else "Not available"
    if v is None:
        return "Not available"
    u = UNITS.get(key, "count")
    return {"days": f"{v:.0f} days", "count": f"{v:,.0f}", "percent": f"{v:.0f}%", "variation": f"{v * 100:.0f}% variation",
            "inr": inr(v), "multiple": f"{v:.1f}x typical day", "months": f"{v:.0f} month(s)"}[u]
