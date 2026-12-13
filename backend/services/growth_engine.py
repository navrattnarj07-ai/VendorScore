"""Growth trajectory from monthly verified inflow. A single weak month never means DECLINING."""
from __future__ import annotations

from dataclasses import dataclass

from backend.utils.calculations import mean, slope_pct


@dataclass
class GrowthResult:
    trajectory: str  # GROWING | STABLE | DECLINING | SEASONAL
    slope_pct_per_month: float
    change_pct: float
    note: str


def is_seasonal(v: list[float]) -> bool:
    if len(v) < 4:
        return False
    m = mean(v)
    if m <= 0:
        return False
    low = sum(1 for x in v if x < 0.85 * m)
    high = sum(1 for x in v if x > 1.15 * m)
    same_side = (v[0] < m and v[-1] < m) or (v[0] > m and v[-1] > m)
    return low >= 2 and high >= 2 and same_side


def assess_growth(inflows: list[float]) -> GrowthResult:
    n = len(inflows)
    if n < 4:
        return GrowthResult("STABLE", 0.0, 0.0, f"Only {n} month(s) of history: trajectory not assessed (shown as stable).")
    slope = slope_pct(inflows)
    half = n // 2
    first, second = mean(inflows[:half]), mean(inflows[-half:])
    change = (second / first - 1) * 100 if first > 0 else 0.0
    if is_seasonal(inflows):
        return GrowthResult("SEASONAL", slope, change, "Verified inflow follows a seasonal peak-and-trough pattern, not a one-way trend.")
    if slope >= 3 and change >= 10:
        return GrowthResult("GROWING", slope, change, f"Verified inflow rose about {change:.0f}% between the first and second half of the history.")
    if slope <= -3 and change <= -10:
        return GrowthResult("DECLINING", slope, change, f"Verified inflow fell about {abs(change):.0f}% between the first and second half of the history.")
    return GrowthResult("STABLE", slope, change, "No sustained upward or downward trend in verified inflow.")
