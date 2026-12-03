@echo off
REM FORGE - run the full test suite, coverage and lint on Windows.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo No virtual environment found. Run setup_windows.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m coverage run -m pytest -q
if errorlevel 1 goto :fail
".venv\Scripts\python.exe" -m coverage report --show-missing
".venv\Scripts\python.exe" -m ruff check src tests tools main.py
if errorlevel 1 goto :fail
echo.
echo All FORGE checks passed.
if /i not "%~1"=="/quiet" pause
exit /b 0
:fail
echo.
echo Checks failed. Review the output above.
if /i not "%~1"=="/quiet" pause
exit /b 1
