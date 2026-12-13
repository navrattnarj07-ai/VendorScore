"""Dev check: run the real pages in headless Chromium with /api/* served from engine-generated payloads.
   python -m tests.browser_check [outdir]   (screenshots + console-error check + filter click test)"""
import json, mimetypes, sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from playwright.sync_api import sync_playwright
from tests.payloads import vendor_payloads

FRONT = Path(__file__).resolve().parent.parent / "frontend"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/shots"); OUT.mkdir(exist_ok=True, parents=True)
V, SC = vendor_payloads()


def api(route):
    u = urlparse(route.request.url); q = parse_qs(u.query); parts = u.path.strip("/").split("/")
    def ok(body): route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    if u.path == "/api/demo/scenarios": return ok(SC)
    if parts[:3] == ["api", "lender", "compare"]: return ok([V[int(i)]["summary"] for i in q["vendor_ids"]])
    if parts[:3] == ["api", "lender", "vendors"] and parts[-1] == "application-package": return ok(V[int(parts[3])]["package"])
    if parts[:2] == ["api", "vendors"]:
        vid, rest = int(parts[2]), parts[3:]
        if rest == ["score"]: return ok(V[vid]["score"])
        if rest == ["metrics"]: return ok(V[vid]["metrics"])
        if rest == ["score", "history"]: return ok(V[vid]["history"])
        if rest == ["transactions"]:
            items = V[vid]["txns_all"]
            cls = q.get("classification", [None])[0]; off = int(q.get("offset", [0])[0]); lim = int(q.get("limit", [25])[0])
            sel = [i for i in items if not cls or i["classification"] == cls]
            page = dict(V[vid]["txns"])
            page.update(total=len(sel), offset=off, limit=lim, items=sel[off:off + lim]); return ok(page)
    route.fulfill(status=404, body="{}")


def static(route):
    u = urlparse(route.request.url)
    if u.path.startswith("/api/"): return api(route)
    f = FRONT / (u.path.lstrip("/") or "index.html")
    if not f.is_file(): return route.fulfill(status=404, body="")
    route.fulfill(status=200, content_type=mimetypes.guess_type(str(f))[0] or "text/plain", body=f.read_bytes())


errors = []
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={"width": 1280, "height": 900}); page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" and "fonts.g" not in m.text and "ERR_" not in m.text else None)
    page.route("https://fonts.googleapis.com/**", lambda r: r.abort()); page.route("https://fonts.gstatic.com/**", lambda r: r.abort())
    page.route("http://vs.test/**", static)
    fp = SC["featured_pair"]; hi, lo = fp["higher_score_vendor_id"], fp["lower_score_vendor_id"]
    for name, url, full in [("index", "/", True), ("dash_high", f"/dashboard.html?vendor={hi}", True), ("dash_low", f"/dashboard.html?vendor={lo}", True),
                            ("lender_low", f"/lender.html?vendor={lo}", True)]:
        page.goto("http://vs.test" + url)
        try: page.wait_for_selector("#app section, #app main, #app .hero-l", timeout=8000)
        except Exception:
            print("TIMEOUT on", url, "| errors:", errors, "| app text:", page.inner_text("body")[:300]); raise
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / f"{name}.png"), full_page=full)
    # interaction: transaction filter + pagination + scenario switch
    page.goto(f"http://vs.test/dashboard.html?vendor={lo}"); page.wait_for_selector("table.tx")
    page.click("button[data-class='POSSIBLE_CIRCULAR_TRANSACTION']"); page.wait_for_function("document.querySelectorAll('table.tx tbody tr .cls.POSSIBLE_CIRCULAR_TRANSACTION').length>0")
    kinds = set(page.eval_on_selector_all("table.tx tbody tr .cls", "els=>els.map(e=>e.className)"))
    print("circular filter ->", kinds)
    assert kinds == {"cls POSSIBLE_CIRCULAR_TRANSACTION"}, kinds
    page.click("button[data-class='']"); page.wait_for_selector("button[data-page='next']:not([disabled])"); page.click("button[data-page='next']")
    page.wait_for_function("document.querySelector('.pager span').textContent.startsWith('26')"); print("pager ->", page.inner_text(".pager span"))
    page.select_option("#scn", str(hi)); page.wait_for_url(f"**vendor={hi}"); page.wait_for_selector("#score")
    print("scenario switch -> VendorScore", page.text_content(".gauge text.big"))
    page.goto(f"http://vs.test/lender.html?vendor={lo}"); page.wait_for_selector("#package")
    print("lender banner ->", page.inner_text(".pkg-banner .fz"), "| groups:", page.eval_on_selector_all(".obs3 h3", "e=>e.map(x=>x.textContent)")[:3])
    b.close()
print("JS errors:", errors or "none"); sys.exit(1 if errors else 0)
