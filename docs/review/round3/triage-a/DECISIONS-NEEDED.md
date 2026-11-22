# DECISIONS-NEEDED: Goldfish round 3, triage A (01, 02, 06, F06)

**Status: RESOLVED (Nov 22, 2026).** Owner "take your picks" applied in `features/DECISIONS-ANSWERED.md` batch 19; apply log in `spikes/PATCH-LOG.md` (Nov 22 batch 19); cross-doc items for the next writer in `HANDOFF-TO-B.md`. DDL check: 0 failures on PostgreSQL 16 (`db/ddl-check/check.py`).

Date: 22 Nov 2026. Read `RESOLUTION.md` first for the verdict on every finding. This file holds only the cross-doc choices that block edits. Each has options, one recommendation, severity, and the effect on work units and the DB explorer.

Rules applied to every recommendation: every new feature, table group and job ships **off by default** (instance flag or plan entitlement default false); new actor columns follow `<verb>_by_id` (human-only) or `<verb>_by_type` + `<verb>_by_id` (polymorphic); new function names use `<verb>_by_id` where they take one id (`get_by_id`, `revoke_by_id`, `erase_by_id`).

Baseline (batch 18, Nov 22): 1,137 units, 1,368.0 session-days, critical path 22.0 days (16 units); 369 tables, 5,275 columns, 822 indexes, 595 explicit FKs (457 composite tenant), 438 atoms, 823 events. Effects below are **estimates**: I did not rerun `tools/work-units` or `db/build.sh` (read-only task). Mark every number "est." until a rerun.

## Summary

| Id | Decision | Severity | Recommendation (one line) |
|---|---|---|---|
| DEC-1 | Role and RLS model | Blocker | One grant matrix; workers claim as `draqen_system` (NOINHERIT, column grants) and run tenant work after `SET LOCAL ROLE draqen_app`; GUC is a bug guard, not a boundary; privileged modes are roles, not flags |
| DEC-2 | Lock order and hot rows | Blocker | One global order ending in `NextSyncID`; `audit.write()` before it; async audit sealer; user-private state on a per-user cursor; segmented `authz` epoch |
| DEC-3 | Retention classes, erasure, legal hold | Blocker | Three retention classes per partition family; hold-aware drop with copy-out; PII out of the audit hash chain; redaction registry for erasure |
| DEC-4 | Launch slices and splits (01, 02, 06, F06) | Major | Tag every table and unit launch, GA, later now; split 06 sections 28-32 out now; F06 into F06a (workflows, gates) and F06b (fields) with a trim list |
| DEC-5 | DDL source of truth and explorer scope rules | Major | Generated DDL leaves the design docs; CI applies it to an empty PG16; fix the extractor so INST tables have no `workspace_id` |

---

## DEC-1 Role and RLS model

**Findings:** I-B1, I-M4, I-M9, D-B1, P-M10, S8-06b (T1 in the consolidated review).

**Current state (verified):** ADR-011 (Neon rule table) already fixes `set_config(..., true)` inside the transaction, forbids session `SET`, and creates `draqen_app`, `draqen_system`, `draqen_reporting`, `draqen_auth`, `draqen_rollup`, `draqen_instance` with SQL as NOBYPASSRLS, while saying `draqen_system` needs BYPASSRLS (creation on Neon is U, ADR-001 appendix B). 06 l.16 says workers re-enter `draqen_app` after the claim. No doc has the grant matrix, and `draqen_authn` ships as migration 0027, "may ship later" (01 l.1759).

**PG16 facts (V, `RESOLUTION.md`):** BYPASSRLS ignores FORCE RLS. Any role can set the GUC (function call or bare `SET`), so revoking `set_config` is not a boundary. `SET LOCAL ROLE draqen_app` inside a transaction restores RLS (0 rows without a workspace, 1 with). An unset GUC raises; `nullif(current_setting(name, true), '')` fails closed to zero rows.

