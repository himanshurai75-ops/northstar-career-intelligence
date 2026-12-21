@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "..\.venv\Scripts\python.exe" (
 echo Open this file from the Northstar repository inside Northstar-Platform.
 pause
 exit /b 1
)
echo Save your work and close Northstar browser tabs before updating.
"..\.venv\Scripts\python.exe" -I -B "phase1_update.py"
if errorlevel 1 echo Update incomplete. Share the error message before retrying.
pause
