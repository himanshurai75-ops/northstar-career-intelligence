# Phase 1: application verification
A high-match candidate needs 80% fit, 70% scoring coverage, positive role/function,
industry and location match, no explicit salary/experience mismatch, a leadership
operations-related title, and a known publication date within 72 hours. A feed
timestamp, HTTP 200, Apply button, or email receipt is not proof of a vacancy.

The opportunities endpoint checks at most six candidates per request with three
workers and a 15-minute in-memory verification cache. It uses credential-free
GETs to exact Greenhouse and Lever job paths, without redirects, and requires
the exact title and an enabled application form with email, resume and submit
controls. Known closures and expired structured deadlines override positive
signals. Unsupported hosts, inaccessible or dynamic forms, missing original
publication dates (including Ashby republish dates), HTTP errors and stale proof
are review-only. This conservative approach can produce zero High matches and
does not prove an employer will accept a submission. No application is sent.
Analytics uses the same process-local cache, so a separate process or expired
cache may show zero until the board checks again. Raw Discovery sheet columns
are unchanged and its legacy Last verified IST is the feed observation time,
not application proof. Independently deployed Apps Script must verify its own
alerts; this repository change does not deploy Apps Script.

Manual LinkedIn confirmation enables user-reviewed draft preparation only;
it is not automated priority proof. Existing applications and runtime data
are not modified.

Run: `python -m unittest discover -s tests -p test_priority.py`,
`node tests/relevance.cjs`, `node tests/desk.cjs`. On the original Windows
installation with dependencies and database, run all tests and verify the
dashboard, spreadsheet and notification flow before deployment.
