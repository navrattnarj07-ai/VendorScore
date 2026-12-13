"""Demo-scenario helpers (pure). Chooses which two vendors best show 'similar volume, different credit readiness'."""
from __future__ import annotations

from itertools import combinations


def pick_featured_pair(rows: list[dict], max_inflow_diff: float = 0.20, min_gap: int = 20) -> dict | None:
    """rows need id, total_inflow_latest_month, vendor_score. Picks the pair with similar gross inflow and the
    largest VendorScore gap; returns None if no pair qualifies (the UI then falls back to a plain list)."""
    best = None
    for a, b in combinations([r for r in rows if r.get("vendor_score") is not None and r.get("total_inflow_latest_month")], 2):
        hi = max(a["total_inflow_latest_month"], b["total_inflow_latest_month"])
        diff = abs(a["total_inflow_latest_month"] - b["total_inflow_latest_month"]) / hi
        gap = abs(a["vendor_score"] - b["vendor_score"])
        if diff <= max_inflow_diff and gap >= min_gap and (best is None or (gap, -diff) > (best[0], -best[1])):
            best = (gap, diff, a, b)
    if not best:
        return None
    gap, diff, a, b = best
    hi, lo = (a, b) if a["vendor_score"] >= b["vendor_score"] else (b, a)
    return {"higher_score_vendor_id": hi["id"], "lower_score_vendor_id": lo["id"],
            "inflow_difference_pct": round(diff * 100, 1), "score_gap": gap}
