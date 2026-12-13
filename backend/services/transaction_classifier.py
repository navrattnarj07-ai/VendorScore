"""Transparent heuristic classifier. NOT machine learning. Each result carries a rule id
(stored in classification_method as HEURISTIC:<rule>) so it can be explained."""
from __future__ import annotations

import re
from collections import Counter

from backend.config import CONFIG, ScoringConfig
from backend.services.fraud_detector import find_round_trips
from backend.services.types import Classification, ClassifiedTxn, TxnIn

RULES = {
    "R01": "Credit with personal-transfer wording (family/self/gift...)",
    "R02": "High-value one-off credit from a rarely seen counterparty: not assumed to be a sale",
    "R03": "Credit with sale wording (QR/sale/order...)",
    "R04": "UPI credit from an identified individual/payer below the high-value threshold",
    "R05": "Cash deposit without sale wording: unclear source",
    "R06": "Other credit without business evidence",
    "R07": "High-value credit from a repeat counterparty: possible wholesale customer, low confidence",
    "R10": "Debit with supplier wording",
    "R11": "Debit with business-expense wording",
    "R12": "Debit with personal-spending wording",
    "R13": "Debit to a declared business partner",
    "R14": "Debit with no recognisable purpose",
    "R20": "Money returned to the same counterparty within the round-trip window: potential circular activity",
}
PERSONAL_CREDIT = ("SELF", "FAMILY", "FRIEND", "GIFT", "PERSONAL", "SALARY", "LOAN FROM", "BHAI", "PAPA", "MAMA")
SALE_WORDS = ("SALE", "QR", "ORDER", "CUST", "POS", "TIFFIN", "CHAI")
SUPPLIER_WORDS = ("WHOLESALE", "MANDI", "SUPPLIER", "STOCK", "RAW MATERIAL", "VEGETABLE", "DISTRIBUTOR", "FLOUR", "DAIRY", "TRADERS")
EXPENSE_WORDS = ("GAS", "FUEL", "PETROL", "LICENCE", "LICENSE", "PACKAGING", "ELECTRICITY", "TRANSPORT", "HELPER", "WAGES", "STALL", "MUNICIPAL")
PERSONAL_DEBIT = ("GROCER", "SELF", "FAMILY", "SCHOOL", "MEDICAL", "HOUSE RENT", "RECHARGE", "PERSONAL")


def _has(text: str, words) -> bool:
    """Whole-word match (letters/digits as boundaries) so 'POS' does not fire inside 'DEPOSIT'."""
    return any(re.search(rf"(?<![A-Z0-9]){re.escape(w)}(?![A-Z0-9])", text) for w in words)


def _classify_one(t: TxnIn, cp_counts: Counter, cfg: ScoringConfig) -> Classification:
    n = (t.narration or "").upper()

    def C(label: str, conf: float, rule: str) -> Classification:
        return Classification(t.id, label, float(conf), f"HEURISTIC:{rule}", cfg.classifier_version)

    repeat = cp_counts.get(t.counterparty_id, 0) if t.counterparty_id is not None else 0
    if t.type == "CREDIT":
        if _has(n, PERSONAL_CREDIT):
            return C("PERSONAL_TRANSFER", 88, "R01")
        if t.amount >= cfg.high_value_credit and not t.declared_partner:
            return C("PERSONAL_TRANSFER", 72, "R02") if repeat <= 2 else C("CUSTOMER_SALE", 62, "R07")
        if _has(n, SALE_WORDS):
            return C("CUSTOMER_SALE", 90 if t.channel == "CASH" else 95, "R03")
        if t.channel == "UPI" and t.counterparty_id is not None:
            return C("CUSTOMER_SALE", 86 if repeat >= 3 else 80, "R04")
        if t.channel == "CASH":
            return C("OTHER", 55, "R05")
        return C("OTHER", 50, "R06")
    if _has(n, PERSONAL_DEBIT):
        return C("PERSONAL_TRANSFER", 88, "R12")
    if _has(n, SUPPLIER_WORDS):
        return C("SUPPLIER_PAYMENT", 92, "R10")
    if _has(n, EXPENSE_WORDS):
        return C("BUSINESS_EXPENSE", 90, "R11")
    if t.declared_partner:
        return C("SUPPLIER_PAYMENT", 85, "R13")
    return C("OTHER", 50, "R14")


def classify_transactions(txns: list[TxnIn], cfg: ScoringConfig = CONFIG) -> list[Classification]:
    cp_counts = Counter(t.counterparty_id for t in txns if t.counterparty_id is not None)
    out = {t.id: _classify_one(t, cp_counts, cfg) for t in txns}
    for credit_id, debit_id in find_round_trips(txns, cfg.round_trip_hours, cfg.round_trip_ratio):
        for tid in (credit_id, debit_id):
            out[tid] = Classification(tid, "POSSIBLE_CIRCULAR_TRANSACTION", 80.0, "HEURISTIC:R20", cfg.classifier_version)
    return list(out.values())


def to_classified(txns: list[TxnIn], cls: list[Classification]) -> list[ClassifiedTxn]:
    by_id = {c.transaction_id: c for c in cls}
    return [ClassifiedTxn(t, by_id[t.id].classification, by_id[t.id].confidence, by_id[t.id].method) for t in txns]


def rule_description(method: str) -> str:
    return RULES.get(method.split(":")[-1], "Unknown rule")
