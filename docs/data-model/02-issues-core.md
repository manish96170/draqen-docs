# Data model v0.4 (interview patches Nov 17, on top of the Nov 16 reconciliation): 02 issues-core

Change log: v0.4 applies `96-interview-patches.md` P02: S1 issue security levels (four new tables, `issues.security_level_id`, predicate layer L1b, section 3.28), file retention importance (`files.importance`), delete/archive defaults and undo/trash/depth confirmation (D-issues-7 resolved), dashboard-safe level column for 04 rollups. v0.3 = Nov 16 reconciliation.

Domain: issues, issue types, keys, assignees, labels, components, relations, comments, reactions, mentions, files/attachments, checklists, worklogs, subscribers, drafts, templates, issue events, history versions, undo, merges, external refs. `team_issue_types` is owned by 03 and `issue_shares` by 01 (reconciliation R1, R2); this file only references them. Follows `00-conventions.md` section 3. Postgres 16+. Supersedes `11-data-model.md` sections 3.4, 3.14, 3.17 (issue types), 6.2-6.6 for the tables listed here.

## 0. Problem, goals, non-goals (round 3, DEC-4)

- **Problem.** The issue is the hottest row in the product (about 1M rows per workspace, written by people, rules, imports, sync and the SLA engine). Every counter, rollup, SLA clock and sync stamp used to live on that one row and in one set of per-workspace locks, so a comment or a timer tick dirtied the row every list query reads.
- **Goals.** One narrow, mostly immutable `issues` row; derived counters and support clocks in two 1:1 side tables (`issue_stats`, `issue_support`); one global lock order (3.1) so no two transaction shapes can deadlock; all behaviour that must hold (workflow validity, security level, depth, counters) enforced in the database, not only in the service; every list answered by an index tied to a named query.
- **Non-goals.** No sharding of one workspace; no per-field history table (history is `issue_events` plus `issue_text_versions`); no database-level full-text beyond the generated `search` column; no cross-workspace issue sharing. Rollups stay `later` (F04, R2-S3).
- **Design in brief (read this first).** `issues` holds identity, workflow position, people, dates, `custom` JSONB and the sync stamp. `issue_stats` (3.6b) holds counters and rollups; `issue_support` (3.6a) holds SLA, demand and reply timestamps. Both are written only by their owner service in the same transaction as the cause, and neither bumps `issues.updated_at` or allocates a `sync_id`. Allocation order of the four hot per-workspace rows is fixed in 3.1.
- **Tiers.** Every table heading carries `**Tier:**` (`launch`, `GA`, `later`). 29 launch, 3 GA (`issue_drafts`, `issue_templates`, `issue_merges`), 2 new launch tables from DEC-4. All new behaviour is off by default (flag or entitlement).

Conventions used below:
- `LIVE` = `deleted_at IS NULL AND archived_at IS NULL`.
- "tenant FK" = composite FK `(workspace_id, x_id) -> x(workspace_id, id)`. Users are global; user references use a composite FK `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)` (owned by 01). Members are never hard-deleted, only status-changed, so history keeps resolving (see Requests).
- `actor_type` values everywhere (R6): `user`, `api_key`, `app`, `rule`, `loop`, `integration`, `sync`, `import`, `system`, `share_link` (S9; one spelling in every table, envelope and GUC `app.actor_type`; `actor_kind` does not exist, S16). An inbound email is attributed to the (possibly `stub`) customer user with `source='email'`, so there is no `email` actor.
- Request context (R22, specified by 01 section 4.5): the request runs in one transaction as the NOBYPASSRLS role `draqen_app` (workers that claim as `draqen_system` run tenant work after `SET LOCAL ROLE draqen_app`) and sets the transaction-local GUCs `app.workspace_id`, `app.user_id`, `app.member_type` (`internal`/`customer`/`guest`), `app.actor_type` through `app.set_context`. The GUC is a bug guard, not a security boundary (any SQL can set it); the boundary is parameterised SQL, role separation and the zero-rows test (a bare session sees zero rows in every tenant table). A missing `app.member_type` fails closed (treated as `customer`).
- RLS on every table: `ENABLE` + `FORCE ROW LEVEL SECURITY`, policy `tenant_isolation USING (workspace_id = nullif(current_setting('app.workspace_id', true), '')::uuid) WITH CHECK (same)` (fails closed to zero rows when the GUC is unset or empty; pre-tenant lookups go through the definer functions of 01 section 4.5, never a second permissive policy). Extra guards are noted per table.
- Every table has `created_at timestamptz not null default now()`; those with `updated_at` use the shared `set_updated_at()` trigger. Not repeated in column tables unless special.

## 1. Scope and decisions

Covered tables (34 after DEC-4: v0.4 added the four S1 tables, round 3 adds `issue_support` and `issue_stats`): `issues`, `issue_types`, `issue_type_rules`, `resolutions`, `team_counters`, `issue_assignees`, `labels`, `issue_labels`, `components`, `issue_components`, `issue_relations`, `issue_subscribers`, `comments`, `reactions`, `mentions`, `files`, `attachments`, `checklist_items`, `worklogs`, `issue_drafts`, `issue_templates`, `issue_events`, `issue_text_versions`, `issue_undo_entries`, `issue_merges`, `external_refs`, `security_levels`, `security_level_owners`, `security_level_members`, `security_default_rules`.

Referenced, not owned: `team_issue_types` (03, R2), `issue_shares` (01, R1), `workspace_sync` (06, R7), `issue_sla` / `sla_pause_rules` (05), `issue_versions` (04), `team_key_aliases` (01, R13).

