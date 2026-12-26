@echo off
rem ===========================================================================
rem  ZYOON Free Optimizer - rebuild the EXE on Windows
rem
rem  The shipped release\ZyoonFreeOptimizer.exe is already built, so you only
rem  need this if you changed something in app\ and want a fresh EXE.
rem
rem  Needs: python3 (https://python.org) and zig on PATH (`pip install ziglang`).
rem  Linux/macOS users: use build-exe.sh instead.
rem ===========================================================================
setlocal EnableExtensions
cd /d "%~dp0"

where python >nul 2>&1
if errorlevel 1 (
    echo  [!] python was not found on PATH.
    echo      Install it from https://www.python.org/downloads/ and tick
    echo      "Add python.exe to PATH", then run this file again.
    goto end
)

where zig >nul 2>&1
if errorlevel 1 (
    echo  [!] zig was not found on PATH.
    echo      Run:  pip install ziglang
    echo      then open a new terminal and try again.
    echo.
    echo      You do not actually need to rebuild: release\ZyoonFreeOptimizer.exe
    echo      is already built and ready to run. You can also start the app
    echo      without any EXE by double clicking ZyoonFreeOptimizer.bat.
    goto end
)

echo [1/4] rendering icons + logo
python tools\gen_icon.py || goto fail
echo [2/4] packing app\ into launcher\payload.h
python tools\gen_payload.py || goto fail
echo [3/4] compiling resources
zig rc /fo launcher\app.res launcher\app.rc || goto fail
if not exist release mkdir release
echo [4/4] linking
zig cc -target x86_64-windows-gnu -O2 -s -Wl,--subsystem,windows -o release\ZyoonFreeOptimizer.exe launcher\launcher.c launcher\app.res || goto fail

echo.
echo  Built release\ZyoonFreeOptimizer.exe
goto end

:fail
echo.
echo  [!] Build failed - see the messages above.

:end
echo.
pause
exit /b 0
