@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=%~dp0..\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
 echo Northstar Python environment missing. Check that this folder is inside Northstar-Platform.
 goto fail
)
if not exist ".local" mkdir ".local"
echo Checking Phase 1 without starting or replacing Northstar...
"%PY%" -m unittest discover -s tests -v
if errorlevel 1 goto fail
echo Python tests passed.
where node.exe >nul 2>&1
if errorlevel 1 (
 echo JavaScript checks skipped because Node.js is unavailable.
 goto done
)
for %%F in (tests\*.cjs) do (
 node.exe "%%F"
 if errorlevel 1 goto fail
)
echo JavaScript tests passed.
:done
echo Checks complete. Your running board has not been replaced.
pause
exit /b 0
:fail
echo Checks incomplete. Share the error name and final test summary only.
pause
exit /b 1
