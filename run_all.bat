@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" run_all.py %*
) else (
  python run_all.py %*
)
if errorlevel 1 (
  echo.
  echo Reproduction stopped because a step failed. Read 12_logs\reproduction_console.log.
  exit /b 1
)
echo.
echo Reproduction completed.
