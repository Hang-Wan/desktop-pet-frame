@echo off
rem ==== Desktop Pet launcher (double-click to run) ====
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" main.py
    exit /b 0
)
where pythonw >nul 2>nul
if %errorlevel%==0 (
    start "" pythonw main.py
    exit /b 0
)
echo Python not found. Please install Python 3.10+ and add to PATH.
pause
