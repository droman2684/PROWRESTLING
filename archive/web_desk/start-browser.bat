@echo off
setlocal
cd /d "%~dp0"
title Empire Sports Pro Wrestling (PC Front Office)

if not exist ".venv\Scripts\python.exe" (
  echo Python virtual environment not found at .venv\Scripts\python.exe
  pause
  exit /b 1
)

".venv\Scripts\python.exe" src\web_app.py
if errorlevel 1 (
  echo.
  echo Something went wrong - see the error above.
  pause
)
