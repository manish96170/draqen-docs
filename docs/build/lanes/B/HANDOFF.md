# Handoff, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Entries
### Dec 10 2026 sync 5: F02-48 merged by another session; contract hygiene (api #136)
`draqen-api` main `a7b93011`. Another session merged **F02-48** identity base migrations as api #142 and has **F00-U108** (api #140, `gate_types`) open (claims `F02-48` and `F00-U108` exist). Base migration units are done by that session. A duplicate F02-48 attempt (api #143) was closed.
- **Candidate gaps of the closed #143: verified, none is a gap.** All four are already in main through #142: the platform FKs `NOT VALID` then `VALIDATE` (`20261210041200_deferred_fks.sql`, the 14 keys the platform headers promised); testkit isolation seeds for the identity tables and the grant-matrix branches; `definerlint` accepting `CREATE CONSTRAINT TRIGGER` (plus `CREATE EXTENSION IF NOT EXISTS citext` and `pg_trgm`); seeds for the new workspace FKs in the existing platform dbtests (`tests/roles` setup, `config` rig).
- **Open items of #142 (from its PR body, OPEN 1 to 12):**
  - OPEN 1: 44th table `api_key_teams` (in prose in data-model 01 3.21, not in `db/schema.json`); owner says whether the row means exactly 43.
  - OPEN 2: epoch columns `workspaces.roles_epoch` and `workspace_members.authz_epoch` not created (a test forbids them; `authz_epochs` is the store, F00-U66; data model 3.1.2 leaves it open).
  - OPEN 3: `trg_bump_authz_version` is a deferred constraint trigger (fires at COMMIT, skips rows the service already raised), because a row-time trigger would make `authzepoch.Bump` fail with `ErrOutOfOrder` after any domain write. This answers the earlier "trigger or Go helper" question.
  - OPEN 4: `citext` and `pg_trgm` are created by `20261210040000_workspaces_users.sql` (no earlier migration installs them); lane A may move them to platform.
  - OPEN 5: not created: the pre-tenant definer functions (`auth.resolve_realm`, `authn.lookup_*`, `auth.redeem_*`, `identity.list_workspaces_by_id`, `identity.bootstrap_workspace`, `identity.create_organization`); `identity.reassign_user` and `identity.verify_no_user_refs`; `trg_member_seat_event` and `identity.seat_units`; the permission atom rows; roles `draqen_auth` and `draqen_instance`.
  - OPEN 6 to 7: registry table `identity.user_reference_columns` is not one of the 43; checks the data model contradicts or leaves open (relaxed `saml_certificates` rule, `organization_grants.scope_id` without key, unvalidated scope targets, `trg_org_grant_cap` not created).
  - OPEN 8: platform `workspace_id` and user FKs not added where the platform headers did not promise them (`config_drafts`, `config_versions`, `managed_secrets`, `audit_sinks`, translation tables, user columns of `settings`, `jobs`, `user_cursors`).
  - OPEN 9: no DELETE grant for `draqen_app` on `roles`, `teams`, `workspace_members`, `auth_realms`, `oauth_apps` (soft delete; purge needs its own retention grant).
  - OPEN 10: the `user_sessions` restrictive policy is `TO draqen_app, draqen_worker`.
  - OPEN 11: the security suite seeding needs a `NO FORCE` prerequisite on `users`, `workspaces`, `organizations` for the duration of the step; a table with an INSERT validation trigger must keep the NULL-workspace guard.
  - OPEN 12: P3 columns of `instance_admins`, `instance_recovery_links`, `oauth_instance_clients` are missing from `schema.json`.
- **api #136 effect on F04:** `issue.clone` is now in the catalogs snapshot (closes that follow-up); the RichText limits 200000 and 16 are PROPOSED (OWNER); 8 first-atom-only operations are allowlisted per #136 (`undoChange`, `updateIssue`, `deleteIssue`, `moveIssue`, `markIssueDuplicate`, `cloneIssue`, `createTemplate`, `updateLabel`) until the conditional-permission convention exists.

### Dec 9 2026 sync 4: F04 contract follow-ups (api #130)
Source: PR body of api #130 plus review notes; items marked UNVERIFIED were not re-checked against `contract/issues.yaml`.
- **First atom only:** (7 at the time of #130; **8 per #136**, see sync 5) `x-permissions` holds only the first atom for 7 operations (the rest is in a comment); only `setIssueAssignees` lists both. Needs a conditional-permission extension or an any-of/all-of rule (OWNER). `undoChange` uses `issue.restore`; the undone action's atom is checked in the handler.
- **Create cost:** the block declares 5; F04 4.11 says 5 plus 1 per sub-issue row. Not expressible today.
- **Batch limit contradiction (confirmed in the docs):** F04 4.11 says "batch 2 per item (max 500)" while the F04 batch text, RULE-41 and U14 say an aggregate cap of **250** ids in chunks of 50. Resolve to one number (OWNER).
- **RichText limit** in the pasted schema needs confirming against F05 (UNVERIFIED).
- **Idempotency-Key** is declared on only 4 of 24 mutations in the paste; F04 requires it for batch and describes it for create. Confirm intent: which mutations need the header (UNVERIFIED count from the review).
- **`IssuePatch.comment`:** a quoting fix in the pasted YAML (reported by review; UNVERIFIED).
- **`issue.clone`** is missing from the permission snapshot (UNVERIFIED).
- **`GateFailed`** keeps the frozen shape; the F04 `gates[]` payload waits on owner decision M04.
- Not run: `redocly lint`, stub and mock-server compile check (no stub generator exists); paste check F28-U39 and drift check F28-U37 not built.

### Dec 9 2026 sync 2 (api merges after #127)
`draqen-api` main `bdc4ff61`. F04-U01 issues contract paste: #130 (`contract/issues.yaml`, 50 operations from F04 section 4.12, `designed` marker, paste log `contract/PASTE-LOG/issues.md`, test `TestIssuesFragment`). Open in the PR: multi-atom permissions; `redocly lint` and the stub and mock-server compile check were not run. The UI auth gate (F01-U20, ui #14) is logged in lane F.

### Dec 9 2026 sync (api merges in lane B scope)
`draqen-api` main `dc2972c9`. F05-U01 rich-text schema v1, normalise, text derive and etag: #70. F05-U02 Markdown and email-HTML serialisers: #103. No lane B entries from #124 to #127. Allow-list rows go in `<list>.allow.d/B.txt` since #127.

