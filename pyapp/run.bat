@echo off
setlocal
cd /d "%~dp0"

echo Zyon PC Optimizer - Python build
echo ---------------------------------

where python >nul 2>nul
if errorlevel 1 (
    echo Python 3.10+ is required. Install it from python.org and run this file again.
    pause
    exit /b 1
)

python -c "import webview, psutil, pystray, PIL" 2>nul
if errorlevel 1 (
    echo Installing the four dependencies ^(pywebview, psutil, pystray, Pillow^)...
    python -m pip install --user -r requirements.txt
    if errorlevel 1 (
        echo Could not install the dependencies. Run:  python -m pip install -r requirements.txt
        pause
        exit /b 1
    )
)

python main.py %*
if errorlevel 1 pause
