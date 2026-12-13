"""Plain-language explanations generated from calculated metrics (never generic text)."""
from __future__ import annotations

from backend.services.metric_catalog import COMPONENT_LABELS, LABELS
from backend.services.scoring_engine import Detail
from backend.utils.calculations import indianize

_T = {  # key: (positive text, negative text)
    "avg_active_days": ("Credible business activity on {v:.0f} days per month on average.", "Credible business activity on only {v:.0f} days per month on average."),
    "avg_txn_count": ("{v:.0f} verified customer sales per month show steady trading.", "Only {v:.0f} verified customer sales per month."),
    "inflow_cv": ("Verified monthly inflow is steady (variation {v:.0%}).", "Verified monthly inflow varies widely (variation {v:.0%})."),
    "verified_ratio": ("{v:.0f}% of incoming money is verified business inflow.", "Only {v:.0f}% of incoming money is verified business inflow; the rest is personal, unclear or possibly circular."),
    "margin_pct": ("Operational surplus is {v:.0f}% of verified business inflow after expenses.", "Operational surplus is only {v:.0f}% of verified business inflow; expenses absorb most revenue."),
    "surplus_cv": ("Monthly surplus is consistent (variation {v:.0%}).", "Monthly surplus is inconsistent (variation {v:.0%})."),
    "positive_months": ("Surplus was positive in {v:.0f}% of months.", "Surplus was positive in only {v:.0f}% of months."),
    "avg_inflow": ("Verified business inflow averages ₹{v:,.0f} per month.", "Verified business inflow averages only ₹{v:,.0f} per month."),
    "unique_payers": ("About {v:.0f} distinct paying customers per month.", "Only about {v:.0f} distinct paying customers per month, a thin customer base."),
    "top1_share": ("No single counterparty dominates (largest is {v:.0f}% of verified inflow).", "{v:.0f}% of verified inflow comes from a single counterparty."),
    "top5_share": ("The top 5 counterparties supply only {v:.0f}% of verified inflow.", "{v:.0f}% of verified inflow comes from the top 5 counterparties."),
    "round_trips": ("No rapid round-trip transfers detected.", "{v:.0f} credits were returned to the sender within 72 hours: potential circular activity."),
    "circular_share": ("Negligible inflow shows potential circular activity.", "{v:.0f}% of total inflow shows potential circular activity, which is weaker evidence of genuine revenue."),
    "spike_ratio": ("Daily inflows are even, with no unusual spikes.", "Peak daily inflow was {v:.1f}x a typical active day: an unusual transaction pattern."),
    "dormant": ("No long gaps in business activity.", "Longest stretch without verified sales was {v:.0f} days."),
    "cc_avg_net": ("Net available cash flow averages ₹{v:,.0f} per month after known obligations.", "Net available cash flow averages only ₹{v:,.0f} per month."),
    "cc_net_positive_months": ("Net cash flow was positive in {v:.0f}% of months.", "Net cash flow was positive in only {v:.0f}% of months."),
    "cc_surplus_cv": ("Cash generation is stable (variation {v:.0%}).", "Cash generation is unstable (variation {v:.0%})."),
    "cc_active_days": ("Operating activity of {v:.0f} days per month supports repayment capacity.", "Operating activity of only {v:.0f} days per month limits repayment capacity."),
    "cc_debt_ratio": ("Known repayment obligations take only {v:.0f}% of operating surplus.", "Known repayment obligations take {v:.0f}% of operating surplus."),
}
_SKIP = {"cc_surplus_cv", "cc_active_days"}  # duplicate Business Activity / Cash-Flow wording


def detail_text(d: Detail, positive: bool) -> str:
    return indianize(_T[d.key][0 if positive else 1].format(v=d.value))


