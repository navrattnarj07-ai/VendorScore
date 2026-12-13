from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend import models  # noqa: F401  (registers tables)
from backend.api import demo, lender, scores, transactions, vendors
from backend.config import AUTO_CREATE_TABLES, DATA_LABEL, DATABASE_URL
from backend.database.connection import Base, engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Dev convenience for SQLite only. For PostgreSQL, create the database from schema.sql.
    if AUTO_CREATE_TABLES and DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(engine)
    yield


app = FastAPI(title="VendorScore prototype API", version="0.1.0", lifespan=lifespan,
              description=f"Underwriting-signal prototype. Data: {DATA_LABEL}. Not a loan approval system.")
for r in (vendors.router, scores.router, transactions.router, lender.router, demo.router):
    app.include_router(r)


@app.get("/api/health", tags=["meta"])
def health():
    return {"status": "ok", "data_label": DATA_LABEL}


FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
if FRONTEND.exists():
    app.mount("/", StaticFiles(directory=FRONTEND, html=True), name="frontend")
