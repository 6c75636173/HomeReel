@echo off
cd /d "%~dp0"
python -m pip install -q -r requirements.txt pyinstaller
python -m PyInstaller --onefile --name HomeReel --add-data "static;static" --collect-all guessit --collect-all babelfish --collect-all rebulk app.py
echo.
echo HomeReel.exe est dans le dossier dist. Place config.json a cote de l'exe.
pause
