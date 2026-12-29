# Northstar v1.0 worker

## How a run works

The supervisor creates a unique task for each tenant, profile and scheduled instant. A worker can resume that same task after a failure. The route covers profile (01), strategy (02), discovery (04), verification (05), matching (06), board (13) and quality (15). A completed task can have zero verified jobs.

Use the runtime database role ns_runtime and migrations through 008. Supply credentials using the deployment secret store and the normal PostgreSQL environment. Mount private profile evidence under .local/profile-intelligence using the profile UUID in hexadecimal as the JSON filename. Do not commit evidence, credentials, mail or caches. The service needs the shared ATS and intake caches refreshed by their separate producers. Trusted connectors can also call process with public batches and verification checks. With no usable inputs, discovery defers rather than reporting a successful empty search.

Run from the repository root with the project interpreter.

```text
python -m backend.northstar.worker.orchestrator --tenant TENANT_UUID --profile PROFILE_UUID --slot 2026-12-28T07:00:00+05:30
```

Pass the intended slot with a timezone, including on retry. Never substitute the current time when retrying. JSON output includes the run ID, state and agent. Exit 0 means done. Exit 75 means retry the same slot at or after retry_at. Exit 1 requires inspection of the blocked stage or runtime error. The supervisor limits attempts per stage. A ten-minute lease permits recovery from a crashed worker. This entry point disables new Apify calls.

## Deployment boundaries

The CLI is a single invocation. Provision a persistent PostgreSQL service and a scheduler before running in a hosted environment. The separate ChatGPT task uses cloud connectors and Agent Review in Google Sheets. It does not execute this CLI or synchronize PostgreSQL. Do not schedule two independent publishers for the same destination. Verify both an execution record and the destination before declaring a successful publication.

## Checks

Use tests/profile_agent_check.py against a disposable test cluster. It checks the full route, cross-tenant isolation, replay, future slots, transient retry delays and absence of Apify calls. Run the board and quality unit tests and node tests/board_preview.cjs separately.
