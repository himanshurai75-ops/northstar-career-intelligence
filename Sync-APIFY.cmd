@echo off
setlocal
cd /d "C:\workspace\Northstar-Platform" || (echo Northstar folder missing & pause & exit /b 1)
echo Checking Northstar and Google Sheets...
".venv\Scripts\python.exe" -u sync_apify.py > ".local\apify-sync.log" 2>&1
set "result=%errorlevel%"
type ".local\apify-sync.log"
if not "%result%"=="0" echo Sync failed. Check Northstar Analytics for the connection status.
pause
exit /b %result%
