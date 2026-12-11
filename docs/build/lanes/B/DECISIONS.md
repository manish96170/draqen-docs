# Decisions, Lane B: identity and issues core

Scope: F01 auth realms, sessions (40), F02 members, roles, access (52), F03 workspace, teams, blueprints (45.5), F04 issues core (50.5), F05 issue detail, collaboration (35.5).
Remaining: ~224 session-days (Dec 9 2026 snapshot). Migration hours 04 to 07.
Rules: `CLAUDE.md`, `docs/build/PARALLEL-LANES.md`. Newest entry first; Michael consolidates them into the root files (docs sync).

## Entries
Mark owner-queue items `OWNER`. Never record an owner answer that was not given.

### Dec 11 2026 sync 8: DECIDED A3 and A4 apply to your fragments (sweep not started)
- **DECIDED A3, A4 (Dec 10 2026):** list all atoms, set `x-permissions-mode: any|all` (default `all`) on every operation with two or more atoms, `[none]` for public, `[authenticated]` for any signed-in user. Tool support is merged (api #166). Your fragments `identity.yaml` (26 first-atom operations), `issues.yaml` (8) and `issue-detail.yaml` (13) are not swept yet; the other lanes' sweeps (api #176, #177) are the pattern, with `contract/permmode_test.go` pinning atoms and modes (api #177). Doc text for identity says ANY-of for some operations: read each row.
- The three identity `item_param: first` findings (`GET /roles`, `GET /issues/{issue_id}/shares`, `GET /organizations`) stay in the allowlist of api #163 (expires 2027-03-01): add the `First` parameter or drop `item_param` in the same sweep.
- Not changed by the owner answers: the other items of the sync 7 list below stay OWNER.

### Dec 11 2026 owner decisions that touch lane B (given Dec 10; full list `docs/features/DECISIONS-ANSWERED.md` batch 57)
- Q1 (roleswitch.go exception accepted), Q2 (partition creator bootstrap before any F04 writer), Q3 (mode roles stay empty; exact grants plus a test per later unit), Q4 (F06-01 replaces `issues_status_guard`; no F04 writer before), Q5 (actor_context and reassign_user approximations accepted until the security-level unit and F02-21), Q6 (`issue_merges` DELETE accepted; purge-only with F22), Q7 (small items accepted; rich-text save bumps `content_version` only). A3 and A4 (x-permissions-mode and the `[none]` and `[authenticated]` conventions; sweep your own fragments).
- Still open (owner queue, board section b): archived groups, `expected_version` versus `If-Match`, issue-type and batch ownership, rich-text limit, realm and oauth delete paths, cascade versus retention, blueprint FKs and instance rows, 43 versus 44 tables.

### Dec 10 2026 sync 7 owner-queue additions (no owner answers recorded)
- OWNER (api #145 OPEN 4): are archived groups non-members? Built fail closed: an archived group is excluded from the snapshot, so its grants stop.
- OWNER (api #150): `expected_version` (optional) on `updateRoleAssignment`, `updateIssueShare`, `updateCustomerMember`: is a missing value refused (428 or 422) or does it skip the check, and is `If-Match` an alternative transport?
- OWNER (api #145 OPEN 6): the row names `Loader.Get/ActorView/Invalidate/WithDraft` but the frozen F00 interface (Workspace/Actor/Epochs) was built; decide whether the row text is renamed to match the frozen interface or the interface is extended.
- OWNER (realm and oauth deletes, api #148 and #149): no delete path exists for `auth_realms` and `oauth_apps`; docs list it only as lane B OPEN 9 ("purge needs its own retention grant"). Recommended, not decided: definer purge functions for both in lane B after the identity services exist.
- OWNER (cascades): `ON DELETE CASCADE` on `workspace_id` versus soft delete and retention; `ON DELETE RESTRICT` composite FKs to `workspace_members` (assignee, reporter, created_by) and `parent_id` RESTRICT versus member retention (api #153 OPEN c; same question as identity and config).
- OWNER (blueprint FKs and instance rows): from sync 6 (F03-37 OPEN 2 and 3) stay open. Instance-row read policy: api #148 added the definer readers `config.branding_public` and `config.list_blueprints` as a stop-gap; decide whether the policy form (workspace-row definer policy, barrier view) replaces them.
- OWNER (api #153): grants of the three mode roles; `issue_merges` DELETE for `draqen_app`; rich text columns bump `content_version` and `updated_at` but not `version` (R2-O1 versus 3.6.4).
- OWNER (F05-U14, api #156): contract-first reading of the CSV dependencies (also F06-17 and F08-U01 in lane C); canonical route for duplicates; rich text 1 MiB versus 200000.
- OWNER (F02-01, api #146): `per_object` cost base 0 versus 1; one-key entitlements of `createInvitations` and `createIssueShare` set to null.

### Dec 10 2026 sync 6 owner-queue additions (no owner answers recorded)
- OWNER (F03-37, api #144, OPEN 2): instance rows of `branding`, `languages` and `ui_string_overrides`: extend migrationlint `tenant-policy-form` for a tenant SELECT policy over `workspace_id IS NULL`, or serve them through a definer function or barrier view; which role writes instance rows.
- OWNER (F03-37, OPEN 3): FK for `workspace_blueprint_applications.blueprint_id` and `blueprint_version_id` (built-in blueprints have a NULL workspace).
- OWNER (F02-48, api #142, OPEN 1): does the row mean 43 tables or 44 (`api_key_teams`)? Still open from sync 5.

- OWNER (F04 contract, sync 4; the multi-atom part is DECIDED A3, Dec 10 2026): batch size 250 (F04 batch text, RULE-41, U14) or 500 (F04 4.11 cost line)? Also: conditional `x-permissions` convention (PROPOSED-BY-LANE-A, B58-PERM1, awaiting owner OK; the multi-atom part is DECIDED A3); Idempotency-Key on which mutations.

