# Data model v0.4 / 04: planning, views, dashboards, analytics, documents, knowledge base

Owner domain: `planning-views-content`. Postgres 16+. Binding rules: `00-conventions.md`. Sources: `14-discovery-questions.md` (R5, R6, R10), `ui/planning.md`, `ui/views-search-home.md`, `ui/dashboards.md`, `ui/knowledge-docs.md`, `ui/issue-list.md`, `ui/shell.md`, `ui/admin-teams.md`, ADR-001/004/007/008/009/011, `12-api-conventions.md`, `15-performance-budget.md`.

## 1. Scope and decisions

Covers 79 tables in 11 groups (batch 27: +`project_statuses`, `initiatives`, `initiative_updates`, `release_pipelines`; Dec 2 2026: +`initiative_relations`; Dec 3 2026: +`initiative_projects`, +`initiative_label_assignments`; Dec 3 2026 (batch 39): +`initiative_issue_labels`, owner-adopted, after the first release): projects (19, incl. statuses, initiatives, initiative updates, initiative relations, initiative projects, initiative label assignments, initiative issue labels), cycles (5), releases/versions (4, incl. later `release_pipelines`), share links (1), saved views (7, incl. `saved_view_user_state`), favorites and recents (3), dashboards (7, incl. `bi_credentials`), analytics rollups and cache (9, including `daily_issue_level_counts` (12.10) and `sla_stats_daily`, defined in 12.5 and owned here per S1), documents and collaboration (11, incl. `collab_tickets_used`, `collab_chunks`), knowledge base (13 incl. site config, `kb_slug_redirects`, `kb_event_buffer`), domain history `planning_events` (1). Cross-domain tables (`workspaces`, `users`, `workspace_members`, `teams`, `issues`, `labels`, `statuses`, `files`, `customers`, `customer_tiers`, `roles`, `groups`, `sla_policies`, `issue_sla`, `worklogs`, `import_jobs`) are referenced by name and PK only. Interview patch P04 (Nov 17, `96-interview-patches.md`: S1 security-level dashboards, documents internal-only, filter field `security_level`, share-link exclusion, currency) is applied in sections 8.1, 9.7, 11.5, 12 (12.1-12.5, 12.10, 12.9), 13.1 and 17-18. Binding rulings applied: `99-reconciliation.md` R5, R7, R12, R18, R19-R22, S1, S2, S3, S9, S15, S16; see sections 17a (resolved requests), 17b (registry contributions), 17c (user reference columns).

| # | Decision | Source |
|---|---|---|
| 1 | Projects: **category-based custom statuses** (5 categories `backlog planned started completed canceled`, several admin-managed statuses inside each category, workspace level; batch 27, aligns with the observed Linear model, `research/linear-settings-observed.md` 3.3), health 3 values, priority 0-4 (Linear scale), project labels separate from issue labels, many teams per project | `ui/planning.md` 1, R3.3 |
| 2 | **Initiatives are built (batch 27, owner decision Nov 24; tier GA, counted):** table `initiatives` (5.13) + `initiative_updates` (5.14) + the project link (`initiative_projects` 5.16 since Dec 3 2026; `projects` has no `initiative_id` column in production at all, owner-approved Dec 3 2026, W1B7-O6); **amended Dec 2 2026 (owner-approved Dec 2 2026, W1B7-O1): initiatives allow multiple parents** (sub-initiatives, up to five levels, cycle-safe, tenant-scoped, visibility-filtered rollups) through table `initiative_relations` (5.15); the earlier flat, one-level shape is superseded; **amended Dec 3 2026 (owner-approved Dec 3 2026, W1B7-Q1): a project may belong to several initiatives** through table `initiative_projects` (5.16), never to an initiative and one of its ancestors or descendants; off by default through setting `planning.initiatives_enabled` | ADR-015 section 13, `ui/planning.md` 4a |
| 3 | Progress by issue count or estimate (setting); counters denormalised on project/milestone/cycle, maintained by an outbox consumer, reconciled hourly; burn-up from daily `project_snapshots` | `ui/planning.md` 1, 15-performance-budget |
| 4 | Cycles per team: auto-create N ahead, auto-rollover, cooldown, capacity, review notes as a document, 24 h undo of completion | R6.2, `ui/planning.md` 2 |
| 5 | Versions (Jira "affects/fix") and Releases (publication artefact with notes) are two tables: `versions` is the plannable entity, `releases` is 0..1 per version | R1.6, `ui/planning.md` 4 |
| 6 | All token links (view share, dashboard share, TV, roadmap share, release notes, document) live in ONE table `share_links`: hashed token, expiry, revoked, optional customer-org restriction. Link principal is always `member_type='guest'` (never internal): see D-plan-7 resolution in 14.1 | R10.3, `ui/planning.md` 3, `views-search-home.md` 1 |
| 7 | Filter AST is the single canonical filter for saved views, roadmap, dashboards, subscriptions; same JSON as `12-api-conventions.md` section 5 | R5.5 |
| 8 | Analytics = Postgres rollups behind an `Analytics` interface; rollups fed from outbox topic `analytics` and the append-only `issue_events` | R10.4 |
| 9 | Documents are the ONLY collaborative (Yjs) content; storage = raw update log (`doc_updates`, monthly partitions) + compaction snapshots; ProseMirror JSON is derived from the Yjs state by the compactor and used for search/versions | ADR-007, `knowledge-docs.md` 2 |
| 10 | KB public site is served from a separate edge origin; reads use the narrow DB role `draqen_public` (views + RLS policy, no table grants) and pre-tenant resolution through `auth.*` SECURITY DEFINER functions owned by 01's `draqen_auth`, never a tenant GUC supplied by the client | `knowledge-docs.md` 1, 01 section 4.5 |
| 11 | Limits: 30 widgets per dashboard, 50 dashboards per user, max 25 concurrent editors per doc, idle room 5 min | `dashboards.md` 6, `knowledge-docs.md` 5 (proposals adopted) |
| 12 | Customer-visible views, projects, versions, roadmap items and KB audiences obey ADR-008: predicates appended server-side and cannot be removed | R8.3, ADR-008 |
| 13 | `saved_views.entity_type` is singular (`issue`,`project`,`customer`, and `initiative` since Dec 3 2026), matching `catalogs/events.md` `view.created`; 05's `customers` spelling in its request R-7 is read as `customer` | catalogs/events 3.12, resolved request 05/R-7 |
| 14 | Domain history (Activity tabs of projects, cycles, releases, documents, KB, views, dashboards) lives in ONE partitioned table `planning_events`; the catalogue's per-entity store names (`project_events`, `cycle_events`, `release_events`, `doc_events`, `kb_events`, `view_events`, `dashboard_events`, `report_runs`) are filters of it (`entity_kind`) | catalogs/events 3.8-3.12, D-plan-9 |
| 16 | S1 dashboards: every rollup family carries `security_level_id` (NIL = unrestricted); every Analytics result returns `visible_count` and a separate scalar `hidden_count`, never a breakdown of hidden rows; setting `security.show_hidden_counts` | P04.1, `features/S1-issue-security-levels.md` 4 |
| 17 | Documents are internal only in v1: no customer share targets (`documents.visibility` is `internal`, no customer-org link restriction); the KB is the customer content channel (audiences per org/tier through `kb_audience_scopes`, confirmed) | P04.2, D-plan-5, D-plan-6 |
| 18 | Share links, roadmap shares and release notes never expose restricted issues (no `include_restricted` exists for links); rows are excluded by the predicate and counted only on internal surfaces | P04.3 |
| 19 | Money rollups (`demand_revenue_cents`, customer revenue widgets) use the workspace currency (`customers.currency`) converted with the admin rate table (`customers.fx_rates`) | P04.5 |
| 20 | **A project may belong to several initiatives (owner-approved Dec 3 2026, W1B7-Q1, adopt):** join table `initiative_projects` (5.16), unique `(initiative_id, project_id)`, composite tenant FKs; a project is never linked to an initiative and also to one of its ancestors or descendants (service under the `initiative_relations` advisory lock, deferred trigger backstop, re-checked when `initiative_relations` changes); rollups are DISTINCT project sets per initiative; there is **no** `projects.initiative_id` column: the join table is the only storage, created by one migration with no backfill, no dual-write, no read-only phase and no contract migration (owner-approved Dec 3 2026, W1B7-O6; no initiative data exists before the first release) | ADR-015 13.6, `review/linear-menu-audit/LINEAR-INITIATIVES-OBSERVED.md` |
| 21 | **Initiative parity, first release (owner-approved Dec 3 2026: W1B7-O7 the decision to include these, W1B7-P8 the status names; the label mechanism was decided by the assistant on the owner's delegation, W1B7-P9, confirmed by the owner Dec 3 2026 (batch 39)):** `initiatives.status` is the single-choice set `proposed, planned, active, completed, canceled`, default `planned` (owner-approved; replaces `planned, started, completed, canceled`), `initiatives.priority` (0 none, 1 urgent, 2 high, 3 medium, 4 low), initiative labels (ONE shared label set: the rows of `project_labels` 5.4 get a column `applies_to text[]` (`project`, `initiative`), plus ONE new join table `initiative_label_assignments` 5.17: a new table is unavoidable for referential integrity, counted: 378 to 379; no further table), saved views of initiatives (reuse `saved_views`, `entity_type` gains `initiative`; built-in tabs Active, Planned, All plus custom views; no new table). **After the first release:** lead team (`initiatives.lead_team_id`, single team FK) and private or team-visibility initiatives (`initiatives.visibility`), owner-approved in principle Dec 3 2026 (W1B7-O8), described in 5.13, need visibility and security tests; REQUIRED parity items scheduled after the first release, proposals awaiting owner for timing and shape (W1B7-O9): label groups (`project_labels.parent_id`), initiative id `I-n` (`initiatives.number` plus a per-workspace counter), initiative resources (`project_resources.initiative_id`); none adds a table | ADR-015 13.8, `review/linear-menu-audit/LINEAR-INITIATIVES-OBSERVED.md`, F10 4.1 |
| 22 | **Issue labels attached to an initiative (OWNER-ADOPTED Dec 3 2026, batch 39, answering batch 38; scheduled AFTER the first release; table `initiative_issue_labels` 5.18, +1 table: 379 to 380):** the owner wishes that an ordinary issue label (`labels`, `02` 3.8; NOT an initiative label) can be attached to ONE initiative so that the issues carrying it roll into the initiative's progress. One link row, unique `(workspace_id, label_id)`, composite tenant FKs to `initiatives` and `labels`, RLS, guard trigger, 20 per initiative. The rollup is computed (`issues(X) = issues of projects(X) UNION issues carrying an attached label`, DISTINCT, viewer-computed); no issue row is moved, copied or rewritten, and detach is instant. Atoms and events unchanged (attach and detach ride `initiative.updated`). Column list and reasons: 5.18, ADR-015 13.10; API F10 4.3 and 4.4; units U-F10-81 to U-F10-91 (after the first release) | ADR-015 13.10, F10 4.3 |
| 15 | All user references are composite FKs `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)` (01 3.9 has that unique; rows are never hard-deleted), written below as "FK users" | R21, 02 convention |

## 2. ERD

```mermaid
erDiagram
  projects ||--o{ milestones : has
  projects ||--o{ project_teams : spans
  projects ||--o{ project_members : has
  projects ||--o{ project_updates : posts
  projects ||--o{ project_dependencies : blocks
  initiatives ||--o{ initiative_relations : parent_of
  initiatives ||--o{ initiative_relations : child_of
  initiatives ||--o{ initiative_projects : groups
  initiatives ||--o{ initiative_label_assignments : tagged
  project_labels ||--o{ initiative_label_assignments : applied_to
  initiatives ||--o{ initiative_issue_labels : rolls_up
  labels ||--o| initiative_issue_labels : attached_to
  projects ||--o{ initiative_projects : grouped_by
  projects ||--o{ project_resources : links
  projects ||--o{ project_snapshots : daily
  projects }o--o{ project_labels : tagged
  project_templates ||--o{ projects : seeds
  teams ||--o{ cycles : runs
  cycles ||--o{ cycle_snapshots : daily
  cycles ||--o{ member_capacity : capacity
  cycles ||--o{ cycle_completions : completed_by_id
  cycle_completions ||--o{ cycle_completion_items : moved
  cycles }o--o| documents : review_note
  versions ||--o| releases : published_as
  versions ||--o{ issue_versions : tagged
  issues ||--o{ issue_versions : affects_fix
  saved_views ||--o{ saved_view_versions : history
  saved_views ||--o{ saved_view_shares : shared
  saved_views ||--o{ saved_view_subscriptions : watched
  saved_view_subscriptions ||--o{ saved_view_subscription_seen : seen
  saved_views ||--o{ saved_view_pins : pinned
  saved_views ||--o{ saved_view_user_state : personal_display
  saved_views ||--o{ share_links : link
  dashboards ||--o{ dashboard_widgets : has
  dashboards ||--o{ dashboard_shares : shared
  dashboards ||--o{ dashboard_schedules : scheduled
  dashboard_schedules ||--o{ dashboard_schedule_runs : runs
  dashboards ||--o{ share_links : link_tv
  dashboards ||--o{ dashboard_role_templates : templated
  documents ||--o{ documents : children
  documents ||--o{ document_versions : history
  documents ||--o{ document_comments : threads
  documents ||--o{ document_links : outlinks
  documents ||--o{ doc_updates : yjs_log
  documents ||--o{ doc_snapshots : compacted
  documents ||--|| doc_rooms : room
  doc_rooms ||--o{ collab_connections : connections
  kb_sites ||--o{ kb_categories : has
  kb_categories ||--o{ kb_articles : contains
  kb_translation_groups ||--o{ kb_articles : translations
  kb_articles ||--o{ kb_article_versions : history
  kb_articles ||--o{ kb_feedback : feedback
  kb_articles ||--o{ kb_article_stats_daily : stats
  kb_articles ||--o{ kb_audience_scopes : restricted
```

## 3. Shorthand used in every table block (all are real columns; written once to save space)

| Tag | Columns added to the table |
|---|---|
| `[std]` | `id uuid not null` PK (UUIDv7 app-side, default `uuidv7()` when available); `workspace_id uuid not null`; `created_at timestamptz not null default now()`; `updated_at timestamptz not null default now()` (trigger `set_updated_at`); `unique (workspace_id, id)`; FK `workspace_id -> workspaces(id)`; RLS standard (below). |
| `[actor]` | `created_by_type text not null default 'user' check (created_by_type in ('user','app','system','rule'))`, `created_by_id uuid null` (FK `(workspace_id, created_by_id) -> workspace_members(workspace_id,user_id)` when type=`user`; enforced by service for `app`/`rule`). |
| `[ver]` | `version int not null default 1` (incremented in the UPDATE; API `expected_version`/`If-Match`). |
| `[soft]` | `archived_at timestamptz null`, `deleted_at timestamptz null`. Default list queries add `archived_at is null and deleted_at is null`; partial indexes below carry that predicate. Hard purge by retention job after 30 days in trash. |
| `[origin]` | `origin text not null default 'native' check (origin in ('native','imported','synced'))`, `origin_source text null`, `import_job_id uuid null` (FK `(workspace_id, import_job_id) -> import_jobs`). External id/url live in `external_refs`. |

Standard RLS (every tenant table in this file unless stated):
```sql
ALTER TABLE t ENABLE ROW LEVEL SECURITY; ALTER TABLE t FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON t TO draqen_app
  USING      (workspace_id = current_setting('app.workspace_id')::uuid)
  WITH CHECK (workspace_id = current_setting('app.workspace_id')::uuid);
```
`current_setting('app.workspace_id')` is called WITHOUT the `missing_ok` flag on purpose: a missing GUC raises an error instead of returning NULL (fail closed). It is set with `SET LOCAL` at transaction start by `app.set_context(...)` (01 section 3.0) from the verified token, never from request input. Request GUCs per R22: `app.workspace_id`, `app.user_id`, `app.member_type`, `app.actor_type` (the only spelling, S16; any `actor_kind` remnant is a bug). Roles: `draqen_app` (tenant, RLS enforced), `draqen_auth` (01; BYPASSRLS, `auth.*` functions only), `draqen_system` (06; cross-tenant claim functions for schedulers), `draqen_reporting` (S2; created by 06 migration `0001`, BI views over the `reporting` schema), plus two roles owned here without BYPASSRLS: `draqen_rollup` (sole writer of rollup tables, tenant policy applies, GUC set per batch) and `draqen_public` (KB public site, section 14.1).

Composite-FK convention: "FK users" / `user_id` / `lead_id` etc. means `(workspace_id, <col>) -> workspace_members(workspace_id, user_id)` (01 3.9). Every `x_id` FK to a tenant table is `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`. In blocks below, "FK x_id -> x" means exactly that composite form. Polymorphic references (`target_type`+`target_id`) have no FK; integrity is by service plus a cleanup consumer on `<entity>.deleted` events.

Sentinel for "no value" in rollup dimensions: `NIL = '00000000-0000-0000-0000-000000000000'::uuid` (no FK; keeps the dimension in the PK).

## 4. Settings keys this domain consumes (registry-driven `settings` table of `03-workflow-fields-config.md`, R4; the keys below are owned by this domain and registered into 03's `setting_defs` by request, inheritance workspace -> team where `team` is declared)

`cycles.enabled`, `cycles.start_weekday`, `cycles.length_days`, `cycles.cooldown_days`, `cycles.auto_create_ahead` (default 2), `cycles.auto_rollover` (default true), `cycles.capacity_enabled`, `cycles.unit` (`points|hours|issues`), `projects.progress_basis` (`issue_count|estimate`), `planning.initiatives_enabled` (workspace, default false), `planning.project_update_schedule` and `planning.initiative_update_schedule` (workspace, jsonb `{"cadence":"none|weekly|biweekly|monthly","weekday":1}`, default none = "no expectation for updates"), `planning.updates_slack_route_id` (workspace, nullable `channel_routes` id, posts project and initiative updates), `pulse.enabled` and `pulse.default_schedule` (workspace, later, F17), `pulse.schedule` (user preference, later), `projects.auto_health_suggest`, `projects.update_reminder_cadence_days` (null = off), `docs.collab.max_editors` (25), `docs.collab.idle_timeout_s` (300), lock mode (S2b): `docs.lock.heartbeat_s` (30, 10..60), `docs.lock.ttl_s` (90, 30..300), `docs.lock.request_timeout_s` (60, 15..300), `docs.lock.takeover_on_timeout` (`grant`), `docs.lock.draft_interval_s` (5, 2..60), `docs.lock.draft_max_kb` (256, 64..5120), `docs.lock.ui_warn_s` (20, 10..60), `docs.poll.interval_s` (5, 1..60), `share.default_expiry_days` (30), `share.max_expiry_days` (365), `share.allow_public_snapshot`, `dashboards.max_widgets` (30), `dashboards.max_per_user` (50), `analytics.today_refresh_s` (300), `kb.public_enabled`, `kb.default_language`, `kb.review_due_days` (180), `kb.log_ticket_titles` (default false; keep the typed title in `kb_deflections.query_text`). F-doc additions (registered into 03 by the F-docs' requests): `cycles.default_rollover_action` (`rollover|backlog|keep`, default `rollover`, workspace+team, F11), `cycles.list_page_cap` and `releases.list_page_cap` (int, default 100, 1..250, workspace, F11 list page cap), `docs.collab.enabled` (true), `docs.collab.mode` (`yjs|lock`, default `yjs`), `docs.collab.max_viewers` (100), `docs.collab.client_idle_s` (300), `docs.versions.auto_interval_min` (30), `docs.export.include_comments` (true) (F12), `kb.require_review`, `kb.insert_excerpt_max_blocks`, `kb.deflection_enabled`, `kb.search_log_enabled` (F13), `dashboards.min_refresh_s` (30), `dashboards.link_min_refresh_s` (60), `reports.allow_external_emails` (false), `reports.max_recipients` (50), `bi.expose_user_names` (false), `bi.max_credentials` (5) (F23); all workspace scope unless stated.

Settings owned by 03 and **read** here (P03.3): `security.show_hidden_counts` (workspace, default false at launch, R2-S11; 12.10), `security.admins_see_all` (workspace, default true; used only through 01's visibility function), `customers.currency` and `customers.fx_rates` (workspace; 12.10 currency rule).

## 5. Tables: projects

### 5.1 `projects`
**Tier:** launch

Purpose: a project (cross-team deliverable) with status, health, dates, lead.

| Column | Type | Null / default | Notes |
|---|---|---|---|
| [std] [soft] [ver] [origin] [actor] | | | |
| name | text | not null | 1-200 chars |
| slug | text | not null | URL `/projects/:slug`; lowercase `[a-z0-9-]`, 3-80; unique per workspace |
| summary | text | null | <= 255 chars, list subtitle |
| description_json | jsonb | null | ADR-007 `{schema:1, doc:{...}}` |
| description_text | text | null | derived by server in same tx |
| status_id | uuid | not null | FK `project_statuses` (5.12): the workspace-level custom status chosen for the project (batch 27: replaces the fixed six-value `status`). Default = the status flagged `is_default` |
| status_category | text | not null default `'backlog'` | check in (`backlog`,`planned`,`started`,`completed`,`canceled`); denormalised from `project_statuses.category` by the status change path (service, same tx); this column is what filters, counters, roadmap and `started_at/completed_at/canceled_at` use. Old `paused` is now a custom status inside `started` (5.12 seed) |
| converted_from_issue_id | uuid | null | batch 33 proposal (F10-U45, after the first release): the issue this project was converted from (`Convert to > Project`); composite FK -> `issues(workspace_id,id)` ON DELETE SET NULL; the issue stays readable (archived, resolution `converted`); null for every other project |
| health | text | null | check in (`on_track`,`at_risk`,`off_track`); null = no update yet |
| health_source | text | not null default `'manual'` | check in (`manual`,`auto_suggested`); auto only fills when `projects.auto_health_suggest` and no manual update in 14 d |
| priority | smallint | not null default 0 | check 0..4 (0 none, 1 urgent ... 4 low) |
| priority_sort | smallint | generated always as `(case when priority=0 then 5 else priority end)` stored | None sorts last (matches issue list) |
| lead_id | uuid | null | FK users (`workspace_members`) |
| start_date, target_date | date | null | check `target_date >= start_date` when both set |
| started_at, completed_at, canceled_at | timestamptz | null | set by status change |
| icon, color | text | null | |
| sort_key | text collate "C" | not null | manual order in lists/sidebar |
| template_id | uuid | null | FK project_templates (informational) |
| visibility | text | not null default `'internal'` | check in (`internal`,`customer_visible`); only `customer_visible` projects can appear on customer-restricted roadmap shares / customer shell |
| custom | jsonb | not null default `'{}'` | ACTIVE (D-plan-8, accepted by 03: `custom_field_defs.entity_type in ('issue','project')`): custom field values for entity "project", **keyed by `custom_field_defs.id`** (same rule and value shapes as `issues.custom`; the API maps `<field_key>` to id, F10). Filter key `custom_fields.<key>` for projects is enabled; GIN `jsonb_path_ops` index below |
| progress_basis | text | null | null = inherit setting; check in (`issue_count`,`estimate`) |
| scope_count, started_count, completed_count, canceled_count | int | not null default 0 | counters (issues in project, excluding canceled from scope per `scope_count` definition = total non-canceled) |
| scope_estimate, completed_estimate | numeric(12,2) | not null default 0 | |
| progress_pct | numeric(5,2) | not null default 0 | check 0..100; derived from counters + basis |
| progress_updated_at | timestamptz | null | last consumer/reconcile write |
| restricted_count | int | not null default 0 | issues in scope that carry a security level (consumer-maintained, 12.10, D-plan-13; F10 R-F10-1) |
| latest_update_id | uuid | null | FK project_updates (denorm for list rows) |
| latest_update_at | timestamptz | null | |
| search | tsvector | generated always as `to_tsvector('simple', coalesce(name,'')||' '||coalesce(summary,'')||' '||coalesce(description_text,''))` stored | |

Constraints: PK(id); unique(workspace_id,id); `unique (workspace_id, lower(slug))`; unique(workspace_id, lower(name)) where `deleted_at is null` (partial). FK lead, template.
FK:
- `(workspace_id, converted_from_issue_id) -> issues(workspace_id, id)` ON DELETE SET NULL (batch 33)

Indexes (query served):
- `(workspace_id, sort_key, id) where archived_at is null and deleted_at is null` : projects list default order and sidebar.
- `(workspace_id, status_category, status_id, sort_key, id) where archived_at is null and deleted_at is null` : group by status or category (list grouping).
- `(workspace_id, lead_id, status_category, id) where archived_at is null and deleted_at is null` : group/filter by lead; "my projects".
- `(workspace_id, health, id) where archived_at is null and deleted_at is null` : group by health.
- `(workspace_id, priority_sort, sort_key, id) where archived_at is null and deleted_at is null` : group/sort by priority.
- `(workspace_id, target_date nulls last, id) where archived_at is null and deleted_at is null` : sort by target date, roadmap range query with `start_date`.
- `(workspace_id, start_date, target_date) where archived_at is null and deleted_at is null` : roadmap window overlap.
- `(workspace_id, visibility, start_date, target_date) where archived_at is null and deleted_at is null and visibility = 'customer_visible'` : guest/customer roadmap range query (F10 R-F10-2).
- `(workspace_id, converted_from_issue_id) where converted_from_issue_id is not null` : back link from a converted issue to its project (batch 33).
- GIN `(custom jsonb_path_ops) where deleted_at is null` : filter `custom_fields.<key>` (F10 R-F10-5).
- `(workspace_id, updated_at desc, id desc)` : `order_by=updated_at` sync/keyset.
- `(workspace_id, created_at desc, id desc)` : default API order.
- GIN `search`; GIN trigram `gin_trgm_ops` on `name`; index on `template_id`, `latest_update_id`, `import_job_id`, `lead_id` (covered by the lead index).
Keyset: cursor = `(order value, id)`; every ordered index above ends in `id`.

RLS: standard. Customer reads add predicate `visibility = 'customer_visible'` plus customer visibility rules (service).
Retention: soft delete -> purge 30 d; archived kept. Completed/canceled projects stay.
Events (names from `catalogs/events.md` 3.8): `project.created`, `project.updated` (rollup; also carries team/label membership changes in `changed[]` as `team_ids`/`label_ids`), `project.status_changed`, `project.health_changed`, `project.lead_changed`, `project.dates_changed`, `project.archived`, `project.unarchived` (restore from archive), `project.deleted`, `project.restored` (undo delete), `project.progress_recomputed`. Webhook model `Project`. History rows go to `planning_events` (`entity_kind='project'`, catalogue store `project_events`).
Permissions (`catalogs/permissions.md` 2.8): `project.read`, `project.create`, `project.edit` (also gates status, health, priority and roadmap drag; `own_only` condition), `project.archive`, `project.delete`. Scopes: workspace, team, project.

JSONB `custom`: `{ "<custom_field_defs.id>": <value> }` (keyed by field id so a field rename never rewrites rows; schema version in `custom_field_defs`); example `{"3f0a9c1e-...": 12000, "b2d4...": "7c1e..."}` where the keys are the ids of the fields `budget` and `sponsor`. Deleting a field removes its key by 03's `field_change_jobs`.

### 5.2 `project_teams`
**Tier:** launch

Purpose: projects can span teams. PK(project_id, team_id). Columns: `workspace_id uuid not null`, `project_id`, `team_id`, `is_primary bool not null default false`, `added_at timestamptz not null default now()`. FK project, team. Unique partial index `(project_id) where is_primary` (one primary). Indexes: `(workspace_id, team_id, project_id)` : team page Projects tab. RLS standard. Events: none of its own; a change emits `project.updated` with `team_ids` in `changed[]`. Permission `project.edit`. Retention: with project.


**Columns of `project_teams`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| project_id | uuid | no |  | PK (part 1) |
| team_id | uuid | no |  | PK (part 2) |
| is_primary | boolean | no | false |  |
| added_at | timestamptz | no | now() |  |

PK `(project_id, team_id)`.
Partial unique `(project_id) WHERE is_primary`.
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
- `(workspace_id, team_id) -> teams(workspace_id, id)`
Indexes:
- `(workspace_id, team_id, project_id)` : team page Projects tab

### 5.3 `project_members`
**Tier:** launch

Purpose: participants for notifications and the Members list. NOT a permission source (grants are `role_assignments` scope `project`, domain 01). PK(project_id, user_id). Columns: `workspace_id`, `project_id`, `user_id`, `added_by_id uuid null`, `added_at timestamptz not null default now()`. FK project, user. Index `(workspace_id, user_id, project_id)` : "projects I am in", group by member. Events: `project.member_added`, `project.member_removed`. Permission `project.member.manage`. Role-field defaults live in `project_role_defaults` (03).


**Columns of `project_members`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| project_id | uuid | no |  | PK (part 1) |
| user_id | uuid | no |  | PK (part 2) |
| added_by_id | uuid | yes |  |  |
| added_at | timestamptz | no | now() |  |

PK `(project_id, user_id)`.
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, added_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, user_id, project_id)` : "projects I am in", group by member

### 5.4 `project_labels` and `project_label_assignments`
**Tier:** GA

`project_labels` [std] (the one shared label set of projects and initiatives, called planning labels in prose; the table name is unchanged so no rename migration is needed): `name text not null`, `color text not null default '#888888'`, `applies_to text[] not null default '{project}'` check (`applies_to <@ array['project','initiative']::text[] and cardinality(applies_to) >= 1`), `description text null`, `sort_key text collate "C" not null`, `archived_at timestamptz null`. Unique `(workspace_id, lower(name)) where archived_at is null`. Index `(workspace_id, sort_key)`.
`project_label_assignments`: PK(project_id, label_id); `workspace_id`, `project_id`, `label_id` (FKs), `added_at`. Indexes `(workspace_id, label_id, project_id)` : filter `labels` in project list/roadmap.
Since Dec 3 2026 (decided by the assistant on the owner's delegation, W1B7-P9; confirmed by the owner Dec 3 2026 (batch 39)) the same rows can also be applied to initiatives through `initiative_label_assignments` (5.17); the label is not copied. `applies_to` says where a row may be used: Settings > Projects > Labels lists rows containing `project`, Settings > Initiative labels lists rows containing `initiative`, a row may hold both, and an admin can make a label initiative-only (Linear's separate sets reproduced without a second table). A new label defaults to the scope of the page that creates it. The service rejects an assignment of a label whose scope lacks the kind (`422 label_not_found`) and refuses removing a scope that still has assignments (`409 label_scope_in_use`); an insert guard trigger on both assignment tables is the database backstop. After the first release (REQUIRED parity under D-B, proposal awaiting owner, W1B7-O9): label groups as `parent_id uuid null` self composite FK on this table, one level only, a child's `applies_to` a subset of its group's. RLS standard. Events: `project_label.created|updated|deleted` (addenda 04-events); assignment changes ride `project.updated` (`label_ids` in `changed[]`). Permissions: `project.label.manage` (addenda 04-permissions; labels admin), `project.edit` (assign).


`project_labels` [no-std]:

**Columns of `project_labels`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| name | text | no |  |  |
| color | text | no | '#888888' |  |
| applies_to | text[] | no | '{project}' | check, subset of `project`, `initiative`, at least one; existing rows are backfilled to `{project}` (W1B7-P9) |
| description | text | yes |  |  |
| sort_key | text | no |  | collate "C" |
| archived_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Partial unique `(workspace_id, lower(name)) WHERE archived_at is null` (one namespace for both scopes: a project label and an initiative label cannot share a name unless they are the same row).
Check: `applies_to <@ array['project','initiative']::text[] and cardinality(applies_to) >= 1`.
Indexes:
- `(workspace_id, sort_key)`

`project_label_assignments` [no-std]:

**Columns of `project_label_assignments`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| project_id | uuid | no |  | PK (part 1) |
| label_id | uuid | no |  | PK (part 2) |
| added_at | timestamptz | no | now() | (default assumed) |

PK `(project_id, label_id)`.
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
- `(workspace_id, label_id) -> project_labels(workspace_id, id)` ON DELETE CASCADE
Indexes:
- `(workspace_id, label_id, project_id)` : filter `labels` in project list/roadmap

### 5.5 `project_updates`
**Tier:** launch

Purpose: status posts. [std] [actor] columns: `project_id` FK; `author_id uuid not null` FK users; `health text not null` check (`on_track`,`at_risk`,`off_track`); `body_json jsonb not null`, `body_text text not null`; `scope_snapshot jsonb not null default '{}'`; `is_system bool not null default false` (reminder/auto-health); `edited_at timestamptz null`; `deleted_at timestamptz null`; `search tsvector generated (simple, body_text)`.
Indexes: `(workspace_id, project_id, created_at desc, id desc) where deleted_at is null` : Updates feed keyset; `(workspace_id, author_id, created_at desc)`; GIN search; `(workspace_id, project_id, is_system, created_at desc) where deleted_at is null` : reminder rule probe "last human update" (F10 R-F10-3). Trigger/service: after insert set `projects.health`, `latest_update_id`, `latest_update_at` in same tx.
JSONB `scope_snapshot` v1: `{"v":1,"scope_count":84,"completed_count":31,"progress_pct":36.9,"target_date":"2026-12-15","suggested_health":"at_risk"}`.
RLS standard. Retention: soft delete 30 d purge. Events: `project_update.created`, `project_update.updated`, `project_update.deleted` (webhook `ProjectUpdate`; notification type `project_update` to members, lead and subscribers, `mention` for new mentions). Permissions: `project.update.post` (create; `own_only` also covers editing own), `project.update.manage` (addenda 04-permissions: edit/delete others' updates). Mentions go to 02's `mentions` with `entity_type='project_update'` (R20).


**Columns of `project_updates`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| project_id | uuid | no |  | (assumed: nullability) |
| author_id | uuid | no |  |  |
| health | text | no |  |  |
| body_json | jsonb | no |  |  |
| body_text | text | no |  |  |
| scope_snapshot | jsonb | no | '{}' |  |
| is_system | boolean | no | false |  |
| edited_at | timestamptz | yes |  |  |
| deleted_at | timestamptz | yes |  |  |
| search | tsvector | yes |  | generated (simple, body_text) (assumed: nullability) |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, author_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, project_id) -> projects(workspace_id, id)`
Indexes:
- GIN `(search)` : full-text search over update bodies
- `(workspace_id, project_id, created_at desc, id desc) WHERE deleted_at is null` : Updates feed keyset
- `(workspace_id, author_id, created_at desc)`
- `(workspace_id, project_id, is_system, created_at desc) WHERE deleted_at is null`

### 5.6 `project_dependencies`
**Tier:** GA

Purpose: blocker -> blocked edges shown on roadmap. [std] [actor]. Columns: `blocker_project_id`, `blocked_project_id` (FKs projects), `anchor_blocker text not null default 'end'` and `anchor_blocked text not null default 'start'` (check in (`start`,`end`)). Check `blocker_project_id <> blocked_project_id`; unique(blocker_project_id, blocked_project_id). Deferred constraint trigger `project_dependency_acyclic` rejects cycles (recursive CTE, depth limit 50). Indexes: `(workspace_id, blocked_project_id)`, `(workspace_id, blocker_project_id)` : both directions for detail Dependencies tab and roadmap arrows. Date-conflict warning computed at read time (blocker.target_date > blocked.start_date). Events: `project.dependency_added`, `project.dependency_removed` (payload `project_id`, `other_project_id`, `type`; one event per direction viewed from the blocker). Permission `project.dependency.manage` (entitlement `projects_adv`).


**Columns of `project_dependencies`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| blocker_project_id | uuid | no |  | (assumed: nullability) |
| blocked_project_id | uuid | no |  | (assumed: nullability) |
| anchor_blocker | text | no | 'end' |  |
| anchor_blocked | text | no | 'start' |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(blocker_project_id, blocked_project_id)`.
FK:
- `(workspace_id, blocker_project_id) -> projects(workspace_id, id)`
- `(workspace_id, blocked_project_id) -> projects(workspace_id, id)`
Check: `blocker_project_id <> blocked_project_id`; `anchor_blocker IN ('start','end')`; `anchor_blocked IN ('start','end')`.
Indexes:
- `(workspace_id, blocked_project_id)`
- `(workspace_id, blocker_project_id)`

### 5.7 `project_resources`
**Tier:** GA

[std] [actor]; `project_id` FK; `kind text not null check (kind in ('link','file'))`; `title text not null`; `url text null` (https only, <= 2048); `file_id uuid null` FK files; check `(kind='link' and url is not null and file_id is null) or (kind='file' and file_id is not null)`; `sort_key text collate "C" not null`. Index `(workspace_id, project_id, sort_key, id)`. `file_id` FK `files` (02; purpose `project_resource`, R20). After the first release (REQUIRED parity under D-B, proposal awaiting owner, W1B7-O9) the same rows also serve initiatives: `initiative_id uuid null` FK `initiatives` is added, `project_id` becomes nullable and a check requires exactly one of the two (F10 RULE-81); no new table. Events: `project.resource_added`, `project.resource_removed`. Permission `project.resource.manage`.


**Columns of `project_resources`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| kind | text | no |  | check (kind in ('link','file')) |
| title | text | no |  |  |
| url | text | yes |  |  |
| file_id | uuid | yes |  |  |
| sort_key | text | no |  | collate "C" |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |
| project_id | uuid | no |  | FK projects |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, file_id) -> files(workspace_id, id)`
- `(workspace_id, project_id) -> projects(workspace_id, id)` ON DELETE CASCADE
Check: `(kind='link' and url is not null and file_id is null) or (kind='file' and file_id is not null)`.
Indexes:
- `(workspace_id, project_id, sort_key, id)`

### 5.8 `project_templates`
**Tier:** GA

[std] [actor] [soft] [ver]: `name text not null`, `description text null`, `team_id uuid null` (FK teams; null = workspace-wide), `definition jsonb not null`, `definition_schema_version smallint not null default 1`, `is_default bool not null default false`, `sort_key`. Unique `(workspace_id, lower(name)) where deleted_at is null`; partial unique `(workspace_id, coalesce(team_id, NIL)) where is_default`. Index `(workspace_id, team_id, sort_key)`.
JSONB `definition` v1 (JSON Schema in `contract/schemas/project-template.v1.json`):
```json
{"v":1,
 "project":{"status":"planned","priority":3,"summary":"","description_json":null,"label_names":["Customer"],"visibility":"internal"},
 "milestones":[{"name":"Design","offset_days":14},{"name":"Beta","offset_days":60}],
 "issues":[{"title":"Kickoff","issue_type_key":"task","milestone":"Design","labels":[],"estimate":2}],
 "role_defaults":[{"field_key":"dev_lead","user_ids":[]}],
 "documents":[{"template_key":"spec","title":"Spec"}],
 "update_reminder":{"enabled":false,"cadence_days":14}}
```
Applying a template is a one-time copy (like blueprints). The reminder is created as a disabled automation rule (domain 06), decision `ui/planning.md` 6.3. Events: `project_template.created|updated|deleted` (addenda 04-events). Permission `project.template.manage` (entitlement `projects_adv`).


**Columns of `project_templates`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| name | text | no |  |  |
| description | text | yes |  |  |
| team_id | uuid | yes |  |  |
| definition | jsonb | no |  |  |
| definition_schema_version | smallint | no | 1 |  |
| is_default | boolean | no | false |  |
| sort_key | text | no |  | collate "C" |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Partial unique `(workspace_id, lower(name)) WHERE deleted_at is null`.
Partial unique `(workspace_id, coalesce(team_id, NIL)) WHERE is_default`.
FK:
- `(workspace_id, team_id) -> teams(workspace_id, id)`
Indexes:
- `(workspace_id, team_id, sort_key)`

### 5.9 `project_subscribers`
**Tier:** GA

PK(project_id, user_id); `workspace_id`, `project_id`, `user_id`, `source text not null default 'manual' check (source in ('manual','member','lead','mention','auto'))`, `created_at`. Index `(workspace_id, user_id)`. Used for update notifications. Events: none (private preference; same treatment as `issue_subscribers` without events at project level).


**Columns of `project_subscribers`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| project_id | uuid | no |  | PK (part 1) |
| user_id | uuid | no |  | PK (part 2) |
| source | text | no | 'manual' | check (source in ('manual','member','lead','mention','auto')) |
| created_at | timestamptz | no | now() |  |

PK `(project_id, user_id)`.
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, user_id)` : Used for update notifications

### 5.10 `project_snapshots`
**Tier:** GA

Purpose: daily rows for burn-up (scope line + completed) and target-date marker. PK(project_id, snapshot_date, security_level_id) (S1: one row per level present that day, `security_level_id uuid not null default NIL`, no FK; burn-up for a viewer sums NIL plus the levels they may see, 12.10). Columns: `workspace_id`, `project_id`, `snapshot_date date`, `security_level_id`, `scope_count int`, `started_count int`, `completed_count int`, `canceled_count int not null default 0` (scope removed, F10 R-F10-4), `scope_estimate numeric(12,2)`, `completed_estimate numeric(12,2)`, `target_date date null`, `created_at`. Written by the nightly rollup job per workspace timezone (also on-demand row for today, not stored). Index = PK. Retention: keep while project not archived + 2 years; no partitioning (<= 365 rows per active project/yr). Events: none (internal; the catalogue's `project.progress_recomputed` is emitted by the counters consumer, not by this job). Read through `/v1/projects/{id}/graph`.


**Columns of `project_snapshots`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| security_level_id | uuid | no | '00000000-0000-0000-0000-000000000000' | PK (part 3); NIL = unrestricted (S1) |
| project_id | uuid | no |  | PK (part 1) |
| snapshot_date | date | no |  | PK (part 2); workspace-timezone day |
| scope_count | int | no | 0 | (default assumed) |
| started_count | int | no | 0 | (default assumed) |
| completed_count | int | no | 0 | (default assumed) |
| canceled_count | int | no | 0 |  |
| scope_estimate | numeric(12,2) | no | 0 | (default assumed) |
| completed_estimate | numeric(12,2) | no | 0 | (default assumed) |
| target_date | date | yes |  |  |
| created_at | timestamptz | no | now() |  |

PK `(project_id, snapshot_date, security_level_id)`.
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
No FK (by design): `security_level_id` is `NIL` (all-zero uuid) for unrestricted rows, so it is not a real FK (S1); dimension ids of a rollup row survive deletion of the project/level.

### 5.11 `milestones`
**Tier:** launch

[std] [soft] [actor]: `project_id` FK; `name text not null` (unique per project, case-insensitive, where not deleted); `description_text text null`; `target_date date null`; `sort_key text collate "C" not null`; counters `scope_count`, `completed_count int not null default 0`, `scope_estimate`, `completed_estimate numeric(12,2) not null default 0`, `progress_pct numeric(5,2) not null default 0`, `restricted_count int not null default 0` (12.10); `completed_at timestamptz null` (set when counters complete, cleared if reopened). Indexes: `(workspace_id, project_id, sort_key, id) where deleted_at is null`; `(workspace_id, target_date) where deleted_at is null and completed_at is null` : roadmap milestone markers and "due soon". `issues.milestone_id` FK to this table (owned by 02; composite FK `(workspace_id, milestone_id)`); service ensures issue.project_id = milestone.project_id.
Events: `milestone.created`, `milestone.updated`, `milestone.deleted`, `milestone.reached` (addenda 04-events). Permission `milestone.manage`.


**Columns of `milestones`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| project_id | uuid | no |  | (assumed: nullability) |
| name | text | no |  |  |
| description_text | text | yes |  |  |
| target_date | date | yes |  |  |
| sort_key | text | no |  | collate "C" |
| scope_count | int | no | 0 |  |
| completed_count | int | no | 0 |  |
| scope_estimate | numeric(12,2) | no | 0 |  |
| completed_estimate | numeric(12,2) | no | 0 |  |
| progress_pct | numeric(5,2) | no | 0 |  |
| restricted_count | int | no | 0 |  |
| completed_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, project_id) -> projects(workspace_id, id)`
Indexes:
- `(workspace_id, project_id, sort_key, id) WHERE deleted_at is null`
- `(workspace_id, target_date) WHERE deleted_at is null and completed_at is null`
- `(workspace_id, milestone_id)`

### 5.12 `project_statuses`
**Tier:** launch

Purpose: the workspace-level, admin-managed project statuses, grouped into five fixed categories; several statuses per category (batch 27; observed Linear model; owner decision Nov 24). Teams do **not** override the set in this release (Linear lets a team inherit or define its own; recorded as later). [std] [soft] [ver] [actor] [origin]

| Column | Type | Null / default | Notes |
|---|---|---|---|
| [std] [soft] [ver] [actor] [origin] | | | |
| name | text | not null | 1-60 chars; display name, editable (the terminology table renames nothing here) |
| description | text | null | <= 200 chars |
| category | text | not null | check in (`backlog`,`planned`,`started`,`completed`,`canceled`); never changes after create (moving a status between categories is a delete plus replace) |
| system_key | text | null | stable key of the seeded rows (`backlog`, `planned`, `in_progress`, `paused`, `completed`, `canceled`); used by blueprints, imports and rules; null for admin-created rows |
| color | text | not null default `'#888888'` | |
| icon | text | null | |
| sort_key | text collate "C" | not null | order inside the category |
| is_default | boolean | not null default false | the status new projects start in; exactly one active row per workspace |
| managed_by_source | text | null | non-null when an import or sync owns the row (shown "managed by <source>", not editable or deletable in the UI) |

Constraints: PK(id); unique(workspace_id,id); unique `(workspace_id, lower(name)) where archived_at is null and deleted_at is null`; unique `(workspace_id, system_key) where system_key is not null and deleted_at is null`; partial unique `(workspace_id) where is_default and archived_at is null and deleted_at is null`.
Indexes: `(workspace_id, category, sort_key, id) where archived_at is null and deleted_at is null` : admin list and pickers grouped by category.
Rules (service, F10): at least one active status in every category; a status used by projects cannot be deleted, only archived with a replacement chosen (bulk re-point, one `project.status_changed` per project); archived statuses stay on old projects and are hidden from pickers.
Seed (blueprint-independent, created with the workspace): Backlog (`backlog`, default), Planned (`planned`), In Progress (`started`, key `in_progress`), Paused (`started`, key `paused`; autopilot pick, awaiting owner), Completed (`completed`), Canceled (`canceled`).
RLS: standard. Retention: soft delete purge 30 d. Events: `project_status.created|updated|deleted` (addenda F10-events). Permissions: `project.status.manage` (workspace), read with `project.read`. Entitlement: none (every plan has the seed; adding custom statuses beyond the seed needs `projects_adv`).

### 5.13 `initiatives`
**Tier:** GA

Purpose: a workspace-level group of projects with an owner, target date, health and updates (batch 27; since Dec 2 2026 an initiative may have several parents and several children through `initiative_relations`, 5.15, owner-approved Dec 2 2026). Off by default per workspace (`planning.initiatives_enabled`). Internal only: guests and customers never see initiatives (no `visibility` column). [std] [soft] [ver] [actor] [origin]

| Column | Type | Null / default | Notes |
|---|---|---|---|
| [std] [soft] [ver] [actor] [origin] | | | |
| name | text | not null | 1-200 chars |
| slug | text | not null | URL `/initiatives/:slug`; lowercase `[a-z0-9-]`, 3-80; unique per workspace |
| summary | text | null | <= 255 chars |
| description_json | jsonb | null | ADR-007 |
| description_text | text | null | derived in the same tx |
| status | text | not null default `'planned'` | check in (`proposed`,`planned`,`active`,`completed`,`canceled`); single choice, fixed set (not customisable). **Owner-approved Dec 3 2026 (W1B7-O7 status in the first release, W1B7-P8 the names Proposed, Planned, Active, Completed, Canceled with default Planned; replaces `planned, started, completed, canceled`).** `started_at` is set when the status first becomes `active` |
| priority | smallint | not null default 0 | check 0..4 (0 none, 1 urgent, 2 high, 3 medium, 4 low; same scale as `projects.priority`); first release (owner-approved Dec 3 2026, W1B7-O7) |
| priority_sort | smallint | generated always as `(case when priority=0 then 5 else priority end)` stored | None sorts last, same as projects |
| health | text | null | check in (`on_track`,`at_risk`,`off_track`); set by the latest update; null = no update yet |
| owner_id | uuid | null | FK users (`workspace_members`) |
| start_date, target_date | date | null | check `target_date >= start_date` when both set |
| started_at, completed_at, canceled_at | timestamptz | null | set by status change |
| icon, color | text | null | |
| sort_key | text collate "C" | not null | |
| latest_update_id | uuid | null | FK initiative_updates (denorm for list rows) |
| latest_update_at | timestamptz | null | |
| search | tsvector | generated always as `to_tsvector('simple', coalesce(name,'')||' '||coalesce(summary,'')||' '||coalesce(description_text,''))` stored | |

Constraints: PK(id); unique(workspace_id,id); unique `(workspace_id, lower(slug))`; unique `(workspace_id, lower(name)) where deleted_at is null`.
Indexes: `(workspace_id, sort_key, id) where archived_at is null and deleted_at is null` : list default order; `(workspace_id, status, sort_key, id) where archived_at is null and deleted_at is null` : group by status and the Active/Planned/All tabs; `(workspace_id, priority_sort, sort_key, id) where archived_at is null and deleted_at is null` : group and sort by priority; `(workspace_id, owner_id, status, id) where archived_at is null and deleted_at is null` : group/filter by owner; `(workspace_id, target_date nulls last, id) where archived_at is null and deleted_at is null` : sort and roadmap row range; `(workspace_id, updated_at desc, id desc)` : sync and keyset; GIN `search`.
**Labels (first release; mechanism decided by the assistant on the owner's delegation Dec 3 2026, W1B7-P9, confirmed by the owner Dec 3 2026 (batch 39)):** an initiative carries zero or more labels from `project_labels` (5.4; rows whose `applies_to` contains `initiative`) through the join table `initiative_label_assignments` (5.17); no label column on `initiatives`. Label groups are required parity after the first release (`project_labels.parent_id`, 5.4). **Saved views (first release):** `saved_views.entity_type='initiative'` (9.1), system views `initiatives.active`, `initiatives.planned`, `initiatives.all` (workspace scope) are the built-in tabs; custom views are ordinary saved views.

**After the first release (owner-approved IN PRINCIPLE Dec 3 2026, W1B7-O8: "yes if simpler, clearer and secure"; not in the first migration, tagged `after` in F10; if the shape ever needs a new table the owner must reconfirm):** `lead_team_id uuid null` (composite FK `teams`; single team; the picker groups are No lead team, Contributing teams derived from the teams of the initiative's projects, and Your teams, computed client-side, display only) and `visibility text not null default 'workspace'` check in (`workspace`,`team`) with check `visibility = 'workspace' or lead_team_id is not null`. **Who can read a `team` initiative (design choice, simplest secure model):** members of the lead team, the initiative owner (`owner_id`) and holders of `initiative.edit` at workspace scope; nothing else, in particular NOT the teams of its projects. The predicate is `visibility = 'workspace' OR lead_team_id = ANY(viewer_team_ids) OR owner_id = viewer OR can(initiative.edit)`. Alternatives evaluated against simple, clear, secure: (a) lead team PLUS the teams of the initiative's projects as the visibility set: rejected, the audience would change silently whenever a project is linked or a project's teams change, so an editor of a project could widen who reads a private initiative, and the initiative visibility function would depend on link rows whose own visibility depends on initiative visibility (circular) with a far larger leak matrix; (b) an explicit `initiative_teams(initiative_id, team_id)` join table: explicit and flexible (several teams) but +1 table (380), a second admin surface and more tests, and Linear shows one lead team; not adopted, and adopting it would need the owner to reconfirm; (c) the lead team only (chosen): one FK, no new table, a stable explicit audience. Limitation: only one team (plus owner and editors) can see a private initiative. A team archive keeps `lead_team_id`; a team hard delete is refused while it leads an initiative. Private initiatives change RULE-68 into a real filter in every read path (lists, get, rollups, relations, links, sync, search, webhooks) and need visibility and security tests (U-F10-66, U-F10-68). Not evidenced yet (UNVERIFIED how Linear scopes a private initiative: no visibility property was seen on the observed plan). **Also after the first release (REQUIRED parity under D-B, proposals awaiting owner for timing and shape, W1B7-O9, no new table):** `initiatives.number bigint` (unique per workspace, per-workspace counter column like issue numbers, shown `I-n`, RULE-80) and initiative resources (`project_resources` gets nullable `initiative_id`, `project_id` becomes nullable, exactly one of them set, RULE-81).

No progress percentage and no aggregate health (ADR-015 R12): the detail page shows the projects' own progress side by side. Any count of projects is viewer-computed through the visibility function, never stored, no "N hidden".
RLS: standard. Retention: soft delete purge 30 d; deleting detaches projects (its `initiative_projects` rows are removed, 5.16, one `initiative.project_removed` event each, in a job above 250 projects). A soft-deleted initiative keeps its `initiative_relations` rows (hidden from reads, still counted by the cycle and depth walks so a restore cannot close a cycle); hard purge removes them (cascade); a child whose only parent is deleted shows as a root until the restore (W1B7-H3).
Events: `initiative.created`, `initiative.updated` (carries `project_ids` membership changes in `changed[]`), `initiative.status_changed`, `initiative.health_changed`, `initiative.owner_changed`, `initiative.archived`, `initiative.unarchived`, `initiative.deleted`, `initiative.restored` (addenda F10-events). Webhook model `Initiative`. History rows to `planning_events` (`entity_kind='initiative'`). Permissions: `initiative.read`, `initiative.create`, `initiative.edit`, `initiative.archive`, `initiative.delete` (workspace scope only, no initiative-scoped assignments; Member read, Admin manage by seed). Setting `planning.initiatives_enabled` false => pages hidden, writes `404 feature_disabled`.

### 5.14 `initiative_updates`
**Tier:** GA

Purpose: status posts of an initiative. Same model, service code, composer, reminder and Slack route as `project_updates` (5.5): one update service parameterised by entity kind; a separate table keeps each foreign key honest and each feed index small (autopilot pick; the shared model is the shape, not a polymorphic table). [std] [actor]

| Column | Type | Null / default | Notes |
|---|---|---|---|
| [std] [actor] | | | |
| initiative_id | uuid | not null | FK initiatives |
| author_id | uuid | not null | FK users |
| health | text | not null | check in (`on_track`,`at_risk`,`off_track`) |
| body_json | jsonb | not null | |
| body_text | text | not null | |
| scope_snapshot | jsonb | not null default `'{}'` | v1 `{"v":1,"project_count":6,"by_health":{"on_track":4,"at_risk":1,"off_track":0,"none":1}}` computed by the poster's visibility |
| is_system | boolean | not null default false | reminder rows |
| edited_at | timestamptz | null | |
| deleted_at | timestamptz | null | |
| search | tsvector | generated always as `to_tsvector('simple', body_text)` stored | |

Constraints: PK(id); unique(workspace_id,id).
Indexes: `(workspace_id, initiative_id, created_at desc, id desc) where deleted_at is null` : feed keyset; `(workspace_id, author_id, created_at desc)`; `(workspace_id, initiative_id, is_system, created_at desc) where deleted_at is null` : reminder probe; GIN `search`.
Service: after insert set `initiatives.health`, `latest_update_id`, `latest_update_at` in the same tx. Reminder: the owner is reminded per `planning.initiative_update_schedule`; posting goes to the Slack route `planning.updates_slack_route_id` only when the initiative has at least one non-private team project (observed Linear rule, simplified: skipped when every project is in a private team).
Events: `initiative_update.created`, `initiative_update.updated`, `initiative_update.deleted` (webhook `InitiativeUpdate`; notification type `initiative_update` to owner and subscribers, mentions through 02 `mentions` with `entity_type='initiative_update'`). Permissions: `initiative.update.post`, `initiative.update.manage`. Retention: soft delete 30 d purge.

### 5.15 `initiative_relations`
**Tier:** GA

Purpose: the sub-initiative hierarchy. One row is one parent -> child link between two initiatives of the same workspace; an initiative may have several parents and several children (a directed acyclic graph), nesting up to five levels. **Owner-approved Dec 2 2026 (W1B7-O1)**: supersedes the flat initiative shape of batch 27 (ADR-015 section 13). Linear reference (public docs and public GraphQL schema, checked Dec 2 2026): sub-initiatives "up to five levels deep", "Initiatives can have multiple parents", a parent includes the projects of its sub-initiatives; the join entity `InitiativeRelation` carries a per-parent `sortOrder`, and cycles and excessive depth are prevented. Internal only (as `initiatives`). Gated by `planning.initiatives_enabled`. [std] [actor]

**Columns of `initiative_relations`**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| parent_initiative_id | uuid | no |  | FK initiatives (5.13) |
| child_initiative_id | uuid | no |  | FK initiatives (5.13) |
| sort_key | text collate "C" | no |  | fractional index of the child among the children of this parent (not global: the same child may sit at different positions under different parents) |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column (changes on reorder) |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs, sync key).
Unique `(workspace_id, parent_initiative_id, child_initiative_id)`.
FK:
- `(workspace_id, parent_initiative_id) -> initiatives(workspace_id, id) ON DELETE CASCADE` (only the purge job hard-deletes initiatives)
- `(workspace_id, child_initiative_id) -> initiatives(workspace_id, id) ON DELETE CASCADE`
Check: `parent_initiative_id <> child_initiative_id`.
Indexes:
- `(workspace_id, parent_initiative_id, sort_key, id)` : children of a parent in order (tree, detail page, roadmap rows)
- `(workspace_id, child_initiative_id, parent_initiative_id)` : parents of a child, ancestor walk, FK support
- `(workspace_id, updated_at, id)` : sync bootstrap and delta keyset

**Invariants and where they are enforced**

| Rule | Enforced |
|---|---|
| Both initiatives are in the caller's workspace | DB (composite FKs + RLS) |
| No self link; no duplicate pair | DB (check, unique) |
| **No cycle**: the child is neither the parent nor an ancestor of the parent | service, in the same transaction, under the per-workspace advisory lock `pg_advisory_xact_lock(hashtext('initiative_relations'), hashtext(workspace_id::text))` taken before the walk (two concurrent inserts that would together close a cycle serialise and the second fails); DB backstop: deferred constraint trigger `initiative_relations_guard` (AFTER INSERT OR UPDATE OF parent_initiative_id, child_initiative_id) re-walks ancestors with a bounded recursive CTE (depth limit 10, path array) and raises `check_violation` hint `initiative_cycle` |
| **Max depth 5** (levels, a root is level 1): `levels_above(parent) + levels_below(child) <= 5`, both counts include the node itself; computed over ALL rows including soft-deleted and archived endpoints | same service transaction and the same trigger (hint `initiative_depth_exceeded`) |
| Adding a link requires both initiatives to be neither archived nor deleted (removing and reordering always work) | service (422 `initiative_not_linkable`) |
| Several parents are allowed; a diamond (two parents sharing an ancestor) is allowed | by design |
| Reads omit rows whose either endpoint the viewer cannot read, and rows with a soft-deleted endpoint | service + `authz.SQL` projection |
| The cycle and depth walks include soft-deleted and archived endpoints so that restoring an initiative can never close a cycle or exceed depth | service + trigger |
| Setting `planning.initiatives_enabled` off hides every route (`404 feature_disabled`); rows are kept | service |
| **Project-link conflict (Dec 3 2026, W1B7-Q1)**: the new edge parent A -> child B is rejected when some project is linked to an initiative in `ancestors-or-self(A)` and to one in `descendants-or-self(B)` (it would sit under an initiative and its ancestor); rejected by default; an explicit opt-in `resolve` (body object, owner-approved Dec 3 2026, W1B7-P7) lets the service delete exactly the listed overlapping links first and insert the edge in the SAME transaction under the same lock, so the deferred guard trigger sees only the final state | same service transaction and lock; trigger hint `initiative_project_conflict` |

**Service write path (`internal/planning/initiatives/relations`)**: one transaction: set the tenant context, take the advisory lock, load both initiatives `FOR SHARE`, reject (404 unknown or invisible, 404 `feature_disabled`, 409 `initiative_relation_exists`, 422 `initiative_cycle`, 422 `initiative_depth_exceeded`, 422 `initiative_not_linkable`, 422 `initiative_project_conflict` from the check of 5.16), insert with `sort_key` after the last sibling (or the requested position), write the `planning_events` rows (one per initiative viewpoint), the outbox event and the sync change in the same transaction. Removal and reorder take the same lock (reorder does not change the graph, so it only needs the row lock). A removal never deletes either initiative or any project link.

**Rollups over the hierarchy** (read path, ADR-015 13.4): `projects(X)` = the SET of distinct projects linked to X or any descendant of X, filtered by the visibility function; totals are computed over the set, never as a sum of child totals, so a project reachable through two children of X, or linked to X and to a descendant of X, counts once in X. One recursive CTE bounded at depth 5:
```sql
WITH RECURSIVE sub(id, depth) AS (
  SELECT $1::uuid, 1
  UNION
  SELECT r.child_initiative_id, sub.depth + 1
  FROM initiative_relations r JOIN sub ON r.parent_initiative_id = sub.id
  WHERE sub.depth < 5
)
SELECT DISTINCT p.id FROM sub JOIN initiative_projects ip ON ip.initiative_id = sub.id
         JOIN projects p ON p.id = ip.project_id AND p.workspace_id = ip.workspace_id
WHERE p.archived_at IS NULL AND p.deleted_at IS NULL AND <visibility predicate>
```
(`UNION`, not `UNION ALL`, and `DISTINCT` on project ids: a project counts once per initiative, never summed across children or a diamond; the join is `initiative_projects` since the owner decision of Dec 3 2026, W1B7-Q1.)

Retention: no retention of its own. A user removal hard-deletes the row (history stays in `planning_events`); rows live and die with their two initiatives (purge cascade).
Events: `initiative.parent_added`, `initiative.parent_removed` (addenda `F10b-events`); reorder is reported as `initiative.updated` on the parent with `changed[]` containing `child_order`. Webhook model `InitiativeRelation` (create, remove). History: `planning_events` rows with `entity_kind='initiative'`, written for the child and for the parent. Sync entity type `InitiativeRelation` (F26 registry, synced only while the flag is on, internal members only). Permissions: `initiative.read` to see, `initiative.relation.manage` to add, remove and reorder (workspace scope; addenda `F10b-permissions`). Entitlement `core`.

### 5.16 `initiative_projects`
**Tier:** GA

Purpose: the link between an initiative and a project. One row is one project belonging to one initiative; **a project may belong to several initiatives** and an initiative holds many projects. **Owner-approved Dec 3 2026 (W1B7-Q1, option adopt)**: the only storage of project membership; `projects` has NO `initiative_id` column in production (owner-approved Dec 3 2026, W1B7-O6, ADR-015 section 13.6). Evidence (D-B): the Linear UI picker for a project's **Initiatives** is a multi-select checklist (`review/linear-menu-audit/LINEAR-INITIATIVES-OBSERVED.md`), and Linear's public GraphQL schema documents `InitiativeToProject` with the rule "a project cannot be linked to both an initiative and one of its ancestors or descendants" (checked Dec 2 2026; the ancestor rule is not visible in the UI of a workspace without nested initiatives, so it is taken from the schema). Internal only (as `initiatives`). Gated by `planning.initiatives_enabled`. [std] [actor]

**Columns of `initiative_projects`**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| initiative_id | uuid | no |  | FK initiatives (5.13) |
| project_id | uuid | no |  | FK projects (5.1) |
| sort_key | text collate "C" | no |  | fractional index of the project among the projects of this initiative (not global: the same project may sit at different positions in different initiatives); the initiative detail Projects list and the roadmap rows under an initiative use it |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column (changes on reorder) |
| created_by_type | text | no | 'user' | standard column (`user`, `system` for the backfill, `import` for F21) |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs, sync key).
Unique `(workspace_id, initiative_id, project_id)`.
FK:
- `(workspace_id, initiative_id) -> initiatives(workspace_id, id) ON DELETE CASCADE` (only the purge job hard-deletes initiatives; a soft delete removes the links in the service, see Retention)
- `(workspace_id, project_id) -> projects(workspace_id, id) ON DELETE CASCADE` (only the purge job hard-deletes projects)
Indexes:
- `(workspace_id, initiative_id, sort_key, id)` : projects of an initiative in order (detail Projects tab, roadmap rows, rollup join)
- `(workspace_id, project_id, initiative_id)` : initiatives of a project (property panel, breadcrumb, ancestor-conflict check, FK support)
- `(workspace_id, updated_at, id)` : sync bootstrap and delta keyset

**Invariants and where they are enforced**

| Rule | Enforced |
|---|---|
| Initiative and project are in the caller's workspace | DB (composite FKs + RLS) |
| No duplicate pair | DB (unique) |
| **A project is never linked to an initiative and also to one of its ancestors or descendants** (any depth, through `initiative_relations`) | service, in the same transaction, under the per-workspace advisory lock `pg_advisory_xact_lock(hashtext('initiative_relations'), hashtext(workspace_id::text))` (the SAME lock as `initiative_relations`, so a link insert and a parent-edge insert serialise); DB backstop: deferred constraint trigger `initiative_projects_guard` (AFTER INSERT OR UPDATE OF initiative_id, project_id) walks ancestors and descendants of the new initiative with a bounded recursive CTE (depth limit 10, path array) and raises `check_violation` hint `initiative_project_conflict` |
| **The same rule when `initiative_relations` changes**: adding the edge parent P -> child C is rejected when some project is linked to an initiative in `ancestors-or-self(P)` AND to an initiative in `descendants-or-self(C)` | the `initiative_relations` write path (5.15), same lock and transaction; the `initiative_relations_guard` trigger gets the same check (hint `initiative_project_conflict`) |
| The walks include soft-deleted and archived initiatives and soft-deleted and archived projects, so a restore can never create a conflict | service + triggers |
| Adding a link requires the initiative to be neither archived nor deleted (`422 initiative_not_linkable`) and the project not deleted (404); removing and reordering always work | service |
| Several initiatives per project, several projects per initiative; the same project under two parents of a diamond is allowed (the two initiatives are not ancestor and descendant of each other) | by design |
| Reads omit rows whose initiative or project the viewer cannot read, and rows with a soft-deleted end | service + `authz.SQL` projection |
| Setting `planning.initiatives_enabled` off hides every route and field (`404 feature_disabled`); rows are kept | service |

**Service write path (`internal/planning/initiatives/projects`)**: one transaction: set the tenant context, take the advisory lock, load the initiative `FOR SHARE` and the project `FOR SHARE`, reject (404 unknown or invisible, 404 `feature_disabled`, 409 `initiative_project_exists`, 422 `initiative_project_conflict`, 422 `initiative_not_linkable`), insert with `sort_key` after the last sibling (or the requested position), write the `planning_events` rows (one for the project viewpoint, one for the initiative viewpoint, same `change_group_id`), the outbox event and the sync change in the same transaction. Removal takes the same lock (it cannot create a conflict, the lock only orders it against concurrent adds); reorder needs only the row lock.

**Ancestor-conflict check** (proposal awaiting owner for the exact error shape; the rule itself is owner-approved): for a new link `(X, P)`: conflict when `initiative_projects` holds `(Y, P)` for any `Y` in `ancestors(X) UNION descendants(X)`. For a new edge `(parent A, child B)`: conflict when some project has links `(U, p)` with `U` in `ancestors-or-self(A)` and `(V, p)` with `V` in `descendants-or-self(B)`. The default answer is `422 initiative_project_conflict` whose problem body (F10 4.2a) lists up to 10 conflicting links (`extensions.conflicts[]`: project, the initiative to keep, the initiative a resolve would unlink), the readable total, `resolve_available` and, when available, the exact `link_ids`; it never names an unreadable initiative or project, and the response is the same whether the conflict is direct or deep. **Resolve (owner-approved Dec 3 2026, W1B7-P7):** with the body object `resolve {strategy: unlink_conflicting_projects, link_ids}` the service, in the same transaction and under the same advisory lock, recomputes the conflict set, requires it to equal `link_ids` (else `409 resolve_stale`, nothing changes), requires every conflicting link, project and initiative to be readable by the caller and at most 100 links, deletes exactly those `initiative_projects` rows, inserts the edge or link, emits `initiative.project_removed` (`reason=hierarchy_resolve`) per removed link and one `audit_log` entry `initiative.hierarchy_resolved`, and returns the removed links; atoms `initiative.relation.manage` plus `initiative.project.manage` (edge) or `initiative.project.manage` (link); idempotent through the body-hashed `Idempotency-Key`. Without the opt-in the server never removes a link. Undo is not in the first release (F10 4.2a, U-F10-72). Evidence about Linear (do not overstate): its public GraphQL schema says linking a project is rejected when the project is already in that initiative or one of its ancestors or descendants, and that creating or moving an initiative parent link removes overlapping PARENT links as part of the move; what Linear does when a relation edit would put an already-linked PROJECT under an initiative and its ancestor is UNDETERMINED (not in the schema text or pages we have).

**Rollups** (read path, ADR-015 13.4): `projects(X)` = the SET of distinct projects linked to X or any descendant of X, filtered by the visibility function. A project is counted once per initiative: never summed over children, never twice across a diamond, and a project linked to two unrelated initiatives counts once in each of them and once in a common ancestor. `DISTINCT` stays mandatory because several children of X may share a project. The query is in 5.15 (join `initiative_projects`).

Retention: soft-deleting an initiative removes its `initiative_projects` rows in the service (hard delete of link rows, in a job above 250 projects, one `initiative.project_removed` event each with `reason='initiative_deleted'`; history stays in `planning_events`; a restore does NOT re-link, the same as the batch 27 detach). Soft-deleting or archiving a project keeps its rows (hidden from reads; they are in the conflict walks); the project purge cascades them. A user removal of a link hard-deletes the row. Erasure: `created_by_id` is an actor reference (17c, R); no personal data in the row.
Events: `initiative.project_added`, `initiative.project_removed` (addenda `F10c-events`); reorder is reported as `initiative.updated` on the initiative with `changed[]` containing `project_order`. Webhook model `InitiativeProject` (create, remove). History: `planning_events` rows `entity_kind='initiative'` for the initiative and `entity_kind='project'` for the project. Sync entity type `InitiativeProject` (F26 registry, synced only while the flag is on, internal members only; a row is delivered only when the viewer can read the project, else `access_revoked`). Permissions: `initiative.read` to see; `initiative.project.manage` to add, remove and reorder (workspace scope; addenda `F10c-permissions`; adding also needs `project.read` on that project). Entitlement `core`.

### 5.17 `initiative_label_assignments`
**Tier:** GA

Purpose: the labels of an initiative (first release; including initiative labels is owner-approved Dec 3 2026, W1B7-O7; **the mechanism was decided by the assistant on the owner's delegation Dec 3 2026 (W1B7-P9), confirmed by the owner Dec 3 2026 (batch 39)**: ONE shared label set, the rows of `project_labels` (5.4) with `applies_to` containing `initiative`, plus this join table, the only new table). Reasons: foreign keys and tombstones (a label id array has no referential integrity, dangling ids after a label purge and no cleanup), the reverse lookup "initiatives with label X" is an indexed join instead of a GIN scan, one label admin UI and one `merge_into`, Linear's separate project and initiative label sets are reproduced by `applies_to` (an admin can make a label initiative-only), label groups later by `parent_id` on the same table, and the cheapest sync (one label entity). Rejected: (b) `initiatives.label_ids uuid[]` (no integrity, no reverse index, dangling ids after a delete, no per-row `created_by`); (c) a separate initiative label set (2 more tables, a duplicated admin UI, two merge paths). Counted: 378 to 379 tables (380 with `initiative_issue_labels`, 5.18). Internal only. Gated by `planning.initiatives_enabled`. [actor]

**Columns of `initiative_label_assignments`**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| initiative_id | uuid | no |  | FK initiatives (5.13) |
| label_id | uuid | no |  | FK project_labels (5.4) |
| created_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)`.
Unique `(workspace_id, initiative_id, label_id)`.
FK:
- `(workspace_id, initiative_id) -> initiatives(workspace_id, id) ON DELETE CASCADE` (only the purge job hard-deletes initiatives; a soft delete keeps the rows, hidden)
- `(workspace_id, label_id) -> project_labels(workspace_id, id) ON DELETE CASCADE` (labels are archived, not deleted; the cascade is for the purge only)
Indexes:
- `(workspace_id, label_id, initiative_id)` : filter initiatives by label, FK support

Guard: a BEFORE INSERT trigger rejects a row whose label's `applies_to` lacks `initiative` (the same trigger shape guards `project_label_assignments` for `project`); the service also rejects it with `422 label_not_found` and refuses to remove a scope that has rows (`409 label_scope_in_use`).

Rules (service, F10): at most 20 labels per initiative (proposal awaiting owner); an archived label stays on old initiatives and is hidden from pickers; assignment changes ride `initiative.updated` (`label_ids` in `changed[]`), no new event; permission `initiative.edit` to assign, `project.label.manage` to manage the labels on both pages (no new atom). RLS standard. Retention: follows the initiative.

The table `initiative_issue_labels` (5.18) is a different table from this one: the labels of THIS table tag initiatives and attach no issues; 5.18 attaches ordinary issue labels and rolls their issues up.

### 5.18 `initiative_issue_labels`
**Tier:** GA

Purpose: attaches an ordinary ISSUE label (`labels`, `02` 3.8) to ONE initiative so that the issues carrying the label roll into the initiative's progress and overdue count (ADR-015 13.10, F10 4.3, RULE-82 to RULE-86). **Owner-adopted Dec 3 2026 (batch 39), after the first release** (units U-F10-81 to U-F10-91; not in the first migration). The rollup is computed at read time; no issue row is moved, copied or rewritten, and detach deletes this one row so the issues leave the rollup at once. Not a Linear parity feature (Linear's public schema has no such link, verified Dec 3 2026). Internal only. Gated by `planning.initiatives_enabled`. [actor]

**Columns of `initiative_issue_labels`**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| initiative_id | uuid | no |  | FK initiatives (5.13) |
| label_id | uuid | no |  | FK labels (`02` 3.8, the issue label table) |
| created_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)`.
Unique `(workspace_id, label_id)` (the owner's "label_id unique": a label belongs to at most ONE initiative; widening to many-to-many later is one dropped constraint, no row rewrite).
FK:
- `(workspace_id, initiative_id) -> initiatives(workspace_id, id) ON DELETE CASCADE` (only the purge job hard-deletes initiatives; a soft delete removes the rows in the service, as for `initiative_projects`)
- `(workspace_id, label_id) -> labels(workspace_id, id) ON DELETE RESTRICT` (an attached label cannot be deleted or merged: `409 label_attached_to_initiative`; labels are archived, not deleted)
Indexes:
- `(workspace_id, initiative_id, label_id)` : list the labels of an initiative, FK support

Guard: a BEFORE INSERT trigger rejects a row whose label is a group (`is_group`), is archived, or belongs to another workspace; the service rejects the same with `422 label_not_attachable`. At most 20 rows per initiative (service, `422 label_limit_exceeded`; owner-approved). Team-scoped issue labels may be attached (owner-approved): the rollup then counts that team's issues only, restricted by the viewer's visibility.

Rules (service, F10 4.3): `initiative.edit` attaches and detaches, `initiative.read` lists (no new atom); attaching needs the label readable by the caller and does not change any issue; an archived label stays attached and keeps its counts; a second attach of the same label to the SAME initiative is `200`, to ANOTHER initiative `409 label_already_attached`. No new event: attach and detach ride `initiative.updated` (`issue_label_ids` in `changed[]`). Sync entity `InitiativeIssueLabel` (provider of U-F10-82). RLS standard. Retention: deleting an initiative removes its rows (a restore does not re-attach; the convert job removes them in its finalise step, F10 4.4); the delete flow, history and the 30-day trash window are in ADR-015 13.10.

## 6. Tables: cycles

### 6.1 `cycles`
**Tier:** launch

Purpose: time-boxed iteration per team. [std] [soft] [ver] [origin] [actor].

| Column | Type | Null / default | Notes |
|---|---|---|---|
| team_id | uuid | not null | FK teams |
| number | int | not null | per team, assigned `max+1` under `pg_advisory_xact_lock(team)` |
| name | text | null | null = "Cycle N" (terminology) |
| description_text | text | null | |
| starts_at, ends_at | timestamptz | not null | boundaries at team-timezone midnight; check `ends_at > starts_at` |
| cooldown_ends_at | timestamptz | not null | `= ends_at` when no cooldown; check `>= ends_at` |
| completed_at | timestamptz | null | set by complete flow (manual or auto at `ends_at`) |
| auto_created | bool | not null default false | by the `scheduler` function |
| review_document_id | uuid | null | FK documents (cycle review note, template `cycle_review`) |
| capacity_unit | text | not null default `'points'` | check in (`points`,`hours`,`issues`); copied from `cycles.unit` setting at creation |
| scope_count, started_count, completed_count, canceled_count | int | not null default 0 | live counters (consumer + hourly reconcile) |
| scope_estimate, completed_estimate | numeric(12,2) | not null default 0 | |
| scope_added_count, scope_removed_count | int | not null default 0 | changes after `starts_at` (scope creep) |
| capacity_total | numeric(10,2) | not null default 0 | sum of `member_capacity` (maintained) |
| completion_undone_at | timestamptz | null | set when a completion is undone within 24 h; the hourly tick never auto-completes a cycle with this set (F11 R-F11-3) |
| restricted_count | int | not null default 0 | issues in scope with a security level (12.10; F11 asked for the name `restricted_issue_count`, 04's name is kept) |
| (state) | n/a | not a column | computed `upcoming/current/cooldown/completed` from dates + `completed_at` in view `cycles_v` |

Constraints: unique(team_id, number); **no overlap** per team:
`EXCLUDE USING gist (workspace_id WITH =, team_id WITH =, tstzrange(starts_at, cooldown_ends_at, '[)') WITH &&) WHERE (deleted_at IS NULL)` (needs `btree_gist`). This enforces cooldown gaps and prevents double auto-create.
Indexes: `(workspace_id, team_id, starts_at desc, id desc) where deleted_at is null` : cycle list (upcoming/current/past) keyset; `(workspace_id, ends_at) where completed_at is null and deleted_at is null` : scheduler "cycles to complete"; `(workspace_id, team_id, cooldown_ends_at) where deleted_at is null` : "next cycle after X" in rollover and planning (F11 R-F11-6); `(workspace_id, team_id, number)` unique; `review_document_id`.
Issue list inside cycle (indexes owned by 02): `issues (workspace_id, cycle_id, ...)` partial indexes exist in 02 (3.6 index list; see resolved request 02). `issues.cycle_id` is a tenant FK to this table with trigger `cycle.team_id = issue.team_id` in 02.
RLS standard. Retention: kept forever (analytics); soft delete only when never started.
Events (`catalogs/events.md` 3.9): `cycle.created`, `cycle.updated`, `cycle.started`, `cycle.cooldown_started` (replaces the earlier `cycle.ended`; a cycle without cooldown goes straight to `cycle.completed`), `cycle.completed`, `cycle.completion_undone`, `cycle.deleted`. Webhook model `Cycle`. History in `planning_events` (`entity_kind='cycle'`, catalogue store `cycle_events`).
Permissions: `cycle.read`, `cycle.manage` (create, edit, delete), `cycle.complete`, `cycle.review.edit` (review note). Assigning issues to a cycle is `issue.update` on the issue (field `cycle`), not a cycle atom. Scope team.
Auto-create algorithm (scheduler job, daily + on settings change): for each team with `cycles.enabled`, ensure `cycles.auto_create_ahead` non-completed future cycles exist, each starting at previous `cooldown_ends_at`, length `cycles.length_days`, cooldown `cycles.cooldown_days`; idempotent through the exclusion constraint + `unique(team_id, number)` (insert `ON CONFLICT DO NOTHING`). Auto-complete runs at `ends_at` with `auto_rollover` applied.

### 6.2 `cycle_snapshots`
**Tier:** GA

Purpose: daily burndown/velocity/CFD/scope-creep rollup. PK(cycle_id, snapshot_date, security_level_id) (S1: `security_level_id uuid not null default NIL`, one row per level present that day; additive columns, so a viewer's burndown = sum over NIL and visible levels; `capacity_total` is stored only on the NIL row). Columns: `workspace_id`, `cycle_id` FK, `snapshot_date date`, `security_level_id`, `scope_count int`, `unstarted_count int`, `started_count int`, `completed_count int`, `canceled_count int`, `scope_estimate numeric(12,2)`, `started_estimate numeric(12,2)`, `completed_estimate numeric(12,2)`, `scope_added_count int` and `scope_removed_count int` (cumulative since start), `capacity_total numeric(10,2)`, `by_status jsonb not null default '{}'`, `is_final bool not null default false`, `computed_at timestamptz not null default now()`.
JSONB `by_status` v1: `{"<status_id>": {"n": 12, "est": 21.0}}` (CFD). Missing keys = 0.
Refresh: rows for finished days are immutable (`is_final`); today's row recomputed on demand (cached 60 s); nightly job per workspace timezone writes yesterday; backfill from `issue_events` for cycles imported mid-flight. Indexes = PK; `(workspace_id, snapshot_date)` for cleanup. Retention: forever (tiny: ~15 rows/cycle). RLS standard. Events: `cycle.snapshot_taken` (catalogue; nightly timer, internal). Permission `cycle.read`. API `/v1/cycles/{id}/snapshots`.


**Columns of `cycle_snapshots`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| security_level_id | uuid | no | '00000000-0000-0000-0000-000000000000' | PK (part 3); NIL = unrestricted (S1) |
| cycle_id | uuid | no |  | PK (part 1) |
| snapshot_date | date | no |  | PK (part 2) |
| scope_count | int | no | 0 | (default assumed) |
| unstarted_count | int | no | 0 | (default assumed) |
| started_count | int | no | 0 | (default assumed) |
| completed_count | int | no | 0 | (default assumed) |
| canceled_count | int | no | 0 | (default assumed) |
| scope_estimate | numeric(12,2) | no | 0 | (default assumed) |
| started_estimate | numeric(12,2) | no | 0 | (default assumed) |
| completed_estimate | numeric(12,2) | no | 0 | (default assumed) |
| scope_added_count | int | no | 0 | (default assumed) |
| scope_removed_count | int | no | 0 | (default assumed) |
| capacity_total | numeric(10,2) | yes |  | stored only on the NIL row |
| by_status | jsonb | no | '{}' |  |
| is_final | boolean | no | false |  |
| computed_at | timestamptz | no | now() |  |
| created_at | timestamptz | no | now() | (assumed: computed_at is the write time) |

PK `(cycle_id, snapshot_date, security_level_id)`.
FK:
- `(workspace_id, cycle_id) -> cycles(workspace_id, id)`
No FK (by design): `security_level_id` is `NIL` for unrestricted rows (S1); rollup rows keep dimension ids after deletion.

### 6.3 `member_capacity`

> Pointer (Stage 1 follow-up, Dec 4 2026): `member_capacity` (with `time_off_days`) is per-cycle planning capacity and the only existing capacity or time-off data. It is not Layer 5 (resource planning: availability, leave integration, allocation, forecasting), which is Missing specification (`features/F05-issue-detail-collaboration.md` section 1.2).
**Tier:** GA

[std]: `cycle_id` FK, `user_id` FK, `capacity numeric(8,2) not null check (capacity >= 0)`, `unit text not null` (equals cycle unit), `availability_pct smallint not null default 100 check 0..100`, `time_off_days numeric(4,1) not null default 0`, `note text null`, `set_by_id uuid null`, `auto_copied bool not null default false`. Unique(cycle_id, user_id). Indexes `(workspace_id, user_id, cycle_id)`. Auto-create copies the previous cycle's rows forward (`set_by_id` null, `auto_copied = true`). Over-capacity warning = sum(estimate of assigned open issues for user) vs `capacity * availability_pct/100` computed in service. Events: `capacity.updated` (catalogue name). Permission `cycle.capacity.edit` (with condition `own_only` = self). Retention: with cycle.


**Columns of `member_capacity`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| cycle_id | uuid | no |  | (assumed: nullability) |
| capacity | numeric(8,2) | no |  | check (capacity >= 0) |
| unit | text | no |  |  |
| availability_pct | smallint | no | 100 | check 0..100 |
| time_off_days | numeric(4,1) | no | 0 |  |
| note | text | yes |  |  |
| set_by_id | uuid | yes |  |  |
| auto_copied | boolean | no | false |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| user_id | uuid | no |  | FK users; unique with cycle_id |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(cycle_id, user_id)`.
FK:
- `(workspace_id, cycle_id) -> cycles(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)` ON DELETE CASCADE
- `(workspace_id, set_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, user_id, cycle_id)`

### 6.4 `cycle_completions` and `cycle_completion_items`
**Tier:** GA

Supports the Complete flow and 24 h undo. `cycle_completions` [std]: `cycle_id` FK; `mode text not null check (mode in ('manual','auto'))`; `completed_by_id uuid null`; `summary jsonb not null` (v1 `{"v":1,"completed":int,"rolled_over":int,"moved_to_backlog":int,"kept":int,"scope_added":int,"scope_removed":int,"velocity":num}`, same keys as the `cycle.completed` event); `target_cycle_id uuid null` FK cycles; `undo_until timestamptz not null` (`created_at + 24h`); `undone_at timestamptz null`; `undone_by_id uuid null`. Index `(workspace_id, cycle_id, created_at desc)`, `(workspace_id, undo_until) where undone_at is null` (cleanup).
`cycle_completion_items`: PK(completion_id, issue_id); `workspace_id`, `completion_id` FK, `issue_id` FK issues, `action text not null check (action in ('rollover','backlog','keep','done'))`, `from_cycle_id`, `to_cycle_id uuid null`, `prev_status_id uuid null`. Index `(workspace_id, issue_id)`. Undo reverts only items whose `issues.cycle_id` still equals `to_cycle_id` (others reported as skipped). Items older than 30 d purged by job (summary is kept). Events: `cycle.completed`, `cycle.completion_undone`; rollover itself produces `issue.cycle_changed` (02, `reason='rollover'`). Permission `cycle.complete`. `completed_by_id`/`undone_by_id` are user references (17c).


`cycle_completions` [no-std]:

**Columns of `cycle_completions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| cycle_id | uuid | no |  | (assumed: nullability) |
| mode | text | no |  | check (mode in ('manual','auto')) |
| completed_by_id | uuid | yes |  |  |
| summary | jsonb | no |  |  |
| target_cycle_id | uuid | yes |  |  |
| undo_until | timestamptz | no |  |  |
| undone_at | timestamptz | yes |  |  |
| undone_by_id | uuid | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, target_cycle_id) -> cycles(workspace_id, id)`
- `(workspace_id, cycle_id) -> cycles(workspace_id, id)`
- `(workspace_id, completed_by_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, undone_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, cycle_id, created_at desc)`
- `(workspace_id, undo_until) WHERE undone_at is null`

`cycle_completion_items` [no-std]:

**Columns of `cycle_completion_items`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| action | text | no |  | CHECK in (`rollover`,`backlog`,`keep`,`done`) |
| from_cycle_id | uuid | no |  | (assumed: nullability) |
| to_cycle_id | uuid | yes |  |  |
| prev_status_id | uuid | yes |  |  |
| completion_id | uuid | no |  | PK (part 1) |
| issue_id | uuid | no |  | PK (part 2) |
| created_at | timestamptz | no | now() | (assumed: items are purged 30 d after creation) |

PK `(completion_id, issue_id)`.
FK:
- `(workspace_id, completion_id) -> cycle_completions(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, issue_id) -> issues(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, from_cycle_id) -> cycles(workspace_id, id)`
- `(workspace_id, to_cycle_id) -> cycles(workspace_id, id)`
- `(workspace_id, prev_status_id) -> statuses(workspace_id, id)`
Indexes:
- `(workspace_id, issue_id)` : "completion history of an issue"
- `(workspace_id, to_cycle_id)` : undo scan (items whose issue is still in `to_cycle_id`)

## 7. Tables: releases and versions

### 7.1 `versions`
**Tier:** GA

Purpose: Jira-style version used by `affects`/`fix` fields; per team, per project or workspace-wide. [std] [soft] [ver] [origin] [actor]: `scope_type text not null check in ('workspace','team','project')`, `team_id uuid null`, `project_id uuid null` (checks: scope `team` => team_id not null and project_id null; `project` => project_id not null; `workspace` => both null), `name text not null`, `description_text text null`, `state text not null default 'planned' check in ('planned','in_progress','released','archived')`, `start_date date null`, `release_date date null` (planned), `released_at timestamptz null`, `sort_key text collate "C" not null`, counters `issue_count`, `fixed_count`, `done_count`, `unresolved_count int not null default 0` (consumer), `restricted_count int not null default 0` (12.10). Unique `(workspace_id, scope_type, coalesce(team_id, project_id, NIL), lower(name)) where deleted_at is null` (expression index). Indexes: `(workspace_id, team_id, state, sort_key, id) where deleted_at is null and archived_at is null` : team Releases list; `(workspace_id, project_id, state, sort_key, id)` same for project; `(workspace_id, release_date) where state in ('planned','in_progress')` : upcoming dashboard tile.
Events: the catalogue names this entity `release` (`catalogs/events.md` 3.10; table `versions` = catalogue "release"): `release.created`, `release.updated`, `release.state_changed` (planned, in progress, released, archived), `release.released`, `release.issues_moved`, `release.deleted`. Webhook model `Release`. History in `planning_events` (`entity_kind='release'`, catalogue store `release_events`). Permissions: `release.read`, `release.manage` (create/edit/state), `version.read` (pickers, issue fields), `version.manage` (maintain the version list), scope workspace/team/project; entitlement `versions`.


**Columns of `versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| scope_type | text | no |  | check in ('workspace','team','project') |
| team_id | uuid | yes |  |  |
| project_id | uuid | yes |  |  |
| name | text | no |  |  |
| description_text | text | yes |  |  |
| state | text | no | 'planned' | check in ('planned','in_progress','released','archived') |
| start_date | date | yes |  |  |
| release_date | date | yes |  |  |
| released_at | timestamptz | yes |  |  |
| sort_key | text | no |  | collate "C" |
| issue_count | int | no | 0 | (default assumed) |
| fixed_count | int | no | 0 | (default assumed) |
| done_count | int | no | 0 | (default assumed) |
| unresolved_count | int | no | 0 |  |
| restricted_count | int | no | 0 |  |
| pipeline_id | uuid | yes |  | FK `release_pipelines` (7.4, later); a version belongs to at most one release pipeline |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |
| origin | text | no | 'native' | standard column |
| origin_source | text | yes |  | standard column |
| import_job_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Partial unique `(workspace_id, scope_type, coalesce(team_id, project_id, NIL), lower(name)) WHERE deleted_at is null`.
FK:
- `(workspace_id, team_id) -> teams(workspace_id, id)`
- `(workspace_id, project_id) -> projects(workspace_id, id)`
- `(workspace_id, import_job_id) -> import_jobs(workspace_id, id)`
Indexes:
- `(workspace_id, team_id, state, sort_key, id) WHERE deleted_at is null and archived_at is null` : team Releases list
- `(workspace_id, project_id, state, sort_key, id)` : same for project
- `(workspace_id, release_date) WHERE state in ('planned','in_progress')` : upcoming dashboard tile

### 7.2 `issue_versions`
**Tier:** GA

PK(issue_id, version_id, kind). Columns: `workspace_id`, `issue_id` FK issues, `version_id` FK versions, `kind text not null check in ('affects','fix')`, `added_at`, `added_by_id uuid null`. Indexes: `(workspace_id, version_id, kind, issue_id)` : release page scope listing, joined to issues for keyset by issue sort; `(workspace_id, issue_id)` implied by PK prefix. Service rule: issue can only receive versions whose scope contains its team/project. Event on change: `issue.field_changed` (02, `catalogs/events.md` 8.4; this table is written by the same handler; there is no `issue.version_changed`). "Move unresolved to next release" = one batch statement + `release.issues_moved` (one event per job, plus `issue.field_changed` per issue). Retention: with issue. Permission `issue.update` + dynamic field atom `field.<key>.edit` (03) for the keys `fix_versions` / `affects_versions`.


**Columns of `issue_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| issue_id | uuid | no |  | PK (part 1) |
| kind | text | no |  | PK (part 3); CHECK in (`affects`,`fix`) |
| added_at | timestamptz | no | now() |  |
| added_by_id | uuid | yes |  | user reference |
| version_id | uuid | no |  | PK (part 2) |

PK `(issue_id, version_id, kind)`.
FK:
- `(workspace_id, issue_id) -> issues(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, version_id) -> versions(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, added_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, version_id, kind, issue_id)` : release page scope listing, joined to issues for keyset by issue sort
- `(workspace_id, issue_id)`

### 7.3 `releases`
**Tier:** GA

Purpose: publication artefact with notes (0..1 per version). [std] [ver] [actor]: `version_id uuid not null unique` FK versions; `status text not null default 'draft' check in ('draft','published','unpublished')`; `title text not null`; `notes_json jsonb null`, `notes_text text null` (ADR-007); `generator_config jsonb not null default '{}'`; `audience text not null default 'internal' check in ('internal','customers','link')` (`link` = reachable only through a `share_links` row with target_type `release_notes`); `slug text not null` (unique per workspace); `published_at timestamptz null`, `published_by_id uuid null`, `publish_seq int not null default 0` (incremented on every publish; idempotency key of the announce job, F11 R-F11-5); `announce jsonb not null default '{}'`; `announced_at timestamptz null`; `search tsvector generated (simple, title||notes_text)`.
JSONB `generator_config` v1: `{"v":1,"group_by":"issue_type","include_types":["bug","feature"],"exclude_label_ids":[],"include_statuses":"completed","show_assignee":false}`. JSONB `announce` v1: `{"v":1,"channel_route_ids":["..."],"email":{"customer_ids":[],"template":"release_notes"},"sent":[{"channel":"slack","at":"..."}]}`; delivery handled by domain 06 (`channel_routes`, `notifications`). Customer-facing page excludes issues hidden from customers and internal fields (visibility predicate).
Indexes: unique `(workspace_id, slug)`; `(workspace_id, audience, published_at desc, id desc) where status='published'` : customer/public release list keyset; GIN search. Events: `release.notes_updated` (edit), `release.notes_published` (publish; payload `audience`, `posted_to`), `release.notes_unpublished` and `release.notes_announced` (addenda 04-events). Permissions: `release.notes.publish`, `release.read`. `published_by_id` is a user reference (17c).


**Columns of `releases`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| version_id | uuid | no |  | unique |
| status | text | no | 'draft' | check in ('draft','published','unpublished') |
| title | text | no |  |  |
| notes_json | jsonb | yes |  |  |
| notes_text | text | yes |  |  |
| generator_config | jsonb | no | '{}' |  |
| audience | text | no | 'internal' | check in ('internal','customers','link') |
| slug | text | no |  |  |
| published_at | timestamptz | yes |  |  |
| published_by_id | uuid | yes |  |  |
| publish_seq | int | no | 0 |  |
| announce | jsonb | no | '{}' |  |
| announced_at | timestamptz | yes |  |  |
| search | tsvector | yes |  | generated (simple, title\|\|notes_text) (assumed: nullability) |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(version_id)` (0..1 release per version).
Unique `(workspace_id, slug)`.
FK:
- `(workspace_id, version_id) -> versions(workspace_id, id)`
- `(workspace_id, published_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- GIN `(search)` : full-text search
- `(workspace_id, audience, published_at desc, id desc) WHERE status='published'`

### 7.4 `release_pipelines`
**Tier:** later

Purpose: a Linear-style release pipeline (observed `research/linear-settings-observed.md` 4.7): **continuous** (captures changes as they deploy: one release per deploy event) or **scheduled** (planned releases with stages, target dates and freezes). Not the F11 plan-limit "pipeline" (a distinct release scope counted by `releases.max_pipelines`); that term is kept and this table is the product concept, so UI copy says "Release pipelines" and the limit says "release scopes". Proposal awaiting owner; entitlement `release_pipelines` (off by default). [std] [soft] [ver] [actor]

| Column | Type | Null / default | Notes |
|---|---|---|---|
| [std] [soft] [ver] [actor] | | | |
| name | text | not null | |
| kind | text | not null | check in (`continuous`,`scheduled`) |
| scope_type | text | not null | check in (`workspace`,`team`,`project`) as `versions` |
| team_id | uuid | null | per scope check |
| project_id | uuid | null | per scope check |
| stages | jsonb | not null default `'[]'` | scheduled only: `[{"v":1,"key":"qa","name":"QA","target_offset_days":-7,"freeze":false}]` |
| is_active | boolean | not null default true | |
| sort_key | text collate "C" | not null | |

Constraints: PK(id); unique(workspace_id,id); unique `(workspace_id, lower(name)) where deleted_at is null`. Column added to `versions`: `pipeline_id uuid null` FK `release_pipelines` (a version belongs to at most one pipeline). Index `(workspace_id, kind, sort_key, id) where deleted_at is null`.
Events: `release_pipeline.created|updated|deleted`. Permission `release.pipeline.manage`.

## 8. Table: share links (views, dashboards, TV, roadmap, releases, documents)

### 8.1 `share_links`
**Tier:** GA

[std] [actor]:

| Column | Type | Null / default | Notes |
|---|---|---|---|
| target_type | text | not null | check in (`view`,`dashboard`,`roadmap`,`release_notes`,`document`) (values follow the catalogue's `share_link.resource_type`; `view` = `saved_views`, `release_notes` = `releases`; the catalogue's `issue` kind is not supported in v1, issue sharing is `issue_shares` in 01; `tv` is `purpose='tv'`) |
| target_id | uuid | null | null only for `roadmap` (ad-hoc config); else FK by service |
| purpose | text | not null default `'share'` | check in (`share`,`tv`) |
| token_hash | bytea | not null | sha256 of a 32-byte random token (256 bit entropy, base64url, shown once); unique |
| token_prefix | text | not null | first 6 chars shown in admin list |
| mode | text | not null default `'live'` | check in (`live`,`public_snapshot`). `live` = opener sees the target as a synthetic **guest** principal (`app.member_type='guest'`, never internal) capped by `permission_ceiling`; `public_snapshot` = pre-rendered JSON in a file, hides internal fields (entitlement `public_snapshot`, Enterprise) |
| permission_ceiling | text | not null default `'view'` | check in (`view`) (read-only; reserved) |
| restrict_customer_id | uuid | null | FK `customers(workspace_id,id)` (05); when set, requests must carry a logged-in member of that org OR the link is evaluated with that org's customer visibility filter (`restrict_mode`) |
| restrict_mode | text | not null default `'visibility'` | check in (`visibility`,`login`): `visibility` = anonymous, data filtered as that customer org would see it; `login` = require authenticated customer member of the org |
| config | jsonb | not null default `'{}'` | see schema |
| expires_at | timestamptz | not null | check `expires_at <= created_at + max_expiry` enforced by service (`share.max_expiry_days`) |
| revoked_at | timestamptz | null | |
| revoked_by_id | uuid | null | FK users |
| snapshot_file_id | uuid | null | FK `files` (02; purpose `share_snapshot`, R20); for `public_snapshot` |
| snapshot_refreshed_at | timestamptz | null | |
| snapshot_refresh_interval_s | int | null | null = frozen |
| access_count | bigint | not null default 0 | batched increments |
| last_accessed_at | timestamptz | null | |

Constraints: unique(token_hash); check `target_type='roadmap' or target_id is not null`; check `target_type <> 'document' or restrict_customer_id is null` (P04.2: documents are never shared with customer orgs in v1; a document link can only be opened by the guest principal and a `login` restriction is rejected for documents); check `purpose='tv' => target_type='dashboard'`; `created_by_*` is a user reference (17c).
JSONB `config` v1 per target: roadmap `{"v":1,"filter":{...AST...},"group_by":"team","zoom":"quarter","hide_fields":["lead","priority"],"show_dependencies":true}`; dashboard TV `{"v":1,"playlist":[{"dashboard_id":"..","seconds":30}],"large_type":true,"global_filters":{}}` (every playlist id re-authorised at read; max 10); release/saved_view/document `{"v":1,"hide_fields":[]}`. **Restricted issues (S1, P04.3)**: a link principal is a `guest` and is never a member of a security level, so the predicate of 01 4.4 always excludes `issues.security_level_id is not null` rows from every live link (view, roadmap, release notes, dashboard widgets with live queries); there is no `include_restricted` option and the schema rejects the key. `public_snapshot` rendering runs as the same guest principal. Excluded rows are not mentioned on the public page; internal viewers of the same target (share dialog preview, login-based shares) see "N restricted issues not shown" only through the `hidden_count` mechanism of 12.10. Roadmap items and release scope counts (`versions.issue_count`) shown to a link use a live predicate count, never the stored counter, when `versions.restricted_issue_count > 0` (12.10). **`include_internal` is not supported in v1** (D-plan-7 resolution): a live link principal is always `guest`, so only `customer_visible` projects/views/releases and `customer_shared` issues are reachable; the key is rejected by the schema. Internal audiences use `saved_view_shares`/`dashboard_shares` with login.
Indexes: unique `(token_hash)`; `(workspace_id, target_type, target_id) where revoked_at is null` : share dialog list; `(workspace_id, expires_at) where revoked_at is null` : expiry sweeper/admin "expiring soon".
**RLS and the public read path**: see section 14.1. Table has the standard tenant policy for `draqen_app`; token resolution is the `auth.resolve_share(token_hash)` function owned by 01's `draqen_auth` (BYPASSRLS), no extra policy and no extra role.
Retention: expired/revoked rows kept 90 days for audit then deleted by job; `public_snapshot` files deleted with them. Events: `share_link.created`, `share_link.revoked`, `share_link.expired`, `share_link.accessed` (sampled 1/100, never logs IP; the catalogue payload field `ip_hash` is a daily-rotating HMAC; counts only). Store: the table itself (catalogue store `share_links`) plus `audit_log` for create/revoke (`AU`).
Permissions: `roadmap.share.manage`, `view.share_link.manage`, `dashboard.share_link.manage` (also TV tokens), `release.notes.publish`, `doc.share_link.manage` (addenda 04-permissions), `view.public_snapshot` for `mode='public_snapshot'`; entitlements `share_links` (Pro) and `public_snapshot` (Enterprise). Audit level: all creates/revokes audited (`security`).

## 9. Tables: saved views

### 9.1 `saved_views`
**Tier:** launch

Purpose: stored filter + display for issues, projects, customers. [std] [soft] [ver] [actor].

| Column | Type | Null / default | Notes |
|---|---|---|---|
| entity_type | text | not null | check in (`issue`,`project`,`customer`,`initiative`) (`initiative` added Dec 3 2026, first release, W1B7-O7; extensible by migration). Singular on purpose: it matches `view.created.entity_type` in `catalogs/events.md` and `favorites.target_type`; 05's request R-7 wrote `customers` and is accepted with this spelling (see 17a) |
| scope | text | not null | check in (`personal`,`team`,`workspace`); tabs Personal/Team/Workspace |
| owner_id | uuid | not null | FK users; owner for personal, creator otherwise. For `is_system` rows the instantiating admin/blueprint actor (user reference, 17c) |
| team_id | uuid | null | FK teams; required iff scope=`team` (check) |
| name | text | not null | 1-120 |
| description | text | null | |
| icon, color | text | null | |
| filter | jsonb | not null default `'{}'` | filter AST v1 (section 9.7); check `jsonb_typeof(filter)='object' and octet_length(filter::text) <= 65536` |
| filter_schema_version | smallint | not null default 1 | |
| query_text | text | null | text-query form (F12); optional cache; the AST is canonical, server re-derives text when absent |
| display | jsonb | not null default `'{}'` | display options v1 (section 9.8) |
| display_schema_version | smallint | not null default 1 | |
| insights | jsonb | null | batch 33 proposal (F07-U34, F08-U42, after the first release): saved view insights `{v:1, measure, slice, segment, granularity, hide_empty_segment, include_archived}`; check `insights is null or (jsonb_typeof(insights)='object' and octet_length(insights::text) <= 4096)`; written with `view.edit` and entitlement `view_insights`; the personal override lives in `saved_view_user_state` |
| is_system | bool | not null default false | seeded views: team tabs (All issues, Active, Backlog, Board), 05's support queue views, customer list default; not deletable, admin may hide/reorder; an admin edit of a system row writes a new `saved_view_versions` row and keeps `system_key` |
| system_key | text | null | stable key, dotted namespace: `team.*` (04 blueprints: `team.all`, `team.active`, `team.backlog`, `team.board`, `team.triage`), `queue.*` (05: `queue.unassigned`, `queue.mine`, `queue.breaching_soon`, `queue.waiting_on_customer`, `queue.waiting_on_customer_replies`, `queue.all`), `customers.*` (05/F14: `customers.all`, `customers.mine`, `customers.at_risk`), `my.*` (F09: `my.assigned`, `my.created`, `my.subscribed`, `my.activity`, `my.mentioned`, `my.reported`, scope `workspace`, display defaults only, never executed as saved views); unique per (workspace, team) when set |
| customer_visible | bool | not null default false | may be offered to customer orgs; filter additionally AND-ed with customer visibility (ADR-008) |
| sort_key | text collate "C" | not null | order in tabs/sidebars |
| last_version_no | int | not null default 1 | latest `saved_view_versions.version_no` |
| last_run_ms | int | null | duration of a sampled (1 in 20) `/items` run, slow-view detection (F07 Q3) |
| last_run_at | timestamptz | null | time of that sample (F07 Q3) |
| search | tsvector | generated (`simple`, name||description) | |

Constraints: `(scope='team') = (team_id is not null)`; unique `(workspace_id, coalesce(team_id, NIL), system_key) where system_key is not null`; check `is_system => system_key is not null`; check `is_system => scope in ('team','workspace')`; check `entity_type = 'customer' => scope in ('workspace','personal')` (customers are not team-owned; 05's `customers.all` is workspace scope). The 05 queue views are `entity_type='issue'`, `scope='team'`, one row per team with `service_desk.enabled` (instantiated by the 05 blueprint step through this domain's `views.SeedSystem(team_id, keys[])`; idempotent on `system_key`).
Indexes: `(workspace_id, entity_type, scope, sort_key, id) where deleted_at is null and archived_at is null` : Views list tabs Workspace/Team; `(workspace_id, owner_id, entity_type, sort_key, id) where deleted_at is null` : Personal tab; `(workspace_id, team_id, entity_type, sort_key, id) where deleted_at is null` : team Views tab + tab strip; `(workspace_id, updated_at desc, id desc)` sync; GIN trigram on `name` (Views search, command menu prefix `v`); GIN search.
Visible set for a viewer = personal(owner) UNION team/workspace scope views the viewer can see UNION rows in `saved_view_shares` matching their user/groups/roles/teams/customer org; computed by one query using `exists` against shares (indexed below).
RLS standard. Retention: soft delete 30 d.
Events (`catalogs/events.md` 3.12, entity `view`): `view.created`, `view.updated`, `view.deleted`, `view.restored` (addenda 04-events), `view.shared` (one event carries `grants_added` and `grants_removed`; there is no `unshared`). History in `planning_events` (`entity_kind='view'`, catalogue store `view_events`). Permissions: `view.read`, `view.create` (personal), `view.create.shared` (addenda 04-permissions: team/workspace-scope views), `view.edit` (owner or share=edit), `view.delete`, `view.share`, `view.share.customer`, `view.subscribe`, `view.pin`. Scope team/workspace.
`/v1/views/{id}/items` executes `filter` against the entity's own list endpoint with the viewer's visibility predicates (never the owner's).

### 9.2 `saved_view_versions`
**Tier:** GA

PK(saved_view_id, version_no). Columns: `workspace_id`, `saved_view_id` FK, `version_no int`, `name text`, `filter jsonb`, `filter_schema_version`, `display jsonb`, `display_schema_version`, `query_text text null`, `changed_by_id uuid null`, `change_note text null`, `created_at`. Insert in the same tx as every update that changes filter/display/name (not on reorder). Index = PK; `(workspace_id, changed_by_id, created_at desc)`. Retention: keep last 50 per view and all from the last 30 days (job `views.thin_versions`). Restore creates a new version. Events: `view.version_restored`. Permission `view.version.restore`. `changed_by_id` is a user reference (17c).


**Columns of `saved_view_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| saved_view_id | uuid | no |  | PK (part 1) |
| version_no | int | no |  | PK (part 2) |
| name | text | no |  |  |
| filter | jsonb | no |  | filter AST snapshot |
| filter_schema_version | smallint | no | 1 | (type and default assumed) |
| display | jsonb | no |  | display options snapshot |
| display_schema_version | smallint | no | 1 | (type and default assumed) |
| query_text | text | yes |  |  |
| changed_by_id | uuid | yes |  |  |
| change_note | text | yes |  |  |
| created_at | timestamptz | no | now() |  |

PK `(saved_view_id, version_no)`.
FK:
- `(workspace_id, saved_view_id) -> saved_views(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, changed_by_id) -> workspace_members(workspace_id, user_id)`

### 9.3 `saved_view_shares`
**Tier:** GA

[std] [actor]: `saved_view_id` FK; `target_type text not null check in ('user','group','role','team','customer','workspace')`; `target_id uuid null` (null only for `workspace`; FK by service to users/groups/roles/teams/customers); `permission text not null default 'view' check in ('view','edit')`; `expires_at timestamptz null`. Unique `(saved_view_id, target_type, coalesce(target_id, NIL))`. Check `target_type='customer' => permission='view'` and the view must be `customer_visible` (trigger). Indexes: `(workspace_id, target_type, target_id, saved_view_id)` : "views shared with me/my groups/my roles"; `(workspace_id, saved_view_id)`. Events: `view.shared`. Permissions `view.share`, `view.share.customer`. Shares of `target_type` `user`, `group`, `role`, `team`, `customer` validate against `workspace_members`, `groups`, `roles`, `teams`, `customers` (composite FK by service; `unique(workspace_id,id)` confirmed in 01 and 05).


**Columns of `saved_view_shares`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| saved_view_id | uuid | no |  | FK saved_views |
| target_type | text | no |  | check in ('user','group','role','team','customer','workspace') |
| target_id | uuid | yes |  |  |
| permission | text | no | 'view' | check in ('view','edit') |
| expires_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(saved_view_id, target_type, coalesce(target_id, NIL))`.
Unique `(workspace_id, id)`.
FK:
- `(workspace_id, saved_view_id) -> saved_views(workspace_id, id)`
No FK (by design): `target_id` is polymorphic (`target_type` user/group/role/team/customer/workspace); validated by service and trigger against `workspace_members`, `groups`, `roles`, `teams`, `customers` (all have `unique(workspace_id,id)`); not an FK because one column cannot reference six tables.
Indexes:
- `(workspace_id, target_type, target_id, saved_view_id)` : "views shared with me/my groups/my roles"
- `(workspace_id, saved_view_id)`

### 9.4 `saved_view_subscriptions`
**Tier:** GA

[std]: `saved_view_id` FK, `user_id` FK; `channels jsonb not null default '{"inbox":true}'` (v1: `{"inbox":bool,"email":bool,"slack":bool,"teams":bool,"push":bool}`; actual delivery obeys `notification_prefs`, domain 06); `delivery text not null default 'instant' check in ('instant','daily','weekly')`; `last_checked_at timestamptz not null default now()`; `next_check_at timestamptz not null default now()`; `is_paused bool not null default false`; `last_match_sync_id bigint not null default 0` (event-matcher watermark), `error_count int not null default 0`, `last_error text null` (matcher auto-pauses after 5 consecutive compile errors by setting `is_paused`; F07 Q2). Unique(saved_view_id, user_id). Indexes: `(next_check_at) where not is_paused` (global scan by the notifier job through the `draqen_system` claim function `planning.claim_due_view_subscriptions(limit)` (`FOR UPDATE SKIP LOCKED`); the worker then sets `app.workspace_id` per batch); `(workspace_id, user_id)`.
Detection (decision D-plan-3): poll job runs the view query as the subscriber with extra predicate `updated_at > last_checked_at` and `id not in seen`, limited to 200; new matches inserted into `saved_view_subscription_seen`, one notification per batch (digest per `delivery`). Interval: 60 s for `instant`, scheduled for digests.
Events: `view.subscribed`, `view.unsubscribed`, and `view.new_match` (batched, one per subscriber per window; notification type `view_match`). Permission `view.subscribe`.


**Columns of `saved_view_subscriptions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| saved_view_id | uuid | no |  | FK saved_views |
| channels | jsonb | no | '{"inbox":true}' |  |
| delivery | text | no | 'instant' | check in ('instant','daily','weekly') |
| last_checked_at | timestamptz | no | now() |  |
| next_check_at | timestamptz | no | now() |  |
| is_paused | boolean | no | false |  |
| last_match_sync_id | bigint | no | 0 |  |
| error_count | int | no | 0 |  |
| last_error | text | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| user_id | uuid | no |  | FK users; unique with saved_view_id |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(saved_view_id, user_id)`.
FK:
- `(workspace_id, saved_view_id) -> saved_views(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)` ON DELETE CASCADE
Indexes:
- `(next_check_at) WHERE not is_paused`
- `(workspace_id, user_id)`

### 9.5 `saved_view_subscription_seen`
**Tier:** GA

PK(subscription_id, entity_id). Columns `workspace_id`, `subscription_id` FK, `entity_id uuid not null` (issue/project/customer id by view type), `first_matched_at timestamptz not null default now()`. `notified_at timestamptz null` (set when the digest batch is delivered; F07 Q1). Indexes `(workspace_id, first_matched_at)` for purge; `(workspace_id, subscription_id, first_matched_at) where notified_at is null` : digest delivery batches. Retention: 90 days (items older can re-notify only if they leave and re-enter, acceptable). RLS standard.


**Columns of `saved_view_subscription_seen`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| entity_id | uuid | no |  | PK (part 2); issue/project/customer id by view type, no FK |
| first_matched_at | timestamptz | no | now() |  |
| notified_at | timestamptz | yes |  |  |
| subscription_id | uuid | no |  | PK (part 1) |

PK `(subscription_id, entity_id)`.
FK:
- `(workspace_id, subscription_id) -> saved_view_subscriptions(workspace_id, id)` ON DELETE CASCADE
No FK (by design): `entity_id` is polymorphic (issue/project/customer by view type); rows are purged after 90 days.
Indexes:
- `(workspace_id, first_matched_at)` : for purge
- `(workspace_id, subscription_id, first_matched_at) WHERE notified_at is null` : digest delivery batches

### 9.6 `saved_view_pins`
**Tier:** GA

[std]: `saved_view_id` FK, `pin_type text not null check in ('team_tab','sidebar')`, `team_id uuid null` (required for `team_tab`), `user_id uuid null` (required for personal sidebar pin; null = admin-set workspace/team default), `sort_key text collate "C" not null`. Unique `(saved_view_id, pin_type, coalesce(team_id,NIL), coalesce(user_id,NIL))`. Indexes: `(workspace_id, team_id, pin_type, sort_key) where pin_type='team_tab'` : team tab strip; `(workspace_id, user_id, sort_key) where pin_type='sidebar'` : sidebar. Sidebar customisation (hide/reorder) is in `user_prefs.shell_layout` (03), which references pins as `{"type":"saved_view_pin","id":<saved_view_pins.id>}` entries in `sidebar.pinned` (03 3.34 schema; ids, not a foreign key; dangling ids are ignored at render). Events: `view.pinned`, `view.unpinned`. Permission `view.pin` (team tabs and pins for others; own sidebar pins need only `me.layout.edit`).
Share links for views are rows in `share_links` (`target_type='view'`).


**Columns of `saved_view_pins`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| saved_view_id | uuid | no |  | (assumed: nullability) |
| pin_type | text | no |  | check in ('team_tab','sidebar') |
| team_id | uuid | yes |  |  |
| user_id | uuid | yes |  |  |
| sort_key | text | no |  | collate "C" |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(saved_view_id, pin_type, coalesce(team_id,NIL), coalesce(user_id,NIL))`.
FK:
- `(workspace_id, saved_view_id) -> saved_views(workspace_id, id)`
- `(workspace_id, team_id) -> teams(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, team_id, pin_type, sort_key) WHERE pin_type='team_tab'` : team tab strip
- `(workspace_id, user_id, sort_key) WHERE pin_type='sidebar'`

### 9.7 Filter AST JSON Schema v1 (`contract/schemas/filter-ast.v1.json`)
Same document as the REST `filter` parameter (`12-api-conventions.md` section 5). Keys in one object are ANDed; `and`/`or` take arrays. Limits (service validated): depth <= 6, <= 50 comparators, whole document <= 64 KB.
```json
{
 "$schema":"https://json-schema.org/draft/2020-12/schema","$id":"filter-ast.v1",
 "$defs":{
  "idCmp":{"type":"object","additionalProperties":false,"properties":{
     "eq":{"$ref":"#/$defs/idv"},"neq":{"$ref":"#/$defs/idv"},
     "in":{"type":"array","items":{"$ref":"#/$defs/idv"},"maxItems":200},
     "nin":{"type":"array","items":{"$ref":"#/$defs/idv"},"maxItems":200},"null":{"type":"boolean"}}},
  "idv":{"type":"string","description":"uuid | 'DQ-123' | 'me' (viewer) | team key; resolved at execution"},
  "strCmp":{"type":"object","additionalProperties":false,"properties":{
     "eq":{"type":"string"},"neq":{"type":"string"},"in":{"type":"array","items":{"type":"string"}},"nin":{"type":"array","items":{"type":"string"}},"null":{"type":"boolean"},
     "eqIgnoreCase":{"type":"string"},"neqIgnoreCase":{"type":"string"},
     "startsWith":{"type":"string"},"notStartsWith":{"type":"string"},"endsWith":{"type":"string"},"notEndsWith":{"type":"string"},
     "contains":{"type":"string"},"notContains":{"type":"string"},"containsIgnoreCase":{"type":"string"},"notContainsIgnoreCase":{"type":"string"}}},
  "numCmp":{"type":"object","additionalProperties":false,"properties":{
     "eq":{"type":"number"},"neq":{"type":"number"},"in":{"type":"array","items":{"type":"number"}},"nin":{"type":"array","items":{"type":"number"}},"null":{"type":"boolean"},
     "lt":{"type":"number"},"lte":{"type":"number"},"gt":{"type":"number"},"gte":{"type":"number"}}},
  "dateCmp":{"type":"object","additionalProperties":false,"properties":{
     "eq":{"$ref":"#/$defs/dv"},"neq":{"$ref":"#/$defs/dv"},"in":{"type":"array","items":{"$ref":"#/$defs/dv"}},"nin":{"type":"array","items":{"$ref":"#/$defs/dv"}},"null":{"type":"boolean"},
     "lt":{"$ref":"#/$defs/dv"},"lte":{"$ref":"#/$defs/dv"},"gt":{"$ref":"#/$defs/dv"},"gte":{"$ref":"#/$defs/dv"}}},
  "dv":{"type":"string","description":"ISO-8601 date/datetime or duration relative to now: 'P2W', '-P2W'"},
  "boolCmp":{"type":"object","additionalProperties":false,"properties":{"eq":{"type":"boolean"},"neq":{"type":"boolean"},"null":{"type":"boolean"}}},
  "relFilter":{"allOf":[{"$ref":"#/$defs/filter"}],"description":"nested filter on the related entity; to-many = 'some' by default"},
  "toMany":{"type":"object","additionalProperties":false,"properties":{
     "some":{"$ref":"#/$defs/filter"},"every":{"$ref":"#/$defs/filter"},"none":{"$ref":"#/$defs/filter"}}},
  "filter":{"type":"object","properties":{
     "and":{"type":"array","items":{"$ref":"#/$defs/filter"},"maxItems":50},
     "or":{"type":"array","items":{"$ref":"#/$defs/filter"},"maxItems":50}},
   "additionalProperties":{"oneOf":[{"$ref":"#/$defs/idCmp"},{"$ref":"#/$defs/strCmp"},{"$ref":"#/$defs/numCmp"},{"$ref":"#/$defs/dateCmp"},{"$ref":"#/$defs/boolCmp"},{"$ref":"#/$defs/toMany"},{"$ref":"#/$defs/relFilter"}]}}
 },
 "$ref":"#/$defs/filter"}
```
Comparator set (complete, matches `12-api-conventions.md`): all types `eq neq in nin null`; numbers/dates `lt lte gt gte`; strings `eqIgnoreCase neqIgnoreCase startsWith notStartsWith endsWith notEndsWith contains notContains containsIgnoreCase notContainsIgnoreCase`; relations nested, to-many `some` (default) / `every` / `none`; combinators `and` `or`; relative dates ISO-8601 durations on every date field; `custom_fields.<key>` filterable; `"me"` resolves to the viewer (for subscriptions: the subscriber).
Per-entity top-level keys (validated against a registry, unknown key => `validation_failed`):
- `issue`: `id identifier number title description priority estimate due_date start_date created_at updated_at started_at completed_at canceled_at archived_at state{type,name,id} team assignee assignees creator reporter parent children project milestone cycle labels components issue_type customer versions(affects/fix) origin origin_source import_job triage_state resolution visibility channel has_sla sla_state sla_due last_customer_reply_at customer customer.tier security_level requester demand.request_count demand.customer_count demand.revenue shared_with mentioned subscribers has_blockers custom_fields.<key>` (names as compiled by 02 section 6.1; `sla_due` = `issues.sla_next_due_at`, `demand.revenue` = `issues.demand_revenue_cents`, `customer` = `issues.customer_id`).
- `project`: `id name slug status health priority lead members teams labels start_date target_date started_at completed_at created_at updated_at progress_pct milestones dependencies custom_fields.<key>`.
- `customer` (names verified against 05 3.2): `id name slug status tier owner health_band health_score open_issue_count breached_open_count domains{domain} created_at updated_at`; financial keys (`arr_cents`, `contract_end`) are only accepted for actors holding `customer.financial.read`; no custom fields in v1. The `customer` filter is evaluated by the customers list endpoint, never as a customer-visibility predicate.
Example (issues): `{"and":[{"assignee":{"id":{"eq":"me"}}},{"state":{"type":{"in":["started","unstarted"]}}},{"or":[{"priority":{"lte":2,"neq":0}},{"due_date":{"lte":"P1W"}}]},{"labels":{"none":{"name":{"eq":"wontfix"}}}}]}`.
`security_level` (P04.3) takes `idCmp` (`security_level: {id: {in: [...]}}`, `{null: true}` for unrestricted only) plus key and name lookups; it is a filter field and an AST comparator on the already-visible set, so a user can only filter by levels they can see (unknown or invisible level ids behave like an empty set, no existence leak: invalid level ids and ids the viewer is not a member of return the same `validation_ok_empty` result). The field is rejected for entity types `project` and `customer`. Saved views and subscriptions that reference a level the owner later loses access to keep running, but evaluate with the **viewer's** predicate, so rows stay hidden; `view.new_match` notifications never count restricted rows the subscriber cannot see (06 notification rule). The security predicate itself is server-appended like the others below.
Server-appended and non-removable: permission predicate, security-level predicate (01 4.4, S1), customer visibility mode/`hide_from_customers_label_id`/`customers.visibility_filter` (ADR-008, R8.3).

### 9.8 Display options JSON Schema v1 (`saved_views.display`)
```json
{"v":1,
 "layout":"list",                       // list | table | board | timeline | graph
 "group_by":["status","assignee"],      // max 2: status assignee priority project cycle label customer issue_type component none
 "order_by":[{"field":"priority","dir":"asc"},{"field":"updated_at","dir":"desc"}],  // field "manual" uses sort_key
 "columns":[{"key":"priority","visible":true,"width":40},{"key":"title","visible":true,"width":null}],
 "show_sub_issues":false, "show_empty_groups":false, "density":"compact",   // compact | comfortable
 "collapsed_groups":["<group-id>"],
 "sub_issue_depth":1,                   // v1.1: int 0..5
 "board":{"swimlane":"assignee","column_by":"status","hide_empty_columns":false,"wip_limits":{"<status_id>":8},
          "card_fields":["priority","key","title","labels","assignee","due_date","estimate","sub_progress"],"collapsed_columns":["<status-or-group-id>"]},   // v1.1: wip_limits shape fixed, card_fields, collapsed_columns
 "table":{"frozen_columns":2},          // v1.1: int 0..3 (leftmost N visible columns)
 "timeline":{"zoom":"month","start_field":"start_date","end_field":"due_date"},
 "graph":{"edge_types":["blocks","relates"],"root":null},
 "projects":{"group_by":["status"],"columns":["lead","health","progress","target_date","teams","priority","labels"]}}
```
**v1.2 (batch 33 proposal, F08-U45, additive, `display_schema_version` stays 1; owner `ui/issue-list-surfaces.md` 5):** optional keys `completed_window` (`all`,`1d`,`7d`,`30d`,`current_cycle`,`none`; default `all`), `show_triage` (bool, default false), `nested_sub_issues` (`all`,`matching`,`hide`; default maps from `sub_issue_depth`), `group_order_dir` (`asc`,`desc`), `order_completed_by_recency` (bool), `hidden_groups` (group ids, per-user override only for shared views); `group_by[0]` also accepts `status_type`, `label_group`, `agent`; `order_by.field` also accepts `link_count`, `time_in_status`, `customer_count`, `customer_revenue`, `important_count`; column keys `creator`, `release`, `links`, `time_in_status`, `pull_requests`. Unknown keys keep the forward-compat rule below.
Rules: board and timeline need `group_by[0]` compatible; manual order only when `order_by[0].field='manual'` and grouping compatible (documented in `ui/issue-list.md` 3); unknown keys rejected, unknown column keys kept but ignored for forward-compat. **v1.1 (F08 R-F08-2, additive, `display_schema_version` stays 1)**: `sub_issue_depth` (0..5, default 1), `board.card_fields` (default as shown), `board.wip_limits` is `{"<status_id>": int >= 1}`, `board.collapsed_columns`, `table.frozen_columns` (0..3, default 2); all optional, old rows stay valid; `columns[].pinned` is not added; no `timeline.group_by_swimlane`.

### 9.9 `saved_view_user_state` (F08 R-F08-1)
**Tier:** launch

Purpose: per-user override of display options so a user can change grouping, columns or density on a shared or system view without editing it. [std without `id`] [ver]: PK `(workspace_id, saved_view_id, user_id)`; `saved_view_id` composite FK `(workspace_id, saved_view_id) -> saved_views(workspace_id, id)` ON DELETE CASCADE; `user_id` FK users (`workspace_members`, user reference, 17c); `display jsonb not null` (partial display options v1.1, only overridden keys; `check (jsonb_typeof(display)='object' and octet_length(display::text) <= 16384)`); `display_schema_version smallint not null default 1`; `collapsed_groups jsonb not null default '[]'` (kept apart so frequent collapse toggles do not change `display`); `version int not null default 1` (optimistic concurrency); `created_at`, `updated_at`. Index `(workspace_id, user_id)`. RLS standard; the API reads and writes only the caller's own row. Retention: removed with the view (cascade, also on purge of a soft-deleted view) and with the membership (`reassign_user`: target's row kept, source's dropped). Realtime: sync entity `view_user_state`, audience self (addenda F08-events). Events: none; no `planning_events` row (personal preference). Permission: baseline `view.read` on the parent view.


**Columns of `saved_view_user_state`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| display | jsonb | no |  |  |
| display_schema_version | smallint | no | 1 |  |
| collapsed_groups | jsonb | no | '[]' |  |
| version | int | no | 1 |  |
| created_at | timestamptz | no |  |  |
| updated_at | timestamptz | no |  |  |
| saved_view_id | uuid | no |  | PK (part 2) |
| user_id | uuid | no |  | PK (part 3) |

PK `(workspace_id, saved_view_id, user_id)`.
FK:
- `(workspace_id, saved_view_id) -> saved_views(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, user_id)`

## 10. Tables: favorites and recents

### 10.1 `favorites`
**Tier:** launch

[std]: `user_id` FK users; `target_type text not null check in ('issue','project','view','dashboard','document','cycle','team','kb_article','customer','roadmap')` (`view` = `saved_views`, as in the catalogue; the catalogue's `favorite.added` enum lists only issue/view/project/dashboard/team/document, the extension is registered in addenda 04-events); `target_id uuid not null` (no FK: polymorphic; cleaned by `<entity>.deleted` consumer, dangling rows skipped on read); `sort_key text collate "C" not null`; `folder_id uuid null` (batch 33 proposal: replaces the reserved text column `folder`, which was always null, so no data backfill; composite FK to `favorite_folders` (10.1b), root = null). Unique `(user_id, target_type, target_id)`. Index `(workspace_id, user_id, sort_key, id)` : sidebar Favorites; `(workspace_id, target_type, target_id)` : cleanup. Max 200 per user (service). Retention: user deletion; cleanup consumer. Events: `favorite.added`, `favorite.removed`, `favorite.reordered` (catalogue 3.12, outbox + user-channel realtime only). Permission: baseline `me.favorites.manage` (every member type); target read permission re-checked on render.


**Columns of `favorites`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| user_id | uuid | no |  | (assumed: nullability) |
| target_type | text | no |  | check in ('issue','project','view','dashboard','document','cycle','team','kb_article','customer','roadmap') |
| target_id | uuid | no |  |  |
| sort_key | text | no |  | collate "C" |
| folder_id | uuid | yes |  | batch 33: FK `(workspace_id, folder_id) -> favorite_folders(workspace_id, id)` ON DELETE SET NULL (folder removal returns items to the root); replaces the reserved `folder` text column |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(user_id, target_type, target_id)`.
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, folder_id) -> favorite_folders(workspace_id, id)` ON DELETE SET NULL (batch 33)
No FK (by design): `target_id` is polymorphic (see `target_type`), no FK; cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read.
Indexes:
- `(workspace_id, user_id, sort_key, id)` : sidebar Favorites
- `(workspace_id, target_type, target_id)` : cleanup. Max 200 per user (service)
- `(workspace_id, folder_id)` where folder_id is not null : folder contents and folder delete (batch 33)

### 10.1b `favorite_folders`
**Tier:** launch

Batch 33 proposal (W1B7-F1, F09-27): one level of folders in the sidebar Favorites section (`ui/issue-list-surfaces.md` 1.2). [std]: `user_id` FK users; `name text not null` (1..60 chars); `sort_key text collate "C" not null` (one ordering space shared with root favorites); unique `(user_id, lower(name))`; max 50 per user (service). A folder cannot hold a folder. Retention: user deletion; deleting a folder sets `favorites.folder_id` to null for its items (never deletes favorites). Events: `favorite_folder.created`, `favorite_folder.updated`, `favorite_folder.deleted` (bookkeeping, `catalogs/addenda/M01-events.md`). Permission: baseline `me.favorites.manage`.

**Columns of `favorite_folders`**

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| user_id | uuid | no |  | owner |
| name | text | no |  | 1..60 chars |
| sort_key | text | no |  | collate "C" |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(user_id, lower(name))`.
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, user_id, sort_key, id)` : sidebar Favorites root order

### 10.2 `recent_items`
**Tier:** launch

PK(user_id, target_type, target_id). Columns: `workspace_id`, `user_id`, `target_type text` (same list as favorites), `target_id uuid`, `visited_at timestamptz not null default now()`, `visit_count int not null default 1`. Index `(workspace_id, user_id, visited_at desc, target_type, target_id)` : `O I` recents, command menu empty input, clock icon. Write path: client batches; server upserts at most once per 60 s per (user,target) (`ON CONFLICT DO UPDATE ... WHERE visited_at < now()-interval '60 s'`) to bound write volume at 10k users. Retention: keep 100 newest per user, pruned by daily job (and 90 days max age). Offline-first copy lives in IndexedDB. Events none. Permission baseline `me.favorites.manage`. RLS standard.


**Columns of `recent_items`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| user_id | uuid | no |  | PK (part 1) |
| target_type | text | no |  | PK (part 2); same value list as `favorites.target_type` |
| target_id | uuid | no |  | PK (part 3) |
| visited_at | timestamptz | no | now() |  |
| visit_count | int | no | 1 |  |

PK `(user_id, target_type, target_id)`.
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
No FK (by design): `target_id` is polymorphic (same list as favorites), no FK; pruned by daily job.
Indexes:
- `(workspace_id, user_id, visited_at desc, target_type, target_id)`

### 10.3 `recent_searches`
**Tier:** launch

[std without updated_at semantic]: `user_id`, `query text not null` (<= 500), `filters jsonb null` (chips, v1 `{"v":1,"types":["issue"],"filter":{...}}`), `result_count int null`. Unique `(user_id, md5(query))` upsert bumping `created_at`. Index `(workspace_id, user_id, created_at desc)`. Retention: newest 20 per user. Privacy: never shared; excluded from exports of other users. Events none. Permission baseline `me.favorites.manage`.


**Columns of `recent_searches`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (assumed: no id in the prose; added because the row is not a pure join table) |
| workspace_id | uuid | no |  | tenant key |
| user_id | uuid | no |  | FK users |
| query | text | no |  | <= 500 chars |
| filters | jsonb | yes |  | chips, v1 `{"v":1,"types":["issue"],"filter":{...}}` |
| result_count | int | yes |  |  |
| created_at | timestamptz | no | now() | bumped on upsert |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(user_id, md5(query))` (upsert bumping `created_at`).
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, user_id, created_at desc)` : recent searches list (newest 20 kept per user)

## 11. Tables: dashboards

### 11.1 `dashboards`
**Tier:** launch

[std] [soft] [ver] [actor]:

| Column | Type | Null / default | Notes |
|---|---|---|---|
| kind | text | not null default `'custom'` | check in (`builtin`,`custom`,`template`). `builtin` = seeded rows (system_key below), read-only, clone to edit; `template` = role template (not shown in lists, cloned to users) |
| system_key | text | null | builtin: `team_health`, `cycle`, `sla`, `support`, `customer`, `time`; template: `tpl_developer`, `tpl_product`, `tpl_support_lead`, `tpl_ops`; unique per workspace when set |
| name | text | not null | 1-120 |
| description | text | null | |
| owner_id | uuid | null | FK users; null for builtin/template (user reference, 17c) |
| scope | text | not null default `'personal'` | check in (`personal`,`team`,`workspace`) |
| team_id | uuid | null | iff scope=`team` |
| cloned_from_id | uuid | null | FK dashboards; unique `(owner_id, cloned_from_id) where cloned_from_id is not null and kind='custom'` makes template provisioning idempotent |
| layout | jsonb | not null default `'{"v":1,"cols":12,"row_height":40}'` | grid settings (schema 11.6) |
| global_filters | jsonb | not null default `'{}'` | defaults of the global filter bar (schema 11.6) |
| refresh_s | int | not null default 300 | check in (0,30,60,300); 0 = off |
| widget_count | int | not null default 0 | maintained by trigger; check `<= 30` (workspace setting `dashboards.max_widgets` also enforced in service) |
| is_tv_ready | bool | not null default true | |
| sort_key | text collate "C" | not null | |
| search | tsvector | generated (simple name||description) | |

Constraints: `(scope='team') = (team_id is not null)`; `(kind='custom') = (owner_id is not null or scope<>'personal')`. 50 dashboards per user: `BEFORE INSERT` service check under `pg_advisory_xact_lock(hashtextextended(owner_id::text,0))`.
Indexes: `(workspace_id, scope, kind, sort_key, id) where deleted_at is null` : /dashboards list tabs; `(workspace_id, owner_id, sort_key, id) where deleted_at is null` : mine; `(workspace_id, team_id, sort_key) where scope='team' and deleted_at is null`; unique `(workspace_id, system_key) where system_key is not null`; GIN search.
RLS standard. Retention: soft delete 30 d.
Events (catalogue 3.12): `dashboard.created`, `dashboard.updated`, `dashboard.deleted`, `dashboard.shared` (grants added/removed in one event), `dashboard.cloned` (addenda 04-events; role-template provisioning and "Duplicate"). History in `planning_events` (`entity_kind='dashboard'`, catalogue store `dashboard_events`). Webhooks: none. Permissions: `dashboard.read`, `dashboard.create`, `dashboard.edit`, `dashboard.delete`, `dashboard.share`, `dashboard.share_link.manage` (TV tokens), `dashboard.schedule.manage`, `dashboard.template.manage` (addenda 04-permissions). Entitlement `dashboards` (Free) with advanced widget types gated by `dashboards_adv` (proposed in 17b). Data inside widgets is always limited by the viewer's own issue/customer permissions (query spec carries the viewer visibility predicate).

### 11.2 `dashboard_widgets`
**Tier:** launch

[std] [ver]: `dashboard_id` FK (on delete cascade via service/soft); `type text not null` (registry key, check list in 11.5); `title text null`; `x smallint not null`, `y int not null`, `w smallint not null`, `h smallint not null` (12-col grid, checks `0<=x<12`, `w between 1 and 12`, `h between 1 and 24`, `x+w<=12`); `config jsonb not null` (schema per type, 11.5); `config_schema_version smallint not null default 1`; `cache_ttl_s int not null default 60` (check 0..3600); `timeout_ms int not null default 4000` (check 500..10000). Index `(workspace_id, dashboard_id, y, x)` : load dashboard; `(workspace_id, type)` : plan/entitlement audit. Trigger maintains `dashboards.widget_count`, rejects the 31st. Events: `dashboard_widget.created`, `dashboard_widget.updated`, `dashboard_widget.deleted` (catalogue names; no webhooks). Permission `dashboard.edit`; types `flow`, `sla`, `customer`, `time` need entitlement `dashboards_adv` (17b) and `customer` additionally `analytics.query` at customer scope.


**Columns of `dashboard_widgets`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| dashboard_id | uuid | no |  | (assumed: nullability) |
| type | text | no |  |  |
| title | text | yes |  |  |
| x | smallint | no |  |  |
| y | int | no |  |  |
| w | smallint | no |  |  |
| h | smallint | no |  |  |
| config | jsonb | no |  |  |
| config_schema_version | smallint | no | 1 |  |
| cache_ttl_s | int | no | 60 |  |
| timeout_ms | int | no | 4000 |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, dashboard_id) -> dashboards(workspace_id, id)`
Indexes:
- `(workspace_id, dashboard_id, y, x)` : load dashboard
- `(workspace_id, type)`

### 11.3 `dashboard_shares`
**Tier:** GA

[std] [actor]: `dashboard_id` FK; `target_type text not null check in ('user','group','role','team','workspace','customer')`; `target_id uuid null`; `permission text not null default 'view' check in ('view','edit')`. Unique `(dashboard_id, target_type, coalesce(target_id,NIL))`. Index `(workspace_id, target_type, target_id, dashboard_id)`. Same rules/trigger pattern as `saved_view_shares` (customer share => view only and only for dashboards flagged customer-safe by a service check that every widget source is `customer`/`filter_list` with customer visibility). Events `dashboard.shared`. Permission `dashboard.share`.


**Columns of `dashboard_shares`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| dashboard_id | uuid | no |  | (assumed: nullability) |
| target_type | text | no |  | check in ('user','group','role','team','workspace','customer') |
| target_id | uuid | yes |  |  |
| permission | text | no | 'view' | check in ('view','edit') |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(dashboard_id, target_type, coalesce(target_id,NIL))`.
FK:
- `(workspace_id, dashboard_id) -> dashboards(workspace_id, id)`
No FK (by design): `target_id` is polymorphic (`target_type`), validated by service like `saved_view_shares`.
Indexes:
- `(workspace_id, target_type, target_id, dashboard_id)`

### 11.4 `dashboard_schedules` and `dashboard_schedule_runs`
**Tier:** GA

`dashboard_schedules` [std] [actor] [soft]: `dashboard_id` FK; `name text`; `cron text not null` (5-field, validated; min interval 1 h) with `timezone text not null` (IANA); `format text not null check in ('png','pdf','csv')`; `recipients jsonb not null` v1 `{"v":1,"users":["<id>"],"groups":["<id>"],"emails":["x@y.z"],"slack_channel_route_ids":[],"teams_channel_route_ids":[]}` (external emails only if workspace policy allows, max 50 recipients); `widget_ids uuid[] null` (csv: per widget); `global_filters jsonb not null default '{}'`; `run_as_user_id uuid not null` FK users (data is rendered with THIS user's permissions; recipients without access are not given extra data because content is rendered once as run_as user: warning in UI, and recipients must be internal unless `run_as` is a customer-safe role); `is_enabled bool not null default true`; `next_run_at timestamptz not null`; `last_run_at timestamptz null`; `lang text null` (render language, null = run-as user's), `consecutive_failures int not null default 0`, `last_status text null` (auto-disable after 3 consecutive failures; F23 R-F23-2). Indexes `(next_run_at) where is_enabled and deleted_at is null` (scheduler scans, cross-workspace by job role); `(workspace_id, dashboard_id)`. EventBridge Scheduler tick every minute calls the `draqen_system` claim function `planning.claim_due_schedules(limit)` (`FOR UPDATE SKIP LOCKED`, cross-tenant), which enqueues a `jobs` row per due schedule (domain 06).
`dashboard_schedule_runs` (partitioned monthly by `created_at`; PK `(created_at, id)`): `id uuid`, `workspace_id`, `schedule_id` FK, `status text check in ('queued','rendering','sent','failed','skipped')`, `file_id uuid null`, `error text null`, `duration_ms int`, `scheduled_for timestamptz not null`, `bytes int null`, `widgets_total int not null default 0`, `hidden_state text null` (F23 R-F23-3; run idempotency is carried by `jobs.idempotency_key`, a unique index cannot hold the partition key), `created_at timestamptz not null default now()`. Index `(workspace_id, schedule_id, created_at desc)`. Retention: 90 days (drop partitions), rendered files expire in 30 days. Events: `dashboard_schedule.created`, `dashboard_schedule.updated`, `dashboard_schedule.deleted`, `report_run.completed`, `report_run.failed` (catalogue; `dashboard_schedule_runs` is the catalogue store `report_runs`). Permission `dashboard.schedule.manage`; plan entitlement `scheduled_reports` (Plus). Delivery uses 06 `jobs` kind `dashboard.report`, 06 `channel_routes` for Slack/Teams, files with purpose `dashboard_report` (02, R20). 06's `export_schedules` keep only `kind='view'` (06 resolved request 04); dashboard report schedules live only in `dashboard_schedules`.


`dashboard_schedules` [no-std]:

**Columns of `dashboard_schedules`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| dashboard_id | uuid | no |  | (assumed: nullability) |
| name | text | yes |  | (assumed: nullability) |
| cron | text | no |  |  |
| timezone | text | no |  |  |
| format | text | no |  | check in ('png','pdf','csv') |
| recipients | jsonb | no |  |  |
| widget_ids | uuid[] | yes |  |  |
| global_filters | jsonb | no | '{}' |  |
| run_as_user_id | uuid | no |  |  |
| is_enabled | boolean | no | true |  |
| next_run_at | timestamptz | no |  |  |
| last_run_at | timestamptz | yes |  |  |
| lang | text | yes |  |  |
| consecutive_failures | int | no | 0 |  |
| last_status | text | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, run_as_user_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, dashboard_id) -> dashboards(workspace_id, id)`
Indexes:
- `(next_run_at) WHERE is_enabled and deleted_at is null`
- `(workspace_id, dashboard_id)`

`dashboard_schedule_runs` [no-std]:

**Columns of `dashboard_schedule_runs`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (part 2) |
| workspace_id | uuid | no |  |  |
| schedule_id | uuid | no |  | (assumed: nullability) |
| status | text | no |  | CHECK in (`queued`,`rendering`,`sent`,`failed`,`skipped`) |
| file_id | uuid | yes |  | FK files; file purpose is dashboard_report |
| error | text | yes |  |  |
| duration_ms | int | yes |  |  |
| scheduled_for | timestamptz | no |  |  |
| bytes | int | yes |  |  |
| widgets_total | int | no | 0 |  |
| hidden_state | text | yes |  |  |
| created_at | timestamptz | no | now() | PK (part 1); partition key (monthly) |

PK `(created_at, id)`. Range-partitioned monthly on `created_at` (partition key is part of the PK); run idempotency is carried by `jobs.idempotency_key` because a unique index cannot hold the partition key.
FK:
- `(workspace_id, file_id) -> files(workspace_id, id)`
- `(workspace_id, schedule_id) -> dashboard_schedules(workspace_id, id)` ON DELETE CASCADE
Indexes:
- `(workspace_id, schedule_id, created_at desc)`

### 11.5 Widget type registry and config schemas
`type` check list: `distribution`, `trend`, `burndown`, `velocity`, `flow`, `sla`, `filter_list`, `customer`, `time`, `kpi`. Registry lives in code (`internal/analytics/widgets`), each entry declares: JSON Schema of `config`, supported global filters, analytics `source`, minimum plan, drill-down target, CSV columns.
Common `config` base (v1): 
```json
{"v":1,"source":"issues",                   // issues | cycles | sla | time | customers (maps to rollup tables)
 "filter":{},                               // filter AST v1 (section 9.7), AND-ed with global filters
 "metric":{"agg":"count","field":null},     // count | sum | avg | p50 | p90 | p95 | min | max ; field: estimate | lead_time | cycle_time | logged_s ...
 "group_by":["status_category"],            // max 2; dimensions allowed per source
 "date_range":{"preset":"last_30d"},        // last_7d|last_30d|last_90d|this_cycle|last_cycle|ytd | {"from":"2026-01-01","to":"2026-03-31"}
 "granularity":"day",                       // day|week|month (trend types)
 "compare":{"mode":"previous_period"},      // none | previous_period | previous_year
 "chart":"bar",                             // widget specific
 "bind_global":["team","project","assignee","customer","date_range","label"],
 "thresholds":[{"gte":10,"color":"red"}],   // kpi
 "limit":50}
```
Per type specifics: `distribution` `chart in (bar,donut,table)`, `group_by` required; `trend` `chart in (line,area,bar)`, `granularity` required, `series` metrics (created/completed/open); `burndown` `{"cycle":"current|<id>|last","mode":"burndown|burnup","unit":"count|estimate"}` (source cycles); `velocity` `{"last_n_cycles":6,"unit":"estimate"}`; `flow` `{"kind":"cfd|cycle_time|lead_time|throughput|aging","percentiles":[50,85,95]}`; `sla` `{"kind":"compliance|breaches|response_time|at_risk","metric":"first_response|resolution|triage","policy_ids":[],"priority":[]}` (reads this domain's `sla_stats_daily`, 12.5; `metric` defaults to `first_response`; needs `sla.report.read`; the live part of `at_risk` reads `issues.sla_state`); `filter_list` `{"columns":["key","title","status","assignee"],"order_by":[...],"limit":20}` (live query, not rollup); `customer` `{"kind":"top_by_open|health|csat|requests_trend|top_requested","limit":10}` (needs `dashboards_adv` and `analytics.query` at scope `customer`; `top_requested` is a live query ordered by `issues.demand_customer_count` / `issues.demand_revenue_cents` (filter field `demand.revenue`), using 02's demand indexes `ix_issues_team_demand` / `ix_issues_ws_demand_rev`); `time` `{"kind":"logged_by_user|by_project|billable_split","unit":"hours"}`; `kpi` `{"value":{"metric":{...}},"compare":{...},"sparkline":true}`.
Example widget row: `type='trend'`, `x=0,y=0,w=6,h=4`, `config={"v":1,"source":"issues","metric":{"agg":"count"},"series":[{"key":"created"},{"key":"completed"}],"date_range":{"preset":"last_90d"},"granularity":"week","bind_global":["team","project","assignee","label"],"chart":"line"}`.
**Restricted-issue contract (S1, P04.1).** Every registry entry adds `hidden_basis` (the measure the hidden figure is computed on, 12.10) and every widget response carries `visible_count` and `hidden_count` next to its data. UI annotation (keys in the `analytics.hidden.*` namespace of 03's `ui_string_overrides`/language packs; `{count}` is ICU plural):
| Key | English text | Where |
|---|---|---|
| `analytics.hidden.annotation` | `{count, plural, one {# restricted issue you cannot see} other {# restricted issues you cannot see}}` | muted caption (secondary text colour, lock icon) directly under the widget's total: under the KPI value, under the chart legend/footer for distribution, trend, burndown, flow, sla, customer, time; under the table for `filter_list` |
| `analytics.hidden.annotation_short` | `+{count} restricted` | KPI tile and TV mode (compact) |
| `analytics.hidden.tooltip` | `Restricted issues are not included in these figures. Only their number is shown, never titles or breakdowns.` | tooltip of the caption |
| `analytics.hidden.unavailable` | `Restricted issue count is not available for this filter.` | shown (muted) only in the widget settings preview and the widget menu "Data info", never on the tile |
| `analytics.hidden.csv_visible` | `Visible issues` | totals CSV column header |
| `analytics.hidden.csv_hidden` | `Restricted issues not visible to you` | totals CSV column header |
Rules: the caption renders only when `hidden.state='shown'` and `hidden_count > 0`; it is a single number, never per bar/slice/point, never clickable (no drill-down, no temporary view: `POST /v1/views/temp` cannot select restricted rows the viewer cannot see); no caption for viewers whose `hidden.state` is `not_applicable` (customers, guests, link principals, TV tokens, override users) or `off`. Chart totals, percentages and axis maxima use `visible_count` data only, so the caption never changes the chart.
**CSV split.** Widget CSV downloads and scheduled `format='csv'` reports (11.4) keep the existing per-widget file `<widget>.csv` with visible rows only (column set unchanged) and add one totals file `<widget>.totals.csv` (a single row: `scope,visible_count,hidden_count,hidden_state,as_of`, headers from `analytics.hidden.csv_*` in the recipient language of the run) so the main file stays machine-pivotable; zip bundles contain both; the REST `Accept: text/csv` form returns `X-Visible-Count`/`X-Hidden-Count` headers and `?include=totals` returns the totals file. `hidden_count` is empty when state is not `shown`. PNG/PDF renders embed the caption. Scheduled runs evaluate everything as `run_as_user_id` (11.4), so the figure is the run-as user's; the schedule editor warns that recipients see that user's counts.
Drill-down: clicking a point calls `POST /v1/views/temp` creating a short-lived unsaved view (not persisted; encoded filter `filter AND dimension value AND date bucket`) and opens the issue list.

### 11.6 Dashboard JSON schemas
`dashboards.layout` v1: `{"v":1,"cols":12,"row_height":40,"compact":"vertical"}`. `dashboards.global_filters` v1: `{"v":1,"team":["<id>"],"project":[],"assignee":["me"],"customer":[],"label":[],"date_range":{"preset":"last_30d"}}`; each dimension is optional, viewer may change them in the filter bar without saving (query-string state), owner may save as default. Widgets receive only the dimensions listed in their `bind_global` and supported by their source (otherwise the bar shows the widget as "not filtered" with an icon).

### 11.7 `dashboard_role_templates`
**Tier:** GA

Purpose: auto-provision dashboards to people by role. [std]: `role_id uuid not null` FK roles (domain 01), `dashboard_id uuid not null` FK dashboards (kind `template`), `auto_provision bool not null default true`, `set_as_home bool not null default false` (feeds the default home per role: service writes `user_prefs.default_home='dashboard'` and `user_prefs.default_home_ref_id = dashboard id`, 03 3.34, polymorphic, no FK; this domain nulls it when the dashboard is deleted), `sort_key`. Unique(role_id, dashboard_id). Index `(workspace_id, role_id)`; `(workspace_id, dashboard_id)` : cascade on dashboard delete (F23 R-F23-4). Provisioning: on first sign-in or `role_assignment.created`, for each template with `auto_provision`, `INSERT ... ON CONFLICT (owner_id, cloned_from_id) DO NOTHING` a clone (kind `custom`, personal). Blueprint application (domain 03, `blueprints.dashboards[{preset}]`) calls `dashboards.ApplyPreset(key)` which creates the templates/builtins and these rows; accepted preset keys are the `system_key` values of section 16 plus `support_overview` (alias of the Support blueprint set `support` + `sla` + `customer`, see 17a). Events: `dashboard.cloned`. Permission `dashboard.template.manage`.
(Built-in dashboards, share links and TV tokens: built-ins = `kind='builtin'`, share/TV = `share_links` with target_type `dashboard`, section 8.)


**Columns of `dashboard_role_templates`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| role_id | uuid | no |  |  |
| dashboard_id | uuid | no |  |  |
| auto_provision | boolean | no | true |  |
| set_as_home | boolean | no | false |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| sort_key | text | no |  | collate "C" (assumed: listed in the prose without a type) |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(role_id, dashboard_id)`.
FK:
- `(workspace_id, role_id) -> roles(workspace_id, id)`
- `(workspace_id, dashboard_id) -> dashboards(workspace_id, id)`
Indexes:
- `(workspace_id, role_id)`
- `(workspace_id, dashboard_id)`

### 11.8 `bi_credentials` (F23 R-F23-1)
**Tier:** later

Purpose: registry of read-only BI login roles of the `reporting` schema (6/S2); the password is never stored (shown once at creation or rotation). [std] [actor]: `label text not null` (1-80); `role_name text not null` (unique, `'rpt_' || 16 hex of id`); `created_by_id uuid not null` FK users (17c); `expires_at timestamptz not null` (`<= created_at + 366 days`); `allowed_cidrs cidr[] not null default '{}'` (empty = any; enforced by the allow-list sync job); `include_restricted bool not null default false` (S1: restricted rollup rows only when true and the role is member of `draqen_reporting_restricted`); `revoked_at timestamptz null`, `revoked_by_id uuid null` FK users; `last_used_at timestamptz null`. Constraints: unique `(workspace_id, id)`, unique `(role_name)`. Indexes `(workspace_id, created_at desc)`; `(expires_at) where revoked_at is null`. RLS standard. Retention key `planning.bi_credentials`: revoked rows 180 d. Limit setting `bi.max_credentials`. Events (addenda F23-events): `bi_credential.created`, `.rotated`, `.revoked` (audited). Permission/entitlement: `bi_access` (F23). The DDL of F23 8.8 is the build reference; the `reporting` views and `role_workspace` stay in F23 (`planning/097`).


**Columns of `bi_credentials`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| label | text | no |  |  |
| role_name | text | no |  |  |
| created_by_id | uuid | no |  |  |
| expires_at | timestamptz | no |  |  |
| allowed_cidrs | cidr[] | no | '{}' |  |
| include_restricted | boolean | no | false |  |
| revoked_at | timestamptz | yes |  |  |
| revoked_by_id | uuid | yes |  |  |
| last_used_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| created_by_type | text | no | 'user' | standard column |

PK `(id)`.
Unique `(workspace_id, id)`.
Unique `(role_name)`.
FK:
- `(workspace_id, created_by_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, revoked_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, created_at desc)`
- `(expires_at) WHERE revoked_at is null`

## 12. Tables: analytics rollups

Principles: (1) rollups hold only additive measures, so any dimension can be summed away; (2) one writer per table (the rollup job role `draqen_rollup`, dashboards read via `draqen_app`); (3) day boundaries use `workspaces` regional timezone (`workspace_regional.timezone`, domain 03) captured in `stat_date`; if the timezone changes the old days stay as they were (documented limitation); (4) dimension columns are NOT NULL with `NIL` sentinel; (5) all are `RLS standard` and have no soft delete; (6) all read paths filter by `workspace_id` and the viewer visibility predicate cannot be applied to rollups, so rollups carry **permission-safe dimensions only** and the query planner downgrades to live queries when the viewer has restricted visibility (customers, private teams, hidden-label rules): see 12.9. **S1 (P04.1): every issue-derived rollup family carries `security_level_id uuid not null default NIL` as a PK dimension** (NIL = unrestricted issue; no FK, rows outlive archived levels), because the security predicate cannot be applied to pre-aggregated rows but a level set can: the planner restricts `security_level_id` to the viewer's visible levels and computes the separate hidden figure (12.10). Rule for all tables below: when a block lists a PK, `security_level_id` is the last PK column (12.1-12.6) unless stated otherwise; measures are unchanged.

Status category values used by rollups = `statuses.category` (domain 03): `triage`, `backlog`, `unstarted`, `started`, `completed`, `canceled`.

### 12.1 `daily_issue_stats` (L0, full grain)
**Tier:** launch

Monthly range-partitioned by `stat_date` (partition key in PK). PK `(workspace_id, stat_date, team_id, project_id, assignee_id, issue_type_id, priority, status_id, security_level_id)` (S1).
| Column | Type | Notes |
|---|---|---|
| workspace_id | uuid not null | |
| stat_date | date not null | workspace-timezone date |
| team_id | uuid not null | real id |
| project_id, assignee_id | uuid not null default NIL | primary assignee; NIL = none |
| issue_type_id | uuid not null | |
| priority | smallint not null | 0..4 |
| status_id | uuid not null | |
| security_level_id | uuid not null default NIL | `issues.security_level_id` (02) at event/recompute time, NIL = unrestricted; a level change moves the issue's stock and flow rows to the new level: both dates are marked dirty by `issue.security_level_changed` (dimension-change dirty marker, same pattern as 12.5). Flow events keep the level at event time (a created-then-restricted issue contributes its `created_count` to the level it had on the day), which is exactly what the visible/hidden split needs |
| status_category | text not null | denormalised, check list above |
| stock_count | int not null default 0 | issues in this combination at END of day (open and closed; closed ones in `completed/canceled` categories age out of stock after 90 days, see 12.8) |
| stock_estimate | numeric(14,2) not null default 0 | sum of estimate points |
| created_count, started_count, completed_count, canceled_count, reopened_count | int not null default 0 | flow events that day, attributed to the dimensions at event time |
| completed_estimate | numeric(14,2) not null default 0 | |
| lead_time_sum_s, cycle_time_sum_s | bigint not null default 0 | summed over `completed_count` (created->completed, started->completed) |
| lead_time_hist, cycle_time_hist | int[] (len 16) not null | counts per log2 bucket of hours (<1h, <2h, ... >=16384h); additive; percentile estimates by interpolation |
| computed_at | timestamptz not null default now() | |
Indexes: PK; `(workspace_id, team_id, stat_date)` : team trend (most widgets); `(workspace_id, project_id, stat_date) where project_id <> NIL` : project widgets; `(workspace_id, assignee_id, stat_date) where assignee_id <> NIL` : workload.
Size: <= ~3k rows/day active workspace worst case => ~1.1M rows/yr, ~900 days kept (D-plan-4) ~3M rows; a 90-day team trend reads <= 270k rows worst case, typically <20k.

### 12.2 `daily_issue_stats_team` (L1, coarse)
**Tier:** GA

PK `(workspace_id, stat_date, team_id, issue_type_id, priority, status_category, security_level_id)`; same measure columns as 12.1 (no `status_id`/`project_id`/`assignee_id`). Written by the same job as a re-aggregation of the touched day. Index PK only. ~100 rows/team/day. Serves KPI, trend, distribution-by-category, CFD by category, burn rates: the planner picks L1 whenever the spec's dimensions are covered (target 8-widget dashboard < 1.5 s, each widget <= 100 ms on L1).


**Columns of `daily_issue_stats_team`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2); workspace-timezone day |
| team_id | uuid | no |  | PK (part 3) |
| issue_type_id | uuid | no |  | PK (part 4) |
| priority | smallint | no |  | PK (part 5); 0..4 |
| status_category | text | no |  | PK (part 6) |
| security_level_id | uuid | no |  | PK (part 7); NIL = unrestricted (S1) |
| stock_count | int | no | 0 | measures: same definitions as `daily_issue_stats` (12.1); (defaults assumed) |
| stock_estimate | numeric(14,2) | no | 0 |  |
| created_count | int | no | 0 |  |
| started_count | int | no | 0 |  |
| completed_count | int | no | 0 |  |
| canceled_count | int | no | 0 |  |
| reopened_count | int | no | 0 |  |
| completed_estimate | numeric(14,2) | no | 0 |  |
| lead_time_sum_s | bigint | no | 0 |  |
| cycle_time_sum_s | bigint | no | 0 |  |
| lead_time_hist | int[] | no |  | log2 hour buckets, additive |
| cycle_time_hist | int[] | no |  | log2 hour buckets, additive |
| computed_at | timestamptz | no | now() |  |

PK `(workspace_id, stat_date, team_id, issue_type_id, priority, status_category, security_level_id)`.
No FK (by design): rollup table: dimension ids are kept after the dimension row is deleted or archived (history must not change), so no FKs by design; written only by the rollup job.
RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).

### 12.3 `daily_issue_stats_by_label`
**Tier:** GA

PK `(workspace_id, stat_date, team_id, label_id, status_category, priority, security_level_id)`; measures: `stock_count`, `created_count`, `completed_count`, `canceled_count` (an issue with k labels counts in k rows; never summed across labels). Index PK + `(workspace_id, label_id, stat_date)`.


**Columns of `daily_issue_stats_by_label`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2) |
| team_id | uuid | no |  | PK (part 3) |
| label_id | uuid | no |  | PK (part 4); an issue with k labels counts in k rows, never summed across labels |
| status_category | text | no |  | PK (part 5) |
| priority | smallint | no |  | PK (part 6) |
| security_level_id | uuid | no |  | PK (part 7); NIL = unrestricted |
| stock_count | int | no | 0 | (defaults assumed) |
| created_count | int | no | 0 |  |
| completed_count | int | no | 0 |  |
| canceled_count | int | no | 0 |  |
| computed_at | timestamptz | no | now() | (assumed) |

PK `(workspace_id, stat_date, team_id, label_id, status_category, priority, security_level_id)`.
No FK (by design): rollup table: dimension ids are kept after the dimension row is deleted or archived (history must not change), so no FKs by design; written only by the rollup job.
Indexes:
- `(workspace_id, label_id, stat_date)` : label trend widgets
RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).

### 12.4 `daily_issue_stats_by_customer`
**Tier:** GA

PK `(workspace_id, stat_date, customer_id, team_id, status_category, priority, security_level_id)`; measures: `stock_count`, `created_count`, `completed_count`, `canceled_count`, `reopened_count`, `lead_time_sum_s bigint`, `lead_time_hist int[16]`. Index PK + `(workspace_id, customer_id, stat_date)`. Customer visibility not applicable (staff dashboards only; customer-dimension widgets need `analytics.query` at scope `customer`).


**Columns of `daily_issue_stats_by_customer`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2) |
| customer_id | uuid | no |  | PK (part 3) |
| team_id | uuid | no |  | PK (part 4) |
| status_category | text | no |  | PK (part 5) |
| priority | smallint | no |  | PK (part 6) |
| security_level_id | uuid | no |  | PK (part 7); NIL = unrestricted |
| stock_count | int | no | 0 | (defaults assumed) |
| created_count | int | no | 0 |  |
| completed_count | int | no | 0 |  |
| canceled_count | int | no | 0 |  |
| reopened_count | int | no | 0 |  |
| lead_time_sum_s | bigint | no | 0 |  |
| lead_time_hist | int[] | no |  | 16 log2 hour buckets (`int[16]`), additive |
| computed_at | timestamptz | no | now() | (assumed) |

PK `(workspace_id, stat_date, customer_id, team_id, status_category, priority, security_level_id)`.
No FK (by design): rollup table: dimension ids are kept after the dimension row is deleted or archived (history must not change), so no FKs by design; written only by the rollup job.
Indexes:
- `(workspace_id, customer_id, stat_date)` : per-customer trend
RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).

### 12.5 `sla_stats_daily` (SLA rollup, owned here, S1)
**Tier:** GA

Owned by this domain (rollup family, single writer `draqen_rollup`). 05 owns no SLA rollup table: it supplies only the source rows and events listed under "Sources". Monthly range-partitioned by `stat_date`; the partition key is in the PK. Grain: one row per day and dimension combination; the unit counted is the **timer** (one `issue_sla` row = one metric of one issue).

| Column | Type | Notes |
|---|---|---|
| workspace_id | uuid not null | tenant key |
| stat_date | date not null | workspace-timezone date (`workspace_regional.timezone`, 03; same rule as the other rollups, so the earlier "UTC days" hint and D-plan-10 are gone) |
| metric | text not null | check in (`first_response`,`resolution`,`triage`) (= `issue_sla.metric`, 05 4.12; the event payload calls it `kind`) |
| team_id | uuid not null | `issues.team_id` (02) at recompute time; real id |
| policy_id | uuid not null | `issue_sla.policy_id` (05, frozen when the timer was resolved or rebased) |
| priority | smallint not null | `issues.priority` (0..4) at recompute time |
| customer_id | uuid not null default NIL | `issues.customer_id` (02, S6: the customer organisation the ticket belongs to); NIL = none |
| security_level_id | uuid not null default NIL | `issues.security_level_id` (02) at recompute time; NIL = unrestricted (S1, P04.1). `issue.security_level_changed` is added to the dimension-change dirty markers |
| assignee_id | uuid not null default NIL | `issues.assignee_id` (02, primary assignee mirror); NIL = none |
| started_count | int not null default 0 | timers with `issue_sla.started_at` on this date |
| met_count | int not null default 0 | timers in `state='met'` with `stopped_at` on this date. "Responded" = `met_count` where `metric='first_response'`; "resolved" = `met_count` where `metric='resolution'`; `triage` is the same for triage |
| met_late_count | int not null default 0 | subset of `met_count` that also has `breached_at is not null` (stopped after breaching) |
| breached_count | int not null default 0 | timers whose `breached_at` (the true breach instant, 05) is on this date, whether still open or stopped later |
| at_risk_count | int not null default 0 | distinct timers that got an `issue_sla.at_risk` event on this date (read from `issue_events`, see Sources) |
| stopped_count | int not null default 0 | timers in `state='stopped'` (override, canceled, deleted, policy detached) with `stopped_at` on this date; not part of compliance |
| elapsed_sum_s, target_sum_s, paused_sum_s | bigint not null default 0 | over the timers counted in `met_count`: `sum(elapsed_s)`, `sum(target_s + extension_s)`, `sum(paused_total_s)` |
| elapsed_hist | int[] (len 32) not null | histogram of `elapsed_s` of the `met_count` timers, half-octave buckets of minutes: bucket 0 = under 1 min, bucket i (1..30) = `[2^((i-1)/2), 2^(i/2))` min, bucket 31 = 2^15 min (about 22 days) and above. Additive. Percentiles (p50/p85/p95) are interpolated inside the bucket at read time (error <= ~20% of the value in the worst case, <8% typical); this replaces stored p-columns or a t-digest so any dimension can still be summed away |
| computed_at | timestamptz not null default now() | |

Constraints: PK `(workspace_id, stat_date, metric, team_id, policy_id, priority, customer_id, assignee_id, security_level_id)` (includes the partition key); FK `workspace_id -> workspaces(id)`; checks: `priority between 0 and 4`, all counts `>= 0`, `met_late_count <= met_count`, `array_length(elapsed_hist,1) = 32`. No FK to `teams`, `sla_policies`, `customers` (rollup rows outlive purged dimensions, like the other rollups).
Indexes: PK; `(workspace_id, team_id, stat_date)` : SLA widget filtered by team (most widgets); `(workspace_id, policy_id, stat_date)` : per-policy compliance; `(workspace_id, customer_id, stat_date) where customer_id <> NIL` : customer dashboard SLA tile; `(workspace_id, assignee_id, stat_date) where assignee_id <> NIL` : agent compliance table. Partition-local.
Size: at most one row per distinct touched combination, so <= ~6k rows/day worst case for a 2k-tickets/day workspace (3 metrics, few teams and policies), typically < 1k; 800 days kept (`analytics.rollups`) <= ~5M rows worst case. A 90-day single-team widget reads <= ~45k rows (typical < 5k), within the 100 ms budget of 12.8 with the team index.

Sources (05 supplies; nothing else is read):
- Table `issue_sla` (05 4.12): `id`, `workspace_id`, `issue_id`, `metric`, `policy_id`, `started_at`, `state`, `stopped_at`, `breached_at`, `elapsed_s`, `target_s`, `extension_s`, `paused_total_s`. Authoritative for every measure except `at_risk_count`.
- Table `issues` (02): `team_id`, `priority`, `customer_id`, `assignee_id`, `deleted_at` (joined by `(workspace_id, issue_id)`; soft-deleted issues are excluded).
- Table `issue_events` (02 3.24, S15 `team_id`): rows `type='issue_sla.at_risk'` with `payload->>'sla_id'` = `issue_sla.id`, `created_at`, `team_id` (partition-local index `(workspace_id, team_id, created_at)`). `issue_sla.*` events are stored there (05 4.12 "store IE"), so no extra table is needed for the at-risk instant, which `issue_sla` does not keep.
- Events (catalogue 3.14, consumers marked `AN`): `issue_sla.set`, `issue_sla.met`, `issue_sla.breached`, `issue_sla.at_risk`, `issue_sla.stopped`, `issue_sla.due_changed`, plus `issue.deleted`, `issue.restored`, `issue.moved`, `issue.priority_changed`, `issue.customer_changed`, `issue.primary_assignee_changed`, `issue.security_level_changed` (dimension changes; catalogue names, the last is S1/02). They are used only as **dirty markers**; no count is ever incremented from an event payload (replay-safe, same principle as 12.8).

Refresh (job kind `sla.rollup`, already registered by 06 24.2 with owner 04; worker `worker-jobs`, role `draqen_rollup`):
1. The `analytics` outbox consumer batches every 15 s. For each event it computes the workspace-timezone date of the relevant instant (`started_at` for `set`; `met_at` for `met`; `breached_at` for `breached`, which can precede the event time after an outage; event time for `at_risk`, `stopped`, `due_changed` and dimension changes; dimension changes mark the dates of the issue's timers that are not yet final) and appends `{date, metric?}` to `analytics_watermarks.dirty` of rollup `sla_stats_daily` (cap and collapse rules of 12.7).
2. The job runs at most every 60 s per dirty workspace (every `analytics.today_refresh_s` for dates before today). For each dirty date it opens one transaction with `app.workspace_id` set, deletes that date's partition rows for the workspace and re-inserts them from one grouped query: the date window is `[stat_date::timestamp AT TIME ZONE tz, (stat_date+1)::timestamp AT TIME ZONE tz)`; the five measure sets (started by `started_at`, met by `stopped_at` where `state='met'`, stopped by `stopped_at` where `state='stopped'`, breached by `breached_at`, at-risk by `issue_events`) are `UNION ALL`ed with their dimension columns taken from `issue_sla` joined to `issues` and then `GROUP BY` the PK dimensions. Delete + insert in one transaction makes the run idempotent and drops combinations that became empty.
3. Nightly at workspace-timezone midnight (job `analytics.rollup`, step `sla_final`): recompute yesterday and the day before (grace for late reopen and breach catch-up); dates older than that are frozen and only change through `analytics_rebuild(workspace, from, to)` (`analytics.rebuild`), which also backfills a new workspace or an imported one from existing `issue_sla` rows (chunked 7 days, resumable through the watermark).
4. After each successful run: `analytics_watermarks` row `sla_stats_daily` gets `last_ok_at`, and event `rollup.recomputed` (`rollup='sla_stats_daily'`) is emitted per run (catalogue 3.12 + addendum 04 section B); failure beyond 3 intervals emits `rollup.failed`.
Known attribution limits (accepted): dimensions use the issue's **current** team, priority, customer and assignee at the time the date is recomputed (frozen after two days); a rebase (05 "Rebase", which resets `started_at`) counts the timer in `started_count` again on the rebase date; a timer that breaches and is later met counts once in `breached_count` (breach date) and once in `met_late_count` (stop date).

Read path (Postgres `Analytics` adapter, `source='sla'`; planner rule 1 chooses this table only for source `sla`):
- Widget type `sla` (11.5) requires `dashboards_adv`, `analytics.query` and `sla.report.read` (catalogue 2.x, scopes workspace/team; internal members only, SLA internals are never customer-visible); the team dimension is intersected with the teams where the viewer holds `sla.report.read` (planner rule 4); customers and guests never reach it (rule 3 forces them to an empty result).
- `compliance` = `(met_count - met_late_count) / ((met_count - met_late_count) + breached_count)` over the date range, per `metric` (the verdict cohort = timers that met in time on their stop date plus timers that breached on their breach date); `breaches` = `breached_count` series (group by policy, priority, customer, assignee); `response_time` = `elapsed_sum_s / met_count` and p50/p85/p95 from the summed `elapsed_hist` (default `metric='first_response'`, `'resolution'` for resolution time); `at_risk` = historical series of `at_risk_count` plus a live panel of open timers from `issues.sla_state in ('at_risk','breached')` and `issue_sla (workspace_id, due_at) where state='running'` (05 index 2), never from the rollup.
- Dashboards built-in `sla` and the `tpl_support_lead` / `tpl_ops` tiles read it through `QueryBatch`; the BI role `draqen_reporting` gets `reporting.sla_stats_daily` (a view over the table, no issue text).
- Freshness: `Analytics.Freshness` reports rollup `sla_stats_daily` from `analytics_watermarks`; SLO today <= 90 s behind the last committed SLA event, finished days final after two days.

Security: RLS standard (`tenant_isolation` for `draqen_app` read; writes only by `draqen_rollup`; `REVOKE INSERT, UPDATE, DELETE ... FROM draqen_app`). Retention: key `analytics.rollups` (800 days; 06's `sla_stats` retention entry is the same policy under this key), monthly partition drop by `planning.manage_partitions`. No soft delete. Events: `rollup.recomputed`, `rollup.failed`. Permissions: `analytics.query`, `sla.report.read`, `analytics.rebuild`, `bi.access.manage`.

### 12.6 `daily_time_stats` (time rollups)

> Pointer (Stage 1 follow-up, Dec 4 2026): `daily_time_stats` is a Layer 1 reporting rollup (logged seconds, billable flag); the "timesheet" index note below is not a timesheet entity. Timesheets and approvals (L3), rate-based cost (L4) and utilization (L5) are Missing specification (`features/F05-issue-detail-collaboration.md` section 1.2).
**Tier:** GA

Monthly range-partitioned by `stat_date`. PK `(workspace_id, stat_date, user_id, team_id, project_id, issue_type_id, customer_id, is_billable, security_level_id)` (S1: the level of the issue the worklog belongs to; worklogs inherit the level, so `issue.security_level_changed` marks the affected `(stat_date, user_id)` keys dirty). Columns: `is_billable bool`, `logged_s bigint not null`, `entry_count int not null`, `estimate_s bigint null` (remaining/original deltas not rolled up). Source: `worklogs` (02 3.21: `user_id`, `issue_id`, `seconds`, `is_billable`, and `started_on date`, the calendar day of `started_at` in the logging user's timezone, set by 02's service; R19 as modified by 02, D-issues-11). `stat_date = worklogs.started_on` (no timezone conversion here: a worklog belongs to the day its author logged it on); `logged_s = sum(seconds)`; `team_id`, `project_id`, `issue_type_id`, `customer_id` come from the issue at recompute time. Recompute strategy: on `worklog.created`, `worklog.updated`, `worklog.deleted` (catalogue 3.4) mark `(workspace_id, stat_date, user_id)` dirty in `analytics_watermarks.dirty` and recompute those keys from `worklogs` (idempotent, handles edits/deletes). Indexes: PK; `(workspace_id, team_id, stat_date)`; `(workspace_id, project_id, stat_date) where project_id <> NIL`.


**Columns of `daily_time_stats`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2); = `worklogs.started_on` |
| user_id | uuid | no |  | PK (part 3) |
| team_id | uuid | no |  | PK (part 4) |
| project_id | uuid | no |  | PK (part 5); NIL = none |
| issue_type_id | uuid | no |  | PK (part 6) |
| customer_id | uuid | no |  | PK (part 7); NIL = none |
| is_billable | boolean | no |  | PK (part 8) |
| security_level_id | uuid | no |  | PK (part 9); level of the issue the worklog belongs to; NIL = unrestricted (S1) |
| logged_s | bigint | no |  | sum(seconds) |
| entry_count | int | no |  |  |
| estimate_s | bigint | yes |  | remaining/original deltas are not rolled up |
| computed_at | timestamptz | no | now() | (assumed) |

PK `(workspace_id, stat_date, user_id, team_id, project_id, issue_type_id, customer_id, is_billable, security_level_id)`. Range-partitioned monthly on `stat_date` (partition key is part of the PK).
No FK (by design): rollup table: dimension ids are kept after the dimension row is deleted or archived (history must not change), so no FKs by design; written only by the rollup job.
Indexes:
- `(workspace_id, team_id, stat_date)` : team time report
- `(workspace_id, user_id, stat_date)` : timesheet

### 12.7 `analytics_watermarks`
**Tier:** GA

PK(workspace_id, rollup). Columns: `rollup text not null` (`daily_issue_stats`, `daily_issue_stats_team`, `..._by_label`, `..._by_customer`, `daily_issue_level_counts`, `daily_time_stats`, `sla_stats_daily`, `cycle_snapshots`, `project_snapshots`, `counters`), `last_sync_id bigint not null default 0` (highest `workspace_sync.last_sync_id` (06, R7: allocated inside the writing transaction, so commit order equals sync order) whose outbox rows this rollup has consumed; no global sequence exists), `last_event_at timestamptz null`, `dirty jsonb not null default '[]'` (list of `{date, dims}` keys awaiting recompute; capped 5000 then collapsed to `{date}` full recompute), `last_run_at`, `last_ok_at`, `status text not null default 'idle' check in ('idle','running','error')`, `error text null`. Lag is computed in view `analytics_health`. Index PK; `(status, last_run_at)` partial where status<>'idle' (ops). Exposed to admins as "Data freshness" and returned in analytics responses (`as_of`).


**Columns of `analytics_watermarks`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| rollup | text | no |  | PK (part 2); one of `daily_issue_stats`, `daily_issue_stats_team`, `..._by_label`, `..._by_customer`, `daily_issue_level_counts`, `daily_time_stats`, `sla_stats_daily`, `cycle_snapshots`, `project_snapshots`, `counters` |
| last_sync_id | bigint | no | 0 | highest `workspace_sync.last_sync_id` whose outbox rows this rollup has consumed |
| last_event_at | timestamptz | yes |  |  |
| dirty | jsonb | no | '[]' | `{date, dims}` keys awaiting recompute; capped 5000 then collapsed to `{date}` (full recompute) |
| last_run_at | timestamptz | yes |  | (nullability assumed) |
| last_ok_at | timestamptz | yes |  | (nullability assumed) |
| status | text | no | 'idle' | CHECK in (`idle`,`running`,`error`) |
| error | text | yes |  |  |

PK `(workspace_id, rollup)`.
No FK (by design): `rollup` is a code-side registry key, not a table.
Check: `status IN ('idle','running','error')`.
Indexes:
- `(status, last_run_at) WHERE status <> 'idle'` : ops

### 12.8 Refresh strategy (meets the 1M-issue budget)
| Rollup | Trigger | Method | Cost bound |
|---|---|---|---|
| Flow counters (`created/started/completed/...`) | outbox topic `analytics` (events `issue.created`, `issue.status_changed`, `issue.deleted`, ...), consumer batches every 15 s | For the touched `(stat_date, team_id)`, recompute flow measures from `issue_events` for that day with `GROUP BY` dims (idempotent upsert `ON CONFLICT DO UPDATE SET ... = EXCLUDED`). Never increments blindly, so replays are safe | touches only dates/teams with activity; each recompute scans one day-partition slice via `issue_events (workspace_id, team_id, created_at)` (S15; rows with null `team_id` are skipped) |
| Stock (`stock_count`, `stock_estimate`) for TODAY | every `analytics.today_refresh_s` (default 300 s) if workspace dirty | `INSERT ... SELECT` grouped from `issues` using the partial index on open issues, restricted to teams marked dirty. At 1M issues, ~100k open: <= ~1.5 s per large team off-peak, run by `worker-jobs` | bounded by dirty teams |
| Stock for CLOSED days | nightly at workspace-tz midnight | Freeze today's row as the day's final value (row copy, `is_final` implicit by `stat_date < today`) | one pass |
| Late/corrected data (imports, backdated moves, timezone fix) | `analytics_rebuild(workspace, from, to)` job | Reconstruct stock per day by replaying `issue_events` (status/assignee/priority/project/type changes) onto issue snapshot at `from`; chunked 7 days, resumable via watermarks | admin-triggered; 1M issues x 365 d replay budget 30-60 min |
| `cycle_snapshots`, `project_snapshots` | nightly + on `cycle.completed` | direct aggregate from `issues` via cycle/project index (<=50k issues per cycle realistically) | per active cycle/project |
| Counters on `projects/milestones/cycles/versions` | outbox consumer (debounced 5 s per entity) | `UPDATE ... SET counters = (SELECT ... FROM issues WHERE project_id = $1 ...)`; hourly reconcile for drift | one indexed lookup per entity (`ix_issues_project_cat (workspace_id, project_id, status_category)` exists in 02 3.6.1 item 25) |
| `sla_stats_daily` | `issue_sla.*` dirty markers via topic `analytics` (batched 15 s); nightly final | delete + re-insert of the dirty date from `issue_sla` joined to `issues` and `issue_events` (12.5); job `sla.rollup` | one date slice per run, <= ~6k rows |
| `daily_time_stats` | `worklog.*` dirty keys | recompute keys from `worklogs` | |
| `daily_issue_level_counts` (S1) | same dirty keys as L0 plus `issue.security_level_changed` | step `level_counts`: delete + insert of the touched day from the `security_level_id <> NIL` rows of `daily_issue_stats` | restricted share of L0 only |
| Retention | monthly job | Detach/drop partitions older than 800 days (D-plan-4); closed-category stock rows older than 90 days are not carried forward (only flow measures remain), keeping the table narrow | |
Freshness SLO: flow metrics p95 <= 60 s, today stock <= 5 min (`as_of` shown as "Last updated"), snapshots next day. Failure: widgets still render from the last good rollup with a stale banner when `now - last_ok_at > 3x interval`.

> **Spike patch (Nov 19), S8 H6 (rollup counters only):** the team and sidebar issue counts (team + status category) are **not** an analytics rollup and must not be read from `daily_issue_stats*` or `daily_issue_level_counts` (outbox-fed, seconds to minutes stale). They come from the exact transactional counters `team_issue_counts` owned by 02 (3.1b: unrestricted LIVE rows only, maintained in the same transaction as the issue write by a statement-level trigger, reconciled nightly by `issues.reconcile_team_counts`) plus a live count of the restricted rows. The outbox-fed counters on `projects/milestones/cycles/versions` above keep their debounce and hourly reconcile unchanged. Hidden counts stay with the `{visible, hidden_count}` contract.

### 12.9 `analytics_cache` and the `Analytics` interface contract
**Tier:** later

`analytics_cache` is `UNLOGGED`: PK `(workspace_id, key_hash)`; columns `key_hash bytea not null` (sha256 of canonical JSON of `{spec, global_filters, visibility_hash}`), `visibility_hash bytea not null` (hash of the viewer's compiled predicate set: two viewers share a cache entry only when they see the same rows; S1: it covers `Override`, the sorted `FullLevels`, the sorted `MixedLevels` and the value of `security.show_hidden_counts`; a viewer with non-empty `MixedLevels` is cached per user for 15 s only), `result jsonb not null`, `as_of timestamptz not null`, `computed_at timestamptz not null default now()`, `expires_at timestamptz not null`, `hit_count int not null default 0`. Index `(expires_at)` for purge (every 5 min). Entry TTL = widget `cache_ttl_s` (default 60 s; TV mode 30 s). It may be truncated at any time (cache only). S1: events `issue.security_level_changed` and `security_level.member_added|member_removed|archived` delete all `analytics_cache` rows of the workspace (cache consumer, UNLOGGED table, cheap) so a level change is visible in aggregates within the rollup freshness SLO and not after the TTL.

Interface (Go, `internal/analytics`; S1 additions: `Viewer.Security SecurityScope{Override bool; FullLevels, MixedLevels []LevelID}` resolved by 02/01's `security.viewer_scope(workspace, user)` once per request, and `Result{Series, Groups, VisibleCount int64, HiddenCount *int64, Hidden HiddenInfo, Meta}`):
```go
type Analytics interface {
    Query(ctx context.Context, q QuerySpec, v Viewer) (Result, error) // single widget
    QueryBatch(ctx context.Context, qs []QuerySpec, v Viewer) []ResultOrError // dashboard load, runs concurrently (max 8) with per-spec timeout
    Capabilities() Caps        // supported sources, dims, aggs; used by widget editor
    Freshness(ctx context.Context, ws WorkspaceID) []Freshness // from analytics_watermarks
}
```
`POST /v1/analytics/query` body (QuerySpec v1; `v` is required):
```json
{"v":1,"source":"issues","metric":{"agg":"count","field":null},
 "series":[{"key":"created"},{"key":"completed"}],
 "group_by":["status_category"],"filter":{"team":{"id":{"in":["<id>"]}}},
 "date_range":{"preset":"last_90d"},"granularity":"week","timezone":"Europe/Berlin",
 "compare":{"mode":"previous_period"},"limit":50,"timeout_ms":4000}
```
Response (S1: `visible_count`, `hidden_count` and `hidden` are always present; `v` stays 1 because the change is additive):
```json
{"v":1,"as_of":"2026-11-17T09:12:03Z","stale":false,
 "series":[{"key":"created","points":[{"t":"2026-10-05","v":42}],"compare":[]}],
 "groups":[{"key":"started","v":17}],
 "visible_count":1240,
 "hidden_count":37,
 "hidden":{"state":"shown","reason":null,"basis":{"measure":"stock_count","as_of":"2026-11-17"}},
 "meta":{"rollup":"daily_issue_stats_team","cache":"hit","rows_scanned":18320,"exec_ms":38,"live_levels":0}}
```
`series`/`groups` contain **visible data only**. `visible_count` is the number of issues (or timers, worklog entries for `sla`/`time`) the viewer can see on the widget's `hidden_basis` (a scalar, so the two numbers are comparable). `hidden_count` is a scalar integer or `null`, never an array or breakdown. `hidden.state`: `shown` (number present, may be 0), `off` (`security.show_hidden_counts` is false), `unavailable` (the spec filters by a dimension that is itself sensitive, `reason='sensitive_dimension'`, or the live side exceeded its ceiling, `reason='cost'`), `not_applicable` (customer, guest, share-link/TV principal: they never learn that restricted issues exist; and viewers with `security.level.override` where the count is by definition 0). Details and SQL: 12.10.
Planner rules: (1) choose the coarsest rollup covering `group_by` + filter dimensions (L1 -> L0 -> label/customer tables -> `sla_stats_daily` -> `daily_time_stats`); (2) filter keys outside rollup dimensions (e.g. custom fields, title) or ranges inside "today" force a **live query** on `issues` through the normal issue-list compiler (index-backed, capped at `limit` and timeout; counts use 250k-row ceiling then return `approximate: true`); (3) if the viewer is a customer or any visibility predicate (private team, hidden label, `own` mode, per-customer visibility filter) cannot be expressed in rollup dimensions, force live; **security levels are the exception that stays on rollups** (`security_level_id` is a dimension): the level part of the predicate is turned into a level-id set (12.10), and only levels with dynamic members the viewer matches per issue (`reporter`, `assignees`, `customer_admins_of_issue_customer`) go to a live side query; (4) never return rows the viewer could not list: team/project dims are intersected with the viewer's permitted ids before querying; (5) timeouts return partial/`stale` cached data if any, else `504 cost_exceeded`-style problem `analytics_timeout`; (6) ClickHouse/DuckDB adapter later implements the same interface, fed by the outbox topic `analytics` and `issue_events`.
Events: `rollup.recomputed` (catalogue 3.12, one per rollup run) and `rollup.failed` (addenda 04-events, ops, internal). Permissions: `analytics.query` (catalogue: implied by `dashboard.read`; scope `customer` for customer-dimension widgets), `analytics.rebuild` (addenda 04-permissions; admin), `bi.access.manage` (credentials for the read-only `draqen_reporting` role (S2; created by 06 migration `0001`) over `reporting` schema views of the rollup tables; entitlement `bi_access`; views expose NO issue text, only rollups).


**Columns of `analytics_cache`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| key_hash | bytea | no |  | PK (part 2); sha256 of canonical JSON of `{spec, global_filters, visibility_hash}` |
| visibility_hash | bytea | no |  | hash of the viewer's compiled predicate set (S1: Override, sorted FullLevels, sorted MixedLevels, `security.show_hidden_counts`) |
| result | jsonb | no |  |  |
| as_of | timestamptz | no |  |  |
| computed_at | timestamptz | no | now() |  |
| expires_at | timestamptz | no |  | = widget `cache_ttl_s` |
| hit_count | int | no | 0 |  |

PK `(workspace_id, key_hash)`. `UNLOGGED` table.
No FK (by design): UNLOGGED cache table, may be truncated at any time.
Indexes:
- `(expires_at)` : purge every 5 min

### 12.10 Security levels in analytics: `daily_issue_level_counts`, SQL strategy and result envelope (S1, P04.1)
**Tier:** later


**Goal.** A viewer never learns anything about a restricted issue they cannot see except one scalar: how many such issues fall inside the widget's scope. No title, no breakdown by status, project, assignee, label, customer or custom field of hidden rows.

**Table `daily_issue_level_counts`** (the separate rollup of counts per level). Monthly range-partitioned by `stat_date`. PK `(workspace_id, stat_date, security_level_id, team_id, issue_type_id, priority, status_category)`; `check (security_level_id <> NIL)` (only restricted issues are stored). Measures: `stock_count int`, `stock_estimate numeric(14,2)`, `created_count`, `completed_count`, `canceled_count`, `reopened_count int` (same definitions as 12.1). It is a **derived re-aggregation of the `security_level_id <> NIL` rows of `daily_issue_stats`**, written by the same job and transaction (delete + insert of the touched day) and recomputed when `issue.security_level_changed` marks a date dirty. The dimension list is the allowlist of **hidden-safe dimensions**: team, issue type, priority, status category and date. Project, specific status, assignee, label, customer, version, cycle, milestone and custom fields are deliberately absent, so a hidden count under those filters is impossible by construction. Indexes: PK; `(workspace_id, security_level_id, stat_date)` (level admin pages, member change impact). RLS standard, writes only `draqen_rollup`. Size: at most the restricted share of the L1 table (load-test assumption 20% of issues restricted; typical << 5%). Retention: key `analytics.rollups` (800 days). Entitlement `dashboards`. The BI view `reporting.daily_issue_level_counts` is created without a level name (id only).

**Viewer scope.** `security.viewer_scope(workspace_id, user_id)` (01 4.4 contract, 02 tables) returns `Override` (viewer holds `security.level.override`: Owners, and Admins when `security.admins_see_all`), `FullLevels` (levels where the viewer matches a static member: user, group or role subject) and `MixedLevels` (levels not in `FullLevels` that have at least one dynamic subject, so visibility depends on the issue: `reporter`, `assignees`, `customer_admins_of_issue_customer`). `VisibleSet = {NIL} ∪ FullLevels`. Levels in neither list are `HiddenLevels` (all other levels). Archived levels still exist for rows, with the same rule.

**Visible side** (all rollup tables, same predicate):
```sql
-- 1) static part: rollup rows of unrestricted issues and fully visible levels
SELECT <dims>, sum(created_count) AS created
FROM daily_issue_stats_team
WHERE workspace_id = $ws AND stat_date BETWEEN $from AND $to
  AND team_id = ANY($permitted_team_ids)                      -- planner rule 4
  AND security_level_id = ANY($visible_set)                   -- NIL || full_levels; omitted when Override
  AND <spec filters on rollup dimensions>
GROUP BY <dims>;
-- 2) dynamic part, only when MixedLevels is not empty: live, on issues, with the full predicate of 01 4.4
SELECT <same dims>, count(*) FROM issues i
WHERE i.workspace_id = $ws AND i.security_level_id = ANY($mixed_levels)
  AND <01 4.4 predicate incl. dynamic subject match> AND <spec filters>
GROUP BY <same dims>;        -- limit 250k rows scanned; index (workspace_id, security_level_id) where not null
```
The two result sets are merged additively (counts, sums and the histogram arrays are additive; averages are `sum/count` after merging; percentiles come from merged histograms). An `Override` viewer skips the level predicate and has `hidden.state='not_applicable'`.

**Hidden side** (scalar, only when `hidden.state` can be `shown`):
```sql
-- total restricted issues in scope, inside teams the viewer may see, hidden-safe filters only
SELECT coalesce(sum(<hidden_basis measure>), 0) AS restricted_total
FROM daily_issue_level_counts
WHERE workspace_id = $ws AND stat_date BETWEEN $from AND $to   -- stock measures: stat_date = $to (end of range or today)
  AND team_id = ANY($permitted_team_ids)
  AND <spec filters, only team/issue_type/priority/status_category/date>;
-- restricted issues the viewer CAN see in the same scope (reuse the visible side restricted rows)
restricted_visible = sum over visible-side rows with security_level_id <> NIL   (static part with level <> NIL, plus the dynamic live part)
hidden_count = greatest(restricted_total - restricted_visible, 0)
visible_count = (unrestricted visible) + restricted_visible          -- on the same basis measure
```
`hidden_count` is a subtraction (total minus visible), never a sum over `HiddenLevels`, so levels the viewer sees partially through dynamic subjects are counted correctly and no hidden level id is ever enumerated. The query uses `team_id = ANY($permitted_team_ids)`: restricted issues in teams the viewer cannot access at all are not counted either (rule 4, no existence leak through team privacy).
`unavailable` rule: if the effective filter (widget `filter` AND global filters AND the `bind_global` dimensions) references any dimension outside the hidden-safe allowlist (project, assignee, label, specific status, customer, custom fields, text), `hidden_count = null`, `state='unavailable'`, `reason='sensitive_dimension'`. Grouping (`group_by`) does not matter: the hidden figure is a scalar, groups and series of hidden rows are never computed. A date range, `compare.mode` (hidden is current period only) and `granularity` never change the scalar. Dimension values in `group_by` for visible rows come only from the visible-side queries.

**Basis per widget type** (`hidden_basis`, the measure `visible_count` and `hidden_count` are computed on, from `daily_issue_level_counts` unless stated):
| Widget | Basis | Hidden source |
|---|---|---|
| `kpi` (count) | the KPI metric: stock (open/total) or flow count of the metric over the range | `stock_count` at range end or sum of the flow measure |
| `distribution` | stock of the grouped population at range end | `stock_count` |
| `trend` | first series measure summed over the range (`created`, `completed` or `open` stock at end) | matching flow or stock measure |
| `burndown`, `velocity` | `scope_count` of the cycle at the last snapshot day | `cycle_snapshots` rows with `security_level_id <> NIL` (the table itself has the level dimension; hidden total minus visible levels, team = the cycle's team) |
| `flow` (`cfd`, `throughput`, `cycle_time`, `lead_time`, `aging`) | `completed_count` in range for time metrics, stock for `aging`/`cfd` | `completed_count` or `stock_count` |
| `sla` | timers with a verdict in range: `met_count + breached_count - met_late_count` | same table `sla_stats_daily` (`security_level_id <> NIL`, dimensions team and metric only); `unavailable` if filtered by policy, customer or assignee |
| `time` | `entry_count` | `daily_time_stats` (`security_level_id <> NIL`, team only); `unavailable` if filtered by user, project, customer |
| `customer` (`top_by_open`, `top_requested`, `health`) | open issues of the listed customers | `unavailable` (customer dimension is sensitive); `state='unavailable'` |
| `filter_list` | rows matching the filter | live count: `count(*) WHERE security_level_id IS NOT NULL AND NOT <visibility predicate> AND <safe filters>`; same allowlist rule |
`visible_count` for `filter_list` is the visible total of the list (the 250k-ceiling `approximate` flag applies).
`customer`, `guest`, share-link and TV principals: rule 3 forces live evaluation with their customer predicate (a customer sees a restricted issue only as dynamic member `customer_admins_of_issue_customer`); the result has `hidden.state='not_applicable'`, `hidden_count=null`, they get no annotation and cannot detect restricted issues by comparing totals.
Setting `security.show_hidden_counts=false` (workspace, 03): the hidden side is never computed, `hidden_count=null`, `state='off'`; the CSV totals file leaves the column empty.

**Counters on projects, milestones, cycles and versions.** The stored counters (`scope_count`, `completed_count`, ...) count **all** issues in scope including restricted ones (progress for portfolio views, consumer unchanged) and each table gains `restricted_count int not null default 0` (issues in scope with a level, consumer-maintained). When `restricted_count > 0` and the viewer is not an Override viewer, the API computes the exact visible counts of that scope with one indexed predicate query instead of reading the stored counters and reports `hidden_count` for the scope; customers and guests (including roadmap and release links) always use the predicate query (P04.3). See D-plan-13.

**Dirty markers and freshness.** `issue.security_level_changed` is a dimension-change dirty marker for `daily_issue_stats*`, `daily_issue_level_counts`, `sla_stats_daily`, `daily_time_stats`, `cycle_snapshots` and `project_snapshots` of the issue's old and new dates (same mechanism as 12.5); the freshness SLO of 12.8 holds. Rows of `daily_issue_stats*` created before the migration have NIL and are corrected by `analytics_rebuild` run once by migration 064 (job `analytics.rebuild`, chunked 7 days).

**Tests required** (acceptance): (1) a viewer outside every level gets `visible_count + hidden_count = total` and no `series` point changes when a restricted issue is added in a team they can see (only `hidden_count` moves); (2) filtering by assignee or project yields `unavailable`, never a number; (3) a member of level L sees L's issues in `series` and `hidden_count` excludes them; (4) dynamic subject: reporter of one issue in level L sees exactly that issue, the rest of L stays hidden; (5) private team restricted issues are not in `hidden_count`; (6) customer/guest/link responses carry `hidden_count=null`; (7) cache entries do not cross viewers with different `visibility_hash`; (8) timing and error shape of an invisible level id in `security_level` filter equal an unknown id.


**Columns of `daily_issue_level_counts`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2) |
| security_level_id | uuid | no |  | PK (part 3); CHECK <> NIL (only restricted issues are stored) |
| team_id | uuid | no |  | PK (part 4) |
| issue_type_id | uuid | no |  | PK (part 5) |
| priority | smallint | no |  | PK (part 6) |
| status_category | text | no |  | PK (part 7) |
| stock_count | int | no | 0 | measures as `daily_issue_stats` (12.1); (defaults assumed) |
| stock_estimate | numeric(14,2) | no | 0 |  |
| created_count | int | no | 0 |  |
| completed_count | int | no | 0 |  |
| canceled_count | int | no | 0 |  |
| reopened_count | int | no | 0 |  |

PK `(workspace_id, stat_date, security_level_id, team_id, issue_type_id, priority, status_category)`. Range-partitioned monthly on `stat_date`.
No FK (by design): rollup table: dimension ids are kept after the dimension row is deleted or archived (history must not change), so no FKs by design; written only by the rollup job.
Check: `security_level_id <> '00000000-0000-0000-0000-000000000000'`.

## 13. Tables: documents and collaborative editing

### 13.1 `documents`
**Tier:** GA

Purpose: team/project/workspace docs, tree of pages. [std] [soft] [ver] [origin] [actor].

| Column | Type | Null / default | Notes |
|---|---|---|---|
| scope_type | text | not null | check in (`workspace`,`team`,`project`,`cycle`,`customer`); `cycle` = review notes, `customer` = customer-org notes (visible to staff only in v1) |
| team_id, project_id, cycle_id, customer_id | uuid | null | FKs to `teams` (01), `projects`, `cycles` (this file), `customers` (05); exactly one is set according to `scope_type` (check); `workspace` => all null |
| parent_id | uuid | null | FK documents (tree); same scope as parent (trigger); depth <= 8 (service) |
| title | text | not null default `''` | <= 200 |
| icon | text | null | |
| sort_key | text collate "C" | not null | order among siblings |
| content_json | jsonb | null | latest compacted ProseMirror doc, ADR-007 `{schema:1, doc:{...}}`; null until first compaction for a new doc |
| content_text | text | null | derived by the compactor |
| content_seq | bigint | not null default 0 | `doc_updates.seq` the content was derived at |
| last_seq | bigint | not null default 0 | last allocated update seq (allocation: `UPDATE documents SET last_seq = last_seq + $n WHERE id=$1 RETURNING last_seq`, row lock serialises <= 25 editors; writes are batched client-side every 200 ms) |
| snapshot_seq | bigint | not null default 0 | seq of the newest row in `doc_snapshots` |
| collab_state | text | not null default `'idle'` | check in (`idle`,`active`,`compacting`,`locked`); `locked` = read-only (admin/legal) |
| status | text | not null default `'active'` | check in (`active`,`template_instance`) (reserved; templates are in `document_templates`) |
| visibility | text | not null default `'internal'` | check in (`internal`) (P04.2, D-plan-5: documents are internal only in v1; the column is kept for forward compatibility and `customer_shared` is rejected by the check; no customer share target exists: no customer-org link restriction in `share_links` for `target_type='document'` (8.1), no `customer` shares, KB is the customer content channel) |
| last_edited_by_id | uuid | null | FK users |
| last_edited_at | timestamptz | null | |
| is_folder | bool | not null default false | folder node of the tree (no content; F12 R-F12-12, RULE-6); folders have empty `content_*` and cannot receive collab connections |
| edit_lock_holder | uuid | null | FK users (17c); fallback single-editor lock, used only when `docs.collab.mode='lock'` (F12 R-F12-2) |
| edit_lock_until | timestamptz | null | lock expiry (heartbeat extended) |
| edit_lock_conn | text | null | connection or session id holding the lock |
| edit_lock_since | timestamptz | null | when the current holder acquired (banner "editing since 14:02"); F12 R-F12-13 |
| edit_lock_epoch | int | not null default 0 | fencing token, +1 whenever the holder changes; every content `PUT`, draft `PUT` and heartbeat carries it (`409 lock_lost` on mismatch) |
| edit_lock_idle_since | timestamptz | null | set when the holder reports `idle`, cleared by input; idle release after `docs.lock.idle_release_s` |
| edit_lock_last_beat_at | timestamptz | null | last heartbeat of the holder connection (S2b: same-user reacquire after 1.2 x `docs.lock.heartbeat_s`); written by heartbeat only, see trigger note |
| content_version | bigint | not null default 0 | bumped only by content writes (lock-mode `PUT`, restore, compaction); optimistic-concurrency token (`409 version_conflict`) |
| content_mode | text | not null default `'lock'` | check in (`lock`,`yjs`): which store is canonical now |
| mode_handover | text | null | check in (`to_yjs`,`to_lock`); non-null blocks both writers (`409 mode_switching`) |
| word_count | int | not null default 0 | |
| search | tsvector | generated (`to_tsvector('simple', title||' '||coalesce(content_text,''))`) | |

Trigger `set_updated_at` on `documents` has a `WHEN` clause: it must **not** bump `updated_at` nor allocate a `sync_id` when only `last_seq`, `last_edited_at`, `last_edited_by_id`, `collab_state` (and the lock columns) changed, except that a change of `edit_lock_holder`, `edit_lock_epoch`, `edit_lock_idle_since` or `mode_handover` DOES allocate a `sync_id` (the banner needs the delta; a heartbeat that only moves `edit_lock_until` and `edit_lock_last_beat_at` bumps neither, S2b: 3.3 heartbeat writes per second per 100 editors must not flood sync), so 200 ms update batches do not flood sync; `updated_at` moves on compaction and on metadata edits (F12 R-F12-1). Check: `edit_lock_holder is null = edit_lock_until is null`. **Lock storage decision (S2b L-1):** the lock stays as columns on the `documents` row (no separate lock table): acquire is one `UPDATE ... WHERE holder IS NULL OR until < now() OR holder = $user` and the row lock serialises 100 concurrent acquirers to exactly one winner (20 of 20 rounds, p99 69 ms). Indexes for lock mode: `(workspace_id, edit_lock_until) where edit_lock_holder is not null` (sweeper, 13.12), see also the unique partial index of `doc_edit_requests`.
Constraints: scope exclusivity check; unique `(workspace_id, parent_id, lower(title)) where deleted_at is null and parent_id is not null` NOT enforced (duplicates allowed, like Notion); `check (parent_id <> id)`.
Indexes: `(workspace_id, scope_type, project_id, parent_id, sort_key, id) where deleted_at is null` : project Documents tab tree (load all children of one parent, keyset by `sort_key,id`); same for `team_id`, `cycle_id` (`unique(cycle_id)` partial where scope `cycle` = one review note per cycle); `(workspace_id, parent_id, sort_key, id) where deleted_at is null` : sidebar Docs tree expand; `(workspace_id, updated_at desc, id desc) where deleted_at is null` : recents and sync; GIN `search`; trigram on `title` (command menu `d` prefix).
RLS standard. Retention: soft delete 30 d purge (cascades to versions, updates, snapshots, comments). Moving a doc updates `parent_id`, `sort_key`, scope fields in one tx and emits `document.updated` (changed: `parent_document_id`, `sort_key`).
Events (catalogue 3.11): `document.created`, `document.updated` (title, metadata and tree moves; there is no `document.moved`, the payload `changed` lists `parent_document_id`/`sort_key`), `document.content_saved` (after compaction; webhook `Document` uses this, debounced 60 s, not each keystroke), `document.version_restored`, `document.deleted`, `document.restored`, plus `document.locked` and `document.unlocked` (addenda 04-events). History in `planning_events` (`entity_kind='document'`, catalogue store `doc_events`). Permissions (catalogue 2.9): `doc.read`, `doc.create`, `doc.edit` (also move), `doc.delete`, `doc.comment`, `doc.history.restore`, `doc.template.manage`; addenda 04-permissions: `doc.lock`, `doc.share_link.manage`. Cycle review notes additionally require `cycle.review.edit`. Scopes: workspace, team, project. Entitlement `documents` (Pro); collaborative rooms capped by setting `docs.collab.max_editors`. Mentions in content go to 02's `mentions` (`entity_type='document'`, R20).

### 13.2 `document_versions`
**Tier:** GA

History with diff/restore. [std] without update: `document_id` FK; `version_no int not null` (unique per doc); `title text`; `content_json jsonb not null`; `content_text text not null`; `ydoc_seq bigint not null` (state point: snapshot reconstructable from `doc_snapshots` + `doc_updates` while retained, else from `content_json`); `reason text not null check in ('auto','manual','restore','publish','template_apply')`; `label text null` (named version); `authors uuid[] not null default '{}'` (editors since previous version); `size_bytes int`. Policy: auto version when idle room closes or 30 min of continuous editing and content changed; manual via "Save version". Indexes: unique `(document_id, version_no)`; `(workspace_id, document_id, created_at desc, id desc)` : history list keyset. Retention: thin out: keep all for 7 d, daily for 90 d, then monthly; named versions never thinned; purge with document. Events: `document.version_created`. Permission `doc.read` (view), `doc.history.restore` (restore). `authors uuid[]` holds user ids (user reference, 17c).


**Columns of `document_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| version_no | int | no |  |  |
| title | text | yes |  |  |
| content_json | jsonb | no |  |  |
| content_text | text | no |  |  |
| ydoc_seq | bigint | no |  |  |
| reason | text | no |  | CHECK in (`auto`,`manual`,`restore`,`publish`,`template_apply`) |
| label | text | yes |  |  |
| authors | uuid[] | no | '{}' | editors since the previous version (user references, 17c) |
| size_bytes | int | yes |  |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| document_id | uuid | no |  | FK documents, ON DELETE CASCADE |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(document_id, version_no)`.
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)` ON DELETE CASCADE
Indexes:
- `(workspace_id, document_id, created_at desc, id desc)` : history list keyset

### 13.3 `document_comments`
**Tier:** GA

Comments and inline (anchored) comments. [std] [soft] [actor]: `document_id` FK; `parent_id uuid null` (thread reply, one level); `author_id uuid not null`; `body_json jsonb not null`, `body_text text not null`; `anchor jsonb null` (inline; Yjs relative positions so they survive edits); `quoted_text text null` (<= 300, for orphan display); `resolved_at timestamptz null`, `resolved_by_id uuid null`; `edited_at timestamptz null`; `is_orphaned bool not null default false` (anchor lost). JSONB `anchor` v1: `{"v":1,"from":"<base64 Y.RelativePosition>","to":"<base64>","ctx":{"quote":"<=300","prefix":"<=40","suffix":"<=40"}}` (`ctx` optional additive key: text context for orphan re-anchoring and for the lock-mode fallback that has no Yjs relative positions; F12 R-F12-5). Indexes: `(workspace_id, document_id, created_at, id) where deleted_at is null` : comment panel; `(workspace_id, document_id) where resolved_at is null and deleted_at is null and anchor is not null` : open inline threads; `(workspace_id, author_id, created_at desc)`. Mentions go to the generic `mentions` table (02) with `entity_type='document_comment'` (R20). This table stays in this domain because 02's `comments` is issue-bound (`issue_id` not null, visibility internal/external); the catalogue nevertheless models document comments as `comment.*` events with `CommentSnap.target_type='document'`, so events are `comment.created`, `comment.updated`, `comment.deleted`, `comment.resolved`, `comment.unresolved` with `target_type='document'`, `target_id=document_id`, history store = this table (no `issue_events` row). Reactions on document comments need 02's `reactions.target_type` extended (17). Permission `doc.comment` (create, edit/delete own); `doc.comment.moderate` (addenda 04-permissions: delete/resolve others').


**Columns of `document_comments`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| document_id | uuid | no |  | FK documents, ON DELETE CASCADE |
| parent_id | uuid | yes |  |  |
| author_id | uuid | no |  | user reference (17c) |
| body_json | jsonb | no |  |  |
| body_text | text | no |  |  |
| anchor | jsonb | yes |  |  |
| quoted_text | text | yes |  |  |
| resolved_at | timestamptz | yes |  |  |
| resolved_by_id | uuid | yes |  |  |
| edited_at | timestamptz | yes |  |  |
| is_orphaned | boolean | no | false |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`
- `(workspace_id, parent_id) -> document_comments(workspace_id, id)`
- `(workspace_id, author_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, resolved_by_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(workspace_id, document_id, created_at, id) WHERE deleted_at is null` : comment panel
- `(workspace_id, document_id) WHERE resolved_at is null and deleted_at is null and anchor is not null` : open inline threads
- `(workspace_id, author_id, created_at desc)`

### 13.4 `document_templates`
**Tier:** GA

[std] [soft] [ver] [actor]: `key text null` (builtin: `meeting_notes`, `spec`, `runbook`, `cycle_review`), `name text not null`, `description text null`, `scope_type text not null default 'workspace' check in ('workspace','team','project')` and `team_id uuid null`, `content_json jsonb not null`, `suggested_title text null`, `is_system bool not null default false`, `sort_key`. Unique `(workspace_id, key) where key is not null`. Index `(workspace_id, scope_type, team_id, sort_key)`. Template placeholders v1: `{{date}}`, `{{author}}`, `{{cycle.name}}`, `{{project.name}}` replaced on apply (server side). Events: `doc_template.created`, `doc_template.updated`, `doc_template.deleted` (catalogue names). Permission `doc.template.manage`.


**Columns of `document_templates`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| key | text | yes |  |  |
| name | text | no |  |  |
| description | text | yes |  |  |
| scope_type | text | no | 'workspace' | check in ('workspace','team','project') |
| team_id | uuid | yes |  |  |
| content_json | jsonb | no |  |  |
| suggested_title | text | yes |  |  |
| is_system | boolean | no | false |  |
| sort_key | text | no |  | collate "C" |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |
| created_by_type | text | no | 'user' | standard column |
| created_by_id | uuid | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Partial unique `(workspace_id, key) WHERE key is not null`.
FK:
- `(workspace_id, team_id) -> teams(workspace_id, id)`
Indexes:
- `(workspace_id, scope_type, team_id, sort_key)` : Template placeholders v1: `{{date}}`, `{{author}}`, `{{cycle.name}}`, `{{project.name}}` replaced on apply (server side)

### 13.5 `document_links`
**Tier:** GA

Derived on every content save by the compactor/service (not authoritative). Natural key `(document_id, target_type, target_id, link_kind)` (not the PK: `target_id` is NULL for `url`; see the Columns block, surrogate `id`). Columns `workspace_id`, `document_id` FK, `target_type text check in ('issue','project','document','view','dashboard','customer','user','kb_article','url')`, `target_id uuid null` (null for `url`), `url text null`, `link_kind text check in ('mention','issue_ref','embed','link')`, `created_at`. Check `(target_type='url') = (url is not null)`; for `url` the natural key uses `md5(url)` via unique index instead (`unique (document_id, md5(url)) where target_type='url'`). Indexes: `(workspace_id, target_type, target_id)` : backlinks ("Documents" section on issue/project), issue live status chips; `(workspace_id, document_id)`. Events none (derived). `target_type='view'` means `saved_views` (catalogue spelling). Embeds of views/dashboards are read-only and re-authorised for the viewer at render.


**Columns of `document_links`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (assumed: surrogate added, see note) |
| workspace_id | uuid | no |  |  |
| target_type | text | no |  | CHECK in (`issue`,`project`,`document`,`view`,`dashboard`,`customer`,`user`,`kb_article`,`url`); `view` = `saved_views` |
| target_id | uuid | yes |  | NULL for `url` |
| url | text | yes |  |  |
| link_kind | text | no |  | CHECK in (`mention`,`issue_ref`,`embed`,`link`) |
| created_at | timestamptz | no | now() |  |
| document_id | uuid | no |  | FK documents, ON DELETE CASCADE |

PK `(id)`. The prose PK `(document_id, target_type, target_id, link_kind)` cannot exist because `target_id` is NULL for `url` links (a PK column cannot be null); a surrogate `id` is the PK and the natural keys are two partial unique indexes (DB fix pass defect fix, no semantic change).
Unique `(workspace_id, id)` (target of composite tenant FKs).
Partial unique `(document_id, target_type, target_id, link_kind) WHERE target_type <> 'url'`.
Partial unique `(document_id, md5(url)) WHERE target_type = 'url'`.
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`
No FK (by design): `target_id` is polymorphic (`target_type`), derived on every content save; dangling rows are skipped on read.
Check: `(target_type='url') = (url is not null)`.
Indexes:
- `(workspace_id, target_type, target_id)` : backlinks ("Documents" section on issue/project), issue live status chips
- `(workspace_id, document_id)`

### 13.6 `doc_updates` (Yjs update log)
**Tier:** GA

Monthly range-partitioned by `created_at` from day one (convention). PK `(created_at, id)`; `id uuid` UUIDv7.
| Column | Type | Null / default | Notes |
|---|---|---|---|
| id | uuid | not null | |
| created_at | timestamptz | not null default now() | partition key |
| workspace_id | uuid | not null | |
| document_id | uuid | not null | FK documents (composite; partitioned FK allowed PG16) |
| seq | bigint | not null | allocated from `documents.last_seq` |
| update | bytea | not null | Yjs v1 binary update, <= 256 KB (larger client updates are chunked by the protocol) |
| client_id | text | null | collab connection id / Yjs clientID |
| user_id | uuid | null | author; null for server/import |
| origin | text | not null default `'client'` | check in (`client`,`server`,`restore`,`import`,`template`) |
| size_bytes | int | not null | |
Constraints: unique `(document_id, seq, created_at)` (partition key must be in unique indexes) plus logical uniqueness `(document_id, seq)` enforced by the allocator. Indexes: `(workspace_id, document_id, seq)` : room join (replay updates after `snapshot_seq`), compaction; `(created_at)` implicit by partition for retention.
Retention: rows with `seq <= snapshot_seq` are deleted by the compactor 24 h after the snapshot (grace for late joiners/restore); empty monthly partitions are detached and dropped by the partition job; hard cap 100k updates per doc between snapshots triggers forced compaction (`collab_state='compacting'`). RLS standard. Events: none per row (high volume); realtime fan-out goes through the `collab` channel, not the outbox.

### 13.7 `doc_snapshots` (compaction)
**Tier:** GA

PK `(document_id, seq)`. Columns: `workspace_id`, `document_id` FK, `seq bigint` (state covers all updates `<= seq`), `state bytea not null` (Yjs update produced by `encodeStateAsUpdate`), `state_vector bytea not null`, `size_bytes int`, `created_at`, `created_by_type text not null default 'system'` and `created_by_id uuid null` (polymorphic actor; the compactor is a `system` actor, so the id stays null). Keep newest 2 per doc (older deleted by compactor). Index PK; `(workspace_id, created_at)`. Compaction is triggered when: room closes (idle >= `docs.collab.idle_timeout_s`), every 200 updates or 1 MB of updates while active, or on demand; a lease in `doc_rooms` prevents double runs. Output: new snapshot row, updated `documents.content_json/content_text/content_seq/snapshot_seq`, `document_links`, optional `document_versions` row, then `document.content_saved` event. Runtime: D-plan-1.


**Columns of `doc_snapshots`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| document_id | uuid | no |  | PK (part 1); FK documents, ON DELETE CASCADE |
| seq | bigint | no |  | PK (part 2); the state covers all updates <= seq |
| state | bytea | no |  |  |
| state_vector | bytea | no |  |  |
| size_bytes | int | yes |  |  |
| created_at | timestamptz | no | now() |  |
| created_by_type | text | no | 'system' | polymorphic actor kind (S9 vocabulary); the compactor is `system` (was `created_by text default 'compactor'`) |
| created_by_id | uuid | yes |  | null for `system` |

PK `(document_id, seq)`.
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`

### 13.8 `doc_rooms`
**Tier:** GA

One row per doc with an open or recently open room (room = logical; no process). PK `document_id`. Columns: `workspace_id`, `document_id`, `connection_count int not null default 0`, `editor_count int not null default 0`, `max_editors int not null default 25`, `opened_at timestamptz not null default now()`, `last_activity_at timestamptz not null default now()`, `state text not null default 'open' check in ('open','idle','compacting')`, `lease_owner text null`, `lease_until timestamptz null`, `last_seq_seen bigint not null default 0` (sweeper heuristic, F12 R-F12-6). Indexes: `(state, last_activity_at) where connection_count = 0` : idle sweeper (replaces the unfiltered form) (`FOR UPDATE SKIP LOCKED`); `(workspace_id)`. UNLOGGED not used (leases must survive restart); rows deleted after compaction when no connections. RLS standard (the sweeper uses a job role with `app.workspace_id` set per batch).


**Columns of `doc_rooms`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | tenant key |
| document_id | uuid | no |  | PK; FK documents, ON DELETE CASCADE |
| connection_count | int | no | 0 |  |
| editor_count | int | no | 0 |  |
| max_editors | int | no | 25 |  |
| opened_at | timestamptz | no | now() |  |
| last_activity_at | timestamptz | no | now() |  |
| state | text | no | 'open' | CHECK in (`open`,`idle`,`compacting`) |
| lease_owner | text | yes |  |  |
| lease_until | timestamptz | yes |  |  |
| last_seq_seen | bigint | no | 0 | sweeper heuristic (F12 R-F12-6) |

PK `(document_id)`.
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`
Check: `state IN ('open','idle','compacting')`.
Indexes:
- `(state, last_activity_at) WHERE connection_count = 0` : idle sweeper (`FOR UPDATE SKIP LOCKED`)
- `(workspace_id)`
Not UNLOGGED (leases must survive a restart); rows are deleted after compaction when no connections remain.

### 13.9 `collab_connections` (UNLOGGED) and presence
**Tier:** GA

Fan-out table for API Gateway WebSocket (and container mode). `UNLOGGED`, PK `connection_id text`. Columns: `connection_id text not null` (API GW id or `node:<uuid>`), `workspace_id`, `document_id` FK, `user_id uuid not null`, `member_type text not null`, `can_edit bool not null`, `display_name text not null` and `color text not null` (presence identity, copied at connect), `endpoint text not null` (management API URL or node id for container mode), `connected_at`, `last_seen_at timestamptz not null default now()`, `perm_checked_at timestamptz not null default now()`, `expires_at timestamptz not null` (<= connected_at + 2 h, API Gateway hard limit). Indexes: `(workspace_id, document_id)` : fan-out `SELECT connection_id, endpoint ...`; `(expires_at)` : stale sweeper; `(workspace_id, user_id)` : revoke all on user disable. **Presence**: awareness (cursor, selection, typing) is ephemeral and NEVER stored; clients exchange Yjs awareness frames relayed by the server. The table holds only who is connected, which is what the "N people editing" header and room limits need. A connection with `last_seen_at < now()-90s` is swept (API GW `$disconnect` is best effort). RLS standard. D-plan-2 covers DynamoDB as an alternative store.


**Columns of `collab_connections`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | tenant key |
| connection_id | text | no |  | PK; API Gateway id or `node:<uuid>` |
| document_id | uuid | no |  | FK documents, ON DELETE CASCADE |
| user_id | uuid | no |  | FK users |
| member_type | text | no |  |  |
| can_edit | boolean | no |  |  |
| display_name | text | no |  | presence identity, copied at connect |
| color | text | no |  | presence identity |
| endpoint | text | no |  | management API URL or node id (container mode) |
| connected_at | timestamptz | no | now() | (default assumed) |
| last_seen_at | timestamptz | no | now() |  |
| perm_checked_at | timestamptz | no | now() |  |
| expires_at | timestamptz | no |  | <= connected_at + 2 h (API Gateway hard limit) |

PK `(connection_id)`. `UNLOGGED` table (ephemeral fan-out state).
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, document_id) -> documents(workspace_id, id)` ON DELETE CASCADE
Indexes:
- `(workspace_id, document_id)` : fan-out
- `(expires_at)` : stale sweeper
- `(workspace_id, user_id)` : revoke all on user disable

#### WebSocket collab design (from `ui/knowledge-docs.md`)
| Concern | Design |
|---|---|
| Endpoint | `wss://<host>/collab/{docId}?ticket=<one-time>`; ticket from `POST /v1/documents/{id}/collab-ticket` (30 s, single use, bound to user, doc, `can_edit`, node); API Gateway WebSocket API -> Lambda `collab` (separate function, ADR-011 style); container/on-prem: `cmd/collab` with in-memory rooms and PG `LISTEN/NOTIFY` for multi-node |
| Auth | ticket checked at `$connect`; permission re-check every 5 min (`perm_checked_at`): if `doc.read`/`doc.edit` lost, send `close(4403)` and delete row; user disable/role change publishes the realtime control message `collab.revoke` (not an outbox event) |
| Join | client sends its Yjs state vector (sync step 1); server returns newest `doc_snapshots.state` + all `doc_updates` with `seq > snapshot_seq` merged order by `seq` (sync step 2); then live updates. Server does not interpret updates (opaque `bytea`) |
| Write | client update frame (<= 32 KB per WS frame; larger split by `chunk` header): server (a) rejects if `can_edit=false` or `collab_state='locked'`, (b) allocates `seq`, inserts `doc_updates`, (c) fan-outs to other `collab_connections` of the doc, (d) `UPDATE doc_rooms SET last_activity_at=now()`. Batched insert up to 20 updates per tx |
| Presence | awareness frames relayed only (rate limit 10/s per connection), dropped for viewers beyond 25 editors; `doc_rooms.max_editors` enforced at `$connect` (extra users join read-only viewers up to 100 or are refused with `4429`) |
| Idle/close | room idle timeout `docs.collab.idle_timeout_s` (300 s) after last connection leaves => compaction lease => snapshot => room row deleted. Client keepalive ping 30 s (API GW idle limit 10 min); reconnect with exponential backoff resumes from its state vector |
| Offline edits | Yjs merges on reconnect; ProseMirror schema validation happens in the compactor (unknown nodes stripped, internal metric `doc.content_sanitized`, not a catalogue event); `content_json` always schema-valid even if a malicious client sends odd updates |
| Limits | doc size cap 5 MB state (reject updates beyond), 100 updates/s/connection, 25 editors, plan gate `docs.collab`; over limits close codes `4413`/`4429` |
| Fallback | if collab unavailable, doc opens read-only with banner; REST `PUT /v1/documents/{id}/content` (last-write-wins with `version`) is available only to workspace admins for recovery |
| Security | updates are not trusted: only ProseMirror/TipTap Yjs fragment name `default` is read by the compactor; other shared types ignored |

### 13.10 `collab_tickets_used` (UNLOGGED, F12 R-F12-3)
**Tier:** later

Replay protection for the 30 s collab ticket (survives removal of the connection row). PK `jti text`; `expires_at timestamptz not null`. No `workspace_id` and no RLS (the JWT id is a random 128-bit value; table is reachable only through a column grant on `(jti, expires_at)` to the existing role `draqen_app`; no `collab` function role exists, Dec 14 2026, owner Option A, B61-COLLAB1). `INSERT ... ON CONFLICT DO NOTHING RETURNING` enforces single use. Swept every minute (`doc.sweep_rooms`). Index `(expires_at)`. Never exported or synced.


**Columns of `collab_tickets_used`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| jti | text | no |  | PK; random 128-bit JWT id |
| expires_at | timestamptz | no |  |  |

PK `(jti)`.
Indexes:
- `(expires_at)` : swept every minute (`doc.sweep_rooms`)
RLS: none (no `workspace_id`; reachable only through a column grant on `(jti, expires_at)` to `draqen_app`; no `collab` function role, Dec 14 2026, B61-COLLAB1). Expired rows are purged by the SECURITY DEFINER function `doc.purge_expired_collab_tickets()` (precedent `planning.claim_idle_rooms`), executed by the sweep role `draqen_system` (derived from the docs, not owner words); no RUNTIME role gets DELETE on the table (the function owner `draqen_definer` holds it, same pattern as the claim functions) and no extra role, Dec 14 2026, B61-COLLAB2. Michael's confirmation, derived, not owner words (Dec 15 2026, api #217 accepted): the `doc` schema and the `bigint` return type are accepted implementation details. `INSERT ... ON CONFLICT DO NOTHING RETURNING` enforces single use. Never exported or synced.

### 13.11 `collab_chunks` (UNLOGGED, F12 R-F12-4)
**Tier:** later

Reassembly buffer for client updates larger than 18 KB raw across Lambda invocations. PK `(document_id, msg_id, idx)`; `workspace_id uuid not null`, `document_id` composite FK documents ON DELETE CASCADE, `msg_id text not null`, `idx smallint not null`, `total smallint not null`, `user_id uuid not null` (17c: H, ephemeral), `data bytea not null`, `expires_at timestamptz not null` (now + 60 s; swept by `doc.sweep_rooms`). RLS standard (the request omitted `workspace_id`; added so the standard policy applies). Index `(expires_at)`.


**Columns of `collab_chunks`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | gen_random_uuid() | as built (api #196): surrogate, `UNIQUE (workspace_id, id)` for the tenant-key lint; not the primary key (owner, Option A, Dec 15 2026, B74-CHUNKID1) |
| workspace_id | uuid | no |  |  |
| document_id | uuid | no |  | PK (part 1); composite FK documents ON DELETE CASCADE |
| msg_id | text | no |  | PK (part 2) |
| idx | smallint | no |  | PK (part 3) |
| total | smallint | no |  |  |
| user_id | uuid | no |  | ephemeral user reference (17c: H) |
| data | bytea | no |  |  |
| expires_at | timestamptz | no |  | now + 60 s; swept by `doc.sweep_rooms` |

PK `(document_id, msg_id, idx)`.
Unique: `(workspace_id, id)`.
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Indexes:
- `(expires_at)`

### 13.12 Lock mode: sweeper index and takeover requests `doc_edit_requests` (F12 R-F12-13, R-F12-14, R-F12-19; spike S2b)
**Tier:** later

Index on `documents`: `ix_documents_lock_sweep (workspace_id, edit_lock_until) WHERE edit_lock_holder IS NOT NULL` (partial, tiny: only held locks). The sweeper `doc.sweep_locks` (every 60 s, `SKIP LOCKED`) only tidies expired holders (`edit_lock_until < now() - interval '5 min'`); correctness never depends on it because every acquire, renew and save statement tests `edit_lock_until < now()` itself.
Table `doc_edit_requests` [std without `updated_at`]: `document_id` FK `(workspace_id, document_id) -> documents`; `requester_id uuid not null` (user reference, 17c); `message text null check (char_length(message) <= 140)`; `state text not null default 'pending' check in ('pending','granted','denied','expired','cancelled')`; `created_at timestamptz not null default now()`; `expires_at timestamptz not null` (= `created_at + docs.lock.request_timeout_s`, default 60 s); `notified_at timestamptz null` (when the holder's client first received the request, measures the 5 s / 30 s notice bound); `resolved_at timestamptz null`; `resolved_by_id uuid null`. Constraints: partial unique `(document_id, requester_id) WHERE state = 'pending'` (one pending request per requester); at most 5 pending per document (service check under the document row lock, FIFO by `created_at`); a pending request blocks acquisition by anyone but the requester (S2b rule). Indexes: `(document_id, created_at) WHERE state = 'pending'` (holder bar, FIFO), `(expires_at) WHERE state = 'pending'` (job `doc.expire_requests`, resolves due requests with `takeover_on_timeout`). Retention: resolved rows 7 days (purged by the daily `doc.purge_drafts` run). RLS standard. Events: none new (lock state travels in the `document` sync delta); takeover is audited (`AU` row `document.edit_lock.takeover`: actor, previous holder, reason `timeout|expired|idle|admin`), see `catalogs/addenda/Z5-events.md`.


**Columns of `doc_edit_requests`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (assumed: no id in the prose; surrogate added) |
| workspace_id | uuid | no |  | tenant key |
| document_id | uuid | no |  | composite FK documents |
| requester_id | uuid | no |  | user reference (17c) |
| message | text | yes |  | CHECK char_length <= 140 |
| state | text | no | 'pending' | CHECK in (`pending`,`granted`,`denied`,`expired`,`cancelled`) |
| created_at | timestamptz | no | now() |  |
| expires_at | timestamptz | no |  | = created_at + `docs.lock.request_timeout_s` (default 60 s) |
| notified_at | timestamptz | yes |  | when the holder's client first received the request |
| resolved_at | timestamptz | yes |  |  |
| resolved_by_id | uuid | yes |  | user reference |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Partial unique `(document_id, requester_id) WHERE state = 'pending'` (one open request per requester; the prose says "partial unique", predicate assumed).
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`
- `(workspace_id, requester_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, resolved_by_id) -> workspace_members(workspace_id, user_id)`
Check: `char_length(message) <= 140`; `state IN ('pending','granted','denied','expired','cancelled')`.
Indexes:
- `(workspace_id, document_id, state)`
- `(expires_at) WHERE state = 'pending'` : expiry sweeper (assumed)

### 13.13 `doc_drafts` (server drafts, F12 R-F12-15; S2b D-1)
**Tier:** later

One row per `(document_id, user_id)`; private to its author (never shown to other users, survives takeover, device loss and mode switch). Columns: `workspace_id uuid not null`, `document_id uuid not null` (composite FK, ON DELETE CASCADE), `user_id uuid not null` (17c), `base_content_version bigint not null`, `lock_epoch int null`, `seq bigint not null default 0` (monotonic per client session; a lower `seq` never overwrites a newer row, S2b L-4), `encoding text not null default 'json' check in ('json','gzip','zstd')`, `content_json jsonb null` (set when `encoding='json'`), `content_z bytea null` (set otherwise, the compressed full draft), `content_hash bytea not null` (sha256 of the uncompressed canonical JSON; equal hash = skip write), `content_bytes int not null` (uncompressed size, cap 5 MB), `compressed_bytes int not null` (stored size; per-request cap `docs.lock.draft_max_kb`, default 256 KB, applies to the request body, not the stored base), `device text null`, `updated_at timestamptz not null default now()`, `expires_at timestamptz not null` (30 days from last write). PK `(document_id, user_id)`; `check ((encoding = 'json') = (content_json is not null))`; indexes `(expires_at)` (purge), `(workspace_id, user_id, updated_at desc)` (recovery bar after crash, "my drafts"). `fillfactor 70` (frequent updates, HOT where the indexed columns do not change; `updated_at` is not indexed alone). RLS standard. Retention 30 days or until `Discard`; purged daily by `doc.purge_drafts` (this registry row exists in F12-U34).
**WAL budget (S2b D-1, measured on Postgres 16, local):** 100 editors x 20 KB documents: 372 MB/h (5.3 KB per draft), p95 27 ms; 25 x 5 KB: 53 MB/h; **100 x 100 KB: 1.6 GB/h (22.8 KB per draft after TOAST compression), p95 185 ms, fails the 1 GB/h threshold**. Hence the base-plus-delta model of 13.14; target for 100 x 100 KB is < 400 MB/h (to be measured by F12-U40).


**Columns of `doc_drafts`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| document_id | uuid | no |  | PK (part 1); composite FK documents ON DELETE CASCADE |
| user_id | uuid | no |  | PK (part 2); user reference (17c) |
| base_content_version | bigint | no |  |  |
| lock_epoch | int | yes |  |  |
| seq | bigint | no | 0 |  |
| encoding | text | no | 'json' | check in ('json','gzip','zstd') |
| content_json | jsonb | yes |  |  |
| content_z | bytea | yes |  |  |
| content_hash | bytea | no |  |  |
| content_bytes | int | no |  |  |
| compressed_bytes | int | no |  |  |
| device | text | yes |  |  |
| updated_at | timestamptz | no | now() |  |
| expires_at | timestamptz | no |  |  |

PK `(document_id, user_id)`.
Unique `(workspace_id, document_id, user_id)` (target of the composite FK from `doc_draft_deltas`).
FK:
- `(workspace_id, document_id) -> documents(workspace_id, id)`
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
Check: `encoding IN ('json','gzip','zstd')`.
Indexes:
- `(expires_at)`
- `(workspace_id, user_id, updated_at desc)`

### 13.14 `doc_draft_deltas` (F12 R-F12-19; S2b condition 1)
**Tier:** later

Append-only deltas of a server draft since its base row, so a 5 s autosave writes about 1 KB instead of the full draft. Columns: `workspace_id uuid not null`, `document_id uuid not null`, `user_id uuid not null`, `seq bigint not null` (continues `doc_drafts.seq`), `delta bytea not null` (block-level patch, optionally gzip, <= `docs.lock.draft_max_kb`), `bytes int not null`, `created_at timestamptz not null default now()`. PK `(document_id, user_id, seq)`; composite FK to `doc_drafts (document_id, user_id)` ON DELETE CASCADE; RLS standard. Fold: when a draft is read, or every 60 s / 20 deltas, the service applies deltas to the base, writes the new base (`seq` = last folded) and deletes folded rows in one transaction (one full write per fold). Retention: rows disappear at fold or with the draft. Expected size: at most 20 rows (about 20 KB) per active editor; `UNLOGGED` was rejected because a database crash would lose the only server copy of a draft (the local IndexedDB copy remains the second source). Index: PK only.


**Columns of `doc_draft_deltas`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  |  |
| document_id | uuid | no |  | PK (part 1) |
| user_id | uuid | no |  | PK (part 2) |
| seq | bigint | no |  | PK (part 3); continues `doc_drafts.seq` |
| delta | bytea | no |  |  |
| bytes | int | no |  |  |
| created_at | timestamptz | no | now() |  |

PK `(document_id, user_id, seq)`.
FK:
- `(workspace_id, document_id, user_id) -> doc_drafts(workspace_id, document_id, user_id)` ON DELETE CASCADE

## 14. Tables: knowledge base

### 14.1 Public read path (no-auth), `draqen_auth` resolvers and `draqen_public` (resolves D-plan-7)
Two token-less read paths exist: KB public site and `share_links`. **Rule: a client-supplied workspace id is never trusted.** The workspace is always derived from a database lookup keyed by a secret/host. Alignment with 01 (section 3.0, 4.5): the only BYPASSRLS role in the system is `draqen_auth`, which may only EXECUTE `auth.*` SECURITY DEFINER functions; this domain adds its pre-tenant resolvers to that schema instead of inventing a second privileged role (the earlier `draqen_definer` and the `share_resolve` policy are removed).
1. **Share links** (API Gateway route `GET /v1/share/{token}`, normal `api` Lambda, DB role `draqen_app`): the handler computes `sha256(token)` and calls `SELECT * FROM auth.resolve_share($1)`. The function is `SECURITY DEFINER`, owner `draqen_auth`, `SET search_path = pg_catalog, public`, and returns only `(link_id, workspace_id, target_type, target_id, purpose, mode, restrict_customer_id, restrict_mode, config, expires_at, snapshot_file_id)` for a row with `revoked_at is null and expires_at > now()` and exact `token_hash` match (lookup by equality on a 256-bit secret; unknown, expired and revoked give the same empty result and the same timing). `GRANT EXECUTE` goes to `draqen_app` only. The handler then opens a tx and calls `app.set_context(workspace_id, <share principal user id>, 'guest', 'share_link')` which sets `app.workspace_id`, `app.user_id` (the nil UUID: there is no user), `app.member_type='guest'` and `app.actor_type='share_link'`, and additionally `SET LOCAL app.share_link_id = <link_id>`. It runs the normal query path with the synthetic guest principal: permissions capped by `permission_ceiling`, `restrict_customer_id` customer visibility applied when set, `hide_fields` removed. `mode='public_snapshot'` never touches tenant tables: the handler streams `snapshot_file_id` from object storage. The access counter is updated by `auth.touch_share(link_id)` (definer; may only update `access_count`, `last_accessed_at`; batched).
   **D-plan-7 resolution (consistent with 01):** option (a) with defence in depth, not a separate `draqen_share` role. Because the principal is `member_type='guest'`, 01's restrictive RLS guards recommended for `issues`, `comments`, `attachments`, `worklogs`, `issue_events` (01 4.5, 02 D-issues-3 default (b)) apply automatically: even a predicate-compilation bug cannot return `visibility='internal'` rows or internal comments to a token holder. Planning tables that a guest may read (projects, milestones, versions, releases, saved views, dashboards) carry the same kind of RESTRICTIVE policy defined here: `AS RESTRICTIVE FOR SELECT USING (coalesce(current_setting('app.member_type', true),'customer') = 'internal' OR <visible-to-guest predicate>)` where the predicate is `visibility = 'customer_visible'` (projects), `customer_visible` (saved_views), `exists (select 1 from projects p where p.id = project_id and p.visibility = 'customer_visible')` (milestones; versions with `scope_type='project'`; other versions are hidden from guests unless a `customer_visible` release exists for them), `audience in ('customers','link')` (releases), and for dashboards `exists` in `dashboard_shares` with `target_type='customer'`. Missing GUC is treated as `customer` (fail closed). `include_internal` links do not exist in v1 (see 8.1).
2. **KB public site** (separate edge origin Lambda `kb-public` + CloudFront; DB role `draqen_public`): host (custom domain or `<slug>.kb.<root>`) -> `auth.resolve_kb_site(host text)` (definer, owner `draqen_auth`; returns `workspace_id`, `public_slug`, language defaults, `enabled_languages`, seo, `branding jsonb` (public theme, from 03 `branding`; F13 R-6), `content_version` only if `kb_sites.is_public_enabled`; EXECUTE granted to `draqen_public`). `draqen_public` has **no direct table grants** and is NOT BYPASSRLS; it has `SELECT` on views `kb_public_categories`, `kb_public_articles` (security_barrier, only `audience='public' and status='published' and deleted_at is null`, columns without author emails/internal notes) and `EXECUTE` on `kb_public_search(ws uuid, q text, lang text, lim int)`, `kb_public_record_event(events jsonb)` (batch of at most 50 items, one round trip per beacon batch, writes `kb_event_buffer`), `kb_public_record_feedback(...)`, `kb_public_redirect(ws uuid, lang text, path text)` and view `kb_public_redirects` (only rows whose target is public and published; F13 R-3, R-7) (the wrappers are `SECURITY INVOKER` wrappers whose writes go through narrow definer helpers `auth.kb_record_*`). Policies on `kb_articles`/`kb_categories`: `CREATE POLICY public_read ON kb_articles FOR SELECT TO draqen_public USING (workspace_id = nullif(current_setting('app.workspace_id', true),'')::uuid AND audience='public' AND status='published' AND deleted_at is null)`. The GUC is set by the Lambda from the `auth.resolve_kb_site` output. If someone bypasses the Lambda and sets a wrong id they still only reach public published rows of that workspace (no cross-audience leak). Write functions (feedback, view/search events) are rate-limited at the edge (WAF + per `session_hash`), validate the article is public+published, never accept a workspace id from the caller (derived from the article row), and store no IP.
3. **Customers audience** and **Internal audience** go through the authenticated API (role `draqen_app`, normal RLS, audience predicate in the query: `audience='public' OR (audience='customers' AND member_type='customer'...)`; `internal` only for `kb.read.internal`).
4. **Cross-tenant job scans** (due dashboard schedules, due view subscriptions, idle doc rooms, scheduled KB publication) use `draqen_system` claim functions `planning.claim_due_schedules`, `planning.claim_due_view_subscriptions`, `planning.claim_idle_rooms`, `planning.claim_due_kb_publications` (SKIP LOCKED; return `(workspace_id, id)` only); workers then set `app.workspace_id` for the real work.
Audit: both resolvers log nothing per request in DB (counts only); WAF logs at the edge. Abuse controls: token entropy 256 bit, 404 for unknown/expired/revoked (same response, same timing), per-IP rate limit at API Gateway.

### 14.2 `kb_sites`
**Tier:** GA

One per workspace. [std] [ver]: `workspace_id` unique; `is_public_enabled bool not null default false`; `public_slug text not null` (global unique, `[a-z0-9-]{3,40}`); `custom_domain text null` (unique when set, lowercase) with `domain_verified_at timestamptz null` (DNS TXT check; independent of 03's `custom_domains`/`branding` domain, D-plan-6); F13 R-5: `domain_txt_token text null` (random token the admin puts in the `_draqen-kb.<domain>` TXT record), `domain_check_at timestamptz null`, `domain_status text not null default 'none' check in ('none','pending','verified','failed')` (check `(domain_status='verified') = (domain_verified_at is not null)`), `renderer_state jsonb not null default '{}'` (v1 `{"v":1,"last_full_render_at":null,"last_error":null}`); `default_language text not null default 'en'`; `enabled_languages text[] not null default '{en}'`; `seo jsonb not null default '{}'` (v1 `{"v":1,"title":"Help Center","description":"","og_image_file_id":null,"robots":"index","canonical_base":null}`); `content_version bigint not null default 0` (bumped on publish/unpublish; pre-render and CDN invalidation key); `layout jsonb not null default '{}'` (v1 `{"v":1,"home_sections":["popular","categories","recent"],"show_search":true}`; colours/logo from `branding`). Indexes: unique `(public_slug)`, unique `(lower(custom_domain)) where custom_domain is not null`. Events: `kb_site.updated`, `kb_site.published` (addenda 04-events; consumed by the `public-site` renderer). Permission `kb.public_site.manage`. Entitlement `kb_public` (Plus).


**Columns of `kb_sites`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  |  |
| is_public_enabled | boolean | no | false |  |
| public_slug | text | no |  |  |
| custom_domain | text | yes |  |  |
| domain_verified_at | timestamptz | yes |  |  |
| domain_txt_token | text | yes |  |  |
| domain_check_at | timestamptz | yes |  |  |
| domain_status | text | no | 'none' | check in ('none','pending','verified','failed') |
| renderer_state | jsonb | no | '{}' |  |
| default_language | text | no | 'en' |  |
| enabled_languages | text[] | no | '{en}' |  |
| seo | jsonb | no | '{}' |  |
| content_version | bigint | no | 0 |  |
| layout | jsonb | no | '{}' |  |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(workspace_id)` (one site per workspace).
Unique `(public_slug)`.
Partial unique `(lower(custom_domain)) WHERE custom_domain is not null`.
Check: `domain_status IN ('none','pending','verified','failed')`; `(domain_status='verified') = (domain_verified_at is not null)`.

### 14.3 `kb_categories`
**Tier:** GA

[std] [soft] [ver]: `parent_id uuid null` FK self (depth <= 3); `slug text not null` (unique per `(workspace_id, language, coalesce(parent_id,NIL))`); `language text not null`; `translation_group_id uuid null` FK kb_translation_groups; `name text not null`; `description text null`; `icon text null`; `audience text not null default 'public' check in ('public','customers','internal')`; `sort_key text collate "C" not null`; `article_count int not null default 0` (published, public-visible per audience; consumer); `path text not null` (materialised slug path, e.g. `billing/invoices`, unique per `(workspace_id, language) where deleted_at is null`) and `depth smallint not null default 1 check (depth between 1 and 3)`, both maintained by the service in the same tx as slug/parent changes (descendant paths rewritten; F13 R-2). Indexes: `(workspace_id, language, audience, parent_id, sort_key, id) where deleted_at is null` : category tree for site and customer shell; unique slug. Events: `kb_category.created`, `kb_category.updated`, `kb_category.deleted`. Permission `kb.category.manage`.


**Columns of `kb_categories`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| parent_id | uuid | yes |  |  |
| slug | text | no |  |  |
| language | text | no |  |  |
| translation_group_id | uuid | yes |  |  |
| name | text | no |  |  |
| description | text | yes |  |  |
| icon | text | yes |  |  |
| audience | text | no | 'public' | check in ('public','customers','internal') |
| sort_key | text | no |  | collate "C" |
| article_count | int | no | 0 |  |
| path | text | no |  |  |
| depth | smallint | no | 1 | check (depth between 1 and 3) |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |
| version | int | no | 1 | standard column |
| archived_at | timestamptz | yes |  | standard column |
| deleted_at | timestamptz | yes |  | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, translation_group_id) -> kb_translation_groups(workspace_id, id)`
- `(workspace_id, parent_id) -> kb_categories(workspace_id, id)`
Indexes:
- `(workspace_id, language, audience, parent_id, sort_key, id) WHERE deleted_at is null`

### 14.4 `kb_translation_groups`
**Tier:** GA

[std]: `default_language text not null`, `kind text not null check in ('article','category')`. Rows exist only to tie translations. Unique constraints live on the members: `unique (translation_group_id, language)` on `kb_articles` and `kb_categories` (where group not null). Index `(workspace_id, kind)`. Events none.


**Columns of `kb_translation_groups`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| default_language | text | no |  |  |
| kind | text | no |  | check in ('article','category') |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(translation_group_id, language)`.
Check: `kind IN ('article','category')`.
Indexes:
- `(workspace_id, kind)`

### 14.5 `kb_articles`
**Tier:** GA

[std] [soft] [ver] [actor]: live (published) head plus pointer to the working draft.

| Column | Type | Null / default | Notes |
|---|---|---|---|
| category_id | uuid | null | FK kb_categories; null = uncategorised (internal only) |
| translation_group_id | uuid | not null | FK kb_translation_groups (every article has a group, even alone) |
| language | text | not null | BCP-47 e.g. `en`, `pt-BR` |
| slug | text | not null | unique per `(workspace_id, language)`; path `/{language}/{category}/{slug}` |
| audience | text | not null default `'internal'` | check in (`public`,`customers`,`internal`); effective audience must not exceed category audience (service + trigger on publish) |
| status | text | not null default `'draft'` | check in (`draft`,`in_review`,`published`,`archived`); `published` means a published version exists |
| title | text | not null default `''` | **published** title (copy of `published_version_id`); drafts live in versions |
| summary | text | null | <= 300 |
| body_json | jsonb | null | published body (ADR-007) |
| body_text | text | null | published derived text |
| tags | text[] | not null default `'{}'` | GIN |
| search_config | regconfig | not null default `'simple'` | set from `language` (`english`, `spanish`, ...) |
| search | tsvector | generated always as `setweight(to_tsvector(search_config, coalesce(title,'')),'A') || setweight(to_tsvector(search_config, coalesce(summary,'')),'B') || setweight(to_tsvector(search_config, coalesce(body_text,'')),'C')` stored | language-aware FTS (regconfig column makes the expression immutable) |
| published_version_id, draft_version_id | uuid | null | FK kb_article_versions |
| published_at | timestamptz | null | |
| scheduled_publish_at | timestamptz | null | job publishes at that time |
| owner_id | uuid | null | FK users (user reference, 17c) |
| review_due_at | timestamptz | null | default `published_at + kb.review_due_days` |
| is_machine_translated_draft | bool | not null default false | set when draft came from ADR-009 translation, cleared by human review |
| source_article_id | uuid | null | for translations: the article it was translated from |
| view_count | bigint | not null default 0 | batched from stats |
| helpful_yes, helpful_no | int | not null default 0 | batched |
| etag | text | not null | md5 of published content, for CDN/304 |

Constraints: unique `(workspace_id, language, lower(slug)) where deleted_at is null`; unique `(translation_group_id, language) where deleted_at is null`; check `status='published' => published_version_id is not null`; check `audience='public' => category_id is not null`.
Indexes: `(workspace_id, language, audience, category_id, published_at desc, id desc) where status='published' and deleted_at is null` : category/article lists for site and customer shell; `(workspace_id, status, updated_at desc, id desc) where deleted_at is null` : authoring queue (draft/in review); `(workspace_id, owner_id, review_due_at) where status='published'` : review-due list; `(workspace_id, review_due_at) where status='published' and deleted_at is null` : workspace-wide review-due scan (F13 R-9); `(workspace_id, scheduled_publish_at) where scheduled_publish_at is not null` : scheduler (predicate widened: a published article can have a scheduled newer draft; F13 R-10); `(workspace_id, helpful_no desc)` : gap analysis; GIN `search`; GIN `tags`; trigram `gin_trgm_ops` on `lower(title)` (short queries, typeahead; F13 R-9); `(translation_group_id)`.
Search query shape (agent composer, customer, deflection): `... WHERE workspace_id=$1 AND language = ANY($2) AND audience = ANY($3) AND status='published' AND search @@ websearch_to_tsquery(search_config_for_query, $q) ORDER BY ts_rank_cd(search, query) DESC, id LIMIT 10`; cross-language fallback tries `$2 = [user lang, default lang]`. p95 target < 100 ms for 20k articles; trigram/title boost for short queries.
RLS: standard + `public_read` policy for `draqen_public` (14.1). Audience predicate for `draqen_app` added by the service layer (never RLS, because it depends on member_type/customer tier).
Retention: soft delete 90 d; versions kept per `kb_article_versions` policy. Events (catalogue 3.11): `kb_article.created`, `kb_article.updated` (also audience/category changes), `kb_article.status_changed` (draft, in_review, published, unpublished, archived; review requested/approved/changes requested are transitions of this event with `reviewer_id`), `kb_article.published`, `kb_article.unpublished`, `kb_article.publish_scheduled`, `kb_article.version_created`, `kb_article.version_restored`, `kb_article.translation_linked`, `kb_article.review_due`, `kb_article.deleted`; plus `kb_article.inserted_in_reply` (addenda 04-events). `kb_article.published` triggers public pre-render (S3, consumer `public-site`) and embedding refresh (06 `embeddings`). History in `planning_events` (`entity_kind='kb_article'`, catalogue store `kb_events`). Permissions: `kb.read`, `kb.read.internal`, `kb.author`, `kb.review`, `kb.publish`, `kb.delete`; translating an article needs `kb.author` plus entitlement `translation`; scopes workspace/customer. Entitlement `kb`.

### 14.6 `kb_article_versions`
**Tier:** GA

[std without updated_at]: `article_id` FK; `version_no int` (unique per article); `state text not null check in ('draft','in_review','published','superseded')`; `title`, `summary`, `body_json jsonb not null`, `body_text text not null`; `category_id`, `audience` as proposed; `author_id uuid null`; `reviewer_id uuid null`; `review_state text null check in ('requested','approved','changes_requested')`; `review_comment text null`; `change_note text null`; `machine_translated bool not null default false`; F13 R-1: `source_version_id uuid null` (FK `kb_article_versions(workspace_id,id)`: the source article's published version a translation derives from, stale-translation detection), `review_hash text null` (md5 of title+summary+body at approval), `reviewed_human bool not null default false` (true when a `kb.review` holder approved a machine-translated version; publish gate). Unique `(article_id, version_no)`; index `(workspace_id, article_id, version_no desc)` : history/restore; `(workspace_id, review_state, created_at) where review_state='requested'` : review inbox. Retention: keep all published versions + last 20 drafts. Events: `kb_article.version_created`, `kb_article.version_restored`, `kb_article.status_changed` (review transitions). Permission `kb.review`. `author_id`, `reviewer_id` are user references (17c).


**Columns of `kb_article_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (assumed: surrogate added; the prose has none and `source_version_id` needs a target) |
| workspace_id | uuid | no |  | tenant key |
| article_id | uuid | no |  | FK kb_articles, ON DELETE CASCADE |
| version_no | int | no |  | unique per article |
| state | text | no |  | CHECK in (`draft`,`in_review`,`published`,`superseded`) |
| title | text | no |  | (nullability assumed) |
| summary | text | yes |  | (nullability assumed) |
| body_json | jsonb | no |  |  |
| body_text | text | no |  |  |
| category_id | uuid | yes |  | FK kb_categories (as proposed) |
| audience | text | no |  | CHECK in (`public`,`customers`,`internal`) (same list as `kb_articles.audience`) |
| author_id | uuid | yes |  | user reference |
| reviewer_id | uuid | yes |  | user reference |
| review_state | text | yes |  | CHECK in (`requested`,`approved`,`changes_requested`) |
| review_comment | text | yes |  |  |
| change_note | text | yes |  |  |
| machine_translated | boolean | no | false |  |
| source_version_id | uuid | yes |  | F13 R-1: the source article's published version a translation derives from (stale-translation detection); self FK |
| review_hash | text | yes |  | md5 of title+summary+body at approval |
| reviewed_human | boolean | no | false | true when a `kb.review` holder approved a machine-translated version (publish gate) |
| created_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(article_id, version_no)`.
FK:
- `(workspace_id, source_version_id) -> versions(workspace_id, id)`
- `(workspace_id, article_id) -> kb_articles(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, category_id) -> kb_categories(workspace_id, id)`
- `(workspace_id, author_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, reviewer_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, source_version_id) -> kb_article_versions(workspace_id, id)`
Check: `state IN ('draft','in_review','published','superseded')`; `review_state IN ('requested','approved','changes_requested')`.
Indexes:
- `(workspace_id, article_id, version_no desc)` : history / restore

### 14.7 `kb_audience_scopes`
**Tier:** GA

Restricts `customers` audience to specific orgs/tiers. [std]: `target_type text check in ('article','category')`, `target_id uuid not null`, `scope_type text check in ('customer','tier')`, `scope_id uuid not null`, unique(target_type, target_id, scope_type, scope_id). No scopes = all customers. (P04.2, confirmed Nov 17: KB audiences per organisation and per tier are the only customer-facing content sharing in v1.) `scope_id` for `scope_type='customer'` is a composite FK to `customers(workspace_id,id)` and for `'tier'` to `customer_tiers(workspace_id,id)` (05 3.1), both enforced by trigger (polymorphic column). Index `(workspace_id, target_type, target_id)`, `(workspace_id, scope_type, scope_id)`. Events: `kb_article.updated` / `kb_category.updated` (`changed` contains `audience_scopes`). Permission `kb.publish` (articles), `kb.category.manage` (categories).


**Columns of `kb_audience_scopes`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK; standard column |
| workspace_id | uuid | no |  | standard column |
| target_type | text | no |  | CHECK in (`article`,`category`) |
| target_id | uuid | no |  |  |
| scope_type | text | no |  | CHECK in (`customer`,`tier`) |
| scope_id | uuid | no |  | polymorphic: `customers(workspace_id,id)` for `customer`, `customer_tiers(workspace_id,id)` for `tier`; enforced by trigger |
| created_at | timestamptz | no | now() | standard column |
| updated_at | timestamptz | no | now() | standard column |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(target_type, target_id, scope_type, scope_id)`.
No FK (by design): `target_id` (article or category) and `scope_id` (customer or tier) are polymorphic columns; the composite FKs are enforced by trigger because one column cannot reference two tables.
Indexes:
- `(workspace_id, target_type, target_id)`
- `(workspace_id, scope_type, scope_id)`

### 14.8 `kb_feedback`
**Tier:** GA

[std without updated_at]: `article_id` FK; `helpful bool not null`; `comment text null` (<= 1000, plain text only); `user_id uuid null`; `session_hash bytea null` (daily-rotating HMAC of ip+ua, no raw IP); `channel text not null check in ('public','customer','agent')`; `language text`; `article_version_id uuid null`; `handled_at timestamptz null`. Unique `(article_id, coalesce(user_id::text, encode(session_hash,'hex')), (created_at::date))` limits spam (one vote/day/viewer). Indexes: `(workspace_id, article_id, created_at desc)`; `(workspace_id, helpful, handled_at) where helpful=false and comment is not null` : feedback triage list. Retention: 2 years; comment text purged with user on erasure (service). Written by `kb_public_record_feedback` (public) or API. Events: `kb_feedback.submitted` (catalogue). Permission `kb.feedback.create` (submit); `kb.feedback.read` (read comments and counts). `user_id` is a user reference (17c).


**Columns of `kb_feedback`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (assumed: surrogate added; the prose has none) |
| workspace_id | uuid | no |  | tenant key |
| article_id | uuid | no |  | FK kb_articles, ON DELETE CASCADE |
| helpful | boolean | no |  |  |
| comment | text | yes |  | <= 1000, plain text only |
| user_id | uuid | yes |  | user reference (17c) |
| session_hash | bytea | yes |  | daily-rotating HMAC of ip+ua, no raw IP |
| channel | text | no |  | CHECK in (`public`,`customer`,`agent`) |
| language | text | yes |  | (nullability assumed) |
| article_version_id | uuid | yes |  | FK kb_article_versions |
| handled_at | timestamptz | yes |  |  |
| created_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
Unique `(article_id, coalesce(user_id::text, encode(session_hash,'hex')), (created_at::date))` (one vote per day per viewer; expression index).
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, article_id) -> kb_articles(workspace_id, id)` ON DELETE CASCADE
- `(workspace_id, article_version_id) -> kb_article_versions(workspace_id, id)`
Check: `channel IN ('public','customer','agent')`; `char_length(comment) <= 1000`.
Indexes:
- `(workspace_id, article_id, created_at desc)`
- `(workspace_id, helpful, handled_at) WHERE helpful = false AND comment IS NOT NULL` : feedback triage list

### 14.9 `kb_search_log`
**Tier:** later

Monthly partitioned by `created_at`; PK `(created_at, id)`. Columns: `id uuid`, `workspace_id`, `created_at`, `query text not null` (<= 200, lowercased), `normalized_query text not null` (stemmed key for grouping), `language text`, `channel text check in ('public','customer','agent','deflection')`, `result_count int not null`, `clicked_article_id uuid null`, `user_id uuid null`, `session_hash bytea null`. Indexes: `(workspace_id, created_at desc)`; `(workspace_id, normalized_query, created_at) where result_count = 0` : "no result" gap analysis. Aggregation job writes `kb_daily_stats`. Retention: 180 days (drop partitions). No IP stored. Events: `kb_search.logged` (catalogue; analytics only, batched, not via outbox). Permission `kb.feedback.read`.


**Columns of `kb_search_log`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (part 2) |
| workspace_id | uuid | no |  | tenant key |
| created_at | timestamptz | no | now() | PK (part 1); partition key (monthly) |
| query | text | no |  | <= 200, lowercased |
| normalized_query | text | no |  | stemmed key for grouping |
| language | text | yes |  | (nullability assumed) |
| channel | text | no |  | CHECK in (`public`,`customer`,`agent`,`deflection`) |
| result_count | int | no |  |  |
| clicked_article_id | uuid | yes |  |  |
| user_id | uuid | yes |  | user reference (17c) |
| session_hash | bytea | yes |  |  |

PK `(created_at, id)`.
No FK (by design): append-only partitioned log (monthly by `created_at`; the partition key is part of the PK); article and user ids may outlive the rows they point at (180 d retention).
Indexes:
- `(workspace_id, created_at desc)`
- `(workspace_id, normalized_query, created_at) WHERE result_count = 0` : "no result" gap analysis

### 14.10 `kb_deflections`
**Tier:** GA

[std without updated_at]: `session_hash bytea null`, `user_id uuid null` (customers), `suggested_article_ids uuid[] not null`, `shown_at`, `outcome text not null default 'shown' check in ('shown','solved','ticket_created','abandoned')`, `article_id uuid null` (the one that solved), `issue_id uuid null` (ticket created after suggestions), `query_text text null` (title the user typed, <= 200, kept only when workspace setting `kb.log_ticket_titles`). Index `(workspace_id, created_at desc)`, `(workspace_id, outcome, created_at)`. Metric: `deflection_rate = solved / (solved + ticket_created)` per day. Retention 365 days. Events: `kb_deflection.recorded` (catalogue; `resolved` true when solved). Permission `kb.feedback.create` (write own), `kb.feedback.read`.


**Columns of `kb_deflections`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no |  | PK (assumed: surrogate added; the prose has none) |
| workspace_id | uuid | no |  | tenant key |
| session_hash | bytea | yes |  |  |
| user_id | uuid | yes |  | customers; user reference (17c) |
| suggested_article_ids | uuid[] | no |  |  |
| shown_at | timestamptz | no | now() | (default assumed) |
| outcome | text | no | 'shown' | CHECK in (`shown`,`solved`,`ticket_created`,`abandoned`) |
| article_id | uuid | yes |  | the article that solved |
| issue_id | uuid | yes |  | ticket created after the suggestions |
| query_text | text | yes |  | <= 200; kept only when workspace setting `kb.log_ticket_titles` |
| created_at | timestamptz | no | now() |  |

PK `(id)`.
Unique `(workspace_id, id)` (target of composite tenant FKs).
FK:
- `(workspace_id, user_id) -> workspace_members(workspace_id, user_id)`
- `(workspace_id, issue_id) -> issues(workspace_id, id)`
- `(workspace_id, article_id) -> kb_articles(workspace_id, id)`
Check: `outcome IN ('shown','solved','ticket_created','abandoned')`.
Indexes:
- `(workspace_id, created_at desc)`
- `(workspace_id, outcome, created_at)`

### 14.11 `kb_article_stats_daily` and `kb_daily_stats`
**Tier:** GA

`kb_article_stats_daily`: PK `(article_id, stat_date, channel)`; `workspace_id`, `article_id` FK, `stat_date date`, `channel text check in ('public','customer','agent')`, `views int`, `unique_viewers int` (approx via daily session count), `helpful_yes int`, `helpful_no int`, `search_clicks int`, `deflected int`, `inserted_in_replies int`. Written via batched upsert (`ON CONFLICT DO UPDATE SET views = t.views + EXCLUDED.views`) every 60 s by the drain job from `kb_event_buffer` (14.13). `kb_daily_stats`: PK `(workspace_id, stat_date, language, channel)`; `searches int`, `searches_no_result int`, `suggestions_shown int`, `deflected int`, `tickets_after_suggestion int`. Indexes: `(workspace_id, stat_date)`; `(workspace_id, article_id, stat_date)`. Retention: forever (small). Events none. RLS standard (writes via definer function for the public path).


`kb_article_stats_daily` [no-std]:

**Columns of `kb_article_stats_daily`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | tenant key |
| article_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2) |
| channel | text | no |  | PK (part 3); CHECK in (`public`,`customer`,`agent`) |
| views | int | no | 0 | (defaults assumed for all counters) |
| unique_viewers | int | no | 0 | approx via daily session count |
| helpful_yes | int | no | 0 |  |
| helpful_no | int | no | 0 |  |
| search_clicks | int | no | 0 |  |
| deflected | int | no | 0 |  |
| inserted_in_replies | int | no | 0 |  |

PK `(article_id, stat_date, channel)`.
FK:
- `(workspace_id, article_id) -> kb_articles(workspace_id, id)` ON DELETE CASCADE
Indexes:
- `(workspace_id, stat_date)`
- `(workspace_id, article_id, stat_date)`
RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).

`kb_daily_stats` [no-std]:

**Columns of `kb_daily_stats`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| workspace_id | uuid | no |  | PK (part 1) |
| stat_date | date | no |  | PK (part 2) |
| language | text | no |  | PK (part 3) |
| channel | text | no |  | PK (part 4); CHECK in (`public`,`customer`,`agent`,`deflection`) (assumed: same list as `kb_search_log.channel`) |
| searches | int | no | 0 | (defaults assumed) |
| searches_no_result | int | no | 0 |  |
| suggestions_shown | int | no | 0 |  |
| deflected | int | no | 0 |  |
| tickets_after_suggestion | int | no | 0 |  |

PK `(workspace_id, stat_date, language, channel)`.
No FK (by design): rollup table: dimension ids are kept after the row they point at is deleted, so no FKs by design; written only by the drain job.
Indexes:
- `(workspace_id, stat_date)`

### 14.12 `kb_slug_redirects` (F13 R-3)
**Tier:** later

[std; as built (api #210) it also has a surrogate `id uuid` with `UNIQUE (workspace_id, id)` because migrationlint requires that key on every tenant table; the primary key is unchanged]: PK `(workspace_id, language, old_path)`; `language text not null`, `old_path text not null`, `target_type text not null check in ('article','category')`, `target_id uuid not null` (no FK, polymorphic; dangling rows answer 404), `created_at`. Written when slug, parent or category path changes (SEO: old URLs answer 301). RLS standard; `draqen_public` reads only through view `kb_public_redirects` (14.1). Retention: kept while the target exists. Events none.

Note (Dec 17 2026, owner answer, board item 56, D17-3, B79-KBREDIR1): `kb_public_redirect` returns `target_path` WITHOUT the `/{lang}/` prefix; the caller (the `kb-public` origin redirect handler, F13:KB-16) builds `/{lang}/{target_path}` from the language it already passed in.


**Columns of `kb_slug_redirects`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | uuid | no | gen_random_uuid() | as built (api #210): surrogate, `UNIQUE (workspace_id, id)` for the tenant-key lint; not the primary key |
| workspace_id | uuid | no |  | PK (part 1) |
| language | text | no |  | PK (part 2) |
| old_path | text | no |  | PK (part 3) |
| target_type | text | no |  | CHECK in (`article`,`category`) |
| target_id | uuid | no |  | polymorphic, no FK (dangling rows answer 404) |
| created_at | timestamptz | no | now() |  |

PK `(workspace_id, language, old_path)`.
No FK (by design): `target_id` is polymorphic (`target_type`); dangling rows answer 404.
RLS: tenant policy; `draqen_public` reads only through the view `kb_public_redirects` (14.1).

### 14.13 `kb_event_buffer` (UNLOGGED, F13 R-4)
**Tier:** later

Buffer for batched stats upserts without in-process memory (Lambda). `id bigserial` PK; `workspace_id uuid not null`, `article_id uuid not null`, `kind text not null check in ('view','helpful_yes','helpful_no','search_click','deflected','inserted','helpful_yes_undo','helpful_no_undo')`, `channel text not null check in ('public','customer','agent')`, `language text`, `session_hash bytea null`, `created_at timestamptz not null default now()`. Index `(created_at)`. RLS ENABLE, FORCE and `ws_isolation` as built (api #210; the drain sets the workspace per batch); `draqen_app` has no privilege; written only by the definer helpers and `kb_public_record_event`, drained by job `kb.aggregate_stats` (as built in api #210 and decided by the owner, Option A, Dec 15 2026, B72-KBDRAIN1: the drain role is `draqen_rollup` with SELECT and DELETE, the existing writer of the stats tables) into `kb_article_stats_daily` / `kb_daily_stats`, retention 2 days. Not exported, not synced.


**Columns of `kb_event_buffer`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Notes |
|---|---|---|---|---|
| id | bigserial | no |  | PK (identity sequence; the one deliberate non-uuid PK: node-local drain buffer, never referenced, never synced) |
| workspace_id | uuid | no |  | tenant key |
| article_id | uuid | no |  |  |
| kind | text | no |  | CHECK in (`view`,`helpful_yes`,`helpful_no`,`search_click`,`deflected`,`inserted`,`helpful_yes_undo`,`helpful_no_undo`) |
| channel | text | no |  | CHECK in (`public`,`customer`,`agent`) |
| language | text | yes |  |  |
| session_hash | bytea | yes |  |  |
| created_at | timestamptz | no | now() |  |

PK `(id)`.
No FK (by design): transient buffer (2 days retention), drained by job `kb.aggregate_stats`.
Indexes:
- `(created_at)` : drain / purge
RLS: ENABLE, FORCE and `ws_isolation` as built (api #210), no privilege for `draqen_app`; written only by the definer helpers and `kb_public_record_event`; drained by `draqen_rollup` (SELECT and DELETE) as built in api #210; owner decision Option A, Dec 15 2026 (B72-KBDRAIN1). Not exported, not synced.

## 14a. Domain history: `planning_events`
**Tier:** GA


Purpose: the append-only history behind the Activity/History tabs of projects, cycles, releases, documents, KB articles, saved views and dashboards (catalogue "stores" `project_events`, `cycle_events`, `release_events`, `doc_events`, `kb_events`, `view_events`, `dashboard_events`, `report_runs` are filters of this table by `entity_kind`, except `report_runs` = `dashboard_schedule_runs` and `share_links`/`cycle_snapshots` which are their own tables). Monthly range-partitioned by `created_at` from day one (convention; partition job `planning.manage_partitions`, 3 months ahead). PK `(created_at, id)`.

| Column | Type | Null / default | Notes |
|---|---|---|---|
| id | uuid | not null | UUIDv7 app-side |
| created_at | timestamptz | not null default now() | partition key |
| workspace_id | uuid | not null | |
| entity_kind | text | not null | check in (`project`,`milestone`,`project_update`,`initiative`,`initiative_update`,`cycle`,`release`,`document`,`kb_article`,`kb_category`,`view`,`dashboard`) (batch 27 events already named `planning_events` [initiative]; the two initiative kinds were missing from this list, added Dec 2 2026) |
| entity_id | uuid | not null | no FK (events outlive purged rows) |
| event_type | text | not null | exactly a name in `catalogs/events.md` or addenda 04-events |
| actor_type | text | not null | `user,api_key,app,rule,loop,integration,sync,import,system,share_link` (S9 list) |
| actor_id | uuid | null | user reference when `actor_type='user'` (17c) |
| change_group_id | uuid | not null | one per request/tx, shared by the rows of one mutation |
| sync_id | bigint | not null | `workspace_sync.last_sync_id` allocated in the same transaction (R7) |
| visibility | text | not null default `'internal'` | `internal` or `customer` (customer rows only for `release.notes_published` and published KB events) |
| payload | jsonb | not null | v1 `{"v":1,"changes":[{"field","from","to"}],"data":{...}}`, same shape as `issue_events.payload` (02 3.24), `check (pg_column_size(payload) < 16384)`; rich text never inline |

Indexes: partition-local `(workspace_id, entity_kind, entity_id, created_at desc, id desc)` : History tab keyset; `(workspace_id, sync_id)` : sync and analytics sink; `(workspace_id, event_type, created_at desc)` : webhook backfill, ops. RLS standard + restrictive guard (`coalesce(current_setting('app.member_type',true),'customer')='internal' OR visibility='customer'`). Immutable: no UPDATE/DELETE grant to `draqen_app`; only the partition job detaches. Retention: kept for the life of the entity; `retention_policies` key `planning.events` may detach partitions older than N months (default: keep). Events: none (it is the store). Permission: reading follows the entity (`project.read`, `cycle.read`, `release.read`, `doc.read`, `kb.read.internal`, `view.read`, `dashboard.read`).

## 15. Invariants and business rules (DB vs service)

| Rule | Enforced |
|---|---|
| All cross-tenant FKs composite `(workspace_id, x_id)`; RLS fail-closed GUC | DB |
| Project dates `target >= start`; priority 0..4; status/health value lists; progress 0..100 | DB checks |
| Project dependencies acyclic; no self edge | DB (constraint trigger) |
| Initiative hierarchy: no self link, no cycle, depth <= 5 levels, unique pair, same tenant (`initiative_relations`, 5.15) | service under a per-workspace advisory lock + DB deferred constraint trigger and composite FKs |
| Project-initiative links: unique pair, same tenant; a project is never linked to an initiative and also to its ancestor or descendant, checked on a new link and on a new hierarchy edge (`initiative_projects`, 5.16) | service under the SAME advisory lock as 5.15 + DB deferred constraint triggers (`initiative_projects_guard`, `initiative_relations_guard`) and composite FKs |
| Milestone belongs to same project as issue; cycle belongs to the issue's team | DB triggers in 02 (`issues` invariant 5) on top of the composite FKs to this file's tables |
| Cycles of one team never overlap including cooldown; unique number per team | DB (gist exclusion, unique) |
| Only one `cycle` review document per cycle | DB (partial unique on `documents(cycle_id)`) |
| Cycle completion undo within 24 h only for untouched issues | service |
| Version scope vs issue team/project; one release per version | DB (unique `version_id`) + service |
| `saved_views` team scope iff `team_id`; system views not deletable | DB check + service |
| Customer shares only on `customer_visible` views and customer-safe dashboards; customer visibility predicates cannot be removed | service + DB trigger on share tables |
| Share link expiry <= `share.max_expiry_days`; token only stored hashed; link principal is always `guest` (D-plan-7) | service / DB (no raw column, `auth.resolve_share`, restrictive RLS) |
| One `planning_events` row per fine-grained event, same tx as the change, append-only (no UPDATE/DELETE grant) | DB grants + service |
| `dashboard_widgets` <= 30 per dashboard | DB trigger |
| Dashboards <= 50 per user | service with advisory lock |
| Doc scope exclusivity; parent in same scope; depth <= 8 | DB check + trigger / service |
| Doc update `seq` unique and gapless per doc | DB (row lock allocator) |
| KB audience not broader than category; public articles require category; published requires published_version | DB checks + service |
| KB translation uniqueness per language | DB unique |
| Rollup dimensions use NIL not NULL; one writer role | DB (NOT NULL, grants) |
| Rollup values reproducible from `issue_events`/`worklogs` (idempotent upserts) | job design |
| Rich text fields: `{schema, doc}`; unknown nodes rejected; text derived in same tx | service |
| Collab ticket single use (`collab_tickets_used`); chunk rows expire in 60 s | DB (PK conflict) + sweeper |
| Cycle with `completion_undone_at` is never auto-completed again | service (tick) |
| Saved view per-user override only reads/writes the caller's row | service + RLS standard |

## 16. Example rows and seed data

Blueprint differences (applied by domain 03 `blueprints`; this domain provides the payloads):
| Item | Software team | Customer support | Blank |
|---|---|---|---|
| Cycles | enabled, length 14 d, cooldown 0, auto-create 2 ahead, auto-rollover on, capacity off, unit points | disabled | disabled |
| System views per team (`system_key`) | `team.all`, `team.active`, `team.backlog`, `team.board`, `team.cycles` marker | `team.all`, `team.active`, `team.triage` plus 05's `queue.unassigned`, `queue.mine`, `queue.breaching_soon`, `queue.waiting_on_customer` (or `queue.waiting_on_customer_replies` when the team has no pause rule), `queue.all`; workspace-level `customers.all` (`entity_type='customer'`) | `team.all` |
| Project templates | "Feature project" (milestones Design/Build/Beta/GA, reminder rule off), "Bug bash" | none | none |
| Document templates | `meeting_notes`, `spec`, `runbook`, `cycle_review` | `runbook`, `meeting_notes` | `meeting_notes` |
| Role dashboard templates | `tpl_developer` (my open by priority, cycle burndown, PR review list), `tpl_product` (roadmap KPIs, project health distribution, throughput trend), `tpl_ops` (flow metrics, SLA, time) | `tpl_support_lead` (queue by status, SLA at risk, backlog age, CSAT/KB deflection, customer top-10) , `tpl_ops` | none |
| Built-in dashboards | `team_health`, `cycle`, `time` | `support`, `sla`, `customer`, `time` (03's preset `support_overview` expands to `support` + `sla` + `customer`) | `team_health` |
| KB | disabled (internal runbooks only) | site enabled draft, categories "Getting started", "Billing", "Troubleshooting" (audience customers) | disabled |
| Version states | `planned,in_progress,released,archived` | n/a | same |

Example `saved_views` row (system view):
```json
{"entity_type":"issue","scope":"team","team_id":"<DQ team>","name":"Active","is_system":true,"system_key":"team.active",
 "filter":{"state":{"type":{"in":["started","unstarted"]}}},"filter_schema_version":1,
 "display":{"v":1,"layout":"list","group_by":["status"],"order_by":[{"field":"manual","dir":"asc"},{"field":"priority","dir":"asc"},{"field":"updated_at","dir":"desc"}],"show_sub_issues":false,"density":"compact"}}
```
Example `projects` row: `name "Billing revamp", slug "billing-revamp-k3f9", status "started", health "at_risk", priority 2, lead_id <u>, start_date 2026-10-01, target_date 2026-12-15, scope_count 84, completed_count 31, progress_pct 36.90, visibility "internal"`.
Example `cycles` row: `team DQ, number 24, starts_at 2026-11-16T00:00Z, ends_at 2026-11-30T00:00Z, cooldown_ends_at 2026-11-30T00:00Z, auto_created true, capacity_unit points`.
Example `share_links` row (roadmap): `target_type roadmap, target_id null, mode live, restrict_customer_id <Acme>, restrict_mode visibility, config {"v":1,"filter":{"visibility":{"eq":"customer_visible"}},"zoom":"quarter","hide_fields":["lead","priority"]}, expires_at 2027-02-15`.
Example `doc_updates`: `document_id <d>, seq 10231, update \x..., client_id 'conn-8f2', user_id <u>, origin 'client', size_bytes 412`.
Example `kb_articles`: `language en, slug "reset-your-password", audience customers, status published, tags {"login","password"}, search_config english`.

## 17. Requests to other domains

Verified against the owners' files (Nov 16). Items marked "already in <file>" were found implemented there and need no further action.

| To | Table / item | Request | Status / reason |
|---|---|---|---|
| 01 identity | `auth` schema, roles | Add `auth.resolve_share(token_hash bytea)`, `auth.touch_share(link_id uuid)`, `auth.resolve_kb_site(host text)`, `auth.kb_record_event/feedback(...)` (definitions in 14.1; `auth.resolve_kb_site` also returns `branding jsonb`, F13 R-6) to the `auth` SECURITY DEFINER set owned by `draqen_auth`; `draqen_public` itself is created by this file's migration 001 (NOLOGIN grant target, no BYPASSRLS, no table grants); 01 only grants it `EXECUTE` on the `auth.*` functions it needs | replaces this file's former `draqen_definer`; keeps one BYPASSRLS role |
| 01 identity | `app.set_context` | accept `actor_type` value `share_link` with `member_type='guest'` and nil `user_id`; the GUC is `app.actor_type` (R22, S16) | link principal, D-plan-7 |
| 01 identity | `role.deleted`, `group.deleted`, `team.archived`, `member.removed` | cleanup consumers here remove/expire matching `saved_view_shares`, `dashboard_shares`, `saved_view_pins`, `favorites`, `project_members`, `project_subscribers`, `member_capacity` rows (events exist in catalogue 3.7/3.21) | polymorphic share targets have no FK |
| 02 issues | `issues` columns (R5 confirmation) | This file relies on exactly these columns: `project_id`, `milestone_id`, `cycle_id` (tenant FKs, in 02 3.6 `SET NULL (col)`), `status_category`, `team_id`, `issue_type_id`, `priority`, `priority_sort`, `estimate_points`, `assignee_id`, `created_by_id`, `reporter_id`, `customer_id`, `visibility`, `sla_state`, `sla_next_due_at`, `has_sla`, `last_customer_reply_at`, `demand_customer_count`, `demand_request_count`, `demand_revenue_cents` (S3; 02 uses the same name), `title_text`, `deleted_at`, `unique(workspace_id,id)` | R5. FKs to this domain's tables: `(workspace_id, project_id) -> projects`, `(workspace_id, milestone_id) -> milestones`, `(workspace_id, cycle_id) -> cycles`, each with `unique(workspace_id,id)` here |
| 02 issues | `issues` indexes | `(workspace_id, project_id, status_category)`, `(workspace_id, milestone_id, ...)`, `(workspace_id, cycle_id, ...)`, `(workspace_id, team_id, status_category)` for stock | already in 02 3.6.1 item 25 and the team indexes; verified |
| 02 issues | `issue_events` | **S15 requirement**: `issue_events.team_id uuid` (team of the issue at event time, denormalised at write, no FK) with partition-local index `(workspace_id, team_id, created_at) where team_id is not null`; payload extras `from_category`/`to_category` on status events and the `ctx` block `{team_id, project_id, issue_type_id, status_category, assignee_id, priority}` on every fine-grained issue event; the rollups never join back to `issues` for flow dimensions. Verified in 02 3.24 (column is nullable there: rows with `team_id is null`, such as imported history before backfill, are skipped by flow recompute and reported by `analytics_health`; an `analytics_rebuild` after 02's backfill fixes them) | flow recompute (12.8) and `at_risk_count` (12.5); closes D-plan-11 |
| 02 issues | `reactions` | `target_type` also `project_update`, `document_comment` | **still open**: 02 3.16 allows only `issue`, `comment` and ties each row to an `issue_id`; until 02 accepts, reactions on project updates and document comments are not offered (catalogue `reaction.added` enum already lists them) |
| 02 issues | `worklogs` | `started_at`, `seconds`, `is_billable`, `user_id`, `issue_id`; index `(workspace_id, started_at)`; events `worklog.*` | R19; names verified in 02 3.21 except `is_billable` (to be added by 02) |
| 02 issues | `mentions`, `external_refs`, `files` | entity types `document`, `document_comment`, `project_update`, `kb_article`; external_refs kind `slug`; file purposes `share_snapshot`, `dashboard_report`, `project_resource` | R20 (02 3.17/3.18/3.27 to be extended by 02) |
| 03 workflow-config | `setting_defs` | register the keys of section 4 (03's list lacks `kb.log_ticket_titles`, workspace scope, default false, to be added) with defaults, scopes and `lockable`: `cycles.*` and `projects.*` scopes workspace+team; `docs.*`, `share.*`, `dashboards.*`, `analytics.today_refresh_s`, `kb.*` workspace only | scheduler/jobs |
| 03 workflow-config | `user_prefs` | none: 03 3.34 already has `default_home` (`dashboard`/`saved_view`) + `default_home_ref_id` (this domain nulls the ref on delete) | already in 03; `dashboard_role_templates.set_as_home` |
| 03 workflow-config | `blueprints.definition` | 03 5.1.1 already has the parts `system_views`, `project_templates`, `document_templates`, `dashboard_templates` and `dashboards`, each `[{preset: <04 preset key>}]`; the preset keys are those of section 16 (`support_overview` = `support`+`sla`+`customer`); apply calls `views.SeedSystem`, `projects.SeedTemplates`, `docs.SeedTemplates`, `dashboards.ApplyPreset` | already in 03; blueprint apply |
| 03 workflow-config | `custom_field_defs` | `entity_type in ('issue','project')` (default `issue`) so `projects.custom` is activated | D-plan-8 **accepted** (03 3.x); values keyed by field id (5.1) |
| 03 workflow-config | `statuses.category`, `workspace_regional.timezone`, `project_role_defaults.project_id -> projects(workspace_id,id)` | confirm only | already in 03 (3.x statuses; workspace_regional; 3.20 role defaults) |
| 05 service-desk | `customers`, `customer_tiers` | `unique(workspace_id,id)` on both (targets of `share_links.restrict_customer_id`, `saved_view_shares`, `kb_audience_scopes`, `documents.customer_id`) | already stated in 05 3.2; verified |
| 05 service-desk | SLA rollup sources | `sla_stats_daily` is **owned here** (S1, 12.5). 05 only guarantees the source fields and events: `issue_sla` columns `id, metric, policy_id, started_at, state, stopped_at, breached_at, elapsed_s, target_s, extension_s, paused_total_s`; events `issue_sla.set|met|breached|at_risk|stopped|due_changed` stored in `issue_events` (payload `sla_id`, `kind`); 05's job `sla.rollup` and its reading of `sla_stats` are obsolete (05 4.15 and its text to be aligned by 05) | S1 |
| 05 service-desk | `customers.visibility_filter` (jsonb AST wrapper) and its compiled predicate (05 3.2.1, 7.2) | planner rule 3 forces the live path when the target customer has a non-null filter; `share_links.restrict_mode='visibility'` reuses the compiled predicate; both verified present in 05 3.2 | verified |
| 06 platform | `jobs`, `outbox`, partition manager | see 17b; partition registry entries for `doc_updates`, `kb_search_log`, `dashboard_schedule_runs`, `daily_issue_stats`, `daily_time_stats`, `planning_events` | async work |
| 06 platform | `workspace_sync` | rollups read `last_sync_id` (R7) | watermarks |
| 06 platform | `embeddings` | entity types `kb_article`, `document` (refresh on `kb_article.published`, `document.content_saved`) | semantic search |
| 06 platform | `notification_types` | add `project_update`, `view_match`, `release_notes` (names per `catalogs/events.md` 4.2; 06's seed list uses other keys and lacks these) | notifications |
| 01 identity | S1 visibility function | export the level part of 4.4 as `security.viewer_scope(workspace_id, user_id) -> {override bool, full_levels uuid[], mixed_levels uuid[]}` (cheap, cached per request) and as the SQL predicate used by live queries; no other contract needed | P04.1; used by `Analytics` (12.10) |
| 02 issues | S1 rollup inputs | `issues.security_level_id` with partial index `(workspace_id, security_level_id) where not null`; `issue.security_level_changed` payload `{from_level_id, to_level_id}` (consumed as dirty marker); level members table `security_level_members` subject types as in S1 2; `worklogs` inherit the issue's level; `security_levels.id` stable after archive | P04.1 |
| 03 workflow-config | settings and strings | `security.show_hidden_counts` (workspace, bool, default false), `customers.currency`, `customers.fx_rates` (P03.3); language-pack keys `analytics.hidden.*` of 11.5 with English text | P04.1, P04.5 |
| 06 platform | retention, notifications, search | `analytics.rollups` retention covers `daily_issue_level_counts`; `view.new_match` never counts or names restricted rows the subscriber cannot see (06's matcher uses the subscriber's predicate); webhooks suppress restricted rows' events per P06.6 (not a 04 table) | P04.3 |
| 06 platform | `audit_log` | audit rows for events marked `AU` in the catalogue: `share_link.created/revoked`, `dashboard_schedule.*`, `project.dates_changed`, `document.locked/unlocked`, `kb_site.published` | compliance |
| 06 platform | role naming | BI role is `draqen_reporting` (schema `reporting`), S2; 06 renames its `draqen_bi` | closed by S2 |

## 17a. Resolved requests

| From | Request | Decision | Where implemented |
|---|---|---|---|
| 01 | `projects` `unique(workspace_id,id)` for `role_assignments.scope_type='project'` target validation | accepted | all tables carry `unique(workspace_id,id)` (`[std]`, 3) |
| 01 | `dashboards`/`saved_views` shares reference `groups`/`roles` (composite uniques) | accepted; share targets validated by service/trigger, cleanup on `group.deleted`/`role.deleted` | 9.3, 11.3, 17 |
| 01 | `reassign_user()` contract, R21 | accepted | 17c |
| 01 | recommendation: restrictive RLS on customer/guest data (4.5) | accepted for planning tables a guest can read | 14.1 |
| 02 | `unique(workspace_id,id)` on `projects`, `milestones`, `cycles`; `cycles.team_id`; `milestones.project_id` | accepted | 5.1, 5.11, 6.1 |
| 02 | `ON DELETE SET NULL (col)` for `issues.project_id/milestone_id/cycle_id` | accepted; deletion is soft, hard purge job nulls first | 5.1, 15 |
| 02 | cycle rollover updates `issues.cycle_id` through the issue service | accepted; completion calls the issue service, event `issue.cycle_changed` (`reason='rollover'`) | 6.4 |
| 02 | `issue_versions` owned here with tenant FK to `issues` | accepted | 7.2 |
| 03 | `projects(workspace_id,id)` as target of `project_role_defaults` | accepted | 5.1 |
| 03 | dashboard preset registry key `support_overview` | modified: alias of builtin set `support`+`sla`+`customer`; registry = `dashboards.system_key` values | 11.7, 16 |
| 05 | R-7 `saved_views` supports `entity_type='customers'`, `is_system`, `system_key`, scope `team`, seeded rows from 05 9.1 | modified: spelling is **`customer`** (catalogue `view.created` enum, `favorites.target_type`); customer views are scope `workspace`/`personal` (customers have no team); 05's queue views are issue views with scope `team` and `system_key` namespace `queue.*`, instantiated per team by `views.SeedSystem`; `customers.all` seeded workspace-wide. 05 must read `customers` as `customer` in its section 9.1 and R-7 text | 9.1, 16 |
| 05 | R-7 widget "top requested" reads `issues.demand_*` | accepted: widget type `customer`, kind `top_requested` (live query using 02's demand indexes), entitlement `dashboards_adv` | 11.5 |
| 05 | SLA widgets and `sla_stats_daily` | modified by S1: neither side had the table; **this file defines `sla_stats_daily`** (12.5) fed from 05's `issue_sla` and `issue_sla.*` events; widget `sla` reads it | 12.5 |
| 06 | `saved_views` `unique(workspace_id,id)`; `dashboards` id for `export_schedules.source_dashboard_id` | modified by 06: `export_schedules` keep only `kind='view'`; dashboard schedules stay here | 3, 9.1, 11.4 |
| 06 | outbox topic `analytics`, jobs, partition manager entries | accepted, listed in 17b | 17b |
| P04 | S1 dashboards: `security_level_id` on every rollup family, `{visible, hidden_count}` contract, setting `security.show_hidden_counts`, CSV split | accepted; envelope field names are `visible_count`/`hidden_count` plus `hidden{state,reason,basis}`; extra table `daily_issue_level_counts` (hidden-safe dimensions only) | 11.5, 12.1-12.6, 12.9, 12.10 |
| P04 | Documents internal only, remove customer share targets | accepted | 8.1 check, 13.1 `visibility`, D-plan-5 |
| P04 | Filter schema gains `security_level`; links, roadmap, release shares never expose restricted issues | accepted; no `include_restricted` for links | 8.1, 9.7 |
| P04 | Rollups use workspace currency with admin rate table | accepted; read-only consumer of 03's `customers.currency`, `customers.fx_rates` | 4, 12.10 note, 17 |
| P04 | Embeddings unaffected, issue embeddings carry level (06) | accepted, no change here | n/a (docs/KB embeddings unchanged) |

## 17b. Registry contributions (R18; 06 consolidates)

**Entitlement keys** (names from `catalogs/permissions.md` 1.7): used as is: `core`, `dashboards`, `documents`, `kb`, `kb_public`, `versions`, `roadmap`, `projects_adv`, `share_links`, `public_snapshot`, `scheduled_reports`, `bi_access`, `service_desk` (customer shares), `translation`. Proposed new: `dashboards_adv` (min plan Plus: widget types `flow`, `sla`, `customer`, `time`; replaces my earlier `dashboards.widget.flow|sla|customer`). Earlier names in this file mapped: `docs.collab`->`documents`, `kb.public_site`->`kb_public`, `kb.translations`->`translation`, `share.public_snapshot`->`public_snapshot`, `reports.scheduled`->`scheduled_reports`, `bi.read`->`bi_access`. Limits (not features) stay settings (section 4) with plan caps: `dashboards.max_widgets` 30, `dashboards.max_per_user` 50, `docs.collab.max_editors` 25, `share.max_expiry_days` 365.

**Job kinds** (`jobs.kind`): `analytics.rollup` (flow/stock/today refresh), `analytics.rebuild` (admin replay), `sla.rollup` (12.5; 06 24.2 lists it with owner 04), `analytics.purge_cache`, `planning.reconcile` (hourly counters), `planning.cycles_tick` (auto-create, auto-complete, cooldown), `planning.snapshot_nightly` (`cycle_snapshots`, `project_snapshots`), `planning.manage_partitions`, `planning.purge_trash` (30 d), `doc.compact`, `doc.sweep_rooms`, `doc.thin_versions`, `kb.prerender`, `kb.publish_scheduled`, `kb.aggregate_stats`, `kb.review_due`, `dashboard.report`, `share.snapshot`, `share.expire`, `views.poll_subscriptions`, `views.thin_versions`, `recents.prune`. Outbox topics: `analytics`, `views`, `publish`, `rollups` (queues `dq-events-analytics`, `dq-events-views`, `dq-events-publish`, `dq-events-rollups` in catalogue 5.1).

**Retention keys** (`retention_policies.key`, default): `planning.events` (keep), `planning.trash` (30 d, projects/views/dashboards/docs), `planning.project_snapshots` (while active + 2 y), `planning.cycle_completion_items` (30 d), `planning.share_links` (90 d after expiry/revoke), `planning.view_versions` (50 or 30 d), `planning.view_subscription_seen` (90 d), `planning.recent_items` (100 per user, 90 d), `planning.recent_searches` (20 per user), `planning.dashboard_schedule_runs` (90 d), `planning.report_files` (30 d), `analytics.rollups` (800 d; covers `sla_stats_daily`), `docs.updates` (24 h after snapshot), `docs.snapshots` (newest 2), `docs.versions` (7 d all, 90 d daily, then monthly), `kb.articles_trash` (90 d), `kb.search_log` (180 d), `kb.feedback` (2 y), `kb.deflections` (365 d).

**Notification types** (catalogue 4.2 names): `mention` (project updates, documents, doc comments), `reply` (doc comment threads), `assignment` (project lead/member), `project_update` (+), `view_match` (+), `release_notes` (+, customers), `system_notice` (cycle started/completed, `release.released`, `report_run.failed`, `kb_article.review_due`, `kb_article.status_changed`).

**Settings keys**: section 4 (all keys, including the F-doc additions). **F-doc additions to the registry**: job kinds `planning.cycle_rollover`, `planning.release_move`, `planning.release_announce`, `planning.completion_items_purge` (queue `jobs-bulk`; F11 R-F11-10), `views.match_tick`, `views.digest` (F07), `me.prune_recents` is replaced by the existing `recents.prune` (F09); retention key `planning.bi_credentials` (revoked rows 180 d, F23) and `recent_items` stays under `planning.recent_items` (F09's `me.recent_items` is not created). Consumed from 03 (P04): `security.show_hidden_counts`, `customers.currency`, `customers.fx_rates`. **Rollup tables added**: `daily_issue_level_counts` (retention `analytics.rollups`, partition registry entry for 06's partition manager, watermark key `daily_issue_level_counts`). **Job steps**: `analytics.rollup` gains step `level_counts` (re-aggregation after L0); `analytics.rebuild` one-off run by migration 064. **Cache**: purge consumer on `issue.security_level_changed`, `security_level.*` (12.9).

## 17c. User reference columns (R21: input for `reassign_user(workspace_id, from, to)` and GDPR/export tooling)

Strategy: columns marked R are rewritten by `reassign_user` (unique-conflict rows merged by keeping the target's row); E = anonymised/nullified on erasure; H = historical, left as is (pseudonymous id, no personal data); J = uuid inside JSONB, rewritten by exact-string replace in the listed paths.

| Table.column | Kind | Policy |
|---|---|---|
| `projects.lead_id`, `.created_by_id` (type user) | FK | R |
| `project_members.user_id`, `.added_by_id`; `project_subscribers.user_id` | PK / FK | R (merge duplicates) |
| `project_updates.author_id`, `.created_by_id` | FK | R, body kept |
| `project_dependencies.created_by_id`, `project_resources.created_by_id`, `project_templates.created_by_id`, `milestones.created_by_id` | actor | R |
| `cycles.created_by_id`; `member_capacity.user_id`, `.set_by_id` (unique cycle,user: merge by max capacity); `cycle_completions.completed_by_id`, `.undone_by_id` | FK | R |
| `versions.created_by_id`, `issue_versions.added_by_id`, `releases.created_by_id`, `.published_by_id` | FK | R |
| `share_links.created_by_id`, `.revoked_by_id` | actor | R |
| `initiative_projects.created_by_id`, `initiative_relations.created_by_id`, `initiative_label_assignments.created_by_id`, `initiative_issue_labels.created_by_id` (type user) | actor | R |
| `saved_views.owner_id`, `.created_by_id`; `saved_view_versions.changed_by_id`; `saved_view_shares.target_id` where `target_type='user'`, `.created_by_id`; `saved_view_subscriptions.user_id`; `saved_view_pins.user_id` | FK / polymorphic | R |
| `favorites.user_id`, `recent_items.user_id`, `recent_searches.user_id` | PK | R for favorites; recents/searches dropped on merge (personal), E on erasure |
| `dashboards.owner_id`, `.created_by_id`; `dashboard_shares.target_id` (user), `.created_by_id`; `dashboard_schedules.run_as_user_id`, `.created_by_id`; `dashboard_schedules.recipients` `$.users[*]` | FK / polymorphic / J | R, J |
| `documents.last_edited_by_id`, `.created_by_id`; `document_versions.authors[]` (array element); `document_comments.author_id`, `.resolved_by_id`, `.created_by_id`; `document_templates.created_by_id`; `doc_updates.user_id`; `collab_connections.user_id`; `document_links.target_id` where `target_type='user'` | FK / array / polymorphic | R; `doc_updates.user_id` H (partitioned, rewritten lazily by compaction); connections dropped |
| `kb_articles.owner_id`, `.created_by_id`; `kb_article_versions.author_id`, `.reviewer_id`; `kb_feedback.user_id`; `kb_search_log.user_id`; `kb_deflections.user_id` | FK | R; feedback/search/deflection user ids E (set null) on erasure |
| `saved_view_user_state.user_id` | PK / FK | R (target's row kept, source's dropped) |
| `documents.edit_lock_holder`; `collab_chunks.user_id`; `bi_credentials.created_by_id`, `.revoked_by_id` | FK | R (`collab_chunks` ephemeral, H) |
| `planning_events.actor_id` (actor_type user) | polymorphic | H (append-only; erasure replaces with the tombstone user) |
| `daily_issue_stats.assignee_id`, `sla_stats_daily.assignee_id`, `daily_time_stats.user_id` | rollup dimension | H on merge (rebuild of affected days queued via `analytics_watermarks.dirty`); E on erasure by mapping to NIL during rebuild |
| JSONB: `saved_views.filter`/`display`/`query_text`, `saved_view_versions.filter`, `dashboards.global_filters`, `dashboard_widgets.config`, `dashboard_schedules.global_filters`, `share_links.config` | J | uuid strings equal to `from_user_id` replaced (`me` is symbolic and untouched) |
| `project_updates.body_json`, `documents.content_json`, `document_comments.body_json` mentions | rich text | mentions of `from_user_id` rewritten by the text-mention rewriter (02's `mentions` table is the index) |

## F-doc requests resolved

Requests found in section 3 (`Data`, `Requests`) of the feature docs `features/F00` to `F28` that are addressed to this domain. Decisions follow `98-decisions-register.md` and `99-reconciliation.md` (S1 hidden counts, R12 catalogue addenda, R21 user references) and the alignment rule: custom field values of projects are keyed by field id as in 03.

| F-id | Request | Decision | Where | Reason |
|---|---|---|---|---|
| F07 | Q1 `saved_view_subscription_seen.notified_at` + partial index | accept | 9.5 | digest batches need an unnotified scan |
| F07 | Q2 `saved_view_subscriptions.last_match_sync_id`, `error_count`, `last_error` | accept | 9.4 | event-matcher watermark; auto-pause after 5 compile errors (D-plan-3 poll stays the fallback) |
| F07 | Q3 `saved_views.last_run_ms`, `last_run_at` | accept | 9.1 | sampled slow-view detection |
| F07 | Q4 `entity_type` stays `issue,project,customer`, extensible | accept | 9.1 (no change) | matches decision 13 and D-F07-5 |
| F07 | Q8 confirm GIN `search` and trigram on projects/documents | accept | 5.1, 13.1 (no change) | already present |
| F08 | R-F08-1 table `saved_view_user_state` | accept | 9.9, 17c, 19 step 21 | per-user display override; composite FKs, cascade with the view |
| F08 | R-F08-2 display options v1.1 (`sub_issue_depth`, `board.card_fields`, `board.wip_limits` shape, `board.collapsed_columns`, `table.frozen_columns`) | accept | 9.8 | additive, `display_schema_version` stays 1 |
| F09 | `my.*` system views seeded workspace-scope, never executed as saved views | accept | 9.1 `system_key` | fits `is_system => scope in (team, workspace)`; names listed |
| F09 | retention key `me.recent_items` and job `me.prune_recents` | modify | 17b | 04 already has `planning.recent_items` and job `recents.prune`; no second key (06 to drop the F09 names) |
| F09 | favorites cleanup consumer implemented in F09 | accept | 17 (existing cleanup rule) | consumer location is an implementation choice; same rows deleted |
| F10 | R-F10-1 `projects`/`milestones.restricted_count` | accept | 5.1, 5.11 | already designed in 12.10; now in the column lists |
| F10 | R-F10-2 guest roadmap partial index on `projects` | accept | 5.1 indexes | customer-visible roadmap range query |
| F10 | R-F10-3 index `project_updates (workspace_id, project_id, is_system, created_at desc)` | accept | 5.5 | reminder-rule probe |
| F10 | R-F10-4 `project_snapshots.canceled_count` | accept | 5.10 | scope-removed display |
| F10 | R-F10-5 GIN on `projects.custom` and activation of custom fields (values keyed by field id, not field key) | modify | 5.1 `custom`, JSONB note, D-plan-8, 17 | 03 accepted `entity_type`; 04 example keyed by field key replaced by field id (aligned to 03) |
| F10 | R-F10-7 `customer_projects` (05, DDL in F14) | accept | no 04 change | FK target `projects(workspace_id,id)` exists; project purge nulls/deletes link rows through 05 |
| F11 | R-F11-3 `cycles.completion_undone_at` | accept | 6.1, 15 | stops re-completion after undo |
| F11 | R-F11-4 `cycles`/`versions.restricted_issue_count` | modify | 6.1, 7.1 | renamed `restricted_count` to match projects, milestones and 12.10 (D-plan-13) |
| F11 | R-F11-5 `releases.publish_seq` | accept | 7.3 | announce idempotency |
| F11 | R-F11-6 index `cycles (workspace_id, team_id, cooldown_ends_at)` | accept | 6.1 | next-cycle lookup |
| F11 | R-F11-7 partial index `issue_versions (workspace_id, version_id, issue_id) where kind='fix'` | reject | 7.2 (no change) | existing `(workspace_id, version_id, kind, issue_id)` serves `kind='fix'` with the same order; a second index only adds write cost |
| F11 | R-F11-9 confirm unique `versions` name and `releases.version_id` | accept | 7.1, 7.3 (no change) | already present |
| F11 | R-F11-10 job kinds `planning.cycle_rollover`, `planning.release_move`, `planning.release_announce`, `planning.completion_items_purge` | accept | 17b | owner is 04 (planning namespace) |
| F11 | R-F11-11 `job.started.kind` gains `release_announce` | accept | catalogs/addenda/04-events.md B | new enum value, not in any catalogue |
| F11 | R-F11-12 setting `cycles.default_rollover_action` | accept | 4 | workspace + team |
| F12 | R-F12-1 `documents` trigger must not bump `updated_at`/`sync_id` for collab-only columns | accept | 13.1 | avoids sync storm per 200 ms batch |
| F12 | R-F12-2 `documents.edit_lock_holder`, `edit_lock_until`, `edit_lock_conn` | modify | 13.1, 17c | holder is a user reference (composite FK, reassign); paired-null check |
| F12 | R-F12-3 UNLOGGED `collab_tickets_used` | accept | 13.10 | single-use ticket replay protection |
| F12 | R-F12-4 UNLOGGED `collab_chunks` | modify | 13.11 | added `workspace_id`, `total`, composite FK so standard RLS applies |
| F12 | R-F12-5 `document_comments.anchor.ctx` | accept | 13.3 | additive key in anchor v1 |
| F12 | R-F12-6 `doc_rooms.last_seq_seen` and partial index | accept | 13.8 | idle sweeper efficiency |
| F12 | R-F12-7 `docs.collab.*`, `docs.versions.auto_interval_min`, `docs.export.include_comments` settings | accept | 4 | registered into 03 |
| F12 | R-F12-13, R-F12-14, R-F12-15, R-F12-19 (lock columns, `doc_edit_requests`, `doc_drafts` with size and compression columns, `doc_draft_deltas`, `edit_lock_last_beat_at`, sweeper index) and the `docs.lock.*`, `docs.poll.interval_s` settings with S2b ranges | accept | 13.1, 13.12-13.14, 19 step 21 | spike S2b (Nov 19): **request note from the F12 owner, applied directly here**; lock stays on `documents` columns (no lock table) |
| F12 | R-F12-12 `documents.is_folder` | accept | 13.1 | tree folders |
| F13 | R-1 `kb_article_versions.source_version_id`, `review_hash`, `reviewed_human` | accept | 14.6 | stale translation and machine-translation gate |
| F13 | R-2 `kb_categories.path`, `depth` | accept | 14.3 | public URLs without recursive queries |
| F13 | R-3 table `kb_slug_redirects` + view `kb_public_redirects` | accept | 14.12, 14.1 | SEO 301s |
| F13 | R-4 UNLOGGED `kb_event_buffer` | accept | 14.13, 14.11 | batched stats on Lambda; drain every 60 s (was 30 s) |
| F13 | R-5 `kb_sites` domain verification and renderer state columns | modify | 14.2 | `domain_status` kept consistent with the existing `domain_verified_at` by a check |
| F13 | R-6 `auth.resolve_kb_site` returns `branding jsonb` | accept | 14.1, 17 (01 row) | public theme |
| F13 | R-7 public function signatures (`kb_public_record_event(events jsonb)` batch, `kb_public_redirect`) | accept | 14.1 | one round trip per beacon batch |
| F13 | R-8 settings `kb.require_review`, `kb.insert_excerpt_max_blocks`, `kb.deflection_enabled`, `kb.search_log_enabled` | accept | 4 | registered into 03 |
| F13 | R-9 partial index review-due scan and trigram on `lower(title)` | accept | 14.5 | workspace-wide scan, short queries |
| F13 | R-10 widen scheduler partial index predicate | accept | 14.5 | published article can have a scheduled newer draft |
| F14 | saved views `entity_type='customer'` with keys `customers.all`, `customers.mine`, `customers.at_risk` | accept | 9.1 `system_key` | workspace scope; no schema change |
| F15 | feed contract for `sla_stats_daily` (`stop_reason`, indexes Q-F15-4) | accept | 12.5 (no change) | 04 reads the fields it already lists; extra columns are ignored |
| F21 | `export_jobs.source_view_id` references `saved_views` | accept | 3, 9.1 (no change) | `unique(workspace_id,id)` exists |
| F23 | R-F23-1 table `bi_credentials` | accept | 11.8 | DDL reference stays F23 8.8; user refs in 17c |
| F23 | R-F23-2 `dashboard_schedules.lang`, `consecutive_failures`, `last_status` | accept | 11.4 | auto-disable after 3 failures |
| F23 | R-F23-3 `dashboard_schedule_runs.scheduled_for`, `bytes`, `widgets_total`, `hidden_state` | accept | 11.4 | run history; idempotency by `jobs.idempotency_key` |
| F23 | R-F23-4 index `dashboard_role_templates (workspace_id, dashboard_id)` | accept | 11.7 | cascade on delete |
| F23 | R-F23-6 settings `dashboards.min_refresh_s`, `dashboards.link_min_refresh_s`, `reports.*`, `bi.*` | accept | 4 | registered into 03 |
| F23 | R-F23-10 retention key `planning.bi_credentials` | accept | 17b, 11.8 | revoked rows 180 d |
| F24 | `kb.CreateTranslationDraft` service for machine-translated drafts | accept | 14.5, 14.6 (no schema change) | uses `is_machine_translated_draft`, `source_article_id`, `machine_translated`; emits `kb_article.translation_linked` |

Migration impact: step 21 of section 19 carries the additive tables and columns (expand only, no backfill; tables are new or empty at launch).

## 18. DECISIONS-NEEDED

Defaults are already applied in the schema above. Numbers are not renumbered; new entries start at D-plan-8.
| ID | Question | Options | Recommended default | Impact if wrong |
|---|---|---|---|---|
| D-plan-1 | Which runtime merges Yjs updates for compaction, ProseMirror JSON derivation and text extraction (Go has no mature Yjs port)? | (a) Node.js worker (Yjs + y-prosemirror) as separate Lambda/container `doc-compactor`, invoked via `jobs` (ADR-002 allows non-Go workers); (b) Rust `yrs` compiled to WASM in Go; (c) client uploads snapshots | (a) Node worker | (b) lower runtime footprint but higher build risk; (c) insecure. Wrong choice delays collab spike (Phase 0) and search freshness of docs |
| D-plan-2 | Where do collab connections and rooms live on AWS serverless? | (a) Postgres UNLOGGED `collab_connections` + `doc_rooms`; (b) DynamoDB (TTL, cheap at fan-out); (c) in-memory (container mode only) | (a) Postgres UNLOGGED (no extra service, rooms <= 25); switch to (b) behind the `Realtime`/`Collab` interface if connection churn > ~200 writes/s | Postgres write pressure from connect/disconnect/ping; fix = adapter swap, no schema change for documents |
| D-plan-3 | How do view subscriptions detect "new items start matching"? | (a) poll job per subscription with `seen` table; (b) evaluate the AST per issue event in memory; (c) materialise matches per view | (a) poll with `saved_view_subscription_seen`, fed by the catalogue consumer `view-matcher` | (a) adds lag up to 60 s and scans cost; (b) is faster but AST evaluation duplicated outside SQL (drift risk) |
| D-plan-4 | Rollup history retention and rebuild precision | (a) 800 days of daily rows, drop partitions after, stock for closed categories not carried after 90 days, rebuild by event replay; (b) forever with monthly roll-up of old days; (c) full snapshot of every issue every day | (a) | Long-range trend (>2 years) unavailable until a monthly compaction table is added; (c) is ~10 GB/yr at 1M issues |
| D-plan-5 | May documents be shared with customers? | (a) internal only in v1 (column `visibility` reserved, UI off); (b) per-document `customer_shared` visible to the document's customer org | (a) **confirmed by interview Nov 17 (P04.2): check constraint tightened to `internal`** | Customer-facing specs/runbooks must use KB; enabling (b) later needs only UI + predicate, no migration |
| D-plan-6 | KB audiences by customer tier and public domain ownership | (a) `kb_audience_scopes` with tier ids (composite FK to 05 `customer_tiers`, now confirmed to exist) and `kb_sites.custom_domain` independent of 03's custom domain; (b) reuse the workspace custom domain only | (a) | Two domains per workspace need two DNS verifications |
| D-plan-7 | DB isolation for token-link reads of issue data | (a) normal `draqen_app` role with synthetic guest principal and app-level predicates; (b) separate `draqen_share` role with RLS on `issues` limited to ids resolved from the link | **Resolved in 14.1: (a) plus 01's restrictive member-type RLS guards**, pre-tenant resolution through `auth.resolve_share` owned by `draqen_auth`, `include_internal` links dropped from v1, `public_snapshot` for the high-risk case | A bug in predicate compilation is now bounded by the restrictive guards (guest sees only `customer_shared` data); (b) would need per-view materialised id sets |
| D-plan-8 | Custom fields on projects | (a) reserve `projects.custom` (empty) and ask 03 for `custom_field_defs.entity_type`; (b) drop the column | (a) | RESOLVED: 03 accepted `custom_field_defs.entity_type`; F10 activates the column (values keyed by field id). Original risk: if 03 declined, drop the column and the `project` filter key in a contract migration |
| D-plan-9 | One `planning_events` table versus seven per-entity history tables as named in the catalogue stores | (a) one partitioned table with `entity_kind`; (b) separate tables | (a): one partition job, one retention key; catalogue store names are filters | Per-entity retention differences need row-level deletes instead of partition drops |
| D-plan-10 | SLA widget day boundary | (a) workspace timezone like every other rollup (SLA rollup is owned here, S1); (b) UTC day | (a) (resolved in 12.5) | A timezone change leaves old days as they were (same documented limitation as the other rollups) |
| D-plan-11 | `issue_events` lacks `team_id` for flow recompute | (a) 02 adds `team_id`; (b) join `issues` at recompute time | (a) (resolved: 02 3.24 has `team_id`, S15) | (b) attributes moved issues to their current team and is slower |
| D-plan-12 | SLA rollup attribution | (a) dimensions (team, priority, customer, assignee) read from `issues` at recompute time and frozen after two days; (b) snapshot the dimensions on each timer or event | (a) | Tickets moved or re-prioritised after day+2 stay attributed to the old values, and a late rebase counts a second start; (b) needs `issue_sla` or the events to carry customer and assignee |
| D-plan-13 | Stored progress counters on projects, milestones, cycles and versions with restricted issues | (a) counters include restricted issues, `restricted_count` column, exact visible counts computed live when `restricted_count > 0` (progress % of non-members stays the total's); (b) counters exclude restricted and a second `restricted_*` set is kept; (c) per-viewer live always | (a) | Progress bars of non-members include restricted work (acceptable for portfolio planning; the S1 doc says counts only); switch to (c) per workspace through a setting if auditors object |
| D-plan-14 | Hidden-safe dimension allowlist for `hidden_count` | (a) team, issue type, priority, status category, date; (b) also project and status; (c) none (global scalar only, ignoring filters) | (a): any other filter gives `unavailable` | Too strict hides the figure on filtered dashboards; too loose leaks, e.g. "restricted issues of project X" |
| D-plan-15 | Dynamic-subject levels (`MixedLevels`) in rollups | (a) live side query, ceiling 250k rows then `unavailable (cost)`; (b) treat as hidden for aggregates (undercount for reporters/assignees); (c) materialise per-user rollups | (a) | Slow dashboards for users in many dynamic levels; (b) is the fallback switch |

## 19. Migration plan (module-tagged folders, expand/contract, one logical change each)

1. `db/migrations/planning/001_extensions_and_helpers.sql`: `btree_gist`, `pg_trgm`, `set_updated_at()` (shared helper; 01 owns the canonical copy, this is `CREATE OR REPLACE`), creates roles `draqen_rollup` and `draqen_public` (NOLOGIN grant targets, no BYPASSRLS; neither exists in 01's or 06's role migrations) and their grants; `draqen_reporting` comes from 06's `0001` (S2).
2. `planning/010_projects.sql`: `projects`, `project_teams`, `project_members`, `project_labels`, `project_label_assignments`, `project_subscribers`, RLS, indexes.
3. `planning/011_project_children.sql`: `milestones`, `project_updates`, `project_dependencies` (+ acyclic trigger), `project_resources`, `project_templates`, `project_snapshots`; add deferred FK `projects.latest_update_id`.
3a. `planning/012_initiative_relations.sql` (Dec 2 2026, after `initiatives`, step of F10 U-F10-34): `initiative_relations`, the three indexes, `initiative_relations_guard` deferred constraint trigger, RLS; expand-only, no backfill (new table; at the time of writing no initiative data exists).
3b. `planning/013_initiative_projects.sql` (Dec 3 2026, owner-approved W1B7-Q1 and simplified by W1B7-O6; after 012; step of F10 U-F10-52). **A plain new-table migration**: create `initiative_projects`, its three indexes, `initiative_projects_guard` and the extension of `initiative_relations_guard` (constraint triggers), RLS. There is **no `projects.initiative_id` column in production at all**, so there is no backfill, no dual-write, no read-only phase, no equality job and no contract migration (owner-approved Dec 3 2026, W1B7-O6: no initiative data exists before the first release). `down` drops the table.
3c. `planning/014_initiative_parity.sql` (Dec 3 2026, step of F10 U-F10-58; the `initiatives` columns `status` (five values) and `priority` are created by U-F10-34 directly): create `initiative_label_assignments` (5.17, +1 table, proposal awaiting owner for the mechanism), its index and RLS; extend the check of `saved_views.entity_type` with `initiative` (9.1, expand only). After the first release: `planning/0NN_initiative_issue_labels.sql` (U-F10-81, batch 39, owner-adopted): create `initiative_issue_labels` (5.18, +1 table, 380) with its unique constraint, index, guard trigger and RLS. After the first release (U-F10-64): `initiatives.lead_team_id`, `initiatives.visibility` and their checks and index.
4. `planning/020_cycles.sql`: `cycles` (+ exclusion constraint), `cycle_snapshots`, `member_capacity`, `cycle_completions`, `cycle_completion_items`.
5. `planning/021_issue_planning_fks.sql` (expand; 02's `009_cross_domain_fks` adds the FKs `NOT VALID` then `VALIDATE`; this step only confirms the uniques exist).
6. `planning/030_versions_releases.sql`: `versions`, `issue_versions`, `releases`.
7. `planning/035_planning_events.sql`: `planning_events` (partitioned) + first 3 partitions.
8. `views/040_share_links.sql`: `share_links`; functions `auth.resolve_share`, `auth.touch_share` are created in 01's `auth` migration set (request 17), restrictive guards for guest reads.
9. `views/041_saved_views.sql`: `saved_views`, `saved_view_versions`, `saved_view_shares`, `saved_view_subscriptions`, `saved_view_subscription_seen`, `saved_view_pins`; system views seeded by blueprint code.
10. `views/042_favorites_recents.sql`: `favorites`, `recent_items`, `recent_searches`.
11. `dashboards/050_dashboards.sql`: `dashboards`, `dashboard_widgets` (+ trigger), `dashboard_shares`, `dashboard_schedules`, `dashboard_schedule_runs` (partitioned), `dashboard_role_templates`.
12. `analytics/060_rollups.sql`: `daily_issue_stats*` (partitioned), `daily_time_stats`, `sla_stats_daily` (partitioned; indexes of 12.5), `analytics_watermarks`, `analytics_cache` (UNLOGGED), `analytics_health` view, `reporting` schema views, REVOKE writes from `draqen_app`, GRANT to `draqen_rollup`.
13. `analytics/061_rollup_backfill.sql` (contract-safe): backfill job registration, no data migration inline.
13a. `analytics/064_security_level_dimension.sql` (S1, expand then contract): add `security_level_id uuid not null default NIL` to every rollup table of 12.1-12.6, `cycle_snapshots`, `project_snapshots` (new PK built concurrently on the partitions, old PK dropped in the contract step), create `daily_issue_level_counts`, add `restricted_count` to `projects`, `milestones`, `cycles`, `versions`, register job `analytics.rebuild` for a one-off full backfill; `reporting` view for the new table.
14. `docs/070_documents.sql`: `documents`, `document_versions`, `document_comments`, `document_templates`, `document_links`; add `cycles.review_document_id` FK (expand after both exist).
15. `docs/071_collab.sql`: `doc_updates` (partitioned), `doc_snapshots`, `doc_rooms`, `collab_connections` (UNLOGGED).
16. `kb/080_kb_core.sql`: `kb_sites`, `kb_translation_groups`, `kb_categories`, `kb_articles`, `kb_article_versions`, `kb_audience_scopes` (tier FK to 05 `customer_tiers` added once 05's migration 1 exists), FTS generated columns and indexes.
17. `kb/081_kb_public_path.sql`: views `kb_public_*`, `draqen_public` grants, `kb_public_search` and wrappers, `public_read` policies (the `auth.resolve_kb_site` function ships with 01's auth set).
18. `kb/082_kb_feedback_stats.sql`: `kb_feedback`, `kb_search_log` (partitioned), `kb_deflections`, `kb_article_stats_daily`, `kb_daily_stats`.
19. `planning/090_claim_functions.sql`: `planning.claim_due_schedules`, `planning.claim_due_view_subscriptions`, `planning.claim_idle_rooms`, `planning.claim_due_kb_publications` (grants to `draqen_system`).
20. `planning/095_seed_builtin.sql`: builtin dashboards, role templates, document templates (idempotent, run by blueprint apply, not by migration, for tenant rows; instance-level defaults only).
21. F-doc additions (all expand-only, named after the step they extend):
    - `views/041a_view_matcher_columns.sql` (F07): F07 Q1-Q3 columns and the `notified_at` index; `views/041b_saved_view_user_state.sql`: `saved_view_user_state` (F08).
    - `planning/011a_f10_f11_columns.sql`: `projects` index and GIN, `project_updates` index, `project_snapshots.canceled_count`, `restricted_count` on `milestones`, `cycles`, `versions` (if not already created by 13a), `cycles.completion_undone_at`, `releases.publish_seq`, cycles index.
    - `dashboards/050a_bi_and_schedule_columns.sql` (F23): `bi_credentials`, schedule and run columns, template index (F23; matches F23 `planning/096`, `098`).
    - `docs/073_f12_lock_mode.sql` (F12 U31) and `docs/074_f12_draft_deltas.sql` (F12 U40; S2b): `documents` lock/mode columns and the sweeper index, `doc_edit_requests`, `doc_drafts` (with `encoding`, `content_z`, `content_hash`, `content_bytes`, `compressed_bytes`, `seq`), `doc_draft_deltas`, the trigger `WHEN` clause extension, settings seeds; expand-only.
    - `docs/072_f12_requests.sql` (F12): `documents` columns and trigger `WHEN`, `collab_tickets_used`, `collab_chunks`, `doc_rooms` column and index, `anchor.ctx` is JSON only.
    - `kb/082_kb_f13_additions.sql`, `083_kb_event_buffer.sql`, `085_kb_slug_redirects.sql` (F13): F13 R-1..R-5, R-9, R-10; `084_kb_public_functions.sql` for R-7.

## Owner-answer patches (Nov 17)
Source: `features/DECISIONS-ANSWERED.md` batches 6, 7, 8. No schema change in this file.
- **D-F23-9 time logged visibility.** Rollups over `worklogs` (`time` widget type, `*_stats_daily` time sums, assignee/person dimension) are visible per person to **any member holding analytics access for the team** (`dashboard.read` plus team visibility, existing atoms), not only to the logger. No extra atom. The `time` widget's `group_by=user` is allowed for those viewers; customer-facing and share-link snapshots still strip person dimensions. Rollup tables are unchanged (the user dimension already exists).
- **D-F25-9 / D-F03-5.** `issue_status_daily`-type counters that feed `issues.max` are not used for the quota (06 `issues_active` gauge counts archived issues). No Free-only dashboard, view or document caps exist in 04.
- **D-F24-5.** KB article translation (`translation.completed` with `target_type=kb_article`) is unaffected by the per-customer or per-security-level flags (articles are not tied to customers); the workspace switch applies.
- Registry contributions: none new. User reference columns: none new. Retention keys unchanged.

## DB fix pass (Nov 20)

Generated from the findings of `db/EXTRACT-REPORT.md` and verified in `db/DATA-MODEL-FIX-LIST.md`. Everything below is additive and uses the existing table and column names; the statements are one per line so `db/extract.py` merges them into the tables above (they appear in `schema.json` and the explorer). Nothing here changes an event name, a permission atom or a column meaning.

Summary for this file: 5 unique constraints, 23 foreign keys (composite tenant FKs unless noted), 46 FK-support indexes, 0 `created_at`/`updated_at` columns, 152 reference decisions.

### What else changed in this file

- **Prose-only definitions converted to `Columns` tables** (64): `analytics_cache`, `analytics_watermarks`, `bi_credentials`, `collab_chunks`, `collab_connections`, `collab_tickets_used`, `cycle_completion_items`, `cycle_completions`, `cycle_snapshots`, `daily_issue_level_counts`, `daily_issue_stats_by_customer`, `daily_issue_stats_by_label`, `daily_issue_stats_team`, `daily_time_stats`, `dashboard_role_templates`, `dashboard_schedule_runs`, `dashboard_schedules`, `dashboard_shares`, `dashboard_widgets`, `doc_draft_deltas`, `doc_drafts`, `doc_edit_requests`, `doc_rooms`, `doc_snapshots`, `document_comments`, `document_links`, `document_templates`, `document_versions`, `favorites`, `issue_versions`, `kb_article_stats_daily`, `kb_article_versions`, `kb_audience_scopes`, `kb_categories`, `kb_daily_stats`, `kb_deflections`, `kb_event_buffer`, `kb_feedback`, `kb_search_log`, `kb_sites`, `kb_slug_redirects`, `kb_translation_groups`, `member_capacity`, `milestones`, `project_dependencies`, `project_label_assignments`, `project_labels`, `project_members`, `project_resources`, `project_snapshots`, `project_subscribers`, `project_teams`, `project_templates`, `project_updates`, `recent_items`, `recent_searches`, `releases`, `saved_view_pins`, `saved_view_shares`, `saved_view_subscription_seen`, `saved_view_subscriptions`, `saved_view_user_state`, `saved_view_versions`, `versions`. Each got a `**Columns of ...**` block next to its prose with name, type, null, default and notes, plus PK / unique / FK / check / index lines. Types, nullability or defaults the prose did not state use the convention default and are marked `(assumed)` in the notes; no semantics were added.
- `document_links`: the prose PK `(document_id, target_type, target_id, link_kind)` is impossible (`target_id` is NULL for `url` links); a surrogate `id` is the PK and the natural keys are two partial unique indexes.
- `recent_searches`, `doc_edit_requests`, `kb_article_versions`, `kb_feedback`, `kb_deflections` had no PK; a surrogate `id uuid` was added (marked `(assumed)`), see D-DB-6.
- Rollup tables (`daily_issue_stats_team`, `..._by_label`, `..._by_customer`, `daily_time_stats`, `daily_issue_level_counts`, `kb_*_stats_daily`, `analytics_*`) declare their composite dimension PK, include `workspace_id` as a column and carry no FKs by design.
- Composite-FK convention reminder (00-conventions section 2): every `x_id` pointing at a tenant table is `FOREIGN KEY (workspace_id, x_id) REFERENCES x (workspace_id, id)`; user references in tenant tables point at `workspace_members(workspace_id, user_id)` in 04 and at `users(id)` elsewhere (decision D-DB-1 in `db/DATA-MODEL-FIX-LIST.md`).

### DDL additions (this file's tables)

*The generated statements live in `docs/db/ddl/04-planning-views-content.sql` (one per line; `db/extract.py` reads them and `db/ddl-check/check.py` applies them to an empty PostgreSQL 16).*

ON DELETE actions: promoted FKs keep the action stated in the owning table text (default `NO ACTION`); user references never need one (users are not deleted). `DEFERRABLE INITIALLY DEFERRED` is used where two tables point at each other.

### Reference decisions (polymorphic, inferred, intentionally unconstrained)

| Table | Column(s) | Kind | Decision | Reason |
|---|---|---|---|---|
| analytics_cache | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| analytics_cache | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| analytics_watermarks | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| analytics_watermarks | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| bi_credentials | retention | retention | default | no retention of its own: rows live and die with the parent row (workspace_members); removed by cascade or by the parent purge job |
| collab_chunks | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| collab_chunks | retention | retention | default | no retention of its own: rows live and die with the parent row (documents, workspace_members); removed by cascade or by the parent purge job |
| collab_connections | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| collab_connections | retention | retention | default | no retention of its own: rows live and die with the parent row (documents, workspace_members); removed by cascade or by the parent purge job |
| cycle_completion_items | retention | retention | default | no retention of its own: rows live and die with the parent row (cycle_completions, cycles, issues); removed by cascade or by the parent purge job |
| cycle_completions | retention | retention | default | no retention of its own: rows live and die with the parent row (cycles, workspace_members); removed by cascade or by the parent purge job |
| cycle_snapshots | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| cycles | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| cycles | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| cycles | review_document_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| cycles | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| daily_issue_level_counts | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_issue_level_counts | issue_type_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_level_counts | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_level_counts | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_issue_stats | issue_type_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats | project_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| daily_issue_stats | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats | status_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_by_customer | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_issue_stats_by_customer | customer_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_by_customer | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| daily_issue_stats_by_customer | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_by_customer | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_by_label | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_issue_stats_by_label | label_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_by_label | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| daily_issue_stats_by_label | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_by_label | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_team | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_issue_stats_team | issue_type_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_team | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| daily_issue_stats_team | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_issue_stats_team | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_time_stats | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| daily_time_stats | customer_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_time_stats | issue_type_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_time_stats | project_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_time_stats | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| daily_time_stats | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_time_stats | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| daily_time_stats | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| dashboard_role_templates | retention | retention | default | no retention of its own: rows live and die with the parent row (dashboards, roles); removed by cascade or by the parent purge job |
| dashboard_schedules | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| dashboard_schedules | retention | retention | default | no retention of its own: rows live and die with the parent row (dashboards, workspace_members); removed by cascade or by the parent purge job |
| dashboard_shares | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| dashboard_shares | retention | retention | default | no retention of its own: rows live and die with the parent row (dashboards); removed by cascade or by the parent purge job |
| dashboard_shares | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| dashboard_widgets | retention | retention | default | no retention of its own: rows live and die with the parent row (dashboards); removed by cascade or by the parent purge job |
| dashboards | cloned_from_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| dashboards | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| dashboards | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| doc_drafts | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| doc_drafts | retention | retention | default | no retention of its own: rows live and die with the parent row (documents, workspace_members); removed by cascade or by the parent purge job |
| doc_rooms | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| doc_rooms | retention | retention | default | no retention of its own: rows live and die with the parent row (documents); removed by cascade or by the parent purge job |
| doc_snapshots | created_by_id | naming | keep | renamed from `created_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| doc_snapshots | retention | retention | default | no retention of its own: rows live and die with the parent row (documents); removed by cascade or by the parent purge job |
| doc_updates | document_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| doc_updates | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| document_comments | author_id | naming | keep | domain role on content-bearing rows (attribution shown in the UI/API as `author`), not a record actor; documented exception in ACTOR-COLUMN-RENAME.md (D-DB-3 b) |
| document_comments | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| document_comments | retention | retention | default | no retention of its own: rows live and die with the parent row (documents, workspace_members); removed by cascade or by the parent purge job |
| document_links | retention | retention | default | no retention of its own: rows live and die with the parent row (documents); removed by cascade or by the parent purge job |
| document_links | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| document_templates | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| document_templates | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| documents | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| documents | customer_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| documents | cycle_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| documents | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| documents | last_edited_by_id | naming | keep | renamed from `last_edited_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| documents | parent_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| documents | project_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| documents | team_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| favorites | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| issue_versions | added_by_id | naming | keep | renamed from `added_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| issue_versions | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| kb_article_stats_daily | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| kb_article_stats_daily | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| kb_article_versions | author_id | naming | keep | domain role on content-bearing rows (attribution shown in the UI/API as `author`), not a record actor; documented exception in ACTOR-COLUMN-RENAME.md (D-DB-3 b) |
| kb_articles | category_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| kb_articles | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| kb_articles | draft_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| kb_articles | published_version_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| kb_articles | translation_group_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| kb_audience_scopes | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| kb_audience_scopes | scope_type, scope_id | polymorphic | unconstrained | polymorphic scope (workspace/team/project/role/...): validated by service or trigger against the scope table; one column cannot reference several tables |
| kb_audience_scopes | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| kb_categories | retention | retention | default | no retention of its own: rows live and die with the parent row (kb_translation_groups); removed by cascade or by the parent purge job |
| kb_daily_stats | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| kb_deflections | retention | retention | default | no retention of its own: rows live and die with the parent row (issues, kb_articles, workspace_members); removed by cascade or by the parent purge job |
| kb_event_buffer | retention | retention | default | rollup rows are kept for the life of the workspace (small, rebuildable from the source tables); an age limit is an open owner decision (D-DB-5) |
| kb_search_log | user_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| kb_sites | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| kb_slug_redirects | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| kb_translation_groups | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| milestones | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| milestones | retention | retention | default | no retention of its own: rows live and die with the parent row (projects); removed by cascade or by the parent purge job |
| planning_events | actor_type, actor_id | polymorphic | unconstrained | append-only log (partitioned or purged on its own schedule); the referenced row may be deleted before the log row; integrity by writer |
| project_dependencies | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| project_dependencies | retention | retention | default | no retention of its own: rows live and die with the parent row (projects); removed by cascade or by the parent purge job |
| project_label_assignments | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| project_label_assignments | retention | retention | default | no retention of its own: rows live and die with the parent row (project_labels, projects); removed by cascade or by the parent purge job |
| project_labels | retention | retention | default | kept for the life of the workspace (configuration or master data); removed by the workspace purge job (workspaces: 30 days after deletion request) |
| project_members | added_by_id | naming | keep | renamed from `added_by` (D-DB-3 b, Nov 20 batch 14); one scheme, see ACTOR-COLUMN-RENAME.md |
| project_members | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| project_members | retention | retention | default | no retention of its own: rows live and die with the parent row (projects, workspace_members); removed by cascade or by the parent purge job |
| project_resources | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| project_resources | retention | retention | default | no retention of its own: rows live and die with the parent row (files, projects); removed by cascade or by the parent purge job |
| project_snapshots | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| project_subscribers | retention | retention | default | no retention of its own: rows live and die with the parent row (projects, workspace_members); removed by cascade or by the parent purge job |
| project_teams | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| project_templates | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| project_templates | retention | retention | default | no retention of its own: rows live and die with the parent row (teams); removed by cascade or by the parent purge job |
| project_updates | author_id | naming | keep | domain role on content-bearing rows (attribution shown in the UI/API as `author`), not a record actor; documented exception in ACTOR-COLUMN-RENAME.md (D-DB-3 b) |
| project_updates | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| projects | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| projects | import_job_id | inferred | fk | verified relationship; promoted to composite tenant FK |
| projects | latest_update_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| projects | lead_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| projects | template_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| recent_items | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| recent_items | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| releases | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| releases | retention | retention | default | no retention of its own: rows live and die with the parent row (versions, workspace_members); removed by cascade or by the parent purge job |
| saved_view_pins | retention | retention | default | no retention of its own: rows live and die with the parent row (saved_views, teams, workspace_members); removed by cascade or by the parent purge job |
| saved_view_shares | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| saved_view_shares | retention | retention | default | no retention of its own: rows live and die with the parent row (saved_views); removed by cascade or by the parent purge job |
| saved_view_shares | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| saved_view_subscription_seen | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| saved_view_subscriptions | retention | retention | default | no retention of its own: rows live and die with the parent row (saved_views, workspace_members); removed by cascade or by the parent purge job |
| saved_views | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| saved_views | team_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| share_links | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| share_links | restrict_customer_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| share_links | snapshot_file_id | plain-fk | fk | plain FK upgraded to composite tenant FK (00-conventions section 2) |
| share_links | target_type, target_id | polymorphic | unconstrained | polymorphic target (`target_type` selects the table): validated by service/trigger on write, cleaned by the `<entity>.deleted` consumer, dangling rows skipped on read |
| sla_stats_daily | created_at | unconstrained | unconstrained | standard `created_at` intentionally absent: rollup, cache, counter, derived or pure join row whose own timestamp column carries the meaning |
| sla_stats_daily | customer_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| sla_stats_daily | security_level_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| sla_stats_daily | team_id | inferred | unconstrained | rollup / append-only / cache table: dimension and actor ids must survive deletion of the row they point at; written only by the owning job |
| versions | created_by_type, created_by_id | polymorphic | unconstrained | actor polymorphism (`user`, `api_key`, `app`, `rule`, `integration`, `system`, ...): one column cannot reference several tables; actor display resolved by the service |
| versions | retention | retention | default | no retention of its own: rows live and die with the parent row (import_jobs, projects, teams); removed by cascade or by the parent purge job |

