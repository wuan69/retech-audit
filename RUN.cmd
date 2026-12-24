@echo off
setlocal
cd /d "%~dp0" || goto failed
set "PYTHONUTF8=1"
if not exist ".venv\Scripts\python.exe" (
    py -3.13 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m scripts.launcher
if errorlevel 1 goto failed
exit /b 0
:failed
echo Khong the khoi dong. Kiem tra Python 3.13 va loi phia tren.
pause
exit /b 1
