# Issues core: table reference (34 tables)

Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.

## Contents

[`team_counters`](#team_counters), [`team_issue_counts`](#team_issue_counts), [`issue_types`](#issue_types), [`issue_type_rules`](#issue_type_rules), [`resolutions`](#resolutions), [`issues`](#issues), [`issue_support`](#issue_support), [`issue_stats`](#issue_stats), [`issue_assignees`](#issue_assignees), [`labels`](#labels), [`issue_labels`](#issue_labels), [`components`](#components), [`issue_components`](#issue_components), [`issue_relations`](#issue_relations), [`issue_subscribers`](#issue_subscribers), [`comments`](#comments), [`reactions`](#reactions), [`mentions`](#mentions), [`files`](#files), [`rich_text_file_refs`](#rich_text_file_refs), [`attachments`](#attachments), [`checklist_items`](#checklist_items), [`worklogs`](#worklogs), [`issue_drafts`](#issue_drafts), [`issue_templates`](#issue_templates), [`issue_events`](#issue_events), [`issue_text_versions`](#issue_text_versions), [`issue_undo_entries`](#issue_undo_entries), [`issue_merges`](#issue_merges), [`external_refs`](#external_refs), [`security_levels`](#security_levels), [`security_level_owners`](#security_level_owners), [`security_level_members`](#security_level_members), [`security_default_rules`](#security_default_rules)

### `team_counters`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#31-team_counters) (line 117, section 3.1)

**Purpose.** per-team issue number allocator (numbers are unique and increasing; gaps are allowed, R2-O2).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | PK |
| `next_number` | bigint | no | 1 |  | `CHECK (next_number &gt;= 1)` |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `team_id`
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

- RLS: **tenant-custom** - RLS: standard
- Retention: lives as long as the team
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `team_issue_counts`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#31b-team_issue_counts-exact-counters-for-sidebar-and-team-counts) (line 146, section 3.1b)

**Purpose.** number of LIVE issues (not deleted, not archived) per team and status category **with `security_level_id IS NULL` only**. Rows with a level are never counted here, so the counters leak nothing; the restricted part is counted live per request through `ix_issues_security_team` and L1b (3.28.6).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant FK `(workspace_id, team_id) -&gt; teams` |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | PK part |
| `status_category` | text | no |  | PK | PK part; `CHECK (status_category IN ('triage','backlog','unstarted','started','completed','canceled'))` |
| `n` | bigint | no | 0 |  | `CHECK (n &gt;= 0)` |

- **PK** (documented): `team_id`, `status_category`
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

- RLS: **tenant-custom** - RLS: standard
- Retention: dropped with the team (purge).
- Events: `issues.reassign_open`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_types`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#32-issue_types) (line 180, section 3.2)

**Purpose.** workspace-level configurable types; names are data (per language).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `key` | text | no |  |  | slug `^[a-z][a-z0-9_]{1,31}$`, immutable; unique per workspace |
| `name` | jsonb | no |  |  | `{"en":"Bug","es":"Error"}`; must contain the workspace default language; `jsonb_typeof='object'` |
| `plural_name` | jsonb | no |  |  | same shape |
| `description` | text | yes |  |  |  |
| `icon` | text | no | 'circle' |  | icon key from the icon set |
| `color` | text | no | '#6b7280' |  | `CHECK (color ~ '^#[0-9a-fA-F]{6}$')` |
| `level` | smallint | no | 1 |  | hierarchy: higher = bigger (2 epic, 1 issue, 0 sub-issue); `CHECK (level BETWEEN 0 AND 9)` |
| `allow_top_level` | boolean | no | true |  | false for sub-issue-only types |
| `default_customer_visible` | boolean | no | false |  | initial `issues.visibility` for this type ("visible to customer default per type") |
| `is_system` | boolean | no | false |  | seeded by blueprint, not deletable |
| `position` | int | no | 0 |  |  |
| `archived_at` | timestamptz | yes |  |  | archived types cannot be chosen; existing issues keep them |
| `version` | int | no | 1 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, key)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, position | archived_at IS NULL |  | (type picker) |

- RLS: **tenant-custom** - RLS: standard
- Retention: never hard-deleted when issues reference it (archive)
- Events: `issue_type.created`, `issue_type.updated`, `issue_type.archived`
- Permission atoms: `issue_type.manage`, `issue_type.read`
- JSONB columns: `name`, `plural_name`
- Referenced by (10): `effective_field_configs`, `field_configs`, `intake_sources`, `issue_templates`, `issue_type_rules`, `issues`, `security_default_rules`, `sla_targets`, `team_issue_types`, `team_role_defaults`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_type_rules`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#33-issue_type_rules) (line 206, section 3.3)

**Purpose.** which type may be a child of which.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `parent_type_id` | uuid | no |  | PK, FK -&gt; `issue_types`.id | tenant FK `issue_types` |
| `child_type_id` | uuid | no |  | PK, FK -&gt; `issue_types`.id | tenant FK `issue_types` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `parent_type_id`, `child_type_id`
- **tenant composite FK**: (workspace_id, parent_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, child_type_id) -> `issue_types`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | child_type_id |  |  | (reverse lookup: "which parents allowed for this type"). Check in service: `child.level &lt;= parent.level`; sam… |

- RLS: **tenant** - RLS standard
- Permission atoms: `issue_type.updated`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `resolutions`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#35-resolutions) (line 228, section 3.5)

**Purpose.** configurable resolution values (Fixed, Won't fix, Duplicate ...) and triage decline reasons.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `kind` | text | no | 'resolution' |  | `CHECK in ('resolution','decline_reason')` |
| `key` | text | no |  |  | slug, unique per `(workspace_id, kind)` |
| `name` | jsonb | no |  |  | per language |
| `system_key` | text | yes |  |  | `duplicate` (used by duplicate behaviour), `done`, `declined` |
| `position` | int | no | 0 |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, kind, key)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, kind, position | archived_at IS NULL |  |  |

- RLS: **tenant**
- Events: `resolution.created`, `resolution.updated`, `resolution.archived`
- Permission atoms: `resolution.manage`, `issue.read`
- JSONB columns: `name`
- Referenced by (1): `issues`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issues`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#36-issues) (line 246, section 3.6)

**Purpose.** the core table. ~1M rows per workspace. **DEC-4:** the SLA, demand and reply-timestamp columns (`sla_next_due_at`, `sla_state`, `has_sla`, `demand_*`, `last_customer_reply_at`, `last_agent_reply_at`) moved to `issue_support` (3.6a) and the counters and rollups (`child_count`, `child_done_count`, `comment_count`, `external_comment_count`, `attachment_count`, `customer_attachment_count`, `time_spent_s`, `rollup_*`) mov

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app UUIDv7 | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | tenant FK `teams` |
| `number` | bigint | no |  |  | from `team_counters`; `CHECK (number &gt; 0)`; key = `teams.key \|\| '-' \|\| number` |
| `client_id` | uuid | yes |  |  | **D-07 (batch 15):** client token for idempotent create and offline replay, **not** the PK (the server generates `id`). Unique per workspace and creator (see Constraints); a collision with a row the … |
| `issue_type_id` | uuid | no |  | FK -&gt; `issue_types`.id | tenant FK |
| `title` | text | no |  |  | plain text as typed; `CHECK (char_length(title) BETWEEN 1 AND 500)` after trim |
| `title_text` | text | no | generated stored |  | `lower(btrim(regexp_replace(title, '\s+', ' ', 'g')))`; case-folded, whitespace-normalised copy used by the rule engine (`title contains`), duplicate hints and the trigram index without touching JSON… |
| `description_json` | jsonb | yes |  |  | `{schema:1, doc}` (ADR-007), whitelisted nodes |
| `description_text` | text | yes |  |  | derived, same tx; `CHECK (octet_length &lt;= 1048576)` |
| `acceptance_criteria_json` | jsonb | yes |  |  | same |
| `resolution_notes_json` | jsonb | yes |  |  | same |
| `status_id` | uuid | no |  | FK -&gt; `statuses`.id | tenant FK `statuses`; trigger checks workflow (s4) |
| `status_category` | text | no |  |  | denormalised copy of `statuses.category` (`triage,backlog,unstarted,started,completed,canceled`; values confirmed by 03); `CHECK` on the list; maintained by trigger `issues_status_guard` on `status_i… |
| `priority` | smallint | no | 0 |  | `CHECK (priority BETWEEN 0 AND 4)` |
| `priority_sort` | smallint | no | generated stored |  | `CASE priority WHEN 0 THEN 5 ELSE priority END`; ascending = Urgent first, None last |
| `assignee_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | primary assignee mirror; composite FK `workspace_members`; written only by trigger from `issue_assignees` |
| `created_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | user who created the row (null when `created_by_type` is not `user`); composite FK `(workspace_id, created_by_id) -&gt; workspace_members(workspace_id, user_id)`; used by the `own` condition (01 s4.4) |
| `created_by_type` | text | no | 'user' |  | actor type list (R6) |
| `reporter_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | the requester as a user: a customer user, a `stub` user for an unknown email sender (R9, D-sd-2), or staff; composite FK `workspace_members(workspace_id, user_id)` |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | customer organisation the ticket belongs to (S6); tenant FK `(workspace_id, customer_id) -&gt; customers(workspace_id, id)` (05); the `org` visibility mode, scope `customer` and the `same_customer` cond… |
| `requester_contact_id` | uuid | yes |  | FK -&gt; `customer_contacts`.id | tenant FK `customer_contacts` (05); contact record of the requester when one exists |
| `merged_into_issue_id` | uuid | yes |  | FK -&gt; `issues`.id | set on the source of a ticket merge (`issue_merges`); self tenant FK; used for redirects |
| `parent_id` | uuid | yes |  | FK -&gt; `issues`.id | self tenant FK; `CHECK (parent_id &lt;&gt; id)` |
| `depth` | smallint | no | 0 |  | parent depth + 1; trigger; `CHECK (depth BETWEEN 0 AND 9)` |
| `project_id` | uuid | yes |  | FK -&gt; `projects`.id | tenant FK `projects` (04) |
| `milestone_id` | uuid | yes |  | FK -&gt; `milestones`.id | tenant FK `milestones` (04); trigger: milestone.project_id = project_id |
| `cycle_id` | uuid | yes |  | FK -&gt; `cycles`.id | tenant FK `cycles` (04); trigger: cycle.team_id = team_id |
| `estimate_points` | numeric(8,2) | yes |  |  | `CHECK &gt;= 0` |
| `original_estimate_s` | int | yes |  |  | `CHECK &gt;= 0` |
| `remaining_estimate_s` | int | yes |  |  | `CHECK &gt;= 0` |
| `start_date` | date | yes |  |  |  |
| `due_date` | date | yes |  |  | `CHECK (start_date IS NULL OR due_date IS NULL OR start_date &lt;= due_date)` |
| `sort_key` | text | no |  |  | fractional index, team-wide manual order (D-issues-1) |
| `resolution_id` | uuid | yes |  | FK -&gt; `resolutions`.id | tenant FK `resolutions` |
| `triage_state` | text | yes |  |  | null = never in triage; `CHECK in ('pending','snoozed','accepted','declined','duplicate')` |
| `triage_entered_at` | timestamptz | yes |  |  | set when the issue enters the queue |
| `triage_snoozed_until` | timestamptz | yes |  |  |  |
| `triaged_at` | timestamptz | yes |  |  | when accepted/declined/duplicate |
| `triaged_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | composite FK `workspace_members` |
| `channel` | text | yes |  |  | how the issue entered (R5): `CHECK in ('email','form','slack','api','web','import')`. Teams intake, rules and git-created issues use `api`; sync creates use `import`; `intake_sources.kind` (05) is th… |
| `intake_source_id` | uuid | yes |  | FK -&gt; `intake_sources`.id | tenant FK `(workspace_id, intake_source_id) -&gt; intake_sources(workspace_id, id)` (05) |
| `started_at` | timestamptz | yes |  |  | first entry into a `started` status |
| `completed_at` | timestamptz | yes |  |  | set on entry to category `completed`, cleared on reopen |
| `canceled_at` | timestamptz | yes |  |  | same for `canceled` |
| `is_support_item` | boolean | no | false |  | support queue predicate (issue-list s11): `customer_id IS NOT NULL OR issue_support.sla_state &lt;&gt; 'none'`. A generated column cannot read another table, so the service sets it in the same transaction … |
| `visibility` | text | no | 'internal' |  | `CHECK in ('internal','customer_shared')`; initial from `issue_types.default_customer_visible` (customer-created issues: `customer_shared`); the customer predicate input |
| `security_level_id` | uuid | yes |  | FK -&gt; `security_levels`.id | S1: the issue's security level; null = unrestricted. Tenant FK `(workspace_id, security_level_id) -&gt; security_levels(workspace_id, id)` ON DELETE RESTRICT (3.28). Input of predicate layer L1b (3.28.6… |
| `custom` | jsonb | no | '{}' |  | schema in 3.6.2 |
| `origin` | text | no | 'native' |  | `CHECK in ('native','imported','synced')` |
| `origin_source` | text | yes |  |  | `linear,jira,csv,github,...`; required when origin &lt;&gt; native |
| `imported_at` | timestamptz | yes |  |  |  |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | tenant FK `import_jobs` (06) |
| `sync_id` | bigint | yes |  |  | allocated from `workspace_sync` inside the transaction (06 9.5, lock order step 8), set by the writer, never by a default; null until the first sync write; **not** bumped by counter-only, rollup, SLA… |
| `source_lang` | text | yes |  |  | detected language of title/description (ADR-009), e.g. `en`, `pt-BR`; `CHECK char_length &lt;= 10` |
| `search` | tsvector | no | generated stored |  | s3.6.3 |
| `version` | int | no | 1 |  | bumped by trigger on user-facing columns only (3.6.4); rich-text saves do **not** bump it (R2-O1) |
| `content_version` | int | no | 0 |  | R2-O1: bumped by `issuecontent.Put` (trigger-owned, never written by handlers) on every save of `description`, `acceptance_criteria` or `resolution_notes`; guards nothing on its own (each rich-text f… |
| `archived_at` | timestamptz | yes |  |  |  |
| `archived_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `deleted_at` | timestamptz | yes |  |  | soft delete (trash) |
| `deleted_by_type` | text | yes |  |  |  |
| `deleted_by_id` | uuid | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | `updated_at` is NOT bumped by counter/rollup/SLA/search-only updates (trigger compares user-facing columns); comments do not bump it |
| `updated_at` | timestamptz | no | now() |  | `updated_at` is NOT bumped by counter/rollup/SLA/search-only updates (trigger compares user-facing columns); comments do not bump it |
| `storage_tier` | text | no | 'hot' |  |  |
| `archive_manifest_id` | uuid | yes |  | FK -&gt; `archive_manifests`.id? | composite FK archive_manifests(workspace_id, id) ON DELETE RESTRICT |
| `tiered_at` | timestamptz | yes |  |  | when the job cleared the hot payload |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (team_id, number)
- **Unique** (workspace_id, created_by_type, created_by_id, client_id) WHERE client_id IS NOT NULL
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, status_id) -> `statuses`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, assignee_id) -> `workspace_members`(workspace_id, user_id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, created_by_id) -> `workspace_members`(workspace_id, user_id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, reporter_id) -> `workspace_members`(workspace_id, user_id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, requester_contact_id) -> `customer_contacts`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, milestone_id) -> `milestones`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, cycle_id) -> `cycles`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, resolution_id) -> `resolutions`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, triaged_by_id) -> `workspace_members`(workspace_id, user_id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, intake_source_id) -> `intake_sources`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, security_level_id) -> `security_levels`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, parent_id) -> `issues`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, merged_into_issue_id) -> `issues`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, archived_by_id) -> `workspace_members`(workspace_id, user_id) ON DELETE RESTRICT
- **FK (inferred)**: (archive_manifest_id) -> `archive_manifests`(id)
- **Polymorphic ref**: (`deleted_by_type`, `deleted_by_id`) (targets not stated)
- **CHECK** `status_category = 'completed' OR completed_at IS NULL`
- **CHECK** `status_category = 'canceled' OR canceled_at IS NULL`
- **CHECK** `origin = 'native' OR origin_source IS NOT NULL`
- **CHECK** `status_category IN ('triage','backlog','unstarted','started','completed','canceled')`
- **CHECK** `sla_state IN (...)`
- **CHECK** `channel IS NULL OR channel IN (...)`
- **CHECK** `demand_customer_count &gt;= 0 AND demand_request_count &gt;= 0 AND demand_revenue_cents &gt;= 0`
- **CHECK** `merged_into_issue_id IS NULL OR merged_into_issue_id &lt;&gt; id`
- **CHECK** `triage_state IS NULL OR triage_entered_at IS NOT NULL`
- **CHECK** `triage_state &lt;&gt; 'snoozed' OR triage_snoozed_until IS NOT NULL`
- **CHECK** `pg_column_size(custom) &lt; 65536`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_issues_team_manual | team_id, sort_key, id | LIVE |  | All issues, manual order (default when manual used) |
| ix_issues_team_prio | team_id, priority_sort, updated_at DESC, id DESC | LIVE |  | All issues default sort (priority then updated) |
| ix_issues_team_updated | team_id, updated_at DESC, id DESC | LIVE |  | order_by=updated_at (sync, recent) |
| ix_issues_team_created | team_id, created_at DESC, id DESC | LIVE |  | default API order |
| ix_issues_team_due | team_id, due_date, id | LIVE AND due_date IS NOT NULL |  | order_by=due_date (nulls are served by a trailing query on the NULL range, or UI shows them last by a second … |
| ix_issues_team_status_manual | team_id, status_id, sort_key, id | LIVE |  | board column / group by status, manual |
| ix_issues_team_status_prio | team_id, status_id, priority_sort, updated_at DESC, id DESC | LIVE |  | group-by-status, default sort |
| ix_issues_team_active_prio | team_id, priority_sort, updated_at DESC, id DESC | LIVE AND status_category IN ('unstarted','started') |  | Active tab (started + unstarted, issue-list s11) |
| ix_issues_team_active_manual | team_id, sort_key, id | LIVE AND status_category IN ('unstarted','started') |  | Active, manual |
| ix_issues_team_backlog_prio | team_id, priority_sort, updated_at DESC, id DESC | LIVE AND status_category = 'backlog' |  | Backlog tab |
| ix_issues_team_backlog_manual | team_id, sort_key, id | LIVE AND status_category = 'backlog' |  | Backlog, manual |
| ix_issues_team_triage_queue | team_id, triage_entered_at, id | deleted_at IS NULL AND triage_state = 'pending' |  | Triage tab, oldest first, and the count badge |
| ix_issues_triage_snooze | triage_snoozed_until | triage_state = 'snoozed' |  | job un-snoozing items |
| ix_issues_team_support_updated | team_id, updated_at DESC, id DESC | LIVE AND is_support_item |  | Support queue Unassigned/All views (assignee filter via `NOT EXISTS issue_assignees`) |
| ix_issues_ws_updated | workspace_id, updated_at DESC, id DESC | LIVE |  | workspace view default; "recently updated" widget |
| ix_issues_ws_prio | workspace_id, priority_sort, updated_at DESC, id DESC | LIVE |  | workspace view default sort |
| ix_issues_ws_due_open | workspace_id, due_date, id | LIVE AND due_date IS NOT NULL AND completed_at IS NULL AND canceled_at IS NULL |  | "due soon" widget, overdue |
| ix_issues_creator | workspace_id, created_by_id, created_at DESC, id DESC | LIVE AND created_by_id IS NOT NULL |  | My issues &gt; Created; `own` condition |
| ix_issues_reporter | workspace_id, reporter_id, created_at DESC, id DESC | LIVE |  | Reported by me. Customer `own` mode |
| ix_issues_cust_own | workspace_id, reporter_id, updated_at DESC, id DESC | deleted_at IS NULL AND visibility = 'customer_shared' |  | (requested by 05 s7.3) |
| ix_issues_assignee | workspace_id, assignee_id, updated_at DESC, id DESC | LIVE AND completed_at IS NULL AND canceled_at IS NULL |  | primary-assignee open lists, group-by-assignee counts, board swimlanes. (My issues &gt; Assigned uses `issue_ass… |
| ix_issues_parent | parent_id, sort_key, id | parent_id IS NOT NULL AND deleted_at IS NULL |  | sub-issue list, nested view, progress rollups |
| ix_issues_cust_org | workspace_id, customer_id, updated_at DESC, id DESC | deleted_at IS NULL AND visibility = 'customer_shared' |  | customer org-mode "My organisation's tickets" (05 s7.3) and `customer_id` FK |
| ix_issues_customer | customer_id, updated_at DESC, id DESC | LIVE AND customer_id IS NOT NULL |  | staff customer-detail tickets tab (all visibilities) |
| ix_issues_contact | requester_contact_id | requester_contact_id IS NOT NULL |  | contact history (FK index) |
| ix_issues_merged_into | merged_into_issue_id | merged_into_issue_id IS NOT NULL |  | merge redirect (FK index) |
| ix_issues_type | issue_type_id |  |  |  |
| ix_issues_status | workspace_id, status_id |  |  | (F06: status-deletion batches grouped per type; replaces the plain |
|  | status_id |  |  | FK index, the tenant FK is still served) |
| ix_issues_resolution | resolution_id | resolution_id IS NOT NULL |  |  |
| ix_issues_import_job | import_job_id | import_job_id IS NOT NULL |  |  |
| ix_issues_intake_source | intake_source_id | intake_source_id IS NOT NULL |  |  |
| ix_issues_triaged_by | workspace_id, triaged_by_id | triaged_by_id IS NOT NULL |  |  |
| ix_issues_ws_updated_asc | workspace_id, updated_at, id | deleted_at IS NULL |  | (04 flow recompute and sync, ascending scan). The `team_id`, `parent_id`, `assignee_id`, `created_by_id`, `re… |
| ix_issues_origin | workspace_id, origin_source, id | origin &lt;&gt; 'native' |  | filter `origin: imported` |
| ix_issues_archived | team_id, archived_at DESC | archived_at IS NOT NULL AND deleted_at IS NULL |  |  |
| ix_issues_trash | workspace_id, deleted_at | deleted_at IS NOT NULL |  | archive view, trash view and purge job |
| ix_issues_key_prefix | team_id, (number::text) text_pattern_ops |  |  | typing `DQ-12` / `enc12` -&gt; parse team key + number prefix; exact key lookup uses |
| UNIQUE | team_id, number |  |  |  |
| ix_issues_search | search | deleted_at IS NULL | gin | full-text |
| ix_issues_title_trgm | title_text gin_trgm_ops | deleted_at IS NULL | gin | **Spike patch (Nov 19), S8 H9: no longer used for title search.** Server-side quick search and `title contain… |
| ix_issues_custom | custom jsonb_path_ops | deleted_at IS NULL | gin | containment filters on custom fields |
| ix_issues_team_backlog | workspace_id, team_id, sort_key, id | deleted_at IS NULL AND archived_at IS NULL AND cycle_id IS NULL AND status_category IN ('… |  | (F11 R-F11-8: planning backlog pane) |
| ix_issues_cust_cat | workspace_id, customer_id, status_category | deleted_at IS NULL AND customer_id IS NOT NULL |  | (F14 R-F14-8: counters refresh, customer ticket counts) |
| ix_issues_started_age | workspace_id, team_id, started_at | status_category = 'started' AND deleted_at IS NULL AND archived_at IS NULL |  | (F23 R-F23-5: `flow.aging` live query) |
| ix_issues_cycle_id | workspace_id, cycle_id | cycle_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (cycles) |
| ix_issues_milestone_id | workspace_id, milestone_id | milestone_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (milestones) |
| ix_issues_project_id | workspace_id, project_id | project_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (projects) |
| ix_issues_security_level_id | workspace_id, security_level_id | security_level_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (security_levels) |

- RLS: **tenant-custom** - RLS: standard. **Customer predicate** is not RLS; it is the compiled predicate in section 6.2 (ADR-008)
- Permission atoms: `issue.read`, `issue.create`, `issue.update`, `issue.delete`, `issue.restore`, `issue.archive`, `issue.purge`, `issue.move_team`, `issue.type.change`, `issue.transition`, `workflow.transition.<from>.<to>`, `issue.reopen`, `issue.assign.self`, `issue.triage` ...
- JSONB columns: `description_json`, `acceptance_criteria_json`, `resolution_notes_json`, `custom`
- Referenced by (44): `archive_tombstones`, `attachments`, `channel_route_posts`, `chat_thread_links`, `checklist_items`, `comments`, `csat_responses`, `csat_surveys`, `customer_request_issues`, `cycle_completion_items`, `email_messages`, `external_refs`, `field_change_backups`, `field_requirement_exemptions`, `git_links`, `git_pull_requests`, `invitation_shares`, `issue_archive_search` ...
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_support`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#36a-issue_support) (line 424, section 3.6a)

**Purpose.** 1:1 side table of `issues` for the support and SLA columns that used to dirty the hot row (DEC-4).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | PK; tenant FK `(workspace_id, issue_id) -&gt; issues(workspace_id, id)` ON DELETE CASCADE |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id? | copy of `issues.team_id` (set by the same trigger that moves an issue) so the team-led indexes need no join |
| `last_customer_reply_at` | timestamptz | yes |  |  | maintained by the comment service (external comment by a customer author) |
| `last_agent_reply_at` | timestamptz | yes |  |  | external comment by an internal author |
| `sla_next_due_at` | timestamptz | yes |  |  | earliest running breach time over the issue's `issue_sla` timers; written only by the SLA engine (05); null when no running timer |
| `sla_state` | text | no | 'none' |  | `CHECK in ('none','ok','at_risk','breached','paused','met')`; written only by 05 |
| `has_sla` | boolean | no | generated stored |  | `sla_state &lt;&gt; 'none'` |
| `demand_customer_count` | int | no | 0 |  | distinct customers with linked requests; written by 05 |
| `demand_request_count` | int | no | 0 |  | linked requests; written by 05 |
| `demand_revenue_cents` | bigint | no | 0 |  | sum of `customers.arr_cents` over the distinct linked customers in the workspace currency; filter field `demand.revenue` (S3) |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `issue_id`
- **Unique** (workspace_id, issue_id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **FK (inferred)**: (team_id) -> `teams`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_issue_support_team_sla | workspace_id, team_id, sla_next_due_at, issue_id | sla_next_due_at IS NOT NULL |  |  |
| ix_issue_support_sla_state | workspace_id, sla_state, issue_id | sla_state &lt;&gt; 'none' |  |  |
| ix_issue_support_demand | workspace_id, team_id, demand_customer_count DESC, issue_id DESC | demand_customer_count &gt; 0 |  |  |
| ix_issue_support_demand_rev | workspace_id, demand_revenue_cents DESC, issue_id DESC | demand_request_count &gt; 0 |  | List queries that sort or filter by these columns join `issues` on |
|  | workspace_id, id |  |  | after the keyset on the side-table index (same two-step shape as the security predicate) |

- RLS: **tenant-custom** - RLS: standard
- Retention: dropped with the issue
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_stats`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#36b-issue_stats) (line 446, section 3.6b)

**Purpose.** 1:1 side table with the counters and rollups of an issue (DEC-4).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | PK; tenant FK `(workspace_id, issue_id) -&gt; issues(workspace_id, id)` ON DELETE CASCADE |
| `child_count` | int | no | 0 |  | direct children excluding `canceled` |
| `child_done_count` | int | no | 0 |  | direct children in `completed` (list shows 3/5) |
| `comment_count` | int | no | 0 |  | non-deleted comments (internal + external) |
| `external_comment_count` | int | no | 0 |  | non-deleted external comments (shown to customers) |
| `attachment_count` | int | no | 0 |  |  |
| `customer_attachment_count` | int | no | 0 |  | `visibility='customer'` |
| `time_spent_s` | int | no | 0 |  | = sum(worklogs.seconds) of this issue |
| `rollup_points` | numeric(10,2) | no | 0 |  | own + all descendants |
| `rollup_original_estimate_s` | int | no | 0 |  | same |
| `rollup_remaining_estimate_s` | int | no | 0 |  | same |
| `rollup_time_spent_s` | int | no | 0 |  | same |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `issue_id`
- **Unique** (workspace_id, issue_id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE

- RLS: **tenant-custom** - RLS: standard
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_assignees`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#37-issue_assignees-37-issue_assignees) (line 470, section 3.7)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id, UK | tenant FK `issues` ON DELETE CASCADE |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `is_primary` | boolean | no | false |  |  |
| `added_at` | timestamptz | no | now() |  |  |
| `added_by_type` | text | yes |  |  |  |
| `added_by_id` | uuid | yes |  |  |  |

- **PK** (documented): `issue_id`, `user_id`
- **Unique** (issue_id) WHERE is_primary
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)
- **Polymorphic ref**: (`added_by_type`, `added_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, issue_id |  |  | (My issues &gt; Assigned, workload counts; list sorts after join, bounded by per-user assigned count, expected &lt;… |
|  | user_id |  |  | FK. Member-type rule: internal members only unless the team allows customers as assignees (never) |

- RLS: **tenant** - RLS standard
- Retention: with issue.
- Events: `issue.assignee_added`, `issue.assignee_removed`, `issue.primary_assignee_changed`
- Permission atoms: `field.assignees.edit`, `issue.update`, `issue.assign.self`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `labels`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#38-labels) (line 484, section 3.8)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace label; tenant FK `teams` |
| `parent_label_id` | uuid | yes |  | FK -&gt; `labels`.id | one-level groups; parent must have `is_group` |
| `is_group` | boolean | no | false |  | group labels cannot be applied directly |
| `name` | text | no |  |  | `CHECK (char_length BETWEEN 1 AND 80)` |
| `name_i18n` | jsonb | yes |  |  | `{"es":"Migrado"}` overrides for system labels per language |
| `color` | text | no | '#6b7280' |  | hex |
| `description` | text | yes |  |  |  |
| `is_system` | boolean | no | false |  |  |
| `system_key` | text | yes |  |  | `migrated`, `hidden_from_customers`; `CHECK (is_system OR system_key IS NULL)` |
| `is_customer_visible` | boolean | no | true |  | false for system labels: never shown to customers even if the labels field is customer-visible |
| `archived_at` | timestamptz | yes |  |  | the "off" switch for Migrated: importer skips archived label |
| `version` | int | no | 1 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, coalesce(team_id,'00000000-0000-0000-00…, lower(name)) WHERE archived_at IS NULL
- **Unique** (workspace_id, system_key) WHERE system_key IS NOT NULL
- **tenant composite FK**: (workspace_id, parent_label_id) -> `labels`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id | archived_at IS NULL |  | (picker per team) |
|  | parent_label_id |  |  | Hide label: workspace setting `customers.hide_label_id` (03/05) defaults to the seeded `hidden_from_customers… |

- RLS: **tenant** - RLS standard
- Events: `label.created`, `label.updated`, `label.archived`, `label.deleted`
- Permission atoms: `label.read`, `label.create`, `label.edit`, `label.delete`, `label.system.manage`
- JSONB columns: `name_i18n`
- Referenced by (3): `customers`, `issue_labels`, `labels`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_labels`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#39-issue_labels) (line 507, section 3.9)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | tenant FK `issues` CASCADE |
| `label_id` | uuid | no |  | PK, FK -&gt; `labels`.id | tenant FK `labels` RESTRICT |
| `created_at` | timestamptz | no |  |  | now() |
| `created_by_type` | text | yes |  |  | `import` for Migrated |
| `created_by_id` | uuid | yes |  |  | `import` for Migrated |

- **PK** (documented): `issue_id`, `label_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, label_id) -> `labels`(workspace_id, id) ON DELETE RESTRICT
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | label_id, issue_id |  |  | (filter by label, hide-label NOT EXISTS, label usage counts). Trigger: label.team_id is null or = issue.team_… |

- RLS: **tenant**
- Events: `issue.label_added`, `issue.label_removed`
- Permission atoms: `issue.update`, `label.assign`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `components`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#310-components) (line 520, section 3.10)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | tenant FK |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `lead_id` | uuid | yes |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `default_assignee_id` | uuid | yes |  |  | applied on create when no assignee (gate-safe rule) |
| `archived_at` | timestamptz | yes |  |  |  |
| `version` | int | no | 1 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (team_id, lower(name)) WHERE archived_at IS NULL
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, lead_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | team_id | archived_at IS NULL |  |  |
|  | lead_id |  |  |  |
|  | default_assignee_id |  |  | FK indexes (partial not null) |

- RLS: **tenant**
- Events: `component.created`, `component.updated`, `component.archived`, `component.deleted`
- Permission atoms: `component.read`, `component.manage`
- Referenced by (1): `issue_components`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_components`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#311-issue_components) (line 538, section 3.11)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant key |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | PK (part 1); FK issues, ON DELETE CASCADE |
| `component_id` | uuid | no |  | PK, FK -&gt; `components`.id | PK (part 2); FK components, ON DELETE RESTRICT |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `issue_id`, `component_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, component_id) -> `components`(workspace_id, id) ON DELETE RESTRICT

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | component_id, issue_id |  |  | (filter, group by component). Trigger: component.team_id = issue.team_id |
|  | workspace_id, component_id, issue_id |  |  | filter, group by component |

- RLS: **tenant**
- Events: `issue.component_added`, `issue.component_removed`
- Permission atoms: `issue.update`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_relations`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#312-issue_relations) (line 561, section 3.12)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id, UK | "source" side; for `duplicate`: the duplicate; for `blocks`: the blocker |
| `related_issue_id` | uuid | no |  | FK -&gt; `issues`.id | `duplicate`: the original; `blocks`: the blocked |
| `type` | text | no |  |  | `CHECK in ('blocks','relates','duplicate')` |
| `created_by_type` | text | no |  |  |  |
| `created_by_id` | uuid | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (issue_id, related_issue_id, type)
- **Unique** (issue_id) WHERE type='duplicate'
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, related_issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)
- **CHECK** `issue_id &lt;&gt; related_issue_id`
- **CHECK** `type &lt;&gt; 'relates' OR issue_id &lt; related_issue_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | related_issue_id, type |  |  | (inverse: blocked by, duplicates of) |
|  | workspace_id, type |  |  | not needed. Inverse is derived in API (`blocked_by`, `duplicate_of`/`duplicates`) |

- RLS: **tenant**
- Events: `issue_relation.created`, `issue_relation.deleted`, `issue.duplicate_marked`
- Permission atoms: `issue.relation.manage`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `issue_subscribers`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#313-issue_subscribers) (line 578, section 3.13)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | CASCADE |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `state` | text | no | 'subscribed' |  | `CHECK in ('subscribed','unsubscribed')`; `unsubscribed` blocks auto-subscribe |
| `source` | text | no | 'manual' |  | `manual, creator, assignee, mention, commenter, duplicate_merge, rule, api` (same list as the catalogue `reason`) |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `issue_id`, `user_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, issue_id | state='subscribed' |  | (My issues &gt; Subscribed, notification fan-out inverse). Customers can be subscribers only on issues they can … |

- RLS: **tenant**
- Events: `subscriber.added`, `subscriber.removed`
- Permission atoms: `issue.subscribe`, `issue.subscriber.manage`
- Diagram: [Issues, types, counters, assignees, labels, relations](../er/02-issues-core-issue-core.md)

### `comments`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#315-comments) (line 598, section 3.15)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | tenant FK CASCADE |
| `parent_comment_id` | uuid | yes |  | FK -&gt; `comments`.id | thread root; parent must be a root (trigger), so max depth 1 |
| `author_type` | text | no | 'user' |  | `user, customer, app, rule, loop, integration, sync, import, system` (R6 actor values; `customer` = a user whose membership is `customer`, matching the catalogue CommentSnap, otherwise identical to `… |
| `author_id` | uuid | yes |  |  | user id (incl. `stub` users for unknown email senders, R9) or app id; no FK (polymorphic); user authors validated by service against `workspace_members` |
| `visibility` | text | no |  |  | `CHECK in ('internal','external')`; no default (explicit choice) |
| `body_json` | jsonb | no |  |  | `{schema:1, doc}` |
| `body_text` | text | no |  |  | derived |
| `source_lang` | text | yes |  |  | detected, &lt;=10 chars |
| `source` | text | no | 'web' |  | `CHECK in ('web','email','api','slack','rule','teams','macro','canned','import','sync')`; R6's list is `web,email,api,slack,rule`, the other four are kept for Teams sync, macros (05) and importer/syn… |
| `email_message_id` | uuid | yes |  | FK -&gt; `email_messages`.id | tenant FK `(workspace_id, email_message_id) -&gt; email_messages(workspace_id, id)` (05), ON DELETE SET NULL (email_message_id); set for comments created from or sent as email |
| `customer_seen_at` | timestamptz | yes |  |  | first time a customer-type viewer read this external comment (portal read receipt, set by the comment read endpoint; feeds the 05 "seen" indicator); null for internal comments |
| `anchor_field` | text | yes |  |  | `CHECK in ('description','acceptance_criteria','resolution_notes')` inline comment |
| `anchor_mark_id` | uuid | yes |  |  | id of the comment mark inside the field's JSON doc |
| `anchor_quote` | text | yes |  |  | selected text at creation (max 500) for display if orphaned |
| `anchor_state` | text | yes |  |  | `active`, `orphaned` (text deleted); `CHECK ((anchor_field IS NULL) = (anchor_mark_id IS NULL))` |
| `exposed_at` | timestamptz | yes |  |  | when the comment became customer-visible; set on create if external, or on internal-&gt;external change |
| `edited_at` | timestamptz | yes |  |  |  |
| `resolved_at` | timestamptz | yes |  |  | thread resolve (root only) |
| `resolved_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `merged_from_issue_id` | uuid | yes |  |  | set on ticket merge; no FK |
| `sent_translation_lang` | text | yes |  |  | F24 R3: language of the translation sent with an agent reply (&lt;= 10 chars); `body_json` always stays the text the agent wrote |
| `sent_translation_json` | jsonb | yes |  |  | F24 R3: `{schema:1, doc}` of the translated text actually sent (email and portal use it when present); `CHECK ((sent_translation_lang IS NULL) = (sent_translation_json IS NULL))`; set only on create … |
| `sent_translation_provider` | text | yes |  |  | F24 R3: translation provider key; `NULL` iff the two columns above are null |
| `origin` | text | no | 'native' |  | as issues |
| `origin_source` | text | yes |  |  |  |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id |  |
| `search` | tsvector | no | generated |  | `to_tsvector('simple', left(body_text, 200000))` |
| `version` | int | no | 1 |  |  |
| `deleted_at` | timestamptz | yes |  |  | soft delete: body replaced by tombstone for others; kept for threads, retention 30 days then purge body (row kept as tombstone if it has replies) |
| `deleted_by_type` | text | yes |  |  |  |
| `deleted_by_id` | uuid | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, parent_comment_id) -> `comments`(workspace_id, id)
- **tenant composite FK**: (workspace_id, resolved_by_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, email_message_id) -> `email_messages`(workspace_id, id) ON DELETE SET NULL
- **Polymorphic ref**: (`author_type`, `author_id`) -> `customers`, `users`, `workspace_members`
- **Polymorphic ref**: (`deleted_by_type`, `deleted_by_id`) (targets not stated)
- **CHECK** `parent_comment_id IS NULL OR anchor_field IS NULL`
- **CHECK** `resolved_at IS NULL OR parent_comment_id IS NULL`
- **CHECK** `visibility='external' OR exposed_at IS NULL`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_comments_issue | issue_id, created_at, id |  |  | (comments tab, ascending keyset; customers add `visibility='external'` filter, per-issue sets are small) |
| ix_comments_children | parent_comment_id, created_at, id | parent_comment_id IS NOT NULL |  |  |
| ix_comments_author | workspace_id, author_id, created_at DESC | author_type='user' |  | (activity) |
| ix_comments_search | search | deleted_at IS NULL | gin | (deep search; always joined with the visibility predicate) |
| ix_comments_email | email_message_id | email_message_id IS NOT NULL |  | (F16-R3 asked f |
|  | workspace_id, email_message_id |  |  | the id is a globally unique uuid behind a tenant FK, so the existing index is kept) |
| ix_comments_roots | issue_id, created_at, id | parent_comment_id IS NULL |  | (F05: thread list keyset) |
| ix_comments_issue_vis | workspace_id, issue_id | deleted_at IS NULL |  | (F07 Q7: deep-search join with the visibility predicate, index-only) |
| ix_comments_anchor | issue_id, anchor_mark_id | anchor_mark_id IS NOT NULL |  |  |
| ix_comments_import_job_id | workspace_id, import_job_id |  |  | FK support: parent delete check and the children list of the parent (import_jobs) |

- RLS: **tenant-custom** - RLS: standard **plus restrictive guard** (D-issues-3): `AS RESTRICTIVE USING (coalesce(current_setting('app.member_type', true),'customer') = 'internal' OR (visibility = 'external' AND deleted_at IS …
- Retention: issue lifetime; deleted comment body purged after 30 days
- Events: `comment.created`, `comment.updated`, `comment.deleted`, `comment.restored`, `comment.resolved`, `comment.unresolved`, `comment.visibility_changed`
- Permission atoms: `comment.read.external`, `comment.read.internal`, `comment.create.external`, `comment.create.internal`, `comment.edit`, `comment.delete`, `comment.thread.resolve`, `comment.inline.create`, `comment.visibility.change`, `comment.visibility.override`, `comment.settings.manage`, `comments.allow_edit_window_minutes`
- JSONB columns: `body_json`, `sent_translation_json`
- Referenced by (6): `attachments`, `chat_thread_messages`, `comments`, `email_messages`, `mentions`, `reactions`
- Diagram: [Comments, reactions, mentions, files, attachments](../er/02-issues-core-comments-files.md)

### `reactions`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#316-reactions) (line 644, section 3.16)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | yes |  | FK -&gt; `issues`.id | denormalised owner issue for `issue`/`comment` targets (tenant FK CASCADE); NULL for the 04 targets. `CHECK ((issue_id IS NOT NULL) = (target_type IN ('issue','comment')))` |
| `target_type` | text | no |  |  | `CHECK in ('issue','comment','document_comment','project_update')` (R-04: the targets 04 needs, matching the catalogue `reaction.added` enum; 04 mentions no kb article comments, so none are added) |
| `target_id` | uuid | no |  |  | issue id, comment id, document comment id or project update id (no FK; issue-scoped rows die with the issue via CASCADE on `issue_id`; the 04 targets are cleaned by the `&lt;entity&gt;.deleted` consumer) |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `emoji` | text | no |  |  | `CHECK (char_length BETWEEN 1 AND 32)`; unicode emoji or `:shortcode:` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (target_type, target_id, user_id, emoji)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)
- **Polymorphic ref**: (`target_type`, `target_id`) -> `issues`, `comments`, `document_comments`, `project_updates`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | target_type, target_id |  |  | (list reactions for object) |
|  | issue_id | issue_id IS NOT NULL |  | Visibility: follows target (reactions on internal comments are internal; reactions on document comments and p… |
| ix_reactions_user_id | workspace_id, user_id |  |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant-custom** - RLS restrictive guard not applied, query joins the target)
- Events: `reaction.added`, `reaction.removed`
- Permission atoms: `comment.react`
- Diagram: [Comments, reactions, mentions, files, attachments](../er/02-issues-core-comments-files.md)

### `mentions`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#317-mentions) (line 659, section 3.17)

**Purpose.** exact fan-out of notifications; derived from rich text nodes in the same tx.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `entity_type` | text | no |  | PK | `CHECK in ('issue_description','issue_acceptance_criteria','issue_resolution_notes','comment','document','document_comment','project_update','kb_article')` (was `source_type`; renamed to the word 04 … |
| `entity_id` | uuid | no |  | PK | issue id (for the three issue fields), comment id, or the id in the owning table (`documents`, `document_comments`, `project_updates`, `kb_articles` in 04); no FK (polymorphic) |
| `issue_id` | uuid | yes |  | FK -&gt; `issues`.id | owner issue for the four issue-scoped types, tenant FK CASCADE; null for the 04 types. `CHECK ((issue_id IS NOT NULL) = (entity_type IN ('issue_description','issue_acceptance_criteria','issue_resolut… |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.id | mentioned user; composite FK `workspace_members` |
| `visibility` | text | no |  |  | `internal`/`external` copied from the source (issue fields are `internal` unless the issue is customer_shared and the field customer-visible: `external`; `kb_article` is `external`; documents, docume… |
| `actor_id` | uuid | yes |  |  | who wrote the mention |
| `created_at` | timestamptz | no |  |  | default now() |

- **PK** (documented): `entity_type`, `entity_id`, `user_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `comments`, `documents`, `document_comments`, `project_updates`, `kb_articles`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, created_at DESC | issue_id IS NOT NULL |  | (My issues &gt; Mentioned me, join to issues for keyset by `created_at`) |
|  | workspace_id, user_id, created_at DESC |  |  | (inbox mention list across all types) |
|  | issue_id | issue_id IS NOT NULL |  | Rows replaced on edit (diff; only new mentions notify). Writers for the 04 types call the same `mentions.Repl… |

- RLS: **tenant**
- Events: `comment.created`, `comment.updated`, `issue.content_changed`
- Diagram: [Comments, reactions, mentions, files, attachments](../er/02-issues-core-comments-files.md)

### `files`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#318-files) (line 677, section 3.18)

**Purpose.** bytes in S3/MinIO; one row per upload.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `storage_key` | text | no |  | UK | unique; `ws/&lt;workspace_id&gt;/&lt;yyyy&gt;/&lt;mm&gt;/&lt;id&gt;` |
| `filename` | text | no |  |  | sanitised, &lt;= 255 |
| `mime_type` | text | no |  |  | sniffed server-side after upload, not trusted from client |
| `size_bytes` | bigint | no |  |  | `CHECK (size_bytes BETWEEN 0 AND 104857600)` (instance hard cap 100 MB); workspace limit (10 MB default, &lt;= 25 MB) enforced at presign from `files.max_upload_bytes` |
| `sha256` | bytea | yes |  |  | set on complete; `CHECK (octet_length(sha256)=32)` |
| `purpose` | text | no | 'attachment' |  | `attachment, editor_image, custom_field, email_inbound, branding, import, export, kb, avatar, share_snapshot, dashboard_report, project_resource` (the last three added for 04: public snapshot bodies,… |
| `status` | text | no | 'pending' |  | `pending, uploaded, deleted` |
| `scan_status` | text | no | 'pending' |  | `pending, clean, infected, error, skipped`; noop scanner sets `skipped` |
| `scan_engine` | text | yes |  |  |  |
| `scanned_at` | timestamptz | yes |  |  |  |
| `width` | int | yes |  |  | images |
| `height` | int | yes |  |  | images |
| `extract_status` | text | yes |  |  | Phase 2 text extraction for PDFs/docs (no OCR): `pending, done, unsupported, error` |
| `extracted_text` | text | yes |  |  | &lt;= 1 MB; TOASTed |
| `extracted_search` | tsvector | yes |  |  | filled by extractor job; GIN below |
| `uploaded_by_type` | text | no |  |  |  |
| `uploaded_by_id` | uuid | yes |  |  |  |
| `importance` | text | no | 'normal' |  | retention marking (P02.3, D-sd-11): `CHECK in ('normal','not_important','keep')`; `not_important` is the only value purged by 06's job `retention.purge_not_important`; `keep` is exempt from age-based… |
| `marked_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members`; set with `importance &lt;&gt; 'normal'`; `CHECK ((importance = 'normal') = (marked_at IS NULL))` |
| `marked_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  | storage object deleted by job 7 days later |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (storage_key)
- **tenant composite FK**: (workspace_id, marked_by_id) -> `workspace_members`(workspace_id, id)
- **Polymorphic ref**: (`uploaded_by_type`, `uploaded_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, importance, created_at | importance &lt;&gt; 'normal' AND status = 'uploaded' |  | (purge preview of bytes to free, "mark not important" list) |
|  | workspace_id, created_at DESC |  |  |  |
|  | status, created_at | status='pending' |  | (orphan cleanup: pending &gt; 24 h) |
|  | scan_status, created_at | scan_status IN ('pending','error') |  | (scanner job) |
|  | sha256 |  |  | (optional dedupe reporting) |
|  | extracted_search | extracted_search IS NOT NULL | gin | (attachment text search, joined through `attachments`). Download rule: `status='uploaded' AND scan_status IN … |

- RLS: **tenant** - RLS standard
- Events: `file.upload_completed`, `file.scan_completed`, `file.text_extracted`, `file.deleted`, `file.importance_changed`
- Permission atoms: `attachment.upload`, `attachment.read`, `attachment.limit.manage`
- Referenced by (9): `attachments`, `branding`, `customers`, `dashboard_schedule_runs`, `email_message_attachments`, `import_jobs`, `project_resources`, `rich_text_file_refs`, `share_links`
- Diagram: [Comments, reactions, mentions, files, attachments](../er/02-issues-core-comments-files.md)

### `rich_text_file_refs`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#318a-rich_text_file_refs) (line 708, section 3.18a)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant FK |
| `file_id` | uuid | no |  | PK, FK -&gt; `files`.id | composite FK `(workspace_id, file_id) -&gt; files(workspace_id, id)` ON DELETE CASCADE |
| `entity_type` | text | no |  | PK | `CHECK in ('issue_description','issue_acceptance_criteria','issue_resolution_notes','comment')` (same prefix as `mentions.entity_type`; the 04 entity types keep their own file handling) |
| `entity_id` | uuid | no |  | PK | issue id (three field types) or comment id; no FK (polymorphic, `issue_id` carries the cascade) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | composite FK `(workspace_id, issue_id) -&gt; issues(workspace_id, id)` ON DELETE CASCADE |
| `visibility` | text | no |  |  | `CHECK in ('internal','customer')`; derived: comment -&gt; `external` gives `customer`; issue field -&gt; `customer` only when the issue is `customer_shared` AND the field config is `customer_visible`; rec… |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `entity_type`, `entity_id`, `file_id`
- **tenant composite FK**: (workspace_id, file_id) -> `files`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `comments`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | file_id |  |  | (download authorisation) |
|  | issue_id |  |  | (cascade, visibility recompute) |

- RLS: **tenant** - RLS standard
- Permission atoms: `issue.read`
- Diagram: [Comments, reactions, mentions, files, attachments](../er/02-issues-core-comments-files.md)

### `attachments`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#319-attachments) (line 725, section 3.19)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | tenant FK CASCADE |
| `comment_id` | uuid | yes |  | FK -&gt; `comments`.id | tenant FK `comments` CASCADE |
| `kind` | text | no | 'file' |  | `file`, `link` |
| `file_id` | uuid | yes |  | FK -&gt; `files`.id | tenant FK `files` RESTRICT |
| `url` | text | yes |  |  | https only for links; `CHECK (url ~ '^https?://')` |
| `title` | text | yes |  |  |  |
| `visibility` | text | no | 'internal' |  | `internal`, `customer`; trigger: when `comment_id` set, equals comment's visibility mapped (`external`-&gt;`customer`) |
| `source` | text | no | 'upload' |  | `upload, paste, email, import, unfurl` |
| `created_by_type` | text | no | 'user' |  |  |
| `created_by_id` | uuid | yes |  |  |  |
| `origin` | text | no | 'native' |  |  |
| `origin_source` | text | yes |  |  |  |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, comment_id) -> `comments`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, file_id) -> `files`(workspace_id, id) ON DELETE RESTRICT
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)
- **CHECK** `(kind='file') = (file_id IS NOT NULL)`
- **CHECK** `(kind='link') = (url IS NOT NULL)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_id, created_at | deleted_at IS NULL |  | (attachments grid) |
|  | comment_id | comment_id IS NOT NULL |  |  |
|  | file_id | file_id IS NOT NULL |  |  |
| ix_attachments_import_job_id | workspace_id, import_job_id |  |  | FK support: parent delete check and the children list of the parent (import_jobs) |

- RLS: **tenant** - RLS standard + restrictive guard like comments (`member_type='internal' OR visibility='customer'`)
- Events: `attachment.created`, `attachment.updated`, `attachment.visibility_changed`, `attachment.removed`
- Permission atoms: `attachment.upload`, `attachment.read`, `attachment.read.internal`, `attachment.delete`, `attachment.visibility.set`
- Referenced by (1): `email_message_attachments`
- Diagram: [Comments, reactions, mentions, files, attachments](../er/02-issues-core-comments-files.md)

### `checklist_items`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#320-checklist_items) (line 749, section 3.20)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | CASCADE |
| `text` | text | no |  |  | `CHECK (char_length BETWEEN 1 AND 1000)` plain text |
| `is_done` | boolean | no | false |  |  |
| `assignee_id` | uuid | yes |  | FK -&gt; `workspace_members`.id | optional item assignee (catalogue item snapshot); composite FK `workspace_members` |
| `done_at` | timestamptz | yes |  |  |  |
| `done_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `sort_key` | text | no |  |  |  |
| `converted_issue_id` | uuid | yes |  | FK -&gt; `issues`.id | set when converted to sub-issue; tenant FK `issues` SET NULL |
| `version` | int | no | 1 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, done_by_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, assignee_id) -> `workspace_members`(workspace_id, id)
- **tenant composite FK**: (workspace_id, converted_issue_id) -> `issues`(workspace_id, id) ON DELETE SET NULL

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_id, sort_key, id |  |  |  |
|  | converted_issue_id |  |  | partial. Customer visibility follows the `checklist` section's field config (03), not a column |
| ix_checklist_items_assignee_id | workspace_id, assignee_id | assignee_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant**
- Events: `checklist_item.created`, `checklist_item.updated`, `checklist_item.completed`, `checklist_item.uncompleted`, `checklist_item.deleted`, `checklist_item.converted`
- Permission atoms: `issue.checklist.manage`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `worklogs`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#321-worklogs) (line 769, section 3.21)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | CASCADE |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `started_at` | timestamptz | no | now() |  | when the work happened (instant) |
| `started_on` | date | no |  |  | calendar day of `started_at` in the logging user's timezone (R19 asks for `started_at date`; the day bucket lives here so the instant is not lost); set by the service, trigger rejects values more tha… |
| `is_billable` | boolean | no | false |  | billable time flag (R19); default from setting `time_tracking.billable_default` (03 registry contribution) |
| `seconds` | int | no |  |  | `CHECK (seconds BETWEEN 1 AND 86400*7)` |
| `description` | text | yes |  |  |  |
| `is_customer_visible` | boolean | no | false |  |  |
| `remaining_estimate_after_s` | int | yes |  |  | Jira-style snapshot when team mode is `auto` |
| `origin` | text | no | 'native' |  |  |
| `origin_source` | text | yes |  |  |  |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id |  |
| `version` | int | no | 1 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_id, started_at DESC, id DESC |  |  | (worklog tab) |
|  | workspace_id, user_id, started_at DESC |  |  | (my time, time widget) |
|  | workspace_id, started_on |  |  | (04 daily rollups and recompute by date) |
|  | workspace_id, started_on | is_billable |  | (billable reports) |
|  | user_id |  |  | FK. Trigger maintains `issues.time_spent_s` and ancestor `rollup_time_spent_s` in the same tx; with team `tim… |
| ix_worklogs_import_job_id | workspace_id, import_job_id |  |  | FK support: parent delete check and the children list of the parent (import_jobs) |

- RLS: **tenant** - RLS standard + restrictive guard (`member_type='internal' OR is_customer_visible`)
- Events: `worklog.created`, `worklog.updated`, `worklog.deleted`
- Permission atoms: `worklog.read`, `worklog.read.customer`, `worklog.create`, `worklog.edit`, `worklog.delete`, `worklog.visibility.set`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `issue_drafts`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#322-issue_drafts) (line 793, section 3.22)

**Purpose.** Payload schema (`schema:1`): `{schema, team_id, issue_type_id, template_id, title, description_json, acceptance_criteria_json, resolution_notes_json, status_id, priority, assignee_ids[], primary_assignee_id, label_ids[], component_ids[], project_id, milestone_id, cycle_id, parent_id, due_date, start_date, estimate_points, custom{}, customer_id, reporter_id, requester_contact_id, visibility, security_level_id (admins

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | tenant FK |
| `instance_id` | uuid | no |  |  | client modal instance; one active draft per instance |
| `payload` | jsonb | no |  |  | schema below; `CHECK (pg_column_size(payload) &lt; 262144)` |
| `updated_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no | now() + interval '30 days' |  | extended on update |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (user_id, instance_id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | user_id, updated_at DESC |  |  | (resume list) |
|  | expires_at |  |  | (purge job) |
| ix_issue_drafts_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant-custom** - RLS: standard + `user_id = current_setting('app.user_id')::uuid` (drafts are private)
- Permission atoms: `me.drafts.manage`, `issue.create`
- JSONB columns: `payload`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `issue_templates`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#323-issue_templates) (line 810, section 3.23)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | null = workspace-wide |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | null = any type; bug templates set the Bug type |
| `owner_id` | uuid | yes |  |  | null = shared; set = personal |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  | picker hint |
| `is_default_for_type` | boolean | no | false |  | preselected when the type is chosen |
| `payload` | jsonb | no |  |  | schema below, `schema:1` |
| `sort_key` | text | no |  |  |  |
| `archived_at` | timestamptz | yes |  |  |  |
| `version` | int | no | 1 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (coalesce(team_id,nil), issue_type_id) WHERE is_default_for_type AND owner_id IS NULL AND archived_at IS NULL
- **Unique** (workspace_id, coalesce(team_id,nil), coalesce(issue_type_id,nil), coalesce(owner_id,nil), lower(name)) WHERE archived_at IS NULL
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, issue_type_id | archived_at IS NULL |  | (`GET /v1/templates?team=&type=`). Payload: same keys as the draft payload minus ids that are per-instance, p… |
| ix_issue_templates_issue_type_id | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_types) |

- RLS: **tenant**
- Events: `issue_template.created`, `issue_template.updated`, `issue_template.deleted`, `team_issue_types.default_template_id`
- Permission atoms: `issue.template.read`, `issue.template.manage`
- JSONB columns: `payload`
- Referenced by (2): `intake_sources`, `team_issue_types`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `issue_events`

domain `issues-core` · scope **tenant** · tags: `append-only`, `audit`  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#324-issue_events) (line 831, section 3.24)

**Purpose.** append-only activity log; single source for History tab, webhooks, notifications, rules, SLA, realtime, analytics.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app UUIDv7 | PK | PK (part 2) |
| `created_at` | timestamptz | no | now() | PK | partition key; PK `(created_at, id)` (part 1) |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  |  | no FK (events outlive purged issues) |
| `team_id` | uuid | yes |  |  | team of the issue at event time (S15), denormalised for 04 flow/stock rebuilds; no FK; null only for events not tied to a team (workspace-level subjects); a move writes the new team on `issue.moved` … |
| `type` | text | no |  |  | catalogue event type (`issue.status_changed`, `comment.created` ...); column renamed from `event_type` to the catalogue's `type` |
| `payload` | jsonb | no | '{"v":1}' |  | event extras exactly as the catalogue "payload extras" column plus the `ctx` block below; `CHECK (pg_column_size(payload) &lt; 16384)` |
| `updated_from` | jsonb | yes |  |  | previous values of the changed fields (`{status_id, status_category}`), catalogue column "updated_from" |
| `actor_type` | text | no |  |  | `CHECK in ('user','api_key','app','rule','loop','integration','sync','import','system','share_link')` (R6, S9) |
| `actor_id` | uuid | yes |  |  | user id, api key id, app user id, rule id, connector id ... by `actor_type` |
| `on_behalf_of_user_id` | uuid | yes |  |  | OAuth actor authorization |
| `origin` | jsonb | yes |  |  | catalogue envelope `{type, ref_id}` (`type` in rule, loop, sync, git, chat, macro, undo, scheduler ...); null for direct human/API writes |
| `origin_tag` | text | yes |  |  | flat echo-suppression key: `sync:&lt;connector_id&gt;`, `git:&lt;repo_link_id&gt;`, `rule:&lt;rule_id&gt;`, `undo`; sync connectors drop events whose tag is their own (R6) |
| `chain_id` | uuid | yes |  |  | loop-guard chain; root events get a fresh UUIDv7, machine-caused events inherit the trigger's (R6, events 1.6) |
| `chain_depth` | smallint | no | 0 |  | `trigger.depth + 1` for machine-caused events; `CHECK (chain_depth BETWEEN 0 AND 20)` (workspace setting `rules.default_max_chain_depth`, instance cap 10) (R6) |
| `source` | text | no | 'ui' |  | catalogue `source`: `ui, api, email, slack, teams, portal, git, rule, loop, import, sync, convert, template, macro, system` (comments use `web` for `ui`, R6) |
| `change_group_id` | uuid | no |  |  | one per request/tx batch (all events of one PATCH share it; undo and webhook `updated_from` grouping use it) |
| `request_id` | text | yes |  |  |  |
| `rule_run_id` | uuid | yes |  |  | rule/loop run that caused it; no FK (`rule_runs` is partitioned in 06) |
| `seq` | smallint | no | 0 |  | order inside the transaction (events 1.4) |
| `sync_id` | bigint | no |  |  | value allocated from `workspace_sync(workspace_id, last_sync_id)` inside the tx (06 owns the table; R7); **no global sequence and no default**: the writer passes it. Bulk chunks share one `sync_id` |
| `subject_type` | text | yes |  |  | `comment, attachment, worklog, checklist_item, relation, label, component, subscriber, reaction` |
| `subject_id` | uuid | yes |  |  |  |
| `visibility` | text | no | 'internal' |  | `internal` or `customer` (projection profile of the catalogue `Vis` column); customer history shows only `customer` rows |

- **PK** (documented): `id`, `created_at`
- **Polymorphic ref**: (`actor_type`, `actor_id`) -> `users`, `api_keys`, `rules`, `integrations`, `share_links`
- **Polymorphic ref**: (`subject_type`, `subject_id`) (targets not stated)
- **CHECK** `"same entity, same field set, same chain"`

- RLS: **tenant-custom** - RLS: standard + restrictive guard `member_type='internal' OR visibility='customer'`
- Permission atoms: `issue.history.read`, `issue.read`
- JSONB columns: `payload`, `updated_from`, `origin`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `issue_text_versions`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#325-issue_text_versions) (line 898, section 3.25)

**Purpose.** description/acceptance criteria/resolution notes history with restore (B16).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | CASCADE |
| `field` | text | no |  |  | `CHECK in ('description','acceptance_criteria','resolution_notes')` |
| `seq` | int | no |  |  | per `(issue_id, field)`, starts at 1 |
| `body_json` | jsonb | yes |  |  | the full document before the overwritten change (null = empty) |
| `editor_type` | text | ? |  |  |  |
| `editor_id` | uuid | ? |  |  |  |
| `reason` | text | no |  |  | `edit`, `restore`, `import`, `sync` |
| `created_at` | timestamptz | no |  |  |  |

- **PK** (documented): `id`
- **Unique** (issue_id, field, seq)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`editor_type`, `editor_id`) (targets not stated)
- **CHECK** `ADR-007`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | issue_id, field, created_at DESC |  |  | (history panel). Coalescing: a new version row is written only when the last version for that field is older … |

- RLS: **tenant** - RLS standard (+ internal only: customers have no access; guard `member_type='internal'`)
- Events: `issue.content_changed`
- Permission atoms: `issue.description_history.read`, `issue.description_history.restore`, `issue.update`
- JSONB columns: `body_json`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `issue_undo_entries`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#326-issue_undo_entries) (line 917, section 3.26)

**Purpose.** server-side undo for the `Mod+Z` toast (move, delete, status change, archive, bulk, merge).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `change_group_id` | uuid | no |  |  | matches `issue_events.change_group_id`; bulk ops have one entry per issue sharing the group |
| `issue_id` | uuid | no |  |  | no FK (survives purge) |
| `actor_id` | uuid | no |  |  | only the actor (or admin) may undo |
| `op` | text | no |  |  | `CHECK in ('delete','archive','move','status','priority','assignee','merge','security_level','bulk_update')` (first seven are the catalogue `issue.undo_applied.undo_of` values, `security_level` is ad… |
| `before` | jsonb | no |  |  | snapshot sufficient to invert: `{team_id, number, status_id, label_ids, component_ids, cycle_id, project_id, parent_id, archived_at, deleted_at, moved_comment_ids, moved_attachment_ids, subscriber_id… |
| `expires_at` | timestamptz | no | now() + interval '24 hours' |  | setting `issues.undo_window_hours` |
| `consumed_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | actor_id, expires_at DESC | consumed_at IS NULL |  | (the table has no `created_at` on purpose; `expires_at` is created plus 24 h so the order is the same) |
|  | change_group_id |  |  |  |
|  | expires_at |  |  | ** |

- RLS: **tenant**
- Retention:** `issues.expire_undo` deletes expired and consumed entries hourly; the snapshot (`before`) lives at most `issues.undo_window_hours` (default 24 h), so no title, comment body or other personal text outlives the window
- Events: `issue.undo_applied`
- JSONB columns: `before`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `issue_merges`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#326a-issue_merges) (line 936, section 3.26a)

**Purpose.** ticket merge record (requested by 05 R-3c) with its undo window.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `source_issue_id` | uuid | no |  | FK -&gt; `issues`.id, UK | tenant FK `issues`; no cascade (RESTRICT) |
| `target_issue_id` | uuid | no |  | FK -&gt; `issues`.id | tenant FK `issues`; `CHECK (source_issue_id &lt;&gt; target_issue_id)` |
| `change_group_id` | uuid | no |  |  | matches `issue_events.change_group_id` of `issue.merged` |
| `moved` | jsonb | no |  |  | ids moved, `{v:1, comment_ids[], attachment_ids[], worklog_ids[], subscriber_user_ids[], checklist_item_ids[]}` (capped at 5000 ids per kind, else stored as a range job reference `{job_id}`) |
| `cross_domain` | jsonb | no | '{}' |  | what 05 moved, filled by 05's hook in the same tx: `{v:1, email_message_ids[], email_participant_user_ids[], customer_request_issue_ids[], csat_survey_ids[]}` so undo can reverse it |
| `merged_by_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `undo_until` | timestamptz | no |  |  | `created_at + setting issues.undo_window_hours` (24 h default) |
| `undone_at` | timestamptz | yes |  |  | set by undo (event `issue.merge_undone`) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (source_issue_id) WHERE undone_at IS NULL
- **tenant composite FK**: (workspace_id, source_issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, target_issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, merged_by_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | target_issue_id, created_at DESC |  |  | (merged-tickets panel) |
|  | workspace_id, undo_until | undone_at IS NULL |  | (expiry job, shares `issues.expire_undo`) |
|  | merged_by_id |  |  | FK |

- RLS: **tenant-custom** - RLS: standard
- Retention: with the issues; rows are kept after the window as the audit trail.
- Events: `issue.merged`, `issue.merge_undone`
- Permission atoms: `issue.merge`
- JSONB columns: `moved` (v1), `cross_domain` (v1)
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `external_refs`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#327-external_refs) (line 960, section 3.27)

**Purpose.** idempotent import/sync identity map, links to external systems, and old-key redirects.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `entity_type` | text | no |  |  | `CHECK in ('issue','comment','attachment','worklog','label','component','issue_type','project','milestone','cycle','customer','customer_contact','customer_request','user','release','document','kb_art… |
| `entity_id` | uuid | no |  |  | no FK (polymorphic); consistency checked by the importer and a nightly orphan report |
| `kind` | text | no | 'origin' |  | `CHECK in ('origin','link','old_key','slug')`: `origin` (imported from), `link` (live sync partner), `old_key` (issue key redirect), `slug` (old URL slug of a project, document or KB article after re… |
| `source` | text | no |  |  | `linear, jira, csv, github, draqen_key, ...` |
| `external_id` | text | no |  |  | id in the source system; for `old_key`: `DQ-5`; for `slug`: the retired slug |
| `external_key` | text | yes |  |  | human key (`ENG-123`) |
| `external_url` | text | yes |  |  |  |
| `connector_id` | uuid | yes |  | FK -&gt; `sync_connectors`.id | tenant FK `(workspace_id, connector_id) -&gt; sync_connectors(workspace_id, id)` (06), ON DELETE SET NULL (connector_id) (R20) |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | tenant FK `import_jobs` (06) |
| `external_updated_at` | timestamptz | yes |  |  | for last-writer-wins conflict rules |
| `last_synced_at` | timestamptz | yes |  |  | when the pair was last reconciled (R20) |
| `last_synced_hash` | bytea | yes |  |  | hash of the last synced field set; skip no-op writes and detect conflicts (R20; replaces `content_hash text`) |
| `sync_origin_tag` | text | yes |  |  | origin tag of the last write (`draqen` or `sync:&lt;connector_id&gt;`); matches `issue_events.origin_tag` for echo suppression (R20; replaces `last_write_origin`) |
| `field_hashes` | jsonb | yes |  |  | F21 R-F21-11: `{field_key: hex sha256 of the value at last sync}`, `CHECK (pg_column_size(field_hashes) &lt;= 4096)`; base values for three-way conflict detection without storing the values; `last_synce… |
| `redirect_until` | timestamptz | yes |  |  | null = forever (old keys never expire by default) |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, source, entity_type, external_id) WHERE kind IN
- **Unique** (workspace_id, external_id) WHERE kind='old_key'
- **Unique** (workspace_id, entity_type, external_id) WHERE kind='slug'
- **Unique** (team_id, number)
- **tenant composite FK**: (workspace_id, connector_id) -> `sync_connectors`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `issues`, `comments`, `attachments`, `worklogs`, `labels`, `components`, `issue_types`, `projects`, `milestones`, `cycles`, `customers`, `customer_contacts`, `customer_requests`, `users`, `releases`, `documents`, `kb_articles`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | entity_type, entity_id |  |  | (show origin/links on detail page) |
|  | workspace_id, source, external_key | external_key IS NOT NULL |  | (lookup by external key, MCP) |
|  | import_job_id | import_job_id IS NOT NULL |  | (rollback/report) |
|  | connector_id, last_synced_at | connector_id IS NOT NULL |  | (sync scan and FK index) |
|  | workspace_id, source, entity_type, external_updated_at | kind IN ('origin','link') |  | (F21 R-F21-8: incremental scans) |
|  | entity_type, entity_id | kind='slug' |  | is covered by the first index. Key resolution order for `GET /v1/issues/DQ-123`: 1) team by key + |
| UNIQUE | team_id, number |  |  | 2) `old_key` alias; 3) `team_key_aliases(workspace_id, team_id, key, retired_at)` (01, R13) for a renamed tea… |

- RLS: **tenant**
- Retention: kept with entity; deleted when entity purged except `old_key` (kept 1 year after purge, then dropped)
- Permission atoms: `import.create`, `sync.connector.manage`, `sync.unlink`, `issue.read`
- JSONB columns: `field_hashes`
- Referenced by (1): `issue_external_ids`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `security_levels`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#3281-security_levels) (line 995, section 3.28.1)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app UUIDv7 | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `key` | text | no |  |  | slug `^[a-z][a-z0-9_]{1,31}$`, immutable; unique per workspace; API/import/filter key (`security_level:confidential`) |
| `name` | jsonb | no |  |  | per language like `issue_types.name`: `{"en":"Confidential","de":"Vertraulich"}`; must contain the workspace default language; `CHECK (jsonb_typeof(name)='object')`; schema in 3.28.6 |
| `description` | text | yes |  |  | `CHECK (char_length(description) &lt;= 2000)`; shown to admins and to members of the level, never to others |
| `color` | text | no | '#ef4444' |  | `CHECK (color ~ '^#[0-9a-fA-F]{6}$')` |
| `icon` | text | no | 'lock' |  | icon key from the icon set |
| `position` | int | no | 0 |  | order in pickers and admin list |
| `is_active` | boolean | no | true |  | false = archived: cannot be assigned or used in new default rules; **restriction keeps being enforced** on issues that still carry it |
| `archived_at` | timestamptz | yes |  |  | `CHECK ((is_active) = (archived_at IS NULL))` |
| `created_by_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, key)
- **tenant composite FK**: (workspace_id, created_by_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, position | archived_at IS NULL |  | (pickers). Never hard-deleted: `issues.security_level_id` is `ON DELETE RESTRICT`, so a level that was ever u… |

- RLS: **tenant**
- Events: `security_level.created`, `security_level.updated`, `security_level.archived`
- Permission atoms: `security.level.read`, `security.level.manage`
- JSONB columns: `name`
- Referenced by (4): `issues`, `security_default_rules`, `security_level_members`, `security_level_owners`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `security_level_owners`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#3282-security_level_owners) (line 1016, section 3.28.2)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `level_id` | uuid | no |  | FK -&gt; `security_levels`.id | tenant FK `security_levels` CASCADE |
| `subject_type` | text | no |  |  | `CHECK in ('user','group')` |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | when `subject_type='user'` |
| `group_id` | uuid | yes |  | FK -&gt; `groups`.id | when `subject_type='group'`; every active member of the group is an owner |
| `subject_member_type` | text | no | 'internal' | FK -&gt; `groups`.member_type | `CHECK (subject_member_type = 'internal')`; makes the composite FKs below reject customers and guests declaratively |
| `created_by_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, user_id, subject_member_type) -> `workspace_members`(workspace_id, user_id, member_type)
- **tenant composite FK**: (workspace_id, group_id, subject_member_type) -> `groups`(workspace_id, id, member_type)
- **tenant composite FK**: (workspace_id, level_id) -> `security_levels`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, created_by_id) -> `workspace_members`(workspace_id, id)
- **CHECK** `(subject_type='user' AND user_id IS NOT NULL AND group_id IS NULL) OR (subject_type='group' AND group_id IS NOT NULL AND user_id IS NULL)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id | subject_type='user' |  | ("levels I own" and the owner-shortcut check) |
|  | workspace_id, group_id | subject_type='group' |  | Authorization rule (not an atom): `may_manage_members(level) = Can(security.level.manage) OR actor is an owne… |
| ix_security_level_owners_level_id | workspace_id, level_id |  |  | FK support: parent delete check and the children list of the parent (security_levels) |

- RLS: **tenant**
- Events: `security_level.updated`
- Permission atoms: `security.level.manage`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `security_level_members`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#3283-security_level_members) (line 1035, section 3.28.3)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `level_id` | uuid | no |  | FK -&gt; `security_levels`.id | tenant FK `security_levels` CASCADE |
| `subject_type` | text | no |  |  | `CHECK in ('user','group','role','dynamic')` |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | internal user; composite FK as in 3.28.2 |
| `group_id` | uuid | yes |  | FK -&gt; `groups`.id | internal group; resolved through `group_members` (01) |
| `role_id` | uuid | yes |  | FK -&gt; `roles`.id | internal role; composite FK `(workspace_id, role_id, subject_member_type) -&gt; roles(workspace_id, id, member_type)` (01 3.16); matches every member whose base role (`workspace_members.role_id`) or any… |
| `dynamic_kind` | text | yes |  |  | `reporter`, `assignees`, `customer_admins_of_issue_customer` (section 3.28.4) |
| `subject_member_type` | text | no | 'internal' | FK -&gt; `roles`.member_type | `CHECK (subject_member_type = 'internal')` (applies to the static subjects; dynamic rows have no FK columns) |
| `added_by_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, group_id) -> `groups`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, level_id) -> `security_levels`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, role_id, subject_member_type) -> `roles`(workspace_id, id, member_type)
- **tenant composite FK**: (workspace_id, added_by_id) -> `workspace_members`(workspace_id, id)
- **CHECK** `(subject_type='user' AND user_id IS NOT NULL AND group_id IS NULL AND role_id IS NULL AND dynamic_kind IS NULL) OR (subject_type='group' AND group_id IS NOT NU…`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id | subject_type='user' |  | (levels of an actor) |
|  | workspace_id, group_id | subject_type='group' |  |  |
|  | workspace_id, role_id | subject_type='role' |  | (also role-delete impact) |
|  | workspace_id, dynamic_kind | subject_type='dynamic' |  | Hard deletes of a group or role (purge) cascade here; archived groups and soft-deleted roles are skipped by t… |
| ix_security_level_members_level_id | workspace_id, level_id |  |  | FK support: parent delete check and the children list of the parent (security_levels) |

- RLS: **tenant**
- Events: `security_level.member_added`, `security_level.member_removed`, `audit_log.meta`
- Permission atoms: `security.level.manage`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)

### `security_default_rules`

domain `issues-core` · scope **tenant**  
Source: [`02-issues-core.md`](../../data-model/02-issues-core.md#3285-security_default_rules) (line 1062, section 3.28.5)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  |  |
| `scope_type` | text | no |  |  | `CHECK in ('team','project','issue_type')` |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | tenant FK `teams` (01) CASCADE |
| `project_id` | uuid | yes |  | FK -&gt; `projects`.id | tenant FK `projects` (04) CASCADE |
| `issue_type_id` | uuid | yes |  | FK -&gt; `issue_types`.id | tenant FK `issue_types` CASCADE |
| `level_id` | uuid | no |  | FK -&gt; `security_levels`.id | tenant FK `security_levels` RESTRICT; must be active (service) |
| `created_by_id` | uuid | no |  | FK -&gt; `workspace_members`.id | composite FK `workspace_members` |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, issue_type_id) -> `issue_types`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, level_id) -> `security_levels`(workspace_id, id) ON DELETE RESTRICT
- **tenant composite FK**: (workspace_id, created_by_id) -> `workspace_members`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | level_id |  |  | (FK, "where is this level the default"). FKs to 04 are added in `009_cross_domain_fks` |
| ix_security_default_rules_issue_type_id | workspace_id, issue_type_id | issue_type_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issue_types) |
| ix_security_default_rules_project_id | workspace_id, project_id | project_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (projects) |
| ix_security_default_rules_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `security_default.set`, `security_default.removed`
- Permission atoms: `security.default.manage`
- Diagram: [Checklists, worklogs, drafts, events, undo, security levels](../er/02-issues-core-worklogs-events-security.md)
