(async () => {
  const app = document.getElementById("app");
  try {
    const sc = await api.scenarios();
    mountTopbar(document.getElementById("topbar"), "index", null, sc.scenarios);
    const fp = sc.featured_pair;
    const byId = Object.fromEntries(sc.scenarios.map((v) => [v.id, v]));
    const pair = fp ? [byId[fp.higher_score_vendor_id], byId[fp.lower_score_vendor_id]] : sc.scenarios.slice(0, 2);
    const pages = await Promise.all(pair.map((v) => api.txns(v.id, { limit: 1 })));
    app.innerHTML = `
      <div class="hero-l"><div class="eyebrow">VendorScore</div><h1>Revenue isn't the whole story.</h1>
        <p class="sub">VendorScore makes informal businesses legible to formal finance: an explainable underwriting signal built from consented transaction data. It supports a lender's decision; it never makes one.</p></div>
      <section class="panel" style="margin-top:22px" aria-labelledby="cmp-h">
        <h2 id="cmp-h">${fp ? `Gross inflow within ${fp.inflow_difference_pct}% of each other. Credit readiness ${fp.score_gap} points apart.` : "Two demo vendors"}</h2>
        <p class="muted" style="margin-top:4px">Real vendors from the demo database. Every value below is calculated by the backend from their transactions.</p>
        ${compareHtml(pair)}
        <p class="cmp-note">VendorScore evaluates business activity, cash-flow health, transaction integrity, and credit capacity instead of relying on transaction volume alone.</p>
      </section>
      <section class="sec" aria-labelledby="mw-h"><h2 id="mw-h">From raw transactions to verified business activity</h2>
        <p class="lede">Not every incoming transaction is business revenue. Each one is classified, and only high-confidence customer sales count as verified business inflow.</p>
        <div class="panel">${whereMoneyWentHtml(pair.map((v, i) => ({ vendor: v, page: pages[i] })))}<p class="srcnote">Share of all incoming money over the consented history, by backend classification.</p></div></section>
      <section class="sec" aria-labelledby="how-h"><h2 id="how-h">How it works</h2>
        <ol class="steps5"><li><b>Consented transactions</b>Simulated AA-style data (no live connection).</li><li><b>Classified</b>Transparent rules label each transaction.</li>
          <li><b>Verified business activity</b>Inflow, expenses and surplus.</li><li><b>Four dimensions</b>Activity, cash flow, integrity, capacity.</li><li><b>Explained</b>Score, actions and a frozen lender package.</li></ol></section>
      <section class="sec" aria-labelledby="all-h"><h2 id="all-h">Try a demo scenario</h2>
        <p class="lede">Pick any of the seven vendors. Scores come from the scoring engine, not from the page.</p>
        <div class="vlist">${sc.scenarios.map((v) => `<div class="vrow"><div><div class="nm">${esc(v.demo_archetype || v.business_name)}</div><div class="small muted">${esc(v.business_name)} · ${esc(v.city || "")}</div></div>
          <div><span class="sc">${v.vendor_score ?? "-"}</span> ${v.band ? badge(v.band) : ""}</div>
          <div class="go"><a href="dashboard.html?vendor=${v.id}">Vendor view</a><a href="lender.html?vendor=${v.id}">Lender view</a></div></div>`).join("")}</div></section>
      <footer class="foot"><strong>${esc(sc.data_label)}.</strong> Weights and thresholds are prototype assumptions, not validated against repayment outcomes. No live Account Aggregator, OCEN or lending integration exists.</footer>`;
  } catch (e) {
    app.innerHTML = `<div class="err" role="alert">${esc(e.message)}. Seed the demo data: python -m backend.seed.run_seed</div>`;
  }
})();
