# Northstar v1.0 | Local boundary
Loopback only. The test and development clusters use distinct random credentials and SCRAM. The launcher stores credentials in plaintext in .local/private files under each cluster directory (private.json). Restrict the entire project to the local account. Do not share .local or logs. Runtime uses transaction-local tenant IDs. Any holder of the database credentials could set this context. Never give database access to clients. Membership verification and session handling must precede private routes. Separate OS identities, restricted migration roles and encrypted backups remain release gates.

## Northstar v1.0 Phase 2

Loopback development only. The local operator creates accounts. Passwords use salted scrypt N=131072, r=8, p=1 from Python instead of adding Argon2 dependencies. Only hashed session identifiers persist in PostgreSQL. Sessions expire after eight hours and rotate at login. Cookies are HttpOnly and SameSite Strict over local HTTP. Require HTTPS and Secure cookies before hosting. The trusted runtime can read credential records. Keep database access private. Login and password changes share a 12-attempt per minute process limit. This control is for single-process local use. Protect .local including the plaintext profile seed, database credentials and unencrypted backups. No commercial deployment or password recovery service.

## Northstar v1.0 | Employer expansion and alert review

Feed URLs are private bearer links. They remain in a per-profile file in .local, accessible to users with operating-system access to that folder. Never upload .local or commit it. The API returns only feed status. HTTPS Google Alerts URLs with numeric identifiers are allowlisted. No redirects are followed. Keep the service loopback only. Raw dropped email files remain local until removed by the owner.

## Northstar v1.0 | Applications

The source resume is private plain text under the profile-specific alerts directory in .local. The December resume was provisioned only for the existing candidate. A source-only checkout contains no candidate resume. No private JD or resume is sent to an AI provider. Exports include personal data. Review the content and recipient before using any external site. Local email drafts may open in read mode depending on the mail application.
