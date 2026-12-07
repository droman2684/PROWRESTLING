@echo off
setlocal
cd /d "%~dp0"
rem Official game: the 3D version (src\exhibition3d.py). The classic 2D launcher is in archive\launchers.
if exist "%~dp0dist\EmpireProWrestling\EmpireProWrestling.exe" (
    start "" "%~dp0dist\EmpireProWrestling\EmpireProWrestling.exe"
    exit /b 0
)
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\exhibition3d.py" %*
) else (
    python "%~dp0src\exhibition3d.py" %*
)
if errorlevel 1 (
    echo.
    echo Game exited with an error. Check crash_report.log if present.
    pause
)
