# TODO, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; the sync session consolidates into the root files.

## Open
- **Sync 6:** F03-37 merged (api #144), F04-U03 merged (api #135). Open: the F03-37 OPEN 2 and 3 owner decisions (instance rows policy, blueprint FKs), the grant of `resolve_custom_domain`, F06-01 must not grant DELETE on `statuses`; F04 ports to add when the merge, move and type-change units start (`Gates.ProposeStatusMapping`, `fieldcfg.Resolver.ForActor`, F16 `MergeHook`, `customers.VisibilityFilter`, `authz.SQL` and `SQLChild`, `ChangeInput` differences); the U108 FKs into identity need an owner unit.
- **Sync 5:** F02-48 merged (api #142; the four #143 candidate gaps are already in main), F00-U108 open (api #140). Open items are the #142 OPEN list in lane B HANDOFF sync 5: `api_key_teams` as the 44th table, epoch columns, pre-tenant definer functions, `reassign_user`, `seat_units`, permission atom seeds, platform `workspace_id` and user FKs not added (OPEN 8), DELETE grants on `roles`, `teams`, `workspace_members`, `auth_realms`, `oauth_apps`, whether lane A moves `citext` and `pg_trgm` to platform (OPEN 4), the `NO FORCE` seeding prerequisite, P3 columns missing from `schema.json`. Done by api #136: `issue.clone` is in the snapshot.
- F04 contract (api #130): fix the 8 first-atom-only `x-permissions` (allowlisted per #136; needs the conditional-permission convention); express create cost 5 + 1 per sub-issue; settle batch 250 versus 500; confirm the RichText limit; confirm which mutations carry `Idempotency-Key`; fix `IssuePatch.comment` quoting; run redocly lint.

