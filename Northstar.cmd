@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist "backend\northstar\db.py" exit /b 1
where python >nul 2>&1 || goto missing
if /I "%~1"=="offline" goto offline
if exist "%~dp0pgsql\bin\pg_ctl.exe" (
 set "PATH=%~dp0pgsql\bin;%PATH%"
 goto found
)
where pg_ctl >nul 2>&1 && goto found
for %%V in (18 17 16) do if exist "%ProgramFiles%\PostgreSQL\%%V\bin\pg_ctl.exe" (
 set "PATH=%ProgramFiles%\PostgreSQL\%%V\bin;%PATH%"
 goto found
)
echo PostgreSQL is missing. Download the PostgreSQL 18.7 Windows x64 binaries ZIP from:
echo https://www.enterprisedb.com/download-postgresql-binaries
echo Extract it here so this file exists: "%~dp0pgsql\bin\pg_ctl.exe"
echo Then run Northstar.cmd again.
goto fail
:found
echo Northstar v1.0 - PostgreSQL detected
pg_ctl --version || goto fail
if not exist .venv\Scripts\python.exe python -m venv .venv
if errorlevel 1 goto fail
set "PY=.venv\Scripts\python.exe"
if not exist .local mkdir .local
if exist .local\resolved.txt goto locked
"%PY%" -m pip install -r requirements.txt || goto fail
goto checks
:locked
"%PY%" -m pip install -r .local\resolved.txt || goto fail
:checks
"%PY%" -m pip check || goto fail
"%PY%" -m unittest discover -s tests -v || goto fail
echo Testing PostgreSQL and recovery. Progress is recorded in .local\verification.log
"%PY%" -u launch.py verify > .local\verification.log 2>&1
if errorlevel 1 goto report
type .local\verification.log
"%PY%" -m pip freeze > .local\resolved.txt
if /I "%~1"=="verify" exit /b 0
if /I "%~1"=="add-account" (
 "%PY%" launch.py add-account || goto fail
 exit /b 0
)
echo Northstar v1.0 - Private profile setup
"%PY%" launch.py start || goto fail
exit /b 0
:report
type .local\verification.log
goto fail
:offline
python -m unittest discover -s tests -v
exit /b %errorlevel%
:missing
echo Install Python and PostgreSQL server tools and add their directories to PATH.
:fail
echo Northstar setup stopped. Review the error above.
pause
exit /b 1
