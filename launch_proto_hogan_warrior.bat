@echo off
REM Hogan vs Warrior prototype: a full SIM 3D match with the pre-rendered 3D characters.
REM Add --cpu to watch CPU vs CPU.
cd /d "%~dp0"
".venv\Scripts\python.exe" src\play3d.py --proto %*
