from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def scale(x: float, lo: float, hi: float) -> float:
    """Linear map: x==lo -> 0, x==hi -> 100, clamped. lo > hi means lower is better."""
    if lo == hi:
        return 100.0 if x >= hi else 0.0
    return clamp((x - lo) / (hi - lo) * 100.0)


def mean(xs) -> float:
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def pstdev(xs) -> float:
    xs = list(xs)
    if len(xs) < 2:
        return 0.0
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / len(xs))


def cv(xs, cap: float = 9.99) -> float:
    """Coefficient of variation; non-positive mean -> cap (maximally unstable)."""
    xs = list(xs)
    m = mean(xs)
    return min(cap, pstdev(xs) / m) if m > 0 else cap


def median(xs) -> float:
    xs = sorted(xs)
    n = len(xs)
    if not n:
        return 0.0
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def slope_pct(xs) -> float:
    """OLS slope per step as % of the mean."""
    xs = list(xs)
    n = len(xs)
    m = mean(xs)
    if n < 2 or m <= 0:
        return 0.0
    xb = (n - 1) / 2
    num = sum((i - xb) * (v - m) for i, v in enumerate(xs))
    den = sum((i - xb) ** 2 for i in range(n))
    return num / den / m * 100.0


def pct(a: float, b: float) -> float:
    return a / b * 100.0 if b else 0.0


def to_local_naive(dt: datetime) -> datetime:
    """Normalise a DB datetime to naive IST wall time (SQLite returns naive IST; Postgres returns aware)."""
    if dt.tzinfo is None:
        return dt
    return dt.astimezone(IST).replace(tzinfo=None)


def month_start(d: date) -> date:
    return d.replace(day=1)


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, 1)


def month_end(d: date) -> date:
    return add_months(month_start(d), 1) - timedelta(days=1)


def indian_group(n: int) -> str:
    sign, s = ("-" if n < 0 else ""), str(abs(int(n)))
    if len(s) <= 3:
        return sign + s
    head, tail, parts = s[:-3], s[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return sign + ",".join(parts + [tail])


def inr(x: float) -> str:
    return "₹" + indian_group(round(x))


_RUPEE = re.compile(r"₹(-?)([\d,]+)")


def indianize(text: str) -> str:
    """Re-group any ₹ amounts in generated text using the Indian system (₹1,18,800)."""
    return _RUPEE.sub(lambda m: "₹" + (indian_group(-int(m.group(2).replace(",", ""))) if m.group(1) else indian_group(int(m.group(2).replace(",", "")))), text)
