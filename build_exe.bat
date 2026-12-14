@echo off
cd /d "%~dp0"
py -m pip install pyinstaller hidapi || goto :fail
py -m PyInstaller --onefile --windowed --name HallMouseInput --icon logo.ico --add-data "logo.png;." --add-data "ajazz\ak680max_layout.json;ajazz" HallMouseInput.py || goto :fail
echo Done: dist\HallMouseInput.exe
pause
exit /b
:fail
echo Build failed, see the message above.
pause
