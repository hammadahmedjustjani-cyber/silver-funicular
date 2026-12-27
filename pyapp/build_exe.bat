@echo off
setlocal
cd /d "%~dp0"

REM ==========================================================================
REM  Zyon PC Optimizer - single file EXE
REM  PyInstaller + a UAC manifest, so Windows shows the normal elevation prompt
REM  once. Nobody has to right-click "Run as administrator".
REM ==========================================================================

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.10+ is required: https://www.python.org/downloads/windows/
    pause
    exit /b 1
)

python -m pip install --user --upgrade pyinstaller
if errorlevel 1 goto :fail

python -m PyInstaller ^
    --noconfirm --clean --onefile --windowed --uac-admin ^
    --name ZyonPCOptimizer ^
    --icon "..\app\assets\zyoon.ico" ^
    --add-data "web;web" ^
    --add-data "ps;ps" ^
    --hidden-import pystray._win32 ^
    --hidden-import PIL._tkinter_finder ^
    main.py
if errorlevel 1 goto :fail

echo.
echo Built: %CD%\dist\ZyonPCOptimizer.exe
echo Copy it next to nothing else - it is a single file.
pause
exit /b 0

:fail
echo.
echo Build failed. Read the messages above.
pause
exit /b 1
