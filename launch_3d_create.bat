@echo off
setlocal
cd /d "%~dp0"
rem Create-a-Legend 3D: edit how legends look in the 3D game. Saved to appearance3d.json.
if exist "%~dp0.venv\Scripts\python.exe" (
    "%~dp0.venv\Scripts\python.exe" "%~dp0src\create3d.py" %*
) else (
    python "%~dp0src\create3d.py" %*
)
if errorlevel 1 pause
