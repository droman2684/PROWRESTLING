@echo off
setlocal
cd /d "%~dp0"
rem Playable 3D sim-style singles match (P1 vs CPU). Esc quits. Classic game: launch_game.bat
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\play3d.py" %*
) else (
    python "%~dp0src\play3d.py" %*
)
if errorlevel 1 pause
