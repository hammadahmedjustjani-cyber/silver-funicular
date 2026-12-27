@echo off
rem ─────────────────────────────────────────────────────────────────────────
rem  Zyoon Optimizer — silent launcher (no console window, one UAC prompt)
rem ─────────────────────────────────────────────────────────────────────────
setlocal
cd /d "%~dp0"

set "PYW="
where pythonw.exe >nul 2>&1 && set "PYW=pythonw.exe"
if not defined PYW if exist "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" set "PYW=%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"
if not defined PYW (
  echo Python 3 was not found on this PC.
  echo.
  echo Install Python 3.10 or newer from https://python.org/downloads/windows
  echo and tick "Add python.exe to PATH" during setup, then run this file again.
  echo.
  pause
  exit /b 1
)

start "" "%PYW%" "%~dp0app.py"
exit /b 0
