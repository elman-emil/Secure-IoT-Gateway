@echo off
REM One-click setup, tests and server for the EMDT FastAPI backend (Windows)
cd /d "%~dp0"

echo === Python version ===
python --version
if errorlevel 1 (
  echo Python was not found. Install Python 3.11+ from python.org and try again.
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo === Creating virtual environment .venv ===
  python -m venv .venv
)

echo === Installing libraries ===
".venv\Scripts\python.exe" -m pip install -r requirements.txt

echo.
echo === Running tests ===
".venv\Scripts\python.exe" -m pytest

echo.
echo === Starting server on http://127.0.0.1:8000/docs ===
echo (Close this window to stop the server)
start "" cmd /c "timeout /t 5 >nul & start http://127.0.0.1:8000/docs"
".venv\Scripts\python.exe" -m uvicorn app.main:app --reload
pause
