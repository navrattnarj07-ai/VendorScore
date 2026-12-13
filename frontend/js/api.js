/* API client + display helpers. No business calculations here: fetching, formatting and layout only. */
const api = {
  async get(path) {
    const r = await fetch(path);
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `Request failed (${r.status})`);
    return r.json();
  },
  async post(path) {
    const r = await fetch(path, { method: "POST" });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || `Request failed (${r.status})`);
    return r.json();
  },
  scenarios: () => api.get("/api/demo/scenarios"),
  score: (id) => api.get(`/api/vendors/${id}/score`),
  metrics: (id) => api.get(`/api/vendors/${id}/metrics`),
  history: (id) => api.get(`/api/vendors/${id}/score/history`),
  txns: (id, o = {}) => api.get(`/api/vendors/${id}/transactions?limit=${o.limit || 25}&offset=${o.offset || 0}${o.classification ? `&classification=${o.classification}` : ""}`),
  pkg: (id) => api.get(`/api/lender/vendors/${id}/application-package`),
  newPkg: (id) => api.post(`/api/lender/vendors/${id}/application-package`),
  compare: (ids) => api.get(`/api/lender/compare?${ids.map((i) => `vendor_ids=${i}`).join("&")}`),
};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const inr = (n) => (n == null ? "n/a" : (n < 0 ? "-₹" : "₹") + Math.abs(Math.round(n)).toLocaleString("en-IN"));
const pct = (n, d = 0) => (n == null ? "n/a" : `${Number(n).toFixed(d)}%`);
const cap = (s) => (s ? s.charAt(0) + s.slice(1).toLowerCase() : "");
const monthLabel = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { month: "long", year: "numeric" });
const shortMonth = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { month: "short" });
const dateLabel = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
const shortDate = (iso) => new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short" });
const dateTimeLabel = (iso) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" }) + " " + iso.slice(11, 16);
const qs = (k) => new URLSearchParams(location.search).get(k);

/* semicircle gauge; band boundaries come from the API */
function gaugeSvg(score, th) {
  const cx = 130, cy = 130, r = 104;
  const pt = (v) => { const t = Math.PI * (1 - v / 100); return [cx + r * Math.cos(t), cy - r * Math.sin(t)]; };
  const arc = (a, b, color) => { const [x1, y1] = pt(a), [x2, y2] = pt(b); return `<path d="M${x1},${y1} A${r},${r} 0 0 1 ${x2},${y2}" fill="none" stroke="${color}" stroke-width="16"/>`; };
  const [px, py] = pt(score);
  return `<svg viewBox="0 0 260 160" role="img" aria-label="VendorScore ${score} out of 100">
    ${arc(0, th.B - 0.8, "#E8B4AD")}${arc(th.B + 0.8, th.A - 0.8, "#F4D27F")}${arc(th.A + 0.8, 100, "#86C9AC")}
    <circle cx="${px}" cy="${py}" r="11" fill="#fff" stroke="#131A58" stroke-width="5"/>
    <text x="${cx}" y="${cy - 14}" text-anchor="middle" class="big">${score}</text>
    <text x="${cx}" y="${cy + 10}" text-anchor="middle" class="of">out of 100</text></svg>`;
}

/* multi-series line chart over API values; scaling is presentation only */
function lineChart({ labels, series, fmt = (v) => v, zero = true }) {
  const W = 640, H = 230, L = 44, R = 44, T = 24, B = 30;
  const all = series.flatMap((s) => s.values);
  let lo = Math.min(...all, zero ? 0 : Infinity), hi = Math.max(...all);
  if (hi === lo) hi = lo + 1;
  const x = (i) => (labels.length === 1 ? W / 2 : L + (i * (W - L - R)) / (labels.length - 1));
  const y = (v) => T + ((hi - v) * (H - T - B)) / (hi - lo);
  const grid = lo < 0 ? `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#B7BDCB" stroke-dasharray="4 4"/>` : `<line x1="${L}" x2="${W - R}" y1="${H - B}" y2="${H - B}" stroke="#DFE3EA"/>`;
  const lines = series.map((s) => {
    const pts = s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ");
    const dots = s.values.map((v, i) => `<circle cx="${x(i)}" cy="${y(v)}" r="4" fill="${s.color}"/><text class="vl" x="${x(i)}" y="${y(v) - 9}" text-anchor="middle">${esc(fmt(v))}</text>`).join("");
    return `<polyline points="${pts}" fill="none" stroke="${s.color}" stroke-width="3" stroke-linejoin="round"/>${dots}`;
  }).join("");
  const xl = labels.map((l, i) => `<text x="${x(i)}" y="${H - 8}" text-anchor="middle">${esc(l)}</text>`).join("");
  const legend = series.map((s) => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join("");
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(series.map((s) => s.name).join(" and "))} over time">${grid}${lines}${xl}</svg><div class="legend">${legend}</div>`;
}

/* top bar with the DEMO SCENARIO selector (vendors come from the API) */
function mountTopbar(el, page, vendorId, scenarios) {
  const q = vendorId ? `?vendor=${vendorId}` : "";
  const link = (href, label, key) => `<a href="${href}${key === "index" ? "" : q}" ${page === key ? 'aria-current="page"' : ""}>${label}</a>`;
  el.className = "bar topbar";
  el.innerHTML = `<div class="wrap"><a class="brand" href="/">Vendor<b>Score</b></a>
    <nav aria-label="Main">${link("/", "Overview", "index")}${link("dashboard.html", "Vendor view", "dashboard")}${link("lender.html", "Lender view", "lender")}</nav>
    <span class="sp"></span>
    <div class="scn"><label for="scn">DEMO SCENARIO</label><select id="scn" aria-label="Demo scenario">
      ${page === "index" ? '<option value="">Choose a scenario…</option>' : ""}
      ${scenarios.map((v) => `<option value="${v.id}" ${v.id === vendorId ? "selected" : ""}>${esc(v.demo_archetype || v.business_name)}${v.demo_archetype ? " · " + esc(v.business_name) : ""}</option>`).join("")}
    </select></div></div>`;
  el.querySelector("#scn").addEventListener("change", (e) => {
    if (!e.target.value) return;
    location.href = `${page === "index" ? "dashboard" : page}.html?vendor=${e.target.value}`;
  });
}
