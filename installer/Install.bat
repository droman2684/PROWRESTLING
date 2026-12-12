@echo off
rem WRC14.6: installs Empire Sports Pro Wrestling for this Windows user (no admin rights needed).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
if errorlevel 1 (echo. & echo Install failed. & pause & exit /b 1)
echo.
echo Done. Start it from the Start menu or the desktop shortcut.
pause
