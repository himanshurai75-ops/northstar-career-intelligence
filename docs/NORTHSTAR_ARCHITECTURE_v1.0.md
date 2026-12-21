# Northstar v1.0 — Architecture proposal
**Northstar Career Intelligence** · 14 December 2026 · Awaiting architecture approval

**Decision requested** — Approve a local-first modular application with one PostgreSQL database, an independently deployable web interface and a Python backend that also runs background work. Keep all existing projects untouched. No cloud, payment collection, email delivery or paid API activation is included.

## A. What runs where

The browser loads the React interface and calls /api/v1 through the same origin. FastAPI owns permissions, candidate data, scoring rules and CRM transactions. A separate Python process runs schedules and claims work from PostgreSQL. Closing the browser does not stop discovery. Turning off the host does. On restart, coalesce missed scans into one catch-up run per source.

**Discovery flow** — An approved source adapter fetches listings, records the source and timestamps, normalises fields and compares identities. A verifier evaluates status. A matching task compares the resulting opportunity with a versioned candidate profile. The dashboard reads stored results and shows their evidence. A failed refresh retains the last good data and displays its age.

**Two distinct queues for the user** — Verified vacancies appear in the job list. Hiring signals retain their author, link and evidence in a separate view. A signal can link to a confirmed vacancy without changing the original record. Begin with a permitted Greenhouse board and manual signal entry. Add Lever, Ashby, Workable, SmartRecruiters, RSS and approved career pages one adapter at a time. Validate access and terms individually. Never bypass login, CAPTCHA or robots restrictions.

## B. Stack and rationale

| Component | Choice | Reason |
|---|---|---|
| Web | React, TypeScript, Vite, React Router | A private dashboard needs responsive filters and navigation. Static builds avoid operating a second application server for rendering. Revisit Next.js if public search pages become necessary. |
| API | Python, FastAPI, Pydantic, SQLAlchemy, psycopg | Typed inputs and a shared service layer for API and worker. |
| Storage | PostgreSQL and Alembic | Relational constraints, tenant policies, transactional changes and reproducible schema history. |
| Worker | Python, HTTPX, PostgreSQL task table | Scheduled work, bounded retries and recovery without a separate queue service. Use leased claims, unique task keys, retry backoff and a failed-task review list. |
| Packaging | Native Windows first, Docker Compose option | Development can begin with native PostgreSQL. Package web, API and worker independently for later deployment. |
| Quality | pytest, Ruff, mypy, Vitest, ESLint, Playwright | Cover rules, real database behaviour, browser journeys and builds. |

## C. Project layout

Root on the target computer — `C:\workspace\Northstar-Platform`. Private GitHub repository — `northstar-career-intelligence`.

| Path | Responsibility |
|---|---|
| apps/web/ | Shell, dashboard, opportunity details, profile, applications and contacts |
| backend/northstar/api/ | REST routes, sessions and request permissions |
| backend/northstar/domain/ | Profiles, opportunity identity, verification, scoring, CRM and entitlements |
| backend/northstar/connectors/ | Adapter contracts, source policies and parsers |
| backend/northstar/worker/ | Schedules, claims, retries and notifications |
| backend/migrations/ | Alembic revisions, database roles and tenant policies |
| tests/ | Sanitised fixtures, integration, isolation and browser tests |
| ops/ | Compose, Windows setup, backup and restore scripts |
| docs/ | ARCHITECTURE.md, DATA_MODEL.md, API_DOCUMENTATION.md, SOURCE_CONNECTORS.md, SECURITY.md, TESTING.md, BUILD_PROGRESS.md and DEPLOYMENT.md |
| Root files | README.md, .env.example, .gitignore, NORTHSTAR_MASTER_BUILD_PROMPT_v1.0.md and dependency lockfiles |

Keep real candidate information and the personalised master prompt outside Git history. Use a redacted template in the private repository. Preserve the original prompt separately for the owner.

## D. Database and decisions

Use UUID primary keys, UTC timestamps and Asia/Kolkata for the initial user's calendar. Store salary ranges with currency, period and original wording. Never compare unlike pay periods without explicit conversion.

