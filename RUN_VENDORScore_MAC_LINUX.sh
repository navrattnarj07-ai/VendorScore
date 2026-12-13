#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3.11 or newer is required: https://www.python.org/downloads/"
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
fi
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
export DATABASE_URL="sqlite:///./vendorscore_dev.db"
if [ ! -f vendorscore_dev.db ]; then
  python -m backend.seed.run_seed
else
  echo "Existing database found. Keeping its data; no reset will be performed."
fi

echo "VendorScore: http://127.0.0.1:8000"
echo "API docs:   http://127.0.0.1:8000/docs"
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
