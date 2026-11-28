@echo off
setlocal
cd /d "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv || exit /b 1
)
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || exit /b 1
start "" ".venv\Scripts\pythonw.exe" -m app.server
echo Starting PPT Video Speech (standalone) at http://127.0.0.1:8768
endlocal
