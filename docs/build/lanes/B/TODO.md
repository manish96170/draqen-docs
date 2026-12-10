# TODO, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **Sync 5:** F02-48 merged (api #142), F00-U108 open (api #140). Follow-up candidates: platform FKs `NOT VALID` then `VALIDATE` to workspace and user keys (billing, retention, glossary); testkit isolation seeds for identity tables and grant-matrix branches; `definerlint` accepting `CREATE CONSTRAINT TRIGGER`; seeds for new workspace FKs in platform dbtests. Questions: authz epoch bump owner (trigger or Go helper); `reassign_user`, `seat_units`, `instance_recovery_links`; DELETE grants on `roles`, `teams`, `workspace_members`, `oauth_apps`; `citext` and `pg_trgm` not installed. Done by api #136: `issue.clone` in the snapshot.
- F04 contract (api #130): fix the 7 first-atom-only `x-permissions`; express create cost 5 + 1 per sub-issue; settle batch 250 versus 500; confirm the RichText limit; confirm which mutations carry `Idempotency-Key`; fix `IssuePatch.comment` quoting; add `issue.clone` to the snapshot; run redocly lint.

