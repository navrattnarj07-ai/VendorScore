@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo        VendorScore - Local Prototype
echo ==========================================

where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 or newer from https://www.python.org/downloads/
  echo During installation, select "Add Python to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating a local Python environment...
  python -m venv .venv
  if errorlevel 1 goto failed
)

call ".venv\Scripts\activate.bat"
echo Installing required packages...
python -m pip install --upgrade pip
if errorlevel 1 goto failed
pip install -r requirements.txt
if errorlevel 1 goto failed

set DATABASE_URL=sqlite:///./vendorscore_dev.db
if not exist "vendorscore_dev.db" (
  echo Creating the local database and loading seven demo vendors...
  python -m backend.seed.run_seed
  if errorlevel 1 goto failed
) else (
  echo Existing database found. Keeping its data; no reset will be performed.
)

echo.
echo VendorScore is starting at http://127.0.0.1:8000
echo API documentation: http://127.0.0.1:8000/docs
echo Keep this window open while using the website.
echo Press Ctrl+C to stop the server.
echo.
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
exit /b 0

:failed
echo.
echo Setup did not complete. Read the error above and check the setup guide.
pause
exit /b 1
