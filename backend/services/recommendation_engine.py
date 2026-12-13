"""Recommendations derived from actual weak sub-metrics. Potential score is an ESTIMATE, not a guarantee."""
from __future__ import annotations

from backend.config import CONFIG, ScoringConfig
from backend.services.metric_catalog import LABELS, fmt_value
from backend.services.scoring_engine import Detail
from backend.utils.calculations import indianize, scale

# key: (theme, target(value), text(value, target))
RECO = {
    "avg_active_days": ("active_days", lambda v: min(v + 3, 26), lambda v, t: f"Maintain {t - v:.0f} additional active business days per month ({v:.0f} to {t:.0f})."),
    "cc_active_days": ("active_days", lambda v: min(v + 3, 26), lambda v, t: f"Maintain {t - v:.0f} additional active business days per month ({v:.0f} to {t:.0f})."),
    "avg_txn_count": ("txn_count", lambda v: min(v * 1.25, 120), lambda v, t: f"Increase verified customer sales from about {v:.0f} to {t:.0f} per month."),
    "inflow_cv": ("inflow_consistency", lambda v: max(v - 0.1, 0.05), lambda v, t: f"Maintain more consistent verified business inflows month to month (variation {v:.0%} to {t:.0%})."),
    "verified_ratio": ("verified_ratio", lambda v: min(v + 10, 90), lambda v, t: f"Take more sales through your UPI QR or business account and keep personal transfers separate (verified share {v:.0f}% to {t:.0f}%)."),
    "margin_pct": ("surplus_level", lambda v: min(max(v, 0) + 5, 30), lambda v, t: f"Improve post-expense surplus: lift surplus margin from {v:.0f}% to {t:.0f}% by trimming costs or pricing."),
    "surplus_cv": ("surplus_consistency", lambda v: max(v - 0.2, 0.1), lambda v, t: f"Improve post-expense surplus consistency (variation {v:.0%} to {t:.0%})."),
    "cc_surplus_cv": ("surplus_consistency", lambda v: max(v - 0.2, 0.1), lambda v, t: f"Improve post-expense surplus consistency (variation {v:.0%} to {t:.0%})."),
    "positive_months": ("positive_months", lambda v: 100.0, lambda v, t: "Aim for a positive operating surplus every month."),
    "cc_net_positive_months": ("positive_months", lambda v: 100.0, lambda v, t: "Aim for a positive operating surplus every month."),
    "avg_inflow": ("inflow_level", lambda v: min(v * 1.15, 60000), lambda v, t: f"Grow verified monthly sales from ₹{v:,.0f} to about ₹{t:,.0f}."),
    "unique_payers": ("payers", lambda v: min(v + 10, 50), lambda v, t: f"Broaden your customer base: about {t - v:.0f} more distinct paying customers per month."),
    "top1_share": ("concentration", lambda v: max(v - 10, 8), lambda v, t: f"Reduce dependence on a single counterparty (currently {v:.0f}% of verified inflow)."),
    "top5_share": ("concentration5", lambda v: max(v - 15, 30), lambda v, t: f"Reduce dependence on a small number of counterparties (top 5 supply {v:.0f}%)."),
    "round_trips": ("circular", lambda v: 0.0, lambda v, t: "Avoid money flowing straight back to the person who paid you; unexplained round trips weaken evidence of genuine revenue."),
    "circular_share": ("circular", lambda v: 0.0, lambda v, t: "Avoid money flowing straight back to the person who paid you; unexplained round trips weaken evidence of genuine revenue."),
    "spike_ratio": ("spikes", lambda v: max(v - 2, 3), lambda v, t: "Reduce unexplained high-value transfers and unusually large single-day inflows."),
    "dormant": ("dormant", lambda v: max(v - 4, 3), lambda v, t: "Keep sales regular: avoid gaps of more than a few days without verified sales."),
    "cc_avg_net": ("net_cash", lambda v: min(max(v * 1.2, v + 1000), 12000), lambda v, t: f"Raise net available cash flow after obligations from ₹{v:,.0f} to about ₹{t:,.0f}."),
    "cc_debt_ratio": ("debt", lambda v: max(v - 15, 0), lambda v, t: f"Reduce existing repayment burden relative to surplus (currently {v:.0f}%)."),
}


def build_recommendations(details: list[Detail], current_score: int, cfg: ScoringConfig = CONFIG,
                          max_recs: int = 4) -> tuple[list[dict], int]:
    themes: dict[str, dict] = {}
    for d in details:
        spec = RECO.get(d.key)
        if not spec or d.value is None:
            continue
        theme, target_fn, text_fn = spec
        t = target_fn(d.value)
        gain = (scale(t, *cfg.anchors[d.key]) - d.sub) * d.weight * d.component_weight
        if gain < 0.3:
            continue
        cur = themes.setdefault(theme, {"gain": 0.0, "best": None})
        cur["gain"] += gain
        if cur["best"] is None or gain > cur["best"][0]:
            cur["best"] = (gain, d, t, text_fn)
    ranked = sorted(themes.values(), key=lambda x: -x["gain"])
    recs = []
    for th in ranked:
        if th["gain"] < 0.5 or len(recs) >= max_recs:
            continue
        _, d, t, text_fn = th["best"]
        recs.append({
            "recommendation_text": indianize(text_fn(d.value, t)),
            "reasoning": f"{LABELS[d.key]} is {d.value:,.2f} now and is worth {d.weight * d.component_weight * 100:.1f}% of VendorScore; reaching {t:,.2f} is estimated to add about {th['gain']:.1f} points.",
            "why_it_matters": indianize(f"{LABELS[d.key]}: {fmt_value(d.key, d.value)} now; full marks at about {fmt_value(d.key, cfg.anchors[d.key][1])}. It carries {d.weight * d.component_weight * 100:.1f}% of the VendorScore."),
            "target_metric": d.key, "current_value": round(float(d.value), 2), "target_value": round(float(t), 2),
            "estimated_gain": round(th["gain"], 1)})
    potential = min(100, current_score + int(round(sum(r["estimated_gain"] for r in recs))))
    return recs, potential
