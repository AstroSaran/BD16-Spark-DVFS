@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import pyspark" >nul 2>&1
if errorlevel 1 (
  echo PySpark is not installed in this Python environment.
  echo See README.md for Spark setup, or open BD16_Live.html for browser execution.
  pause
  exit /b 1
)
if not exist "run\selection.json" (
  "%PY%" -S install_model.py
  if errorlevel 1 goto failed
)
"%PY%" serve.py --spark --open --port 0
if errorlevel 1 goto failed
exit /b 0
:failed
echo See README.md for the Spark requirements.
pause
exit /b 1
