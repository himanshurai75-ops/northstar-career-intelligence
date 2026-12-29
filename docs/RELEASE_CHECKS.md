# Northstar v1.0 release checks

The cloud task and the Windows service are separate deployments. Publishing code does not change a running process. Do not put private task prompts, evidence files, workbook identifiers, cookies or database dumps in source control.

## Before deploying

- Use the project environment with dependencies from requirements.txt and Node.js. Run  python -m unittest discover -s tests  and each tests/*.cjs file with Node.
- Run python tools/bundle_ui.py after editing board or sidebar assets. Confirm that a second build leaves the bundle unchanged.
- Back up the private database and verify a restore in isolation. Check migration 006 before applying 007 and 008. Confirm row security and use the runtime role for the worker.
- Keep automatic paid runs disabled. If a local actor is enabled separately, require a verified free account and account ceiling no higher than the remaining plan allowance policy. The internal monthly cap is USD 4 with a USD 1 buffer.

## Cutover

1. Stop the existing Windows launcher through its normal shutdown path and start Northstar.cmd. Preserve the private data directory. Avoid concurrent launchers.
2. Check /health and /ready. An anonymous request to /api/v1/board and /api/v1/sheets/activity should require sign-in. A 404 means the old service is still running.
3. Sign in and compare Activity to the paired sheet. Distinguish imported events, on-demand checks and reported agent runs. Verify new timestamps after a second slot. Use a single signed-in browser profile.
4. For the optional database worker, follow backend/northstar/worker/README.md. Use a single scheduler and one publisher per destination. Retry a failed slot with the original slot ID.
5. Verify that closed, applied, stale, duplicate and unconfirmed jobs do not appear as verified opportunities. Employer feed presence alone cannot prove that the application form works.
6. Confirm a qualifying alert in Sent and the recipient inbox and verify duplicate suppression on the following slot. Check the scheduled chat result separately from device delivery. Do not send sample messages to third parties.
7. Reconcile two consecutive runs with Gmail intake, saved workbook counts and agent events. Document source failures and any unsaved work before declaring the deployment ready.

## Recovery

If startup or isolation checks fail, stop the new service, preserve logs privately and restore the previous application and matching database backup. Do not downgrade a live database to discard worker history. Reconcile interrupted slots before re-enabling a publisher.
