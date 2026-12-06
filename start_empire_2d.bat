@echo off
setlocal
if exist "C:\Users\droma\AppData\Local\EmpireSportsWrestling2D\EmpireSportsWrestling2D.exe" (
    start "" /D "C:\Users\droma\AppData\Local\EmpireSportsWrestling2D" "C:\Users\droma\AppData\Local\EmpireSportsWrestling2D\EmpireSportsWrestling2D.exe" %*
    exit /b 0
)
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    start "" ".venv\Scripts\pythonw.exe" "src\exhibition_2d.py" %*
    exit /b 0
)
echo Could not find EmpireSportsWrestling2D.exe or .venv\Scripts\python.exe
pause
