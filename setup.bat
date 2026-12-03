@echo off
REM FORGE - create a virtual environment and install dependencies.
REM Works from any directory, including paths with spaces or Unicode characters,
REM and does not require administrator rights.
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (set PYTHON=py -3) else (set PYTHON=python)
%PYTHON% --version >nul 2>nul
if errorlevel 1 (
    echo Python 3.11+ was not found. Install it from https://www.python.org/downloads/
    echo Tick "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)
%PYTHON% -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)"
if errorlevel 1 (
    echo Python 3.11 or newer is required. Found:
    %PYTHON% --version
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
    %PYTHON% -m venv .venv
    if errorlevel 1 goto :fail
) else (
    echo Reusing the existing .venv
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt
if errorlevel 1 goto :fail
echo.
echo Setup complete. Start FORGE with run.bat, run checks with test.bat.
pause
exit /b 0
:fail
echo.
echo Setup failed. Check your internet connection and Python installation.
pause
exit /b 1
