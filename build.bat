@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python -m PyInstaller --noconfirm --clean --onefile --windowed --name "剧本杀便签" --paths src --collect-all winsdk src\app.py
if errorlevel 1 exit /b 1
echo Build complete: dist\剧本杀便签.exe
pause
