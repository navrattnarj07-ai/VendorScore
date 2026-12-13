/* Pure rendering: API payload in, HTML string out. No DOM access, no calculations on financial data. */
const CLASS_FILTERS = [["", "All"], ["CUSTOMER_SALE", "Customer sales"], ["SUPPLIER_PAYMENT", "Supplier payments"], ["BUSINESS_EXPENSE", "Business expenses"],
  ["PERSONAL_TRANSFER", "Personal transfers"], ["POSSIBLE_CIRCULAR_TRANSACTION", "Potential circular activity"], ["OTHER", "Other"]];
const badge = (band) => `<span class="badge ${esc(band)}">Band ${esc(band)}</span>`;
const section = (id, title, lede, body) => `<section class="sec" id="${id}"><h2>${title}</h2>${lede ? `<p class="lede">${lede}</p>` : ""}${body}</section>`;

function dcBox(s) {
  const c = s.score.data_confidence;
  return `<div class="dcbox"><div class="top"><span class="eyebrow">Data Confidence</span><b class="num">${c}%</b></div>
    <div class="bar2" role="progressbar" aria-valuenow="${c}" aria-valuemin="0" aria-valuemax="100" aria-label="Data Confidence"><i style="width:${c}%"></i></div>
    <p>How confidently we can read this vendor's data. It is <b>not</b> part of the VendorScore.</p></div>`;
}

function heroHtml(s) {
  const sc = s.score, ch = s.score_change;
  const pos = s.explanations.positive, neg = s.explanations.negative;
  const li = (cls, e) => `<li><span>${esc(e.text)}</span><span class="imp ${cls === "pos" ? "up" : "down"}">${e.score_impact > 0 ? "+" : ""}${e.score_impact || ""}</span></li>`;
  return `<section class="grid hero" id="score" aria-label="Score summary">
    <div class="panel gauge"><p class="small muted" style="margin:0 0 2px">${esc(s.vendor.business_name)}${s.vendor.demo_archetype ? ` · <b>${esc(s.vendor.demo_archetype)}</b>` : ""}</p>
      <div class="eyebrow">VendorScore</div>${gaugeSvg(sc.vendor_score, sc.band_thresholds)}
      <div class="bandline">${badge(sc.band)}<strong>${esc(sc.band_label)}</strong></div>
      <p class="small muted" style="margin:8px 0 0">How healthy the business appears</p>${dcBox(s)}</div>
    <div class="panel why"><h2>Why the VendorScore is ${sc.vendor_score}</h2>
      <p class="lead">${esc(s.main_reason)}</p>
      <div class="cols"><div><h3>Helping the score</h3>${pos.length ? `<ul class="factors pos">${pos.map((e) => li("pos", e)).join("")}</ul>` : `<p class="muted small">No strong positive factors yet.</p>`}</div>
      <div><h3>Holding it back</h3>${neg.length ? `<ul class="factors neg">${neg.map((e) => li("neg", e)).join("")}</ul>` : `<p class="muted small">Nothing is materially holding the score back.</p>`}</div></div>
      ${ch ? `<div class="change" style="margin-top:16px;padding-top:14px;border-top:1px solid var(--line)"><strong>Since ${dateLabel(ch.previous_score_date)}:</strong>
        <span class="arrow ${ch.score_change >= 0 ? "up" : "down"}">${ch.previous_score} → ${ch.current_score} (${ch.score_change >= 0 ? "+" : ""}${ch.score_change})</span>
        ${ch.reasons.length ? `<ul class="reasons">${ch.reasons.map((r) => `<li class="${esc(r.direction)}">${esc(r.text)}</li>`).join("")}</ul>` : ""}</div>` : ""}
    </div></section>`;
}

