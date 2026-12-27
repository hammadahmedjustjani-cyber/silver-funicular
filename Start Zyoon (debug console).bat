@echo off
rem  Debug launcher — keeps the console open so you can read the log.
cd /d "%~dp0"
set PYTHONUNBUFFERED=1
python "%~dp0app.py" --port 8090 %*
echo.
echo Zyoon exited. Press any key to close.
pause >nul
