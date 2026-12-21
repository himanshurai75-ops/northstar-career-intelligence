# Northstar v1.0 | Phase 1
The approved design separates a React client, FastAPI service, Python worker and PostgreSQL. Only the API probes and database foundation are present. The native launcher owns a dedicated local PostgreSQL cluster. Its bootstrap owner runs Alembic and the application receives runtime credentials. No containers, external connections to job sources, or scheduled processes are configured. See the separately approved architecture for later phases.

## Northstar v1.0 Phase 2

Phase 2 includes a small same-origin HTML form served by FastAPI for account setup and profile validation. The React dashboard is still planned for Phase 3.

## Company discovery

The company discovery process runs alongside the API under Northstar.cmd. Public data is cached in a local JSON snapshot in this single-host version. Personal scores are computed on demand, not stored in that cache. Private shortlists use the existing PostgreSQL leads table.
