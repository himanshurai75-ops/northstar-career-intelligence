@echo off
setlocal
cd /d "%~dp0" || exit /b 1
echo Northstar v1.0 - Updating raw tabs in your connected Google Sheet
echo Keep Northstar open until the update finishes.
".venv\Scripts\python.exe" sync_raw.py sync
if errorlevel 1 echo Sync could not finish. Check the message above.
pause
