const app = document.getElementById("app");
let vendorId = null;

async function load() {
  const [s, p, h, sc] = await Promise.all([api.score(vendorId), api.pkg(vendorId), api.history(vendorId), api.scenarios()]);
  const fp = sc.featured_pair;
  const ids = fp ? [fp.higher_score_vendor_id, fp.lower_score_vendor_id] : sc.scenarios.slice(0, 2).map((v) => v.id);
  const pair = await api.compare(ids);
  app.innerHTML = `<main>
    <div class="eyebrow" style="margin-top:6px">Underwriting workspace</div>
    <h1 style="font-size:1.7rem;margin:2px 0 2px">${esc(s.vendor.business_name)}${s.vendor.demo_archetype ? ` <span class="pill">${esc(s.vendor.demo_archetype)}</span>` : ""}</h1>
    <p class="muted" style="margin:0 0 16px">${esc(s.vendor.business_type || "")} · ${esc(s.vendor.city || "")}. An underwriting support artifact: the lender decides.</p>
    ${snapshotStripHtml(s)}
    <div class="grid two">${lenderFinancialHtml(s)}
      <section class="panel"><h2>Why this score</h2><p style="margin-top:0">${esc(s.main_reason)}</p>
        <table class="kv"><tbody>${s.components.map((c) => `<tr><th>${esc(c.label)} <span class="muted small">(${c.weight_pct}%)</span></th><td>${c.score}/100</td></tr>`).join("")}</tbody></table>
        <p class="small muted" style="margin-bottom:0">${esc(s.integrity.explanation)}</p></section></div>
    <section class="sec"><h2>Underwriting observations</h2><p class="lede">Generated from this vendor's data and frozen with the package below.</p>${observationGroupsHtml(p.observation_groups, false)}</section>
    <section class="sec"><h2>Loan application package</h2>${packageHtml(p)}</section>
    ${historyHtml(h)}
    <section class="sec"><h2>Why not just look at the raw transactions?</h2><p class="lede">Two applicants with similar money in. The statement total tells a lender almost nothing about which one is credit-ready.</p>
      <div class="panel">${compareHtml(pair)}<p class="cmp-note">Transaction volume alone does not tell a lender whether a micro-business is financially healthy.</p></div></section>
    <footer class="foot"><strong>${esc(s.data_label)}.</strong> ${esc(s.disclaimer)}</footer></main>`;
  document.getElementById("newPkg").addEventListener("click", async (e) => {
    e.target.disabled = true;
    try { await api.newPkg(vendorId); await load(); } catch (err) { alert(err.message); e.target.disabled = false; }
  });
}

(async () => {
  try {
    const sc = await api.scenarios();
    vendorId = Number(qs("vendor")) || sc.scenarios[0].id;
    mountTopbar(document.getElementById("topbar"), "lender", vendorId, sc.scenarios);
    await load();
  } catch (e) {
    app.innerHTML = `<div class="err" role="alert">${esc(e.message)}. Seed the demo data: python -m backend.seed.run_seed</div>`;
  }
})();
