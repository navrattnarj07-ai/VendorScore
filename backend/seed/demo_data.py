"""Deterministic SIMULATED consented financial data for 7 vendor archetypes.
Nothing here contains scores: scores come only from the scoring engine."""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from backend.utils.calculations import IST

DATA_START, DATA_END = date(2026, 4, 1), date(2026, 9, 30)
MONTHS = [(2026, m) for m in range(4, 10)]
SCORE_DATES = [date(2026, 7, 31), date(2026, 8, 31), date(2026, 9, 30)]
DATA_SOURCE = "SIMULATED_AA"


@dataclass
class RawTxn:
    when: datetime
    amount: float
    type: str
    channel: str
    counterparty_ref: str | None
    counterparty_type: str | None
    declared_partner: bool
    narration: str


@dataclass
class DemoVendor:
    key: str
    archetype: str
    business_name: str
    business_type: str
    nic_code: str
    city: str
    years: float
    txns: list[RawTxn] = field(default_factory=list)
    obligations: list[tuple] = field(default_factory=list)  # (type, monthly_payment, outstanding, status)


@dataclass
class Plan:
    active: int
    spd: float            # verified sales per active day
    ticket: float
    pool: int             # distinct regular payers
    top_share: float = 0.0
    expense_ratio: float = 0.72
    personal_in: tuple = ()
    circular: tuple = ()  # amounts of round-trip pairs
    cash_share: float = 0.0


def _gen_month(rng: random.Random, v: DemoVendor, y: int, m: int, p: Plan) -> None:
    k = v.key
    days = (date(y + (m == 12), m % 12 + 1, 1) - date(y, m, 1)).days
    when = lambda d, lo=8, hi=21: datetime(y, m, d, rng.randint(lo, hi), rng.randint(0, 59), tzinfo=IST)
    add = lambda *a, **kw: v.txns.append(RawTxn(*a, **kw))
    total_sales = 0.0
    for d in sorted(rng.sample(range(1, days + 1), min(p.active, days))):
        for _ in range(max(2, round(rng.gauss(p.spd, p.spd * 0.2)))):
            amt = round(max(20, p.ticket * rng.uniform(0.5, 1.5)) / 5) * 5
            total_sales += amt
            if rng.random() < p.cash_share:
                add(when(d), amt, "CREDIT", "CASH", None, None, False, "CASH SALE SETTLEMENT")
                continue
            idx = 0 if rng.random() < p.top_share else rng.randrange(1, max(2, p.pool))
            ref = f"pay_{k}_{idx:04d}"
            narr = f"UPI/{rng.randint(10**11, 10**12 - 1)}/{ref}/" + rng.choice(["Payment from phone", "QR PAYMENT", "Paid via UPI"])
            add(when(d), amt, "CREDIT", "UPI", ref, "INDIVIDUAL", False, narr)
    for amt in p.personal_in:
        add(when(rng.randint(1, days)), float(amt), "CREDIT", "UPI", f"family_{k}", "INDIVIDUAL", False, "UPI/FAMILY transfer")
    for i, amt in enumerate(p.circular):  # round trips: credit in, ~95% back out within 24h
        ref = f"partner_{k}_{i % 2}"
        d = rng.randint(1, days - 2)
        t_in = when(d, 9, 13)
        add(t_in, float(amt), "CREDIT", "UPI", ref, "UNKNOWN", False, "UPI/Business collection")
        add(t_in + timedelta(hours=rng.randint(6, 24)), round(amt * rng.uniform(0.9, 0.98)), "DEBIT", "UPI", ref, "UNKNOWN", False, "UPI/Business payout")
    spend = p.expense_ratio * total_sales
    sup = [f"supplier_{k}_{i}" for i in range(3)]
    n_sup = rng.randint(4, 5)
    for i in range(n_sup):
        add(when(rng.randint(1, days), 5, 9), round(spend * 0.85 / n_sup), "DEBIT", "UPI", rng.choice(sup), "BUSINESS", True,
            rng.choice(["WHOLESALE MANDI stock", "Stock purchase DISTRIBUTOR", "Raw material SUPPLIER"]))
    for narr in ("GAS cylinder refill", "STALL licence fee", "TRANSPORT charges"):
        add(when(rng.randint(1, days)), round(spend * 0.15 / 3), "DEBIT", "UPI", f"utility_{k}_{narr[:3]}", "BUSINESS", False, f"UPI/{narr}")
    for _ in range(3):
        add(when(rng.randint(1, days)), float(rng.choice([1500, 2200, 3000])), "DEBIT", "UPI", f"grocer_{k}", "BUSINESS", False, "UPI/GROCER monthly")


