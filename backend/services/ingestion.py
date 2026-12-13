"""Simulated AA-style ingestion layer. A future real AA connector would feed the same
`ingest_transactions` call; only the source of `rows` changes."""
from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Counterparty, Transaction
from backend.utils.calculations import to_local_naive


def counterparty_hash(ref: str) -> str:
    return hashlib.sha256(ref.strip().lower().encode()).hexdigest()


def ingest_transactions(db: Session, vendor_id: int, account_id: int, rows, data_source: str = "SIMULATED_AA") -> int:
    """rows: objects with when, amount, type, channel, counterparty_ref, counterparty_type, declared_partner, narration."""
    known = {c.counterparty_hash: c for c in db.scalars(select(Counterparty).where(Counterparty.vendor_id == vendor_id))}
    stats: dict[str, dict] = {}
    for r in rows:
        cp = None
        if r.counterparty_ref:
            h = counterparty_hash(r.counterparty_ref)
            cp = known.get(h)
            if cp is None:
                cp = Counterparty(vendor_id=vendor_id, counterparty_hash=h, counterparty_type=r.counterparty_type or "UNKNOWN",
                                  is_declared_business_partner=bool(r.declared_partner), first_seen=r.when,
                                  last_seen=r.when, transaction_count=0)
                db.add(cp)
                db.flush()  # need cp.id
                known[h] = cp
            elif r.declared_partner:
                cp.is_declared_business_partner = True
            st = stats.setdefault(h, {"first": r.when, "last": r.when, "n": 0})
            st["first"] = min(st["first"], r.when, key=to_local_naive)
            st["last"] = max(st["last"], r.when, key=to_local_naive)
            st["n"] += 1
        db.add(Transaction(financial_account_id=account_id, vendor_id=vendor_id,
                           counterparty_id=cp.id if cp else None, transaction_date=r.when, amount=r.amount,
                           transaction_type=r.type, channel=r.channel, data_source=data_source,
                           raw_narration=r.narration))
    for h, st in stats.items():
        cp = known[h]
        cp.transaction_count = (cp.transaction_count or 0) + st["n"]
        if cp.first_seen is None or to_local_naive(st["first"]) < to_local_naive(cp.first_seen):
            cp.first_seen = st["first"]
        if cp.last_seen is None or to_local_naive(st["last"]) > to_local_naive(cp.last_seen):
            cp.last_seen = st["last"]
    db.commit()
    return len(rows)
