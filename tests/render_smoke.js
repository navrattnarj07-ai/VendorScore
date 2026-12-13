// Runs the real frontend render functions against engine-generated payloads. Usage: node render_smoke.js payloads.json
const fs = require("fs"), vm = require("vm"), path = require("path");
const data = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const ctx = { console, Intl, Math, Object, Date, URLSearchParams, location: { search: "" }, fetch: () => { throw new Error("no network in smoke test"); } };
vm.createContext(ctx);
for (const f of ["api.js", "render.js"]) vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "frontend", "js", f), "utf8"), ctx, { filename: f });
const run = (code) => vm.runInContext(code, ctx);
ctx.__data = data;
const out = run(`(() => {
  const res = [], D = __data;
  const chk = (name, html) => { res.push([name, html]); };
  for (const [id, v] of Object.entries(D.vendors)) {
    const s = v.score;
    chk("hero " + id, heroHtml(s)); chk("breakdown " + id, breakdownHtml(s)); chk("financial " + id, financialHtml(s, v.metrics));
    chk("integrity " + id, integrityHtml(s)); chk("txn " + id, txnHtml(v.txns, "")); chk("txn-filtered " + id, txnHtml(v.txns, "CUSTOMER_SALE"));
    chk("history " + id, historyHtml(v.history)); chk("actions " + id, actionsHtml(s)); chk("confidence " + id, confidenceHtml(s));
    chk("strip " + id, snapshotStripHtml(s)); chk("lenderfin " + id, lenderFinancialHtml(s)); chk("package " + id, packageHtml(v.package));
    chk("history-one " + id, historyHtml(v.history.slice(0, 1)));
  }
  const sc = D.scenarios.scenarios;
  chk("compare", compareHtml(sc.slice(0, 2))); chk("where", whereMoneyWentHtml(sc.slice(0, 2).map((x) => ({ vendor: x, page: D.vendors[x.id].txns }))));
  // edge cases: no recommendations, no score change, single month of metrics, empty txn page, one-snapshot history
  const e = JSON.parse(JSON.stringify(D.vendors[1].score)); e.improvement.recommendations = []; e.score_change = null; e.explanations = { positive: [], negative: [] };
  chk("edge-actions", actionsHtml(e)); chk("edge-hero", heroHtml(e)); chk("edge-fin", financialHtml(e, { months: [] }));
  const ep = JSON.parse(JSON.stringify(D.vendors[1].txns)); ep.items = []; ep.total = 0; ep.summary = [];
  chk("edge-txn", txnHtml(ep, "OTHER"));
  return res;
})()`);
let bad = 0;
for (const [name, html] of out) {
  if (typeof html !== "string" || !html.length) { console.log("EMPTY", name); bad++; continue; }
  const m = html.match(/undefined|NaN|\[object|>null<|₹undefined|n\/a%/);
  if (m) { console.log("LEAK", name, m[0], html.slice(Math.max(0, m.index - 80), m.index + 40).replace(/\s+/g, " ")); bad++; }
}
console.log(`${out.length} render calls, ${bad} problems`);
process.exit(bad ? 1 : 0);
