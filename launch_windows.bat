@echo off
REM FORGE - Windows 10/11 launcher. Arguments are forwarded to main.py.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo No virtual environment found in "%CD%".
    echo Run setup_windows.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" main.py %*
set EXITCODE=%errorlevel%
if not "%EXITCODE%"=="0" (
    echo.
    echo FORGE exited with code %EXITCODE%.
    pause
)
endlocal & exit /b %EXITCODE%
