@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\pythonw.exe" (
  echo Missing Northstar Python installation.
  pause
  exit /b 1
)
start "Northstar Apify" ".venv\Scripts\pythonw.exe" -m backend.northstar.apify_desktop
