@echo off
REM FPS:PW 3D - WWF Heavyweight Championship Title Ladder Mode
cd /d "%~dp0"
".venv\Scripts\python.exe" src\exhibition3d.py --ladder %*
if errorlevel 1 pause