function breakdownHtml(s) {
  const comps = s.components;
  const formula = `<div class="formula" aria-label="How the VendorScore is built">${comps.map((c) => `<span class="t">${esc(c.label)} <b>${c.score}</b> × ${c.weight_pct}% = <b>${c.points}</b></span>`).join('<span class="op">+</span>')}<span class="op">→</span><span class="res">VendorScore <b>${s.score.vendor_score}</b></span></div>`;
  const card = (c) => `<div class="panel comp"><div class="hd"><h3>${esc(c.label)}</h3><span class="wpill">${c.weight_pct}% of score</span></div>
    <div class="sc num">${c.score}<small>/100</small></div>
    <div class="meter"><div class="track" role="progressbar" aria-valuenow="${c.score}" aria-valuemin="0" aria-valuemax="100" aria-label="${esc(c.label)}"><div class="fill" style="width:${c.score}%"></div></div></div>
    <ul class="hl">${c.highlights.map((h) => `<li>${esc(h)}</li>`).join("")}</ul>
    <div class="sum">${esc(c.summary)}</div>
    <details class="more"><summary>How this is measured</summary><table><tbody>${c.metrics.map((m) => `<tr><td>${esc(m.label)}</td><td>${esc(m.display)}</td><td>${m.weight_pct}%</td></tr>`).join("")}</tbody></table></details></div>`;
  return section("breakdown", "Why is this VendorScore " + s.score.vendor_score + "?", "Four dimensions, each scored from this vendor's own verified transactions. Weights are prototype assumptions, not validated against repayment outcomes.",
    formula + `<div class="grid two">${comps.map(card).join("")}</div>`);
}

function financialHtml(s, m) {
  const f = s.financial_summary, w = f.window_average;
  const cls = { total_inflow: "total", verified_business_inflow: "verified", business_expenses: "exp", operational_surplus: "surplus" };
  const flow = f.flow.map((x, i) => `${i ? '<div class="arrow" aria-hidden="true">↓</div>' : ""}<div class="step ${cls[x.key]}"><div class="lab">${esc(x.label)}</div>
    <div class="track"><i style="width:${Math.max(0, Math.min(x.pct_of_total, 100))}%"></i></div><div class="amt ${x.amount < 0 ? "neg-v" : ""}">${inr(x.amount)}</div></div>`).join("");
  const months = (m.months || []).slice(-6);
  const trend = months.length >= 2
    ? lineChart({ labels: months.map((x) => shortMonth(x.month)), fmt: inr, series: [
        { name: "Verified business inflow", values: months.map((x) => x.verified_business_inflow), color: "#26309A" },
        { name: "Operational surplus", values: months.map((x) => x.operational_surplus), color: "#12805C" }] })
    : `<p class="muted">Only ${months.length} month of data is available, so no trend is shown.</p>`;
  return section("financial", "Financial health · " + monthLabel(f.month), "How incoming money becomes verified business inflow, and what is left after expenses.",
    `<div class="grid two"><div class="panel"><h3 style="margin-bottom:10px">From incoming money to surplus</h3><div class="flow">${flow}</div>
      <p class="srcnote" style="margin-bottom:0">${inr(f.unverified_inflow)} of incoming money was not verified as business inflow (personal, unclear or potentially circular).</p></div>
    <div class="panel"><h3 style="margin-bottom:6px">Trend · last ${months.length} month(s) of consented data</h3>${trend}</div></div>
    <div class="chips">
      <div class="chip"><div class="v">${pct(f.verified_business_inflow_ratio_pct)}</div><div class="k">Verified business inflow ratio</div></div>
      <div class="chip"><div class="v">${f.expense_to_inflow_ratio_pct == null ? "n/a" : pct(f.expense_to_inflow_ratio_pct)}</div><div class="k">Expense ratio (of verified inflow)</div></div>
      <div class="chip"><div class="v">${inr(f.net_available_cash_flow)}</div><div class="k">Net available cash flow</div></div>
      <div class="chip"><div class="v">${f.obligations_known ? inr(f.existing_debt_service) : "Not available"}</div><div class="k">Existing debt service${f.obligations_known ? "" : " (no repayment data)"}</div></div>
      <div class="chip"><div class="v">${f.active_business_days}/${f.days_in_month}</div><div class="k">Active business days · avg ${w.active_business_days}</div></div>
      <div class="chip"><div class="v">${f.unique_business_payers}</div><div class="k">Unique verified business payers</div></div>
      <div class="chip"><div class="v">${inr(w.verified_business_inflow)}</div><div class="k">Avg verified inflow, ${w.months} months</div></div>
      <div class="chip"><div class="v ${w.operational_surplus < 0 ? "neg-v" : ""}">${inr(w.operational_surplus)}</div><div class="k">Avg operational surplus, ${w.months} months</div></div></div>`);
}

