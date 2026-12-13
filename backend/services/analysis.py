"""Pure analysis core: metrics -> integrity -> component scores -> VendorScore -> confidence ->
explanations -> recommendations. No database or web imports, so it is independently testable."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from backend.config import CONFIG, DATA_LABEL, ScoringConfig
from backend.services.cashflow_engine import WindowSummary, obligations_known, summarize_window
from backend.services.confidence_engine import ConfidenceResult, compute_confidence
from backend.services.explanation_engine import build_explanations, main_reason
from backend.services.fraud_detector import IntegrityResult, analyze_integrity
from backend.services.growth_engine import GrowthResult, assess_growth
from backend.services.recommendation_engine import build_recommendations
from backend.services.scoring_engine import ScoreResult, score_vendor
from backend.services.types import ClassifiedTxn, MonthMetrics, ObligationIn
from backend.utils.calculations import month_start


@dataclass
class Analysis:
    as_of: date
    window_start: date
    months_window: list[MonthMetrics]
    months_all: list[MonthMetrics]
    latest: MonthMetrics
    summary: WindowSummary
    integrity: IntegrityResult
    result: ScoreResult
    confidence: ConfidenceResult
    growth: GrowthResult
    explanations: list[dict]
    recommendations: list[dict]
    potential_score: int
    main_reason: str
    obligations_known: bool
    limitations: list[str] = field(default_factory=list)
    data_label: str = DATA_LABEL


def analyze(as_of: date, months_all: list[MonthMetrics], ctxns_all: list[ClassifiedTxn],
            obligations: list[ObligationIn], cfg: ScoringConfig = CONFIG) -> Analysis:
    months_all = sorted((m for m in months_all if m.month <= month_start(as_of)), key=lambda m: m.month)
    if not months_all:
        raise ValueError("No monthly metrics on or before the requested date")
    window = months_all[-cfg.window_months:]
    start = window[0].month
    known = obligations_known(obligations)
    summary = summarize_window(window, known)
    wt = [c for c in ctxns_all if start <= c.txn.when.date() <= as_of]
    integrity = analyze_integrity(wt, summary, start, as_of, cfg)
    result = score_vendor(summary, integrity.details, cfg)
    conf = compute_confidence(wt, len(months_all), known, cfg)
    growth = assess_growth([m.verified_business_inflow for m in months_all])
    expl = build_explanations(result.details)
    recs, potential = build_recommendations(result.details, result.overall, cfg)
    return Analysis(
        as_of=as_of, window_start=start, months_window=window, months_all=months_all, latest=window[-1],
        summary=summary, integrity=integrity, result=result, confidence=conf, growth=growth,
        explanations=expl, recommendations=recs, potential_score=potential,
        main_reason=main_reason(result.overall, expl, recs), obligations_known=known,
        limitations=conf.limitations + [f"{DATA_LABEL}; no live Account Aggregator connection."])
