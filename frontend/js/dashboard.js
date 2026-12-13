const app = document.getElementById("app");
const state = { id: null, cls: "", offset: 0 };

async function loadTxns() {
  const page = await api.txns(state.id, { classification: state.cls, offset: state.offset });
  document.getElementById("transactions").outerHTML = txnHtml(page, state.cls);
}

app.addEventListener("click", async (e) => {
  const f = e.target.closest("[data-class]"), p = e.target.closest("[data-page]");
  if (!f && !p) return;
  if (f) { state.cls = f.dataset.class; state.offset = 0; }
  if (p) state.offset = Math.max(0, state.offset + (p.dataset.page === "next" ? 25 : -25));
  try { await loadTxns(); } catch (err) { alert(err.message); }
});

(async () => {
  try {
    const sc = await api.scenarios();
    state.id = Number(qs("vendor")) || sc.scenarios[0].id;
    mountTopbar(document.getElementById("topbar"), "dashboard", state.id, sc.scenarios);
    document.getElementById("toLender").href = `lender.html?vendor=${state.id}`;
    const [s, m, h, t] = await Promise.all([api.score(state.id), api.metrics(state.id), api.history(state.id), api.txns(state.id)]);
    app.innerHTML = heroHtml(s) + breakdownHtml(s) + financialHtml(s, m) + integrityHtml(s) + txnHtml(t, "") + historyHtml(h) + actionsHtml(s) + confidenceHtml(s) +
      `<footer class="foot"><strong>${esc(s.data_label)}.</strong> ${esc(s.disclaimer)}${s.limitations.length ? `<ul>${s.limitations.map((l) => `<li>${esc(l)}</li>`).join("")}</ul>` : ""}</footer>`;
  } catch (e) {
    app.innerHTML = `<div class="err" role="alert">${esc(e.message)}. Seed the demo data: python -m backend.seed.run_seed</div>`;
  }
})();