| Scope | Tables and relationships |
|---|---|
| Identity | users, tenants, memberships, sessions. Unique membership per tenant and user. Start with one private tenant per candidate. |
| Candidate | profiles, profile_versions, preferences, scoring_policies. Each profile edit creates a revision and schedules recalculation. |
| Public catalogue | companies, sources, source_runs, opportunities, listings, verification_events. One opportunity has many listings. Unique source, board and external ID when supplied. |
| Private discovery | private_signals, signal_links, review_items. User submissions and contact details stay private. Only approved public vacancy data enters the shared catalogue. |
| Matching | matches and match_dimensions. Unique candidate revision, opportunity revision and scoring policy combination. Store evidence, gaps and unknowns. |
| Career management | saved_jobs, applications, stage_events, interviews, contacts, application_contacts, interactions, reminders. Update stage and append history in one transaction. |
| Operations | scheduled_tasks, task_runs, notification_outbox, audit_events, plans, entitlements, usage_counters. Unique dispatch key prevents duplicate reminders. |

Index active listings by status and publication time, candidate matches by profile and score, applications by tenant and stage, and reminders by tenant and due time. Use composite tenant and record references to prevent cross-tenant links.

### What counts as fresh and verified

Keep published_at, first_seen_at, last_verified_at and closed_at separate. Record original and application URLs, source ID, company, title, location and work arrangement. Preserve null publication dates. Prioritise the last 24 and 72 hours by publication. Count discoveries separately by first observation.

An explicit live listing at the authoritative source supports active status. Require closure evidence or an explicit expiry date for closed or expired status. A timeout or missing listing triggers rechecking. Proposed default for the verified dashboard count is a distinct active vacancy confirmed within 24 hours. Show stale records separately. Flag missing links, misleading claims, conflicting dates, duplicates and possible reposts independently of status.

Prefer stable source identity, then a canonical vacancy-specific URL with compatible metadata. Retain requisition parameters. Similar company, title and location create a review candidate. Different requisition IDs stay separate pending review. Preserve all source references and application history.

### Matching that can be audited

Start with the editable Himanshu Rai profile from section 5 of the master prompt, including 25+ years overall, 17+ leadership years, healthcare and operations priorities, preferred locations and ₹25–40 LPA. Load privately after sign-in. Never infer P&L ownership.

| Dimension | Weight |
|---|---:|
| Role and seniority | 20% |
| Function | 20% |
| Industry | 15% |
| Experience | 15% |
| Location and arrangement | 10% |
| Compensation | 10% |
| Skills | 10% |

Use documented rules and an editable synonym dictionary. Score each assessed dimension from 0 to 100. Divide weighted points by assessed weight and show coverage beside the result. Explicit mismatches count. Missing evidence is marked unknown. With no evidence return unscored. Example — 72 points from 90 assessable points gives 80/100 at 90% coverage when pay is absent. Proposed high-match threshold is 80 with at least 70% coverage and assessed role and function. Highlight mandatory qualification gaps separately. Explain strengths, gaps, questions and next action. No LLM is required.

## E. Development phases and acceptance gates

| Phase | Evidence needed to finish |
|---|---|
| 1. Environment and schema | Verify target, establish private Git history, migrate an empty database, test isolation and restore a backup. |
| 2. Backend | Sign in, edit a private profile, persist preferences and reject unauthorised access. |
| 3. Interface | Responsive navy, warm white, slate and teal shell. Show real counts, empty states, filters and drill-downs. |
| 4. Intelligence | Verify a permitted live source separately from fixture tests. Replay without duplicates, test stale and closed jobs, explain scores and rescore after edits. |
| 5. Career management | Exercise all 11 application stages in table and Kanban, contacts, reminders, saved jobs, history and CSV exports. |
| 6. Automation | Test browser-closed scans, restart recovery, failures, digests and duplicate prevention. Verify delivery separately with approval. |
| 7. SaaS controls | Test admin boundaries, usage limits, entitlements and auditing across two tenants. Billing remains disabled. |
| 8. Release readiness | Run regression, performance, security, accessibility, responsive layout, build and recovery checks. Obtain separate deployment approval. |

At every module, inspect affected code, checkpoint, test, document outcomes and commit working changes. Record failures and skipped tests. Keep the private GitHub repository as the source of truth for code.

## F. Environment and dependencies