def build_explanations(details: list[Detail], max_each: int = 4) -> list[dict]:
    pos, neg = [], []
    for d in details:
        if d.key in _SKIP:
            continue
        if d.value is None:
            if d.key == "cc_debt_ratio":
                neg.append({"impact_type": "NEGATIVE", "metric_involved": "existing_obligations", "score_impact": 0,
                            "explanation_text": "No verified repayment-obligation data is available. Existing debt is not assumed to be zero, so this part of Credit Capacity is scored neutrally.", "_mag": 0.15})
            continue
        raw = (d.sub - 50) * d.weight * d.component_weight
        if abs(raw) < 0.2:
            continue
        impact = int(round(raw)) or (1 if raw > 0 else -1)
        if d.sub >= 65 and raw > 0:
            pos.append({"impact_type": "POSITIVE", "metric_involved": d.key, "score_impact": impact,
                        "explanation_text": indianize(_T[d.key][0].format(v=d.value)), "_mag": raw})
        elif d.sub < 50 and raw < 0:
            neg.append({"impact_type": "NEGATIVE", "metric_involved": d.key, "score_impact": impact,
                        "explanation_text": indianize(_T[d.key][1].format(v=d.value)), "_mag": -raw})
    pos.sort(key=lambda e: -e["_mag"])
    neg.sort(key=lambda e: -e["_mag"])
    out = pos[:max_each] + neg[:max_each]
    for e in out:
        e.pop("_mag")
    return out


def main_reason(score: int, explanations: list[dict], recommendations: list[dict]) -> str:
    pos = next((e for e in explanations if e["impact_type"] == "POSITIVE"), None)
    parts = []
    if pos:
        parts.append(f"Strongest factor: {pos['explanation_text'][0].lower() + pos['explanation_text'][1:]}")
    if recommendations:
        parts.append(f"Largest improvement opportunity: {LABELS.get(recommendations[0]['target_metric'], 'cash flow').lower()}.")
    elif not pos:
        parts.append("The score reflects limited evidence of consistent, verified business activity.")
    return " ".join(parts) or f"VendorScore {score}."


def explain_score_change(prev: dict, cur: dict, ps, cs) -> dict:
    """prev/cur: {'score': int, 'components': {...}}; ps/cs: WindowSummary for each score's window."""
    r = []

    def add(mag, text, helps):
        r.append((mag, {"direction": "UP" if helps else "DOWN", "text": text}))

    da = cs.avg_active_days - ps.avg_active_days
    if abs(da) >= 1:
        add(abs(da) * 2, f"{abs(da):.0f} {'more' if da > 0 else 'fewer'} active business days per month ({ps.avg_active_days:.0f} to {cs.avg_active_days:.0f})", da > 0)
    de = cs.expense_ratio - ps.expense_ratio
    if abs(de) >= 3:
        add(abs(de), f"{'higher' if de > 0 else 'lower'} expense-to-inflow ratio ({ps.expense_ratio:.0f}% to {cs.expense_ratio:.0f}%)", de < 0)
    dc = cs.top1_share - ps.top1_share
    if abs(dc) >= 5:
        add(abs(dc), f"{'increased' if dc > 0 else 'reduced'} counterparty concentration (top counterparty {ps.top1_share:.0f}% to {cs.top1_share:.0f}%)", dc < 0)
    if ps.avg_verified_inflow > 0:
        di = (cs.avg_verified_inflow / ps.avg_verified_inflow - 1) * 100
        if abs(di) >= 5:
            add(abs(di) / 2, f"verified business inflow {'up' if di > 0 else 'down'} {abs(di):.0f}% per month", di > 0)
    if ps.avg_unique_payers > 0:
        dp = (cs.avg_unique_payers / ps.avg_unique_payers - 1) * 100
        if abs(dp) >= 10:
            add(abs(dp) / 2, f"{'more' if dp > 0 else 'fewer'} distinct payers ({ps.avg_unique_payers:.0f} to {cs.avg_unique_payers:.0f} per month)", dp > 0)
    for k, label in COMPONENT_LABELS.items():
        d = cur["components"][k] - prev["components"][k]
        if abs(d) >= 3:
            add(abs(d), f"{label} {'improved' if d > 0 else 'fell'} from {prev['components'][k]} to {cur['components'][k]}", d > 0)
    r.sort(key=lambda x: -x[0])
    return {"previous_score": prev["score"], "current_score": cur["score"], "score_change": cur["score"] - prev["score"],
            "reasons": [{**x[1], "text": indianize(x[1]["text"])} for x in r[:5]]}
