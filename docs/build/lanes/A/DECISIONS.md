# Decisions, Lane A: platform, infra, SDKs, billing

Scope: F00 platform kit (34.5 days), F25 billing, plans, instance admin (67), F27 infra, deploy, observability (74), F28 SDKs, CLI, MCP, explorer (52).
Remaining: ~228 session-days (Dec 9 2026 snapshot). Migration hours 00 to 03.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 10 2026 sync 6 owner-queue additions (no owner answers recorded)
- OWNER (F00-U89, F00-U90, F00-U92, F00-U93; api #133, #134): the rows are labelled PROPOSAL awaiting owner and were built as recommended (option (a) for the Owner exception). Confirm or change; `authz.TermUnset` extends the closed term vocabulary additively.
- OWNER (api #133): may a personal API key hold `security.level.override` (U11)?
- OWNER (F00-U108, api #140): should `workspace_id` of the new integrations and rules tables reference `workspaces`; surrogate `id` convention for tables whose model key has no `id`.

### Dec 9 2026 sync 4 owner-queue additions (no owner answers recorded)
- OWNER (F27-I02, api #129): `DB_AUTH=iam` fails closed. Options: allow exactly `rds_iam` in `deploy/sql/draqen_roles.sql` plus a new `ops.role_report` migration, or another IAM design.
- OWNER (F27-I02): row item 2 (`ALTER DATABASE ... SET draqen.migration_roles`, printed `GRANT draqen_definer` for a non-standard migration owner) stays manual; accept, or add a unit.
- OWNER (F27-I02): row item 5 deferred (the bootstrap principal cannot execute `ops.role_report`, so `db.AssertRoles` runs and `AssertRoleGraph` runs at every process start); accept.
- OWNER (F27-I02): passwords are re-set on every run (new salt each time); accept or require a change flag. The exact bootstrap order stays a proposal awaiting the owner.
- OWNER (F27-I50): run the I49 suite on MinIO with object lock (the capability row stays UNVERIFIED until then).
- OWNER (costs and accounts for native release, ADR-016; amounts not stated here, to be quoted by the owner): Apple Developer Program membership, Google Play developer account, Windows code-signing certificate.
- OWNER (native test devices): the device-test list required by ADR-016 for the PWA, Capacitor and Tauri targets; owner provides or approves devices.
- OWNER (repository settings): branch protection and a merge queue on the three repositories (not configured; the "merge only on green CI" rule is by convention).