| Option | What | Cost | Risk |
|---|---|---|---|
| A (recommended) | Grant matrix in 01 4.5. Requests and tenant jobs run as NOBYPASSRLS `draqen_app`. `draqen_system` is NOINHERIT with column grants for relay, queue claim, scheduler sweep, partition upkeep only; the handler does tenant work after `SET LOCAL ROLE draqen_app` plus `app.set_context`. Privileged modes (import bypass, security override, support access) are NOLOGIN roles granted to a dedicated worker credential, never GUC flags. `draqen_authn` moves to migration 0006. Every definer function is in an inventory with `SET search_path`, `REVOKE ALL FROM PUBLIC`, owner, and derives `ws` from the GUC, not from an argument. Policies use the `nullif(current_setting(.., true))` form except where a raise is wanted. Test: a bare session sees zero rows in every tenant table; no tenant job uses `draqen_system` | about 5 units; one migration | `SET LOCAL ROLE` through the Neon pooler is U (the transaction pooler allows it inside a transaction; measure in S4 step 12) |
| B | Keep one `draqen_system` BYPASSRLS for sweepers only; code enforces tenant everywhere else | 2 units | contradicts the headline "RLS is the tenant boundary"; any bug in a worker is cross-tenant |
| C | Accept BYPASSRLS workers, enforce by lint and tests | 1 unit | weakest; not advised |

**Also decide inside DEC-1 (recommended answers):**
- GUC trust: say plainly that the GUC is not a security boundary against SQL injection; the boundary is parameterised SQL, role separation and the zero-rows test. Delete the "revoke set_config" idea (R in `RESOLUTION.md`, I-B1a).
- Policy failure mode: pre-tenant lookups (`my workspaces`, `GET /v1/me`) go through a definer function `identity.list_workspaces_by_id(user_id)` instead of a second permissive policy that raises.
- Tenant SELECT removed from `outbox` (definer debug function behind an admin atom), `support_access_grants` writes only through definer functions (and the whole table `Later`, see DEC-4), column grants or a view for `workspace_account_state`.

**Severity:** Blocker (isolation claim). **Needs owner:** yes.

**Effect on work units (est.):** +4 to +5 units (F00 role and grant migration, definer inventory lint, two-step claim helper, zero-rows test extension of F00-U57, `draqen_authn` earlier). Critical path unchanged if the roles migration is unit 1 of F00. About +4 session-days.
**Effect on the explorer (est.):** tables, columns and indexes unchanged. The RLS view gains a "role" facet from the matrix. The scope fix in DEC-5 moves 3 tables out of tenant scope.

---

## DEC-2 Lock order and hot rows

**Findings:** D-M1a, D-M2a, D-M2b, I-M2, P-M2, W-B3, F17 N-M1 (T3). Four per-workspace locks are held to commit: `workspace_sync`, `audit_chain_heads`, `team_counters`, `workspaces.authz_version`. Verified now: F04 l.2157 states "team counter first, `NextSyncID` last", 06 l.1212 and l.1625 state neither order nor the position of the audit head, and F06 takes no lock on the status row it validates against (no `FOR KEY SHARE`; its only row lock on issues is `SKIP LOCKED`, l.1858). F17 l.1084 decided to keep the counter row; I keep that decision.

**Proposed order** (acquire top to bottom, never reverse; every transaction uses a subset):

| Step | Lock | Taken by | Rule |
|---|---|---|---|
| 1 | `config_drafts` row `FOR UPDATE`, `config_epochs` row | admin publish (F06 RULE-56) | never in the same transaction as steps 3-4 |
| 2 | status and workflow row: `FOR KEY SHARE` | every issue write that sets or checks a status | `FOR UPDATE` only in the final deletion or rebind transaction; DB guard rejects soft-deleted statuses |
| 3 | `team_counters` row | create, move | multiple teams: ascending `team_id`; after validation and gate dry-run (R2-O2) |
| 4 | `issues` rows | batch, rollup | ascending `id`; ancestors child to root; `team_issue_counts` upserts sorted by `(team_id, status_category)` |
| 5 | other domain rows (comments, relations, subscribers) | handlers | none of steps 1-4 after these |
| 6 | `audit_chain_heads` | audited events only | before step 8; with the async sealer (below) this step disappears |
| 7 | `workspaces.authz_version` | access-changing transactions only | once per transaction, batched |
| 8 | `workspace_sync` via `NextSyncID` | every write | **last statement**; one id per chunk, never per row; followed only by inserts into history, outbox and change_log |

Consumers (`usage_counters`, `consumer_inbox`) run in their own transactions, upsert sorted by key, and never combine with steps 3-8.

