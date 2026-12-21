# Northstar v1.0 | Revision 001
tenants.id is a UUID. profiles has a composite primary key (tenant_id, id), a tenant foreign key, display name, JSON object preferences, positive revision and creation timestamp. Both tables force row security. The migration owner is a local bootstrap superuser. Runtime can read its tenant and manage its profiles. Identity, candidate version history and memberships are pending. Downgrade drops both tables and belongs only in the disposable test cluster.

## Northstar v1.0 Phase 2

Revision 002 links each account to one tenant and profile, with role candidate. sessions stores token digests. Tenant-isolated profile_versions and account_events retain history. Downgrading destroys identity and history. Use disposable databases only.

## Northstar v1.0 | Applications

Revision 004 stores private applications keyed by tenant, canonical URL identity and revision. Record updates append snapshots. The attached resume is stored as DOCX bytes. A selected cover letter is reconstructed from its saved text. Previous revisions are preserved. Incorrectly recorded stages can be edited. Unknown dates remain empty. Cross-board duplicate jobs with distinct links need manual review.
