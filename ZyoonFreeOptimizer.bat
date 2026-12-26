@echo off
rem ===========================================================================
rem  ZYOON Free Optimizer - portable launcher (no EXE needed)
rem
rem  Double click this file to start the app straight from this folder.
rem  It asks for administrator rights (needed for the deepest cleaning) and
rem  then opens the animated interface with mshta.exe, which ships with every
rem  copy of Windows.
rem ===========================================================================
setlocal EnableExtensions
title ZYOON Free Optimizer
cd /d "%~dp0"

set "HTA=%~dp0app\ZyoonOptimizer.hta"

if not exist "%HTA%" (
    echo.
    echo  [!] app\ZyoonOptimizer.hta was not found next to this file.
    echo      Keep the whole folder together and try again.
    echo.
    pause
    exit /b 1
)

rem ---- already elevated? -------------------------------------------------
net session >nul 2>&1
if not errorlevel 1 goto run

echo  Requesting administrator rights...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs" >nul 2>&1
if errorlevel 1 (
    echo  [!] Elevation was cancelled - starting in limited mode instead.
    goto run
)
exit /b 0

:run
start "" mshta.exe "%HTA%"
exit /b 0
