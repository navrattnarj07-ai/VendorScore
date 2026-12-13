# VendorScore — project and code guide

## What this application is

VendorScore is a local full-stack prototype for producing an explainable financial assessment signal for street vendors. It analyses simulated consented transaction data and presents the result to a vendor and a lender. It is **not** a loan approval system and its weights are prototype assumptions, not validated lending rules.

## Run it on Windows

1. Install Python 3.11 or newer. During installation, enable **Add Python to PATH**.
2. Extract the complete ZIP folder to a location you can find easily.
3. Open the extracted `vendorscore` folder.
4. Double-click `RUN_VENDORScore_WINDOWS.bat`.
5. Wait for package installation and database seeding to finish. The first run may take a few minutes.
6. Open `http://127.0.0.1:8000` in Chrome or Edge.
7. Keep the black terminal window open while using the website. Press `Ctrl+C` in that window to stop it.

The launcher creates a local `.venv` Python environment and a local SQLite database named `vendorscore_dev.db`. It seeds the seven demo vendors only when that database does not exist. It does not automatically erase an existing database.

## Run it on macOS / Linux

From a terminal, enter the extracted project folder and run:

```bash
chmod +x RUN_VENDORScore_MAC_LINUX.sh
./RUN_VENDORScore_MAC_LINUX.sh
```

Then open `http://127.0.0.1:8000`.

## Website pages

- `/` — landing page, demo scenarios and comparison of two vendors with similar gross inflow but different assessment outcomes.
- `/dashboard.html?vendor=1` — vendor-facing score, component breakdown, financial health, transaction integrity, transaction list, score history, recommendations and Data Confidence.
- `/lender.html?vendor=1` — lender-facing assessment and application-package view.
- `/docs` — interactive FastAPI API documentation.
- `/api/health` — backend health check.

The landing page contains links to the vendor and lender views. The seven seeded vendor IDs are 1 through 7 in a newly created database.

## How the application works

1. **Transaction ingestion:** the ingestion service stores transaction records and their source metadata.
2. **Classification:** `backend/services/transaction_classifier.py` uses transparent heuristic rules to classify business sales, supplier payments, expenses, transfers and other transaction types. It is not a trained machine-learning model.
3. **Integrity analysis:** `backend/services/fraud_detector.py` looks for patterns such as round trips, concentration and unusual activity. These are signals for review, not proof of fraud.
4. **Cash-flow analysis:** `backend/services/cashflow_engine.py` derives verified business inflows, expenses, surplus, active days and related metrics.
5. **Scoring:** `backend/services/scoring_engine.py` calculates four component scores and combines them using weights in `backend/config.py`.
6. **Confidence and explanation:** the confidence, explanation and recommendation services describe how complete/reliable the available evidence is and why the assessment looks the way it does.
7. **Presentation:** FastAPI endpoints return the backend results; frontend JavaScript renders the landing, vendor and lender pages.

## Four scoring dimensions

The current configured overall weights are:

| Dimension | Weight | What it represents |
|---|---:|---|
| Business activity | 25% | Regularity and frequency of verified business activity |
| Cash-flow health | 30% | Margins, surplus stability and verified inflow |
| Transaction integrity | 20% | Payer concentration and transaction-pattern signals |
| Credit capacity | 25% | Cash flow available after existing debt obligations |

The overall score is a weighted combination of the four component scores. Band thresholds and metric anchors are configured in `backend/config.py`. A missing metric may receive the configured neutral sub-score; it should not be interpreted as verified positive evidence.

Data Confidence is a separate measure. It describes the strength/completeness of the available data and is not added as a fifth scoring component.

## Main code locations

| Folder/file | Responsibility |
|---|---|
| `frontend/` | HTML, CSS and browser JavaScript |
| `backend/main.py` | FastAPI application, API registration and static website hosting |
| `backend/api/` | HTTP endpoints for vendors, scores, transactions, lender views and demo scenarios |
| `backend/models/` | SQLAlchemy database models |
| `backend/schemas/` | API request and response validation |
| `backend/database/` | Database engine and session setup |
| `backend/services/` | Classification, integrity, cash-flow, scoring, confidence, explanation and presentation logic |
| `backend/seed/` | Reproducible simulated demo data and database seeding |
| `schema.sql` | PostgreSQL-oriented relational schema |
| `tests/` | Engine, API/database, presentation and frontend-render smoke tests |

## Run the tests

Activate the virtual environment, then run:

```bash
python -m unittest discover -s tests -v
```

The repository also contains an optional browser check in `tests/browser_check.py`. It requires Playwright and an installed Chromium browser (`python -m playwright install chromium`).

## Important limitations — state these honestly in a demo

- Demo financial data is generated/simulated; it is not live vendor bank data.
- There is no live Account Aggregator or OCEN integration.
- The classifier is rule-based/heuristic, not machine learning.
- Scoring weights, anchors and bands are prototype assumptions and have not been validated against repayment outcomes.
- A high score is not a guarantee of repayment or a loan approval.
- This local prototype is not hardened for public internet or real financial data. Production use would require authentication, authorization, consent controls, privacy/security review, auditability and independent model validation.

## Changes made for this delivery

No existing scoring formula, classifier, database model, API route or frontend design has been intentionally changed. Two convenience launch scripts and this guide are added so the supplied project is easier to run and explain. The application code remains the code from the supplied ZIP.