| Option | What | Cost | Risk |
|---|---|---|---|
| A (recommended) | The table above plus: `audit.write()` seals asynchronously (rows get `workspace_seq`, `prev_hash`, `row_hash` in an hourly batch; anchor over sealed rows), so the chain head is off the request path; user-private state (read, unread, snooze) uses a per-user cursor, not `workspace_sync`; `authz_version` split into `roles_epoch` (roles, permissions, groups) and a per-subject epoch, with shares, org grants and account state removed from the key; counter-only updates never allocate a `sync_id`; lock-order test (pairs of the six transaction shapes under `lock_timeout = 2s`) and a lint that rejects `NextSyncID` before `audit.write` | about 7 units | async sealer weakens "audit row exists at commit" for the chain only; the row itself is still written in the transaction (unsealed) |
| B | Keep single counters; load tests as launch gates (32 concurrent creators, 200 tx/s) | 1 unit | the deadlock window between audit head and sync row stays; the PG16 transition trigger failure (D-M2b) is separate and fixed in `APPLY-PLAN.md` AN-03 |
| C | Sequence plus visibility horizon later | large | horizon is database-wide; one idle transaction stalls every tenant (F17 l.1084) |

**Decide inside DEC-2:** `issues.sync_id`. Recommended: **define the column** (`bigint`, null until first sync write, no default, `fillfactor` 85 on `issues`), keep index 45, because F17 and F26 bootstrap ordering depends on it. Alternative (drop index 45 and serve delta from `change_log`) costs F17 rework and is rejected for launch.

**Severity:** Blocker (deadlock hazard and a launch-gate hot row). **Needs owner:** yes.

**Effect on work units (est.):** +6 to +8 units (NextSyncID helper and lint, F17 apply path reorder, F21 importer chunk order, async sealer job, per-user cursor, F06 status guard and `FOR KEY SHARE`, lock-order test). Critical path +0 to +1 day if the sealer lands before F17. About +7 session-days.
**Effect on the explorer (est.):** `issues` +1 column (`sync_id`), indexes unchanged (the failing statement becomes valid); `audit_log` +1 column (`sealed_at`); `workspaces` columns +1 if `roles_epoch` is stored. Totals about 5,277 columns, 822 indexes.

---

## DEC-3 Retention classes, erasure and legal hold

**Findings:** P-B2, P-M5, D-M5, I-M12, F30 A-B3, F17 N-M10 (T4).

**Verified:** 06 l.2270: a partition is dropped only when `range_to <= now() - max(effective retention across all workspaces)`; held workspaces are not in the rule; purge jobs skip held workspaces for DELETE only (l.3418). `audit_log` carries `actor_label`, `ip`, `before`, `after` inside `row_hash` (l.1635) and l.3127 says erasure is "by retention expiry, not by rewrite". `importance='keep'` notifications are exempt from age purges while the partition is dropped at 13 months. PART-D partitions are pre-created 7 days ahead (l.14) and only 02 names a default partition (02 l.746).

| Option | What | Cost | Risk |
|---|---|---|---|
| A (recommended) | **Three retention classes**, one partition family per class. Short (S, fixed): `outbox` 7 d, `consumer_inbox` 2 d, `change_log` 30 d, `sync_log` 30 d. Medium (M, fixed 90 d): `rule_runs`, `rule_run_actions`, `webhook_deliveries`, `webhook_event_payloads`, receipts, `notification_deliveries`, `mcp_usage_log`. Long (L): `notifications` 13 months, `audit_log` by plan (own rules, 12.2), `issue_events` per 02. Per-workspace knobs only for `notifications_read` and `audit_log`; everything else instance-fixed (this reverses the 365-day `rule_runs` setting). **Hold-aware drop:** the drop job skips a partition holding rows of a held workspace unless it first copies those rows to `<table>_held` (same columns, unpartitioned) in one transaction, then drops. `keep` notifications copy to `notification_keeps` the same way. **PII out of the chain:** `row_hash` covers opaque ids and payload hashes; `actor_label`, `ip`, `before`, `after` move to `audit_payloads` (deletable per subject) so erasure no longer breaks verification. **Erasure registry** `erasure_targets(table, column, subject_column)` drives redaction of the plaintext stores (`incoming_webhook_receipts.payload`, `rule_delays.context`, `rule_run_actions.before/after`, `sync_errors.payload`, `notifications.payload`, `outbox.envelope`, `import_created_entities.before`). Partition upkeep: 30 days ahead, a `DEFAULT` partition on every partitioned table, a health gate that blocks new partitioned writes only when the default holds rows | about 8 units | `audit_payloads` doubles audit write volume (est.; measure); redaction jobs touch partitions already written |
| B | Instance-fixed retention only, no per-workspace knobs, no hold copy-out (hold = skip drop of the whole partition, accept growth) | about 4 units | hold on one workspace pins every tenant's rows in that partition |
| C | Keep as written, document with counsel sign-off | 0 | contradicts GDPR erasure and legal hold; not advised |

