@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0FrontPageSportsProWrestling.exe" (
    start "" "%~dp0FrontPageSportsProWrestling.exe"
    exit /b 0
)
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\main.py"
) else (
    python "%~dp0src\main.py"
)
if errorlevel 1 (
    echo.
    echo Game exited with an error. Check crash_report.log if present.
    pause
)
