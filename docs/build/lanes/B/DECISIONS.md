# Decisions, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 10 2026 sync 6 owner-queue additions (no owner answers recorded)
- OWNER (F03-37, api #144, OPEN 2): instance rows of `branding`, `languages` and `ui_string_overrides`: extend migrationlint `tenant-policy-form` for a tenant SELECT policy over `workspace_id IS NULL`, or serve them through a definer function or barrier view; which role writes instance rows.
- OWNER (F03-37, OPEN 3): FK for `workspace_blueprint_applications.blueprint_id` and `blueprint_version_id` (built-in blueprints have a NULL workspace).
- OWNER (F02-48, api #142, OPEN 1): does the row mean 43 tables or 44 (`api_key_teams`)? Still open from sync 5.

- OWNER (F04 contract, sync 4): batch size 250 (F04 batch text, RULE-41, U14) or 500 (F04 4.11 cost line)? Also: conditional or multi-atom `x-permissions` convention; Idempotency-Key on which mutations.

