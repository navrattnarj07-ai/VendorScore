"""Data Confidence: how confidently the data can be interpreted. Separate from VendorScore."""
from __future__ import annotations

from dataclasses import dataclass, field

from backend.config import CONFIG, ScoringConfig
from backend.services.types import ClassifiedTxn
from backend.utils.calculations import scale


@dataclass
class ConfidenceResult:
    score: int
    values: dict
    subs: dict
    limitations: list[str] = field(default_factory=list)


def compute_confidence(window_txns: list[ClassifiedTxn], history_months: int, obligations_available: bool,
                       cfg: ScoringConfig = CONFIG) -> ConfidenceResult:
    n = len(window_txns)
    classified = [c for c in window_txns if c.classification]
    avg_conf = sum(c.confidence for c in classified) / len(classified) if classified else 0.0
    ambiguous = sum(1 for c in classified if c.classification == "OTHER" or c.confidence < 60)
    non_cash = [c for c in window_txns if c.txn.channel != "CASH"]
    cp_cov = sum(1 for c in non_cash if c.txn.counterparty_id is not None) / len(non_cash) * 100 if non_cash else 0.0
    values = {
        "history_months": history_months, "txn_volume": n,
        "classified_share": len(classified) / n * 100 if n else 0.0, "avg_confidence": avg_conf,
        "ambiguous_share": ambiguous / n * 100 if n else 100.0, "counterparty_coverage": cp_cov,
        "repayment_info": 100.0 if obligations_available else 0.0}
    subs = {k: scale(v, *cfg.conf_anchors[k]) for k, v in values.items()}
    score = int(sum(subs[k] * w for k, w in cfg.conf_weights.items()) + 0.5)
    lim = []
    if not obligations_available:
        lim.append("No verified repayment-obligation data: existing debt is not assumed to be zero, so Credit Capacity is partly neutral.")
    if history_months < 3:
        lim.append(f"Only {history_months} month(s) of history available.")
    if values["ambiguous_share"] > 15:
        lim.append(f"{values['ambiguous_share']:.0f}% of transactions could not be confidently classified.")
    return ConfidenceResult(min(100, max(0, score)), values, subs, lim)
