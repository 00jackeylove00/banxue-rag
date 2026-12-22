@echo off
setlocal
cd /d "%~dp0"
set "PY=%CD%\.venv\Scripts\python.exe"
if exist "%PY%" goto checkenv
py -3.11 -m venv .venv || python -m venv .venv || goto failed
:install
"%PY%" -m pip install -r requirements.txt || goto failed
goto frontend
:checkenv
"%PY%" -c "import numpy, fastapi, uvicorn, langgraph.graph" || goto install
goto frontend
:frontend
if exist dist\index.html goto serve
if not exist node_modules\vite\bin\vite.js (
  call npm install --no-fund --no-audit || goto failed
)
"%PY%" build.py || goto failed
:serve
if not defined BANXUE_PORT set "BANXUE_PORT=8627"
echo Open http://127.0.0.1:%BANXUE_PORT% when Uvicorn is ready.
"%PY%" server.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup failed. See README.md for manual installation.
pause
exit /b 1
