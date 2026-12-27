@echo off
rem ---------------------------------------------------------------------------
rem  Zyoon diagnostic report:  double-click this file, wait ~1 minute, then send
rem  the Notepad window that opens (it is also saved on your Desktop).
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"
set "REPORT=%USERPROFILE%\Desktop\Zyoon-report.txt"
set "LOGS=%LOCALAPPDATA%\Zyoon\logs"

echo Zyoon diagnostic report > "%REPORT%"
echo date: %DATE% %TIME% >> "%REPORT%"
echo folder: %CD% >> "%REPORT%"
echo. >> "%REPORT%"
echo ===================== files ===================== >> "%REPORT%"
dir /b *.exe >> "%REPORT%" 2>&1
echo. >> "%REPORT%"

set "ZYOON_SILENT_DIALOGS=1"
if exist "Zyoon-debug.exe" (
  echo ===================== selftest ===================== >> "%REPORT%"
  "Zyoon-debug.exe" --selftest >> "%REPORT%" 2>&1
  echo. >> "%REPORT%"
  echo ===================== connection report ===================== >> "%REPORT%"
  "Zyoon-debug.exe" --diag >> "%REPORT%" 2>&1
) else (
  echo Zyoon-debug.exe not found next to this file. >> "%REPORT%"
)

echo. >> "%REPORT%"
echo ===================== startup.log ===================== >> "%REPORT%"
type "%LOGS%\startup.log" >> "%REPORT%" 2>nul
echo. >> "%REPORT%"
echo ===================== crash.log ===================== >> "%REPORT%"
type "%LOGS%\crash.log" >> "%REPORT%" 2>nul
echo. >> "%REPORT%"
echo ===================== smart-screen / zone ===================== >> "%REPORT%"
powershell -NoProfile -Command "Get-Item -LiteralPath 'Zyoon.exe' -ErrorAction SilentlyContinue | Select-Object Name,Length,LastWriteTime | Format-List; Get-Content -LiteralPath 'Zyoon.exe' -Stream Zone.Identifier -ErrorAction SilentlyContinue" >> "%REPORT%" 2>&1

echo Report written to "%REPORT%"
start notepad "%REPORT%"
endlocal
