"""Run the full pipeline without a database (tests / quick previews)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from backend.config import CONFIG, ScoringConfig
from backend.services.analysis import Analysis, analyze
from backend.services.cashflow_engine import compute_all_months
from backend.services.transaction_classifier import classify_transactions, to_classified
from backend.services.types import ClassifiedTxn, MonthMetrics, ObligationIn, TxnIn
from backend.utils.calculations import to_local_naive


@dataclass
class VendorState:
    ctxns: list[ClassifiedTxn]
    months: list[MonthMetrics]
    obligations: list[ObligationIn]


def build_state(demo_vendor, cfg: ScoringConfig = CONFIG) -> VendorState:
    cp_ids: dict[str, int] = {}
    txns = []
    for i, t in enumerate(demo_vendor.txns, start=1):
        cid = None
        if t.counterparty_ref:
            cid = cp_ids.setdefault(t.counterparty_ref, len(cp_ids) + 1)
        txns.append(TxnIn(i, to_local_naive(t.when), t.amount, t.type, t.channel, t.narration, cid,
                          t.counterparty_type, t.declared_partner))
    obligations = [ObligationIn(o[1], o[3]) for o in demo_vendor.obligations]
    ctxns = to_classified(txns, classify_transactions(txns, cfg))
    return VendorState(ctxns, compute_all_months(ctxns, obligations, cfg), obligations)


def score_at(state: VendorState, as_of: date, cfg: ScoringConfig = CONFIG) -> Analysis:
    return analyze(as_of, state.months, state.ctxns, state.obligations, cfg)