The available Windows session reported Git 2.56.0, Python 3.14.7, Node 24.20.0, npm 11.19.0 and WSL 3.0.5. It exposed C: and Temp only. WSL distribution and service checks were denied. Docker, psql, gh and uv were absent from PATH. This does not establish what is installed on the target PC.

Run this read-only PowerShell check on the target Windows computer if the development session cannot see C:.

```powershell
Get-PSDrive -PSProvider FileSystem
Test-Path -LiteralPath 'C:\'
Test-Path -LiteralPath 'C:\workspace\Northstar-Platform'
foreach ($name in 'git','python','node','npm','psql','pg_dump','pg_restore','docker','gh') {
  $tool = Get-Command $name -ErrorAction SilentlyContinue
  if ($tool) { & $name --version } else { Write-Output "$name unavailable on PATH" }
}
if (Get-Command docker -ErrorAction SilentlyContinue) { docker compose version }
if (Get-Command gh -ErrorAction SilentlyContinue) { gh auth status }
```

Required for the proposed native route — Git, Python with venv and pip, Node with npm, PostgreSQL server and client utilities, and an authenticated GitHub account for private sync. Use GitHub CLI optionally. Verify dependency compatibility in an isolated environment before pinning. Use a container database only if the runtime is available and approved. Never silently substitute a different project drive.

## G. Cost envelope

| Scenario | Estimated recurring cost |
|---|---|
| Existing PC, native tools, private GitHub Free repository, permitted free sources | ₹0 per month in additional software subscriptions. Electricity, internet and backup media are separate. |
| Optional always-on pilot | Illustrative DigitalOcean Basic 4 GiB instance US$24/month plus 20% weekly backups, US$28.80/month before tax. Single server, no high availability. |
| Optional extras | Domain, external encrypted database backups, email provider, paid data and AI excluded. Price after usage and retention are known. |

Pricing references — [GitHub](https://github.com/pricing), [DigitalOcean compute](https://www.digitalocean.com/pricing/droplets), [backup pricing](https://docs.digitalocean.com/products/backups/details/pricing/). No purchases proposed for Phase 1.

## H. Security and recovery

Use Argon2id via a maintained library, revocable server sessions, HttpOnly SameSite cookies, Secure cookies under HTTPS, CSRF protection, rate limits and server-side permissions. Bind local services to loopback. Disable uploads until type, size, content and private storage checks are in place. Restrict connector destinations and redirects, sanitise source text and neutralise spreadsheet formulas on export.

Derive tenant identity from authenticated membership. Set transaction-local context for every private query, including workers. Enforce PostgreSQL row security with default denial, a non-owner runtime role without BYPASSRLS, separate migrations and forced policies on private tables. Test pooled connections for context leakage. See [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

Keep credentials in excluded local configuration. Redact logs and audit privileged actions. Require explicit approval for outreach. Encrypt daily database backups to separate storage, retain seven daily and four weekly copies as a proposed baseline, and test restoration into an isolated database. Git history alone cannot recover applications or contacts.

## I. Risks and limits

- Source permissions and coverage vary. Disable unsupported connectors and show gaps in source health. No promise of comprehensive LinkedIn discovery.
- Scoring cannot establish hiring probability. Calibrate with owner-reviewed examples and retain evidence.
- A local PC may sleep. Show last successful scan and missed runs. Continuous operation would require an always-on host.
- One database keeps costs down but concentrates failure risk. Monitor task lag and restore time before deciding on additional infrastructure.
- Unverified target-drive access blocks local setup. Confirm the drive and inspect any existing directory before writing.

## J. First milestone after approval

**A recoverable, isolated Northstar v1.0 foundation.** Confirm the target path is new or belongs to Northstar. Verify private repository ownership and visibility before pushing. Create the skeleton, configuration template, first migrations, two synthetic test tenants, a health endpoint and a database readiness endpoint.

Acceptance requires a clean setup from the private repository, migration from zero, successful rollback and reapply on a disposable database, denial of cross-tenant reads and writes, readiness failure when PostgreSQL is disconnected, and an isolated backup restore with matching row counts. Record commands, results and commit ID in BUILD_PROGRESS.md.

**Current status** — Approved. Phase 1 code restored on C:. Live database and API verification remain pending.