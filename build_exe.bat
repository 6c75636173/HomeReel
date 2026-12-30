@echo off
cd /d "%~dp0"
python -m pip install -q -r requirements.txt pyinstaller
python -m PyInstaller --noconsole --onedir --name HomeReel --icon static\icon.ico --add-data "static;static" --collect-all guessit --collect-all babelfish --collect-all rebulk HomeReel.pyw
echo.
echo HomeReel.exe est dans dist\HomeReel.
pause
