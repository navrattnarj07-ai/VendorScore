"""Lender Application Package: a frozen snapshot.
`underwriting_observations` holds NARRATIVE ONLY. Structured values come from the package's own snapshot columns and,
for fields the locked schema has no snapshot column for, from rows written once per score and linked to it
(vendor_scores via vendor_score_id; integrity_signals at evaluation_date = score_date). See presenters.package_payload."""
from __future__ import annotations

import re
from datetime import date

from backend.config import CONFIG, DATA_LABEL, DISCLAIMER, ScoringConfig
from backend.services.analysis import Analysis
from backend.utils.calculations import indianize, month_end

LEGACY_MARK = "[FROZEN_SNAPSHOT]"  # older packages stored key=value lines after this marker; ignored on read


def payer_diversity_label(avg_payers: float, cfg: ScoringConfig = CONFIG) -> str:
    return "High" if avg_payers >= cfg.payer_diversity_high else "Medium" if avg_payers >= cfg.payer_diversity_medium else "Low"


def revenue_confidence_label(verified_ratio: float, cfg: ScoringConfig = CONFIG) -> str:
    return "High" if verified_ratio >= cfg.revenue_conf_high else "Medium" if verified_ratio >= cfg.revenue_conf_medium else "Low"


def build_observations(a: Analysis) -> list[dict]:
    """Narrative observations from actual metrics. level: POSITIVE (strength) | WATCH | LIMITATION | INFO (context)."""
    s, L, i, g = a.summary, a.latest, a.integrity, a.growth
    n = s.months
    o = []
    add = lambda level, text: o.append({"level": level, "text": indianize(text)})
    add("POSITIVE" if s.verified_ratio >= 85 else "WATCH" if s.verified_ratio < 60 else "INFO",
        f"Verified business inflow averaged ₹{s.avg_verified_inflow:,.0f} per month over {n} months, {s.verified_ratio:.0f}% of total incoming money (₹{s.total_inflow / n:,.0f} per month).")
    add("POSITIVE" if s.margin_pct >= 20 else "WATCH" if s.margin_pct < 10 else "INFO",
        f"Operational surplus averaged ₹{s.avg_surplus:,.0f} per month, a {s.margin_pct:.0f}% margin; expenses are {s.expense_ratio:.0f}% of verified inflow.")
    days = month_end(L.month).day
    add("WATCH" if s.avg_active_days < 15 else "POSITIVE" if s.avg_active_days >= 22 else "INFO",
        f"Credible business activity on {s.avg_active_days:.0f} days per month on average ({L.active_business_days}/{days} in the latest month).")
    add("WATCH" if (s.top1_share >= 40 or s.avg_unique_payers < 15) else "POSITIVE" if (s.avg_unique_payers >= 40 and s.top1_share < 15) else "INFO",
        f"About {s.avg_unique_payers:.0f} distinct verified business payers per month; the top counterparty supplies {s.top1_share:.0f}% and the top five {s.top5_share:.0f}% of verified inflow.")
    if i.potential_circular_risk_flag:
        add("WATCH", f"Potential circular activity: {i.rapid_round_trip_count} credits ({i.circular_share:.0f}% of total inflow) were returned to the sender within {CONFIG.round_trip_hours} hours. This is weaker evidence of genuine revenue, not a finding of misconduct.")
    else:
        add("POSITIVE", "No rapid round-trip transfers detected.")
    add("WATCH" if (s.min_monthly_surplus < 0 or s.surplus_cv > 0.6) else "INFO",
        f"Monthly surplus variation is {s.surplus_cv:.0%}; the lowest monthly surplus was ₹{s.min_monthly_surplus:,.0f}.")
    add("POSITIVE" if g.trajectory == "GROWING" else "WATCH" if g.trajectory == "DECLINING" else "INFO",
        f"Growth trajectory: {g.trajectory.title()}. {g.note}")
    if a.obligations_known:
        add("INFO", f"Known obligations take {s.debt_ratio:.0f}% of operating surplus; net available cash flow averaged ₹{s.avg_net:,.0f} per month.")
    else:
        add("LIMITATION", "No verified repayment-obligation data. Existing debt is not assumed to be zero; the lender should verify obligations independently.")
    add("INFO", f"Data Confidence is {a.confidence.score}%, a measure of how reliably the data can be read; it is separate from VendorScore.")
    for lim in a.confidence.limitations:
        if "repayment" not in lim:  # already stated above
            add("LIMITATION", lim)
    add("LIMITATION", f"Based on {DATA_LABEL.lower()}, not live Account Aggregator data. This package is an underwriting support artifact, not a loan approval or rejection.")
    return o


def group_observations(obs: list[dict]) -> dict:
    g = {"strengths": [], "watch_items": [], "data_limitations": [], "context": []}
    key = {"POSITIVE": "strengths", "WATCH": "watch_items", "LIMITATION": "data_limitations"}
    for o in obs:
        g[key.get(o["level"], "context")].append(o["text"])
    return g


def encode(observations: list[dict]) -> str:
    return "\n".join(f"- [{o['level']}] {o['text']}" for o in observations)


def decode(text: str) -> list[dict]:
    """Parse narrative observations. Legacy packages carried key=value lines after a marker; those are dropped."""
    body = (text or "").partition(LEGACY_MARK)[0]
    return [{"level": m.group(1), "text": m.group(2)} for m in re.finditer(r"^- \[(\w+)\] (.*)$", body, re.M)]


def generate_package(db, vendor_id: int, score_row, today: date | None = None):
    """Create a new frozen DRAFT package from an existing score row (the score row itself is never modified)."""
    from backend.models import LoanApplicationPackage
    from backend.services.pipeline import analyze_vendor

    a = analyze_vendor(db, vendor_id, score_row.score_date)
    L = a.latest
    pkg = LoanApplicationPackage(
        vendor_id=vendor_id, vendor_score_id=score_row.id, generated_date=today or date.today(), package_status="DRAFT",
        vendor_score_snapshot=score_row.vendor_score, score_band_snapshot=score_row.score_band,
        data_confidence_snapshot=score_row.data_confidence, verified_inflow_snapshot=L.verified_business_inflow,
        operational_surplus_snapshot=L.operational_surplus, net_available_cash_flow_snapshot=L.net_available_cash_flow,
        growth_trajectory=a.growth.trajectory, underwriting_observations=encode(build_observations(a)))
    db.add(pkg)
    db.commit()
    return pkg
