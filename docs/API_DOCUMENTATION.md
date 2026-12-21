# Northstar v1.0 | Local HTTP
GET /health returns 200 with status ok and version 1.0. GET /ready checks the PostgreSQL connection, runtime role flags, active row security and profile SELECT privilege. It returns 200 ready or 503 unavailable. Neither route accepts candidate data. OpenAPI is available at /openapi.json. Readiness does not verify all policy semantics.

## Northstar v1.0 Phase 2

Open / for sign-in and profile editing. Under /api/v1 use POST /login, /logout, /password and GET or PUT /profile. Send X-Northstar set to 1 on writes and use same-origin cookies. PUT replaces the full document including the returned profile_key and revision. HTTP 409 requires reloading. No account creation over HTTP.

## Company discovery

GET /api/v1/opportunities returns a freshly ranked view of the public cache for the authenticated candidate. POST /api/v1/scan queues a public refresh, with the normal session and header checks.

## Northstar v1.0 | Employer expansion and alert review

GET /api/v1/alerts reads only the profile associated with the session. PUT /api/v1/alerts/feed requires profile_key and url, with an empty URL disconnecting the feed. A manual Save for review uses the existing authenticated leads endpoints.

## Northstar v1.0 | Applications

GET /api/v1/applications returns the current account's latest records. POST /api/v1/applications/prepare ranks existing achievements against the supplied JD, falling back to the cached employer description for an exact URL match. No remote pages are fetched. POST /api/v1/applications saves a new revision and the reviewed selections. GET /api/v1/applications/{id}/{revision}/{kind} exports docx, letter or eml. All routes use the signed-in account. No send endpoint exists.
