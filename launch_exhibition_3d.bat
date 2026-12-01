@echo off
REM FPS:PW 3D - Exhibition: the 3D-only version. Title, pick two wrestlers with live 3D models, play.
cd /d "%~dp0"
".venv\Scripts\python.exe" src\exhibition3d.py %*
if errorlevel 1 pause
