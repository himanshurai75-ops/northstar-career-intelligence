# Northstar v1.0 | Northstar Career Intelligence

Phase 2 for local Windows use. The account editor is available at http://127.0.0.1:8102/ after restart. Hiring signals, Company jobs, Overview and profile management are available after startup. Employer scans run while Northstar is open. See docs/SOURCE_CONNECTORS.md for source scope, scoring and limitations.

Stop the previous console with Ctrl+C and wait for shutdown. Start Northstar.cmd as your standard Windows user. Choose a username and enter a password of 15 to 128 characters twice in the terminal. Typing is hidden. Sign in at the root URL. Use commas between skills and locations. The first account uses the private local seed if present. Fresh source archives omit personal data and prompt for a name. Keep your password safe. No reset service is configured.

## Installed copy

The chosen folder is C:\workspace\Northstar-Platform. The launchers now use their own folder. For a dependency-free check, run .\Northstar.cmd offline in PowerShell. This tests Python logic only.

## First run

1. Use a standard Windows account with a private, writable folder on C:. Extract this ZIP directly into a **new** C:\workspace\Northstar-Platform directory. Never merge with an existing folder. README.md and Northstar.cmd should sit directly under that path.
2. Install [Python](https://www.python.org/downloads/windows/) (3.12 or 3.13 recommended), [Git](https://git-scm.com/download/win) and [PostgreSQL](https://www.postgresql.org/download/windows/) 18.7 server binaries with command-line tools. Ensure python, git, initdb, postgres, pg_ctl, pg_dump and pg_restore are on PATH. Use one PostgreSQL version throughout. No existing database credentials or Windows service are needed.
3. Skip this step if .git already exists. For a fresh ZIP extraction, run RestoreGit.cmd once to import the included local history. This leaves working files intact. Check git status. An empty status means the source matches the checkpoint.
4. Double-click Northstar.cmd. Internet access is needed for Python dependencies. Allow several minutes for setup. It creates .venv and a separate disposable PostgreSQL cluster, tests the migration and recovery, and starts the development database only after checks pass. For verification alone run ` .\Northstar.cmd verify ` in PowerShell.
5. Once Uvicorn reports startup, open [API documentation](http://127.0.0.1:8102/docs) and [readiness](http://127.0.0.1:8102/ready). Stop with Ctrl+C and allow shutdown to finish. For problems see docs/DEPLOYMENT.md.

The first successful run saves dependency versions locally. No universal lockfile has been validated. Treat .local as private. Each verification retains a new synthetic cluster for troubleshooting and consumes disk space. Do not use real candidate data in this milestone.

## Private source control

Use the intended personal GitHub account. From the restored repository, run the following only after checking the owner and reviewing tracked files. Requires GitHub CLI. Stop if the repository exists or any command fails.

```powershell
gh auth login
gh auth setup-git
$owner = gh api user --jq .login
if ($LASTEXITCODE -ne 0 -or !$owner) { throw 'Check login' }
$repo = "$owner/northstar-career-intelligence"
git ls-files
gh repo create $repo --private --source . --remote origin
if ($LASTEXITCODE -ne 0) { throw 'Repository creation failed' }
$visibility = gh repo view $repo --json visibility --jq .visibility
if ($visibility -ne 'PRIVATE') { throw 'Check visibility' }
git push -u origin main
if ($LASTEXITCODE -ne 0) { throw 'Push failed' }
git ls-remote origin refs/heads/main
git rev-parse HEAD
```

Compare both hashes, then clone to a new temporary directory and follow docs/TESTING.md. The original personalised prompt stays outside Git.

## Portable PostgreSQL on Windows

For local setup, extract the PostgreSQL 18.7 Windows x64 binaries ZIP from [EDB](https://www.enterprisedb.com/download-postgresql-binaries) into the project root. Confirm pgsql\bin\pg_ctl.exe is present. Keep the complete pgsql folder together. Northstar.cmd checks this location first and adds it to the launch process only. Internet access for Python packages is still required on first run.

## Applications

Open Applications after restarting Northstar.cmd. Choose Mark already applied and save, or prepare a new record. Enter the correct title and employer, paste the JD, then choose Executive, ATS or Compact. Review and edit the generated documents, tick the desired attachments and save. Use the download links for a portal upload or open the unsent email draft in your mail client. The LinkedIn search only opens a people search. Add a verified contact manually. No applications or messages are sent automatically.