function integrityHtml(s) {
  const g = s.integrity;
  return section("integrity", "Transaction integrity", "These signals describe patterns in the transactions. They indicate how strong the evidence of genuine business revenue is; they are not findings of misconduct.",
    `<div class="grid" style="grid-template-columns:minmax(200px,260px) 1fr"><div class="panel"><div class="eyebrow">Integrity score</div><div class="bigint">${Math.round(g.integrity_score)}<small class="muted" style="font:500 1rem var(--body)">/100</small></div>
      <p class="small muted">${esc(g.explanation)}</p><p class="small"><b>Revenue confidence:</b> ${esc(g.revenue_confidence)}<br><b>Payer diversity:</b> ${esc(g.payer_diversity)}</p></div>
      <div class="panel table-scroll"><table class="sig"><tbody>${g.signals.map((x) => `<tr><td><span class="dot ${esc(x.status)}"></span>${esc(x.label)}<div class="why">${esc(x.why)}</div></td><td class="d">${esc(x.display)}</td></tr>`).join("")}</tbody></table></div></div>`);
}

function stackBar(summary) {
  return `<div class="stack" role="img" aria-label="Incoming money by classification">${summary.filter((x) => x.credit_amount > 0).map((x) => `<i class="sc-${esc(x.classification)}" style="width:${x.credit_share_pct}%" title="${esc(x.label)}"></i>`).join("")}</div>
    <div class="legend">${summary.filter((x) => x.credit_amount > 0).map((x) => `<span><i class="sc-${esc(x.classification)}"></i>${esc(x.label)} ${pct(x.credit_share_pct)} · ${inr(x.credit_amount)}</span>`).join("")}</div>`;
}

function txnHtml(page, active) {
  const by = Object.fromEntries(page.summary.map((x) => [x.classification, x]));
  const from = page.total ? page.offset + 1 : 0, to = Math.min(page.offset + page.limit, page.total);
  const rows = page.items.map((t) => `<tr><td>${esc(dateTimeLabel(t.transaction_date))}</td><td class="n ${t.transaction_type === "CREDIT" ? "in" : "out"}">${inr(t.amount)}</td><td>${esc(t.direction_label)}</td><td>${esc(t.channel)}</td>
    <td>${esc(t.counterparty_label)}<div class="rule">${esc(cap(t.counterparty_type || ""))}</div></td>
    <td><span class="cls ${esc(t.classification)}">${esc(t.classification ? (CLASS_FILTERS.find((c) => c[0] === t.classification) || [0, t.classification])[1] : "Unclassified")}</span></td>
    <td>${pct(t.confidence_score)}</td><td><span class="rule"><b>${esc((t.classification_method || "").replace("HEURISTIC:", ""))}</b> ${esc(t.rule_description || "")}</span></td>
    <td>${t.counts_as_verified_business_inflow ? '<span class="tick" title="Counts toward verified business inflow">✓</span>' : "–"}</td></tr>`).join("");
  return section("transactions", "Transaction explorer", "Every transaction is classified by the backend's transparent rule set (not machine learning). Only customer sales classified at or above " + pct(page.verified_threshold) + " confidence count as verified business inflow.",
    `<div class="panel"><h3 style="margin-bottom:8px">Where the incoming money went (${esc(page.period_start)} to ${esc(page.period_end)})</h3>${stackBar(page.summary)}
      <p class="srcnote">${page.summary.map((x) => `${esc(x.label)}: ${x.count}`).join(" · ")}${by.POSSIBLE_CIRCULAR_TRANSACTION ? ' · <b>Use the "Potential circular activity" filter to see money that was sent straight back.</b>' : ""}</p>
      <div class="filters" role="group" aria-label="Filter by classification">${CLASS_FILTERS.map(([k, label]) => `<button type="button" class="fbtn" data-class="${k}" aria-pressed="${k === (active || "")}">${label}${k && by[k] ? `<small>${by[k].count}</small>` : ""}</button>`).join("")}</div>
      <div class="table-scroll"><table class="tx"><thead><tr><th>Date</th><th>Amount</th><th>Direction</th><th>Channel</th><th>Counterparty</th><th>Classification</th><th>Confidence</th><th>Rule</th><th>Verified</th></tr></thead><tbody>${rows || '<tr><td colspan="9">No transactions match this filter.</td></tr>'}</tbody></table></div>
      <div class="pager"><span>${from}–${to} of ${page.total}</span><button type="button" class="btn" data-page="prev" ${page.offset <= 0 ? "disabled" : ""}>Previous</button><button type="button" class="btn" data-page="next" ${page.offset + page.limit >= page.total ? "disabled" : ""}>Next</button></div></div>`);
}