**Severity:** Blocker (legal exposure; hold and erasure contradict the partition model). **Needs owner:** yes, with legal for the hold wording.
**Unverified:** crypto-shredding cost per user key (not used here); Neon reclaim after partition drop (U); the 90-day medium class is a proposal, not a measured figure.

**Effect on work units (est.):** +8 to +10 units (partition job rework, hold copy-out, `audit_payloads` writer and verifier change, `erasure_targets` registry and redaction job, default-partition gate, retention matrix doc). F22 (purge) and F30 erasure tombstones touch the same registry. About +9 session-days.
**Effect on the explorer (est.):** tables +3 (`audit_payloads`, `notification_keeps`, `erasure_targets`) to 372; columns about +18; indexes about +4; `retention` text on about 12 tables changes. `partition_registry` gains a `class` column.

---

## DEC-4 Launch slices and splits (01, 02, 06, F06)

**Findings:** I-M11, D-M11, S8-02a, P-B4, S8-06c, W-M6, W-M7, W-M8 (T5). All four docs fail the same way: no launch slice. The rule in all slices: every item `off` by default (flag or entitlement), tag now, split at the next version bump of each doc except the 06 extraction, which is mechanical.

### 01 identity and access (45 tables)
Tag only now; split `01a-core` and `01b-enterprise-identity` when 01 next gets a version bump.
- **P1 launch (27):** `workspaces`, `users`, `auth_identities`, `local_credentials`, `auth_realms`, `auth_challenges`, `session_refresh_tokens`, `user_sessions`, `auth_signing_keys`, `workspace_members`, `invitations`, `invitation_teams`, `invitation_shares`, `domain_join_rules`, `team_key_aliases`, `teams`, `team_closure`, `team_members`, `permission_atoms`, `roles`, `role_permissions`, `role_assignments`, `groups`, `group_members`, `app_users`, `api_keys`, `issue_shares`.
- **P2 GA (10):** `saml_realm_config`, `saml_certificates`, `oauth_apps`, `oauth_grants`, `oauth_auth_codes`, `oauth_tokens`, `oauth_auth_requests`, `access_requests`, `elevations`, `view_as_sessions`.
- **P3 later (8):** `organizations`, `workspace_organizations`, `organization_grants`, `access_reviews`, `access_review_items`, `instance_admins`, `instance_auth_realms`, `instance_sessions` (the last three move to the platform doc, 01 owns concerns that belong in 06, S8-01a).

### 02 issues core (32 tables)
- **Launch (29):** all except the three below, including the four security tables (feature off by default).
- **GA (3):** `issue_drafts`, `issue_templates`, `issue_merges`.
- **Column move (recommended, Major):** SLA, demand and reply-timestamp columns (about 25 derived columns) go to 1:1 `issue_support` and `issue_stats`, so the hot `issues` row stops being dirtied by counters. This adds 2 tables and removes about 25 columns from `issues`; it must happen before F15 and F17 code starts. Rollups stay `later` (F04 dropped them from launch, R2-S3). Trim the index list to a core of 15-20 plus the 30-day `pg_stat_user_indexes` review gate.

### 06 automation, integrations, platform (139 tables)
**Split now (mechanical, no content change):** move sections 28-32 out of `06-automation-integrations-platform.md`, each into its own file keeping the same domain key `06` in `extract.py` so explorer domain counts do not move: `06b-account-lifecycle.md` (28, 6 tables), `06c-code-reviews.md` (29, 8), `06d-multi-company-control-plane.md` (30, 14), `06e-archive-tiering-and-browser-keys.md` (31 and 32, 6). Then the remaining file holds sections 1-27 (105 tables). The "about seven domains" reading: rules and webhooks (3-4), integrations and git and channel routing (5-7), notifications and queue (8-9), import and sync and export (10-11), audit (12), plans and billing (13), retention, translation, AI, flags (14-17), and the five appended sections. Further splitting of 3-27 waits for the next version bump.

