# Northstar cloud companion
Import only the cloud directory as a Vercel project with Other preset, Node 24 and public output. Disable access to files outside the root directory. No desktop database, Google credentials, login details or spreadsheet IDs belong in Git.

Use production-only Vercel environment settings NS_ORIGIN (exact HTTPS origin without trailing slash), NS_OWNER (one verified email), NS_SHEET (workbook ID), NS_SESSION_KEY (32 random bytes in hex), GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET. Configure Google OAuth Web client with NS_ORIGIN/api/board as the exact authorised redirect URI, Sheets API enabled and the owner as a test user. Sign-in defaults to read-only access. Enable editing requests the Google spreadsheets scope. The API uses only NS_SHEET and appends literal values only to Northstar Actions after checking the owner session, request origin, action, listing and prior event. Session cookies expire after 45 minutes. Use these eleven headers in row 1 in order.

Time IST | Event ID | Listing key | Action | Company | Role | Listing URL | Notes or draft | Agent | Result | Completed IST

Cloud decisions overlay desktop data. The desktop remains authoritative for its own applications. The supervisor consumes one queued request per scheduled slot and writes results in columns J and K. External submissions and outreach remain manual. Review queue entries are unverified. Apify is a workbook view. Careerflow export is manual.

Run node --test tests/access.test.cjs before publishing. Check sign-in, sidebar, mobile navigation, and a non-destructive supervisor request after deployment.