function historyHtml(h) {
  const chart = h.length >= 2 ? lineChart({ labels: h.map((x) => shortDate(x.score_date)), zero: false, series: [
    { name: "VendorScore", values: h.map((x) => x.vendor_score), color: "#26309A" }, { name: "Data Confidence (separate)", values: h.map((x) => x.data_confidence), color: "#E3A54A" }] })
    : `<p class="muted">Only one score snapshot exists so far.</p>`;
  const rows = h.map((x) => `<tr><td>${dateLabel(x.score_date)}</td><td class="num"><b>${x.vendor_score}</b></td><td>${badge(x.band)}</td><td>${x.data_confidence}%</td>
    <td>${x.score_change ? `<b class="${x.score_change.score_change >= 0 ? "up" : "down"}">${x.score_change.previous_score} → ${x.score_change.current_score} (${x.score_change.score_change >= 0 ? "+" : ""}${x.score_change.score_change})</b>
      <ul class="reasons">${x.score_change.reasons.map((r) => `<li class="${esc(r.direction)}">${esc(r.text)}</li>`).join("")}</ul>` : '<span class="muted">First snapshot</span>'}</td></tr>`).join("");
  return section("history", "Score history", "Each score is a saved snapshot; earlier scores are never overwritten.",
    `<div class="grid"><div class="panel">${chart}</div><div class="panel table-scroll"><table class="hist"><thead><tr><th>Date</th><th>Score</th><th>Band</th><th>Data Confidence</th><th>What changed</th></tr></thead><tbody>${rows}</tbody></table></div></div>`);
}

function actionsHtml(s) {
  const imp = s.improvement, recs = imp.recommendations;
  return section("actions", "Your next actions", "Generated from this vendor's weakest measured areas.",
    recs.length ? `<div class="act">${recs.map((r, i) => `<div class="item"><span class="n">${i + 1}</span><div><div class="what">${esc(r.text)}</div>
        <div class="why">${esc(r.why_it_matters || r.reasoning)}</div></div><div class="gain">${r.estimated_gain ? "+" + r.estimated_gain + " pts" : ""}</div></div>`).join("")}</div>
      <div class="potential"><div><div class="eyebrow">Estimated potential score</div><div class="big num">${imp.potential_score}</div></div><div><b>Estimate only, not a guarantee.</b><br><span class="small muted">Based on the current scoring weights, which are prototype assumptions.</span></div></div>`
      : `<div class="panel"><p style="margin:0">No specific improvements were identified from the current data.</p></div>`);
}

