@echo off
setlocal
cd /d "%~dp0"
if not exist "run\selection.json" (
    python -S install_model.py
    if errorlevel 1 goto failure
)
python -S serve.py --open --port 0
if errorlevel 1 goto failure
exit /b 0
:failure
echo The local server could not start. Use the packaged BD16_Offline.html for replay.
pause
exit /b 1