def _vendor(key, archetype, name, btype, nic, city, years, plans, obligations=()):
    v = DemoVendor(key, archetype, name, btype, nic, city, years, obligations=list(obligations))
    rng = random.Random(f"vendorscore-{key}")
    for (y, m), p in zip(MONTHS, plans):
        _gen_month(rng, v, y, m, p)
    v.txns.sort(key=lambda t: t.when)
    return v


def generate_demo_vendors() -> list[DemoVendor]:
    rng = random.Random("plans")
    j = lambda x, pct=0.03: x * (1 + rng.uniform(-pct, pct))
    healthy = [Plan(rng.choice([25, 26, 27]), 12, j(250), 140, 0.0, 0.73, (3000, 2000)) for _ in MONTHS]
    volume = [Plan(27, 22, j(200), 90, 0.04, 0.94, (4000,)) for _ in MONTHS]
    steady = [Plan(26, 6, j(190), 45, 0.04, 0.70, (), (), 0.15) for _ in MONTHS]
    circular = [Plan(14, 5, j(180), 7, 0.55, 0.75, (4000, 3500), (9000, 9500, 8800, 9200, 9400, 8900)) for _ in MONTHS]
    sm = [0.5, 1.3, 1.5, 1.4, 1.2, 0.5]
    seasonal = [Plan(int(14 + 8 * x), 8 * x, 230, 70, 0.04, 0.72, (2000,)) for x in sm]
    gm = [0.6, 0.7, 0.85, 1.0, 1.2, 1.4]
    growing = [Plan(int(14 + 8 * x), 10 * x, 210, int(30 + 40 * x), 0.08 - 0.01 * i, 0.80 - 0.02 * i, (2000,)) for i, x in enumerate(gm)]
    dm = [1.3, 1.2, 1.05, 0.9, 0.7, 0.55]
    declining = [Plan(int(10 + 12 * x), 10 * x, 220, int(20 + 40 * x), 0.05 + 0.06 * i, 0.72 + 0.04 * i, (2000,)) for i, x in enumerate(dm)]
    return [
        _vendor("healthy", "Healthy", "Lakshmi Fruit & Juice Cart", "Fruit & juice stall", "47212", "Pune", 6.0, healthy,
                [("MICROLOAN_EMI", 2500, 30000, "ACTIVE")]),
        _vendor("volume", "High Revenue / Low Margin", "Sandeep Wholesale Veg Stall", "Vegetable vendor", "47211", "Mumbai", 9.0, volume,
                [("MICROLOAN_EMI", 6000, 90000, "ACTIVE")]),
        _vendor("steady", "Low Revenue / Highly Consistent", "Meena Tea & Snacks Stall", "Tea stall", "56102", "Nashik", 4.0, steady),
        _vendor("circular", "Circular Transaction Pattern", "Rajesh General Store Cart", "General goods cart", "47190", "Thane", 3.0, circular),
        _vendor("seasonal", "Seasonal", "Anita Ice Cream & Festival Sweets", "Seasonal food vendor", "56104", "Nagpur", 5.0, seasonal,
                [("MICROLOAN_EMI", 0, 0, "CLOSED")]),
        _vendor("growing", "Growing", "Irfan Street Food Cart", "Street food", "56102", "Hyderabad", 2.0, growing,
                [("MICROLOAN_EMI", 1500, 18000, "ACTIVE")]),
        _vendor("declining", "Declining", "Kavita Flower & Garland Stall", "Flower vendor", "47761", "Pune", 7.0, declining,
                [("MICROLOAN_EMI", 0, 0, "CLOSED")]),
    ]