| Tier | Sections | Tables |
|---|---|---|
| Launch (57) | rules 3 (11), webhooks 4 (6), notifications 8 (9), queue 9 (10), audit 12 (5), plans core 13 (10: `plans`, `feature_registry`, `plan_entitlements`, `workspace_plans`, `workspace_entitlement_overrides`, `usage_counters`, `rate_limit_buckets`, `rate_limit_overrides`, `api_usage_hourly`, `seat_snapshots`), retention 14 (4), flags 17 (2) | 57 |
| GA (56) | integrations 5 (7), git 6 (6), channel routing 7 (3), import 10 (7), sync and export 11 (8), translation 15 (6), AI 16 (2), billing 13 (9: `workspace_addons`, `licenses`, `usage_events`, `vouchers`, `voucher_redemptions`, `workspace_discounts`, `billing_events`, `subscriptions`, `invoices`), lifecycle 28 core (3: `deployment_licences`, `workspace_account_state`, `ban_events`), archive 31 (5) | 56 |
| Later (23) | code reviews 29 (8), multi-company 30 (14: includes `tenant_data_keys`, `support_access_grants`, `instance_operator_scopes`), browser store keys 32 (1) | 23 |
| Cut until legal sign-off (3) | `account_identifiers`, `trial_abuse_signals`, `automation_detections` (device, IP-prefix and card-fingerprint hashes); remove from migrations 0024 and 0029 (S8-06c) | 3 |

Total 57 + 56 + 23 + 3 = 139. Trial-abuse hashing is the one owner and legal choice in DEC-4: **recommended: cut now**, keep the proposal text with a "legal sign-off required" header.

### F06 workflows, fields, gates (32 units)
Split into **F06a** (workflows, statuses, edges, ACL, gates, deletion, issue types) and **F06b** (fields), after the trims below.
- **F06a launch (23 units):** F06-01 (workflow tables), 02, 03, 04, 05, 06, 07, 08, 09, 16, 17 (workflow contract), 18, 19, 20, 21, 22, 23, 27, 28 (workflow half), 29, 30, 31 (workflow half), 40.
- **F06b launch (6 units):** F06-10, 11, 12, 13, 24, 25 with field types text, number, date, select, user, checkbox; layers workspace and team only; Go fold only (no SQL fold, no index jobs).
- **F06b later (3 units):** F06-14 (convert, backfill, rollback), 15 (role defaults), 26 (lifecycle dialogs).
- **Trim list (recommended, W-M6 and W-M7):** requirements apply to new writes only, publish shows a violation count as a warning; drop `field_requirement_exemptions`, `block_publish`, `waiting_backfill` and the continuation job; drop `role_in` and `required_fields` as gate types (use transition ACL and field-config `on_transition`); drop the four always-true entitlement keys and `x-entitlement` marks and unit F06-40 stays only as the Free-plan test; defer `fields.index_build` and the SQL fold. Gate types launch: `comment_required`, `pr_merged`, plus `required_fields` as a field-config effect.
- **Wire contract (W-M2):** `extensions.failures[]` with `kind: gate | requirement | acl | workflow`, `gate` and `gates` kept one release as aliases.
- **F06 header:** problem, goals, non-goals, alternatives with one-line rejections, risks (W-B2), glossary pointer.

**Severity:** Major (all three fix scope, not correctness). **Needs owner:** yes (the legal item and the F06 trims are product decisions).

**Effect on work units (est.):** tags only: 0 units, 0 days. F06 trims: -2 to -3 units, F06-14 shrinks from M to S, about -6 to -9 session-days. `issue_support`/`issue_stats` move: +2 units, +2 session-days. Cutting trial-abuse hashing: -2 units (the migration and matcher). F06 split adds 1 contract file pair (est. +1 unit). Net about -1 to -2 units.
**Effect on the explorer (est.):** domains stay 6 (06 files share domain key `06`); a new `tier` facet (launch, GA, later) is added from the tags. Tables +2 (`issue_support`, `issue_stats`), -1 (`field_requirement_exemptions`), -3 if the trial-abuse tables are cut (369 to 367 before DEC-3 and DEC-5 effects). Columns about -25 +20 on `issues` split, -15 on trims.

