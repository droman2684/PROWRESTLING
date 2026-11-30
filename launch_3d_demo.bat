@echo off
setlocal
cd /d "%~dp0"
rem Phase 1 real-time 3D spike (Esc quits, Q/E orbit camera, +/- zoom). The Classic game is launch_game.bat.
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\demo3d.py" %*
) else (
    python "%~dp0src\demo3d.py" %*
)
if errorlevel 1 pause
