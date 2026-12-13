"""Four component scores + overall VendorScore. Pure functions; weights/anchors come from config."""
from __future__ import annotations

from dataclasses import dataclass

from backend.config import CONFIG, ScoringConfig
from backend.utils.calculations import scale

COMPONENTS = ("business_activity", "cash_flow_health", "transaction_integrity", "credit_capacity")


@dataclass(frozen=True)
class Detail:
    component: str
    key: str
    value: float | None  # None = input unavailable (neutral sub-score)
    sub: float           # 0-100
    weight: float        # weight inside component
    component_weight: float

    @property
    def points(self) -> float:
        """Contribution to the overall score in points (0-100 scale)."""
        return self.sub * self.weight * self.component_weight


def build_details(component: str, values: dict, cfg: ScoringConfig = CONFIG) -> list[Detail]:
    cw = cfg.component_weights[component]
    out = []
    for key, w in cfg.sub_weights[component].items():
        v = values.get(key)
        sub = cfg.neutral_unknown if v is None else scale(v, *cfg.anchors[key])
        out.append(Detail(component, key, v, round(sub, 1), w, cw))
    return out


def component_score(details: list[Detail]) -> int:
    return int(min(100, max(0, sum(d.sub * d.weight for d in details) + 0.5)))


def metric_values(component: str, s) -> dict:
    if component == "business_activity":
        return {"avg_active_days": s.avg_active_days, "avg_txn_count": s.avg_txn_count,
                "inflow_cv": s.inflow_cv, "verified_ratio": s.verified_ratio}
    if component == "cash_flow_health":
        return {"margin_pct": s.margin_pct, "surplus_cv": s.surplus_cv,
                "positive_months": s.positive_surplus_months_pct, "avg_inflow": s.avg_verified_inflow}
    if component == "credit_capacity":
        return {"cc_avg_net": s.avg_net, "cc_surplus_cv": s.surplus_cv, "cc_active_days": s.avg_active_days,
                "cc_net_positive_months": s.positive_net_months_pct, "cc_debt_ratio": s.debt_ratio}
    raise ValueError(component)


def overall_score(components: dict[str, int], cfg: ScoringConfig = CONFIG) -> int:
    total = sum(components[k] * cfg.component_weights[k] for k in COMPONENTS)
    return int(min(100, max(0, total + 0.5)))


def score_band(score: int, cfg: ScoringConfig = CONFIG) -> str:
    return "A" if score >= cfg.band_a_min else "B" if score >= cfg.band_b_min else "C"


@dataclass
class ScoreResult:
    components: dict[str, int]
    details: list[Detail]
    overall: int
    band: str


def score_vendor(summary, integrity_details: list[Detail], cfg: ScoringConfig = CONFIG) -> ScoreResult:
    details: list[Detail] = []
    comps: dict[str, int] = {}
    for comp in COMPONENTS:
        d = integrity_details if comp == "transaction_integrity" else build_details(comp, metric_values(comp, summary), cfg)
        comps[comp] = component_score(d)
        details.extend(d)
    ov = overall_score(comps, cfg)
    return ScoreResult(comps, details, ov, score_band(ov, cfg))