---

## DEC-5 DDL source of truth, migration manifest, explorer scope rules

**Findings:** P-B3a to P-B3g, I-B2a, D-M10, S8-06a, N-01 to N-04 (T10).

The generated `ddl` blocks (01 l.2086, 02 l.1489, 06 l.4480, also 03, 04, 05) are the origin of 21 hard failures (`RESOLUTION.md`) and 44 more duplicate names in 03-05. They are produced from a parser, appended to design docs, and not run.

| Option | What | Cost | Risk |
|---|---|---|---|
| A (recommended) | Move the six `ddl` blocks to `docs/db/ddl/0N-*.sql` (generated, not hand-edited); `extract.py` reads them; CI step "apply all DDL to an empty PG16": `CREATE TABLE` from `schema.json`, then each statement, fail on any error. I ran exactly this to produce the list (scripts were in a temp folder, not committed). Add `migrations-order.md` manifest with a lint that every table appears once and in dependency order; collapse 0023+ patches into the baseline because nothing has shipped. Extractor fixes: no Std `workspace_id` on INST tables, `oauth_tokens` rows, PK parsing for `issues` and `mcp_usage_log`, index attribution | 2 units (CI step, manifest lint) | doc diff is large once, then stable |
| B | Fix statements in place (the `APPLY-PLAN.md` "apply now" list) and keep the blocks in the docs | 0 units | the blocks drift again at the next regeneration |
| C | Hand-write migrations now | large | duplicates the design docs |

Do B first (it is mechanical and needed anyway), then A.

**Severity:** Major for the process; the 21 failures are Blocker until fixed, and they are fixed by "apply now".
**Needs owner:** yes (A moves content out of the design docs).

**Effect on work units (est.):** +2 units (F00 or tooling: PG16 apply CI, manifest lint). 0 critical path.
**Effect on the explorer (est.):** after the extractor fix and apply-now AN-04: blank-type columns 52 to 0 (02: 31, 06: 16, 03: 5; see `APPLY-PLAN.md` AN-04); tenant-scope tables 330 to 327 and instance 22 to 25; composite tenant FKs 457 to 455 (two FKs to `deployment_licences` become plain); columns net 5,275 (`workspace_id` -3 on three INST tables, `oauth_tokens` +3); indexes 822 (the extractor already de-duplicates the repeated statements); tables 369.

---

## Smaller owner choices found while verifying

Recommended answer first; each can ride with the DEC it names.

| Id | Question | Recommended | With |
|---|---|---|---|
| Q1 | IdP linking (I-M5): link by email through a tenant realm? | never, unless domain verified or issuer in `auth.trusted_issuers`; never set `email_verified_at` from a tenant realm | DEC-1 |
| Q2 | Member suspend and remove (I-M6): revoke keys, grants, sessions? | revoke on remove and suspend, no revival on unsuspend | DEC-1 |
| Q3 | Escalation on role assignment and elevation (I-M8) | granter must hold every atom granted at that scope; `owner` never eligible | DEC-1 |
| Q4 | Quota (P-M3): do seeded rules and `git_mapping`/`channel_route` count against Free? | exempt `system`, `git_mapping`, `channel_route` and seeded rules; pause only user automations at the limit | DEC-4 |
| Q5 | One key model (P-M8): `tenant_data_keys` or per-row KMS wrapping? | `tenant_data_keys` for payloads, one shared helper for config secrets | DEC-3 |
| Q6 | Kill switch `f06.gates_enforce` (W-M4) | keep, with an expiry (default 24 h) and one audit row per use | DEC-4 |
| Q7 | Role deletion lockout (W-M11) | block deletion while a transition references the role; no cascade | DEC-4 |
| Q8 | Estimate scale (D-M12) | scale on the team with a conversion job on change | DEC-4 |
| Q9 | Webhook spec (P-B1) | 06 4.1 and 4.3 say "F19 normative, see there" and delete the duplicate rules; CI diff of header and signing-string contract | DEC-4 |
| Q10 | Non-interactive gated moves (W-M12) | rule, git and macro moves that fail a gate fail without partial writes and surface on the run log | DEC-4 |