function confidenceHtml(s) {
  const d = s.confidence_detail, sc = s.score;
  return section("confidence", "Data Confidence", "",
    `<div class="vs-dc"><div class="a"><div class="eyebrow">VendorScore</div><div class="big">${sc.vendor_score}</div><p style="margin:6px 0 0"><b>How healthy the business appears.</b></p></div>
      <div class="b"><div class="eyebrow">Data Confidence</div><div class="big">${d.score}%</div><p style="margin:6px 0 0"><b>How confidently we can assess that health.</b></p></div></div>
    <div class="grid two" style="margin-top:16px"><div class="panel"><h3 style="margin-bottom:2px">What supports the confidence</h3><p class="small muted" style="margin:0 0 8px">Bars show how favourable each factor is.</p><div class="meters">${d.factors.map((f) => `<div class="meter"><div class="row"><span>${esc(f.label)}</span><b>${esc(f.display)}</b></div>
      <div class="track" role="progressbar" aria-valuenow="${Math.round(f.sub_score)}" aria-valuemin="0" aria-valuemax="100" aria-label="${esc(f.label)}"><div class="fill" style="width:${f.sub_score}%;background:#6F7BD0"></div></div><div class="w">${f.weight_pct}% of Data Confidence</div></div>`).join("")}</div></div>
      <div class="panel"><h3 style="margin-bottom:8px">Limitations</h3>${d.limitations.length ? `<ul style="margin:0;padding-left:18px">${d.limitations.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : '<p class="muted">No data limitations flagged beyond the simulated source.</p>'}
      <p class="small muted">${esc(s.data_label)}. A high score with low confidence, or the reverse, are both possible.</p></div></div>`);
}

/* ---- landing / comparison ---- */
function compareHtml(vs) {
  const col = (f) => vs.map((v) => `<td class="n">${f(v)}</td>`).join("");
  const row = (k, f, cls = "") => `<tr class="${cls}"><th scope="row">${k}</th>${col(f)}</tr>`;
  const sect = (t) => `<tr class="sect"><td colspan="${vs.length + 1}">${t}</td></tr>`;
  return `<div class="table-scroll"><table class="cmp"><thead><tr><th></th>${vs.map((v) => `<th>${esc(v.business_name)}<div class="small muted">${esc(v.demo_archetype || v.business_type || "")}</div>
    <div class="vh"><a href="dashboard.html?vendor=${v.id}">Vendor view</a><a href="lender.html?vendor=${v.id}">Lender view</a></div></th>`).join("")}</tr></thead><tbody>
    ${sect("What a raw bank statement shows")}${row("Total incoming money (latest month)", (v) => inr(v.total_inflow_latest_month), "key")}
    ${sect("What VendorScore shows")}
    ${row("Verified business inflow", (v) => inr(v.verified_inflow_latest_month))}
    ${row("Operational surplus", (v) => inr(v.operational_surplus))}
    ${row("Active business days", (v) => v.active_business_days ?? "n/a")}
    ${row("Unique verified business payers", (v) => v.unique_business_payers ?? "n/a")}
    ${row("Top-1 counterparty share", (v) => pct(v.top_counterparty_share_pct))}
    ${row("Top-5 counterparty share", (v) => pct(v.top_5_counterparty_share_pct))}
    ${row("Transaction integrity", (v) => (v.integrity_score == null ? "n/a" : Math.round(v.integrity_score) + "/100"))}
    ${row("VendorScore", (v) => `${v.vendor_score ?? "n/a"} ${v.band ? badge(v.band) : ""}`, "key")}
    ${row("Data Confidence (separate)", (v) => pct(v.data_confidence))}</tbody></table></div>`;
}

function whereMoneyWentHtml(items) { // items: [{vendor, page}]
  return items.map((x) => `<div style="margin:10px 0 16px"><b>${esc(x.vendor.business_name)}</b>${stackBar(x.page.summary)}</div>`).join("");
}

/* ---- lender workspace ---- */
function snapshotStripHtml(s) {
  const sc = s.score, g = s.integrity;
  return `<div class="strip five"><div><div class="v">${sc.vendor_score}</div><div class="k">VendorScore · ${esc(sc.band_label)}</div></div>
    <div><div class="v">${badge(sc.band)}</div><div class="k">Score band</div></div>
    <div class="dc"><div class="v">${sc.data_confidence}%</div><div class="k">Data Confidence (separate)</div></div>
    <div><div class="v">${Math.round(g.integrity_score)}/100</div><div class="k">Transaction integrity</div></div>
    <div><div class="v" style="font-size:1.4rem">${esc(cap(s.growth.trajectory))}</div><div class="k">Growth trajectory</div></div></div>`;
}

function lenderFinancialHtml(s) {
  const f = s.financial_summary, g = s.integrity, w = f.window_average;
  const r = (k, v, cls = "") => `<tr><th>${k}</th><td class="${cls}">${v}</td></tr>`;
  return `<section class="panel" aria-labelledby="fp-h"><h2 id="fp-h">Financial profile</h2><p class="small muted" style="margin-top:0">Current analysis · ${monthLabel(f.month)} (latest score)</p>
    <table class="kv"><tbody>
    ${r("Verified business inflow", inr(f.verified_business_inflow))}${r("Verified inflow ratio", pct(f.verified_business_inflow_ratio_pct))}
    ${r("Business expenses", inr(f.business_expenses))}${r("Operational surplus", inr(f.operational_surplus), f.operational_surplus < 0 ? "neg-v" : "")}
    ${r("Net available cash flow", inr(f.net_available_cash_flow))}
    ${r("Existing debt service", f.obligations_known ? inr(f.existing_debt_service) : "Not available (no repayment data)")}
    ${r("Active business days", `${f.active_business_days}/${f.days_in_month}`)}${r("Unique verified payers", f.unique_business_payers)}
    ${r("Top-1 counterparty concentration", pct(g.top_counterparty_share_pct))}${r("Top-5 counterparty concentration", pct(g.top_5_counterparty_share_pct))}
    ${r("Surplus variation", pct(w.surplus_variation * 100) + " · lowest month " + inr(w.min_monthly_surplus))}</tbody></table></section>`;
}

function observationGroupsHtml(g, withContext) {
  const ul = (a) => (a.length ? `<ul>${a.map((t) => `<li>${esc(t)}</li>`).join("")}</ul>` : '<p class="muted small">None.</p>');
  return `<div class="obs3"><div class="panel s"><h3>Strengths</h3>${ul(g.strengths)}</div><div class="panel w"><h3>Watch items</h3>${ul(g.watch_items)}</div><div class="panel l"><h3>Data limitations</h3>${ul(g.data_limitations)}</div></div>
    ${withContext && g.context.length ? `<details class="more" style="margin-top:10px"><summary>Other context</summary><ul>${g.context.map((t) => `<li>${esc(t)}</li>`).join("")}</ul></details>` : ""}`;
}

function packageHtml(p) {
  const pk = p.package, vs = p.vendorscore, fp = p.financial_profile, v = p.vendor_profile, cmp = p.current_score_for_comparison;
  const r = (k, val, cls = "") => `<tr><th>${k}</th><td class="${cls}">${val}</td></tr>`;
  return `<div id="package"><div class="pkg-banner"><span class="fz">FROZEN SNAPSHOT</span><strong>Loan application package #${pk.id}</strong><span>generated ${dateLabel(pk.generated_date)} · ${esc(pk.status)}</span></div>
    <div class="pkgnote">${esc(p.snapshot_note)}</div>
    <div class="doc" style="border-radius:0 0 6px 6px">
    <section><h3>Vendor profile</h3><div>${esc(v.business_name)}<br><span class="muted small">${esc(v.business_type || "")} · ${esc(v.city || "")} · ${v.years_in_operation ?? "n/a"} years operating</span></div></section>
    <section><h3>VendorScore</h3><div class="strip" style="margin:6px 0 10px"><div><div class="v">${vs.vendor_score}</div><div class="k">VendorScore</div></div><div><div class="v">${badge(vs.band)}</div><div class="k">${esc(vs.band_label)}</div></div>
      <div class="dc"><div class="v">${vs.data_confidence}%</div><div class="k">Data Confidence</div></div><div><div class="v" style="font-size:1.2rem">${esc(cap(fp.growth_trajectory))}</div><div class="k">Growth trajectory</div></div></div>
      <table class="kv"><tbody>${Object.keys(vs.components).map((k) => r(`${esc(vs.component_labels[k])} <span class="muted small">(${vs.component_weights_pct[k]}%)</span>`, `${vs.components[k]}/100`)).join("")}</tbody></table>
      <p class="small muted" style="margin:8px 0 0">${esc(vs.scoring_version)} · analysis period ${dateLabel(vs.analysis_period[0])} to ${dateLabel(vs.analysis_period[1])}</p></section>
    <section><h3>Financial profile · ${monthLabel(fp.month)}</h3><table class="kv"><tbody>
      ${r("Verified business inflow", inr(fp.verified_business_inflow))}${r("Verified inflow ratio", pct(fp.verified_inflow_ratio_pct))}${r("Business expenses", inr(fp.business_expenses))}
      ${r("Operational surplus", inr(fp.operational_surplus))}${r("Net available cash flow", inr(fp.net_available_cash_flow))}
      ${r("Existing debt service", fp.debt_data_available ? inr(fp.existing_debt_service) : "Not available (no repayment data)")}
      ${r("Active business days", esc(fp.active_business_days))}${r("Unique verified payers", fp.unique_business_payers)}${r("Payer diversity", esc(fp.payer_diversity))}
      ${r("Top-1 / top-5 counterparty concentration", `${pct(fp.top_counterparty_share_pct)} / ${pct(fp.top_5_counterparty_share_pct)}`)}
      ${r("Transaction integrity", `${Math.round(fp.transaction_integrity)}/100${fp.potential_circular_activity ? " · potential circular activity flagged" : ""}`)}</tbody></table></section>
    <section><h3>Underwriting observations</h3>${observationGroupsHtml(p.observation_groups, true)}</section>
    <section class="small muted">${esc(p.disclaimer)}${cmp && cmp.changed_since_package ? `<div class="note">The vendor's current score is ${cmp.vendor_score} (${dateLabel(cmp.score_date)}). This package still shows ${vs.vendor_score}.</div>` : ""}
      <div style="margin-top:10px"><button class="btn" id="newPkg" type="button">Create new snapshot from latest score</button></div></section></div></div>`;
}
