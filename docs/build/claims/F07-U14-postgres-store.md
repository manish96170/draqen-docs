# Claim F07-U14-postgres-store
- Unit: F07-U14-postgres-store (uncounted follow-up of F07-U14; not a work-unit row)
- Lane: C
- Session: SIMON
- Date: 2026-12-30
- Branch: lane-C/F07-U14-postgres-store
- Status: claimed
- Basis: api #310 merged the F07-U14 service contracts partially; the Postgres Store adapter, visible-set SQL, share-grant resolver and idempotent seed upsert remain open. F07-U04 (api #275) and F07-U06 (api #303) are merged.
- Scope: Implement the Postgres Store adapter for the existing views service contracts, including visible-set query, share-grant resolution and idempotent seed persistence, with repository tests. This claim changes no permissions or other owner decisions, work-unit rows, counts or estimates.
- Outside this follow-up: audit/outbox adapters, F08-backed RunItems and the audited system-view admin exception remain separate open work.
