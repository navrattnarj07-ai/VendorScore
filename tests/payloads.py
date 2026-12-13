"""Build API-shaped payloads from the real engine, in memory (mirrors presenters.py without a DB).
Used only to exercise the frontend renderers; the DB-backed path is covered by tests/test_api_db.py."""
from datetime import date

from backend.config import CONFIG, DATA_LABEL, DEMO_ARCHETYPES, DISCLAIMER
from backend.seed.demo_data import SCORE_DATES, generate_demo_vendors
from backend.services import loan_package as lp
from backend.services import views
from backend.services.explanation_engine import explain_score_change
from backend.services.inmemory import build_state, score_at
from backend.services.metric_catalog import COMPONENT_LABELS
from backend.services.transaction_classifier import rule_description
from backend.services.demo import pick_featured_pair
from backend.utils.calculations import month_end

CLS = {"CUSTOMER_SALE": "Customer sale", "SUPPLIER_PAYMENT": "Supplier payment", "BUSINESS_EXPENSE": "Business expense",
       "PERSONAL_TRANSFER": "Personal transfer", "POSSIBLE_CIRCULAR_TRANSACTION": "Potential circular activity", "OTHER": "Other"}


def vendor_payloads():
    out, names = {}, list(DEMO_ARCHETYPES.values())
    for vid, dv in enumerate(generate_demo_vendors(), start=1):
        st = build_state(dv)
        analyses = [score_at(st, d) for d in SCORE_DATES]
        a = analyses[-1]
        comps = a.result.components
        vend = {"id": vid, "business_name": dv.business_name, "business_type": dv.business_type, "city": dv.city,
                "years_in_operation": dv.years, "onboarding_date": "2026-03-15", "demo_archetype": names[vid - 1]}
        hist = []
        for i, (d, an) in enumerate(zip(SCORE_DATES, analyses)):
            ch = None
            if i:
                p = analyses[i - 1]
                ch = explain_score_change({"score": p.result.overall, "components": p.result.components},
                                          {"score": an.result.overall, "components": an.result.components}, p.summary, an.summary)
                ch["previous_score_date"] = SCORE_DATES[i - 1].isoformat()
            hist.append({"id": i + 1, "score_date": d.isoformat(), "vendor_score": an.result.overall, "band": an.result.band,
                         "data_confidence": an.confidence.score, "scoring_version": CONFIG.version, "components": an.result.components, "score_change": ch})
        cv = views.component_views(a)
        score = {"id": 1, "vendor_score": a.result.overall, "band": a.result.band, "band_label": CONFIG.band_labels[a.result.band],
                 "data_confidence": a.confidence.score, "score_date": SCORE_DATES[-1].isoformat(), "scoring_version": CONFIG.version,
                 "analysis_period_start": a.window_start.isoformat(), "analysis_period_end": SCORE_DATES[-1].isoformat(),
                 "band_thresholds": {"A": CONFIG.band_a_min, "B": CONFIG.band_b_min}}
        recs = [{"text": r["recommendation_text"], "reasoning": r["reasoning"], "why_it_matters": r["why_it_matters"], "estimated_gain": r["estimated_gain"],
                 "target_metric": r["target_metric"], "current_value": r["current_value"], "target_value": r["target_value"], "status": "ACTIVE"} for r in a.recommendations]
        score_p = {"vendor": vend, "score": score, "components": cv,
                   "explanations": {"positive": [{"metric": e["metric_involved"], "label": e["metric_involved"], "text": e["explanation_text"], "score_impact": e["score_impact"]} for e in a.explanations if e["impact_type"] == "POSITIVE"],
                                    "negative": [{"metric": e["metric_involved"], "label": e["metric_involved"], "text": e["explanation_text"], "score_impact": e["score_impact"]} for e in a.explanations if e["impact_type"] == "NEGATIVE"]},
                   "main_reason": a.main_reason, "improvement": {"potential_score": a.potential_score, "is_estimate": True, "note": "Estimate only, not a guarantee.", "recommendations": recs},
                   "score_change": hist[-1]["score_change"], "financial_summary": views.financial_view(a), "integrity": views.integrity_view(a),
                   "confidence_detail": views.confidence_view(a), "growth": {"trajectory": a.growth.trajectory, "note": a.growth.note, "slope_pct_per_month": a.growth.slope_pct_per_month},
                   "limitations": a.limitations, "data_label": DATA_LABEL, "disclaimer": DISCLAIMER, "trace_consistent": True}
        months = [{"month": m.month.isoformat(), "verified_business_inflow": m.verified_business_inflow, "operational_surplus": m.operational_surplus,
                   "total_inflow": m.total_inflow} for m in st.months]
        # transactions page (first 25 newest) + summary
        cl = sorted(st.ctxns, key=lambda c: c.txn.when, reverse=True)
        mk = lambda c: {"id": c.txn.id, "transaction_date": c.txn.when.isoformat(), "amount": c.txn.amount, "transaction_type": c.txn.type,
                  "direction_label": "Money in" if c.txn.type == "CREDIT" else "Money out", "channel": c.txn.channel,
                  "counterparty_label": "…ab12cd" if c.txn.counterparty_id else "No counterparty (cash)", "counterparty_type": c.txn.counterparty_type,
                  "classification": c.classification, "confidence_score": c.confidence, "classification_method": c.method,
                  "rule_description": rule_description(c.method), "counts_as_verified_business_inflow": c.txn.type == "CREDIT" and c.classification == "CUSTOMER_SALE" and c.confidence >= 70}
        all_items = [mk(c) for c in cl]
        items = all_items[:25]
        tot = sum(c.txn.amount for c in st.ctxns if c.txn.type == "CREDIT")
        summ = []
        for k, label in CLS.items():
            sel = [c for c in st.ctxns if c.classification == k]
            if sel:
                cr = sum(c.txn.amount for c in sel if c.txn.type == "CREDIT")
                summ.append({"classification": k, "label": label, "count": len(sel), "credit_amount": cr,
                             "debit_amount": sum(c.txn.amount for c in sel if c.txn.type == "DEBIT"), "credit_share_pct": round(cr / tot * 100, 1)})
        page = {"total": len(cl), "limit": 25, "offset": 0, "items": items, "summary": summ, "total_credit_amount": tot, "verified_threshold": 70.0,
                "period_start": "2026-04-01", "period_end": "2026-09-30", "data_label": DATA_LABEL}
        obs = lp.build_observations(a)
        L = a.latest
        pkg = {"package": {"id": 1, "generated_date": "2026-10-16", "status": "DRAFT", "vendor_score_id": 1, "frozen": True, "note": "n"},
               "vendor_profile": vend, "vendorscore": {"vendor_score": a.result.overall, "band": a.result.band, "band_label": CONFIG.band_labels[a.result.band],
                                                       "data_confidence": a.confidence.score, "scoring_version": CONFIG.version,
                                                       "analysis_period": [a.window_start.isoformat(), SCORE_DATES[-1].isoformat()], "components": comps,
                                                       "component_labels": COMPONENT_LABELS, "component_weights_pct": {k: round(w * 100) for k, w in CONFIG.component_weights.items()}},
               "financial_profile": {"month": L.month.isoformat(), "total_inflow": L.total_inflow, "verified_business_inflow": L.verified_business_inflow,
                                     "verified_inflow_ratio_pct": round(L.verified_business_inflow / L.total_inflow * 100, 1), "business_expenses": L.business_expenses, "operational_surplus": L.operational_surplus,
                                     "net_available_cash_flow": L.net_available_cash_flow, "existing_debt_service": L.existing_debt_service,
                                     "debt_data_available": a.obligations_known, "active_business_days": f"{L.active_business_days}/{month_end(L.month).day}",
                                     "unique_business_payers": L.unique_payers, "payer_diversity": lp.payer_diversity_label(L.unique_payers),
                                     "top_counterparty_share_pct": L.top_counterparty_inflow_share, "top_5_counterparty_share_pct": L.top_5_counterparty_inflow_share,
                                     "transaction_integrity": a.integrity.integrity_score, "potential_circular_activity": a.integrity.potential_circular_risk_flag,
                                     "growth_trajectory": a.growth.trajectory},
               "underwriting_observations": obs, "observation_groups": lp.group_observations(obs), "snapshot_note": "This package represents the financial state at the time it was generated. Later score changes do not modify this snapshot.",
               "data_label": DATA_LABEL, "disclaimer": DISCLAIMER, "current_score_for_comparison": {"vendor_score": a.result.overall, "score_date": "2026-09-30", "changed_since_package": False}}
        summary = dict(vend, vendor_score=a.result.overall, band=a.result.band, band_label=CONFIG.band_labels[a.result.band], data_confidence=a.confidence.score,
                       score_date=SCORE_DATES[-1].isoformat(), total_inflow_latest_month=L.total_inflow, verified_inflow_latest_month=L.verified_business_inflow,
                       active_business_days=L.active_business_days, unique_business_payers=L.unique_payers, top_counterparty_share_pct=L.top_counterparty_inflow_share,
                       top_5_counterparty_share_pct=L.top_5_counterparty_inflow_share, operational_surplus=L.operational_surplus, integrity_score=a.integrity.integrity_score)
        out[vid] = {"score": score_p, "metrics": {"months": months}, "history": hist, "txns": page, "package": pkg, "summary": summary, "txns_all": all_items}
    sc = [v["summary"] for v in out.values()]
    return out, {"scenarios": sc, "featured_pair": pick_featured_pair(sc), "data_label": DATA_LABEL}
