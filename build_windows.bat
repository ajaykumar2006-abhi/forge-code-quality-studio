@echo off
REM FORGE - build a standalone Windows executable with PyInstaller.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo No virtual environment found. Run setup_windows.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m pip install "pyinstaller>=6.6"
if errorlevel 1 goto :fail
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
".venv\Scripts\python.exe" -m PyInstaller --noconfirm forge.spec
if errorlevel 1 goto :fail
echo.
echo Build complete: dist\FORGE\FORGE.exe
echo Target projects still need their own Python environment for pytest.
pause
exit /b 0
:fail
echo.
echo Build failed. Review the PyInstaller output above.
pause
exit /b 1
