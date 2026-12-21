# Northstar v1.0 | 14 December 2026

Local Windows setup verified at C:\workspace\Northstar-Platform on checkpoint b7819e7. Northstar.cmd installed dependencies and ran 6 offline tests and 19 live checks. Python 3.14, PostgreSQL 18.7, FastAPI 0.168.0. pip check found no broken requirements.

The launcher log .local/verification.log confirms migration rollback and reapplication, isolation in both directions for two synthetic tenants, restored row counts and contents, application liveness and readiness, and API behaviour with PostgreSQL stopped. The development cluster started on loopback port 55432. The browser returned {"status":"ready"} from http://127.0.0.1:8100/ready. Shell HTTP requests timed out separately.

Backup verification used two databases in one test cluster. Separate-host recovery has not been tested. Private GitHub creation, push and clean remote clone remain pending. Authentication and dashboard implementation are future phases.

## Northstar v1.0 Phase 2

Local commits f648e14 and 9ed4c1f implement accounts and the profile editor. Six unit checks passed. PostgreSQL 18.7 on the disposable cluster passed 35 checks through verify.verify, including 18 Phase 2 assertions. verify.disconnected passed both outage checks. Python compilation and node --check passed. TestClient reported an httpx deprecation warning. Browser interaction, interactive provisioning, and the development upgrade await local relaunch. Private GitHub sync remains pending.
14 December 2026. The Windows launcher passed live verification. A fresh signed-in browser tab retrieved the same saved profile version and fields. No profile data is recorded in Git.
Phase 3 first increment. Authenticated Overview and Job search run in the existing FastAPI HTML and JavaScript interface. Browser checked persisted values and a three-filter search. npm registry unreachable. React migration, source connectors, matching, and opportunity metrics remain pending.

Hiring signals increment. Verified revision 003 rollback and reapply, tenant separation, stage updates, URL deduplication, invalid hosts and four board formats in the disposable PostgreSQL cluster. Verified browser navigation, link generation, referral preset and review prefill. The running development service still requires a restart for database-backed saving. External results, automated collection and active status are unverified.

## Company discovery

Company jobs delivered in source. 15 unit tests and a disposable PostgreSQL run passed, including private discovery access checks. Browser checked founder keywords, research links and pre-restart status. External feed tests used controlled responses. Direct requests from the development session failed DNS resolution. First live worker scan and live shortlisting still need confirmation.
14 Dec 2026. All 12 employer requests succeeded at 17:53 IST. 244 listed India records, 13 published in 24 hours and 17 within 72 hours at review. Archived historical research and added a primary-function requirement for the high-match badge. Sixteen tests passed. New backend scoring takes effect on restart.
14 December 2026, 18:10 IST. Browser verified 179 distinct job alert links in the private inbox and 755 employer listings, 20 in the last 24 hours and 24 in the last 72 hours. 19 of 22 feeds responded. Workable returned HTTP 302 on three boards. HTTPS redirect handling for approved Workable domains passed controlled tests after the live scan. It requires a new worker start for live verification. All 22 unit tests passed. Continuous Gmail sync and live Google Alerts monitoring are not active.
14 December 2026. LinkedIn post monitoring connected via Google Alerts RSS. First successful check returned zero post links. Job alerts now shows the last check and offers optional leadership filters. Tested seven JavaScript assertions and 22 Python tests. The filters are keyword screens, not verification of job scope.

## Northstar v1.0 | Applications

Migration 004, application status management and document downloads tested on a disposable PostgreSQL instance. Word documents for all three layouts were opened using python-docx. The mail attachment count and X-Unsent header passed. 25 Python unit tests passed. Production portal submission, email delivery and automatic application detection are not provided. Live browser workflow awaits a launcher restart.
Hiring signals. Tightened employer search phrases and added seniority and exclusion controls. Client-side screening applies to LinkedIn posts in alerts, lead inbox and dashboard. Saved and alert entries remain reviewable via Filtered posts. External search results and Google Alerts may still include noise. Run node tests/signals.cjs for examples.
Industry and role scope. Five healthcare-related groups and operations/CX leadership enabled by default. Unclassified listings and engineering or property roles hidden in discovery, with saved applications retained. Browser confirmed 8 of 757 employer records, 9 of 179 alerts and 6 results for combined LinkedIn Jobs and Naukri. Scope saved per browser profile. Run node tests/industry.cjs.
