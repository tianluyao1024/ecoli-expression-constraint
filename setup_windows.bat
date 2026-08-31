@echo off
setlocal
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 exit /b 1
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python 11_scripts\16_check_environment.py
echo.
echo Environment ready. Run run_all.bat to reproduce the project.