| # | Decision | Source |
|---|---|---|
| 1 | Key = team key + number; counter per team in `team_counters`; numbers never reused; moves give a new number and keep the old key as a redirect | R3.1, 11 s4.8, 12 s2 |
| 2 | Priority fixed 5 levels (0 none, 1 urgent, 2 high, 3 medium, 4 low); names/colours via terminology (03) | R3.3 |
| 3 | Multi-assignee table; `issues.assignee_id` mirrors the primary | R3.2 |
| 4 | Core fields on the row; dates/effort/versions/env exist but are `visible=false` in default blueprint (field_configs, 03) | R3.2 |
| 5 | Components in Phase 1, default assignee applied on create | R3.4 |
| 6 | Issue types: workspace-level, per-language names, hierarchy level, parent/child via `issue_type_rules`; enabled per team with a workflow | 11 s3.17, 6.7 |
| 7 | Status must belong to the workflow resolved for (team, type) | 11 s6.7 |
| 8 | Rich text = `*_json` canonical (`{schema:1, doc}`) + `*_text` derived, written in the same tx | ADR-007 |
| 9 | Custom field values in `issues.custom jsonb` (no EAV); role fields are user/multiuser custom fields | R5.1, issue-detail 4.1 |
| 10 | Comments: internal/external, threads (one level), edit/delete/resolve, inline anchors, reactions; each feature admin-disable-able (setting, enforced in service) | issue-detail s6 |
| 11 | Customer visibility (S7, same text in 05 s7.2): the hide label (and its child labels) always wins; otherwise the issue is visible if an active explicit `issue_shares` grant exists for the viewer (user or their organisation), which overrides mode, filter and `visibility='internal'`, OR `visibility='customer_shared'` AND mode (`org`: `customer_id = :cust`; `own`: `reporter_id = :user`) AND `customers.visibility_filter` AST; appended server-side to every query | R8.3, ADR-008, 12 s5, 99 S7 |
| 12 | Files: default 10 MB, workspace max 25 MB, instance hard cap 100 MB; `Scanner` hook, noop first | R9.3 |
| 13 | Both estimate styles: points + original/remaining/spent seconds; worklogs roll up transactionally | 11 s6 decision 2 |
| 14 | Duplicate = relation + move to Duplicate status per team setting `duplicate_behavior` | issue-detail s11 |
| 15 | `issue_events` append-only, monthly partitioned; single source for activity, webhooks, rules, notifications, analytics | 11 s4.3, 00 s2 |
| 16 | Origin tracking `native/imported/synced`, `origin_source`, `import_job_id`, system label "Migrated"; ids in `external_refs` | 12 s14, R13 |
| 17 | Soft delete 30 days (trash) then purge; undo toast via `issue_undo_entries` (24 h) | issue-list s4, 11 s1 |
| 18 | Keyset pagination only; every list sort has a partial index (section 5) | 12 s4 |
| 19 | Drafts server-side, 30-day expiry | issue-create s4 |
| 20 | `issue_shares` lives in 01 (R1) and `team_issue_types` in 03 (R2); `statuses.pauses_sla` does not exist (R3): SLA pause is `sla_pause_rules` (05); this file never reads it | 99 R1-R3 |
| 21 | `sync_id` comes from `workspace_sync` (06) inside the transaction; no global sequence (R7) | 99 R7, events 1.4 |
| 22 | `issues.customer_id` is the customer organisation the ticket belongs to and the only org link (S6); `reporter_customer_id` does not exist (derive the reporter's org from their membership); the creator column is `created_by_id` (renamed from `creator_id` on Nov 20, batch 14, D-DB-3 b: one actor scheme; pairs with `created_by_type`; the API still exposes `creator`) | 99 S6, 01 s4.4, 05 R-3 |
| 23 | Event and permission names are exactly the catalogue names; the few missing ones are in `catalogs/addenda/02-*.md` | 99 R12 |
| 24 | Issue security levels (S1): named workspace-wide levels with allowed users, groups, roles and dynamic subjects (`reporter`, `assignees`, `customer_admins_of_issue_customer`); level owners manage membership of their level; only `security.level.assign` holders (Owners, Admins) put an issue in or out of a level; Owners and Admins override all levels while `security.admins_see_all` is true (default), otherwise only Owners | S1, D-perm-15, 98 batch 6 |
| 25 | The security predicate is fragment L1b of the central visibility function (01 4.4), ANDed after team privacy and before the member-type layer, no post-filtering anywhere; 404 for non-members | S1 section 3, P01.3 |
| 26 | Restricted issues are fully hidden; dashboards return visible counts only at launch (R2-S11: the hidden-count figure and `security.show_hidden_counts` are not launched, default false); rollups of ancestors exclude children of a different level | S1 section 4, P02.4 |
| 27 | Delete defaults: archive for all internal roles that can edit, delete (trash, 30 days) for Developer lead and Admin (and Owner), permanent purge Admin (and Owner); depth 5, undo 24 h, trash 30 days confirmed | D-perm-13, D-issues-7 (98 batches 2 and 3) |
| 28 | Retention importance (`normal`/`not_important`/`keep`) applies to `files` only; comments and issues cannot be marked; `keep` is exempt from every age purge | D-sd-11 / D-auto-7 (98 batch 4), P02.3 |

## 2. ERD

```mermaid
erDiagram
  teams ||--|| team_counters : numbers
  teams ||--o{ team_issue_types : "enables (03)"
  issue_types ||--o{ team_issue_types : "enabled in (03)"
  issue_types ||--o{ issue_type_rules : "parent/child"
  workflows ||--o{ team_issue_types : "bound (03)"
  teams ||--o{ issues : owns
  issue_types ||--o{ issues : typed
  statuses ||--o{ issues : "current status"
  resolutions ||--o{ issues : resolved_as
  issues ||--o{ issues : "parent of"
  issues ||--o{ issue_assignees : has
  issues ||--o{ issue_labels : tagged
  labels ||--o{ issue_labels : used
  issues ||--o{ issue_components : in
  components ||--o{ issue_components : used
  issues ||--o{ issue_relations : "from"
  issues ||--o{ issue_subscribers : watched
  issues ||--o{ issue_shares : "shared (01)"
  issues ||--o{ issue_merges : "merged into"
  issues ||--o{ comments : has
  comments ||--o{ comments : "thread"
  issues ||--o{ attachments : has
  comments ||--o{ attachments : has
  files ||--o{ attachments : stored
  issues ||--o{ checklist_items : has
  issues ||--o{ worklogs : has
  issues ||--o{ issue_text_versions : history
  issues ||--o{ issue_events : logs
  issues ||--o{ issue_undo_entries : undo
  issue_types ||--o{ issue_templates : "per type"
  issues }o--o| projects : in
  issues }o--o| milestones : in
  issues }o--o| cycles : in
  issues }o--o| customers : "reporter org"
  issues }o--o| intake_sources : via
  issues ||--o| issue_sla : "timers (05)"
  issues }o--o| import_jobs : imported_by
  issues ||--o{ external_refs : "ids elsewhere"
  comments ||--o{ reactions : react
  comments ||--o{ mentions : mention
  security_levels ||--o{ issues : restricts
  security_levels ||--o{ security_level_members : allows
  security_levels ||--o{ security_level_owners : managed_by
  security_levels ||--o{ security_default_rules : default_for
  groups ||--o{ security_level_members : subject
  roles ||--o{ security_level_members : subject
  teams ||--o{ security_default_rules : scope
  issue_types ||--o{ security_default_rules : scope
  projects ||--o{ security_default_rules : scope
```

## 3. Tables

### 3.1 `team_counters`
**Tier:** launch

Purpose: per-team issue number allocator (numbers are unique and increasing; gaps are allowed, R2-O2).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| team_id | uuid | no | | PK |
| next_number | bigint | no | 1 | `CHECK (next_number >= 1)` |
| updated_at | timestamptz | no | now() | |

PK `(team_id)`; tenant FK `(workspace_id, team_id) -> teams`. Row created lazily: allocation = `INSERT ... ON CONFLICT (team_id) DO NOTHING; UPDATE team_counters SET next_number = next_number + n WHERE team_id=$1 RETURNING next_number - n AS first`. Runs inside the create tx, as late as possible (after validation and the gate dry-run, R2-O2); numbers are unique and increasing and the contract no longer promises gap-free numbers (a failed later step may skip one). The first allocation for a team also calls `teams.lock_key(team_id)` (01) so the key becomes immutable. Bulk import reserves a block of n in one statement. Row lock serialises creates per team (~1-2 ms; fine at 500 creates/min; bulk import uses blocks). Indexes: PK only. RLS: standard. Retention: lives as long as the team. Events: none. Permissions: none (internal).

**Lock order (DEC-2, binding for 01, 02, 03 to 06 and every F doc).** Four per-workspace rows are held until commit (`config_drafts`/`config_epochs`, `team_counters`, `workspaces` epoch rows, `workspace_sync`) plus the status row and the issue rows. Every transaction acquires locks in this order, never reversed; a transaction uses a subset.

| Step | Lock | Taken by | Rule |
|---|---|---|---|
| 1 | `config_drafts` row `FOR UPDATE`, `config_epochs` row | admin publish (F06 RULE-56) | never in the same transaction as steps 3 to 4 |
| 2 | status and workflow row `FOR KEY SHARE` | every issue write that sets or checks a status | `FOR UPDATE` only in the final status-deletion or workflow-rebind transaction; `issues_status_guard` rejects soft-deleted statuses |
| 3 | `team_counters` row | create, move | several teams: ascending `team_id`; after validation and the gate dry run (R2-O2) |
| 4 | `issues` rows | batch, rollup | ascending `id`; ancestors child to root; `team_issue_counts` upserts sorted by `(team_id, status_category)` |
| 5 | other domain rows (comments, relations, subscribers) | handlers | none of steps 1 to 4 after these |
| 6 | `audit_chain_heads` | not on the request path | removed by the async sealer (06 12.2): `audit.write()` only inserts an unsealed row |
| 7 | `workspaces.roles_epoch` and per-subject epoch rows | access-changing transactions only | once per transaction, batched (01 3.1.2) |
| 7a | limiter class (`ops.limiter_merge`, `Engine.Attach` hooks) | api-profile limiter (api #98) | after steps 1 to 7, before step 8; `Attach` must be the first call of a read-write tenant transaction; the `PgStore` and `APIStore` opposite-order deadlock is an open follow-up |
| 8 | `workspace_sync` via `NextSyncID` | every write that is visible to sync | **last statement** of the transaction; one id per chunk, never per row; only inserts into history, outbox and `change_log` may follow |

**Advisory lock classes outside the issue path (added Dec 9 2026, batch 14 part 4; review needed).** Both classes live in their own transactions and never combine with steps 1 to 8 or with each other:

| Class | Key | Taken by | Position |
|---|---|---|---|
| `translation-budget:<ws>:<yyyy-mm>` | `pg_advisory_xact_lock(hashtextextended(key, 0))` | `Reserve` in `internal/translation/store` (F24-09, api #112) | first statement of the Reserve transaction; then the `translation_usage` row of `(workspace, month, provider)` through one `INSERT ... ON CONFLICT` that does the cap check and the update, and the refusal read under the same lock. `Commit` takes only the `translation_usage` row lock (one upsert) and **never** the advisory lock. No other lock is held while waiting. |
| `usage.cross:<ws>:<resource>:<period>` | same function | `stageCrossings` in `internal/platform/usage` (`pg_cross.go`) | inside the usage flush transaction, after the `usage_counters` upserts of the batch and before the read of the stored total and the `usage_events` insert; several specs of one batch are taken sorted by `(resource, period)`. Serialises two flushes that add to different component metrics of one limit. |

Open: confirm that no code path holds a `usage.cross` or `translation-budget` lock while taking a step 3 to 8 lock, and add both classes to the lock-order CI test pairs. The advisory key strings are the contract; a rename changes the serialisation domain.

Consumers (`usage_counters`, `consumer_inbox`) run in their own transactions, upsert sorted by key and never combine with steps 3 to 8. User-private state (read, unread, snooze) uses a per-user cursor row, not `workspace_sync` (built by U65 as the table `user_cursors`, 06 9.7a). **As of Dec 4 2026 the per-user cursor is NOT built** (F00-U65 is open in batch 8 as PR #66, not merged; no per-user cursor table exists on main). CI: a lock-order test runs pairs of the six transaction shapes (create, move, bulk status change, comment, access change, publish) concurrently under `lock_timeout = 2s` and expects no deadlock; a lint rejects a call to `NextSyncID` that precedes `audit.write` or any step-3/4 statement in the same function.

### 3.1b `team_issue_counts` (exact counters for sidebar and team counts)
**Tier:** launch

> **Spike patch (Nov 19), S8 H6 and 'Final recommended predicate shape', Counts.** Exact live counts of a 100k-row team measured p95 65-262 ms (c=1) and 1.1-3.1 s (c=32); badges for all visible teams p95 199-1,416 ms. With this table plus a live count of the restricted rows: count p95 5-12 ms (c=1), badges 13-79 ms, **0 mismatches in 60 random (principal, team) comparisons**.

Purpose: number of LIVE issues (not deleted, not archived) per team and status category **with `security_level_id IS NULL` only**. Rows with a level are never counted here, so the counters leak nothing; the restricted part is counted live per request through `ix_issues_security_team` and L1b (3.28.6).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | tenant FK `(workspace_id, team_id) -> teams` |
| team_id | uuid | no | | PK part |
| status_category | text | no | | PK part; `CHECK (status_category IN ('triage','backlog','unstarted','started','completed','canceled'))` |
| n | bigint | no | 0 | `CHECK (n >= 0)` |

```sql
CREATE TABLE team_issue_counts (
  workspace_id    uuid   NOT NULL,
  team_id         uuid   NOT NULL,
  status_category text   NOT NULL CHECK (status_category IN ('triage','backlog','unstarted','started','completed','canceled')),
  n               bigint NOT NULL DEFAULT 0 CHECK (n >= 0),
  PRIMARY KEY (team_id, status_category),
  FOREIGN KEY (workspace_id, team_id) REFERENCES teams (workspace_id, id)
);
ALTER TABLE team_issue_counts ENABLE ROW LEVEL SECURITY; ALTER TABLE team_issue_counts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON team_issue_counts USING (workspace_id = current_setting('app.workspace_id')::uuid) WITH CHECK (workspace_id = current_setting('app.workspace_id')::uuid);
```
**Maintenance (same transaction as the issue write, never async).** Each change of `(team_id, status_category, LIVE, security_level_id IS NULL)` applies `INSERT INTO team_issue_counts (workspace_id, team_id, status_category, n) VALUES ($ws,$t,$c,$delta) ON CONFLICT (team_id, status_category) DO UPDATE SET n = team_issue_counts.n + EXCLUDED.n`, once per distinct (team, category) per statement. Triggering changes: insert, soft delete and restore, archive and unarchive, status-category change (`issues_status_guard`), team move (decrement old team, increment new), `security_level_id` set or cleared (including the cascade job `issues.apply_security_level`), purge of trash (only rows still counted). Implemented as **three** statement-level triggers, because Postgres rejects transition tables on a trigger with more than one event: `issues_counts_ins` (AFTER INSERT, `REFERENCING NEW TABLE AS n`), `issues_counts_upd` (AFTER UPDATE, `REFERENCING OLD TABLE AS o NEW TABLE AS n`), `issues_counts_del` (AFTER DELETE, `REFERENCING OLD TABLE AS o`). Each groups its rows by (team, category) and applies one upsert per group, groups sorted by `(team_id, status_category)` so concurrent statements lock in the same order (verified on PG16: the combined form fails with 'transition tables cannot be specified for triggers with more than one event'). Bulk statements and jobs (import, `issues.reassign_open`, `MoveBatch`) cannot bypass it and issue one upsert per group. No new domain event is emitted (counters are derived state; the issue events that cause the change are the existing ones). Rows are created lazily; a missing row reads as 0. Index: the PK only. RLS: standard. Retention: dropped with the team (purge).

**Reads.** `((SELECT coalesce(sum(n),0) FROM team_issue_counts WHERE workspace_id=$ws AND team_id=$t AND status_category IN (...)) + (SELECT count(*) FROM issues i WHERE i.workspace_id=$ws AND i.team_id=$t AND i.security_level_id IS NOT NULL AND i.deleted_at IS NULL AND i.archived_at IS NULL AND i.status_category IN (...) AND <L1b>))::bigint`; sidebar badges sum the same per visible team (client cache 30 s, F26 8.8). Counts with any other filter keep using the capped live count of section 5.

**Reconciliation.** Job `issues.reconcile_team_counts` (nightly, class W; recomputes every (team, category) from `issues` and corrects drift in batches; any drift is logged and increments the metric `issues_team_counts_drift`, a non-zero drift is a bug). **Registered in the 06 job registry (Nov 19): `data-model/06` 24.2 and 28.13.9** (queue `jobs-bulk`, class W, owner 02, idempotent, dry run); it runs next to `issues.reconcile_rollups`.

Risk (not measured by S8): a hot team takes one row-lock per (team, category) at commit; if p99 on creates in one team shows lock waits, split the counter into `slot` shards (`PRIMARY KEY (team_id, status_category, slot)`, `slot = random(0..7)`, read sums all slots). Decision deferred to the first load test.

### 3.2 `issue_types`
**Tier:** launch

Purpose: workspace-level configurable types; names are data (per language).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| key | text | no | | slug `^[a-z][a-z0-9_]{1,31}$`, immutable; unique per workspace |
| name | jsonb | no | | `{"en":"Bug","es":"Error"}`; must contain the workspace default language; `jsonb_typeof='object'` |
| plural_name | jsonb | no | | same shape |
| description | text | yes | | |
| icon | text | no | `'circle'` | icon key from the icon set |
| color | text | no | `'#6b7280'` | `CHECK (color ~ '^#[0-9a-fA-F]{6}$')` |
| level | smallint | no | 1 | hierarchy: higher = bigger (2 epic, 1 issue, 0 sub-issue); `CHECK (level BETWEEN 0 AND 9)` |
| allow_top_level | boolean | no | true | false for sub-issue-only types |
| default_customer_visible | boolean | no | false | initial `issues.visibility` for this type ("visible to customer default per type") |
| is_system | boolean | no | false | seeded by blueprint, not deletable |
| position | int | no | 0 | |
| archived_at | timestamptz | yes | | archived types cannot be chosen; existing issues keep them |
| version | int | no | 1 | |
| updated_at | timestamptz | no | now() | |

Constraints: `unique(workspace_id, id)`, `unique(workspace_id, key)`. Indexes: unique key (type lookup by API key); `(workspace_id, position) WHERE archived_at IS NULL` (type picker). RLS: standard. Retention: never hard-deleted when issues reference it (archive). Events: `issue_type.created`, `issue_type.updated`, `issue_type.archived` (audit_log, not issue_events). Permissions: `issue_type.manage`, `issue_type.read`. Edits are immediate through the existing issue-type model (the `version` check and the audit events above, F04 D-F04-3 and F06 D-F06-3); `03` has no `issue_types` draft domain and none is added. Owner-approved Dec 5 2026 (`features/DECISIONS-ANSWERED.md` batch 44, B44-11); this replaces the earlier sentence "Changes go through config draft/publish (03)".

### 3.3 `issue_type_rules`
**Tier:** launch

Purpose: which type may be a child of which.

| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| parent_type_id | uuid | no | tenant FK `issue_types` |
| child_type_id | uuid | no | tenant FK `issue_types` |

PK `(parent_type_id, child_type_id)`; Index `(child_type_id)` (reverse lookup: "which parents allowed for this type"). Check in service: `child.level <= parent.level`; same type may nest in itself (e.g. Sub-issue -> Sub-issue) only up to `issues.max_sub_issue_depth` (workspace setting, default 5). RLS standard. Events/permissions: as `issue_types` (hierarchy edits emit `issue_type.updated` with `allowed_parent_ids`/`allowed_child_ids`).

### 3.4 `team_issue_types` (owned by 03, reference only; R2)
Not defined here. Exact columns per R2 (03 section 3.6 holds the DDL): `workspace_id, team_id, issue_type_id, workflow_id, enabled, position, default_template_id null, sla_policy_id null` (03's file currently also carries `id`, `sort_key`, `version` and names the flag `is_enabled`; where 03's final text differs from R2 the column list in 03 wins and only the trigger below changes). Unique `(team_id, issue_type_id)`.

What this domain needs from it:
- `issues_status_guard` (3.6.4) resolves the workflow of an issue with `SELECT workflow_id FROM team_issue_types WHERE team_id = $1 AND issue_type_id = $2 AND <enabled flag>`; the lookup uses 03's unique index.
- FKs *into* this domain: `team_issue_types.(workspace_id, issue_type_id) -> issue_types(workspace_id, id)` and `team_issue_types.(workspace_id, default_template_id) -> issue_templates(workspace_id, id)` (both targets have `unique(workspace_id, id)` here).
- Changing `workflow_id` while issues of that (team, type) exist requires 03's status-mapping job; 03 enforces it, and this domain only re-runs `issues.recompute_status_category` after the job.
- Events: `issue_type.team_enabled`, `issue_type.team_disabled` (03 emits). Permissions: `issue_type.enable`.

### 3.5 `resolutions`
**Tier:** launch

Purpose: configurable resolution values (Fixed, Won't fix, Duplicate ...) and triage decline reasons.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| kind | text | no | `'resolution'` | `CHECK in ('resolution','decline_reason')` |
| key | text | no | | slug, unique per `(workspace_id, kind)` |
| name | jsonb | no | | per language |
| system_key | text | yes | | `duplicate` (used by duplicate behaviour), `done`, `declined` |
| position | int | no | 0 | |
| archived_at | timestamptz | yes | | |

`unique(workspace_id, id)`, `unique(workspace_id, kind, key)`. Index `(workspace_id, kind, position) WHERE archived_at IS NULL`. Events: `resolution.created`, `resolution.updated`, `resolution.archived` (audit_log; added in `catalogs/addenda/02-events.md`). Permissions: `resolution.manage` (added in `catalogs/addenda/02-permissions.md`); reads need only `issue.read`.

### 3.6 `issues`
**Tier:** launch

Purpose: the core table. ~1M rows per workspace. **DEC-4:** the SLA, demand and reply-timestamp columns (`sla_next_due_at`, `sla_state`, `has_sla`, `demand_*`, `last_customer_reply_at`, `last_agent_reply_at`) moved to `issue_support` (3.6a) and the counters and rollups (`child_count`, `child_done_count`, `comment_count`, `external_comment_count`, `attachment_count`, `customer_attachment_count`, `time_spent_s`, `rollup_*`) moved to `issue_stats` (3.6b); API and event field names are unchanged. Other documents that name `issues.sla_state`, `issues.demand_*` or `issues.child_count` mean the side-table column (listed in `review/round3/triage-a/HANDOFF-TO-B.md`).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app UUIDv7 | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | no | | tenant FK `teams` |
| number | bigint | no | | from `team_counters`; `CHECK (number > 0)`; key = `teams.key \|\| '-' \|\| number` |
| client_id | uuid | yes | | **D-07 (batch 15):** client token for idempotent create and offline replay, **not** the PK (the server generates `id`). Unique per workspace and creator (see Constraints); a collision with a row the caller cannot read answers a generic `409` with no body. Null for server-created rows |
| issue_type_id | uuid | no | | tenant FK |
| title | text | no | | plain text as typed; `CHECK (char_length(title) BETWEEN 1 AND 500)` after trim |
| title_text | text | no | generated stored | `lower(btrim(regexp_replace(title, '\s+', ' ', 'g')))`; case-folded, whitespace-normalised copy used by the rule engine (`title contains`), duplicate hints and the trigram index without touching JSON (06 request); never written directly |
| description_json | jsonb | yes | | `{schema:1, doc}` (ADR-007), whitelisted nodes |
| description_text | text | yes | | derived, same tx; `CHECK (octet_length <= 1048576)` |
| acceptance_criteria_json / _text | jsonb / text | yes | | same |
| resolution_notes_json / _text | jsonb / text | yes | | same |
| status_id | uuid | no | | tenant FK `statuses`; trigger checks workflow (s4) |
| status_category | text | no | | denormalised copy of `statuses.category` (`triage,backlog,unstarted,started,completed,canceled`; values confirmed by 03); `CHECK` on the list; maintained by trigger `issues_status_guard` on `status_id` change and by the throttled job `issues.recompute_status_category` (enqueued by 03 when an admin changes a status category or deletes a status with replacement) |
| priority | smallint | no | 0 | `CHECK (priority BETWEEN 0 AND 4)` |
| priority_sort | smallint | no | generated stored | `CASE priority WHEN 0 THEN 5 ELSE priority END`; ascending = Urgent first, None last |
| assignee_id | uuid | yes | | primary assignee mirror; composite FK `workspace_members`; written only by trigger from `issue_assignees` |
| created_by_id | uuid | yes | | user who created the row (null when `created_by_type` is not `user`); composite FK `(workspace_id, created_by_id) -> workspace_members(workspace_id, user_id)`; used by the `own` condition (01 s4.4) |
| created_by_type | text | no | `'user'` | actor type list (R6) |
| reporter_id | uuid | yes | | the requester as a user: a customer user, a `stub` user for an unknown email sender (R9, D-sd-2), or staff; composite FK `workspace_members(workspace_id, user_id)` |
| customer_id | uuid | yes | | customer organisation the ticket belongs to (S6); tenant FK `(workspace_id, customer_id) -> customers(workspace_id, id)` (05); the `org` visibility mode, scope `customer` and the `same_customer` condition compare against it. The reporter's own org is not stored: it is the reporter's `workspace_members.customer_id` |
| requester_contact_id | uuid | yes | | tenant FK `customer_contacts` (05); contact record of the requester when one exists |
| merged_into_issue_id | uuid | yes | | set on the source of a ticket merge (`issue_merges`); self tenant FK; used for redirects |
| parent_id | uuid | yes | | self tenant FK; `CHECK (parent_id <> id)` |
| depth | smallint | no | 0 | parent depth + 1; trigger; `CHECK (depth BETWEEN 0 AND 9)` |
| project_id | uuid | yes | | tenant FK `projects` (04) |
| milestone_id | uuid | yes | | tenant FK `milestones` (04); trigger: milestone.project_id = project_id |
| cycle_id | uuid | yes | | tenant FK `cycles` (04); trigger: cycle.team_id = team_id |
| estimate_points | numeric(8,2) | yes | | `CHECK >= 0` |
| original_estimate_s | int | yes | | `CHECK >= 0` |
| remaining_estimate_s | int | yes | | `CHECK >= 0` |
| start_date | date | yes | | |
| due_date | date | yes | | `CHECK (start_date IS NULL OR due_date IS NULL OR start_date <= due_date)` |
| sort_key | text collate "C" | no | | fractional index, team-wide manual order (D-issues-1) |
| resolution_id | uuid | yes | | tenant FK `resolutions` |
| triage_state | text | yes | | null = never in triage; `CHECK in ('pending','snoozed','accepted','declined','duplicate')` |
| triage_entered_at | timestamptz | yes | | set when the issue enters the queue |
| triage_snoozed_until | timestamptz | yes | | |
| triaged_at | timestamptz | yes | | when accepted/declined/duplicate |
| triaged_by_id | uuid | yes | | composite FK `workspace_members` |
| channel | text | yes | | how the issue entered (R5): `CHECK in ('email','form','slack','api','web','import')`. Teams intake, rules and git-created issues use `api`; sync creates use `import`; `intake_sources.kind` (05) is the finer grain |
| intake_source_id | uuid | yes | | tenant FK `(workspace_id, intake_source_id) -> intake_sources(workspace_id, id)` (05) |
| started_at | timestamptz | yes | | first entry into a `started` status |
| completed_at | timestamptz | yes | | set on entry to category `completed`, cleared on reopen |
| canceled_at | timestamptz | yes | | same for `canceled` |
| is_support_item | boolean | no | false | support queue predicate (issue-list s11): `customer_id IS NOT NULL OR issue_support.sla_state <> 'none'`. A generated column cannot read another table, so the service sets it in the same transaction that sets `customer_id` or the first SLA timer (05 `sla.Recompute`); it flips rarely, so the row is not dirtied by timer ticks |
| visibility | text | no | `'internal'` | `CHECK in ('internal','customer_shared')`; initial from `issue_types.default_customer_visible` (customer-created issues: `customer_shared`); the customer predicate input |
| security_level_id | uuid | yes | | S1: the issue's security level; null = unrestricted. Tenant FK `(workspace_id, security_level_id) -> security_levels(workspace_id, id)` ON DELETE RESTRICT (3.28). Input of predicate layer L1b (3.28.6); set only by the create path, `security.level.assign` and the cascade job; sub-issues default to the parent's level; comments, attachments, worklogs and events inherit it (invariant 27); copied to `issue_events.payload.ctx.security_level_id` |
| custom | jsonb | no | `'{}'` | schema in 3.6.2 |
| origin | text | no | `'native'` | `CHECK in ('native','imported','synced')` |
| origin_source | text | yes | | `linear,jira,csv,github,...`; required when origin <> native |
| imported_at | timestamptz | yes | | |
| import_job_id | uuid | yes | | tenant FK `import_jobs` (06) |
| sync_id | bigint | yes | | allocated from `workspace_sync` inside the transaction (06 9.5, lock order step 8), set by the writer, never by a default; null until the first sync write; **not** bumped by counter-only, rollup, SLA or search-only updates; `fillfactor` 85 on the table keeps these updates HOT |
| source_lang | text | yes | | detected language of title/description (ADR-009), e.g. `en`, `pt-BR`; `CHECK char_length <= 10` |
| search | tsvector | no | generated stored | s3.6.3 |
| version | int | no | 1 | bumped by trigger on user-facing columns only (3.6.4); rich-text saves do **not** bump it (R2-O1) |
| content_version | int | no | 0 | R2-O1: bumped by `issuecontent.Put` (trigger-owned, never written by handlers) on every save of `description`, `acceptance_criteria` or `resolution_notes`; guards nothing on its own (each rich-text field has its own `expected_etag`), but lets clients tell content changes from scalar changes |
| archived_at | timestamptz | yes | | |
| archived_by_id | uuid | yes | | |
| deleted_at | timestamptz | yes | | soft delete (trash) |
| deleted_by_type / deleted_by_id | text / uuid | yes | | |
| created_at / updated_at | timestamptz | no | now() | `updated_at` is NOT bumped by counter/rollup/SLA/search-only updates (trigger compares user-facing columns); comments do not bump it |

Constraints:
- `unique(workspace_id, id)`; `unique(team_id, number)`; D-07: partial unique `(workspace_id, created_by_type, created_by_id, client_id) NULLS NOT DISTINCT WHERE client_id IS NOT NULL` (`ux_issues_client_id`; PostgreSQL 15 or later; AN-12 closed in batch 20: the clause makes the key apply to non-user actors whose `created_by_id` is NULL, so no `client_payload_hash` column is needed). `issues.id` is the table PK (globally unique); the create handler never accepts it from the client.
- Composite tenant FKs (all `(workspace_id, x_id) -> x(workspace_id, id)` unless noted; each target has `unique(workspace_id, id)`, verified against the owner's file):

| Column | Target (owner) | ON DELETE |
|---|---|---|
| team_id | `teams` (01) | RESTRICT |
| issue_type_id | `issue_types` (02) | RESTRICT |
| status_id | `statuses` (03) | RESTRICT (statuses are soft-deleted only) |
| resolution_id | `resolutions` (02) | RESTRICT |
| parent_id, merged_into_issue_id | `issues` (02) | RESTRICT / SET NULL (merged_into_issue_id) |
| project_id | `projects` (04) | SET NULL (project_id) |
| milestone_id | `milestones` (04) | SET NULL (milestone_id) |
| cycle_id | `cycles` (04) | SET NULL (cycle_id) |
| customer_id | `customers` (05) | SET NULL (customer_id) (S6) |
| requester_contact_id | `customer_contacts` (05) | SET NULL (requester_contact_id) |
| intake_source_id | `intake_sources` (05) | SET NULL (intake_source_id) |
| import_job_id | `import_jobs` (06) | SET NULL (import_job_id) |
| security_level_id | `security_levels` (02, 3.28.1) | RESTRICT |
| created_by_id, reporter_id, assignee_id, triaged_by_id, archived_by_id | `workspace_members(workspace_id, user_id)` (01; members are never hard-deleted) | RESTRICT |

  Column-list `SET NULL (col)` (PG15+) keeps `workspace_id` intact. FKs to 04/05/06 tables are added in migration `009_cross_domain_fks` (NOT VALID then VALIDATE) because those tables are created later; `workflow` consistency is a trigger, not an FK (3.6.4). No FK exists to `issue_sla`; 05 owns the timer rows and writes the `sla_*` columns.
- `CHECK (status_category = 'completed' OR completed_at IS NULL)`; `CHECK (status_category = 'canceled' OR canceled_at IS NULL)`.
- `CHECK (origin = 'native' OR origin_source IS NOT NULL)`.
- `CHECK (status_category IN ('triage','backlog','unstarted','started','completed','canceled'))`; `CHECK (sla_state IN (...))`; `CHECK (channel IS NULL OR channel IN (...))`; `CHECK (demand_customer_count >= 0 AND demand_request_count >= 0 AND demand_revenue_cents >= 0)`; `CHECK (merged_into_issue_id IS NULL OR merged_into_issue_id <> id)`.
- `CHECK (triage_state IS NULL OR triage_entered_at IS NOT NULL)`; `CHECK (triage_state <> 'snoozed' OR triage_snoozed_until IS NOT NULL)`.
- `CHECK (pg_column_size(custom) < 65536)`.

#### 3.6.1 Indexes (all partial on `LIVE` unless stated; each tied to a query)
Team lists (`GET /v1/issues?filter={team:..}&order_by=..`, `/teams/:key/issues/*`):
1. `ix_issues_team_manual (team_id, sort_key, id) WHERE LIVE` : All issues, manual order (default when manual used).
2. `ix_issues_team_prio (team_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE` : All issues default sort (priority then updated).
3. `ix_issues_team_updated (team_id, updated_at DESC, id DESC) WHERE LIVE` : order_by=updated_at (sync, recent).
4. `ix_issues_team_created (team_id, created_at DESC, id DESC) WHERE LIVE` : default API order.
5. `ix_issues_team_due (team_id, due_date, id) WHERE LIVE AND due_date IS NOT NULL` : order_by=due_date (nulls are served by a trailing query on the NULL range, or UI shows them last by a second keyset phase).
6. `ix_issues_team_status_manual (team_id, status_id, sort_key, id) WHERE LIVE` : board column / group by status, manual.
7. `ix_issues_team_status_prio (team_id, status_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE` : group-by-status, default sort.
8. `ix_issues_team_active_prio (team_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE AND status_category IN ('unstarted','started')` : Active tab (started + unstarted, issue-list s11).
9. `ix_issues_team_active_manual (team_id, sort_key, id) WHERE LIVE AND status_category IN ('unstarted','started')` : Active, manual.
10. `ix_issues_team_backlog_prio (team_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE AND status_category = 'backlog'` : Backlog tab.
11. `ix_issues_team_backlog_manual (team_id, sort_key, id) WHERE LIVE AND status_category = 'backlog'` : Backlog, manual.
12. `ix_issues_team_triage_queue (team_id, triage_entered_at, id) WHERE deleted_at IS NULL AND triage_state = 'pending'` : Triage tab, oldest first, and the count badge.
13. `ix_issues_triage_snooze (triage_snoozed_until) WHERE triage_state = 'snoozed'` : job un-snoozing items.
14. **Moved to `issue_support` (3.6a, DEC-4), same predicate on the side table:** `ix_issues_team_sla (team_id, sla_next_due_at, id) WHERE LIVE AND is_support_item AND sla_next_due_at IS NOT NULL` : Support queue, order_by=sla_due (items without SLA are fetched in a second keyset phase ordered by `last_customer_reply_at`). Companion `ix_issues_team_sla_state (team_id, sla_state, sla_next_due_at, id) WHERE LIVE AND sla_state IN ('at_risk','breached','paused')` : "Breaching soon", "Waiting on customer" (paused) queues.
15. `ix_issues_team_support_updated (team_id, updated_at DESC, id DESC) WHERE LIVE AND is_support_item` : Support queue Unassigned/All views (assignee filter via `NOT EXISTS issue_assignees`).
16. **Moved to `issue_support` (3.6a, DEC-4), same predicate on the side table:** `ix_issues_team_demand (team_id, demand_customer_count DESC, id DESC) WHERE LIVE AND demand_customer_count > 0` and `ix_issues_ws_demand_rev (workspace_id, demand_revenue_cents DESC, id DESC) WHERE LIVE AND demand_request_count > 0` : sort/group by demand and by revenue ("top requested" widget, 04).

Workspace-wide lists (workspace views, home widgets, search results, my issues):
17. `ix_issues_ws_updated (workspace_id, updated_at DESC, id DESC) WHERE LIVE` : workspace view default; "recently updated" widget.
18. `ix_issues_ws_prio (workspace_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE` : workspace view default sort.
19. `ix_issues_ws_due_open (workspace_id, due_date, id) WHERE LIVE AND due_date IS NOT NULL AND completed_at IS NULL AND canceled_at IS NULL` : "due soon" widget, overdue.
20. **Moved to `issue_support` (3.6a, DEC-4), same predicate on the side table:** `ix_issues_ws_sla (workspace_id, sla_next_due_at, id) WHERE LIVE AND sla_next_due_at IS NOT NULL` : "SLA at risk" widget, cross-team queue.
21. `ix_issues_creator (workspace_id, created_by_id, created_at DESC, id DESC) WHERE LIVE AND created_by_id IS NOT NULL` : My issues > Created; `own` condition.
22. `ix_issues_reporter (workspace_id, reporter_id, created_at DESC, id DESC) WHERE LIVE` : Reported by me. Customer `own` mode: `ix_issues_cust_own (workspace_id, reporter_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL AND visibility = 'customer_shared'` (requested by 05 s7.3).
23. `ix_issues_assignee (workspace_id, assignee_id, updated_at DESC, id DESC) WHERE LIVE AND completed_at IS NULL AND canceled_at IS NULL` : primary-assignee open lists, group-by-assignee counts, board swimlanes. (My issues > Assigned uses `issue_assignees` below.)

Relation links:
24. `ix_issues_parent (parent_id, sort_key, id) WHERE parent_id IS NOT NULL AND deleted_at IS NULL` : sub-issue list, nested view, progress rollups.
25. Planning lists, as requested by 04 (all `workspace_id`-first): `ix_issues_project_sort (workspace_id, project_id, sort_key, id) WHERE deleted_at IS NULL AND project_id IS NOT NULL` : project issue list manual order; `ix_issues_project_prio (project_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE AND project_id IS NOT NULL` : project list default sort; `ix_issues_project_cat (workspace_id, project_id, status_category) WHERE deleted_at IS NULL AND project_id IS NOT NULL` : rollup counters; `ix_issues_milestone (workspace_id, milestone_id, sort_key, id) WHERE milestone_id IS NOT NULL AND deleted_at IS NULL` : milestone progress; `ix_issues_cycle_sort (workspace_id, cycle_id, sort_key, id) WHERE deleted_at IS NULL AND cycle_id IS NOT NULL` : cycle list, rollover; `ix_issues_cycle_prio (cycle_id, priority_sort, updated_at DESC, id DESC) WHERE LIVE AND cycle_id IS NOT NULL` : cycle default sort; `ix_issues_cycle_status (workspace_id, cycle_id, status_id) WHERE deleted_at IS NULL AND cycle_id IS NOT NULL` : burndown snapshot; `ix_issues_team_cat (workspace_id, team_id, status_category) WHERE deleted_at IS NULL` : team stock rollups (04 `daily_issue_stats`).
26. `ix_issues_cust_org (workspace_id, customer_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL AND visibility = 'customer_shared'` : customer org-mode "My organisation's tickets" (05 s7.3) and `customer_id` FK; `ix_issues_customer (customer_id, updated_at DESC, id DESC) WHERE LIVE AND customer_id IS NOT NULL` : staff customer-detail tickets tab (all visibilities).
27. `ix_issues_contact (requester_contact_id) WHERE requester_contact_id IS NOT NULL` : contact history (FK index). `ix_issues_merged_into (merged_into_issue_id) WHERE merged_into_issue_id IS NOT NULL` : merge redirect (FK index).
28. FK and admin-impact indexes: `ix_issues_type (issue_type_id)`, `ix_issues_status (workspace_id, status_id) INCLUDE (issue_type_id)` (F06: status-deletion batches grouped per type; replaces the plain `(status_id)` FK index, the tenant FK is still served), `ix_issues_resolution (resolution_id) WHERE resolution_id IS NOT NULL`, `ix_issues_import_job (import_job_id) WHERE import_job_id IS NOT NULL`, `ix_issues_intake_source (intake_source_id) WHERE intake_source_id IS NOT NULL`, `ix_issues_triaged_by (workspace_id, triaged_by_id) WHERE triaged_by_id IS NOT NULL`, `ix_issues_ws_updated_asc (workspace_id, updated_at, id) WHERE deleted_at IS NULL` (04 flow recompute and sync, ascending scan). The `team_id`, `parent_id`, `assignee_id`, `created_by_id`, `reporter_id` and `customer_id` FKs are covered by indexes 1-12, 24, 23, 21, 22, 26. Used for type changes, status deletion impact counts and import rollback.
29. `ix_issues_origin (workspace_id, origin_source, id) WHERE origin <> 'native'` : filter `origin: imported`.
30. `ix_issues_archived (team_id, archived_at DESC) WHERE archived_at IS NOT NULL AND deleted_at IS NULL`; `ix_issues_trash (workspace_id, deleted_at) WHERE deleted_at IS NOT NULL` : archive view, trash view and purge job.

Search/key/custom:
31. `ix_issues_key_prefix (team_id, (number::text) text_pattern_ops)` : typing `DQ-12` / `enc12` -> parse team key + number prefix; exact key lookup uses `unique(team_id, number)`.
32. `ix_issues_search USING gin (search) WHERE deleted_at IS NULL` : full-text.
33. `ix_issues_title_trgm USING gin (title_text gin_trgm_ops) WHERE deleted_at IS NULL` : **Spike patch (Nov 19), S8 H9: no longer used for title search.** Server-side quick search and `title contains` compile to FTS **prefix** on index 32: `search @@ to_tsquery('simple', :prefix || ':*')` ordered by `updated_at` (p95 0.7-4.4 ms c=1, 2-37 ms c=8; trigram `LIKE '%w%'` p95 29-1,131 ms c=1 and up to 5.9 s c=8, MATERIALIZED-CTE variants 0.9-3 s: rejected; `plainto_tsquery` + `ts_rank` over 200 candidates 56-676 ms for rare words: do not rank-sort rare queries). Word-prefix semantics only; mid-word infix matching is served by the local engine (F26 8.5) and is not a server contract. The trigram dependency for **titles** is removed from the search path; the index is kept only for duplicate hints (similarity) and fuzzy key/identifier lookups until measured on real titles (S8 vocabulary was 16 syllables, so trigram posting lists were unrealistically long, but a pass was not demonstrated), and it is the first drop candidate in the D-issues-10 review if unused. `ix_issues_key_prefix` (31) is unchanged.
34. `ix_issues_custom USING gin (custom jsonb_path_ops) WHERE deleted_at IS NULL` : containment filters on custom fields.
35. Per-workspace expression indexes created by job for hot custom fields (section 6.3).
36. S1: `ix_issues_security (workspace_id, security_level_id) WHERE security_level_id IS NOT NULL` (not restricted to `LIVE`: trash and purge views apply the predicate too) : level cascade, member-impact counts, the "restricted (not visible to you)" count and the `security_level` filter; `ix_issues_security_team (workspace_id, team_id, security_level_id) WHERE security_level_id IS NOT NULL AND deleted_at IS NULL` : hidden counts by team for 04 dashboards. Two more indexes bring the list to about 47; D-issues-10 still applies, these two are not drop candidates.

37. F-doc index requests (all accepted, `CONCURRENTLY` in migration `015`): `ix_issues_ws_created (workspace_id, created_at DESC, id DESC) WHERE LIVE` (F07 Q5: `order_by=created_at` on workspace-wide views; index 4 is team-scoped); `ix_issues_ws_completed (workspace_id, completed_at DESC, id DESC) WHERE LIVE AND completed_at IS NOT NULL` (F07 Q6: `order_by=completed_at`, recently done, Done view).
38. Triage tabs (F09): `ix_issues_team_triage_snoozed (team_id, triage_snoozed_until, id) WHERE deleted_at IS NULL AND triage_state = 'snoozed'` (Snoozed tab; index 13 is the global un-snooze job index and is not team scoped); `ix_issues_team_triaged (team_id, triaged_at DESC, id DESC) WHERE deleted_at IS NULL AND triage_state IN ('accepted','declined','duplicate')` (Recently triaged tab).
39. `ix_issues_team_backlog (workspace_id, team_id, sort_key, id) WHERE deleted_at IS NULL AND archived_at IS NULL AND cycle_id IS NULL AND status_category IN ('triage','backlog','unstarted')` (F11 R-F11-8: planning backlog pane). `ix_issues_cycle_sort` of item 25 already carries the cycle list (F11 R-F11-8 first half, confirmed).
40. `ix_issues_cust_cat (workspace_id, customer_id, status_category) WHERE deleted_at IS NULL AND customer_id IS NOT NULL` (F14 R-F14-8: counters refresh, customer ticket counts).
41. **Moved to `issue_support` (3.6a, DEC-4), same predicate on the side table:** `ix_issues_ws_sla_state (workspace_id, sla_state) WHERE sla_state <> 'none' AND deleted_at IS NULL` (F15 Q-F15-6: `sla_state` and `has_sla` filters, group-by-state counts). The team-led SLA sort F15 asked for is served by index 14 (support items) and index 20 (workspace); a third copy was rejected (see F-doc table).
42. `ix_issues_started_age (workspace_id, team_id, started_at) WHERE status_category = 'started' AND deleted_at IS NULL AND archived_at IS NULL` (F23 R-F23-5: `flow.aging` live query).
Seven new partial indexes bring the list to about 54 (D-issues-10 review applies; none of these is a drop candidate before the 30-day `pg_stat_user_indexes` review).
43. **Spike patch (Nov 19), S8 iteration 1:** team + status list in the default API order (filter team, status; `order_by=updated_at desc`; the plan before this index was `ix_issues_team_status_prio` + Sort because index 7 is ordered by `priority_sort`): `CREATE INDEX ix_issues_team_status_updated ON issues (team_id, status_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL AND archived_at IS NULL;` (79 MB at 1M rows; list p95 c=1 28-76 -> 1.4-4.9 ms).
44. **Spike patch (Nov 19), S8:** team + assignee list (assignee filter inside a team; index 23 has no team column and is partial on open issues): `CREATE INDEX ix_issues_team_assignee_updated ON issues (team_id, assignee_id, updated_at DESC, id DESC) WHERE deleted_at IS NULL AND archived_at IS NULL AND assignee_id IS NOT NULL;` (55 MB; list p95 c=1 580-1,414 -> 2.5-6.7 ms).
45. **Spike patch (Nov 19), S8:** bootstrap and delta ordering by `sync_id` (F17 sync queries, F26 8.8): `CREATE INDEX ix_issues_ws_sync ON issues (workspace_id, sync_id) WHERE deleted_at IS NULL AND archived_at IS NULL;` (the column `sync_id` is defined in 3.6, DEC-2; 41 MB; chunk of 1,000 rows: 0.3-6 s (BitmapOr + Sort) -> p95 6.7-128 ms).
With the three S8 indexes the list is about **57** indexes (replaces "about 54" above). **Index budget note (S8 H13/R1):** 60 indexes on the reduced `issues` test table measured 1.34x heap and **1.48x with the three new ones** (spike limit 1.2x: accepted, not reduced); insert rate 5.4-5.7k rows/s with all indexes (10.0k/s with a 14-index core, 28k/s PK only), non-HOT update 4.7k rows/s (6.8k core, 32k PK only); a bulk `UPDATE` of 175k rows with 63 indexes took 200 s. Consequences: imports and backfills (F21) create the secondary indexes after load or use the core subset (`BulkWriter` flag); 49 of 63 indexes got zero scans in the S8 suite (the suite does not exercise manual order, SLA, planning or triage, so this is not proof of uselessness): the D-issues-10 30-day `pg_stat_user_indexes` review remains the gate for dropping.

**Core subset and review gate (DEC-4).** Launch builds 18 indexes: 2, 3, 4, 7, 8, 12, 17, 21, 23, 24, 30, 31, 32, 34, 36, 43, 44, 45 plus the FK-support indexes of 01 to 06. Every other index of this list is created by the `GA` migration set or the first release that ships its list view, and each carries a drop candidate flag. The 30-day review gate: a job reads `pg_stat_user_indexes` per workspace class, an index with fewer than 100 scans in 30 days on a database above 100k issues is dropped by a migration, never by hand. Moving the SLA and demand indexes (14, 16, 20, 41) to `issue_support` already removes four indexes from the hot table.

Write cost (before the S8 additions 43-45): the list now has ~45 indexes (the planning and service-desk requests added about ten); that is the ceiling and D-issues-10 lists the first candidates to drop if `pg_stat_user_indexes` shows them unused; every update touching `updated_at` is non-HOT. Accepted at 1M issues; index list is reviewed against `pg_stat_user_indexes` in the performance budget; unused ones are dropped (expand/contract). Counter/rollup/SLA columns are deliberately not indexed except as listed.

#### 3.6.2 `custom` JSONB schema (version key = the field definition's `schema_version` in 03; the column itself is unversioned)
`{ "<custom_field_def_id uuid>": <value> }` with value by type: `text` string (<=10k), `number` JSON number, `date` string `YYYY-MM-DD`, `checkbox` boolean, `url` string, `select` option id string, `multiselect` array of option ids (sorted), `user` user id string, `multiuser` array of user ids, `issue_ref` issue id string, `project_ref` project id string, `file` file id string. Unset = key absent (never null, so containment/`?` operators work). Validation in service against `custom_field_defs` (03); type conversion job rewrites values.

#### 3.6.3 `search` generated column
`setweight(to_tsvector('simple', coalesce(title,'')),'A') || setweight(to_tsvector('simple', left(coalesce(description_text,''), 200000)),'B') || setweight(to_tsvector('simple', left(coalesce(acceptance_criteria_text,''),100000) || ' ' || left(coalesce(resolution_notes_text,''),100000)),'C')`. Config `simple` (language-neutral, multi-language workspaces; D-issues-2). Comments are searched via `comments.search` and joined by issue id.

#### 3.6.4 Triggers (DB-enforced behaviour)
- `issues_touch` BEFORE UPDATE: **counter-only updates (any update confined to `is_support_item`, `sync_id`, `search` and columns now in `issue_stats` or `issue_support`) never allocate a `sync_id`, never bump `updated_at` or `version`**; sets `updated_at = now()` and `version = version + 1` only if any column outside the denormalised set `{status_category, sla_next_due_at, sla_state, demand_customer_count, demand_request_count, demand_revenue_cents, child_count, child_done_count, comment_count, external_comment_count, attachment_count, customer_attachment_count, rollup_*, time_spent_s, last_customer_reply_at, last_agent_reply_at, assignee_id, sort_key, search, title_text, version, content_version, updated_at}` changed; `content_version = content_version + 1` when any of `description`, `acceptance_criteria`, `resolution_notes` changed (R2-O1). `sort_key` is in the excluded set (F08 R-F08-3a): a manual reorder bumps neither `version` nor `updated_at`, so it never produces a 409 for a concurrent editor and never reorders "recently updated" lists; it still allocates a `sync_id` and writes `change_log` (service primitive `SetSortKeys`, 3.29). (assignee_id changes always come with an `issue_assignees` change that the service already treated as a user-facing update.)
- `issues_status_guard` BEFORE INSERT/UPDATE OF status_id, team_id, issue_type_id: loads `statuses(workflow_id, category)` with `FOR KEY SHARE` (lock order step 2; F06 deletion and rebind take `FOR UPDATE` in their final transaction) and rejects a status with `deleted_at IS NOT NULL` (`status_not_in_workflow`); during a rebind both the old and the new workflow are valid for the type; requires `statuses.workflow_id = team_issue_types.workflow_id` (03) for `(team_id, issue_type_id)` with the type enabled; sets `status_category`; maintains `started_at` (first), `completed_at`, `canceled_at`.
- `issues_parent_guard` BEFORE INSERT/UPDATE OF parent_id, issue_type_id: requires `(parent.issue_type_id, new.issue_type_id)` in `issue_type_rules`, no cycle (ancestor walk limited to depth 10), `depth = parent.depth+1 <= max_sub_issue_depth` (when the transaction runs as the NOLOGIN role `draqen_bulk_import` set by `BulkWriter`, only the column cap `depth <= 9` applies; F21 R-F21-1), `allow_top_level` when parent is null; **same team as the parent: `parent.team_id = new.team_id`** (batch 27, ADR-015 R7: cross-team grouping is a project, not a parent link; violation `parent_cross_team`, bypassed only by `draqen_bulk_import`, which detaches and warns instead); same workspace implied by FK. **Move (ADR-015 R8):** a team change carries all descendants in the same statement (so they keep the same team as their parent); a moved issue whose parent stays behind gets `parent_id = null` (listed in `cleared`). **Default project (R3 refined):** when an issue gets an epic parent (create or set parent) and `project_id` is null, the service copies the epic's `project_id` once; afterwards `project_id` is an ordinary field and is never re-derived.
- `issues_counters` AFTER INSERT/UPDATE/DELETE: maintains parent `child_count`, `child_done_count` and ancestor `rollup_*` (set-based, ancestors only, depth <= 5, one UPDATE per ancestor chain). Nightly reconcile job recomputes and logs drift.
- `issue_assignees_sync` (on `issue_assignees`): maintains `issues.assignee_id`.
- `issues_security_guard` BEFORE INSERT/UPDATE OF security_level_id: level must exist and be active when the value changes from another value (archived levels may stay on rows that already have them); when `security_level_id` changes, rejects the write unless the transaction runs as the NOLOGIN role `draqen_security_assign` (`SET LOCAL ROLE`, granted only to the service credential after it checked `security.level.assign`, or used by the create path for inheritance and defaults), so a stray UPDATE cannot lower or raise a restriction; the same role is required for the cascade job.
- `issues_counters` (S-7): contribution of an issue to an ancestor applies only when `X.security_level_id IS NULL OR X.security_level_id = A.security_level_id`; a level change re-contributes to all ancestors in the same tx.
- Sub-issues inherit nothing automatically; defaults are applied by the service (project/team role defaults, component default assignee, `field_configs.default_value`).

RLS: standard. **Customer predicate** is not RLS; it is the compiled predicate in section 6.2 (ADR-008). Soft delete/retention: `archived_at` hides by default; `deleted_at` = trash, purge job hard-deletes after `issues.trash_retention_days` (workspace setting, default 30), cascading children in service order (comments, attachments -> files marked `deleted`, events kept). Events emitted: see section 3.24 (`issue.*`). Permissions: `issue.read`, `issue.create`, `issue.update`, `issue.delete`, `issue.restore`, `issue.archive`, `issue.purge`, `issue.move_team`, `issue.type.change`, `issue.transition` (+ dynamic `workflow.transition.<from>.<to>`), `issue.reopen`, `issue.assign.self`, `issue.triage`, `issue.merge`, `issue.bulk_update`, `issue.visibility.customer.set`, `issue.history.read`, `security.level.assign` (set or remove the level), `gate.override` (override a failing gate), `import.bypass_gates` (importer private path), and dynamic `field.<key>.view` / `field.<key>.edit` (03; assignees are `field.assignees.edit`).

### 3.6a `issue_support`
**Tier:** launch

Purpose: 1:1 side table of `issues` for the support and SLA columns that used to dirty the hot row (DEC-4). Created in the same transaction as the issue when the issue has a customer or an SLA timer, lazily otherwise (a missing row reads as `sla_state='none'`, zero demand, null timestamps). Written only by 05 (`sla.Recompute`, `customer_request_issues` rollup) and the comment service.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | PK; tenant FK `(workspace_id, issue_id) -> issues(workspace_id, id)` ON DELETE CASCADE |
| team_id | uuid | no | | copy of `issues.team_id` (set by the same trigger that moves an issue) so the team-led indexes need no join |
| last_customer_reply_at | timestamptz | yes | | maintained by the comment service (external comment by a customer author) |
| last_agent_reply_at | timestamptz | yes | | external comment by an internal author |
| sla_next_due_at | timestamptz | yes | | earliest running breach time over the issue's `issue_sla` timers; written only by the SLA engine (05); null when no running timer |
| sla_state | text | no | `'none'` | `CHECK in ('none','ok','at_risk','breached','paused','met')`; written only by 05 |
| has_sla | boolean | no | generated stored | `sla_state <> 'none'` |
| demand_customer_count | int | no | 0 | distinct customers with linked requests; written by 05 |
| demand_request_count | int | no | 0 | linked requests; written by 05 |
| demand_revenue_cents | bigint | no | 0 | sum of `customers.arr_cents` over the distinct linked customers in the workspace currency; filter field `demand.revenue` (S3) |
| updated_at | timestamptz | no | now() | |

PK `(issue_id)`; `unique(workspace_id, issue_id)`. `fillfactor` 85. RLS: standard. Indexes (moved from `issues`, same definitions on the side table): `ix_issue_support_team_sla (workspace_id, team_id, sla_next_due_at, issue_id) WHERE sla_next_due_at IS NOT NULL`, `ix_issue_support_sla_state (workspace_id, sla_state, issue_id) WHERE sla_state <> 'none'`, `ix_issue_support_demand (workspace_id, team_id, demand_customer_count DESC, issue_id DESC) WHERE demand_customer_count > 0`, `ix_issue_support_demand_rev (workspace_id, demand_revenue_cents DESC, issue_id DESC) WHERE demand_request_count > 0`. List queries that sort or filter by these columns join `issues` on `(workspace_id, id)` after the keyset on the side-table index (same two-step shape as the security predicate). Retention: dropped with the issue. No event of its own; changes ride the existing `issue.sla_*` and `customer.demand_changed` events.

### 3.6b `issue_stats`
**Tier:** launch

Purpose: 1:1 side table with the counters and rollups of an issue (DEC-4). Counter-only updates touch this row and never `issues`, so they allocate no `sync_id` and bump neither `updated_at` nor `version`. Maintained set-based in the same transaction by the triggers of 3.6.4 (`issues_counters`) and the comment, attachment and worklog services.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | PK; tenant FK `(workspace_id, issue_id) -> issues(workspace_id, id)` ON DELETE CASCADE |
| child_count | int | no | 0 | direct children excluding `canceled` |
| child_done_count | int | no | 0 | direct children in `completed` (list shows 3/5) |
| comment_count | int | no | 0 | non-deleted comments (internal + external) |
| external_comment_count | int | no | 0 | non-deleted external comments (shown to customers) |
| attachment_count | int | no | 0 | |
| customer_attachment_count | int | no | 0 | `visibility='customer'` |
| time_spent_s | int | no | 0 | = sum(worklogs.seconds) of this issue |
| rollup_points | numeric(10,2) | no | 0 | own + all descendants |
| rollup_original_estimate_s | int | no | 0 | same |
| rollup_remaining_estimate_s | int | no | 0 | same |
| rollup_time_spent_s | int | no | 0 | same |
| updated_at | timestamptz | no | now() | |

PK `(issue_id)`; `unique(workspace_id, issue_id)`. `fillfactor` 70 (every comment updates it). RLS: standard. No index beyond the PK; list columns that show a counter join by primary key after the issue keyset. Lock order: step 4, after the issue rows, child to root for ancestors (3.1). Reconciliation: `issues.reconcile_rollups` recomputes from the source tables. Rollups stay `later` (F04, R2-S3): at launch only the six counters and `time_spent_s` are written; `rollup_*` stay 0.

### 3.7 `issue_assignees`### 3.7 `issue_assignees`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | tenant FK `issues` ON DELETE CASCADE |
| user_id | uuid | no | | composite FK `workspace_members` |
| is_primary | boolean | no | false | |
| added_at | timestamptz | no | now() | |
| added_by_type / added_by_id | text / uuid | yes | | |

PK `(issue_id, user_id)`; partial unique `(issue_id) WHERE is_primary`; deferred constraint trigger: an issue with >= 1 assignee has exactly one primary (first assignee auto-primary; removing the primary promotes the oldest). Indexes: `(workspace_id, user_id, issue_id)` (My issues > Assigned, workload counts; list sorts after join, bounded by per-user assigned count, expected < 5k open), `(user_id)` FK. Member-type rule: internal members only unless the team allows customers as assignees (never). Events: `issue.assignee_added`, `issue.assignee_removed`, `issue.primary_assignee_changed` (one per user in the change; rows of a request share `change_group_id`). Permissions: `field.assignees.edit` with `issue.update`; `issue.assign.self` for claiming. RLS standard. Retention: with issue.

### 3.8 `labels`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | yes | | null = workspace label; tenant FK `teams` |
| parent_label_id | uuid | yes | | one-level groups; parent must have `is_group` |
| is_group | boolean | no | false | group labels cannot be applied directly |
| name | text | no | | `CHECK (char_length BETWEEN 1 AND 80)` |
| name_i18n | jsonb | yes | | `{"es":"Migrado"}` overrides for system labels per language |
| color | text | no | `'#6b7280'` | hex |
| description | text | yes | | |
| is_system | boolean | no | false | |
| system_key | text | yes | | `migrated`, `hidden_from_customers`; `CHECK (is_system OR system_key IS NULL)` |
| is_customer_visible | boolean | no | true | false for system labels: never shown to customers even if the labels field is customer-visible |
| archived_at | timestamptz | yes | | the "off" switch for Migrated: importer skips archived label |
| version | int | no | 1 | |
| updated_at | timestamptz | no | now() | |

Constraints: `unique(workspace_id, id)`; unique `(workspace_id, coalesce(team_id,'00000000-0000-0000-0000-000000000000'), lower(name)) WHERE archived_at IS NULL`; unique `(workspace_id, system_key) WHERE system_key IS NOT NULL`; parent tenant FK, no grand-parents (trigger). Indexes: above uniques (picker autocomplete), `(workspace_id, team_id) WHERE archived_at IS NULL` (picker per team), `(parent_label_id)`. Hide label: workspace setting `customers.hide_label_id` (03/05) defaults to the seeded `hidden_from_customers` label; admin can point it at any label. RLS standard. Events: `label.created`, `label.updated`, `label.archived`, `label.deleted` (audit). Permissions: `label.read`, `label.create`, `label.edit`, `label.delete`, `label.system.manage` (Migrated and hide-from-customers labels).

### 3.9 `issue_labels`
**Tier:** launch

| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| issue_id | uuid | no | tenant FK `issues` CASCADE |
| label_id | uuid | no | tenant FK `labels` RESTRICT |
| created_at | timestamptz | no | now() |
| created_by_type/created_by_id | text/uuid | yes | `import` for Migrated |

PK `(issue_id, label_id)`; index `(label_id, issue_id)` (filter by label, hide-label NOT EXISTS, label usage counts). Trigger: label.team_id is null or = issue.team_id; label not a group; not archived (except importer path for existing). Events: `issue.label_added`, `issue.label_removed` (payload `is_hide_label`; the hide label also triggers `VZ` visibility recompute). Permissions: `issue.update` + `label.assign` (scope `label` can restrict individual labels).

### 3.10 `components`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | no | | tenant FK |
| name | text | no | | |
| description | text | yes | | |
| lead_id | uuid | yes | | composite FK `workspace_members` |
| default_assignee_id | uuid | yes | | applied on create when no assignee (gate-safe rule) |
| archived_at | timestamptz | yes | | |
| version | int | no | 1 |  |
| updated_at | timestamptz | no | now() |  |

Constraints: `unique(workspace_id, id)`; unique `(team_id, lower(name)) WHERE archived_at IS NULL`. Index `(team_id) WHERE archived_at IS NULL`; `(lead_id)`, `(default_assignee_id)` FK indexes (partial not null). Events: `component.created`, `component.updated`, `component.archived`, `component.deleted` (audit). Permissions: `component.read`, `component.manage`.

### 3.11 `issue_components`
**Tier:** launch

PK `(issue_id, component_id)`; columns `workspace_id`, `issue_id` (CASCADE), `component_id` (RESTRICT), `created_at`. Index `(component_id, issue_id)` (filter, group by component). Trigger: component.team_id = issue.team_id. Events: `issue.component_added`, `issue.component_removed`. Permissions: `issue.update`.


**Columns of `issue_components`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | tenant key |
| issue_id | uuid | no |  | PK (part 1); FK issues, ON DELETE CASCADE |
| component_id | uuid | no |  | PK (part 2); FK components, ON DELETE RESTRICT |
| created_at | timestamptz | no | now() |  |

PK `(issue_id, component_id)`.
FK:
- `(workspace_id, issue_id) -> issues(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, component_id) -> components(workspace_id, id)` ON DELETE RESTRICT
Indexes:
- `(workspace_id, component_id, issue_id)` : filter, group by component
Trigger: `components.team_id = issues.team_id`.

### 3.12 `issue_relations`
**Tier:** launch

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | |
| issue_id | uuid | no | "source" side; for `duplicate`: the duplicate; for `blocks`: the blocker |
| related_issue_id | uuid | no | `duplicate`: the original; `blocks`: the blocked |
| type | text | no | `CHECK in ('blocks','relates','duplicate')` |
| created_by_type | text | no |  |
| created_by_id | uuid | yes |  |

Constraints: `CHECK (issue_id <> related_issue_id)`; `unique(issue_id, related_issue_id, type)`; for `relates` stored once: `CHECK (type <> 'relates' OR issue_id < related_issue_id)`; at most one `duplicate` row per `issue_id` (partial unique `(issue_id) WHERE type='duplicate'`); `blocks` cycle check in service (graph layout also reads this). Tenant FKs both sides CASCADE. Indexes: PK, `(related_issue_id, type)` (inverse: blocked by, duplicates of), `(workspace_id, type)` not needed. Inverse is derived in API (`blocked_by`, `duplicate_of`/`duplicates`). Events: `issue_relation.created`, `issue_relation.deleted`. Marking a duplicate also emits `issue.duplicate_marked`. Permissions: `issue.relation.manage`. Customers see relations only to issues they can see (predicate on both ends).

Security levels (S-6): when the viewer can see only one side of a relation the other side is returned as `{restricted: true}` (no key, title, status, type or team) and counts include it; the relation is never listed to a viewer who cannot see their own side. Relation writes to an issue the actor cannot see are refused with 404.

### 3.13 `issue_subscribers`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | CASCADE |
| user_id | uuid | no | | composite FK `workspace_members` |
| state | text | no | `'subscribed'` | `CHECK in ('subscribed','unsubscribed')`; `unsubscribed` blocks auto-subscribe |
| source | text | no | `'manual'` | `manual, creator, assignee, mention, commenter, duplicate_merge, rule, api` (same list as the catalogue `reason`) |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

PK `(issue_id, user_id)`; index `(workspace_id, user_id, issue_id) WHERE state='subscribed'` (My issues > Subscribed, notification fan-out inverse). Customers can be subscribers only on issues they can see (service checks predicate when notifying). Security levels (S1): a user who cannot see the issue (predicate L1 and L1b, 3.28.6) can neither be added nor stay subscribed; a level change deletes such rows in the same tx and emits `subscriber.removed` with reason `access_lost` (catalogue enum extension in `catalogs/addenda/02-events.md`); notification fan-out re-checks the predicate per recipient at send time. Events: `subscriber.added`, `subscriber.removed` (`reason` enum per catalogue: `manual, creator, assignee, mention, commenter, duplicate_merge, rule, api`; this table's `source` uses the identical list). Permissions: `issue.subscribe`, `issue.subscriber.manage`.

### 3.14 `issue_shares` (owned by 01, reference only; R1)
Not defined here and no longer defined by 05. 01 section 3.27 holds the DDL: `id, workspace_id, issue_id (composite FK -> issues(workspace_id, id), CASCADE), user_id (grantee user, composite FK -> workspace_members, must be guest or customer), customer_id (grantee organisation, tenant FK customers), level, expires_at, created_by_id, revoked_at`; exactly one of `user_id` / `customer_id` is set. This domain supplies `issues` `unique(workspace_id, id)` and the migration order (01 adds the FK in its `0014_deferred_fks`).

Use here: the customer/guest visibility predicate (6.2) reads it as `EXISTS (... s.issue_id = i.id AND (s.user_id = :user OR s.customer_id = :cust) AND s.revoked_at IS NULL AND (s.expires_at IS NULL OR s.expires_at > now()))` (`:cust` is null for guests, so the second arm never matches). An explicit share is a deliberate, audited act (needs `issue.share.guest` / `issue.share.customer`) and makes an `internal` issue visible to the grantee (S7); it never overrides the hide label (D-sd-4). The AST field `shared_with` compiles to the same `EXISTS`. Events: `issue_share.*` and permissions `issue.share.guest` are 01's. Purge: when an issue is purged 01's FK cascades the share rows.

### 3.15 `comments`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | tenant FK CASCADE |
| parent_comment_id | uuid | yes | | thread root; parent must be a root (trigger), so max depth 1 |
| author_type | text | no | `'user'` | `user, customer, app, rule, loop, integration, sync, import, system` (R6 actor values; `customer` = a user whose membership is `customer`, matching the catalogue CommentSnap, otherwise identical to `user`) |
| author_id | uuid | yes | | user id (incl. `stub` users for unknown email senders, R9) or app id; no FK (polymorphic); user authors validated by service against `workspace_members` |
| visibility | text | no | | `CHECK in ('internal','external')`; no default (explicit choice) |
| body_json | jsonb | no | | `{schema:1, doc}` |
| body_text | text | no | | derived |
| source_lang | text | yes | | detected, <=10 chars |
| source | text | no | `'web'` | `CHECK in ('web','email','api','slack','rule','teams','macro','canned','import','sync')`; R6's list is `web,email,api,slack,rule`, the other four are kept for Teams sync, macros (05) and importer/sync writes |
| email_message_id | uuid | yes | | tenant FK `(workspace_id, email_message_id) -> email_messages(workspace_id, id)` (05), ON DELETE SET NULL (email_message_id); set for comments created from or sent as email |
| customer_seen_at | timestamptz | yes | | first time a customer-type viewer read this external comment (portal read receipt, set by the comment read endpoint; feeds the 05 "seen" indicator); null for internal comments |
| anchor_field | text | yes | | `CHECK in ('description','acceptance_criteria','resolution_notes')` inline comment |
| anchor_mark_id | uuid | yes | | id of the comment mark inside the field's JSON doc |
| anchor_quote | text | yes | | selected text at creation (max 500) for display if orphaned |
| anchor_state | text | yes | | `active`, `orphaned` (text deleted); `CHECK ((anchor_field IS NULL) = (anchor_mark_id IS NULL))` |
| exposed_at | timestamptz | yes | | when the comment became customer-visible; set on create if external, or on internal->external change |
| edited_at | timestamptz | yes | | |
| resolved_at | timestamptz | yes | | thread resolve (root only) |
| resolved_by_id | uuid | yes | | |
| merged_from_issue_id | uuid | yes | | set on ticket merge; no FK |
| sent_translation_lang | text | yes | | F24 R3: language of the translation sent with an agent reply (<= 10 chars); `body_json` always stays the text the agent wrote |
| sent_translation_json | jsonb | yes | | F24 R3: `{schema:1, doc}` of the translated text actually sent (email and portal use it when present); `CHECK ((sent_translation_lang IS NULL) = (sent_translation_json IS NULL))`; set only on create when the caller holds `translation.reply_preview`, else 403; `CHECK (pg_column_size(sent_translation_json) < 262144)` |
| sent_translation_provider | text | yes | | F24 R3: translation provider key; `NULL` iff the two columns above are null |
| origin | text | no | `'native'` | as issues |
| origin_source | text | yes |  |  |
| import_job_id | uuid | yes |  |  |
| search | tsvector | no | generated | `to_tsvector('simple', left(body_text, 200000))` |
| version | int | no | 1 | |
| deleted_at | timestamptz | yes | | soft delete: body replaced by tombstone for others; kept for threads, retention 30 days then purge body (row kept as tombstone if it has replies) |
| deleted_by_type | text | yes |  |  |
| deleted_by_id | uuid | yes |  |  |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

Constraints: `unique(workspace_id, id)`; `CHECK (parent_comment_id IS NULL OR anchor_field IS NULL)`; `CHECK (resolved_at IS NULL OR parent_comment_id IS NULL)`; `CHECK (visibility='external' OR exposed_at IS NULL)`... (reversal leaves `exposed_at` set only via override path, so the check is enforced in service, not DB); trigger `comments_visibility_guard`: external -> internal denied when `exposed_at IS NOT NULL` unless session flag `app.visibility_override='on'` (admin with `comment.visibility.override`, writes `comment.visibility_changed` with `reason`); child visibility = root visibility (trigger).
Indexes: `ix_comments_issue (issue_id, created_at, id)` (comments tab, ascending keyset; customers add `visibility='external'` filter, per-issue sets are small); `ix_comments_children (parent_comment_id, created_at, id) WHERE parent_comment_id IS NOT NULL`; `ix_comments_author (workspace_id, author_id, created_at DESC) WHERE author_type='user'` (activity); `ix_comments_search GIN (search) WHERE deleted_at IS NULL` (deep search; always joined with the visibility predicate); `ix_comments_email (email_message_id) WHERE email_message_id IS NOT NULL` (F16-R3 asked for `(workspace_id, email_message_id)`; the id is a globally unique uuid behind a tenant FK, so the existing index is kept); `ix_comments_roots (issue_id, created_at, id) WHERE parent_comment_id IS NULL` (F05: thread list keyset); `ix_comments_issue_vis (workspace_id, issue_id) INCLUDE (visibility) WHERE deleted_at IS NULL` (F07 Q7: deep-search join with the visibility predicate, index-only); `ix_comments_anchor (issue_id, anchor_mark_id) WHERE anchor_mark_id IS NOT NULL`.
RLS: standard **plus restrictive guard** (D-issues-3): `AS RESTRICTIVE USING (coalesce(current_setting('app.member_type', true),'customer') = 'internal' OR (visibility = 'external' AND deleted_at IS NULL))` so an internal comment can never be read on a customer/guest connection even with a query bug.
Retention: issue lifetime; deleted comment body purged after 30 days. Events: `comment.created`, `comment.updated` (payload keeps previous body_text only in internal events), `comment.deleted`, `comment.restored` (addendum), `comment.resolved`, `comment.unresolved`, `comment.visibility_changed`. Permissions: `comment.read.external`, `comment.read.internal`, `comment.create.external`, `comment.create.internal`, `comment.edit` and `comment.delete` (the `own_only` condition replaces the old `.own|.any` split), `comment.thread.resolve`, `comment.inline.create`, `comment.visibility.change`, `comment.visibility.override` (addendum; audited override of the exposed-comment rule), `comment.settings.manage`. Edit window: setting `comments.allow_edit_window_minutes` (service).

### 3.16 `reactions`
**Tier:** launch

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | |
| issue_id | uuid | yes | denormalised owner issue for `issue`/`comment` targets (tenant FK CASCADE); NULL for the 04 targets. `CHECK ((issue_id IS NOT NULL) = (target_type IN ('issue','comment')))` |
| target_type | text | no | `CHECK in ('issue','comment','document_comment','project_update')` (R-04: the targets 04 needs, matching the catalogue `reaction.added` enum; 04 mentions no kb article comments, so none are added) |
| target_id | uuid | no | issue id, comment id, document comment id or project update id (no FK; issue-scoped rows die with the issue via CASCADE on `issue_id`; the 04 targets are cleaned by the `<entity>.deleted` consumer) |
| user_id | uuid | no | composite FK `workspace_members` |
| emoji | text | no | `CHECK (char_length BETWEEN 1 AND 32)`; unicode emoji or `:shortcode:` |

Unique `(target_type, target_id, user_id, emoji)`; index `(target_type, target_id)` (list reactions for object), `(issue_id) WHERE issue_id IS NOT NULL`. Visibility: follows target (reactions on internal comments are internal; reactions on document comments and project updates follow the document/project read permission, checked by 04's service; RLS restrictive guard not applied, query joins the target). Events: `reaction.added`, `reaction.removed` (visibility = target's). Permissions: `comment.react`. Setting `allow_reactions`.

### 3.17 `mentions`
**Tier:** launch

Purpose: exact fan-out of notifications; derived from rich text nodes in the same tx. Shared by issues (this file) and the planning/content domain (R20, requested by 04).

| Column | Type | Null | Notes |
|---|---|---|---|
| workspace_id | uuid | no | |
| entity_type | text | no | `CHECK in ('issue_description','issue_acceptance_criteria','issue_resolution_notes','comment','document','document_comment','project_update','kb_article')` (was `source_type`; renamed to the word 04 uses) |
| entity_id | uuid | no | issue id (for the three issue fields), comment id, or the id in the owning table (`documents`, `document_comments`, `project_updates`, `kb_articles` in 04); no FK (polymorphic) |
| issue_id | uuid | yes | owner issue for the four issue-scoped types, tenant FK CASCADE; null for the 04 types. `CHECK ((issue_id IS NOT NULL) = (entity_type IN ('issue_description','issue_acceptance_criteria','issue_resolution_notes','comment')))` |
| user_id | uuid | no | mentioned user; composite FK `workspace_members` |
| visibility | text | no | `internal`/`external` copied from the source (issue fields are `internal` unless the issue is customer_shared and the field customer-visible: `external`; `kb_article` is `external`; documents, document comments and project updates are `internal`, D-plan-5) |
| actor_id | uuid | yes | who wrote the mention |
| created_at | timestamptz | no | default now() |

PK `(entity_type, entity_id, user_id)`; indexes `(workspace_id, user_id, created_at DESC) WHERE issue_id IS NOT NULL` (My issues > Mentioned me, join to issues for keyset by `created_at`), `(workspace_id, user_id, created_at DESC)` (inbox mention list across all types), `(issue_id) WHERE issue_id IS NOT NULL`. Rows replaced on edit (diff; only new mentions notify). Writers for the 04 types call the same `mentions.Replace(entity_type, entity_id, user_ids)` service function in their own tx. Events: none own (notifications come from `comment.created`, `comment.updated`, `issue.content_changed` payload `added_mention_user_ids`, and the content/planning events in the `mention` row of events 4.2). Permissions: none extra.

### 3.18 `files`
**Tier:** launch

Purpose: bytes in S3/MinIO; one row per upload. Shared with other domains (`purpose`).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| storage_key | text | no | | unique; `ws/<workspace_id>/<yyyy>/<mm>/<id>` |
| filename | text | no | | sanitised, <= 255 |
| mime_type | text | no | | sniffed server-side after upload, not trusted from client |
| size_bytes | bigint | no | | `CHECK (size_bytes BETWEEN 0 AND 104857600)` (instance hard cap 100 MB); workspace limit (10 MB default, <= 25 MB) enforced at presign from `files.max_upload_bytes` |
| sha256 | bytea | yes | | set on complete; `CHECK (octet_length(sha256)=32)` |
| purpose | text | no | `'attachment'` | `attachment, editor_image, custom_field, email_inbound, branding, import, export, kb, avatar, share_snapshot, dashboard_report, project_resource` (the last three added for 04: public snapshot bodies, scheduled dashboard report output, project resource uploads; R20). `CHECK purpose IN (...)` |
| status | text | no | `'pending'` | `pending, uploaded, deleted` |
| scan_status | text | no | `'pending'` | `pending, clean, infected, error, skipped`; noop scanner sets `skipped` |
| scan_engine | text | yes | | |
| scanned_at | timestamptz | yes | | |
| width / height | int | yes | | images |
| extract_status | text | yes | | Phase 2 text extraction for PDFs/docs (no OCR): `pending, done, unsupported, error` |
| extracted_text | text | yes | | <= 1 MB; TOASTed |
| extracted_search | tsvector | yes | | filled by extractor job; GIN below |
| uploaded_by_type / uploaded_by_id | text / uuid | no/yes | | |
| importance | text | no | `'normal'` | retention marking (P02.3, D-sd-11): `CHECK in ('normal','not_important','keep')`; `not_important` is the only value purged by 06's job `retention.purge_not_important`; `keep` is exempt from age-based purge and from that job. Scope is files only: attachments reference files (a link attachment has no bytes), comments and issues are **not** markable |
| marked_by_id | uuid | yes | | composite FK `workspace_members`; set with `importance <> 'normal'`; `CHECK ((importance = 'normal') = (marked_at IS NULL))` |
| marked_at | timestamptz | yes | | |
| deleted_at | timestamptz | yes | | storage object deleted by job 7 days later |

Constraints: `unique(workspace_id, id)`, `unique(storage_key)`. Indexes: `(workspace_id, importance, created_at) WHERE importance <> 'normal' AND status = 'uploaded'` (purge preview of bytes to free, "mark not important" list), `(workspace_id, created_at DESC)`, `(status, created_at) WHERE status='pending'` (orphan cleanup: pending > 24 h), `(scan_status, created_at) WHERE scan_status IN ('pending','error')` (scanner job), `(sha256)` (optional dedupe reporting), `GIN (extracted_search) WHERE extracted_search IS NOT NULL` (attachment text search, joined through `attachments`). Download rule: `status='uploaded' AND scan_status IN ('clean','skipped')`; `infected` -> quarantined, no signed URL for anyone. Orphan rule: an `uploaded` file with no referencing row (attachments, rich text `file_id` nodes, custom `file` values, branding) after 24 h is deleted by job. RLS standard. Events: `file.upload_completed`, `file.scan_completed`, `file.text_extracted`, `file.deleted`, `file.importance_changed` (addendum; AU audited, own log store `files`; not issue_events). Permissions: `attachment.upload`, `attachment.read`, `attachment.limit.manage` (workspace limit), marking importance needs `retention.cleanup` (atom owned by 06, P06.5; listed here as a dependency, not redefined); the file endpoints reuse the attachment atoms.

### 3.18a `rich_text_file_refs`
**Tier:** launch

Purpose (F05 request, accepted): maps editor-embedded images and files (`files.purpose='editor_image'`) to the entity whose rich text embeds them, so download authorisation never trusts a bare file id (a file is readable only through a ref the viewer may read, or through an attachment).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no | | tenant FK |
| file_id | uuid | no | | composite FK `(workspace_id, file_id) -> files(workspace_id, id)` ON DELETE CASCADE |
| entity_type | text | no | | `CHECK in ('issue_description','issue_acceptance_criteria','issue_resolution_notes','comment')` (same prefix as `mentions.entity_type`; the 04 entity types keep their own file handling) |
| entity_id | uuid | no | | issue id (three field types) or comment id; no FK (polymorphic, `issue_id` carries the cascade) |
| issue_id | uuid | no | | composite FK `(workspace_id, issue_id) -> issues(workspace_id, id)` ON DELETE CASCADE |
| visibility | text | no | | `CHECK in ('internal','customer')`; derived: comment -> `external` gives `customer`; issue field -> `customer` only when the issue is `customer_shared` AND the field config is `customer_visible`; recomputed in the same transaction that changes either input |
| created_at | timestamptz | no | now() | |

PK `(entity_type, entity_id, file_id)`; indexes `(file_id)` (download authorisation), `(issue_id)` (cascade, visibility recompute). RLS standard. Rows are replaced by a diff on every content or comment write (same tx as the text change). A file with no ref and no attachment 24 h after `status='uploaded'` is purged by `files.reap_orphans` (F05 names it `files.purge_orphans`; one job, this name). Events: none (the owning content event covers it). Permissions: none own; download follows `issue.read` plus the visibility column. Migration `005a`.

### 3.19 `attachments`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | tenant FK CASCADE |
| comment_id | uuid | yes | | tenant FK `comments` CASCADE |
| kind | text | no | `'file'` | `file`, `link` |
| file_id | uuid | yes | | tenant FK `files` RESTRICT |
| url | text | yes | | https only for links; `CHECK (url ~ '^https?://')` |
| title | text | yes | | |
| visibility | text | no | `'internal'` | `internal`, `customer`; trigger: when `comment_id` set, equals comment's visibility mapped (`external`->`customer`) |
| source | text | no | `'upload'` | `upload, paste, email, import, unfurl` |
| created_by_type | text | no | `'user'` |  |
| created_by_id | uuid | yes |  |  |
| origin | text | no | `'native'` |  |
| origin_source | text | yes |  |  |
| import_job_id | uuid | yes |  |  |
| deleted_at | timestamptz | yes | | |

`CHECK ((kind='file') = (file_id IS NOT NULL))`, `CHECK ((kind='link') = (url IS NOT NULL))`. Indexes: `(issue_id, created_at) WHERE deleted_at IS NULL` (attachments grid), `(comment_id) WHERE comment_id IS NOT NULL`, `(file_id) WHERE file_id IS NOT NULL`. RLS standard + restrictive guard like comments (`member_type='internal' OR visibility='customer'`). Customer predicate: `visibility='customer'` and file `clean|skipped`. Counters on issues updated by trigger. Events: `attachment.created`, `attachment.updated`, `attachment.visibility_changed`, `attachment.removed`. Permissions: `attachment.upload`, `attachment.read`, `attachment.read.internal`, `attachment.delete` (`own_only` condition), `attachment.visibility.set`.

### 3.20 `checklist_items`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | CASCADE |
| text | text | no | | `CHECK (char_length BETWEEN 1 AND 1000)` plain text |
| is_done | boolean | no | false | |
| assignee_id | uuid | yes | | optional item assignee (catalogue item snapshot); composite FK `workspace_members` |
| done_at | timestamptz | yes |  |  |
| done_by_id | uuid | yes |  |  |
| sort_key | text collate "C" | no | | |
| converted_issue_id | uuid | yes | | set when converted to sub-issue; tenant FK `issues` SET NULL |
| version | int | no | 1 |  |
| updated_at | timestamptz | no | now() |  |

Index `(issue_id, sort_key, id)`; `(converted_issue_id)` partial. Customer visibility follows the `checklist` section's field config (03), not a column. Events: `checklist_item.created`, `checklist_item.updated`, `checklist_item.completed`, `checklist_item.uncompleted` (toggle), `checklist_item.deleted`, `checklist_item.converted`. Permissions: `issue.checklist.manage`.

### 3.21 `worklogs`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | CASCADE |
| user_id | uuid | no | | composite FK `workspace_members` |
| started_at | timestamptz | no | now() | when the work happened (instant) |
| started_on | date | no | | calendar day of `started_at` in the logging user's timezone (R19 asks for `started_at date`; the day bucket lives here so the instant is not lost); set by the service, trigger rejects values more than one day away from `started_at::date`; read by 04 `daily_time_stats` |
| is_billable | boolean | no | false | billable time flag (R19); default from setting `time_tracking.billable_default` (03 registry contribution) |
| seconds | int | no | | `CHECK (seconds BETWEEN 1 AND 86400*7)` |
| description | text | yes | | |
| is_customer_visible | boolean | no | false | |
| remaining_estimate_after_s | int | yes | | Jira-style snapshot when team mode is `auto` |
| origin | text | no | `'native'` |  |
| origin_source | text | yes |  |  |
| import_job_id | uuid | yes |  |  |
| version | int | no | 1 |  |
| updated_at | timestamptz | no | now() |  |

Indexes: `(issue_id, started_at DESC, id DESC)` (worklog tab), `(workspace_id, user_id, started_at DESC)` (my time, time widget), `(workspace_id, started_on)` (04 daily rollups and recompute by date), `(workspace_id, started_on) WHERE is_billable` (billable reports), `(user_id)` FK. Trigger maintains `issues.time_spent_s` and ancestor `rollup_time_spent_s` in the same tx; with team `time_tracking.remaining_mode = auto` the service reduces `remaining_estimate_s` by `seconds` (floor 0). Hard delete (history in events); the delete subtracts. `is_customer_visible` may be set to true only when setting `estimates.customer_visible_worklogs` (03, read-only here) is on for the issue's team; the service rejects `422 validation_failed` otherwise and the restrictive guard still hides the row from customers whatever the column says (F05). RLS standard + restrictive guard (`member_type='internal' OR is_customer_visible`). Events: `worklog.created`, `worklog.updated`, `worklog.deleted`. Permissions: `worklog.read`, `worklog.read.customer`, `worklog.create`, `worklog.edit` and `worklog.delete` (`own_only` condition), `worklog.visibility.set`.

> Pointer (Stage 1 follow-up, Dec 4 2026): this table and `issue_stats` rollups are Layer 1 (worklog foundation) of the owner-confirmed five-layer time tracking direction (`features/F05-issue-detail-collaboration.md` section 1.2). Not specified here and classified Missing specification: timer or session storage (L2), timesheets, periods, approvals and locks (L3), billing and cost rates, budgets, export records (L4), availability, leave and allocation (L5). No columns or tables are decided by this note.

### 3.22 `issue_drafts`
**Tier:** GA

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| user_id | uuid | no | | composite FK `workspace_members` |
| team_id | uuid | yes | | tenant FK |
| instance_id | uuid | no | | client modal instance; one active draft per instance |
| payload | jsonb | no | | schema below; `CHECK (pg_column_size(payload) < 262144)` |
| updated_at | timestamptz | no | now() | |
| expires_at | timestamptz | no | now() + interval '30 days' | extended on update |

Unique `(user_id, instance_id)`; index `(user_id, updated_at DESC)` (resume list), `(expires_at)` (purge job). RLS: standard + `user_id = current_setting('app.user_id')::uuid` (drafts are private). Deleted on successful create (`draft_id`). Events: none. Permissions: `me.drafts.manage` (baseline); promoting a draft needs `issue.create`.
Payload schema (`schema:1`): `{schema, team_id, issue_type_id, template_id, title, description_json, acceptance_criteria_json, resolution_notes_json, status_id, priority, assignee_ids[], primary_assignee_id, label_ids[], component_ids[], project_id, milestone_id, cycle_id, parent_id, due_date, start_date, estimate_points, custom{}, customer_id, reporter_id, requester_contact_id, visibility, security_level_id (admins only, ignored for others), attachments[{file_id}], sub_issues[{title, issue_type_id, assignee_id}]}` (max 20 sub-issue rows).

### 3.23 `issue_templates`
**Tier:** GA

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| team_id | uuid | yes | | null = workspace-wide |
| issue_type_id | uuid | yes | | null = any type; bug templates set the Bug type |
| owner_id | uuid | yes | | null = shared; set = personal |
| name | text | no | | |
| description | text | yes | | picker hint |
| is_default_for_type | boolean | no | false | preselected when the type is chosen |
| payload | jsonb | no | | schema below, `schema:1` |
| sort_key | text collate "C" | no | | |
| archived_at | timestamptz | yes | | |
| version | int | no | 1 |  |
| updated_at | timestamptz | no | now() |  |

Constraints: `unique(workspace_id, id)` (FK target of 03's `team_issue_types.default_template_id`); partial unique `(coalesce(team_id,nil), issue_type_id) WHERE is_default_for_type AND owner_id IS NULL AND archived_at IS NULL`; unique `(workspace_id, coalesce(team_id,nil), coalesce(issue_type_id,nil), coalesce(owner_id,nil), lower(name)) WHERE archived_at IS NULL`. Index `(workspace_id, team_id, issue_type_id) WHERE archived_at IS NULL` (`GET /v1/templates?team=&type=`). Payload: same keys as the draft payload minus ids that are per-instance, plus `title_template` (supports `{{date}}`, `{{user}}` only) and `checklist[]` (strings). Applying is a one-time copy. Events: `issue_template.created`, `issue_template.updated`, `issue_template.deleted` (archiving a template emits `deleted`; the row is kept with `archived_at` so `team_issue_types.default_template_id` can be reported). Permissions: `issue.template.read` (use), `issue.template.manage` (shared templates); personal templates (`owner_id` set) are managed by their owner without an atom. Must have `unique(workspace_id, id)` (target of 03's `default_template_id` FK).

### 3.24 `issue_events`
**Tier:** launch

Purpose: append-only activity log; single source for History tab, webhooks, notifications, rules, SLA, realtime, analytics. Written in the same tx as the business change, one `outbox` row per event and one `sync_id` per transaction (events 1.1). Event type names are exactly those of `catalogs/events.md` section 3.1 to 3.5 (plus the addendum).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app UUIDv7 | PK (part 2) |
| created_at | timestamptz | no | now() | partition key; PK `(created_at, id)` (part 1) |
| workspace_id | uuid | no | | |
| issue_id | uuid | no | | no FK (events outlive purged issues) |
| team_id | uuid | yes | | team of the issue at event time (S15), denormalised for 04 flow/stock rebuilds; no FK; null only for events not tied to a team (workspace-level subjects); a move writes the new team on `issue.moved` and `updated_from.team_id` carries the old one |
| type | text | no | | catalogue event type (`issue.status_changed`, `comment.created` ...); column renamed from `event_type` to the catalogue's `type` |
| payload | jsonb | no | `'{"v":1}'` | event extras exactly as the catalogue "payload extras" column plus the `ctx` block below; `CHECK (pg_column_size(payload) < 16384)` |
| updated_from | jsonb | yes | | previous values of the changed fields (`{status_id, status_category}`), catalogue column "updated_from" |
| actor_type | text | no | | `CHECK in ('user','api_key','app','rule','loop','integration','sync','import','system','share_link')` (R6, S9) |
| actor_id | uuid | yes | | user id, api key id, app user id, rule id, connector id ... by `actor_type` |
| on_behalf_of_user_id | uuid | yes | | OAuth actor authorization |
| origin | jsonb | yes | | catalogue envelope `{type, ref_id}` (`type` in rule, loop, sync, git, chat, macro, undo, scheduler ...); null for direct human/API writes |
| origin_tag | text | yes | | flat echo-suppression key: `sync:<connector_id>`, `git:<repo_link_id>`, `rule:<rule_id>`, `undo`; sync connectors drop events whose tag is their own (R6) |
| chain_id | uuid | yes | | loop-guard chain; root events get a fresh UUIDv7, machine-caused events inherit the trigger's (R6, events 1.6) |
| chain_depth | smallint | no | 0 | `trigger.depth + 1` for machine-caused events; `CHECK (chain_depth BETWEEN 0 AND 20)` (workspace setting `rules.default_max_chain_depth`, instance cap 10) (R6) |
| source | text | no | `'ui'` | catalogue `source`: `ui, api, email, slack, teams, portal, git, rule, loop, import, sync, convert, template, macro, system` (comments use `web` for `ui`, R6) |
| change_group_id | uuid | no | | one per request/tx batch (all events of one PATCH share it; undo and webhook `updated_from` grouping use it) |
| request_id | text | yes | | |
| rule_run_id | uuid | yes | | rule/loop run that caused it; no FK (`rule_runs` is partitioned in 06) |
| seq | smallint | no | 0 | order inside the transaction (events 1.4) |
| sync_id | bigint | no | | value allocated from `workspace_sync(workspace_id, last_sync_id)` inside the tx (06 owns the table; R7); **no global sequence and no default**: the writer passes it. Bulk chunks share one `sync_id` |
| subject_type | text | yes | | `comment, attachment, worklog, checklist_item, relation, label, component, subscriber, reaction` |
| subject_id | uuid | yes | | |
| visibility | text | no | `'internal'` | `internal` or `customer` (projection profile of the catalogue `Vis` column); customer history shows only `customer` rows |

Partitioning: `PARTITION BY RANGE (created_at)`, monthly, created 3 months ahead by `issue_events.manage_partitions`, default partition alerts if used. Partition-local indexes:
- `(issue_id, created_at DESC, id DESC)` : History tab keyset (merge-append across partitions, stops at limit).
- `(workspace_id, sync_id, seq)` : `GET /v1/sync?since`, `/events/poll`, analytics sink.
- `(workspace_id, type, created_at DESC)` : webhook backfill, rules by event type, reports.
- `(workspace_id, team_id, created_at) WHERE team_id IS NOT NULL` : 04 flow and stock rebuild (requested).
- `(workspace_id, actor_id, created_at DESC) WHERE actor_type='user'` (`ix_issue_events_actor_issue`, F09: workspace lead and partition-local) : My issues > Activity (bounded to last 90 days in query).
- `(change_group_id)` : undo lookup, grouping.
- `(chain_id) WHERE chain_id IS NOT NULL` : loop-guard revisit check ("same entity, same field set, same chain").
Retention class L (06 14.3): default keep (history is product); **erasure (DEC-3):** after a purge or an erasure request `issue_events.payload` keeps ids, field names and numeric or enum values only; titles, comment bodies and other free text are redacted in place by the `erasure_targets` job (06 14.5) and `updated_from` snapshots follow the same path; `retention_policies` (06) may detach partitions older than N months to cold storage (catalogue: optional cold archive after 24 months); History then shows "older history archived". Immutable: no UPDATE/DELETE grant to the app role; only the partition job can detach. Status, type, project ids are kept forever (no FK, no cascade); status deletion plans (03) add `via=status_deletion_plan` to the payload. RLS: standard + restrictive guard `member_type='internal' OR visibility='customer'`.

Payload shape (`v` = payload schema version, currently 1). The catalogue's extras go at the top level (`from_status_id`, `to_status_id`, `from_category`, `to_category`, `via`, `user_id`, `is_primary`, `label_id`, `field`, `content_version_id` ...). Additionally every fine-grained issue event carries `ctx`, the small context 04 needs so it never joins back to `issues`:
```
{ "v": 1,
  ...catalogue extras...,
  "ctx": { "team_id": "<uuid>", "project_id": "<uuid|null>", "issue_type_id": "<uuid>",
           "status_category": "<category>", "assignee_id": "<uuid|null>", "priority": 0,
           "security_level_id": "<uuid|null>" },   // S1: level at event time; webhook, chat, SIEM consumers suppress without a join
  "snapshot": { "identifier": "DQ-12", "title": "..." }   // created / moved / deleted / purged only
}
```
04 asked for `from_status_category` / `to_status_category`; the catalogue names are `from_category` / `to_category`, so 04 reads those (see Resolved requests). Rich-text fields never carry bodies: `issue.content_changed` carries `content_version_id` pointing at `issue_text_versions`. Comment events carry the CommentSnap with `body_text` truncated to 500 chars; `comment.updated` carries the previous truncated body in internal events only.

Event types written by this domain (all names from `catalogs/events.md`; one row per logical change, rows of a request share `change_group_id`; the rollup `issue.updated` is built at commit and goes to the outbox only):
- Security (S1): `issue.security_level_changed` (store `IE`, internal, customers never see it; payload and delivery rules in the addendum); the config events `security_level.*`, `security_default.*` and `security.override_used` go to `audit_log`, not here. The history tab of a restricted issue is served only through the single-issue predicate; cross-issue event feeds join `issues` and apply L1b (3.28.6 rule 4).
- Lifecycle: `issue.created`, `issue.archived`, `issue.unarchived`, `issue.deleted`, `issue.restored`, `issue.purged` (outbox only), `issue.moved`, `issue.merged`, `issue.merge_undone`, `issue.undo_applied`, `issue.batch_applied`, `issue.reordered` (outbox only). Gate bypass by the importer is the job-level `gate.bypassed` (03/06), not an issue event.
- Fields: `issue.title_changed`, `issue.content_changed` (description, acceptance criteria, resolution notes, restore), `issue.status_changed`, `issue.priority_changed`, `issue.assignee_added`, `issue.assignee_removed`, `issue.primary_assignee_changed`, `issue.reporter_changed`, `issue.type_changed`, `issue.parent_changed`, `issue.project_changed`, `issue.milestone_changed`, `issue.cycle_changed`, `issue.label_added`, `issue.label_removed`, `issue.component_added`, `issue.component_removed`, `issue.estimate_changed`, `issue.due_date_changed`, `issue.field_changed` (start date, versions, environment, original/remaining estimate, custom and role fields), `issue.resolution_changed`, `issue.visibility_changed`, `issue.customer_changed`, `issue.updated` (rollup).
- Done/reopen: `issue.completed` (entered category completed), `issue.canceled` (entered canceled), `issue.reopened`.
- Triage: `issue.triage_entered` (addendum), `issue.triage_accepted`, `issue.triage_declined`, `issue.triage_snoozed`, `issue.triage_unsnoozed`, `issue.duplicate_marked`.
- Links: `issue_relation.created`, `issue_relation.deleted`, `subscriber.added`, `subscriber.removed`. (`issue_share.*` events are 01's and are written into this table with the same envelope.)
- Comments: `comment.created`, `comment.updated`, `comment.deleted`, `comment.restored` (addendum), `comment.visibility_changed`, `comment.resolved`, `comment.unresolved`, `reaction.added`, `reaction.removed`.
- Attachments, checklist, time: `attachment.created`, `attachment.updated`, `attachment.visibility_changed`, `attachment.removed`, `checklist_item.created`, `checklist_item.updated`, `checklist_item.completed`, `checklist_item.uncompleted`, `checklist_item.deleted`, `checklist_item.converted`, `worklog.created`, `worklog.updated`, `worklog.deleted`.
SLA, git and rule events (`issue_sla.*`, `git_link.*`, `rule_run.*`) are emitted by 05/06 into the same table with the same envelope.
Customer-visible rows (`visibility='customer'`) follow the catalogue `Vis` column: `C:P-ISSUE` for `issue.created`, `C:P-ISSUE-LITE` for status (only if the status is visible to customers through `status_visibility`/`statuses.customer_label`), priority, title, content, type, parent, due date, reopen, moved, merged; `C:P-COMMENT` for external comments only; `C:P-ATTACH` for customer attachments; `C:P-WORKLOG` for customer-visible worklogs; `C:P-VIS` for visibility gains and losses. Everything else is `internal`.
Permissions: `issue.history.read` (internal rows), customers read `customer` rows with `issue.read`.

### 3.25 `issue_text_versions`
**Tier:** launch

Purpose: description/acceptance criteria/resolution notes history with restore (B16). Issue text is last-write-wins with `version` check (ADR-007).

| Column | Type | Null | Notes |
|---|---|---|---|
| id | uuid | no | PK |
| workspace_id | uuid | no | |
| issue_id | uuid | no | CASCADE |
| field | text | no | `CHECK in ('description','acceptance_criteria','resolution_notes')` |
| seq | int | no | per `(issue_id, field)`, starts at 1 |
| body_json | jsonb | yes | the full document before the overwritten change (null = empty) |
| editor_type / editor_id | text / uuid | | |
| reason | text | no | `edit`, `restore`, `import`, `sync` |
| created_at | timestamptz | no | |

Unique `(issue_id, field, seq)`; index `(issue_id, field, created_at DESC)` (history panel). Coalescing: a new version row is written only when the last version for that field is older than 10 minutes or by a different editor (autosave does not create a row per keystroke). Thinning job: after 180 days keep one version per day, after 2 years one per month (default; D-issues-6). Restore = write current as version then set the field from chosen body (event `issue.content_changed` with `restored_from_version_id`, `content_version_id` = this table's `id`). Events: via `issue.content_changed`. Permissions: `issue.description_history.read`, `issue.description_history.restore` (catalogue), `issue.update`. RLS standard (+ internal only: customers have no access; guard `member_type='internal'`).

### 3.26 `issue_undo_entries`
**Tier:** launch

Purpose: server-side undo for the `Mod+Z` toast (move, delete, status change, archive, bulk, merge).

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| change_group_id | uuid | no | | matches `issue_events.change_group_id`; bulk ops have one entry per issue sharing the group |
| issue_id | uuid | no | | no FK (survives purge) |
| actor_id | uuid | no | | only the actor (or admin) may undo |
| op | text | no | | `CHECK in ('delete','archive','move','status','priority','assignee','merge','security_level','bulk_update')` (first seven are the catalogue `issue.undo_applied.undo_of` values, `security_level` is added by the events addendum; `bulk_update` entries are stored per issue and reported as the original op) |
| before | jsonb | no | | snapshot sufficient to invert: `{team_id, number, status_id, label_ids, component_ids, cycle_id, project_id, parent_id, archived_at, deleted_at, moved_comment_ids, moved_attachment_ids, subscriber_ids, security_level_id, descendant_ids}`; `schema:1` (for `op='security_level'`: previous level, cascaded children and the subscribers removed by the change, S-9) |
| expires_at | timestamptz | no | now() + interval '24 hours' | setting `issues.undo_window_hours` |
| consumed_at | timestamptz | yes | | |

Index `(actor_id, expires_at DESC) WHERE consumed_at IS NULL` (the table has no `created_at` on purpose; `expires_at` is created plus 24 h so the order is the same), `(change_group_id)`, `(expires_at)`. **Retention:** `issues.expire_undo` deletes expired and consumed entries hourly; the snapshot (`before`) lives at most `issues.undo_window_hours` (default 24 h), so no title, comment body or other personal text outlives the window. Undo of a move restores the original `(team_id, number)` (the number is still reserved because numbers are never reused and the old key alias exists); if another change touched the issue since (`updated_at` > entry time and version differs), undo returns `409 conflict` with the diff. Trash restore (30 days, no table needed) is separate: `POST /v1/issues/{id}/restore`. Events: `issue.undo_applied` (plus the normal inverse events with `origin.type = undo`, new chain). Permissions: none own; the actor must still hold the permission of the original action (re-checked at undo time).

### 3.26a `issue_merges`
**Tier:** GA

Purpose: ticket merge record (requested by 05 R-3c) with its undo window. Support merge: source ticket is folded into a target ticket. Owned here because it moves comments, attachments, subscribers and worklogs; 05 supplies the hooks.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| source_issue_id | uuid | no | | tenant FK `issues`; no cascade (RESTRICT) |
| target_issue_id | uuid | no | | tenant FK `issues`; `CHECK (source_issue_id <> target_issue_id)` |
| change_group_id | uuid | no | | matches `issue_events.change_group_id` of `issue.merged` |
| moved | jsonb | no | | ids moved, `{v:1, comment_ids[], attachment_ids[], worklog_ids[], subscriber_user_ids[], checklist_item_ids[]}` (capped at 5000 ids per kind, else stored as a range job reference `{job_id}`) |
| cross_domain | jsonb | no | `'{}'` | what 05 moved, filled by 05's hook in the same tx: `{v:1, email_message_ids[], email_participant_user_ids[], customer_request_issue_ids[], csat_survey_ids[]}` so undo can reverse it |
| merged_by_id | uuid | no | | composite FK `workspace_members` |
| undo_until | timestamptz | no | | `created_at + setting issues.undo_window_hours` (24 h default) |
| undone_at | timestamptz | yes | | set by undo (event `issue.merge_undone`) |
| created_at | timestamptz | no | now() | |

Constraints: `unique(workspace_id, id)`; partial unique `(source_issue_id) WHERE undone_at IS NULL` (a ticket is merged at most once at a time). Indexes: `(target_issue_id, created_at DESC)` (merged-tickets panel), `(workspace_id, undo_until) WHERE undone_at IS NULL` (expiry job, shares `issues.expire_undo`), `(merged_by_id)` FK.
Security levels (S-5): a merge between issues of different `security_level_id` is refused (`409 security_level_mismatch`) unless the actor holds `security.level.assign`; the target's level wins, moved rows inherit it and source subscribers who cannot see the target are dropped instead of moved.
Behaviour (service tx): moves external and internal comments (`comments.merged_from_issue_id` set), attachments, worklogs, checklist items and subscribers to the target, sets the source `merged_into_issue_id`, moves it to the workflow's `is_duplicate_target` status (03) with the `duplicate` resolution, calls `sla.Stop(source)` and leaves the target's timers untouched, then calls 05's merge hook which re-points `email_messages.issue_id`, `issue_email_participants`, `customer_request_issues` and `csat_surveys` to the target and records what it moved in `cross_domain`. Undo within `undo_until` restores everything from `moved` and `cross_domain`, or answers `409 conflict` if the source or target changed after the merge. A merged source stays readable with a redirect banner (`merged_into_issue_id`).
RLS: standard. Events: `issue.merged`, `issue.merge_undone`. Permissions: `issue.merge`. Retention: with the issues; rows are kept after the window as the audit trail.

### 3.27 `external_refs`
**Tier:** launch

Purpose: idempotent import/sync identity map, links to external systems, and old-key redirects. Shared by all domains via `entity_type`.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | | PK |
| workspace_id | uuid | no | | |
| entity_type | text | no | | `CHECK in ('issue','comment','attachment','worklog','label','component','issue_type','project','milestone','cycle','customer','customer_contact','customer_request','user','release','document','kb_article')` (R20, 05 R-9: `customer_request` added; `customer`, `customer_contact` kept for CRM sync) |
| entity_id | uuid | no | | no FK (polymorphic); consistency checked by the importer and a nightly orphan report |
| kind | text | no | `'origin'` | `CHECK in ('origin','link','old_key','slug')`: `origin` (imported from), `link` (live sync partner), `old_key` (issue key redirect), `slug` (old URL slug of a project, document or KB article after rename or move; requested by 04, R20) |
| source | text | no | | `linear, jira, csv, github, draqen_key, ...` |
| external_id | text | no | | id in the source system; for `old_key`: `DQ-5`; for `slug`: the retired slug |
| external_key | text | yes | | human key (`ENG-123`) |
| external_url | text | yes | | |
| connector_id | uuid | yes | | tenant FK `(workspace_id, connector_id) -> sync_connectors(workspace_id, id)` (06), ON DELETE SET NULL (connector_id) (R20) |
| import_job_id | uuid | yes | | tenant FK `import_jobs` (06) |
| external_updated_at | timestamptz | yes | | for last-writer-wins conflict rules |
| last_synced_at | timestamptz | yes | | when the pair was last reconciled (R20) |
| last_synced_hash | bytea | yes | | hash of the last synced field set; skip no-op writes and detect conflicts (R20; replaces `content_hash text`) |
| sync_origin_tag | text | yes | | origin tag of the last write (`draqen` or `sync:<connector_id>`); matches `issue_events.origin_tag` for echo suppression (R20; replaces `last_write_origin`) |
| field_hashes | jsonb | yes | | F21 R-F21-11: `{field_key: hex sha256 of the value at last sync}`, `CHECK (pg_column_size(field_hashes) <= 4096)`; base values for three-way conflict detection without storing the values; `last_synced_hash` stays the whole-record hash |
| redirect_until | timestamptz | yes | | null = forever (old keys never expire by default) |
| created_at | timestamptz | no | now() |  |
| updated_at | timestamptz | no | now() |  |

Unique `(workspace_id, source, entity_type, external_id) WHERE kind IN ('origin','link')` (idempotent re-run: upsert target); unique `(workspace_id, external_id) WHERE kind='old_key'` (on conflict newest alias wins via upsert; handles team key reuse); unique `(workspace_id, entity_type, external_id) WHERE kind='slug'` (old project/document/KB slug redirect, newest wins). Indexes: `(entity_type, entity_id)` (show origin/links on detail page), `(workspace_id, source, external_key) WHERE external_key IS NOT NULL` (lookup by external key, MCP), `(import_job_id) WHERE import_job_id IS NOT NULL` (rollback/report), `(connector_id, last_synced_at) WHERE connector_id IS NOT NULL` (sync scan and FK index), `(workspace_id, source, entity_type, external_updated_at) WHERE kind IN ('origin','link')` (F21 R-F21-8: incremental scans), `(entity_type, entity_id) WHERE kind='slug'` is covered by the first index. Key resolution order for `GET /v1/issues/DQ-123`: 1) team by key + `unique(team_id, number)`; 2) `old_key` alias; 3) `team_key_aliases(workspace_id, team_id, key, retired_at)` (01, R13) for a renamed team key; redirect returns `301`-style `{ "moved_to": "WEB-9" }` for the client. Retention: kept with entity; deleted when entity purged except `old_key` (kept 1 year after purge, then dropped). Events: none directly. Permissions: `import.create`, `sync.connector.manage`, `sync.unlink` (06), read via `issue.read`.

### 3.28 Issue security levels (S1, tables owned here)

Purpose: Jira-style named levels that restrict an issue to chosen people, groups, roles and dynamic subjects regardless of team membership (`features/S1-issue-security-levels.md`, decisions D-perm-15 and the batch 6 answers). Four tables (`security_levels`, `security_level_owners`, `security_level_members`, `security_default_rules`), one column on `issues` (`security_level_id`) and one predicate fragment (3.28.6) that 01 plugs into the central visibility function (01 section 4.4, layer **L1b**). Nothing about a restricted issue may reach anyone outside the level: no existence leak, no count leak, no post-filtering. Entitlement key `security_levels` (proposed min plan Plus, D-issues-17); existing restrictions keep being enforced if the plan lapses (fail closed), only management is blocked.

Shared rules for the four tables: standard tenant RLS (`ENABLE` + `FORCE`, policy `tenant_isolation`); every table has `unique(workspace_id, id)`; user references are composite FKs to `workspace_members`; changes bump `workspaces.authz_version` through trigger `trg_bump_authz_version` (01 3.1.2; requested in section 8) so a membership change takes effect for the next request (sub-second, "within seconds" requirement); events go to `audit_log` (config store `AL`, hash chain) in the same transaction; a restrictive guard is **not** needed on these tables because only internal members with `security.level.read` reach the endpoints (member-type ceiling `internal`).

#### 3.28.1 `security_levels`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app UUIDv7 | PK |
| workspace_id | uuid | no | | |
| key | text | no | | slug `^[a-z][a-z0-9_]{1,31}$`, immutable; unique per workspace; API/import/filter key (`security_level:confidential`) |
| name | jsonb | no | | per language like `issue_types.name`: `{"en":"Confidential","de":"Vertraulich"}`; must contain the workspace default language; `CHECK (jsonb_typeof(name)='object')`; schema in 3.28.6 |
| description | text | yes | | `CHECK (char_length(description) <= 2000)`; shown to admins and to members of the level, never to others |
| color | text | no | `'#ef4444'` | `CHECK (color ~ '^#[0-9a-fA-F]{6}$')` |
| icon | text | no | `'lock'` | icon key from the icon set |
| position | int | no | 0 | order in pickers and admin list |
| is_active | boolean | no | true | false = archived: cannot be assigned or used in new default rules; **restriction keeps being enforced** on issues that still carry it |
| archived_at | timestamptz | yes | | `CHECK ((is_active) = (archived_at IS NULL))` |
| created_by_id | uuid | no | | composite FK `workspace_members` |
| version | int | no | 1 | |
| created_at / updated_at | timestamptz | no | now() | |

Constraints: `unique(workspace_id, id)`, `unique(workspace_id, key)`; max 200 levels per workspace (service; entitlement limit). Indexes: unique key (API lookup, import mapping); `(workspace_id, position) WHERE archived_at IS NULL` (pickers). Never hard-deleted: `issues.security_level_id` is `ON DELETE RESTRICT`, so a level that was ever used can only be archived; an unused level may be deleted (`DELETE` allowed only when no issue, default rule or event references it; service check, FK enforces issues). Events: `security_level.created`, `security_level.updated` (name, description, colour, order, reactivation), `security_level.archived`. Permissions: `security.level.read`, `security.level.manage`.

#### 3.28.2 `security_level_owners`
**Tier:** launch

Level owners manage the membership of their own level (S1 section 2, decided); they cannot rename, archive, or assign issues to the level, and ownership does not make them viewers.

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| workspace_id | uuid | no | | |
| level_id | uuid | no | | tenant FK `security_levels` CASCADE |
| subject_type | text | no | | `CHECK in ('user','group')` |
| user_id | uuid | yes | | when `subject_type='user'` |
| group_id | uuid | yes | | when `subject_type='group'`; every active member of the group is an owner |
| subject_member_type | text | no | `'internal'` | `CHECK (subject_member_type = 'internal')`; makes the composite FKs below reject customers and guests declaratively |
| created_by_id | uuid | no | | composite FK `workspace_members` |
| created_at | timestamptz | no | now() | |

Constraints: `CHECK ((subject_type='user' AND user_id IS NOT NULL AND group_id IS NULL) OR (subject_type='group' AND group_id IS NOT NULL AND user_id IS NULL))`; composite FKs `(workspace_id, user_id, subject_member_type) -> workspace_members(workspace_id, user_id, member_type)` and `(workspace_id, group_id, subject_member_type) -> groups(workspace_id, id, member_type)` (01 3.9, 3.19; null columns skip the FK); partial uniques `(level_id, user_id) WHERE subject_type='user'` and `(level_id, group_id) WHERE subject_type='group'`. Indexes: those uniques; `(workspace_id, user_id) WHERE subject_type='user'` ("levels I own" and the owner-shortcut check); `(workspace_id, group_id) WHERE subject_type='group'`. Authorization rule (not an atom): `may_manage_members(level) = Can(security.level.manage) OR actor is an owner of the level (user row, or member of an owner group)`. Events: `security_level.updated` with `changes: [{key: 'owners', ...}]`. Permissions: `security.level.manage` (set owners), owner shortcut for members.

#### 3.28.3 `security_level_members`
**Tier:** launch

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| workspace_id | uuid | no | | |
| level_id | uuid | no | | tenant FK `security_levels` CASCADE |
| subject_type | text | no | | `CHECK in ('user','group','role','dynamic')` |
| user_id | uuid | yes | | internal user; composite FK as in 3.28.2 |
| group_id | uuid | yes | | internal group; resolved through `group_members` (01) |
| role_id | uuid | yes | | internal role; composite FK `(workspace_id, role_id, subject_member_type) -> roles(workspace_id, id, member_type)` (01 3.16); matches every member whose base role (`workspace_members.role_id`) or any active, unexpired, unrevoked `role_assignments` row (direct or via group, any scope, elevations included) is that role |
| dynamic_kind | text | yes | | `reporter`, `assignees`, `customer_admins_of_issue_customer` (section 3.28.4) |
| subject_member_type | text | no | `'internal'` | `CHECK (subject_member_type = 'internal')` (applies to the static subjects; dynamic rows have no FK columns) |
| added_by_id | uuid | no | | composite FK `workspace_members` |
| created_at | timestamptz | no | now() | |

Constraints: `CHECK ((subject_type='user' AND user_id IS NOT NULL AND group_id IS NULL AND role_id IS NULL AND dynamic_kind IS NULL) OR (subject_type='group' AND group_id IS NOT NULL AND user_id IS NULL AND role_id IS NULL AND dynamic_kind IS NULL) OR (subject_type='role' AND role_id IS NOT NULL AND user_id IS NULL AND group_id IS NULL AND dynamic_kind IS NULL) OR (subject_type='dynamic' AND dynamic_kind IN ('reporter','assignees','customer_admins_of_issue_customer') AND user_id IS NULL AND group_id IS NULL AND role_id IS NULL))`; partial uniques `(level_id, user_id)`, `(level_id, group_id)`, `(level_id, role_id)`, `(level_id, dynamic_kind)` each `WHERE subject_type = '...'`. Static subjects are **internal only**: customers and guests can be members only through the two customer-capable dynamic kinds (`reporter` when the reporter is a customer, `customer_admins_of_issue_customer`); there is no way to list an individual customer user.
Indexes (each serves the snapshot resolver 3.28.5): the four partial uniques; `(workspace_id, user_id) WHERE subject_type='user'` (levels of an actor); `(workspace_id, group_id) WHERE subject_type='group'`; `(workspace_id, role_id) WHERE subject_type='role'` (also role-delete impact); `(workspace_id, dynamic_kind) WHERE subject_type='dynamic'`. Hard deletes of a group or role (purge) cascade here; archived groups and soft-deleted roles are skipped by the resolver, so access is lost, never gained (fail closed). Events: `security_level.member_added`, `security_level.member_removed` (payload `subject {type, id|kind, display}`; one event per row, bulk edits share a `change_group_id` in `audit_log.meta`). Permissions: `security.level.manage` or the owner shortcut. Preview "who can see this level" is computed on demand (`GET /v1/security-levels/{id}/preview`, expands groups and roles to users, paginated, itself audited at `log` level).

#### 3.28.4 Dynamic subjects (exact semantics)
| `dynamic_kind` | Row-level condition (alias `i` = issues) | Notes |
|---|---|---|
| `reporter` | `i.reporter_id = $uid` | the requester stored on the issue (a staff user, a customer user or a claimed stub); `created_by_id` is not a member unless equal to the reporter |
| `assignees` | `i.assignee_id = $uid OR EXISTS (SELECT 1 FROM issue_assignees ia WHERE ia.issue_id = i.id AND ia.user_id = $uid)` | any assignee, primary or not; being unassigned removes access (the subscriber cleanup of S-4 runs) |
| `customer_admins_of_issue_customer` | `i.customer_id = $sec_cust_admin_cust` | actor is a `customer`-type member whose base role or assignment is system role `customer_admin` (01) in its own organisation; `$sec_cust_admin_cust` is that `workspace_members.customer_id`, null for everybody else, so the arm never matches staff, stubs without org, or customer users |

#### 3.28.5 `security_default_rules`
**Tier:** launch

Default level applied at creation. Admin-set only (`security.default.manage`).
| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | app | PK |
| workspace_id | uuid | no | | |
| scope_type | text | no | | `CHECK in ('team','project','issue_type')` |
| team_id | uuid | yes | | tenant FK `teams` (01) CASCADE |
| project_id | uuid | yes | | tenant FK `projects` (04) CASCADE |
| issue_type_id | uuid | yes | | tenant FK `issue_types` CASCADE |
| level_id | uuid | no | | tenant FK `security_levels` RESTRICT; must be active (service) |
| created_by_id | uuid | no | | composite FK `workspace_members` |
| created_at / updated_at | timestamptz | no | now() | |

Constraints: `CHECK` that exactly the column of `scope_type` is non-null; one rule per scope target: partial uniques `(team_id) WHERE scope_type='team'`, `(project_id) WHERE scope_type='project'`, `(issue_type_id) WHERE scope_type='issue_type'`. Indexes: those uniques (create-path lookup); `(level_id)` (FK, "where is this level the default"). FKs to 04 are added in `009_cross_domain_fks`.
Resolution on create (`issues.create`, service, in the write tx), first match wins: **(1)** parent's level when `parent_id` is set and the parent has a level (sub-issue inheritance, 3.28.7 rule S-2); **(2)** explicit `security_level_id` in the request (admins with `security.level.assign` only); **(3)** default rule by specificity `project` > `issue_type` > `team`. A default (3) or inherited (1) level **always applies** (R3B-S3, batch 20: fail closed): the system sets it, the creator needs no membership, the response shows the created key and "restricted to <level>", and the creator may lose read access; the payload carries `ctx.security_default_applied_level_id` on `issue.created`. The first release has the default rule at **team scope only**; project and issue-type scope are after first release. Moving an issue to another team does not re-apply defaults. Events: `security_default.set`, `security_default.removed`. Permissions: `security.default.manage`.

#### 3.28.6 `issues.security_level_id` and the predicate

Column added to 3.6: `security_level_id uuid NULL`, tenant FK `(workspace_id, security_level_id) -> security_levels(workspace_id, id)` ON DELETE RESTRICT. Written only by the service path "set level" (needs `security.level.assign` + `issue.update`), by creation (resolution order above) and by the cascade job. Partial index `ix_issues_security (workspace_id, security_level_id) WHERE security_level_id IS NOT NULL` (all rows with a level, including trashed, because trash and purge views also apply the predicate; level change cascade, member-impact counts, hidden-count queries, 20 % restricted load test) and `ix_issues_security_team (workspace_id, team_id, security_level_id) WHERE security_level_id IS NOT NULL AND deleted_at IS NULL` (hidden counts by team for 04 dashboards). Every other index is unchanged: for the common unrestricted row the predicate is a cheap heap-side `IS NULL` test and the keyset indexes stay usable; a page that must skip many restricted rows scans more index entries, which is why the budget test runs with 20 % restricted rows (D-issues-14).

**The contract with 01 (section 4.4, layer L1b).** 01 composes `L1 team visibility AND L1b security level AND L2 member-type AND L3 permission plan`. This file owns the fragment; 01 supplies the parameters from its per-request snapshot and must emit the fragment on every compiled issue predicate (lists, single GET with `AND id = $1`, counts, search candidates, dashboards, exports, notification fan-out). Fragment, over alias `i` (every clause is omitted when its array or flag is empty so Owner/Admin and workspaces without levels pay nothing):
```sql
-- L1b security level. Omitted entirely when $sec_override is true or the workspace has no level in use.
AND ( i.security_level_id IS NULL
   OR i.security_level_id = ANY($sec_levels)
   OR (i.security_level_id = ANY($sec_lv_reporter)  AND i.reporter_id = $uid)
   OR (i.security_level_id = ANY($sec_lv_assignees) AND (i.assignee_id = $uid
         OR EXISTS (SELECT 1 FROM issue_assignees ia WHERE ia.workspace_id = $ws AND ia.issue_id = i.id AND ia.user_id = $uid)))
   OR (i.security_level_id = ANY($sec_lv_custadm)   AND i.customer_id = $sec_cust_admin_cust) )
```
Parameters, produced by `security.actor_context(workspace_id, user_id, member_type)` (SQL function, STABLE, one round trip, memoised per `(workspace_id, user_id, authz_version)`):

| Param | Meaning |
|---|---|
| `$sec_override` | `true` iff the actor holds `security.level.override` AND (actor's base role is `owner` OR setting `security.admins_see_all` is true) AND the request is not a view-as request (view-as runs with the target user and `$sec_override=false`, intersected with the admin's own fragment by 01's view-as rule). Use of the override is audited (below) |
| `$sec_levels` | level ids where an **active** level has a `user` row for the actor, a `group` row for a group the actor belongs to, or a `role` row for a role the actor holds (rules in 3.28.3). Always empty for `customer` and `guest` actors |
| `$sec_lv_reporter`, `$sec_lv_assignees`, `$sec_lv_custadm` | ids of levels (active or archived) having the respective dynamic row; the row-level condition is in the fragment; `$sec_lv_custadm` is empty unless `$sec_cust_admin_cust` is non-null |
| `$sec_cust_admin_cust` | see 3.28.4 |
| `$uid` | request user |

Resolver SQL (levels part; archived levels still match because enforcement does not depend on `is_active`):
```sql
SELECT DISTINCT m.level_id FROM security_level_members m
WHERE m.workspace_id = $ws AND (
     (m.subject_type='user'  AND m.user_id = $uid)
  OR (m.subject_type='group' AND m.group_id IN (SELECT gm.group_id FROM group_members gm WHERE gm.workspace_id=$ws AND gm.user_id=$uid))
  OR (m.subject_type='role'  AND m.role_id IN (
        SELECT wm.role_id FROM workspace_members wm WHERE wm.workspace_id=$ws AND wm.user_id=$uid AND wm.status='active'
        UNION SELECT ra.role_id FROM role_assignments ra
          WHERE ra.workspace_id=$ws AND ra.revoked_at IS NULL AND (ra.expires_at IS NULL OR ra.expires_at > now())
            AND ((ra.subject_type='user' AND ra.user_id=$uid)
              OR (ra.subject_type='group' AND ra.group_id IN (SELECT gm.group_id FROM group_members gm WHERE gm.workspace_id=$ws AND gm.user_id=$uid)))) ))
```
(joined with `roles.deleted_at IS NULL`, `groups.archived_at IS NULL`; internal actors only). Expiring elevations and assignments are handled by the same `authz_version` bump the expiry jobs already perform.

**Spike patch (Nov 19), S8 'Doc changes required' (3.28.6):** every subquery of the fragment carries `workspace_id = $ws` as a constant parameter (never only the correlated `i.workspace_id`), and the referenced table needs an index starting with `workspace_id` (`ix_ia_user`, `ix_il_label`, `ix_shares_*`). Verified failure mode: workers on `BYPASSRLS` ran the 50-row list in 17 ms (hashed SubPlan scanning `issue_assignees_pkey`, 7,086 buffers) versus 0.94-1.05 ms with the constant; RLS had silently supplied the qual before. The array form above is confirmed as the normative form (the `EXISTS (security_level_members ...)` form of 01 4.4 measured within 0.3 ms). RLS cost of the restrictive `security_level_guard`: +0.2-0.35 ms per list, +0.2 ms per get, +25-30 ms on an exact count of a 100k-row team (use the counters, 3.1b); plain `current_setting` in `tenant_isolation` is as fast as the InitPlan form.

Rules that the fragment relies on:
1. **Same layer as team privacy**: it is ANDed, never ORed with L3, so no role grant (including workspace-wide `issue.read` for Admin or a label-scope allow) can widen it; only `$sec_override` removes it. A deny cell in L3 still applies after it.
2. **Customers and guests**: the fragment applies to them too and their static array is empty, so they see a restricted issue only through the `reporter` or `customer_admins_of_issue_customer` arms and still must pass L2. An explicit `issue_shares` grant (01) does **not** make a restricted issue visible and `issue.share.*` refuses restricted issues (no branch in L2 reads the level).
3. **Single resource** answers 404 (same body and comparable timing as a non-existent key, because the lookup is the same `WHERE ... AND key` query with the fragment, and the 404 path does not branch on existence); `security.access_denied_probe` is emitted from the outbox after the response when the setting `security.log_probes` is on.
4. **Children inherit**: comments, attachments, worklogs, checklist items, relations, mentions, subscribers, text versions, undo entries and `issue_events` carry no level of their own. Every query that reads them and is not already scoped by one visible issue id must join `issues i ON i.id = <child>.issue_id` and append the L1 and L1b fragments for `i` (helper `authz.SQLChild(plan, 'i', 'c.issue_id')`): comment search, "mentioned me", "my activity", worklog reports, notifications fan-out, email threading, sync and `GET /v1/events` feeds. `issue_events` additionally carries `payload.ctx.security_level_id` (the level at event time) for outbox consumers that must decide without a join (webhooks, Slack/Teams, SIEM).
5. **Override is audited**: single GET with `$sec_override` also selects `sec_via_override = NOT (<fragment evaluated with $sec_override=false>)`; lists, search and exports check the same expression on the returned page. If any returned row has it true the service emits `security.override_used` (aggregated per actor, resource kind and level per 15 minutes; first use in a session is immediate). Dashboard hidden counts do not use the override.
6. **Search, FTS, trigram, quick search, key lookup, counts, keyset totals, sub-issue rollup lists, saved views, roadmap, release notes, KB links, SLA reports, embeddings retrieval and AI context** all append the fragment to the candidate query before ranking, never after; the fuzz test (S1 section 8) enumerates every route compiled by `authz.SQL`.
7. **Entitlement lapse**: `$sec_levels` and the dynamic arrays are computed from stored rows regardless of plan; losing `security_levels` only disables the admin endpoints.
8. **Hidden-count query (not launched, R2-S11)** (04, setting `security.show_hidden_counts`): `SELECT count(*) FROM issues i WHERE <non-security filters> AND i.security_level_id IS NOT NULL AND NOT (<L1b fragment>)` using `ix_issues_security_team`; 04 returns `{visible, hidden_count}` (not launched) and applies the dimension rule of S1 section 4.

Function surface of schema `security` (migration `013`): `security.actor_context(ws, uid, member_type) -> record`, `security.row_visible(ws, uid, member_type, issue_id) -> boolean` (same logic for batch jobs, rollup recompute and tests; never used on list paths), `security.level_member_users(level_id) -> setof uuid` (preview, subscriber cleanup, fan-out filtering), `security.viewer_scope(ws, uid) -> record(override boolean, full_levels uuid[], mixed_levels uuid[])` (F22 R-5, consumed by F22/F23: `full_levels` are levels the viewer sees through a static member, `mixed_levels` those where only a dynamic subject may match, `override` is `$sec_override`; same inputs as `actor_context`, `STABLE`).

Defence in depth (D-issues-14, recommended): restrictive RLS policy `security_level_guard` on `issues`: `USING (security_level_id IS NULL OR pg_has_role(current_user, 'draqen_security_override', 'member') OR security_level_id = ANY (string_to_array(coalesce(nullif(current_setting('app.security_levels', true), ''), ''), ',')::uuid[]) OR <dynamic arms using current_setting('app.user_id')>)`. The request sets `app.security_levels` (static ids) next to the GUCs of R22; background workers acting for the system run as the NOLOGIN role `draqen_security_override` (`SET LOCAL ROLE`, purge, recompute, rollup, import). Privileged modes are roles, not flags (01 section 4.5); the guard placeholder is now the real predicate above. A forgotten fragment then returns no restricted rows instead of leaking them.

#### 3.28.7 Behaviour rules (service, in the write transaction)
- **S-1 Who may set the level**: only `security.level.assign` (Owners and Admins by default). Creating a sub-issue, merging or moving never needs it because those paths apply rules S-2 to S-6 mechanically. Removing the level (`security_level_id = null`) needs the same atom and a mandatory reason.
- **S-2 Sub-issue inheritance**: a new sub-issue defaults to its parent's level (creator-visibility rule of 3.28.5 applies). Changing a parent's level takes `cascade` = `none` (default for API) or `children` (default in the UI dialog): `children` sets the level on all descendants (batch job `issues.apply_security_level` for more than 200 descendants, progress visible, one `issue.security_level_changed` per issue sharing the `change_group_id`). A child may later be given a different level by an admin.
- **S-3 Reparenting**: moving an issue under a parent with a different level does not change its level; the rollup rule S-7 keeps the counts safe.
- **S-4 Level change effects** (one tx): validates the level (active; or `null`); updates the row; bumps `version`; **removes subscribers who would lose access** (`issue_subscribers` rows whose user fails the new predicate, event `subscriber.removed` with reason `access_lost`, the set is stored in the undo entry); removes the issue from inbox items and pending notification rows of users who lose access (06 rule via the event); recomputes parent rollups (S-7); writes `issue.security_level_changed` (below) and an `audit_log` row with `before/after` (`{security_level_id, key, name}`); notifies the owners of the old and the new level (`system_notice`); revokes nothing from `issue_shares` but they stop matching (rule 2 above) and are reported in the response for admin cleanup.
- **S-5 Merge and duplicate**: ticket merge (3.26a) between issues of different levels is blocked (`409 security_level_mismatch`) unless the actor holds `security.level.assign`; an admin merge keeps the **target's** level, moved comments, attachments, worklogs and checklist items inherit it, and source subscribers who cannot see the target are dropped (not moved). `duplicate` relations between levels are allowed (the relation renders per 3.12 note below). Duplicate move-and-link (`duplicate_behavior`) never changes either level.
- **S-6 Relations** (R3B-S1, batch 20): a relation whose other side the viewer cannot see is **omitted** for everyone below the level (no placeholder, no `restricted` field, no key, title, status, type or team; counts exclude it); the hidden side's page never lists the visible side to people who cannot see the hidden issue (it is simply unreachable). Graph/dependency views drop placeholder nodes.
- **S-7 Rollups**: an issue X contributes to an ancestor A's `child_count`, `child_done_count` and `rollup_*` only if `X.security_level_id IS NULL OR X.security_level_id = A.security_level_id`. A hidden child can therefore never change a number that a viewer of the parent sees; admins see the same reduced numbers plus the sub-issue list. Trigger `issues_counters` and job `issues.reconcile_rollups` implement this; changing a level triggers re-contribution for all ancestors in the same tx.
- **S-8 Mentions and autocomplete**: `@issue` autocompletion, quick search, "link issue" pickers and mention previews use the predicate; a mention of a restricted issue key typed by someone who cannot see it stays plain text (resolved at render per viewer). Mentioned users who cannot see the issue produce no notification.
- **S-9 Undo**: `issue_undo_entries.op = 'security_level'`; `before = {security_level_id, subscriber_ids[], descendant_ids[]}`; undo restores the level, cascaded children and the removed subscribers that still pass the predicate; actor must still hold `security.level.assign`.
- **S-10 Import/sync**: importers map source security levels to levels by `key` (`import_jobs.mapping.security_levels`), unmapped source levels fail closed (the issue imports restricted to a quarantine level `imported_unmapped`, auto-created inactive-for-members, visible to override holders only) rather than public; sync writes that would lower restriction are rejected (`conflict`) unless the connector actor holds `security.level.assign`.
- **S-11 Webhooks, chat, export, AI (contracts for 06/04)**: events whose `ctx.security_level_id` is not null, or whose `updated_from.security_level_id` is not null, are delivered only to webhooks with `include_restricted = true` created by a user who could see that level at creation and still can (re-checked on each delivery, else suppressed and audited); Slack/Teams routing is suppressed unless the channel is bound to the level; email/inbox/notification bodies are rendered per recipient after the predicate check; exports and report runs filter by the exporter's predicate; embeddings store `security_level_id` and retrieval applies the fragment. Rules (after commit) may still run on restricted issues, but actions that leave the workspace (outgoing webhook, Slack/Teams/email post, external create) are blocked unless the target is level-bound or opted in, and run-as actors are evaluated with the predicate.
- **S-12 Public share links** (views, roadmap, release notes, dashboards, 04) never contain restricted issues; links of internal shares apply the viewer's predicate.

#### 3.28.8 JSON schemas
`security_levels.name` (key `v` omitted, object of language tag to string, same shape as `issue_types.name`):
```json
{"type":"object","minProperties":1,"propertyNames":{"pattern":"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$"},"additionalProperties":{"type":"string","minLength":1,"maxLength":80}}
```
Set-level API body (`PATCH /v1/issues/{id}` field and bulk op `set_security_level`):
```json
{"type":"object","required":["security_level_id"],"properties":{
  "security_level_id":{"type":["string","null"],"format":"uuid"},
  "cascade":{"enum":["none","children"],"default":"none"},
  "reason":{"type":"string","maxLength":500}},"additionalProperties":false}
```
(`reason` required when the new value is null.) Blueprint payload slice `security.v1` applied by 03's blueprint mechanism (levels are empty by default; shared members are role or dynamic only because users and groups are not portable):
```json
{"type":"object","properties":{"v":{"const":1},
 "security_levels":{"type":"array","maxItems":50,"items":{"type":"object","required":["key","name"],
   "properties":{"key":{"type":"string","pattern":"^[a-z][a-z0-9_]{1,31}$"},"name":{"$ref":"#/$defs/i18n"},
     "description":{"type":"string"},"color":{"type":"string"},
     "members":{"type":"array","items":{"oneOf":[
        {"type":"object","required":["subject_type","role_key"],"properties":{"subject_type":{"const":"role"},"role_key":{"enum":["owner","admin","developer","developer_lead","qa","product_manager","support_agent","support_lead","viewer"]}}},
        {"type":"object","required":["subject_type","dynamic_kind"],"properties":{"subject_type":{"const":"dynamic"},"dynamic_kind":{"enum":["reporter","assignees","customer_admins_of_issue_customer"]}}}]}}}}},
 "security_default_rules":{"type":"array","items":{"type":"object","required":["scope_type","scope_key","level_key"],
   "properties":{"scope_type":{"enum":["team","issue_type"]},"scope_key":{"type":"string"},"level_key":{"type":"string"}}}}}}
```
Level-member audit `before/after` and event payloads are specified in `catalogs/addenda/02-events.md`.

### 3.29 Service contracts requested by F docs (no DDL)
All run in the caller's transaction (R11), write `issue_events`/outbox/`change_log` under one `sync_id`, and apply L1b through `security.row_visible` where they read other issues.
- `Service.SetSortKeys(ctx, tx, []KeyAssign)` (F08): writes `sort_key` only, no `version`/`updated_at` bump (trigger `issues_touch`), writes `change_log` and the outbox-only `issue.reordered` (`batch_id`, `change_group_id` per `catalogs/addenda/F08-events.md`). New issues get `sort_key = sortkey.Between("", min live sort_key of the team)` (top of manual order). `GET /v1/issues/{ref}?include=detail_min` returns title, `description_json`, labels, assignees, parent, children, relations, custom for hover prefetch.
- `Service.Update(ctx, tx, id, patch, opts{Via, ExpectedVersion, ChangeGroupID, BypassGates})`, `MoveTeam`, `MarkDuplicate` (F09/F08): `IssuePatch` also accepts `gate_override {reason}` and `comment {body_json, visibility}` so a `comment_required` gate is retried atomically; failures return `*GateFailedError`.
- `Repo.SetTriage(ctx, tx, id, TriageUpdate)` (F09): single writer of the five triage columns (`triage_state`, `triage_entered_at`, `triage_snoozed_until`, `triaged_at`, `triaged_by_id`); the CHECKs of 3.6 apply; the service calls `triage.Hook.Entered(ctx, tx, issueID, reason)` before commit whenever it sets `triage_state='pending'`.
- `SystemMoveStatus(ctx, tx, issueIDs, toStatusID, via)` and `SystemPatchCustom(ctx, tx, jobID, issueIDs, fieldID, fn)` (F06): normal write path, actor `system`, gates bypassed, bulk optimised; emit `issue.status_changed` / `issue.field_changed` with `via` (`status_deletion_plan`, `field_convert`, `field_rollback`).
- `BatchSetCycle(ctx, tx, ids, cycleID, reason, changeGroup)` and `SetVersions(ctx, tx, issueID, kind, versionIDs)` (F11): accept an open transaction; `reason in (manual, planning, rollover, bulk, move)` as the catalogue enum; `cycle.team_id = issue.team_id` stays trigger-enforced; versions emit `issue.field_changed` (`fix_versions`/`affects_versions`) after `field.<key>.edit`.
- `PublishDenormalised(ctx, tx, ws, issueIDs, fields)` (F14): emits `change_log` update packets for `demand_*` writes made by 05 without bumping `version` and without an `issue_events` row; `RepointCustomer(ctx, tx, ws, from, to, batch, afterID)` and `SetCustomerForIDs(ctx, tx, ws, ids, to)` (customer merge and its undo) write `customer_id`, bump `version`, emit `issue.customer_changed` with `via='customer_merge'`.
- `BulkWriter` (F21 R-F21-1, package `internal/issues/bulk`): `InsertIssues`, `UpdateIssues`, `InsertComments`, `InsertRelations`, `SetParents`, `InsertWorklogs`, `InsertAttachments`, `PurgeForRollback`. Preserves `created_at`/`updated_at`/`completed_at`, reserves one block of `team_counters.next_number` per batch (<= 250), stamps `origin`, `origin_source`, `import_job_id`, `created_by_type='import'`, runs as the NOLOGIN role `draqen_bulk_import` (parent depth then limited by the column cap 9 only), writes one `issue_events` row per issue (`reason='import'`) and one outbox row with `envelope.suppress` from options. The public path gets the same effect from request header `Draqen-Import-Job: <id>` (callers with `import.create`): suppress `notifications`+`sla`, allow `created_at`/`updated_at` overrides on issues, comments and worklogs, tag rows with the job; ignored with `400 validation_failed` otherwise (R-F21-12).
- `files.PutStream(ctx, ws, PutIn{Purpose, Name, Mime, Size, Body, Source})` and `files.Put` (F21, F02): server-side upload for workers (purposes `import`, `export`, `editor_image`), same `files.scan` pipeline; `files.Resolve`, `files.Attach(purpose='project_resource')`, `files.CopyToPublic(ctx, fileID, key)` (F13, copies to the public bucket, never serves private storage) need no DDL.
- Read helpers: `issues.CountActive(ctx, tx, ws, limit)` (F25; non-archived, non-deleted, `LIMIT limit+1` index scan), `CountByTeam`, `MoveBatch(tx, ws, from, to, afterID, limit<=500)` (F03; handles key change, `external_refs`, workflow remap), `GetHeader(ctx, id) IssueHeader{ID, Identifier, TeamID, CustomerID, Visibility, SecurityLevelID}` (F02), `Lookup(ctx, ids) []IssueChip{ID, Identifier, Title, StatusCategory, StatusName, Restricted}` (F12; restricted issues return `Restricted=true` with no title to non-members), `ResolveKey(ctx, ws, key) (id, movedTo, err)` (F20, F21; includes `external_refs.old_key`), `CustomerPredicate(actor)` (6.2), `Unsubscribe(ctx, tx, issueID, userID, reason)` (F17; emits `subscriber.removed`), `ReassignOpen(tx, ws, from, to)` (F02, via job `issues.reassign_open`), `labels.EnsureSystem(ctx, tx, ws, 'migrated')` (F21).
- Write options carry `chain_id`, `chain_depth`, `chain_rules` (F18) and `origin_tag` (F20, F26 header `X-Draqen-Origin: undo`); `chain_id`/`chain_depth`/`origin_tag` land in `issue_events` and the outbox envelope, `chain_rules` in the envelope only.

## 4. Invariants and business rules

| # | Rule | Enforced in |
|---|---|---|
| 1 | `(team_id, number)` unique; numbers allocated only via `team_counters`, never reused | DB unique + service |
| 2 | `status_id` belongs to the workflow resolved for `(team_id, issue_type_id)` and the type is enabled in the team | DB trigger `issues_status_guard` |
| 3 | `status_category` equals `statuses.category`; completed/canceled timestamps consistent | DB trigger + CHECK |
| 4 | Parent/child allowed by `issue_type_rules`, no cycles, depth <= setting, top-level allowed by type | DB trigger `issues_parent_guard` |
| 5 | `milestone.project_id = issue.project_id`; `cycle.team_id = issue.team_id`; component/label team scope matches issue team | DB triggers |
| 6 | Exactly one primary assignee when any assignee exists; `issues.assignee_id` mirrors it | DB constraint trigger |
| 7 | Gates and validators (required fields, role_in, comment policies) run **in the write tx** before commit (R11); the import private path may set `bypass_gates` (needs `import.bypass_gates`, audited as `gate.bypassed`). Automation rules run **after commit** from the outbox, never inside the issue tx; the only in-tx hooks are gates and `sla.Recompute` (05) | service (workflow/rules modules) |
| 8 | Internal comments, internal attachments, non-customer worklogs and `internal` events never reach customer/guest member types: query predicate + restrictive RLS guards | service predicate + DB RLS |
| 9 | External -> internal comment change is denied once `exposed_at` is set unless override permission with audit; internal -> external allowed with audit event and sets `exposed_at` | DB trigger + service |
| 10 | Customer visibility predicate (6.2) is appended to every issue/comment/search/count query for customer and guest members and cannot be removed by API filters | service query compiler |
| 11 | Files: size <= workspace limit <= instance cap 100 MB; only `uploaded` + (`clean`/`skipped`) downloadable; infected never | service + CHECK |
| 12 | Rich text: whitelisted nodes, `*_text` derived in the same tx, mentions diffed into `mentions` | service |
| 13 | `version` increments only on user-facing edits; clients send `expected_version`, mismatch -> 409 | trigger + service |
| 14 | Moving a team: new number, `old_key` alias, status mapped by category into new workflow, team-scoped labels/components/cycle cleared (recorded in undo entry), subscribers kept | service (tx) |
| 15 | Duplicate (`move_and_link`): `duplicate` relation, status -> the status flagged `statuses.is_duplicate_target` in the issue's workflow (03; category canceled), `resolution_id` = resolution with `system_key='duplicate'`, subscribers added to original (setting). `link_only`: relation only. `off`: action hidden | service |
| 16 | Triage: `triage_state` pending on entry to a `triage`-category status or intake; accept requires status in a non-triage category, sets `triaged_at/by`; decline requires a `decline_reason` resolution, moves to a canceled status; duplicate needs an original | service + CHECK |
| 17 | Time rollups: `time_spent_s` = sum(worklogs); ancestors' `rollup_*` updated in the same tx; nightly reconcile | triggers + job |
| 18 | `customer_shared` is required for a customer to see an issue through mode (`org`/`own`); an explicit share (01 `issue_shares`, user or organisation grantee, active) is the only other route and needs no `customer_shared` (it overrides `visibility='internal'`, S7); customer-created issues start `customer_shared`; the hide label always wins, including over shares and over the customer's own tickets | predicate |
| 19 | Reopen by customers requires `issue.reopen` and category in (completed, canceled); moves to the default status (`statuses.is_default`, 03) of the issue's workflow unless a team setting names another reopen target | service |
| 20 | Imports/sync never create events in `customer` visibility and never notify (flag `source in ('import','sync')`) | service |
| 21 | Soft-deleted issues are invisible everywhere except trash; their comments/attachments are invisible; purge cascades in service order | predicate + job |
| 22 | Webhook/event payloads exclude internal rows unless webhook `include_internal` | 06 consumer |
| 23 | `sla_next_due_at`, `sla_state`, `demand_*` columns are written only by 05's engine/rollups inside the transaction that changes the underlying rows; no pause logic reads a status flag, pause comes from `sla_pause_rules` (R3) | 05 service + `issues_touch` exclusion |
| 24 | Every event row has `sync_id` allocated from `workspace_sync` in the same tx; machine-caused events carry the trigger's `chain_id` and `chain_depth + 1`, root events a fresh chain (R6, events 1.6) | service |
| 25 | A ticket is merged at most once at a time; merge and undo are atomic with 05's hook; target timers are never reset | DB partial unique + service |
| 26 | When a customer-type `reporter_id` has a membership with non-null `customer_id` and `issues.customer_id` is set, they must be equal (stub requesters with `customer_id` NULL are exempt, S8; staff or the domain mapping sets the org later). No second org column exists on `issues` (S6) | service check at create/customer change |
| 27 | S1: an issue with `security_level_id` is visible only to actors passing L1b (3.28.6); comments, attachments, worklogs, checklist items, relations, mentions, subscribers, text versions, undo entries and events inherit it, i.e. they are never returned without joining the issue and applying L1 and L1b; deleting or restoring never changes the level | predicate in every compiled query + restrictive RLS guard (D-issues-14) + fuzz test |
| 28 | S1: only `security.level.assign` changes `security_level_id` after creation; creation applies sub-issue inheritance, an explicit level (admins only) or the default rule, and a default level always applies (R3B-S3; fail closed, no warning path) | service + trigger `issues_security_guard` |
| 29 | S1: a level change removes subscribers (and inbox/notification items) who lose access, recomputes ancestor rollups (S-7), emits `issue.security_level_changed`, notifies owners of the old and new level and writes an `audit_log` row with before/after, all in one tx (or by the cascade job for large trees) | service + job `issues.apply_security_level` |
| 30 | S1: ancestors' `child_count`, `child_done_count` and `rollup_*` exclude children whose level differs from the ancestor's (S-7), so no number visible on a parent depends on an issue the viewer cannot see | trigger `issues_counters` + reconcile job |
| 31 | S1: a restricted issue is never exposed through shares (`issue_shares` do not satisfy L1b), public/roadmap/release/dashboard share links, public KB links, customer queues, webhooks without `include_restricted`, chat channels not bound to the level, exports of other users, embeddings retrieval or AI context of other users | predicate + consumers (06, 04, 05) |
| 32 | S1: a level in use cannot be deleted (FK RESTRICT); archiving keeps enforcement; owners and members can only be internal users, groups or roles (declarative FKs); customers match only dynamic subjects | DB + service |
| 33 | S1: Owner override only via `security.level.override` and `$sec_override`; every use that actually returns a row the actor would not otherwise see is audited (`security.override_used`); view-as never carries the override | service + 01 view-as rule |
| 34 | Delete defaults (P02.2): archive `issue.archive` for all internal roles that can edit; delete (to trash, `issues.trash_retention_days` = 30, undo window 24 h) `issue.delete` only for Developer lead, Admin and Owner by default; purge `issue.purge` Admin and Owner only; max sub-issue depth 5 (`issues.max_sub_issue_depth`) | catalogue default grants (addendum `02-permissions.md` section B) + settings |
| 35 | Retention importance (P02.3): `files.importance` in (`normal`,`not_important`,`keep`); only 06's `retention.purge_not_important` deletes `not_important`, never `keep`; purge deletes the storage object and marks `status='deleted'`, leaves the `attachments` row as a tombstone ("file removed by retention") | service + job (06) |
| 36 | F-doc rules: (a) writes to an issue of a team with `teams.archived_at IS NOT NULL` and F03 `issue_handling = readonly` fail `409 team_readonly` (state lives in 01 `teams`; no issue column); (b) `PATCH custom.<key>` fails `409 field_locked` while a `field_change_jobs` row (03) for that field is `queued` or `running` (`fields.IsLocked`, cached 5 s; F06); (c) a client-supplied `id` on create of an issue, comment, worklog, checklist item or attachment must be a UUIDv7 whose timestamp is within +/-24 h of server time, else `422 validation_failed` (F26 offline creation); (d) rich-text etags are computed by the service as `hex(sha256(canonical json))[:16]` per field; no column (F05) | service + `team_readonly`/`field_locked` problem codes |

## 5. Keyset pagination and list-to-index map

Cursor = opaque base64 of `(sort values..., id)`; `WHERE (sort_cols, id) > (:cursor...)` row-comparison (mixed directions expand to `OR` chains the planner maps to the index). Total count only with `?count=true` (counts use the same partial index, capped at 10k with `count_capped=true`). *Spike patch (Nov 19), S8: team and sidebar counts (team + status category) use the exact counters `team_issue_counts` (3.1b) plus a live count of restricted rows; the 10k cap stays for filtered counts.*

| UI list (source doc) | Sort | Index |
|---|---|---|
| Team All issues, manual (issue-list s1, s3) | `sort_key,id` | 1 |
| Team All issues default / priority (s11) | `priority_sort, updated_at desc, id desc` | 2 |
| order_by updated / created / due (12 s4) | | 3, 4, 5 |
| Active tab (s11: started+unstarted) | manual / priority | 9 / 8 |
| Backlog tab | manual / priority | 11 / 10 |
| Group by status, board columns (s3, s5) | manual / priority | 6 / 7 |
| Team + status filter, order updated (Spike patch (Nov 19), S8) | `updated_at desc, id desc` | 43 |
| Team + assignee filter, order updated (Spike patch (Nov 19), S8) | `updated_at desc, id desc` | 44 |
| Bootstrap / delta sync chunks (F17, F26) | `sync_id` | 45 |
| Group by assignee / swimlane assignee | per group `assignee_id` | 23 (+ `issue_assignees` for multi) |
| Group by project / cycle / milestone / component / label | per group | 25 / `issue_components`, `issue_labels` reverse indexes |
| Group by customer / demand | per group | 26 / 16 |
| Triage tab + count (views s4) | `triage_entered_at,id` | 12 |
| Support queue: Unassigned, Mine, Breaching soon, Waiting on customer, All (customers-support s2) | `sla_next_due_at` / `updated_at` | 14, 15 (Mine joins `issue_assignees`; Waiting on customer = `sla_state='paused'` (pause decided by `sla_pause_rules`, 05) ordered by `last_customer_reply_at`) |
| My issues: Assigned | `updated_at desc` | `issue_assignees (workspace_id, user_id, issue_id)` then top-N sort (<5k rows) |
| My issues: Created / Reported by me | `created_at desc` | 21 / 22 |
| My issues: Subscribed | `updated_at desc` | `issue_subscribers (workspace_id,user_id,issue_id) WHERE state='subscribed'` then top-N |
| My issues: Mentioned me | mention `created_at desc` | `mentions (workspace_id,user_id,created_at desc)` |
| My issues: Activity | event `created_at desc` | `issue_events (actor_id, created_at desc)` |
| Customer My tickets (org / own mode) | `updated_at desc` | 26 / 22 |
| Workspace views / home widgets (views s1, s3) | updated / priority / due / sla | 17, 18, 19, 20 |
| Sub-issues nested list | `sort_key` among siblings | 24 |
| Comments tab | `created_at asc, id` | `ix_comments_issue` |
| History tab | `created_at desc, id desc` | `issue_events` partition index `(issue_id, ...)` |
| Worklog tab | `started_at desc` | worklogs `(issue_id, started_at desc, id desc)` |
| Quick search (FTS prefix, S8) / duplicate hints | `updated_at` / similarity | 32 (prefix), 31 (key); 33 only for duplicate hints |
| Archive / Trash | `archived_at` / `deleted_at` | 30 |

Queries that will not hold at 1M issues and are therefore restricted: free-text `contains` on description (use FTS, UI offers "search" operator), OR filters across unrelated indexed columns sorted by `sla_due`/custom field (planner falls back to bitmap + sort; capped at 10k candidate rows then "refine your filter"), cross-workspace-team lists sorted by due date without a `team`/`project`/`assignee` filter (use index 19 which is workspace-wide and open-only), group-by custom field without an expression index (served from GIN + in-memory grouping on <= 10k rows).

## 6. Filter compilation notes (AST -> SQL)

### 6.1 Targets
The filter AST (12 s5) compiles to one parameterised `WHERE` on `issues i`; all values are bind parameters; relative dates (`P2W`, `-P2W`) are resolved to absolute dates/timestamps in the workspace timezone before compile. Field mapping:

| AST field | SQL target |
|---|---|
| `id`, `identifier`, `number`, `team` | `i.id`; key parse -> `(team_id, number)`; `i.team_id` |
| `title` | `i.title` (`contains*` -> trigram `ILIKE`; `eq*`, `startsWith` -> btree/trigram) |
| `search` / text query | `i.search @@ websearch_to_tsquery('simple', :q)` OR `EXISTS (comments.search @@ ... AND comment visible to viewer)` |
| `description`, `acceptance_criteria`, `resolution_notes` `contains` | `i.search` weight-limited FTS, never `ILIKE` on `*_text` |
| `state.type` / `status.category` | `i.status_category`; `status` -> `i.status_id` |
| `priority` | `i.priority` (comparators numeric; Urgent=1 caveat: UI "high or above" maps to `lte 2 and neq 0`) |
| `assignee` (any) / `assignee.null` / `primary_assignee` | `EXISTS (issue_assignees ...)` / `NOT EXISTS` / `i.assignee_id` |
| `reporter`, `creator` | `i.reporter_id`; `i.created_by_id` |
| `labels` any / `every` / `none` | `EXISTS` / counting `EXISTS` per id / `NOT EXISTS` on `issue_labels` |
| `components` | `EXISTS issue_components` |
| `type` | `i.issue_type_id` (also by `level`, join `issue_types`) |
| `project`, `milestone`, `cycle`, `parent` | FK columns; `cycle: current/next/previous` resolves through `cycles` of the team at compile time (one lookup, parameterised ids); `parent.null` = top-level |
| `has_sub_issues`, `sub_issue_progress` | `i.child_count`, `i.child_done_count` |
| `relations.<type>` | `EXISTS issue_relations` (either direction per type) |
| `estimate`, `original_estimate`, `remaining`, `time_spent`, `rollup_*` | direct numeric columns |
| `due_date`, `start_date` | date columns; `completed_at`, `created_at`, `updated_at`, `started_at`, `canceled_at`, `triaged_at`, `sla_next_due_at` (API name `sla_due`), `last_customer_reply_at`, `last_agent_reply_at` timestamps |
| `customer`, `customer.tier`, `requester` | `i.customer_id`; join `customers` (05) for tier/owner (to-one join, tenant FK); `requester` = `i.reporter_id` / `i.requester_contact_id` |
| `has_sla`, `sla_state`, `sla_due`, `channel`, `demand.request_count`, `demand.customer_count`, `demand.revenue` | `i.has_sla`, `i.sla_state`, `i.sla_next_due_at`, `i.channel`, `i.demand_request_count`, `i.demand_customer_count`, `i.demand_revenue_cents` (direct columns, exposed in the filter schema as requested by 05 R-3b); per-timer detail via `EXISTS issue_sla` (05) |
| `triage_state`, `resolution`, `visibility`, `origin`, `origin_source`, `import_job` | direct columns |
| `security_level` (S1; operators `eq`, `in`, `none` = `IS NULL`, `any` = `IS NOT NULL`; value = level key or id) | `i.security_level_id`; the compiler always ANDs L1b, so `security_level:confidential` returns only rows the viewer may see and a non-member gets an empty list, never a count; picker values list only levels the viewer is a member of (override holders see all) |
| `subscriber`, `mentioned`, `shared_with` | `EXISTS` on `issue_subscribers`, `mentions` (`entity_type` in the four issue-scoped values), `issue_shares` (01; `revoked_at IS NULL`) |
| `has_attachments`, `comment_count` | `i.attachment_count > 0`, `i.comment_count` |
| `custom_fields.<key>` | see 6.3 |
| `archived`, `deleted` | `include_archived` toggles `archived_at`; `deleted` only for trash with `issue.restore` |

Rules: AND/OR/NOT map to boolean SQL; to-many fields use `EXISTS`/`NOT EXISTS` only (no joins that multiply rows, so keyset is stable); `none` = NOT EXISTS; max 8 `EXISTS` subqueries and depth 4 per filter (`validation_failed` above). Nested relation filters (`assignee.email`, `project.status`) are to-one joins to users/projects/cycles via their tenant FKs, limit 3 joins. Unknown fields -> `validation_failed` with `fields[]`. Saved views store the AST; the text query language parses to the same AST.

### 6.2 Customer visibility predicate (always ANDed, outer level)
For viewer with `member_type IN ('customer','guest')` (params: `:ws`, `:user`, `:cust` (viewer's `workspace_members.customer_id`; null for guests and unmapped stubs, which forces `:mode='own'`), `:mode`, `:hide_ids` (hide label plus its child labels, array; clause omitted when empty), compiled `:cust_filter` from `customers.visibility_filter`). Identical to 05 section 7.2:
```sql
-- Spike patch (Nov 19), S8: two-branch UNION shape (the former single `EXISTS(share) OR (mode AND filter)` could not use the customer indexes: p95 org 116, own 1,147, guest 437 ms; UNION: 9.3 / 12.7 / 5.8 ms at 1M issues, c=1)
SELECT u.* FROM (
  (SELECT <cols> FROM issues i                                       -- branch 1: mode
    WHERE i.workspace_id = :ws AND i.deleted_at IS NULL AND i.archived_at IS NULL
      AND i.visibility = 'customer_shared'
      AND ( (:mode = 'org' AND i.customer_id = :cust) OR (:mode = 'own' AND i.reporter_id = :user) )   -- composer emits the applicable arm
      AND (<compiled customer visibility_filter>)                      -- filter applies to this branch only
      AND NOT EXISTS (SELECT 1 FROM issue_labels il WHERE il.workspace_id = :ws AND il.issue_id = i.id AND il.label_id = ANY(:hide_ids))   -- only when :hide_ids is not empty; always wins (D-sd-4, S7)
      AND <L1b> AND <keyset on i>
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 50)
  UNION
  (SELECT <cols> FROM issue_shares s JOIN issues i ON i.workspace_id = s.workspace_id AND i.id = s.issue_id   -- branch 2: explicit share (01's table); wins over mode, filter and visibility='internal'
    WHERE s.workspace_id = :ws AND (s.user_id = :user OR s.customer_id = :cust) AND s.revoked_at IS NULL
      AND (s.expires_at IS NULL OR s.expires_at > now())
      AND i.deleted_at IS NULL AND i.archived_at IS NULL
      AND NOT EXISTS (<hide label as above>) AND <L1b> AND <keyset on i>
    ORDER BY i.updated_at DESC, i.id DESC LIMIT 50)
) u ORDER BY u.updated_at DESC, u.id DESC LIMIT 50
```
`<cols>` includes `i.updated_at` and `i.id`. Single GET adds `AND i.id = :id` to both branches; counts use `count(DISTINCT i.id)` over the union (not yet measured); search and exports append the same branches. Semantics are unchanged (the hide label beats everything; a share beats mode, filter and `internal`; the mode branch needs `customer_shared`).
Comments: `visibility='external' AND deleted_at IS NULL` (deleted threads show tombstone only when they have visible replies). Attachments: `visibility='customer'` and file clean/skipped. Worklogs: `is_customer_visible`. Events: `visibility='customer'`. Labels: `is_customer_visible`. Assignee names: replaced per `show_assignee_to_customers` before serialising (API layer, not SQL). Guests use the same predicate with `:mode='own'` (their real path is the share branch) plus role scope. Precedence (S7, D-sd-4, same sentence in 05): the hide label beats everything; an explicit share beats mode, filter and `visibility='internal'`; with no share, `customer_shared` plus mode plus filter decide. `own` mode is `reporter_id` only, as in 01 s4.4.

Security layer (S1): for **every** member type the compiler appends L1b (3.28.6) after the team layer (internal) or before the customer layer (customers, guests), so the compiled order is `tenant RLS, deleted_at, L1 team, L1b security, L2 member type, L3 permissions, user filter`. Customers reach restricted issues only through the dynamic `reporter` and `customer_admins_of_issue_customer` arms and still need the customer predicate above; a share row is not enough. User filters cannot disable L1b (`12` section 5).

### 6.3 Custom field filter and index strategy
- Default: `GIN (custom jsonb_path_ops)`. Compiles: `eq` select/checkbox/user/issue_ref -> `custom @> '{"<id>": "<v>"}'`; `multiselect/multiuser contains` -> `custom @> '{"<id>": ["<v>"]}'`; `null` -> `NOT (custom ? '<id>')`; `in` -> OR of containments (<= 20 values).
- Range/sort/group/text-prefix (`number`, `date`, `text startsWith`) cannot use GIN. A job creates, per workspace and field, a partial expression index `CREATE INDEX CONCURRENTLY ix_issues_cf_<field8> ON issues (workspace_id, ((custom->>'<id>')::numeric), id) WHERE workspace_id = '<ws>' AND custom ? '<id>' AND deleted_at IS NULL` (numbers: `::numeric`; dates and text: compare the raw text `custom->>'<id>' COLLATE "C"`, valid because dates are stored `YYYY-MM-DD`; `::date` is not IMMUTABLE and cannot be indexed).
- Trigger for index creation: admin ticks "optimise for filtering/sorting" on the field (03 `custom_field_defs.is_indexed`), or usage stats show the field in >= 3 saved views/boards sorts. Cap: 10 per workspace (instance-configurable); dropped when the field is archived. The query compiler checks a cached list of existing indexes and uses the expression form only when present, otherwise the GIN form (with the 10k candidate cap for sorts).
- Role fields (user/multiuser) are the common case and use containment GIN; group-by-role-field uses `custom->'<id>'` in memory over the filtered page set.

## 7. Example rows / seed data

Seeded by blueprints (03 applies them; this domain owns the rows). Names shown in `en`.

**Issue types**
| key | name | level | allow_top_level | default_customer_visible | Blueprints |
|---|---|---|---|---|---|
| `epic` | Epic | 2 | true | false | Software |
| `issue` | Issue | 1 | true | false | Software, Blank |
| `bug` | Bug | 1 | true | false | Software |
| `sub_issue` | Sub-issue | 0 | false | false | Software, Blank, Support |
| `ticket` | Ticket | 1 | true | true | Support |
| `incident` | Incident | 1 | true | true | Support |
| `problem` | Problem | 2 | true | false | Support |

Rules: Software: epic->issue, epic->bug, issue->sub_issue, bug->sub_issue. Support: problem->ticket, problem->incident, ticket->sub_issue, incident->sub_issue. Blank: issue->sub_issue. 03 creates the matching `team_issue_types` rows (each enabled type bound to the team default workflow; `issue`/`ticket` is default) when it applies the blueprint; this domain only seeds the types, rules, resolutions, labels and templates.

**Resolutions**: `resolution`: Fixed (`done`), Won't fix, Duplicate (`duplicate`), Cannot reproduce, Done. `decline_reason`: Out of scope, Spam, Not enough information, Duplicate (`duplicate`).

**Labels (system)**: `Migrated` (system_key `migrated`, colour `#8b5cf6`, `is_customer_visible=false`), `Hidden from customers` (system_key `hidden_from_customers`, `#ef4444`, not customer visible; set as `customers.hide_label_id`). Software also seeds team labels Bug? No: Bug is a type. Support seeds none.

**Templates**: Software "Bug report" (type `bug`, default for type): title_template empty, description JSON with headings "Steps to reproduce / Expected / Actual / Environment", `checklist: ["Reproduced", "Regression test added"]`, `custom` environment preset left empty. Support "Customer ticket" (type `ticket`): description prompt, `visibility: customer_shared`.

**Security levels**: blueprints seed none (P03.6). Example created by an admin in the UI: level `confidential` (name `{"en":"Confidential"}`, colour `#ef4444`, icon `lock`), members: role `admin`, group "HR team", dynamic `reporter`, dynamic `assignees`; owner: user "Head of HR"; default rule `{scope_type:'team', team: HR, level: confidential}`. A second level `security_incident` with dynamic `customer_admins_of_issue_customer` lets a customer's admin see incident tickets of their own organisation only.

**Example issue row** (abridged): `id=018f...`, `team_id=DQ team`, `number=123`, `issue_type_id=bug`, `title='Login fails on Safari'`, `status_category='started'`, `priority=2`, `priority_sort=2`, `assignee_id=U1` (primary of `issue_assignees` {U1 primary, U2}), `reporter_id=U3`, `custom={"<env field id>":"<option id for staging>"}`, `visibility='internal'`, `origin='imported'`, `origin_source='linear'`, plus label `Migrated` and an `external_refs` row (`kind=origin, source=linear, external_id='lin-uuid', external_key='ENG-77'`).

## 8. Requests to other domains

| To | Table | Item | Reason |
|---|---|---|---|
| 06 | job registry | **Spike patch (Nov 19), S8 request:** register job kind `issues.reconcile_team_counts` (nightly, class W, owner 02, handler in module `issues`, queue `dq-jobs-bulk`; recomputes `team_issue_counts` (3.1b) from `issues` and corrects drift; non-zero drift raises metric `issues_team_counts_drift`), **DONE Nov 19:** registered in 06 24.2 and 28.13.9 (queue spelled `jobs-bulk`); it is a class W kind, so it needs no entry in F27's `tick-daily-0330` list | exact team counters (S8 H6) |
| 01 | workspace_members | `unique(workspace_id, user_id)`; rows never hard-deleted (status `removed`), so composite user FKs from issue tables stay valid | tenant-safe user references |
| 01 | teams | `teams.lock_key(team_id)` is called by the issue create path when the first issue of a team is created (same tx as the `team_counters` row) | key immutability (01 request) |
| 01 | issue_shares | `grantee_user_id`, `revoked_at`, `expires_at` as in 01 s3.27 are what the predicate reads; deferred FK `issue_shares.(workspace_id, issue_id) -> issues` is added by 01 `0014` (this domain supplies `unique(workspace_id, id)` in `003_issues`) | R1 |
| 03 | team_issue_types | R2 columns; flag name aligned (`enabled`/`is_enabled`) and one unique `(team_id, issue_type_id)`; FKs to `issue_types` and `issue_templates` target this file's `unique(workspace_id, id)` | R2, trigger `issues_status_guard` |
| 03 | statuses, workflows | `unique(workspace_id, id)`; `workflow_id`, `category`, `is_default`, `is_duplicate_target`, `customer_label` (read); on `category` change or status deletion plan completion enqueue `issues.recompute_status_category` (owned here); `statuses.pauses_sla` must not exist (R3) | status_category denormalisation, duplicate and reopen behaviour |
| 03 | custom_field_defs | `is_indexed boolean`, `schema_version int`, `is_role_field`; usage counters for index suggestion; type-change job rewrites `issues.custom` through this domain's batch API | 6.3 |
| 03 | settings keys | see Registry contributions | read by this domain |
| 03 | field_configs | field keys for sections this domain renders: `checklist`, `attachments`, `worklog`, `relations`, `components`, `labels`, `custom.*` | customer visibility of sections |
| 04 | projects, milestones, cycles | `unique(workspace_id, id)` (confirmed present); cycles carry `team_id`; milestones carry `project_id` | FKs and triggers |
| 04 | issue_versions | owns the affects/fix join; FK `(workspace_id, issue_id) -> issues(workspace_id, id)`; this domain emits `issue.field_changed` for version edits | R1.6 |
| 04 | rollups | read `issue_events.payload.from_category/to_category` and `ctx` (not `from_status_category`), `worklogs.started_on`, `mentions.entity_type` | consume this domain's names |
| 05 | customers, customer_contacts, intake_sources, email_messages | `unique(workspace_id, id)` | composite FKs |
| 05 | issue_sla, sla_pause_rules | after each SLA change write `issues.sla_next_due_at`, `issues.sla_state` in the same tx (`sla.Recompute`); demand rollups write `demand_*`; 05 reads no status flag for pause | R3, R5 |
| 05 | issue_shares | delete 05's section 3.11 and migration step; references 01's table only | R1 |
| 05 | merge hook | `MergeHook(source, target, tx)` re-points `email_messages.issue_id`, `issue_email_participants`, `customer_request_issues`, `csat_surveys`, returns the ids for `issue_merges.cross_domain`; `sla.Stop(source)` | `issue_merges` |
| 05 | customers | `visibility_filter jsonb`, `visibility_mode`; exports the function compiling the AST predicate | 6.2 |
| 06 | workspace_sync | table `workspace_sync(workspace_id pk, last_sync_id bigint)` and the helper `AllocateSyncID(ws, n)`; delete the line "sync id source owned by 02" and any `sync_id_seq` | R7 |
| 06 | import_jobs, sync_connectors | `unique(workspace_id, id)` | FKs |
| 01 | visibility function (4.4) | **Plug in layer L1b** between L1 team visibility and L2 member-type: emit the fragment of 3.28.6 on every issue predicate, parameters from `security.actor_context(ws, uid, member_type)` memoised in the snapshot per `authz_version`; `$sec_override` = holds `security.level.override` AND (base role owner OR setting `security.admins_see_all`) AND not view-as; view-as intersects both fragments; add `authz.SQLChild` for joined child tables; set GUCs `app.security_levels` and `app.security_override` for the restrictive guard (D-issues-14) | S1, P01.3 |
| 01 | `trg_bump_authz_version` | extend to `security_levels`, `security_level_members`, `security_level_owners` (membership change effective on the next request) | S1 |
| 01 | issue_shares | `issue.share.guest` / `issue.share.customer` must refuse a restricted issue; existing shares stop matching (they are not part of L1b) | 3.28.6 rule 2 |
| 01 | view-as | view-as requests never carry `$sec_override` | S1 |
| 01 | roles / groups | resolver reads `roles.deleted_at`, `groups.archived_at`; `customer_admin` system role detection for `$sec_cust_admin_cust` | 3.28.4 |
| 03 | settings keys | registered per P03.3: `security.admins_see_all` (workspace, bool, true), `security.show_hidden_counts` (workspace, bool, false; not launched, R2-S11); **new request**: `security.log_probes` (workspace, bool, false) for `security.access_denied_probe`, `security.cascade_default` (workspace, enum `none`/`children`, `children`, UI default for the cascade choice) | S1, P03.3 |
| 03 | blueprints | blueprint apply may seed `security_levels`, `security_level_members` (role and dynamic only) and `security_default_rules` through payload slice `security.v1` (3.28.8) by calling `issues.seed_security(...)`; default Software, Support, Blank seeds are empty (P03.6); applying never touches existing levels with the same key | P03.6 |
| 03 | field_configs | `security_level` is a core field key: visible only to users who can read the level; never `customer_visible`; its sidebar chip is hidden for non-members by the predicate itself | S1 section 7 |
| 03 | workflow gates | gates and validators that read other issues (parent, linked) use `security.row_visible` so a gate message cannot disclose a restricted issue | S1 |
| 04 | rollups, dashboards | every rollup family carries `security_level_id` as a dimension (null = unrestricted) and filters with the viewer's levels (`$sec_levels` plus dynamic evaluation is not possible on rollups, so dynamic-only members count as hidden in rollups; documented behaviour); `{visible, hidden_count}` per query; hidden-count source query in 3.28.6 rule 8; `security_level` saved-view filter; share links exclude restricted rows | P04.1, P04.3, S1 section 4 |
| 04 | documents, KB | `issues` embedded in documents or KB articles render as "Restricted issue" per viewer predicate | S1 |
| 05 | queues, SLA reports, customer portal | queue views and SLA reports append L1b and report restricted counts separately (P04.1); customers never receive a restricted issue unless dynamic member; merge hook refuses cross-level merges (S-5); `customer_request_issues` links to restricted issues render as placeholders for non-members | P05.6 |
| 06 | webhooks, Slack/Teams, notifications, email, export, embeddings, SIEM | implement S-11: `webhooks.include_restricted` (+ `include_restricted_enabled_by_id`, re-check on delivery), channel-to-level binding, per-recipient predicate check before rendering, export filtering, `embeddings.security_level_id` and retrieval filter, SIEM stream includes `security.*` events; job kinds in section 8b; `import_jobs.mapping.security_levels` | P06.6, P06.10 |
| 06 | files | retention job `retention.purge_not_important` reads `files.importance`; `keep` exempt; atom `retention.cleanup` (06) | P02.3 |
| 06 | (platform) | partition management job for `issue_events`; scheduled jobs in section 9; `retention_policies` keys; outbox rows per event | scheduling |
| 06 | notifications | consume `issue_events` via outbox; mention fan-out reads `mentions` and payload `added_mention_user_ids` | |

## 8a. Resolved requests

| From | Request | Decision | Where implemented |
|---|---|---|---|
| 01 | `issues`: `status_category`, `reporter_id`, `created_by_id`, `customer_id`, `visibility`, `issue_type_id`, `project_id`, `team_id`, indexes starting `(workspace_id, ...)` | accepted; modified: team/cycle/parent lists lead with `team_id`/`cycle_id` (globally unique ids behind composite tenant FKs) while customer, planning and rollup indexes are `workspace_id`-first | 3.6, 3.6.1 |
| 01 | `issue_labels (label_id, issue_id)`, `issue_assignees (user_id, issue_id)` indexes | accepted (already present) | 3.7, 3.9 |
| 01 | `issue_shares` not defined in 02; 02 supplies `issues(workspace_id, id)` unique | accepted (R1) | 3.14, 6.2 |
| 99 | Round 2: S3 `demand_revenue_cents`, S6 `customer_id` only (no `reporter_customer_id`), S7 share beats internal / hide label wins, S9 actor_type list, S15 `issue_events.team_id`, S16 no `actor_kind` | applied | 1 (11, 22), 3.6, 3.14, 3.24, 6.2, invariants 18, 26 |
| 01 | `reassign_user(workspace_id, from, to)` for placeholder merge | accepted; contract in "User reference columns" | section 8c |
| 01 | call `teams.lock_key(team_id)` on first issue | accepted | 3.1, section 8 |
| 03 | `issues.status_id` composite FK to `statuses`; type-change mapping job; `issues.custom` GIN and expression-index job | accepted | 3.6, 6.3, 9 |
| 03 | `issue_types.id` target of `team_issue_types` and `field_configs.issue_type_id`; `issue_templates` PK for `default_template_id`; templates payload accepts the blueprint payload | accepted; the template `payload` schema in 3.23 is the contract, blueprint templates must validate against it | 3.2, 3.23 |
| 03 | `issue_events` keep status ids forever, `via=status_deletion_plan` | accepted (no FK, no cascade) | 3.24 |
| 03 | confirm `statuses.category` values | accepted (six values, CHECK on `issues.status_category`) | 3.6 |
| 04 | FKs to projects/milestones/cycles, trigger milestone-project match | accepted | 3.6, 3.6.4 |
| 04 | issue indexes (project/milestone/cycle/team category/updated) | accepted | 3.6.1 items 25, 28 |
| 04 | `status_category` on `issues` | accepted | 3.6 |
| 04 | `issue_events` index `(workspace_id, team_id, created_at)` and payload fields `from_status_category`, `to_status_category`, `assignee_id`, `priority`, `project_id`, `issue_type_id` | modified: `team_id` column and index accepted; payload uses the catalogue names `from_category`/`to_category` plus a `ctx` block with the other fields | 3.24 |
| 04 | `mentions.entity_type` values `document, document_comment, project_update, kb_article` | accepted (R20) | 3.17 |
| 04 | `external_refs` kind `slug` | accepted (R20) | 3.27 |
| 04 | `worklogs.started_at date`, `is_billable`, index `(workspace_id, started_at)` | modified: `started_on date` carries the day, `started_at` stays a timestamptz; `is_billable` accepted | 3.21 |
| 04 | `files.purpose` `share_snapshot, dashboard_report, project_resource` | accepted (R20) | 3.18 |
| 05 | R-3 `issues` columns (`reporter_id`, `customer_id`, `visibility`, `intake_source_id`, `channel`, `sla_next_due_at`, `sla_state`, `last_customer_reply_at`, `last_agent_reply_at`, `demand_*`) | accepted; `sla_state` keeps `met`; revenue column is `demand_revenue_cents` | 3.6 |
| 05 | R-3b indexes and filter fields | accepted | 3.6.1 items 14, 16, 22, 26; 6.1 |
| 05 | R-3c `sla.Recompute` in-tx; comments `source`, `email_message_id`, `customer_seen_at`; `attachments.visibility` | accepted (R6) | 3.15, 3.19, invariant 23 |
| 05 | R-3c ticket merge `issue_merges` and undo window | accepted | 3.26a |
| 05 | R-9 `external_refs` entity types `customer`, `customer_contact`, `customer_request` | accepted (R20) | 3.27 |
| 05 | own `issue_shares` (3.11) | rejected here; 01 owns it (R1) | 3.14 |
| 06 | `issue_events.chain_id`, `chain_depth`, `origin_tag` | accepted (R6) | 3.24 |
| 06 | actor type values `rule, sync, integration, import` on `issue_events` and `comments` | accepted | conventions, 3.15, 3.24 |
| 06 | `external_refs.connector_id`, `sync_origin_tag`, `last_synced_at`, `last_synced_hash bytea` | accepted (R20) | 3.27 |
| 06 | `issues.title_text` and `unique(workspace_id, id)` | accepted (generated column) | 3.6 |
| 06 | "sync id source owned by 02" | rejected: owner is 06 via `workspace_sync` (R7) | 3.24 |
| catalogue events | `issue_events` stores `type`, `payload`, `updated_from`, actor, `origin`, `chain_id`, `sync_id`, `seq` | accepted | 3.24 |
| 96 P02.1 | S1 tables `security_levels`, `security_level_members`, `security_default_rules` owned here with indexes, RLS, events, permissions; `issues.security_level_id` with composite FK and partial index; predicate fragment; sub-issue inheritance; children inherit; merge/duplicate; subscribers removed; `issue.security_level_changed` | accepted; modified: a fourth table `security_level_owners` (level owners, S1 section 2) and the rollup rule S-7 were added | 3.28, 3.6, 3.6.1 item 36, invariants 27-33 |
| 96 P02.2 | delete defaults and undo: depth 5, undo 24 h, trash 30 days; archive vs delete atoms as P01.4 | accepted (values already the schema defaults); default grants in `catalogs/addenda/02-permissions.md` section B | invariant 34, 3.26 |
| 96 P02.3 | `files` importance `normal`/`not_important`/`keep`, `marked_by_id`, `marked_at` | accepted for **files only**; attachments inherit through their file; comments and issues not markable; atom `retention.cleanup` owned by 06 | 3.18, invariant 35 |
| 96 P02.4 | dashboard-safe counting: `security_level_id` on issues so rollups split counts | accepted; plus `ix_issues_security_team` for hidden-count queries | 3.28.6 rule 8, item 36 |
| 96 P01.3 | 01 defines the L1b contract and override logic | accepted: this file states the fragment and parameters, 01 composes it (requests in section 8) | 3.28.6 |
| 96 P03.6 | blueprints may seed levels and default rules via apply | accepted; payload slice `security.v1`, role/dynamic members only | 3.28.8 |
| 96 P04.1/P04.3 | rollup dimension, `{visible, hidden_count}`, saved-view filter `security_level`, shares exclude restricted | accepted; filter field added to 6.1 | 6.1, 3.28.6 |
| 96 P05.6 / P06.6, P06.10 | restricted issues in queues/SLA, webhooks `include_restricted`, `security.override_used` in SIEM | accepted as consumer contracts S-11 | 3.28.7, section 8 |
| D-issues-7 | depth 5, undo 24 h, trash 30 days (98 batch 3) | resolved, no schema change | section 10 |

## 8b. Registry contributions (R18)

| Registry (owner) | Contributions |
|---|---|
| settings keys (03) | read-only here: `security.admins_see_all` (bool, true), `security.show_hidden_counts` (bool, false; not launched, R2-S11); requested new: `security.log_probes` (bool, false), `security.cascade_default` (enum, `children`); `issues.max_sub_issue_depth` (int, 5), `issues.trash_retention_days` (int, 30), `issues.undo_window_hours` (int, 24), `files.max_upload_bytes` (bytes, 10 MB, max 25 MB, instance cap 100 MB), `comments.allow_edit_window_minutes` (int), `comments.allow_reactions` (bool), `comments.allow_inline` (bool), `teams.duplicate_behavior` (`move_and_link`/`link_only`/`off`), `time_tracking.remaining_mode` (`auto`/`manual`), `time_tracking.billable_default` (bool), read-only: `estimates.customer_visible_worklogs` (bool; F05), `customers.hide_label_id`, `service_desk.show_assignee_to_customers` (05/03) |
| job kinds (06) | `issues.apply_security_level` (cascade and bulk level changes, on demand, resumable), `issues.purge_trash`, `issues.expire_undo`, `issues.expire_drafts`, `issues.unsnooze_triage`, `issues.thin_text_versions`, `issues.reconcile_rollups`, `issues.recompute_status_category`, `issues.build_custom_indexes`, `issue_events.manage_partitions`, `files.reap_orphans`, `files.scan`, `files.extract_text`, `issues.delete_cascade`, `issues.rebalance_sort_keys`, `issues.validate_sort_keys`, `issues.reassign_open` |
| retention keys (06) | `issues.trash` (30 d), `issues.undo_entries` (24 h), `issues.drafts` (30 d), `issues.text_versions` (thinning), `issue_events.detach` (off by default), `issues.comment_bodies` (30 d after delete), `files.deleted_objects` (7 d), `files.pending_orphans` (24 h), `external_refs.old_key` (1 y after purge) |
| entitlement keys (06; plan keys used by the atoms) | `security_levels` (proposed min plan Plus, up to 200 levels; D-issues-17), `core`, `time_tracking`, `issue_types_custom`, `versions` (components), `service_desk` (merge, customer visibility toggle), `search_attachments` (file text extraction) |
| notification types (06) | produced from this domain's events: `assignment`, `mention`, `status_change`, `reply`, `customer_reply`, `ticket_reply`, `ticket_status`, `system_notice` (triage unsnooze, batch failure); no new types |
| usage counters (06) | `storage_bytes` (files add/remove), `issues_created` |
| retention keys, security (06) | none: levels, members and rules are configuration kept for the life of the workspace; `audit_log` carries the history under the audit retention of the plan |
| notification types (06), S1 | `system_notice` to level owners on `issue.security_level_changed` (no new type) |

## 8c. User reference columns (R21)

Contract for `issues.reassign_user(workspace_id, from_user_id, to_user_id)`, called by 01's placeholder merge and by GDPR export/erasure tooling. It rewrites every row below inside one transaction in batches of 5000 and returns the counts. Actor-of-record columns follow one scheme since Nov 20 (batch 14, D-DB-3 b): `<verb>_by_id`, polymorphic `<verb>_by_type` + `<verb>_by_id`; the complete list across domains is in `jobs-and-schedulers.md` 11.6 and `db/ACTOR-COLUMN-RENAME.md`.

| Table.column | Notes |
|---|---|
| issues.created_by_id, reporter_id, assignee_id, triaged_by_id, archived_by_id | assignee_id is re-derived from `issue_assignees` after the update |
| issues.deleted_by_id (when `deleted_by_type='user'`) | polymorphic |
| issues.custom | jsonb: values of fields of type `user` and `multiuser` and role fields; rewritten by key list from `custom_field_defs` (03) |
| issue_assignees.user_id, added_by_id (when `added_by_type='user'`) | primary key part: duplicates merged, `is_primary` preserved |
| issue_subscribers.user_id | PK part: duplicates merged (unsubscribed wins) |
| components.lead_id, default_assignee_id | |
| issue_labels.created_by_id, issue_relations.created_by_id, attachments.created_by_id, files.uploaded_by_id | polymorphic with the `*_type` column = `user` |
| comments.author_id (author_type `user`/`customer`), resolved_by_id, deleted_by_id | polymorphic author |
| reactions.user_id | unique `(target, user, emoji)`: duplicates dropped |
| mentions.user_id, actor_id | PK part: duplicates dropped |
| checklist_items.assignee_id, done_by_id | |
| worklogs.user_id | totals unchanged |
| issue_drafts.user_id | unique `(user_id, instance_id)`: collision drops the placeholder's draft |
| issue_templates.owner_id | personal templates move to the target |
| issue_text_versions.editor_id (polymorphic) | |
| issue_undo_entries.actor_id, issue_merges.merged_by_id | |
| external_refs (entity_type `user`, entity_id) | polymorphic |
| security_levels.created_by_id, security_level_members.user_id and added_by_id, security_level_owners.user_id and created_by_id, security_default_rules.created_by_id | composite FKs to `workspace_members`; `user_id` is part of a partial unique: duplicates after the merge are dropped (keep the target's row) |
| issue_events.actor_id, on_behalf_of_user_id, payload keys `user_id`, `from_user_id`, `to_user_id`, `added_mention_user_ids[]`, `ctx.assignee_id` | **not rewritten**: the table is immutable; history keeps the placeholder id and readers resolve `users.merged_into_user_id` (D-issues-9) |
| rich-text JSON (`*_json`, comments, templates, drafts) mention nodes `attrs.user_id` | not rewritten; resolved through `merged_into_user_id` at render; `mentions` rows are rewritten |

## F-doc requests resolved

Source: every `features/F00..F28` and `S1` request addressed to domain 02, checked against `99-reconciliation.md` (R1..R24, S1..S16, T1..T5) and `98-decisions-register.md`. Decisions: accepted (A), modified (M), rejected (R). "Service" rows have no DDL and are specified in 3.29.

| F-id | Request | Decision | Where implemented | Reason if rejected or modified |
|---|---|---|---|---|
| F02 | `issues.GetHeader`, `CountOpenAssignedTo`, `ReassignOpen`; `files.Put` for CSV exports | A | 3.29, job `issues.reassign_open`, section 8c | offboarding reassigns through normal events; `reassign_user` (R21) is for placeholder merge only |
| F03 | `CountByTeam`, `MoveAllToTeam` | M | 3.29 (`MoveBatch`), 03 job `config.team_archive_move` | F03 owns the job; 02 supplies the batch primitive instead of a second job |
| F03 | `SetTeamReadonly` | M | invariant 36a | read-only state lives in 01 `teams` (`archived_at` + `issue_handling=readonly`); no issues column or method |
| F03 | `SecurityLevels.ApplyBlueprint`, `issue_types` and `issue_templates` appliers | A | 3.28.8 `issues.seed_security`, 3.2, 3.23 | already specified |
| F03 | logo/favicon as `files` (`purpose='branding'`) | A | 3.18 | purpose exists |
| F04 | `issue_drafts (workspace_id, user_id, updated_at DESC)` | M | 3.22 | existing `(user_id, updated_at DESC)` kept; `user_id` is globally unique, a workspace lead adds nothing |
| F04 | job `issues.delete_cascade` | A | section 9, 8b | |
| F05 | table `rich_text_file_refs` | A | 3.18a, migration `005a` | |
| F05 | per-field etags | M | invariant 36d | computed by the service from the stored JSON; a column would duplicate and drift |
| F05 | index `ix_comments_roots` | A | 3.15 indexes | |
| F05 | `worklogs.is_customer_visible` only if `estimates.customer_visible_worklogs` | A | 3.21, 8b | service-enforced; key requested from 03 by F05 |
| F06 | `SystemMoveStatus`, `SystemPatchCustom`, `PATCH` with `gate_override` + `comment` | A | 3.29 | |
| F06 | index `(workspace_id, status_id) INCLUDE (issue_type_id)` | A | 3.6.1 item 28 | replaces `(status_id)` |
| F06 | `409 field_locked` during field change jobs | A | invariant 36b | |
| F07 | Q5 `ix_issues_ws_created`, Q6 `ix_issues_ws_completed` | A | 3.6.1 item 37 | |
| F07 | Q7 comments search GIN confirm + covering `(workspace_id, issue_id) INCLUDE (visibility)` | A | 3.15 indexes (`ix_comments_search` already `WHERE deleted_at IS NULL`; `ix_comments_issue_vis` added) | |
| F08 | R-F08-3a `sort_key` excluded from version/`updated_at` bump | A | 3.6.4 `issues_touch` | |
| F08 | R-F08-3b `SetSortKeys` (change_log + `issue.reordered`) | A | 3.29 | `issue.reordered` already in the catalogue (outbox only) |
| F08 | R-F08-3c `include=detail_min`; R-F08-3d new issue on top of manual order | A | 3.29 | API behaviour only |
| F08 | R-F08-5 job `issues.rebalance_sort_keys`; `issues.validate_sort_keys` | A | section 9, 8b | |
| F09 | `Repo.SetTriage`, `triage.Hook.Entered`, `Update/MoveTeam/MarkDuplicate` opts | A | 3.29 | |
| F09 | indexes `ix_issues_team_triage_snoozed`, `ix_issues_team_triaged` | A | 3.6.1 item 38 | index 13 stays for the global job |
| F09 | index `ix_issue_events_actor_issue (workspace_id, actor_id, created_at DESC) WHERE actor_type='user'` | A | 3.24 indexes | replaces `(actor_id, created_at DESC)` |
| F10 | `issues.CreateInternal` | A | 3.29 (same path as `Service.Create`, no HTTP) | |
| F10 | R-F10-6 `status_category` includes `review` | R | none | the six categories are fixed by 03 and the CHECK (R-set in 3.6); a review-type status maps to `started`, so `started_count` already includes it |
| F10 | `files.Attach(purpose='project_resource')` | A | 3.18 | purpose exists (R20) |
| F11 | R-F11-1 `BatchSetCycle` with tx and `rollover` reason | A | 3.29 | enum already in catalogue |
| F11 | `SetVersions` emits `issue.field_changed` | A | 3.29 | |
| F11 | R-F11-8 `ix_issues_team_backlog`, `ix_issues_cycle_sort` | A | 3.6.1 items 39, 25 | |
| F12 | `mentions.Replace` for `document`, `document_comment` | A | 3.17 | R20 |
| F12 | `files.Resolve`, presign purpose `doc_image` | M | 3.18 | purpose is `editor_image` (exists); no new purpose |
| F12 | `issues.Lookup` chips | A | 3.29 | |
| F12 | R-F12-9 editor node allow-list (`mention`, `issueRef`; docs-only `docLink`, `embed`, `callout`) | A | no DDL | the issue editor profile of ADR-007 rejects the docs-only nodes server-side; JSON stored as is |
| F13 | `files.CopyToPublic`, purpose `kb`, `comments.Create` returns id | A | 3.29, 3.18 | |
| F14 | `PublishDenormalised`, `RepointCustomer`, `SetCustomerForIDs`, `issues.Query` | A | 3.29 | |
| F14 | R-F14-8 `ix_issues_cust_cat` | A | 3.6.1 item 40 | |
| F15 | Q-F15-6 `sla_state`/`has_sla`/`sla_due` filters and sort | A | 6.1 (present), 3.6.1 items 14, 20, 41 | |
| F15 | Q-F15-6 index `(workspace_id, team_id, sla_next_due_at, id) WHERE sla_state IN ('ok','at_risk','breached')` | R | none | index 14 (team) and index 20 (workspace) already serve every `sla_due` order; a third copy only adds write cost; `(workspace_id, sla_state)` accepted as item 41 |
| F16 | F16-R2 `comments.original_body_json`, `original_lang` | M | 3.15 `sent_translation_*` (F24 R3) | F16 and F24 asked for the same thing with opposite semantics; one model kept: `body_json` is always what the agent wrote, the translation sent is `sent_translation_json`; `source_lang` already holds the language |
| F16 | F16-R3 `(workspace_id, email_message_id)` comment index | M | 3.15 `ix_comments_email` | existing index on the globally unique id kept |
| F16 | `CommentInput.Source in (ui, api, email, macro, canned)` | M | 3.15 CHECK | `ui` maps to `web`; `canned` added to the CHECK |
| F16 | `issues.Merge` / `UndoMerge` with `desk.MergeHook` | A | 3.26a | already specified |
| F17 | `issues.Unsubscribe` emits `subscriber.removed` | A | 3.29 | |
| F18 | `chain_id`/`chain_depth`/`chain_rules` copied from `WriteOpts` | A | 3.24, 3.29 | columns exist (R6) |
| F20 | `ResolveKey`, `AddComment` with `OriginTag` | A | 3.27, 3.24 `origin_tag`, 3.29 | |
| F21 | R-F21-1 `BulkWriter` | M | 3.29 | `SetParents` depth limited by the column cap 9, setting `max_sub_issue_depth` skipped only under `app.bulk_import='on'`; rollback path `PurgeForRollback` emits no issue events |
| F21 | R-F21-2 `files.PutStream` | A | 3.29 | |
| F21 | R-F21-8 `external_refs` incremental scan index | A | 3.27 | |
| F21 | R-F21-11 `external_refs.field_hashes jsonb` | A | 3.27 | |
| F21 | R-F21-12 header `Draqen-Import-Job` | A | 3.29 | |
| F21 | `labels.EnsureSystem('migrated')`, `ResolveKey` with `old_key` | A | 3.8 seeds, 3.27 | |
| F22 | R-5 `security.viewer_scope(ws, uid)` | A | 3.28.6 function surface, migration `013` | |
| F22 | R-6 `member_count_cache` | R | none | not needed: preview counts on demand (F22 itself marks it unnecessary) |
| F22 | R-7 `sync_tombstones` table | R | none | tombstones are produced from `change_log` with action `revoke` by F17 (F17 R4); on a level change 02 writes `prev_security_level_id` into the `change_log` scope instead of a second table |
| F22 | `files.importance`, `marked_by_id`, `marked_at` | A | 3.18 | already present (P02.3) |
| F23 | R-F23-5 `ix_issues_started_age` | A | 3.6.1 item 42 | |
| F24 | R3 `comments.sent_translation_*` + API field + atom `translation.reply_preview` | A | 3.15 | atom exists in the catalogue |
| F25 | `issues.CountActive` and lifecycle events for the `issues.max` gauge | A | 3.29 | |
| F25 | events file creation (F25 draft name) and `file.deleted` | M | addendum `02-events.md` section I | catalogue has `file.upload_completed` (carries `size_bytes`) and `file.deleted`; `size_bytes` added to `file.deleted`; the F25 draft name (file creation event) is not introduced |
| F26 | R-F26-2 client-supplied UUIDv7 `id`, `expected_version`, `last_sync_id` in responses; `X-Draqen-Origin: undo` | A | invariant 36c, 3.24 `origin_tag` | |
| F28 | moved-key reply `{moved_to}` | A | 3.27 | |
| F00, F01, F19, F27 | only read existing 02 indexes/functions, or address other domains | none | | nothing addressed to 02 |

Count: 62 rows: 47 accepted, 10 modified, 4 rejected, 1 informational (no request to 02).

## 9. Background jobs owned here
`issues.purge_trash` (daily), `issues.expire_undo` (hourly; also closes expired `issue_merges` windows), `issues.expire_drafts` (daily), `issues.unsnooze_triage` (every minute, uses index 13), `issues.thin_text_versions` (weekly), `issues.reconcile_rollups` (nightly; time, points, child counts), `issues.reconcile_team_counts` (nightly; `team_issue_counts`, 3.1b; Spike patch (Nov 19), S8; registration requested from 06), `issues.recompute_status_category` (on demand), `files.reap_orphans` (hourly), `files.scan` (queue), `files.extract_text` (Phase 2), `issues.build_custom_indexes` (on demand, CONCURRENTLY), `issue_events.manage_partitions` (daily, creates 3 months ahead), `issues.apply_security_level` (on demand: cascade of a level change to descendants, bulk set, subscriber cleanup; sets `app.security_assign='on'`; resumable by keyset on `id`; progress in the job record; emits one `issue.security_level_changed` per issue). `issues.delete_cascade` (on demand: delete or archive of a subtree above 500 rows, resumable by keyset; F04), `issues.rebalance_sort_keys` (on demand, queue `dq-jobs-bulk`: rewrites `sort_key` of a team scope when a gap runs out; F08 R-F08-5), `issues.validate_sort_keys` (read-only check before manual order is enabled; reports rows violating the alphabet/no-trailing-zero rule; F08), `issues.reassign_open` (on demand: bulk reassign of open assigned issues for member offboarding, 500 per batch, normal events with `via='offboard'`; F02). Demand rollup reconcile (`customer.demand_reconcile`) and SLA jobs belong to 05. Team archive with move uses 03's job `config.team_archive_move`, which calls this domain's `MoveBatch` (3.29); no 02 job duplicates it.

## 10. DECISIONS-NEEDED

- **D-issues-1: manual order scope** | Options: (a) one team-wide `sort_key` on `issues` (Linear-like); (b) per-view `view_sort_keys(view_id, issue_id, sort_key)` table | Recommended: (a); schema uses it; manual drag is only offered in views with no conflicting grouping | Impact if wrong: per-view manual orders need a new table plus migration and lose the single index set.
- **D-issues-2: full-text config** | Options: (a) `simple` (no stemming, language neutral); (b) per-workspace regconfig (`english`, ...) in a generated column; (c) store per-issue `source_lang` and index with matching config | Recommended: (a) because workspaces are multi-language (ADR-009) and generated columns need an immutable config | Impact: poorer recall for stemming ("fixing" vs "fix"); changing later means rewriting the generated column (table rewrite on 1M rows).
- **D-issues-3: restrictive RLS member-type guards** | Options: (a) tenant RLS only (ADR-008 as written); (b) plus restrictive guards on `comments`, `attachments`, `worklogs`, `issue_events` using `app.member_type` | Recommended: (b) as defence in depth for internal data leaks; fail-closed when the GUC is missing | Impact: every connection path (workers, importer) must set `app.member_type`, otherwise rows vanish.
- **D-issues-5: event granularity and customer history** | Options: (a) one row per logical change sharing `change_group_id`, customer-visible subset flagged at write; (b) one `issue.updated` row per request with `changes[]` | Recommended: (a) (cheaper filters, per-type webhooks/notifications, exact visibility) | Impact: roughly 1.5x more event rows (about 10M per workspace, within sizing); (b) would force payload parsing for every consumer and make customer-visible filtering per field impossible.
- **D-issues-6: history retention defaults** | Options: keep all text versions forever vs thin (1/day after 180 days, 1/month after 2 years) vs cap count; events kept forever vs detach after N months | Recommended: thin versions as stated; events kept indefinitely, detach only by an explicit `retention_policies` row | Impact: storage growth if wrong (versions are the biggest table after events and comments).
- **D-issues-7: max sub-issue depth and undo window** | **RESOLVED (98 batch 3, Nov 16): depth 5, undo 24 h, trash 30 days.** No schema change; values stay workspace settings.
- **D-issues-8: denormalised `status_category` and workflow guard cost** | Options: (a) denormalise with trigger + recompute job; (b) join `statuses` in every list query | Recommended: (a) because tab indexes (Active, Backlog) need it as a partial-index predicate | Impact: category edits in admin trigger a batch update of affected issues (could be 100k rows); throttled job, admin sees progress.
- **D-issues-4: ownership of extra tables** | Resolved by reconciliation: `team_issue_types` is 03's, `issue_shares` is 01's; this file keeps `resolutions`, `issue_text_versions`, `issue_undo_entries`, `issue_merges` | no open choice | none.
- **D-issues-9: placeholder merge vs immutable history** | Options: (a) leave `issue_events` untouched and resolve `users.merged_into_user_id` at read time; (b) grant the merge job UPDATE on partitions and rewrite actor ids | Recommended: (a) | Impact if wrong: with (a) exports show the old user id until resolved; (b) breaks the "immutable, no UPDATE grant" guarantee and is slow on 10M rows.
- **D-issues-10: index budget on `issues`** | Options: (a) keep about 45 partial indexes listed in 3.6.1; (b) drop sorts that nobody uses (candidates: 5 due-date team sort, 9/11 manual active/backlog, 16 demand per team) after measuring | Recommended: (a) at launch, review with `pg_stat_user_indexes` after 30 days | Impact: write amplification on every non-HOT update; no schema change to drop.
- **D-issues-11: worklog day column** | Options: (a) keep `started_at timestamptz` and add `started_on date` (user-timezone day); (b) store only `started_at date` as R19 literally says | Recommended: (a) | Impact: (b) loses time of day, which Jira-style imports and the worklog tab show; 04 reads `started_on`.
- **D-issues-12: sharing beats `visibility='internal'`** (decided, S7) | Options: (a) explicit share grants access even when `visibility='internal'` (05 D-sd-4, guests need it); (b) share only works on `customer_shared` issues | Recommended: (a); hide label still wins | Impact: a share on an internal issue exposes it to the grantee (audited by `issue_share.created`; requires `issue.share.guest` or `issue.share.customer`); one predicate line changes.
- **D-issues-14: defence in depth for security levels** | Options: (a) predicate in every compiled query only; (b) plus restrictive RLS `security_level_guard` on `issues` using GUCs `app.security_levels` and `app.security_override` | Recommended: (b), same philosophy as D-issues-3; workers acting for the system must set `app.security_override='on'` explicitly | Impact: with (a) one missed code path leaks restricted issues; (b) makes a forgotten fragment return fewer rows, at the cost of an extra GUC load (a long level list) per request.
- **D-issues-15: restricted child under an unrestricted parent** | Options: (a) allowed, the ancestor rollups exclude it (S-7); (b) forbid (child level must equal parent level); (c) include in rollups (leaks) | Recommended: (a) | Impact: (b) blocks legitimate HR sub-tasks under an ordinary epic; (c) is a leak; with (a) parent progress shows 3/5 while the admin sees 6 sub-issues.
- **D-issues-16: precedence of default rules and skipped defaults** | Options: project > issue type > team vs team > project > type; when the creator cannot see the level: skip with warning (S1 "only when creator may use it") vs create anyway (creator loses access) | Recommended: most specific wins (project, then type, then team); skip with warning | Impact: skipped defaults can create unprotected issues; mitigated by the `security_level:none` filter and the warning; "create anyway" would make the creator lose their own ticket.
- **D-issues-17: plan placement of security levels** | Options: Pro vs Plus vs Enterprise | Recommended: Plus (Jira has it from Standard/Premium; compliance buyers sit there) | Impact: wrong tier moves a feature across the paywall; entitlement key `security_levels` is config in 06, no schema change. Needs 16-editions-and-plans alignment (not edited here).
- **D-issues-18: dynamic-only members in rollups and dashboards** | Options: (a) rollups count dynamic-only viewers as "hidden" (cannot be pre-aggregated per viewer); (b) per-viewer live count queries for dashboards with restricted issues | Recommended: (a) with live count only for the issue list totals | Impact: a reporter who sees their own restricted ticket in lists sees it counted as hidden on dashboards; accepted and documented in the widget footnote.
- **D-issues-13: single customer-org link** | Options: (a) `customer_id` is the only org link on `issues` (S6; staff creating on behalf of a customer sets it; `reporter_customer_id` is dropped); (b) keep a second column for "affected customer" | Recommended: (a); extra affected customers are `customer_request_issues` in 05 | Impact: (b) doubles the predicate and indexes.

## 11. Migration plan (module `issues`, folder `db/migrations/issues/`)
1. `001_issue_types`: `issue_types`, `issue_type_rules`, `resolutions` (needs 01 teams). `team_issue_types` is created by 03 after this migration.
2. `002_team_counters_labels_components`: `team_counters`, `team_issue_counts` (3.1b; trigger `issues_counts_ins`, `issues_counts_upd` and `issues_counts_del` are created with `003`), `labels`, `components`.
   `002a_security_levels` (S1): `security_levels`, `security_level_owners`, `security_level_members` (needs 01 `roles`, `groups`, `workspace_members`); `security_default_rules` is created here without the `projects` FK (added in `009`). Must precede `003`.
3. `003_issues`: `issues` (columns incl. `security_level_id` and its FK, checks, generated columns, `unique(workspace_id, id)`, tenant FKs to 01/02 tables; FKs to 03/04/05/06 are deferred), triggers `issues_touch`, `issues_status_guard`, `issues_counts_maintain` (3.1b, Spike patch (Nov 19), S8) (reads 03's `team_issue_types`; created with a stub until 03 `0004` runs), `issues_parent_guard`, `issues_counters`.
4. `004_issue_children`: `issue_assignees` (+ sync trigger), `issue_labels`, `issue_components`, `issue_relations`, `issue_subscribers`, `checklist_items`.
5. `005_files_comments`: `files`, `comments`, `attachments`, `reactions`, `mentions`, `worklogs` (+ rollup triggers, restrictive RLS guards).
6. `006_issue_events`: `issue_events` partitioned parent, first 3 monthly partitions, local indexes, revoke UPDATE/DELETE. No sequence: `sync_id` comes from 06's `workspace_sync` (migration `0003`-era in `platform`).
7. `007_text_versions_undo_drafts_templates`: `issue_text_versions`, `issue_undo_entries`, `issue_drafts`, `issue_templates`, `issue_merges`, `external_refs`.
8. `008_issue_indexes_concurrently`: all `issues` indexes of 3.6.1 (including `ix_issues_security`, `ix_issues_security_team` and, Spike patch (Nov 19), S8, `ix_issues_team_status_updated`, `ix_issues_team_assignee_updated`, `ix_issues_ws_sync`) created `CONCURRENTLY` (the table is empty at first install; ordering matters only for upgrades).
9. `009_cross_domain_fks`: add FKs to `statuses` (03), `projects`, `milestones`, `cycles` (04), `customers`, `customer_contacts`, `intake_sources`, `email_messages` (05), `import_jobs`, `sync_connectors` (06) once those migrations exist (expand step; `NOT VALID` then `VALIDATE`). 01's `0014` adds `issue_shares` and `workspace_members.customer_id` FKs; 03 adds `team_issue_types` FKs to `issue_types`/`issue_templates`.
10. `010_rls_policies`: enable/force RLS and policies for all tables above; policy tests (cross-tenant read/write, customer guard, missing GUC fails closed) in the migration test suite.
11. `011_seed_system_rows`: blueprint seed functions for types, rules, resolutions, system labels, templates (called by 03 blueprint application, not run at migration time).
12. `012_reassign_user`: `issues.reassign_user(...)` function from section 8c.
13. `013_security_predicate` (S1): schema `security` functions `actor_context`, `row_visible`, `level_member_users`, `viewer_scope`; trigger `issues_security_guard`; the `issues_counters` change of S-7; restrictive RLS `security_level_guard` on `issues` (D-issues-14); permission and event seeds from the addenda; tests: fuzz that every route compiled by `authz.SQL` contains L1b, cross-level leak tests (search ranking, counts, 404 timing), 20 % restricted at 1M issues.
14. `014_files_importance`: `files.importance`, `marked_by_id`, `marked_at` and the partial index (expand only; default `normal`).
15. `015_f_doc_requests`: `005a_rich_text_file_refs` (table 3.18a, composite FKs to `files` and `issues`, RLS; runs right after `005`), `comments.sent_translation_*` and the `source` CHECK with `canned`, `external_refs.field_hashes`, `issues_touch` redefinition excluding `sort_key`, `issues_parent_guard` bulk-import flag, `security.viewer_scope`, and the indexes of 3.6.1 items 28 (replacement), 37 to 42, `ix_comments_roots`, `ix_comments_issue_vis`, `ix_issue_events_actor_issue` and the `external_refs` scan index, all `CONCURRENTLY` (expand only; no backfill; `ix_issues_status` is dropped after its replacement is valid).

## Owner-answer patches (Nov 17)
Source: `features/DECISIONS-ANSWERED.md` batches 6, 7, 8.

| ID | Change |
|---|---|
| D-F24-5 | `security_levels` (3.28.1) gains `no_external_translation boolean not null default false`. When true, no text of an issue carrying this level (title, description, comments, attachments' extracted text) may be sent to an external translation provider (`translation.default_provider` non-local); the translation service answers `409 translation_blocked` (`reason='security_level'`) and logs `translation.failed` with `error_code='blocked_security_level'`. Effective rule: translate only if workspace switch on AND customer flag false AND level flag false. Editing the flag needs `security.level.manage`; it emits `security_level.updated` with change key `no_external_translation` (enum widened in addendum `02-events.md` section J) and audit level `security`. Index: none (read with the level row, cached in the security snapshot). Default seeds stay false. |
| D-F25-9 | Count basis of `issues.max`: `issues.CountActive` counts `deleted_at IS NULL` issues **including archived** (`archived_at` ignored); archive and unarchive do not change `issues_active`; trash and purge do. |
| D-F03-5 / D-F06-6 | Free upload limit is Linear's 10 MB (`files.size_bytes` check against setting `files.max_upload_bytes`, default 10485760); no further Free-only file limits. |
| F25 draft event name for file creation | The name is deliberately **not** an event (section 11 row F25 now spells it without an event literal). `file.upload_completed` is the creation event; registered since the Nov 16 pass (`02-events.md` section I). |
| Registry contributions | none new (settings, entitlements, job kinds, retention keys unchanged). User reference columns: none. |

Migration 16: `security_levels.no_external_translation` (ADD COLUMN default false, metadata-only).

## DB fix pass (Nov 20)

Generated from the findings of `db/EXTRACT-REPORT.md` and verified in `db/DATA-MODEL-FIX-LIST.md`. Everything below is additive and uses the existing table and column names; the statements are one per line so `db/extract.py` merges them into the tables above (they appear in `schema.json` and the explorer). Nothing here changes an event name, a permission atom or a column meaning.

Summary for this file: 1 unique constraints, 23 foreign keys (composite tenant FKs unless noted), 16 FK-support indexes, 13 `created_at`/`updated_at` columns, 71 reference decisions.

### What else changed in this file

- **Prose-only definitions converted to `Columns` tables** (1): `issue_components`. Each got a `**Columns of ...**` block next to its prose with name, type, null, default and notes, plus PK / unique / FK / check / index lines. Types, nullability or defaults the prose did not state use the convention default and are marked `(assumed)` in the notes; no semantics were added.
- `issue_events.id` now carries the `PK (part 2)` note so the documented PK `(created_at, id)` is complete.
- Composite-FK convention reminder (00-conventions section 2): every `x_id` pointing at a tenant table is `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; user references in tenant tables point at `workspace_members(workspace_id, user_id)` in 04 and at `users(id)` elsewhere (decision D-DB-1 in `db/DATA-MODEL-FIX-LIST.md`).

### DDL additions (this file's tables)

*The generated statements live in `docs/db/ddl/02-issues-core.sql` (one per line; `db/extract.py` reads them and `db/ddl-check/check.py` applies them to an empty PostgreSQL 16).*

ON DELETE actions: promoted FKs keep the action stated in the owning table text (default `NO ACTION`); user references never need one (users are not deleted). `DEFERRABLE INITIALLY DEFERRED` is used where two tables point at each other.

### Reference decisions (polymorphic, inferred, intentionally unconstrained)

| Table | Column(s) | Kind | Decision | Reason |
|---|---|---|---|---|
| attachments | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| attachments | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| attachments | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| attachments | retention | retention | default | no retention of its own: rows live and die with the parent row (comments, files, import_jobs); removed by cascade or by the parent purge job |
| checklist_items | done_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| checklist_items | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| checklist_items | retention | retention | default | no retention of its own: rows live and die with the parent row (issues, workspace_members); removed by cascade or by the parent purge job |
| comments | author_id | naming | keep | domain role on content-bearing rows (attribution shown in the UI/API as `author`), not a record actor; documented exception in ACTOR-COLUMN-RENAME.md (D-DB-3 b) |
| comments | author_type, author_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| comments | deleted_by_type, deleted_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| comments | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| comments | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| comments | parent_comment_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| comments | resolved_by_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| components | retention | retention | default | no retention of its own: rows live and die with the parent row (teams, workspace_members); removed by cascade or by the parent purge job |
| components | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| external_refs | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| files | retention | retention | default | no retention of its own: rows live and die with the parent row (workspace_members); removed by cascade or by the parent purge job |
| files | uploaded_by_type, uploaded_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| issue_assignees | added_by_id | naming | keep | already on the scheme (`<verb>_by_id`); no rename needed (D-DB-3 b) |
| issue_assignees | added_by_type, added_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| issue_assignees | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| issue_components | retention | retention | default | no retention of its own: rows live and die with the parent row (components, issues); removed by cascade or by the parent purge job |
| issue_drafts | retention | retention | default | no retention of its own: rows live and die with the parent row (teams, workspace_members); removed by cascade or by the parent purge job |
| issue_drafts | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_events | actor_type, actor_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| issue_events | on_behalf_of_user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| issue_events | subject_type, subject_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| issue_labels | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| issue_labels | retention | retention | default | no retention of its own: rows live and die with the parent row (issues, labels); removed by cascade or by the parent purge job |
| issue_relations | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| issue_relations | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_relations | related_issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_relations | retention | retention | default | no retention of its own: rows live and die with the parent row (issues); removed by cascade or by the parent purge job |
| issue_subscribers | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_subscribers | retention | retention | default | no retention of its own: rows live and die with the parent row (issues, workspace_members); removed by cascade or by the parent purge job |
| issue_templates | issue_type_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_templates | retention | retention | default | no retention of its own: rows live and die with the parent row (issue_types, teams); removed by cascade or by the parent purge job |
| issue_templates | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_text_versions | editor_type, editor_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| issue_text_versions | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| issue_text_versions | retention | retention | default | no retention of its own: rows live and die with the parent row (issues); removed by cascade or by the parent purge job |
| issue_type_rules | retention | retention | default | no retention of its own: rows live and die with the parent row (issue_types); removed by cascade or by the parent purge job |
| issue_undo_entries | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| issue_undo_entries | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| issues | created_by_id | naming | keep | renamed from `creator_id` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| issues | deleted_by_type, deleted_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| issues | retention | retention | default | no retention of its own: rows live and die with the parent row (customer_contacts, customers, cycles); removed by cascade or by the parent purge job |
| labels | parent_label_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| labels | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| mentions | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| mentions | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| mentions | retention | retention | default | no retention of its own: rows live and die with the parent row (issues, workspace_members); removed by cascade or by the parent purge job |
| reactions | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| reactions | retention | retention | default | no retention of its own: rows live and die with the parent row (issues, workspace_members); removed by cascade or by the parent purge job |
| reactions | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| resolutions | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| rich_text_file_refs | entity_type, entity_id | polymorphic | unconstrained | polymorphic target (`entity_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| rich_text_file_refs | retention | retention | default | no retention of its own: rows live and die with the parent row (files, issues); removed by cascade or by the parent purge job |
| security_default_rules | retention | retention | default | no retention of its own: rows live and die with the parent row (issue_types, projects, security_levels); removed by cascade or by the parent purge job |
| security_level_members | added_by_id | naming | keep | already on the scheme (`<verb>_by_id`); no rename needed (D-DB-3 b) |
| security_level_members | group_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| security_level_members | retention | retention | default | no retention of its own: rows live and die with the parent row (groups, roles, security_levels); removed by cascade or by the parent purge job |
| security_level_members | user_id | inferred | fk | user reference column; promoted to FK `users(id)` |
| security_level_owners | retention | retention | default | no retention of its own: rows live and die with the parent row (groups, security_levels, workspace_members); removed by cascade or by the parent purge job |
| security_levels | retention | retention | default | no retention of its own: rows live and die with the parent row (workspace_members); removed by cascade or by the parent purge job |
| team_counters | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| team_issue_counts | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| worklogs | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| worklogs | issue_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| worklogs | retention | retention | default | no retention of its own: rows live and die with the parent row (import_jobs, issues, workspace_members); removed by cascade or by the parent purge job |

