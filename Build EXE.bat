@echo off
rem  Builds a single-file Zyoon.exe (no Python needed on the target PC).
cd /d "%~dp0"
python -m pip install --upgrade pyinstaller || goto :err
python -m PyInstaller --noconfirm --clean --onefile --name Zyoon ^
  --icon "zyoon\ui\assets\zyoon.ico" ^
  --add-data "zyoon\ui;zyoon\ui" ^
  --hidden-import zyoon.tray --hidden-import zyoon.autostart ^
  app.py || goto :err
echo.
echo Built: dist\Zyoon.exe
pause
exit /b 0
:err
echo Build failed — see the messages above.
pause
exit /b 1
