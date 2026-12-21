# Northstar v1.0 | Verification
From the repository root run python -m unittest discover -s tests -v and python -m compileall -q backend tests launch.py verify.py. These require only Python and test mocked connections.

For a fresh clone outside the designated launcher path use a standard Windows account and the prerequisites in README.md. Stop at any failure.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe launch.py verify
```

Require a zero exit and live verification success. This runs rollback/reapply, two-way isolation, context reset, backup and full row comparison, restored readiness and stopped-server tests. It never points to an existing service. Record output and resolved versions before release.

## Northstar v1.0 Phase 2

Run Northstar.cmd verify. phase2_checks.py provisions synthetic users inside the restored disposable database and exercises the account routes. No real user credentials are needed.

## Company discovery

With the launcher running, inspect Company jobs > Source status after the initial scan. Inspect the board URL, posted date, first observation and score evidence. A failed source must never count as active. Test the local RSS reader with authorised files only.

## Northstar v1.0 | Employer expansion and alert review

Run the Python unit suite in the project virtual environment. The tests cover Workable, supported direct-link formats, duplicate email events, unsupported hosts, XML restrictions and original-account binding. Run the launcher for cross-account checks using disposable PostgreSQL. Never test feed URLs with real private credentials in fixtures.

## Northstar v1.0 | Applications

Run the Python unit suite, node tests/focus.cjs and Northstar.cmd verify. Check for PASS application recorded, duplicate application blocked, foreign attachment denied, letter attached and unsent with both attachments. Manually test a draft with a pasted JD before sending anything externally.
