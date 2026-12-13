# VendorScore prototype

Explainable alternative-data underwriting signal for street vendors. Not a loan approval system.

**Data is simulated consented financial data.** There is no live Account Aggregator / OCEN integration. Scoring weights and thresholds are prototype assumptions, not validated against repayment outcomes.

## Quick start

- **Windows:** double-click `RUN_VENDORScore_WINDOWS.bat`.
- **macOS / Linux:** run `./RUN_VENDORScore_MAC_LINUX.sh` from this folder.

Then open **http://127.0.0.1:8000**. The API documentation is at **http://127.0.0.1:8000/docs**.

The first launch creates a local virtual environment, installs dependencies, creates a SQLite database and loads seven demo vendors. Existing local database data is preserved; the launch scripts do not reset it.

## Manual setup

```bash
python -m venv .venv
# Activate .venv for your operating system, then:
pip install -r requirements.txt
python -m backend.seed.run_seed
uvicorn backend.main:app --reload
```

For PostgreSQL, configure `DATABASE_URL` in `.env` and create the database from `schema.sql` before seeding. For a local SQLite run, the default database URL is `sqlite:///./vendorscore_dev.db`.

## Pages

- `/` — landing page, demo scenarios and vendor comparison.
- `/dashboard.html?vendor=1` — vendor dashboard.
- `/lender.html?vendor=1` — lender dashboard and application-package view.
- `/docs` — interactive API docs.

## Architecture

- `frontend/` — HTML, CSS and JavaScript.
- `backend/api/` — FastAPI routes.
- `backend/models/` and `backend/schemas/` — database models and API contracts.
- `backend/services/` — transaction classification, integrity analysis, cash-flow engine, scoring, confidence, explanations, recommendations and lender package logic.
- `backend/seed/` — generated demonstration vendors and transactions.
- `tests/` — engine, API/database, views and rendering tests.

The scoring model has four dimensions: business activity (25%), cash-flow health (30%), transaction integrity (20%) and credit capacity (25%). Data Confidence is a separate measure of evidence quality, not a fifth scoring component. More detail, run instructions and an explanation of each layer are in [PROJECT_GUIDE.md](PROJECT_GUIDE.md).

## Tests

```bash
python -m unittest discover -s tests -v
```

Optional browser smoke test (requires Playwright and Chromium):

```bash
python -m playwright install chromium
python -m tests.browser_check /tmp/vendorscore-shots
```

## Important limitations

This is a local prototype. Demo data is simulated, classification is heuristic, and scoring weights are not validated against real repayment outcomes. There is no live Account Aggregator or OCEN integration. It is not production-ready for real financial data or public deployment. A VendorScore result is an underwriting signal, not a loan approval or rejection.
