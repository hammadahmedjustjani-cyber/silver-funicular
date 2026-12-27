@echo off
rem  Registers (or removes) the silent Task Scheduler entry.
cd /d "%~dp0"
if /i "%~1"=="remove" (
  python -c "import sys;sys.path.insert(0,'.');from zyoon import autostart;print(autostart.remove())"
) else (
  python -c "import sys;sys.path.insert(0,'.');from zyoon import autostart;print(autostart.install())"
)
pause
