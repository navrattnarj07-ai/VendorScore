"""Transaction integrity engine. Uses careful language: signals of *weaker evidence*,
never accusations of fraud. Module name kept per spec; it produces integrity signals only."""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

from backend.config import CONFIG, ScoringConfig
from backend.services.cashflow_engine import WindowSummary, is_verified_sale
from backend.services.scoring_engine import Detail, build_details, component_score
from backend.services.types import ClassifiedTxn
from backend.utils.calculations import median, scale


def find_round_trips(txns, hours: int, ratio: float):
    """Pairs (credit_id, debit_id): money returned to the same counterparty within `hours`
    for 80-120% of the amount received. Refund narrations are excluded."""
    by_cp = defaultdict(list)
    for t in txns:
        if t.counterparty_id is not None and "REFUND" not in (t.narration or "").upper():
            by_cp[t.counterparty_id].append(t)
    pairs, window = [], hours * 3600
    for lst in by_cp.values():
        lst.sort(key=lambda t: t.when)
        credits = [t for t in lst if t.type == "CREDIT"]
        debits = [t for t in lst if t.type == "DEBIT"]
        used = set()
        for c in credits:
            for d in debits:
                if d.id in used:
                    continue
                gap = (d.when - c.when).total_seconds()
                if gap < 0:
                    continue
                if gap > window:
                    break
                if ratio * c.amount <= d.amount <= (2 - ratio) * c.amount:
                    pairs.append((c.id, d.id))
                    used.add(d.id)
                    break
    return pairs


@dataclass
class IntegrityResult:
    payer_diversity_ratio: float
    rapid_round_trip_count: int
    structuring_spike_score: float
    dormant_period_flag: bool
    potential_circular_risk_flag: bool
    integrity_score: int
    integrity_explanation: str
    circular_share: float
    spike_ratio: float
    longest_gap_days: int
    details: list[Detail] = field(default_factory=list)


def analyze_integrity(window_txns: list[ClassifiedTxn], summary: WindowSummary, start: date, end: date,
                      cfg: ScoringConfig = CONFIG) -> IntegrityResult:
    credits = [c for c in window_txns if c.txn.type == "CREDIT"]
    sales = [c for c in credits if is_verified_sale(c, cfg)]
    payers = {c.txn.counterparty_id for c in sales if c.txn.counterparty_id is not None}
    diversity = min(100.0, len(payers) / len(sales) * 100) if sales else 0.0

    circ = [c for c in credits if c.classification == "POSSIBLE_CIRCULAR_TRANSACTION"]
    total_in = sum(c.txn.amount for c in credits)
    circ_share = sum(c.txn.amount for c in circ) / total_in * 100 if total_in else 0.0

    daily = defaultdict(float)
    for c in sales:
        daily[c.txn.when.date()] += c.txn.amount
    vals = list(daily.values())
    med = median(vals)
    spike_ratio = max(vals) / med if len(vals) >= 5 and med > 0 else 0.0

    active_days = sorted(daily)
    prev, longest = start - timedelta(days=1), 0
    for d in active_days + [end + timedelta(days=1)]:
        longest = max(longest, (d - prev).days - 1)
        prev = d

    values = {"unique_payers": summary.avg_unique_payers, "top1_share": summary.top1_share,
              "top5_share": summary.top5_share, "round_trips": len(circ), "circular_share": circ_share,
              "spike_ratio": spike_ratio, "dormant": longest}
    details = build_details("transaction_integrity", values, cfg)
    score = component_score(details)

    notes = []
    if len(circ) >= 3 or circ_share >= 10:
        notes.append(f"Potential circular activity: {len(circ)} credits ({circ_share:.0f}% of inflow) were returned to the sender within {cfg.round_trip_hours}h.")
    if summary.top1_share >= 40:
        notes.append(f"Transaction concentration: {summary.top1_share:.0f}% of verified inflow from one counterparty.")
    if summary.avg_unique_payers < 15:
        notes.append(f"Thin payer base: about {summary.avg_unique_payers:.0f} distinct payers per month.")
    if spike_ratio >= 6:
        notes.append(f"Unusual transaction pattern: peak day was {spike_ratio:.1f}x a typical active day.")
    if longest >= cfg.dormant_gap_days:
        notes.append(f"Dormant period: {longest} consecutive days without verified sales.")
    if not notes:
        notes.append("No weaker-evidence signals found: diverse payers, low concentration, no round trips.")

    return IntegrityResult(
        payer_diversity_ratio=round(diversity, 2), rapid_round_trip_count=len(circ),
        structuring_spike_score=round(scale(spike_ratio, 3, 10), 2), dormant_period_flag=longest >= cfg.dormant_gap_days,
        potential_circular_risk_flag=(len(circ) >= 3 or circ_share >= 10), integrity_score=score,
        integrity_explanation=" ".join(notes), circular_share=round(circ_share, 2), spike_ratio=round(spike_ratio, 2),
        longest_gap_days=longest, details=details)
