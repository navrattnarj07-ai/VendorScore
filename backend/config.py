"""Central configuration. Scoring weights/thresholds are PROTOTYPE ASSUMPTIONS,
not empirically validated credit weights."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

try:  # optional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./vendorscore_dev.db")
AUTO_CREATE_TABLES = os.getenv("AUTO_CREATE_TABLES", "true").lower() == "true"  # SQLite dev only
DATA_LABEL = "Simulated consented financial data"
DISCLAIMER = (
    "VendorScore is an underwriting signal, not a loan approval or rejection. "
    "Weights and thresholds are prototype assumptions and are not validated against repayment outcomes. "
    "Data is simulated; no live Account Aggregator connection exists."
)


@dataclass(frozen=True)
class ScoringConfig:
    version: str = "proto-v1"
    classifier_version: str = "heuristic-v1"

    component_weights: dict = field(default_factory=lambda: {
        "business_activity": 0.25,
        "cash_flow_health": 0.30,
        "transaction_integrity": 0.20,
        "credit_capacity": 0.25,
    })
    band_a_min: int = 80
    band_b_min: int = 60
    band_labels: dict = field(default_factory=lambda: {
        "A": "Credit Ready", "B": "Progressing", "C": "Needs Improvement"})

    window_months: int = 3                 # trailing months scored
    verified_confidence_threshold: float = 70.0
    min_sales_per_active_day: int = 2      # credible business day = >= N verified sales
    high_value_credit: float = 5000.0      # one-off credits above this are not assumed to be sales
    round_trip_hours: int = 72
    round_trip_ratio: float = 0.8          # returned amount within [0.8, 1.2] x received
    dormant_gap_days: int = 7
    neutral_unknown: float = 50.0          # sub-score when an input is unavailable
    # display labels only (not used in scoring)
    payer_diversity_high: float = 40.0
    payer_diversity_medium: float = 15.0
    revenue_conf_high: float = 85.0
    revenue_conf_medium: float = 60.0

    # sub-metric weights inside each component (each sums to 1.0)
    sub_weights: dict = field(default_factory=lambda: {
        "business_activity": {"avg_active_days": .40, "avg_txn_count": .20, "inflow_cv": .20, "verified_ratio": .20},
        "cash_flow_health": {"margin_pct": .40, "surplus_cv": .25, "positive_months": .15, "avg_inflow": .20},
        "transaction_integrity": {"unique_payers": .30, "top1_share": .15, "top5_share": .10, "round_trips": .20,
                                  "circular_share": .10, "spike_ratio": .10, "dormant": .05},
        "credit_capacity": {"cc_avg_net": .35, "cc_surplus_cv": .20, "cc_active_days": .15,
                            "cc_net_positive_months": .15, "cc_debt_ratio": .15},
    })
    # (value giving 0 points, value giving 100 points); linear in between; lo > hi means lower is better
    anchors: dict = field(default_factory=lambda: {
        "avg_active_days": (8, 26), "avg_txn_count": (20, 120), "inflow_cv": (0.6, 0.05), "verified_ratio": (40, 90),
        "margin_pct": (0, 30), "surplus_cv": (1.0, 0.1), "positive_months": (0, 100), "avg_inflow": (8000, 60000),
        "unique_payers": (5, 50), "top1_share": (60, 8), "top5_share": (90, 30), "round_trips": (6, 0),
        "circular_share": (15, 0), "spike_ratio": (10, 3), "dormant": (21, 3),
        "cc_avg_net": (0, 12000), "cc_surplus_cv": (1.0, 0.1), "cc_active_days": (8, 26),
        "cc_net_positive_months": (0, 100), "cc_debt_ratio": (60, 0),
    })

    # Data Confidence
    conf_weights: dict = field(default_factory=lambda: {
        "history_months": .20, "txn_volume": .10, "classified_share": .15, "avg_confidence": .25,
        "ambiguous_share": .10, "counterparty_coverage": .10, "repayment_info": .10})
    conf_anchors: dict = field(default_factory=lambda: {
        "history_months": (1, 6), "txn_volume": (30, 300), "classified_share": (70, 100),
        "avg_confidence": (50, 92), "ambiguous_share": (30, 0), "counterparty_coverage": (50, 95),
        "repayment_info": (0, 100)})


CONFIG = ScoringConfig()

# Demo-only label for seeded scenarios, derived from users.username ("demo_<key>"); the locked schema has no archetype column.
DEMO_ARCHETYPES = {
    "demo_healthy": "Healthy", "demo_volume": "High Revenue / Low Margin", "demo_steady": "Low Revenue / Highly Consistent",
    "demo_circular": "Circular Transaction Pattern", "demo_seasonal": "Seasonal", "demo_growing": "Growing", "demo_declining": "Declining",
}
