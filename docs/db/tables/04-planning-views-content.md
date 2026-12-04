# Planning, views, content: table reference (84 tables)

Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.

## Contents

[`projects`](#projects), [`project_teams`](#project_teams), [`project_members`](#project_members), [`project_labels`](#project_labels), [`project_label_assignments`](#project_label_assignments), [`project_updates`](#project_updates), [`project_dependencies`](#project_dependencies), [`project_resources`](#project_resources), [`project_templates`](#project_templates), [`project_subscribers`](#project_subscribers), [`project_snapshots`](#project_snapshots), [`milestones`](#milestones), [`project_statuses`](#project_statuses), [`initiatives`](#initiatives), [`initiative_updates`](#initiative_updates), [`initiative_relations`](#initiative_relations), [`initiative_projects`](#initiative_projects), [`initiative_label_assignments`](#initiative_label_assignments), [`initiative_issue_labels`](#initiative_issue_labels), [`cycles`](#cycles), [`cycle_snapshots`](#cycle_snapshots), [`member_capacity`](#member_capacity), [`cycle_completions`](#cycle_completions), [`cycle_completion_items`](#cycle_completion_items), [`versions`](#versions), [`issue_versions`](#issue_versions), [`releases`](#releases), [`release_pipelines`](#release_pipelines), [`share_links`](#share_links), [`saved_views`](#saved_views), [`saved_view_versions`](#saved_view_versions), [`saved_view_shares`](#saved_view_shares), [`saved_view_subscriptions`](#saved_view_subscriptions), [`saved_view_subscription_seen`](#saved_view_subscription_seen), [`saved_view_pins`](#saved_view_pins), [`saved_view_user_state`](#saved_view_user_state), [`favorites`](#favorites), [`favorite_folders`](#favorite_folders), [`recent_items`](#recent_items), [`recent_searches`](#recent_searches), [`dashboards`](#dashboards), [`dashboard_widgets`](#dashboard_widgets), [`dashboard_shares`](#dashboard_shares), [`dashboard_schedules`](#dashboard_schedules), [`dashboard_schedule_runs`](#dashboard_schedule_runs), [`dashboard_role_templates`](#dashboard_role_templates), [`bi_credentials`](#bi_credentials), [`daily_issue_stats`](#daily_issue_stats), [`daily_issue_stats_team`](#daily_issue_stats_team), [`daily_issue_stats_by_label`](#daily_issue_stats_by_label), [`daily_issue_stats_by_customer`](#daily_issue_stats_by_customer), [`sla_stats_daily`](#sla_stats_daily), [`daily_time_stats`](#daily_time_stats), [`analytics_watermarks`](#analytics_watermarks), [`analytics_cache`](#analytics_cache), [`daily_issue_level_counts`](#daily_issue_level_counts), [`documents`](#documents), [`document_versions`](#document_versions), [`document_comments`](#document_comments), [`document_templates`](#document_templates), [`document_links`](#document_links), [`doc_updates`](#doc_updates), [`doc_snapshots`](#doc_snapshots), [`doc_rooms`](#doc_rooms), [`collab_connections`](#collab_connections), [`collab_tickets_used`](#collab_tickets_used), [`collab_chunks`](#collab_chunks), [`doc_edit_requests`](#doc_edit_requests), [`doc_drafts`](#doc_drafts), [`doc_draft_deltas`](#doc_draft_deltas), [`kb_sites`](#kb_sites), [`kb_categories`](#kb_categories), [`kb_translation_groups`](#kb_translation_groups), [`kb_articles`](#kb_articles), [`kb_article_versions`](#kb_article_versions), [`kb_audience_scopes`](#kb_audience_scopes), [`kb_feedback`](#kb_feedback), [`kb_search_log`](#kb_search_log), [`kb_deflections`](#kb_deflections), [`kb_article_stats_daily`](#kb_article_stats_daily), [`kb_daily_stats`](#kb_daily_stats), [`kb_slug_redirects`](#kb_slug_redirects), [`kb_event_buffer`](#kb_event_buffer), [`planning_events`](#planning_events)

### `projects`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#51-projects) (line 125, section 5.1)

**Purpose.** a project (cross-team deliverable) with status, health, dates, lead.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  | 1-200 chars |
| `slug` | text | no |  |  | URL `/projects/:slug`; lowercase `[a-z0-9-]`, 3-80; unique per workspace |
| `summary` | text | yes |  |  | &lt;= 255 chars, list subtitle |
| `description_json` | jsonb | yes |  |  | ADR-007 `{schema:1, doc:{...}}` |
| `description_text` | text | yes |  |  | derived by server in same tx |
| `status_id` | uuid | no |  | FK -&gt; `project_statuses`.id | FK `project_statuses` (5.12): the workspace-level custom status chosen for the project (batch 27: replaces the fixed six-value `status`). Default = the status flagged `is_default` |
| `status_category` | text | no |  |  | check in (`backlog`,`planned`,`started`,`completed`,`canceled`); denormalised from `project_statuses.category` by the status change path (service, same tx); this column is what filters, counters, roa… |
| `converted_from_issue_id` | uuid | yes |  | FK -&gt; `issues`.id | batch 33 proposal (F10-U45, after the first release): the issue this project was converted from (`Convert to &gt; Project`); composite FK -&gt; `issues(workspace_id,id)` ON DELETE SET NULL; the issue stays… |
| `health` | text | yes |  |  | check in (`on_track`,`at_risk`,`off_track`); null = no update yet |
| `health_source` | text | no |  |  | check in (`manual`,`auto_suggested`); auto only fills when `projects.auto_health_suggest` and no manual update in 14 d |
| `priority` | smallint | no |  |  | check 0..4 (0 none, 1 urgent ... 4 low) |
| `priority_sort` | smallint | ? |  |  | None sorts last (matches issue list) |
| `lead_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | FK users (`workspace_members`) |
| `start_date` | date | yes |  |  | check `target_date &gt;= start_date` when both set |
| `target_date` | date | yes |  |  | check `target_date &gt;= start_date` when both set |
| `started_at` | timestamptz | yes |  |  | set by status change |
| `completed_at` | timestamptz | yes |  |  | set by status change |
| `canceled_at` | timestamptz | yes |  |  | set by status change |
| `icon` | text | yes |  |  |  |
| `color` | text | yes |  |  |  |
| `sort_key` | text | no |  |  | manual order in lists/sidebar |
| `template_id` | uuid | yes |  | FK -&gt; `project_templates`.id | FK project_templates (informational) |
| `visibility` | text | no |  |  | check in (`internal`,`customer_visible`); only `customer_visible` projects can appear on customer-restricted roadmap shares / customer shell |
| `custom` | jsonb | no |  |  | ACTIVE (D-plan-8, accepted by 03: `custom_field_defs.entity_type in ('issue','project')`): custom field values for entity "project", **keyed by `custom_field_defs.id`** (same rule and value shapes as… |
| `progress_basis` | text | yes |  |  | null = inherit setting; check in (`issue_count`,`estimate`) |
| `scope_count` | int | no |  |  | counters (issues in project, excluding canceled from scope per `scope_count` definition = total non-canceled) |
| `started_count` | int | no |  |  | counters (issues in project, excluding canceled from scope per `scope_count` definition = total non-canceled) |
| `completed_count` | int | no |  |  | counters (issues in project, excluding canceled from scope per `scope_count` definition = total non-canceled) |
| `canceled_count` | int | no |  |  | counters (issues in project, excluding canceled from scope per `scope_count` definition = total non-canceled) |
| `scope_estimate` | numeric(12,2) | no |  |  |  |
| `completed_estimate` | numeric(12,2) | no |  |  |  |
| `progress_pct` | numeric(5,2) | no |  |  | check 0..100; derived from counters + basis |
| `progress_updated_at` | timestamptz | yes |  |  | last consumer/reconcile write |
| `restricted_count` | int | no |  |  | issues in scope that carry a security level (consumer-maintained, 12.10, D-plan-13; F10 R-F10-1) |
| `latest_update_id` | uuid | yes |  | FK -&gt; `project_updates`.id | FK project_updates (denorm for list rows) |
| `latest_update_at` | timestamptz | yes |  |  |  |
| `search` | tsvector | ? |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |
| `origin` | text | no | 'native' |  | macro [origin] |
| `origin_source` | text | yes |  |  | macro [origin] |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | macro [origin] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, lower(slug))
- **Unique** (workspace_id, lower(name))
- **tenant composite FK**: (workspace_id, converted_from_issue_id) -> `issues`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, latest_update_id) -> `project_updates`(workspace_id, id)
- **tenant composite FK**: (workspace_id, lead_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, template_id) -> `project_templates`(workspace_id, id)
- **tenant composite FK**: (workspace_id, status_id) -> `project_statuses`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sort_key, id | archived_at is null and deleted_at is null |  | projects list default order and sidebar |
|  | workspace_id, status_category, status_id, sort_key, id | archived_at is null and deleted_at is null |  | group by status or category (list grouping) |
|  | workspace_id, lead_id, status_category, id | archived_at is null and deleted_at is null |  | group/filter by lead; "my projects" |
|  | workspace_id, health, id | archived_at is null and deleted_at is null |  | group by health |
|  | workspace_id, priority_sort, sort_key, id | archived_at is null and deleted_at is null |  | group/sort by priority |
|  | workspace_id, target_date nulls last, id | archived_at is null and deleted_at is null |  | sort by target date, roadmap range query with `start_date` |
|  | workspace_id, start_date, target_date | archived_at is null and deleted_at is null |  | roadmap window overlap |
|  | workspace_id, visibility, start_date, target_date | archived_at is null and deleted_at is null and visibility = 'customer_visible' |  | guest/customer roadmap range query (F10 R-F10-2) |
|  | workspace_id, converted_from_issue_id | converted_from_issue_id is not null |  | back link from a converted issue to its project (batch 33) |
| ix_projects_import_job_id | workspace_id, import_job_id | import_job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_jobs) |
| ix_projects_latest_update_id | workspace_id, latest_update_id | latest_update_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (project_updates) |
| ix_projects_template_id | workspace_id, template_id | template_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (project_templates) |
| ix_projects_status_id | workspace_id, status_id |  |  | FK support: parent delete check and the children list of the parent (project_statuses) |

- RLS: **tenant-custom** - RLS: standard
- Retention: soft delete -&gt; purge 30 d; archived kept
- soft delete -&gt; purge 30 d; archived kept
- Events: `project.created`, `project.updated`, `project.status_changed`, `project.health_changed`, `project.lead_changed`, `project.dates_changed`, `project.archived`, `project.unarchived`, `project.deleted`, `project.restored`, `project.progress_recomputed`
- Permission atoms: `project.read`, `project.create`, `project.edit`, `project.archive`, `project.delete`
- JSONB columns: `description_json`, `custom`
- Referenced by (18): `customer_projects`, `documents`, `git_pull_requests`, `initiative_projects`, `issues`, `milestones`, `project_dependencies`, `project_label_assignments`, `project_members`, `project_resources`, `project_role_defaults`, `project_snapshots`, `project_subscribers`, `project_teams`, `project_updates`, `release_pipelines`, `security_default_rules`, `versions`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_teams`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#52-project_teams) (line 190, section 5.2)

**Purpose.** projects can span teams.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `project_id` | uuid | no |  | PK, FK -&gt; `projects`.id, UK | PK (part 1) |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | PK (part 2) |
| `is_primary` | boolean | no | false |  |  |
| `added_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `project_id`, `team_id`
- **Unique** (project_id) WHERE is_primary
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | project_id | is_primary |  | (one primary). Indexes |
|  | workspace_id, team_id, project_id |  |  | team page Projects tab |

- RLS: **tenant** - RLS standard
- Retention: with project.
- Events: `project.updated`
- Permission atoms: `project.edit`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_members`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#53-project_members) (line 214, section 5.3)

**Purpose.** participants for notifications and the Members list.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `project_id` | uuid | no |  | PK, FK -&gt; `projects`.id | PK (part 1) |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | PK (part 2) |
| `added_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `added_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `project_id`, `user_id`
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, added_by_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, project_id |  |  | "projects I am in", group by member |

- RLS: **tenant**
- Events: `project.member_added`, `project.member_removed`
- Permission atoms: `project.member.manage`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_labels`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#54-project_labels-and-project_label_assignments) (line 241, section 5.4)

**Purpose.** **Columns of `project_labels`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `name` | text | no |  |  |  |
| `color` | text | no | '#888888' |  |  |
| `applies_to` | text[] | no | '{project}' |  | check, subset of `project`, `initiative`, at least one; existing rows are backfilled to `{project}` (W1B7-P9) |
| `description` | text | yes |  |  |  |
| `sort_key` | text | no |  |  | collate "C" |
| `archived_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, lower(name)) WHERE archived_at is null
- **Unique** (workspace_id, id)
- **CHECK** `'applies_to &lt;@ array['project','initiative']::text[] and cardinality(applies_to) &gt;= 1'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sort_key |  |  |  |

- RLS: **tenant**
- Referenced by (3): `initiative_label_assignments`, `project_label_assignments`, `projects`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_label_assignments`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#54-project_labels-and-project_label_assignments) (line 242, section 5.4)

**Purpose.** **Columns of `project_label_assignments`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `project_id` | uuid | no |  | PK, FK -&gt; `projects`.id | PK (part 1) |
| `label_id` | uuid | no |  | PK, FK -&gt; `project_labels`.id | PK (part 2) |
| `added_at` | timestamptz | no | now() |  | (default assumed) |

- **PK** (documented): `project_id`, `label_id`
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, label_id) -> `project_labels`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, label_id, project_id |  |  | filter `labels` in project list/roadmap |

- RLS: **tenant** - RLS standard
- Events: `project_label.created`, `project_label.updated`, `project_label.deleted`, `project.updated`
- Permission atoms: `project.label.manage`, `project.edit`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_updates`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#55-project_updates) (line 288, section 5.5)

**Purpose.** status posts.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `project_id` | uuid | no |  | FK -&gt; `projects`.id | (assumed: nullability) |
| `author_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id |  |
| `health` | text | no |  |  |  |
| `body_json` | jsonb | no |  |  |  |
| `body_text` | text | no |  |  |  |
| `scope_snapshot` | jsonb | no | '{}' |  |  |
| `is_system` | boolean | no | false |  |  |
| `edited_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `search` | tsvector | yes |  |  | generated (simple, body_text) (assumed: nullability) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, author_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)
- **CHECK** `'on_track','at_risk','off_track'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, project_id, created_at desc, id desc | deleted_at is null |  | Updates feed keyset |
|  | workspace_id, author_id, created_at desc |  |  | GIN search |
|  | workspace_id, project_id, is_system, created_at desc | deleted_at is null |  | reminder rule probe "last human update" (F10 R-F10-3). Trigger/service: after insert set `projects.health`, `… |

- RLS: **tenant** - RLS standard
- Retention: soft delete 30 d purge
- soft delete 30 d purge
- Events: `project_update.created`, `project_update.updated`, `project_update.deleted`
- Permission atoms: `project.update.post`, `project.update.manage`
- JSONB columns: `body_json`, `scope_snapshot`
- Referenced by (1): `projects`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_dependencies`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#56-project_dependencies) (line 329, section 5.6)

**Purpose.** blocker -&gt; blocked edges shown on roadmap.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `blocker_project_id` | uuid | no |  | FK -&gt; `projects`.id | (assumed: nullability) |
| `blocked_project_id` | uuid | no |  | FK -&gt; `projects`.id | (assumed: nullability) |
| `anchor_blocker` | text | no | 'end' |  |  |
| `anchor_blocked` | text | no | 'start' |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (blocker_project_id, blocked_project_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, blocker_project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, blocked_project_id) -> `projects`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, blocked_project_id |  |  |  |
|  | workspace_id, blocker_project_id |  |  | both directions for detail Dependencies tab and roadmap arrows. Date-conflict warning computed at read time (… |

- RLS: **tenant**
- Events: `project.dependency_added`, `project.dependency_removed`
- Permission atoms: `project.dependency.manage`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_resources`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#57-project_resources) (line 361, section 5.7)

**Purpose.** **Columns of `project_resources`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `kind` | text | no |  |  | check (kind in ('link','file')) |
| `title` | text | no |  |  |  |
| `url` | text | yes |  |  |  |
| `file_id` | uuid | yes |  | FK -&gt; `files`.id |  |
| `sort_key` | text | no |  |  | collate "C" |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |
| `project_id` | uuid | no |  | FK -&gt; `projects`.id | FK projects |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, file_id) -> `files`(workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)
- **CHECK** `kind in ('link','file')`
- **CHECK** `kind='link' and url is not null and file_id is null`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, project_id, sort_key, id |  |  | `file_id` FK `files` (02; purpose `project_resource`, R20). After the first release (REQUIRED parity under D-… |
| ix_project_resources_file_id | workspace_id, file_id | file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |

- RLS: **tenant**
- Events: `project.resource_added`, `project.resource_removed`
- Permission atoms: `project.resource.manage`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_templates`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#58-project_templates) (line 393, section 5.8)

**Purpose.** JSONB `definition` v1 (JSON Schema in `contract/schemas/project-template.v1.json`):

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id |  |
| `definition` | jsonb | no |  |  |  |
| `definition_schema_version` | smallint | no | 1 |  |  |
| `is_default` | boolean | no | false |  |  |
| `sort_key` | text | no |  |  | collate "C" |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, lower(name)) WHERE deleted_at is null
- **Unique** (workspace_id, coalesce(team_id, NIL)) WHERE is_default
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, sort_key |  |  |  |

- RLS: **tenant**
- Events: `project_template.created`, `project_template.updated`, `project_template.deleted`
- Permission atoms: `project.template.manage`
- JSONB columns: `definition`
- Referenced by (1): `projects`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_subscribers`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#59-project_subscribers) (line 440, section 5.9)

**Purpose.** **Columns of `project_subscribers`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `project_id` | uuid | no |  | PK, FK -&gt; `projects`.id | PK (part 1) |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | PK (part 2) |
| `source` | text | no | 'manual' |  | check (source in ('manual','member','lead','mention','auto')) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `project_id`, `user_id`
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **CHECK** `source in ('manual','member','lead','mention','auto')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id |  |  | Used for update notifications |

- RLS: **tenant**
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_snapshots`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#510-project_snapshots) (line 463, section 5.10)

**Purpose.** daily rows for burn-up (scope line + completed) and target-date marker.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `security_level_id` | uuid | no | '00000000-0000-0000-0000-000000000000' | PK | PK (part 3); NIL = unrestricted (S1) |
| `project_id` | uuid | no |  | PK, FK -&gt; `projects`.id | PK (part 1) |
| `snapshot_date` | date | no |  | PK | PK (part 2); workspace-timezone day |
| `scope_count` | int | no | 0 |  | (default assumed) |
| `started_count` | int | no | 0 |  | (default assumed) |
| `completed_count` | int | no | 0 |  | (default assumed) |
| `canceled_count` | int | no | 0 |  |  |
| `scope_estimate` | numeric(12,2) | no | 0 |  | (default assumed) |
| `completed_estimate` | numeric(12,2) | no | 0 |  | (default assumed) |
| `target_date` | date | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `project_id`, `snapshot_date`, `security_level_id`
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)

- RLS: **tenant**
- Retention: keep while project not archived + 2 years; no partitioning (&lt;= 365 rows per active project/yr)
- Events: `project.progress_recomputed`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `milestones`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#511-milestones) (line 491, section 5.11)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `project_id` | uuid | no |  | FK -&gt; `projects`.id | (assumed: nullability) |
| `name` | text | no |  |  |  |
| `description_text` | text | yes |  |  |  |
| `target_date` | date | yes |  |  |  |
| `sort_key` | text | no |  |  | collate "C" |
| `scope_count` | int | no | 0 |  |  |
| `completed_count` | int | no | 0 |  |  |
| `scope_estimate` | numeric(12,2) | no | 0 |  |  |
| `completed_estimate` | numeric(12,2) | no | 0 |  |  |
| `progress_pct` | numeric(5,2) | no | 0 |  |  |
| `restricted_count` | int | no | 0 |  |  |
| `completed_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, project_id, sort_key, id | deleted_at is null |  |  |
|  | workspace_id, target_date | deleted_at is null and completed_at is null |  | roadmap milestone markers and "due soon". `issues.milestone_id` FK to this table (owned by 02; composite FK |
|  | workspace_id, milestone_id |  |  | ); service ensures issue.project_id = milestone.project_id |

- RLS: **tenant**
- Events: `milestone.created`, `milestone.updated`, `milestone.deleted`, `milestone.reached`
- Permission atoms: `milestone.manage`
- Referenced by (1): `issues`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `project_statuses`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#512-project_statuses) (line 532, section 5.12)

**Purpose.** the workspace-level, admin-managed project statuses, grouped into five fixed categories; several statuses per category (batch 27; observed Linear model; owner decision Nov 24).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | UK | standard column (macro) |
| `name` | text | no |  |  | 1-60 chars; display name, editable (the terminology table renames nothing here) |
| `description` | text | yes |  |  | &lt;= 200 chars |
| `category` | text | no |  |  | check in (`backlog`,`planned`,`started`,`completed`,`canceled`); never changes after create (moving a status between categories is a delete plus replace) |
| `system_key` | text | yes |  |  | stable key of the seeded rows (`backlog`, `planned`, `in_progress`, `paused`, `completed`, `canceled`); used by blueprints, imports and rules; null for admin-created rows |
| `color` | text | no |  |  |  |
| `icon` | text | yes |  |  |  |
| `sort_key` | text | no |  |  | order inside the category |
| `is_default` | boolean | no |  |  | the status new projects start in; exactly one active row per workspace |
| `managed_by_source` | text | yes |  |  | non-null when an import or sync owns the row (shown "managed by &lt;source&gt;", not editable or deletable in the UI) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |
| `origin` | text | no | 'native' |  | macro [origin] |
| `origin_source` | text | yes |  |  | macro [origin] |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id? | macro [origin] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, lower(name)) WHERE archived_at is null and deleted_at is null
- **Unique** (workspace_id, system_key) WHERE system_key is not null and deleted_at is null
- **Unique** (workspace_id) WHERE is_default and archived_at is null and deleted_at is null
- **FK (inferred)**: (import_job_id) -> `import_jobs`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, category, sort_key, id | archived_at is null and deleted_at is null |  | admin list and pickers grouped by category |

- RLS: **tenant-custom** - RLS: standard
- Retention: soft delete purge 30 d
- soft delete purge 30 d
- Events: `project_status.created`, `project_status.updated`, `project_status.deleted`
- Permission atoms: `project.status.manage`, `project.read`
- Referenced by (1): `projects`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `initiatives`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#513-initiatives) (line 556, section 5.13)

**Purpose.** a workspace-level group of projects with an owner, target date, health and updates (batch 27; since Dec 2 2026 an initiative may have several parents and several children through `initiative_relations`, 5.15, owner-approved Dec 2 2026).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  | 1-200 chars |
| `slug` | text | no |  |  | URL `/initiatives/:slug`; lowercase `[a-z0-9-]`, 3-80; unique per workspace |
| `summary` | text | yes |  |  | &lt;= 255 chars |
| `description_json` | jsonb | yes |  |  | ADR-007 |
| `description_text` | text | yes |  |  | derived in the same tx |
| `status` | text | no |  |  | check in (`proposed`,`planned`,`active`,`completed`,`canceled`); single choice, fixed set (not customisable). **Owner-approved Dec 3 2026 (W1B7-O7 status in the first release, W1B7-P8 the names Propo… |
| `priority` | smallint | no |  |  | check 0..4 (0 none, 1 urgent, 2 high, 3 medium, 4 low; same scale as `projects.priority`); first release (owner-approved Dec 3 2026, W1B7-O7) |
| `priority_sort` | smallint | ? |  |  | None sorts last, same as projects |
| `health` | text | yes |  |  | check in (`on_track`,`at_risk`,`off_track`); set by the latest update; null = no update yet |
| `owner_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | FK users (`workspace_members`) |
| `start_date` | date | yes |  |  | check `target_date &gt;= start_date` when both set |
| `target_date` | date | yes |  |  | check `target_date &gt;= start_date` when both set |
| `started_at` | timestamptz | yes |  |  | set by status change |
| `completed_at` | timestamptz | yes |  |  | set by status change |
| `canceled_at` | timestamptz | yes |  |  | set by status change |
| `icon` | text | yes |  |  |  |
| `color` | text | yes |  |  |  |
| `sort_key` | text | no |  |  |  |
| `latest_update_id` | uuid | yes |  | FK -&gt; `initiative_updates`.id | FK initiative_updates (denorm for list rows) |
| `latest_update_at` | timestamptz | yes |  |  |  |
| `search` | tsvector | ? |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |
| `origin` | text | no | 'native' |  | macro [origin] |
| `origin_source` | text | yes |  |  | macro [origin] |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id? | macro [origin] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, lower(slug))
- **Unique** (workspace_id, lower(name)) WHERE deleted_at is null
- **tenant composite FK**: (workspace_id, owner_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, latest_update_id) -> `initiative_updates`(workspace_id, id)
- **FK (inferred)**: (import_job_id) -> `import_jobs`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sort_key, id | archived_at is null and deleted_at is null |  | list default order |
|  | workspace_id, status, sort_key, id | archived_at is null and deleted_at is null |  | group by status and the Active/Planned/All tabs |
|  | workspace_id, priority_sort, sort_key, id | archived_at is null and deleted_at is null |  | group and sort by priority |
|  | workspace_id, owner_id, status, id | archived_at is null and deleted_at is null |  | group/filter by owner |
|  | workspace_id, target_date nulls last, id | archived_at is null and deleted_at is null |  | sort and roadmap row range |
|  | workspace_id, updated_at desc, id desc |  |  | sync and keyset; GIN `search` |
| ix_initiatives_latest_update_id | workspace_id, latest_update_id | latest_update_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (initiative_updates) |
| ix_initiatives_owner_id_fk | workspace_id, owner_id | owner_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant-custom** - RLS: standard
- Retention: soft delete purge 30 d; deleting detaches projects (its `initiative_projects` rows are removed, 5.16, one `initiative.project_removed` event each, in a job above 250 projects)
- soft delete purge 30 d; deleting detaches projects (its `initiative_projects` rows are removed, 5.16, one `initiative.project_removed` event each, in a job above 250 projects)
- Events: `initiative.created`, `initiative.updated`, `initiative.status_changed`, `initiative.health_changed`, `initiative.owner_changed`, `initiative.archived`, `initiative.unarchived`, `initiative.deleted`, `initiative.restored`
- Permission atoms: `initiative.read`, `initiative.create`, `initiative.edit`, `initiative.archive`, `initiative.delete`, `planning.initiatives_enabled`
- JSONB columns: `description_json`
- Referenced by (5): `initiative_issue_labels`, `initiative_label_assignments`, `initiative_projects`, `initiative_relations`, `initiative_updates`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `initiative_updates`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#514-initiative_updates) (line 592, section 5.14)

**Purpose.** status posts of an initiative.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `initiative_id` | uuid | no |  | FK -&gt; `initiatives`.id | FK initiatives |
| `author_id` | uuid | no |  | FK -&gt; `users`.id | FK users |
| `health` | text | no |  |  | check in (`on_track`,`at_risk`,`off_track`) |
| `body_json` | jsonb | no |  |  |  |
| `body_text` | text | no |  |  |  |
| `scope_snapshot` | jsonb | no |  |  | v1 `{"v":1,"project_count":6,"by_health":{"on_track":4,"at_risk":1,"off_track":0,"none":1}}` computed by the poster's visibility |
| `is_system` | boolean | no |  |  | reminder rows |
| `edited_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `search` | tsvector | ? |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, initiative_id) -> `initiatives`(workspace_id, id)
- **tenant composite FK**: (workspace_id, author_id) -> `workspace_members`(workspace_id, user_id)
- **FK**: (author_id) -> `users`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_initiative_updates_initiative_id | workspace_id, initiative_id, created_at desc, id desc | deleted_at is null |  | feed keyset |
| ix_initiative_updates_author_id | workspace_id, author_id, created_at desc |  |  | FK support and author list |
|  | workspace_id, initiative_id, is_system, created_at desc | deleted_at is null |  | reminder probe; GIN `search` |

- RLS: **tenant**
- Retention: soft delete 30 d purge
- soft delete 30 d purge
- Events: `initiative_update.created`, `initiative_update.updated`, `initiative_update.deleted`
- Permission atoms: `initiative.update.post`, `initiative.update.manage`
- JSONB columns: `body_json`, `scope_snapshot`
- Referenced by (1): `initiatives`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `initiative_relations`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#515-initiative_relations) (line 616, section 5.15)

**Purpose.** the sub-initiative hierarchy.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `parent_initiative_id` | uuid | no |  | FK -&gt; `initiatives`.id | FK initiatives (5.13) |
| `child_initiative_id` | uuid | no |  | FK -&gt; `initiatives`.id | FK initiatives (5.13) |
| `sort_key` | text | no |  |  | fractional index of the child among the children of this parent (not global: the same child may sit at different positions under different parents) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column (changes on reorder) |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, parent_initiative_id, child_initiative_id)
- **tenant composite FK**: (workspace_id, parent_initiative_id) -> `initiatives`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, child_initiative_id) -> `initiatives`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, parent_initiative_id, sort_key, id |  |  | children of a parent in order (tree, detail page, roadmap rows) |
|  | workspace_id, child_initiative_id, parent_initiative_id |  |  | parents of a child, ancestor walk, FK support |
|  | workspace_id, updated_at, id |  |  | sync bootstrap and delta keyset |

- RLS: **tenant-custom**
- Retention: no retention of its own
- Events: `initiative.parent_added`, `initiative.parent_removed`, `initiative.updated`
- Permission atoms: `initiative.read`, `initiative.relation.manage`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `initiative_projects`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#516-initiative_projects) (line 682, section 5.16)

**Purpose.** the link between an initiative and a project.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `initiative_id` | uuid | no |  | FK -&gt; `initiatives`.id | FK initiatives (5.13) |
| `project_id` | uuid | no |  | FK -&gt; `projects`.id | FK projects (5.1) |
| `sort_key` | text | no |  |  | fractional index of the project among the projects of this initiative (not global: the same project may sit at different positions in different initiatives); the initiative detail Projects list and t… |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column (changes on reorder) |
| `created_by_type` | text | no | 'user' |  | standard column (`user`, `system` for the backfill, `import` for F21) |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, initiative_id, project_id)
- **tenant composite FK**: (workspace_id, initiative_id) -> `initiatives`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) -> `users`
- **CHECK** `hint 'initiative_project_conflict'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, initiative_id, sort_key, id |  |  | projects of an initiative in order (detail Projects tab, roadmap rows, rollup join) |
|  | workspace_id, project_id, initiative_id |  |  | initiatives of a project (property panel, breadcrumb, ancestor-conflict check, FK support) |
|  | workspace_id, updated_at, id |  |  | sync bootstrap and delta keyset |

- RLS: **tenant-custom**
- Retention: soft-deleting an initiative removes its `initiative_projects` rows in the service (hard delete of link rows, in a job above 250 projects, one `initiative.project_removed` event each with `reason='initiative_deleted'`; history st…
- Events: `initiative.project_added`, `initiative.project_removed`, `initiative.updated`
- Permission atoms: `initiative.read`, `initiative.project.manage`, `project.read`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `initiative_label_assignments`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#517-initiative_label_assignments) (line 735, section 5.17)

**Purpose.** the labels of an initiative (first release; including initiative labels is owner-approved Dec 3 2026, W1B7-O7; **the mechanism was decided by the assistant on the owner's delegation Dec 3 2026 (W1B7-P9), confirmed by the owner Dec 3 2026 (batch 39)**: ONE shared label set, the rows of `project_labels` (5.4) with `applies_to` containing `initiative`, plus this join table, the only new table).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `initiative_id` | uuid | no |  | FK -&gt; `initiatives`.id | FK initiatives (5.13) |
| `label_id` | uuid | no |  | FK -&gt; `project_labels`.id | FK project_labels (5.4) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, initiative_id, label_id)
- **tenant composite FK**: (workspace_id, initiative_id) -> `initiatives`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, label_id) -> `project_labels`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, label_id, initiative_id |  |  | filter initiatives by label, FK support |

- RLS: **tenant** - RLS standard
- Retention: follows the initiative
- Permission atoms: `initiative.edit`, `project.label.manage`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `initiative_issue_labels`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#518-initiative_issue_labels) (line 767, section 5.18)

**Purpose.** attaches an ordinary ISSUE label (`labels`, `02` 3.8) to ONE initiative so that the issues carrying the label roll into the initiative's progress and overdue count (ADR-015 13.10, F10 4.3, RULE-82 to RULE-86). **Owner-adopted Dec 3 2026 (batch 39), after the first release** (units U-F10-81 to U-F10-91; not in the first migration).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `initiative_id` | uuid | no |  | FK -&gt; `initiatives`.id | FK initiatives (5.13) |
| `label_id` | uuid | no |  | FK -&gt; `labels`.id | FK labels (`02` 3.8, the issue label table) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, label_id)
- **tenant composite FK**: (workspace_id, initiative_id) -> `initiatives`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, label_id) -> `labels`(workspace_id, id) ON DELETE RESTRICT
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, initiative_id, label_id |  |  | list the labels of an initiative, FK support |

- RLS: **tenant** - RLS standard
- Retention: deleting an initiative removes its rows (a restore does not re-attach; the convert job removes them in its finalise step, F10 4.4); the delete flow, history and the 30-day trash window are in ADR-015 13.10.
- Events: `initiative.updated`
- Diagram: [Projects](../er/04-planning-views-content-projects.md)

### `cycles`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#61-cycles) (line 799, section 6.1)

**Purpose.** time-boxed iteration per team.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | FK teams |
| `number` | int | no |  |  | per team, assigned `max+1` under `pg_advisory_xact_lock(team)` |
| `name` | text | yes |  |  | null = "Cycle N" (terminology) |
| `description_text` | text | yes |  |  |  |
| `starts_at` | timestamptz | no |  |  | boundaries at team-timezone midnight; check `ends_at &gt; starts_at` |
| `ends_at` | timestamptz | no |  |  | boundaries at team-timezone midnight; check `ends_at &gt; starts_at` |
| `cooldown_ends_at` | timestamptz | no |  |  | `= ends_at` when no cooldown; check `&gt;= ends_at` |
| `completed_at` | timestamptz | yes |  |  | set by complete flow (manual or auto at `ends_at`) |
| `auto_created` | bool | no |  |  | by the `scheduler` function |
| `review_document_id` | uuid | yes |  | FK -&gt; `documents`.id | FK documents (cycle review note, template `cycle_review`) |
| `capacity_unit` | text | no |  |  | check in (`points`,`hours`,`issues`); copied from `cycles.unit` setting at creation |
| `scope_count` | int | no |  |  | live counters (consumer + hourly reconcile) |
| `started_count` | int | no |  |  | live counters (consumer + hourly reconcile) |
| `completed_count` | int | no |  |  | live counters (consumer + hourly reconcile) |
| `canceled_count` | int | no |  |  | live counters (consumer + hourly reconcile) |
| `scope_estimate` | numeric(12,2) | no |  |  |  |
| `completed_estimate` | numeric(12,2) | no |  |  |  |
| `scope_added_count` | int | no |  |  | changes after `starts_at` (scope creep) |
| `scope_removed_count` | int | no |  |  | changes after `starts_at` (scope creep) |
| `capacity_total` | numeric(10,2) | no |  |  | sum of `member_capacity` (maintained) |
| `completion_undone_at` | timestamptz | yes |  |  | set when a completion is undone within 24 h; the hourly tick never auto-completes a cycle with this set (F11 R-F11-3) |
| `restricted_count` | int | no |  |  | issues in scope with a security level (12.10; F11 asked for the name `restricted_issue_count`, 04's name is kept) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |
| `origin` | text | no | 'native' |  | macro [origin] |
| `origin_source` | text | yes |  |  | macro [origin] |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | macro [origin] |

- **PK** (documented): `id`
- **Unique** (team_id, number)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, review_document_id) -> `documents`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, starts_at desc, id desc | deleted_at is null |  | cycle list (upcoming/current/past) keyset |
|  | workspace_id, ends_at | completed_at is null and deleted_at is null |  | scheduler "cycles to complete" |
|  | workspace_id, team_id, cooldown_ends_at | deleted_at is null |  | "next cycle after X" in rollover and planning (F11 R-F11-6) |
|  | workspace_id, team_id, number |  |  | unique; `review_document_id` |
| ix_cycles_import_job_id | workspace_id, import_job_id | import_job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_jobs) |
| ix_cycles_review_document_id | workspace_id, review_document_id | review_document_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (documents) |

- RLS: **tenant** - RLS standard
- Retention: kept forever (analytics); soft delete only when never started
- Events: `cycle.created`, `cycle.updated`, `cycle.started`, `cycle.cooldown_started`, `cycle.ended`, `cycle.completed`, `cycle.completion_undone`, `cycle.deleted`
- Permission atoms: `cycle.read`, `cycle.manage`, `cycle.complete`, `cycle.review.edit`, `issue.update`
- Referenced by (6): `cycle_completion_items`, `cycle_completions`, `cycle_snapshots`, `documents`, `issues`, `member_capacity`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `cycle_snapshots`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#62-cycle_snapshots) (line 833, section 6.2)

**Purpose.** daily burndown/velocity/CFD/scope-creep rollup.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `security_level_id` | uuid | no | '00000000-0000-0000-0000-000000000000' | PK | PK (part 3); NIL = unrestricted (S1) |
| `cycle_id` | uuid | no |  | PK, FK -&gt; `cycles`.id | PK (part 1) |
| `snapshot_date` | date | no |  | PK | PK (part 2) |
| `scope_count` | int | no | 0 |  | (default assumed) |
| `unstarted_count` | int | no | 0 |  | (default assumed) |
| `started_count` | int | no | 0 |  | (default assumed) |
| `completed_count` | int | no | 0 |  | (default assumed) |
| `canceled_count` | int | no | 0 |  | (default assumed) |
| `scope_estimate` | numeric(12,2) | no | 0 |  | (default assumed) |
| `started_estimate` | numeric(12,2) | no | 0 |  | (default assumed) |
| `completed_estimate` | numeric(12,2) | no | 0 |  | (default assumed) |
| `scope_added_count` | int | no | 0 |  | (default assumed) |
| `scope_removed_count` | int | no | 0 |  | (default assumed) |
| `capacity_total` | numeric(10,2) | yes |  |  | stored only on the NIL row |
| `by_status` | jsonb | no | '{}' |  |  |
| `is_final` | boolean | no | false |  |  |
| `computed_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  | (assumed: computed_at is the write time) |

- **PK** (documented): `cycle_id`, `snapshot_date`, `security_level_id`
- **tenant composite FK**: (workspace_id, cycle_id) -> `cycles`(workspace_id, id)

- RLS: **tenant** - RLS standard
- Retention: forever (tiny: ~15 rows/cycle)
- Events: `cycle.snapshot_taken`
- Permission atoms: `cycle.read`
- JSONB columns: `by_status`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `member_capacity`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#63-member_capacity) (line 870, section 6.3)

**Purpose.** **Columns of `member_capacity`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `cycle_id` | uuid | no |  | FK -&gt; `cycles`.id | (assumed: nullability) |
| `capacity` | numeric(8,2) | no |  |  | check (capacity &gt;= 0) |
| `unit` | text | no |  |  |  |
| `availability_pct` | smallint | no | 100 |  | check 0..100 |
| `time_off_days` | numeric(4,1) | no | 0 |  |  |
| `note` | text | yes |  |  |  |
| `set_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `auto_copied` | boolean | no | false |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK users; unique with cycle_id |

- **PK** (documented): `id`
- **Unique** (cycle_id, user_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, cycle_id) -> `cycles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, set_by_id) -> `workspace_members`(workspace_id, user_id)
- **FK**: (user_id) -> `users`(id)
- **CHECK** `capacity &gt;= 0`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, cycle_id |  |  | Auto-create copies the previous cycle's rows forward (`set_by_id` null, `auto_copied = true`). Over-capacity … |

- RLS: **tenant**
- Retention: with cycle.
- Events: `capacity.updated`
- Permission atoms: `cycle.capacity.edit`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `cycle_completions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#64-cycle_completions-and-cycle_completion_items) (line 907, section 6.4)

**Purpose.** **Columns of `cycle_completions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `cycle_id` | uuid | no |  | FK -&gt; `cycles`.id | (assumed: nullability) |
| `mode` | text | no |  |  | check (mode in ('manual','auto')) |
| `completed_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `summary` | jsonb | no |  |  |  |
| `target_cycle_id` | uuid | yes |  | FK -&gt; `cycles`.id |  |
| `undo_until` | timestamptz | no |  |  |  |
| `undone_at` | timestamptz | yes |  |  |  |
| `undone_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, target_cycle_id) -> `cycles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, cycle_id) -> `cycles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, completed_by_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, undone_by_id) -> `workspace_members`(workspace_id, user_id)
- **CHECK** `mode in ('manual','auto')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, cycle_id, created_at desc |  |  |  |
|  | workspace_id, undo_until | undone_at is null |  | (cleanup) |
| ix_cycle_completions_target_cycle_id | workspace_id, target_cycle_id | target_cycle_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (cycles) |

- RLS: **tenant**
- JSONB columns: `summary`
- Referenced by (1): `cycle_completion_items`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `cycle_completion_items`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#64-cycle_completions-and-cycle_completion_items) (line 908, section 6.4)

**Purpose.** **Columns of `cycle_completion_items`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `action` | text | no |  |  | CHECK in (`rollover`,`backlog`,`keep`,`done`) |
| `from_cycle_id` | uuid | no |  | FK -&gt; `cycles`.id | (assumed: nullability) |
| `to_cycle_id` | uuid | yes |  | FK -&gt; `cycles`.id |  |
| `prev_status_id` | uuid | yes |  | FK -&gt; `statuses`.id |  |
| `completion_id` | uuid | no |  | PK, FK -&gt; `cycle_completions`.id | PK (part 1) |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | PK (part 2) |
| `created_at` | timestamptz | no | now() |  | (assumed: items are purged 30 d after creation) |

- **PK** (documented): `completion_id`, `issue_id`
- **tenant composite FK**: (workspace_id, completion_id) -> `cycle_completions`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, from_cycle_id) -> `cycles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, to_cycle_id) -> `cycles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, prev_status_id) -> `statuses`(workspace_id, id)
- **CHECK** `action in ('rollover','backlog','keep','done')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, issue_id |  |  | Undo reverts only items whose `issues.cycle_id` still equals `to_cycle_id` (others reported as skipped). Item… |
|  | workspace_id, to_cycle_id |  |  | undo scan (items whose issue is still in `to_cycle_id`) |
| ix_cycle_completion_items_from_cycle_id | workspace_id, from_cycle_id |  |  | FK support: parent delete check and the children list of the parent (cycles) |
| ix_cycle_completion_items_prev_status_id | workspace_id, prev_status_id | prev_status_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (statuses) |

- RLS: **tenant**
- Events: `cycle.completed`, `cycle.completion_undone`, `issue.cycle_changed`
- Permission atoms: `cycle.complete`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `versions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#71-versions) (line 969, section 7.1)

**Purpose.** Jira-style version used by `affects`/`fix` fields; per team, per project or workspace-wide.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `scope_type` | text | no |  |  | check in ('workspace','team','project') |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id |  |
| `project_id` | uuid | yes |  | FK -&gt; `projects`.id |  |
| `name` | text | no |  |  |  |
| `description_text` | text | yes |  |  |  |
| `state` | text | no | 'planned' |  | check in ('planned','in_progress','released','archived') |
| `start_date` | date | yes |  |  |  |
| `release_date` | date | yes |  |  |  |
| `released_at` | timestamptz | yes |  |  |  |
| `sort_key` | text | no |  |  | collate "C" |
| `issue_count` | int | no | 0 |  | (default assumed) |
| `fixed_count` | int | no | 0 |  | (default assumed) |
| `done_count` | int | no | 0 |  | (default assumed) |
| `unresolved_count` | int | no | 0 |  |  |
| `restricted_count` | int | no | 0 |  |  |
| `pipeline_id` | uuid | yes |  | FK -&gt; `release_pipelines`.id | FK `release_pipelines` (7.4, later); a version belongs to at most one release pipeline |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |
| `origin` | text | no | 'native' |  | standard column |
| `origin_source` | text | yes |  |  | standard column |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, scope_type, coalesce(team_id, project_id, NIL), lower(name)) WHERE deleted_at is null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, pipeline_id) -> `release_pipelines`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, state, sort_key, id | deleted_at is null and archived_at is null |  | team Releases list |
|  | workspace_id, project_id, state, sort_key, id |  |  | same for project |
|  | workspace_id, release_date | state in ('planned','in_progress') |  | upcoming dashboard tile |
| ix_versions_import_job_id | workspace_id, import_job_id | import_job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_jobs) |
| ix_versions_pipeline_id | workspace_id, pipeline_id | pipeline_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (release_pipelines) |

- RLS: **tenant**
- Events: `release.created`, `release.updated`, `release.state_changed`, `release.released`, `release.issues_moved`, `release.deleted`
- Permission atoms: `release.read`, `release.manage`, `version.read`, `version.manage`
- Referenced by (4): `issue_versions`, `kb_article_versions`, `managed_secrets`, `releases`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `issue_versions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#72-issue_versions) (line 1021, section 7.2)

**Purpose.** **Columns of `issue_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | PK (part 1) |
| `kind` | text | no |  | PK | PK (part 3); CHECK in (`affects`,`fix`) |
| `added_at` | timestamptz | no | now() |  |  |
| `added_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | user reference |
| `version_id` | uuid | no |  | PK, FK -&gt; `versions`.id | PK (part 2) |

- **PK** (documented): `issue_id`, `version_id`, `kind`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, version_id) -> `versions`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, added_by_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, version_id, kind, issue_id |  |  | release page scope listing, joined to issues for keyset by issue sort |
|  | workspace_id, issue_id |  |  | implied by PK prefix. Service rule: issue can only receive versions whose scope contains its team/project. Ev… |

- RLS: **tenant**
- Retention: with issue
- Permission atoms: `issue.update`, `field.<key>.edit`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `releases`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#73-releases) (line 1047, section 7.3)

**Purpose.** publication artefact with notes (0..1 per version).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `version_id` | uuid | no |  | FK -&gt; `versions`.id, UK | unique |
| `status` | text | no | 'draft' |  | check in ('draft','published','unpublished') |
| `title` | text | no |  |  |  |
| `notes_json` | jsonb | yes |  |  |  |
| `notes_text` | text | yes |  |  |  |
| `generator_config` | jsonb | no | '{}' |  |  |
| `audience` | text | no | 'internal' |  | check in ('internal','customers','link') |
| `slug` | text | no |  |  |  |
| `published_at` | timestamptz | yes |  |  |  |
| `published_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `publish_seq` | int | no | 0 |  |  |
| `announce` | jsonb | no | '{}' |  |  |
| `announced_at` | timestamptz | yes |  |  |  |
| `search` | tsvector | yes |  |  | generated (simple, title\|\|notes_text) (assumed: nullability) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, slug)
- **Unique** (workspace_id, id)
- **Unique** (version_id)
- **tenant composite FK**: (workspace_id, version_id) -> `versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, published_by_id) -> `workspace_members`(workspace_id, user_id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | workspace_id, slug |  |  |  |
|  | workspace_id, audience, published_at desc, id desc | status='published' |  | customer/public release list keyset; GIN search |

- RLS: **tenant**
- Events: `release.notes_updated`, `release.notes_published`, `release.notes_unpublished`, `release.notes_announced`
- Permission atoms: `release.notes.publish`, `release.read`
- JSONB columns: `notes_json`, `generator_config`, `announce`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `release_pipelines`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#74-release_pipelines) (line 1092, section 7.4)

**Purpose.** a Linear-style release pipeline (observed `research/linear-settings-observed.md` 4.7): **continuous** (captures changes as they deploy: one release per deploy event) or **scheduled** (planned releases with stages, target dates and freezes).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `kind` | text | no |  |  | check in (`continuous`,`scheduled`) |
| `scope_type` | text | no |  |  | check in (`workspace`,`team`,`project`) as `versions` |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | per scope check |
| `project_id` | uuid | yes |  | FK -&gt; `projects`.id | per scope check |
| `stages` | jsonb | no |  |  | scheduled only: `[{"v":1,"key":"qa","name":"QA","target_offset_days":-7,"freeze":false}]` |
| `is_active` | boolean | no |  |  |  |
| `sort_key` | text | no |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, lower(name)) WHERE deleted_at is null
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, kind, sort_key, id | deleted_at is null |  |  |
| ix_release_pipelines_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |
| ix_release_pipelines_project_id | workspace_id, project_id | project_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (projects) |

- RLS: **tenant**
- Events: `release_pipeline.created`, `release_pipeline.updated`, `release_pipeline.deleted`
- Permission atoms: `release.pipeline.manage`
- JSONB columns: `stages`
- Referenced by (1): `versions`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `share_links`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#81-share_links) (line 1114, section 8.1)

**Purpose.** [std] [actor]:

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `target_type` | text | no |  |  | check in (`view`,`dashboard`,`roadmap`,`release_notes`,`document`) (values follow the catalogue's `share_link.resource_type`; `view` = `saved_views`, `release_notes` = `releases`; the catalogue's `is… |
| `target_id` | uuid | yes |  |  | null only for `roadmap` (ad-hoc config); else FK by service |
| `purpose` | text | no |  |  | check in (`share`,`tv`) |
| `token_hash` | bytea | no |  | UK | sha256 of a 32-byte random token (256 bit entropy, base64url, shown once); unique |
| `token_prefix` | text | no |  |  | first 6 chars shown in admin list |
| `mode` | text | no |  |  | check in (`live`,`public_snapshot`). `live` = opener sees the target as a synthetic **guest** principal (`app.member_type='guest'`, never internal) capped by `permission_ceiling`; `public_snapshot` =… |
| `permission_ceiling` | text | no |  |  | check in (`view`) (read-only; reserved) |
| `restrict_customer_id` | uuid | yes |  | FK -&gt; `customers`.id | FK `customers(workspace_id,id)` (05); when set, requests must carry a logged-in member of that org OR the link is evaluated with that org's customer visibility filter (`restrict_mode`) |
| `restrict_mode` | text | no |  |  | check in (`visibility`,`login`): `visibility` = anonymous, data filtered as that customer org would see it; `login` = require authenticated customer member of the org |
| `config` | jsonb | no |  |  | see schema |
| `expires_at` | timestamptz | no |  |  | check `expires_at &lt;= created_at + max_expiry` enforced by service (`share.max_expiry_days`) |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id | FK users |
| `snapshot_file_id` | uuid | yes |  | FK -&gt; `files`.id | FK `files` (02; purpose `share_snapshot`, R20); for `public_snapshot` |
| `snapshot_refreshed_at` | timestamptz | yes |  |  |  |
| `snapshot_refresh_interval_s` | int | yes |  |  | null = frozen |
| `access_count` | bigint | no |  |  | batched increments |
| `last_accessed_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |

- **PK** (documented): `id`
- **Unique** (token_hash)
- **tenant composite FK**: (workspace_id, restrict_customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, snapshot_file_id) -> `files`(workspace_id, id)
- **FK**: (revoked_by_id) -> `users`(id)
- **Polymorphic ref**: (`target_type`, `target_id`) -> `dashboards`, `documents`, `issues`, `issue_shares`
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | token_hash |  |  |  |
|  | workspace_id, target_type, target_id | revoked_at is null |  | share dialog list |
|  | workspace_id, expires_at | revoked_at is null |  | expiry sweeper/admin "expiring soon" |
| ix_share_links_restrict_customer_id | workspace_id, restrict_customer_id | restrict_customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_share_links_snapshot_file_id | workspace_id, snapshot_file_id | snapshot_file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |

- RLS: **tenant-custom** - RLS and the public read path**: see section 14.1
- Retention: expired/revoked rows kept 90 days for audit then deleted by job; `public_snapshot` files deleted with them
- Events: `share_link.created`, `share_link.revoked`, `share_link.expired`, `share_link.accessed`
- Permission atoms: `roadmap.share.manage`, `view.share_link.manage`, `dashboard.share_link.manage`, `release.notes.publish`, `doc.share_link.manage`, `view.public_snapshot`
- JSONB columns: `config`
- Diagram: [Cycles, releases, share links](../er/04-planning-views-content-cycles-releases.md)

### `saved_views`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#91-saved_views) (line 1149, section 9.1)

**Purpose.** stored filter + display for issues, projects, customers.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `entity_type` | text | no |  |  | check in (`issue`,`project`,`customer`,`initiative`) (`initiative` added Dec 3 2026, first release, W1B7-O7; extensible by migration). Singular on purpose: it matches `view.created.entity_type` in `c… |
| `scope` | text | no |  |  | check in (`personal`,`team`,`workspace`); tabs Personal/Team/Workspace |
| `owner_id` | uuid | no |  | FK -&gt; `users`.id | FK users; owner for personal, creator otherwise. For `is_system` rows the instantiating admin/blueprint actor (user reference, 17c) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | FK teams; required iff scope=`team` (check) |
| `name` | text | no |  |  | 1-120 |
| `description` | text | yes |  |  |  |
| `icon` | text | yes |  |  |  |
| `color` | text | yes |  |  |  |
| `filter` | jsonb | no |  |  | filter AST v1 (section 9.7); check `jsonb_typeof(filter)='object' and octet_length(filter::text) &lt;= 65536` |
| `filter_schema_version` | smallint | no |  |  |  |
| `query_text` | text | yes |  |  | text-query form (F12); optional cache; the AST is canonical, server re-derives text when absent |
| `display` | jsonb | no |  |  | display options v1 (section 9.8) |
| `display_schema_version` | smallint | no |  |  |  |
| `insights` | jsonb | yes |  |  | batch 33 proposal (F07-U34, F08-U42, after the first release): saved view insights `{v:1, measure, slice, segment, granularity, hide_empty_segment, include_archived}`; check `insights is null or (jso… |
| `is_system` | bool | no |  |  | seeded views: team tabs (All issues, Active, Backlog, Board), 05's support queue views, customer list default; not deletable, admin may hide/reorder; an admin edit of a system row writes a new `saved… |
| `system_key` | text | yes |  |  | stable key, dotted namespace: `team.*` (04 blueprints: `team.all`, `team.active`, `team.backlog`, `team.board`, `team.triage`), `queue.*` (05: `queue.unassigned`, `queue.mine`, `queue.breaching_soon`… |
| `customer_visible` | bool | no |  |  | may be offered to customer orgs; filter additionally AND-ed with customer visibility (ADR-008) |
| `sort_key` | text | no |  |  | order in tabs/sidebars |
| `last_version_no` | int | no |  |  | latest `saved_view_versions.version_no` |
| `last_run_ms` | int | yes |  |  | duration of a sampled (1 in 20) `/items` run, slow-view detection (F07 Q3) |
| `last_run_at` | timestamptz | yes |  |  | time of that sample (F07 Q3) |
| `search` | tsvector | ? |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |

- **PK** (documented): `id`
- **Unique** (workspace_id, coalesce(team_id, NIL), system_key) WHERE system_key is not null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (owner_id) -> `users`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, entity_type, scope, sort_key, id | deleted_at is null and archived_at is null |  | Views list tabs Workspace/Team |
|  | workspace_id, owner_id, entity_type, sort_key, id | deleted_at is null |  | Personal tab |
|  | workspace_id, team_id, entity_type, sort_key, id | deleted_at is null |  | team Views tab + tab strip |
|  | workspace_id, updated_at desc, id desc |  |  | sync; GIN trigram on `name` (Views search, command menu prefix `v`); GIN search |

- RLS: **tenant** - RLS standard
- Retention: soft delete 30 d
- Events: `view.created`, `view.updated`, `view.deleted`, `view.restored`, `view.shared`
- Permission atoms: `view.read`, `view.create`, `view.create.shared`, `view.edit`, `view.delete`, `view.share`, `view.share.customer`, `view.subscribe`, `view.pin`
- JSONB columns: `filter`, `display`, `insights` (v1)
- Referenced by (8): `export_jobs`, `export_schedules`, `saved_view_pins`, `saved_view_shares`, `saved_view_subscriptions`, `saved_view_user_state`, `saved_view_versions`, `share_links`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `saved_view_versions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#92-saved_view_versions) (line 1185, section 9.2)

**Purpose.** **Columns of `saved_view_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `saved_view_id` | uuid | no |  | PK, FK -&gt; `saved_views`.id | PK (part 1) |
| `version_no` | int | no |  | PK | PK (part 2) |
| `name` | text | no |  |  |  |
| `filter` | jsonb | no |  |  | filter AST snapshot |
| `filter_schema_version` | smallint | no | 1 |  | (type and default assumed) |
| `display` | jsonb | no |  |  | display options snapshot |
| `display_schema_version` | smallint | no | 1 |  | (type and default assumed) |
| `query_text` | text | yes |  |  |  |
| `changed_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `change_note` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `saved_view_id`, `version_no`
- **tenant composite FK**: (workspace_id, saved_view_id) -> `saved_views`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, changed_by_id) -> `workspace_members`(workspace_id, user_id)

- RLS: **tenant**
- Retention: keep last 50 per view and all from the last 30 days (job `views.thin_versions`)
- Events: `view.version_restored`
- Permission atoms: `view.version.restore`
- JSONB columns: `filter`, `display`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `saved_view_shares`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#93-saved_view_shares) (line 1213, section 9.3)

**Purpose.** **Columns of `saved_view_shares`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `saved_view_id` | uuid | no |  | FK -&gt; `saved_views`.id | FK saved_views |
| `target_type` | text | no |  |  | check in ('user','group','role','team','customer','workspace') |
| `target_id` | uuid | yes |  |  |  |
| `permission` | text | no | 'view' |  | check in ('view','edit') |
| `expires_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (saved_view_id, target_type, coalesce(target_id, NIL))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, saved_view_id) -> `saved_views`(workspace_id, id)
- **Polymorphic ref**: (`target_type`, `target_id`) -> `users`, `groups`, `roles`, `teams`, `customers`, `workspaces`
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, target_type, target_id, saved_view_id |  |  | "views shared with me/my groups/my roles" |
|  | workspace_id, saved_view_id |  |  |  |

- RLS: **tenant**
- Events: `view.shared`
- Permission atoms: `view.share`, `view.share.customer`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `saved_view_subscriptions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#94-saved_view_subscriptions) (line 1245, section 9.4)

**Purpose.** **Columns of `saved_view_subscriptions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `saved_view_id` | uuid | no |  | FK -&gt; `saved_views`.id | FK saved_views |
| `channels` | jsonb | no | '{"inbox":true}' |  |  |
| `delivery` | text | no | 'instant' |  | check in ('instant','daily','weekly') |
| `last_checked_at` | timestamptz | no | now() |  |  |
| `next_check_at` | timestamptz | no | now() |  |  |
| `is_paused` | boolean | no | false |  |  |
| `last_match_sync_id` | bigint | no | 0 |  |  |
| `error_count` | int | no | 0 |  |  |
| `last_error` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK users; unique with saved_view_id |

- **PK** (documented): `id`
- **Unique** (saved_view_id, user_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, saved_view_id) -> `saved_views`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id) ON DELETE CASCADE
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_check_at | not is_paused |  | (global scan by the notifier job through the `draqen_system` claim function `planning.claim_due_view_subscrip… |
|  | workspace_id, user_id |  |  |  |

- RLS: **tenant**
- Events: `view.subscribed`, `view.unsubscribed`, `view.new_match`
- Permission atoms: `view.subscribe`
- JSONB columns: `channels`
- Referenced by (1): `saved_view_subscription_seen`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `saved_view_subscription_seen`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#95-saved_view_subscription_seen) (line 1282, section 9.5)

**Purpose.** **Columns of `saved_view_subscription_seen`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `entity_id` | uuid | no |  | PK | PK (part 2); issue/project/customer id by view type, no FK |
| `first_matched_at` | timestamptz | no | now() |  |  |
| `notified_at` | timestamptz | yes |  |  |  |
| `subscription_id` | uuid | no |  | PK, FK -&gt; `saved_view_subscriptions`.id | PK (part 1) |

- **PK** (documented): `subscription_id`, `entity_id`
- **tenant composite FK**: (workspace_id, subscription_id) -> `saved_view_subscriptions`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, first_matched_at |  |  | for purge |
|  | workspace_id, subscription_id, first_matched_at | notified_at is null |  | digest delivery batches |

- RLS: **tenant** - RLS standard.
- Retention: 90 days (items older can re-notify only if they leave and re-enter, acceptable)
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `saved_view_pins`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#96-saved_view_pins) (line 1306, section 9.6)

**Purpose.** Share links for views are rows in `share_links` (`target_type='view'`).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `saved_view_id` | uuid | no |  | FK -&gt; `saved_views`.id | (assumed: nullability) |
| `pin_type` | text | no |  |  | check in ('team_tab','sidebar') |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id |  |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `sort_key` | text | no |  |  | collate "C" |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (saved_view_id, pin_type, coalesce(team_id,NIL), coalesce(user_id,NIL))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, saved_view_id) -> `saved_views`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, pin_type, sort_key | pin_type='team_tab' |  | team tab strip |
|  | workspace_id, user_id, sort_key | pin_type='sidebar' |  | sidebar. Sidebar customisation (hide/reorder) is in `user_prefs.shell_layout` (03), which references pins as … |

- RLS: **tenant**
- Events: `view.pinned`, `view.unpinned`
- Permission atoms: `view.pin`, `me.layout.edit`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `saved_view_user_state`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#99-saved_view_user_state-f08-r-f08-1) (line 1401, section 9.9)

**Purpose.** per-user override of display options so a user can change grouping, columns or density on a shared or system view without editing it.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `display` | jsonb | no |  |  |  |
| `display_schema_version` | smallint | no | 1 |  |  |
| `collapsed_groups` | jsonb | no | '[]' |  |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no |  |  |  |
| `updated_at` | timestamptz | no |  |  |  |
| `saved_view_id` | uuid | no |  | PK, FK -&gt; `saved_views`.id | PK (part 2) |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | PK (part 3) |

- **PK** (documented): `workspace_id`, `saved_view_id`, `user_id`
- **tenant composite FK**: (workspace_id, saved_view_id) -> `saved_views`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **CHECK** `jsonb_typeof(display)='object' and octet_length(display::text) &lt;= 16384`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id |  |  |  |

- RLS: **tenant** - RLS standard; the API reads and writes only the caller's own row
- Retention: removed with the view (cascade, also on purge of a soft-deleted view) and with the membership (`reassign_user`: target's row kept, source's dropped)
- Permission atoms: `view.read`
- JSONB columns: `display`, `collapsed_groups`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `favorites`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#101-favorites) (line 1430, section 10.1)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | (assumed: nullability) |
| `target_type` | text | no |  |  | check in ('issue','project','view','dashboard','document','cycle','team','kb_article','customer','roadmap') |
| `target_id` | uuid | no |  |  |  |
| `sort_key` | text | no |  |  | collate "C" |
| `folder_id` | uuid | yes |  | FK -&gt; `favorite_folders`.id | batch 33: FK `(workspace_id, folder_id) -&gt; favorite_folders(workspace_id, id)` ON DELETE SET NULL (folder removal returns items to the root); replaces the reserved `folder` text column |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (user_id, target_type, target_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, folder_id) -> `favorite_folders`(workspace_id, id) ON DELETE SET NULL
- **Polymorphic ref**: (`target_type`, `target_id`) -> `issues`, `projects`, `dashboards`, `documents`, `cycles`, `teams`, `kb_articles`, `customers`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, sort_key, id |  |  | sidebar Favorites |
|  | workspace_id, target_type, target_id |  |  | cleanup. Max 200 per user (service) |
|  | workspace_id, folder_id |  |  | where folder_id is not null : folder contents and folder delete (batch 33) |

- RLS: **tenant**
- Retention: user deletion; cleanup consumer
- Events: `favorite.added`, `favorite.removed`, `favorite.reordered`
- Permission atoms: `me.favorites.manage`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `favorite_folders`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#101b-favorite_folders) (line 1462, section 10.1b)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | owner |
| `name` | text | no |  |  | 1..60 chars |
| `sort_key` | text | no |  |  | collate "C" |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (user_id, lower(name))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, sort_key, id |  |  | sidebar Favorites root order |

- RLS: **tenant**
- Retention: user deletion; deleting a folder sets `favorites.folder_id` to null for its items (never deletes favorites)
- Events: `favorite_folder.created`, `favorite_folder.updated`, `favorite_folder.deleted`
- Permission atoms: `me.favorites.manage`
- Referenced by (1): `favorites`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `recent_items`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#102-recent_items) (line 1487, section 10.2)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | PK (part 1) |
| `target_type` | text | no |  | PK | PK (part 2); same value list as `favorites.target_type` |
| `target_id` | uuid | no |  | PK | PK (part 3) |
| `visited_at` | timestamptz | no | now() |  |  |
| `visit_count` | int | no | 1 |  |  |

- **PK** (documented): `user_id`, `target_type`, `target_id`
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **Polymorphic ref**: (`target_type`, `target_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, visited_at desc, target_type, target_id |  |  | `O I` recents, command menu empty input, clock icon. Write path: client batches; server upserts at most once … |

- RLS: **tenant** - RLS standard.
- Retention: keep 100 newest per user, pruned by daily job (and 90 days max age)
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `recent_searches`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#103-recent_searches) (line 1511, section 10.3)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (assumed: no id in the prose; added because the row is not a pure join table) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK users |
| `query` | text | no |  |  | &lt;= 500 chars |
| `filters` | jsonb | yes |  |  | chips, v1 `{"v":1,"types":["issue"],"filter":{...}}` |
| `result_count` | int | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | bumped on upsert |

- **PK** (documented): `id`
- **Unique** (user_id, md5(query))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, created_at desc |  |  | recent searches list (newest 20 kept per user) |

- RLS: **tenant**
- Retention: newest 20 per user
- JSONB columns: `filters`
- Diagram: [Saved views, favorites, recents](../er/04-planning-views-content-views-favorites.md)

### `dashboards`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#111-dashboards) (line 1539, section 11.1)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `kind` | text | no |  |  | check in (`builtin`,`custom`,`template`). `builtin` = seeded rows (system_key below), read-only, clone to edit; `template` = role template (not shown in lists, cloned to users) |
| `system_key` | text | yes |  |  | builtin: `team_health`, `cycle`, `sla`, `support`, `customer`, `time`; template: `tpl_developer`, `tpl_product`, `tpl_support_lead`, `tpl_ops`; unique per workspace when set |
| `name` | text | no |  |  | 1-120 |
| `description` | text | yes |  |  |  |
| `owner_id` | uuid | yes |  | FK -&gt; `users`.id | FK users; null for builtin/template (user reference, 17c) |
| `scope` | text | no |  |  | check in (`personal`,`team`,`workspace`) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | iff scope=`team` |
| `cloned_from_id` | uuid | yes |  | FK -&gt; `dashboards`.id | FK dashboards; unique `(owner_id, cloned_from_id) where cloned_from_id is not null and kind='custom'` makes template provisioning idempotent |
| `layout` | jsonb | no |  |  | grid settings (schema 11.6) |
| `global_filters` | jsonb | no |  |  | defaults of the global filter bar (schema 11.6) |
| `refresh_s` | int | no |  |  | check in (0,30,60,300); 0 = off |
| `widget_count` | int | no |  |  | maintained by trigger; check `&lt;= 30` (workspace setting `dashboards.max_widgets` also enforced in service) |
| `is_tv_ready` | bool | no |  |  |  |
| `sort_key` | text | no |  |  |  |
| `search` | tsvector | ? |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |

- **PK** (documented): `id`
- **Unique** (workspace_id, system_key) WHERE system_key is not null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, cloned_from_id) -> `dashboards`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (owner_id) -> `users`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope, kind, sort_key, id | deleted_at is null |  | /dashboards list tabs |
|  | workspace_id, owner_id, sort_key, id | deleted_at is null |  | mine |
|  | workspace_id, team_id, sort_key | scope='team' and deleted_at is null |  | unique |
| UNIQUE | workspace_id, system_key | system_key is not null |  | GIN search |
| ix_dashboards_cloned_from_id | workspace_id, cloned_from_id | cloned_from_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (dashboards) |

- RLS: **tenant** - RLS standard
- Retention: soft delete 30 d
- Events: `dashboard.created`, `dashboard.updated`, `dashboard.deleted`, `dashboard.shared`, `dashboard.cloned`
- Permission atoms: `dashboard.read`, `dashboard.create`, `dashboard.edit`, `dashboard.delete`, `dashboard.share`, `dashboard.share_link.manage`, `dashboard.schedule.manage`, `dashboard.template.manage`
- JSONB columns: `layout`, `global_filters`
- Referenced by (6): `dashboard_role_templates`, `dashboard_schedules`, `dashboard_shares`, `dashboard_widgets`, `dashboards`, `share_links`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `dashboard_widgets`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#112-dashboard_widgets) (line 1567, section 11.2)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `dashboard_id` | uuid | no |  | FK -&gt; `dashboards`.id | (assumed: nullability) |
| `type` | text | no |  |  |  |
| `title` | text | yes |  |  |  |
| `x` | smallint | no |  |  |  |
| `y` | int | no |  |  |  |
| `w` | smallint | no |  |  |  |
| `h` | smallint | no |  |  |  |
| `config` | jsonb | no |  |  |  |
| `config_schema_version` | smallint | no | 1 |  |  |
| `cache_ttl_s` | int | no | 60 |  |  |
| `timeout_ms` | int | no | 4000 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, dashboard_id) -> `dashboards`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, dashboard_id, y, x |  |  | load dashboard |
|  | workspace_id, type |  |  | plan/entitlement audit. Trigger maintains `dashboards.widget_count`, rejects the 31st |

- RLS: **tenant**
- Events: `dashboard_widget.created`, `dashboard_widget.updated`, `dashboard_widget.deleted`
- Permission atoms: `dashboard.edit`, `analytics.query`
- JSONB columns: `config`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `dashboard_shares`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#113-dashboard_shares) (line 1602, section 11.3)

**Purpose.** **Columns of `dashboard_shares`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `dashboard_id` | uuid | no |  | FK -&gt; `dashboards`.id | (assumed: nullability) |
| `target_type` | text | no |  |  | check in ('user','group','role','team','workspace','customer') |
| `target_id` | uuid | yes |  |  |  |
| `permission` | text | no | 'view' |  | check in ('view','edit') |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (dashboard_id, target_type, coalesce(target_id,NIL))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, dashboard_id) -> `dashboards`(workspace_id, id)
- **Polymorphic ref**: (`target_type`, `target_id`) -> `users`, `groups`, `roles`, `teams`, `workspaces`, `customers`
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, target_type, target_id, dashboard_id |  |  | Same rules/trigger pattern as `saved_view_shares` (customer share =&gt; view only and only for dashboards flagge… |

- RLS: **tenant**
- Permission atoms: `dashboard.share`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `dashboard_schedules`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#114-dashboard_schedules-and-dashboard_schedule_runs) (line 1635, section 11.4)

**Purpose.** **Columns of `dashboard_schedules`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `dashboard_id` | uuid | no |  | FK -&gt; `dashboards`.id | (assumed: nullability) |
| `name` | text | yes |  |  | (assumed: nullability) |
| `cron` | text | no |  |  |  |
| `timezone` | text | no |  |  |  |
| `format` | text | no |  |  | check in ('png','pdf','csv') |
| `recipients` | jsonb | no |  |  |  |
| `widget_ids` | uuid[] | yes |  |  |  |
| `global_filters` | jsonb | no | '{}' |  |  |
| `run_as_user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id |  |
| `is_enabled` | boolean | no | true |  |  |
| `next_run_at` | timestamptz | no |  |  |  |
| `last_run_at` | timestamptz | yes |  |  |  |
| `lang` | text | yes |  |  |  |
| `consecutive_failures` | int | no | 0 |  |  |
| `last_status` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, run_as_user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, dashboard_id) -> `dashboards`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_run_at | is_enabled and deleted_at is null |  | (scheduler scans, cross-workspace by job role) |
|  | workspace_id, dashboard_id |  |  | EventBridge Scheduler tick every minute calls the `draqen_system` claim function `planning.claim_due_schedule… |
| ix_dashboard_schedules_run_as_user_id | workspace_id, run_as_user_id |  |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant**
- JSONB columns: `recipients`, `global_filters`
- Referenced by (1): `dashboard_schedule_runs`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `dashboard_schedule_runs`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#114-dashboard_schedules-and-dashboard_schedule_runs) (line 1636, section 11.4)

**Purpose.** **Columns of `dashboard_schedule_runs`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (part 2) |
| `workspace_id` | uuid | no |  |  |  |
| `schedule_id` | uuid | no |  | FK -&gt; `dashboard_schedules`.id | (assumed: nullability) |
| `status` | text | no |  |  | CHECK in (`queued`,`rendering`,`sent`,`failed`,`skipped`) |
| `file_id` | uuid | yes |  | FK -&gt; `files`.id | FK files; file purpose is dashboard_report |
| `error` | text | yes |  |  |  |
| `duration_ms` | int | yes |  |  |  |
| `scheduled_for` | timestamptz | no |  |  |  |
| `bytes` | int | yes |  |  |  |
| `widgets_total` | int | no | 0 |  |  |
| `hidden_state` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() | PK | PK (part 1); partition key (monthly) |

- **PK** (documented): `created_at`, `id`
- **tenant composite FK**: (workspace_id, file_id) -> `files`(workspace_id, id)
- **tenant composite FK**: (workspace_id, schedule_id) -> `dashboard_schedules`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, schedule_id, created_at desc |  |  |  |
| ix_dashboard_schedule_runs_file_id | workspace_id, file_id | file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |

- RLS: **tenant**
- Partitioning: partitioned monthly by `created_at`; PK `(created_at, id)`): `id uuid`, `workspace_id`, `schedule_id` FK, `status text check in ('queued','rendering','sent','failed','skipped')`, `file_id uuid null`, `error text null`, `duration_ms int`, `…
- Partitioning: partition key), `created_at timestamptz not null default now()`
- Retention: 90 days (drop partitions), rendered files expire in 30 days
- Events: `dashboard_schedule.created`, `dashboard_schedule.updated`, `dashboard_schedule.deleted`, `report_run.completed`, `report_run.failed`
- Permission atoms: `dashboard.schedule.manage`, `dashboard.report`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `dashboard_role_templates`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#117-dashboard_role_templates) (line 1738, section 11.7)

**Purpose.** auto-provision dashboards to people by role.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `role_id` | uuid | no |  | FK -&gt; `roles`.id |  |
| `dashboard_id` | uuid | no |  | FK -&gt; `dashboards`.id |  |
| `auto_provision` | boolean | no | true |  |  |
| `set_as_home` | boolean | no | false |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `sort_key` | text | no |  |  | collate "C" (assumed: listed in the prose without a type) |

- **PK** (documented): `id`
- **Unique** (role_id, dashboard_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, role_id) -> `roles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, dashboard_id) -> `dashboards`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, role_id |  |  |  |
|  | workspace_id, dashboard_id |  |  | cascade on dashboard delete (F23 R-F23-4). Provisioning: on first sign-in or `role_assignment.created`, for e… |

- RLS: **tenant**
- Events: `dashboard.cloned`
- Permission atoms: `dashboard.template.manage`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `bi_credentials`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#118-bi_credentials-f23-r-f23-1) (line 1769, section 11.8)

**Purpose.** registry of read-only BI login roles of the `reporting` schema (6/S2); the password is never stored (shown once at creation or rotation).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `label` | text | no |  |  |  |
| `role_name` | text | no |  | UK |  |
| `created_by_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id |  |
| `expires_at` | timestamptz | no |  |  |  |
| `allowed_cidrs` | cidr[] | no | '{}' |  |  |
| `include_restricted` | boolean | no | false |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `last_used_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (role_name)
- **tenant composite FK**: (workspace_id, created_by_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, revoked_by_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at desc |  |  |  |
|  | expires_at | revoked_at is null |  |  |

- RLS: **tenant** - RLS standard
- Events: `bi_credential.created`
- Diagram: [Dashboards](../er/04-planning-views-content-dashboards.md)

### `daily_issue_stats`

domain `planning-views-content` · scope **tenant** · tags: `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#121-daily_issue_stats-l0-full-grain) (line 1810, section 12.1)

**Purpose.** **Tier:** launch

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `stat_date` | date | no |  | PK | workspace-timezone date |
| `team_id` | uuid | no |  | PK | real id |
| `project_id` | uuid | no |  | PK | primary assignee; NIL = none |
| `assignee_id` | uuid | no |  | PK | primary assignee; NIL = none |
| `issue_type_id` | uuid | no |  | PK |  |
| `priority` | smallint | no |  | PK | 0..4 |
| `status_id` | uuid | no |  | PK |  |
| `security_level_id` | uuid | no |  | PK | `issues.security_level_id` (02) at event/recompute time, NIL = unrestricted; a level change moves the issue's stock and flow rows to the new level: both dates are marked dirty by `issue.security_leve… |
| `status_category` | text | no |  |  | denormalised, check list above |
| `stock_count` | int | no |  |  | issues in this combination at END of day (open and closed; closed ones in `completed/canceled` categories age out of stock after 90 days, see 12.8) |
| `stock_estimate` | numeric(14,2) | no |  |  | sum of estimate points |
| `created_count` | int | no |  |  | flow events that day, attributed to the dimensions at event time |
| `started_count` | int | no |  |  | flow events that day, attributed to the dimensions at event time |
| `completed_count` | int | no |  |  | flow events that day, attributed to the dimensions at event time |
| `canceled_count` | int | no |  |  | flow events that day, attributed to the dimensions at event time |
| `reopened_count` | int | no |  |  | flow events that day, attributed to the dimensions at event time |
| `completed_estimate` | numeric(14,2) | no |  |  |  |
| `lead_time_sum_s` | bigint | no |  |  | summed over `completed_count` (created-&gt;completed, started-&gt;completed) |
| `cycle_time_sum_s` | bigint | no |  |  | summed over `completed_count` (created-&gt;completed, started-&gt;completed) |
| `lead_time_hist` | int[] | no |  |  | counts per log2 bucket of hours (&lt;1h, &lt;2h, ... &gt;=16384h); additive; percentile estimates by interpolation |
| `cycle_time_hist` | int[] | no |  |  | counts per log2 bucket of hours (&lt;1h, &lt;2h, ... &gt;=16384h); additive; percentile estimates by interpolation |
| `computed_at` | timestamptz | no |  |  |  |

- **PK** (documented): `workspace_id`, `stat_date`, `team_id`, `project_id`, `assignee_id`, `issue_type_id`, `priority`, `status_id`, `security_level_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, stat_date |  |  | team trend (most widgets) |
|  | workspace_id, project_id, stat_date | project_id &lt;&gt; NIL |  | project widgets |
|  | workspace_id, assignee_id, stat_date | assignee_id &lt;&gt; NIL |  | workload |

- RLS: **tenant**
- Partitioning: range-partitioned by `stat_date` (partition key in PK)
- Partitioning: partition key in PK)
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `daily_issue_stats_team`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#122-daily_issue_stats_team-l1-coarse) (line 1835, section 12.2)

**Purpose.** **Columns of `daily_issue_stats_team`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2); workspace-timezone day |
| `team_id` | uuid | no |  | PK | PK (part 3) |
| `issue_type_id` | uuid | no |  | PK | PK (part 4) |
| `priority` | smallint | no |  | PK | PK (part 5); 0..4 |
| `status_category` | text | no |  | PK | PK (part 6) |
| `security_level_id` | uuid | no |  | PK | PK (part 7); NIL = unrestricted (S1) |
| `stock_count` | int | no | 0 |  | measures: same definitions as `daily_issue_stats` (12.1); (defaults assumed) |
| `stock_estimate` | numeric(14,2) | no | 0 |  |  |
| `created_count` | int | no | 0 |  |  |
| `started_count` | int | no | 0 |  |  |
| `completed_count` | int | no | 0 |  |  |
| `canceled_count` | int | no | 0 |  |  |
| `reopened_count` | int | no | 0 |  |  |
| `completed_estimate` | numeric(14,2) | no | 0 |  |  |
| `lead_time_sum_s` | bigint | no | 0 |  |  |
| `cycle_time_sum_s` | bigint | no | 0 |  |  |
| `lead_time_hist` | int[] | no |  |  | log2 hour buckets, additive |
| `cycle_time_hist` | int[] | no |  |  | log2 hour buckets, additive |
| `computed_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `stat_date`, `team_id`, `issue_type_id`, `priority`, `status_category`, `security_level_id`

- RLS: **tenant-custom** - RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `daily_issue_stats_by_label`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#123-daily_issue_stats_by_label) (line 1870, section 12.3)

**Purpose.** **Columns of `daily_issue_stats_by_label`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2) |
| `team_id` | uuid | no |  | PK | PK (part 3) |
| `label_id` | uuid | no |  | PK | PK (part 4); an issue with k labels counts in k rows, never summed across labels |
| `status_category` | text | no |  | PK | PK (part 5) |
| `priority` | smallint | no |  | PK | PK (part 6) |
| `security_level_id` | uuid | no |  | PK | PK (part 7); NIL = unrestricted |
| `stock_count` | int | no | 0 |  | (defaults assumed) |
| `created_count` | int | no | 0 |  |  |
| `completed_count` | int | no | 0 |  |  |
| `canceled_count` | int | no | 0 |  |  |
| `computed_at` | timestamptz | no | now() |  | (assumed) |

- **PK** (documented): `workspace_id`, `stat_date`, `team_id`, `label_id`, `status_category`, `priority`, `security_level_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, label_id, stat_date |  |  | label trend widgets |

- RLS: **tenant-custom** - RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `daily_issue_stats_by_customer`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#124-daily_issue_stats_by_customer) (line 1899, section 12.4)

**Purpose.** **Columns of `daily_issue_stats_by_customer`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2) |
| `customer_id` | uuid | no |  | PK | PK (part 3) |
| `team_id` | uuid | no |  | PK | PK (part 4) |
| `status_category` | text | no |  | PK | PK (part 5) |
| `priority` | smallint | no |  | PK | PK (part 6) |
| `security_level_id` | uuid | no |  | PK | PK (part 7); NIL = unrestricted |
| `stock_count` | int | no | 0 |  | (defaults assumed) |
| `created_count` | int | no | 0 |  |  |
| `completed_count` | int | no | 0 |  |  |
| `canceled_count` | int | no | 0 |  |  |
| `reopened_count` | int | no | 0 |  |  |
| `lead_time_sum_s` | bigint | no | 0 |  |  |
| `lead_time_hist` | int[] | no |  |  | 16 log2 hour buckets (`int[16]`), additive |
| `computed_at` | timestamptz | no | now() |  | (assumed) |

- **PK** (documented): `workspace_id`, `stat_date`, `customer_id`, `team_id`, `status_category`, `priority`, `security_level_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, customer_id, stat_date |  |  | per-customer trend |

- RLS: **tenant-custom** - RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `sla_stats_daily`

domain `planning-views-content` · scope **tenant** · tags: `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#125-sla_stats_daily-sla-rollup-owned-here-s1) (line 1931, section 12.5)

**Purpose.** Owned by this domain (rollup family, single writer `draqen_rollup`). 05 owns no SLA rollup table: it supplies only the source rows and events listed under "Sources". Monthly range-partitioned by `stat_date`; the partition key is in the PK. Grain: one row per day and dimension combination; the unit counted is the **timer** (one `issue_sla` row = one metric of one issue).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | tenant key |
| `stat_date` | date | no |  | PK | workspace-timezone date (`workspace_regional.timezone`, 03; same rule as the other rollups, so the earlier "UTC days" hint and D-plan-10 are gone) |
| `metric` | text | no |  | PK | check in (`first_response`,`resolution`,`triage`) (= `issue_sla.metric`, 05 4.12; the event payload calls it `kind`) |
| `team_id` | uuid | no |  | PK | `issues.team_id` (02) at recompute time; real id |
| `policy_id` | uuid | no |  | PK | `issue_sla.policy_id` (05, frozen when the timer was resolved or rebased) |
| `priority` | smallint | no |  | PK | `issues.priority` (0..4) at recompute time |
| `customer_id` | uuid | no |  | PK | `issues.customer_id` (02, S6: the customer organisation the ticket belongs to); NIL = none |
| `security_level_id` | uuid | no |  | PK | `issues.security_level_id` (02) at recompute time; NIL = unrestricted (S1, P04.1). `issue.security_level_changed` is added to the dimension-change dirty markers |
| `assignee_id` | uuid | no |  | PK | `issues.assignee_id` (02, primary assignee mirror); NIL = none |
| `started_count` | int | no |  |  | timers with `issue_sla.started_at` on this date |
| `met_count` | int | no |  |  | timers in `state='met'` with `stopped_at` on this date. "Responded" = `met_count` where `metric='first_response'`; "resolved" = `met_count` where `metric='resolution'`; `triage` is the same for triage |
| `met_late_count` | int | no |  |  | subset of `met_count` that also has `breached_at is not null` (stopped after breaching) |
| `breached_count` | int | no |  |  | timers whose `breached_at` (the true breach instant, 05) is on this date, whether still open or stopped later |
| `at_risk_count` | int | no |  |  | distinct timers that got an `issue_sla.at_risk` event on this date (read from `issue_events`, see Sources) |
| `stopped_count` | int | no |  |  | timers in `state='stopped'` (override, canceled, deleted, policy detached) with `stopped_at` on this date; not part of compliance |
| `elapsed_sum_s` | bigint | no |  |  | over the timers counted in `met_count`: `sum(elapsed_s)`, `sum(target_s + extension_s)`, `sum(paused_total_s)` |
| `target_sum_s` | bigint | no |  |  | over the timers counted in `met_count`: `sum(elapsed_s)`, `sum(target_s + extension_s)`, `sum(paused_total_s)` |
| `paused_sum_s` | bigint | no |  |  | over the timers counted in `met_count`: `sum(elapsed_s)`, `sum(target_s + extension_s)`, `sum(paused_total_s)` |
| `elapsed_hist` | int[] | no |  |  | histogram of `elapsed_s` of the `met_count` timers, half-octave buckets of minutes: bucket 0 = under 1 min, bucket i (1..30) = `[2^((i-1)/2), 2^(i/2))` min, bucket 31 = 2^15 min (about 22 days) and a… |
| `computed_at` | timestamptz | no |  |  |  |

- **PK** (documented): `workspace_id`, `stat_date`, `metric`, `team_id`, `policy_id`, `priority`, `customer_id`, `assignee_id`, `security_level_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, stat_date |  |  | SLA widget filtered by team (most widgets) |
|  | workspace_id, policy_id, stat_date |  |  | per-policy compliance |
|  | workspace_id, customer_id, stat_date | customer_id &lt;&gt; NIL |  | customer dashboard SLA tile |
|  | workspace_id, assignee_id, stat_date | assignee_id &lt;&gt; NIL |  | agent compliance table |
|  | workspace_id, team_id, created_at |  |  | ). `issue_sla.*` events are stored there (05 4.12 "store IE"), so no extra table is needed for the at-risk in… |

- RLS: **tenant** - RLS standard (`tenant_isolation` for `draqen_app` read; writes only by `draqen_rollup`; `REVOKE INSERT, UPDATE, DELETE ... FROM draqen_app`)
- Partitioning: range-partitioned by `stat_date`; the partition key is in the PK. Grain: one row per day and dimension combination; the unit counted is the **timer** (one `issue_sla` row = one metric of one issue)
- Partitioning: partition key is in the PK. Grain: one row per day and dimension combination; the unit counted is the **timer** (one `issue_sla` row = one metric of one issue)
- Retention: key `analytics.rollups` (800 days; 06's `sla_stats` retention entry is the same policy under this key), monthly partition drop by `planning.manage_partitions`
- Events: `issue_sla.set`, `issue_sla.met`, `issue_sla.breached`, `issue_sla.at_risk`, `issue_sla.stopped`, `issue_sla.due_changed`, `issue.deleted`, `issue.restored`, `issue.moved`, `issue.priority_changed`, `issue.customer_changed`, `issue.primary_assignee_changed`, `issue.security_level_changed`, `rollup.recomputed` ...
- Permission atoms: `analytics.query`, `sla.report.read`, `analytics.rebuild`, `bi.access.manage`
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `daily_time_stats`

domain `planning-views-content` · scope **tenant** · tags: `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#126-daily_time_stats-time-rollups) (line 1982, section 12.6)

**Purpose.** **Columns of `daily_time_stats`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2); = `worklogs.started_on` |
| `user_id` | uuid | no |  | PK | PK (part 3) |
| `team_id` | uuid | no |  | PK | PK (part 4) |
| `project_id` | uuid | no |  | PK | PK (part 5); NIL = none |
| `issue_type_id` | uuid | no |  | PK | PK (part 6) |
| `customer_id` | uuid | no |  | PK | PK (part 7); NIL = none |
| `is_billable` | boolean | no |  | PK | PK (part 8) |
| `security_level_id` | uuid | no |  | PK | PK (part 9); level of the issue the worklog belongs to; NIL = unrestricted (S1) |
| `logged_s` | bigint | no |  |  | sum(seconds) |
| `entry_count` | int | no |  |  |  |
| `estimate_s` | bigint | yes |  |  | remaining/original deltas are not rolled up |
| `computed_at` | timestamptz | no | now() |  | (assumed) |

- **PK** (documented): `workspace_id`, `stat_date`, `user_id`, `team_id`, `project_id`, `issue_type_id`, `customer_id`, `is_billable`, `security_level_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id, stat_date |  |  | team time report |
|  | workspace_id, project_id, stat_date | project_id &lt;&gt; NIL |  |  |
|  | workspace_id, user_id, stat_date |  |  | timesheet |

- RLS: **tenant**
- Partitioning: range-partitioned by `stat_date`
- Partitioning: Range-partitioned monthly on `stat_date` (partition key is part of the PK)
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `analytics_watermarks`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#127-analytics_watermarks) (line 2012, section 12.7)

**Purpose.** **Columns of `analytics_watermarks`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `rollup` | text | no |  | PK | PK (part 2); one of `daily_issue_stats`, `daily_issue_stats_team`, `..._by_label`, `..._by_customer`, `daily_issue_level_counts`, `daily_time_stats`, `sla_stats_daily`, `cycle_snapshots`, `project_sn… |
| `last_sync_id` | bigint | no | 0 |  | highest `workspace_sync.last_sync_id` whose outbox rows this rollup has consumed |
| `last_event_at` | timestamptz | yes |  |  |  |
| `dirty` | jsonb | no | '[]' |  | `{date, dims}` keys awaiting recompute; capped 5000 then collapsed to `{date}` (full recompute) |
| `last_run_at` | timestamptz | yes |  |  | (nullability assumed) |
| `last_ok_at` | timestamptz | yes |  |  | (nullability assumed) |
| `status` | text | no | 'idle' |  | CHECK in (`idle`,`running`,`error`) |
| `error` | text | yes |  |  |  |

- **PK** (documented): `workspace_id`, `rollup`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | status, last_run_at | status &lt;&gt; 'idle' |  | ops |

- RLS: **tenant**
- JSONB columns: `dirty`
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `analytics_cache`

domain `planning-views-content` · scope **tenant** · tags: `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#129-analytics_cache-and-the-analytics-interface-contract) (line 2055, section 12.9)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `key_hash` | bytea | no |  | PK | PK (part 2); sha256 of canonical JSON of `{spec, global_filters, visibility_hash}` |
| `visibility_hash` | bytea | no |  |  | hash of the viewer's compiled predicate set (S1: Override, sorted FullLevels, sorted MixedLevels, `security.show_hidden_counts`) |
| `result` | jsonb | no |  |  |  |
| `as_of` | timestamptz | no |  |  |  |
| `computed_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no |  |  | = widget `cache_ttl_s` |
| `hit_count` | int | no | 0 |  |  |

- **PK** (documented): `workspace_id`, `key_hash`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  | for purge (every 5 min). Entry TTL = widget `cache_ttl_s` (default 60 s; TV mode 30 s). It may be truncated a… |

- RLS: **tenant**
- Events: `rollup.recomputed`, `rollup.failed`
- Permission atoms: `analytics.query`, `dashboard.read`, `analytics.rebuild`, `bi.access.manage`
- JSONB columns: `result`
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `daily_issue_level_counts`

domain `planning-views-content` · scope **tenant** · tags: `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1210-security-levels-in-analytics-daily_issue_level_counts-sql-strategy-and-result-envelope-s1-p041) (line 2110, section 12.10)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2) |
| `security_level_id` | uuid | no |  | PK | PK (part 3); CHECK &lt;&gt; NIL (only restricted issues are stored) |
| `team_id` | uuid | no |  | PK | PK (part 4) |
| `issue_type_id` | uuid | no |  | PK | PK (part 5) |
| `priority` | smallint | no |  | PK | PK (part 6) |
| `status_category` | text | no |  | PK | PK (part 7) |
| `stock_count` | int | no | 0 |  | measures as `daily_issue_stats` (12.1); (defaults assumed) |
| `stock_estimate` | numeric(14,2) | no | 0 |  |  |
| `created_count` | int | no | 0 |  |  |
| `completed_count` | int | no | 0 |  |  |
| `canceled_count` | int | no | 0 |  |  |
| `reopened_count` | int | no | 0 |  |  |

- **PK** (documented): `workspace_id`, `stat_date`, `security_level_id`, `team_id`, `issue_type_id`, `priority`, `status_category`
- **CHECK** `security_level_id &lt;&gt; NIL`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, security_level_id, stat_date |  |  | (level admin pages, member change impact) |

- RLS: **tenant** - RLS standard, writes only `draqen_rollup`
- Partitioning: range-partitioned by `stat_date`
- Partitioning: Range-partitioned monthly on `stat_date`
- Retention: key `analytics.rollups` (800 days)
- Diagram: [Analytics rollups](../er/04-planning-views-content-analytics.md)

### `documents`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#131-documents) (line 2201, section 13.1)

**Purpose.** team/project/workspace docs, tree of pages.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `scope_type` | text | no |  |  | check in (`workspace`,`team`,`project`,`cycle`,`customer`); `cycle` = review notes, `customer` = customer-org notes (visible to staff only in v1) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | FKs to `teams` (01), `projects`, `cycles` (this file), `customers` (05); exactly one is set according to `scope_type` (check); `workspace` =&gt; all null |
| `project_id` | uuid | yes |  | FK -&gt; `projects`.id | FKs to `teams` (01), `projects`, `cycles` (this file), `customers` (05); exactly one is set according to `scope_type` (check); `workspace` =&gt; all null |
| `cycle_id` | uuid | yes |  | FK -&gt; `cycles`.id, UK | FKs to `teams` (01), `projects`, `cycles` (this file), `customers` (05); exactly one is set according to `scope_type` (check); `workspace` =&gt; all null |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | FKs to `teams` (01), `projects`, `cycles` (this file), `customers` (05); exactly one is set according to `scope_type` (check); `workspace` =&gt; all null |
| `parent_id` | uuid | yes |  | FK -&gt; `documents`.id | FK documents (tree); same scope as parent (trigger); depth &lt;= 8 (service) |
| `title` | text | no |  |  | &lt;= 200 |
| `icon` | text | yes |  |  |  |
| `sort_key` | text | no |  |  | order among siblings |
| `content_json` | jsonb | yes |  |  | latest compacted ProseMirror doc, ADR-007 `{schema:1, doc:{...}}`; null until first compaction for a new doc |
| `content_text` | text | yes |  |  | derived by the compactor |
| `content_seq` | bigint | no |  |  | `doc_updates.seq` the content was derived at |
| `last_seq` | bigint | no |  |  | last allocated update seq (allocation: `UPDATE documents SET last_seq = last_seq + $n WHERE id=$1 RETURNING last_seq`, row lock serialises &lt;= 25 editors; writes are batched client-side every 200 ms) |
| `snapshot_seq` | bigint | no |  |  | seq of the newest row in `doc_snapshots` |
| `collab_state` | text | no |  |  | check in (`idle`,`active`,`compacting`,`locked`); `locked` = read-only (admin/legal) |
| `status` | text | no |  |  | check in (`active`,`template_instance`) (reserved; templates are in `document_templates`) |
| `visibility` | text | no |  |  | check in (`internal`) (P04.2, D-plan-5: documents are internal only in v1; the column is kept for forward compatibility and `customer_shared` is rejected by the check; no customer share target exists… |
| `last_edited_by_id` | uuid | yes |  | FK -&gt; `users`.id | FK users |
| `last_edited_at` | timestamptz | yes |  |  |  |
| `is_folder` | bool | no |  |  | folder node of the tree (no content; F12 R-F12-12, RULE-6); folders have empty `content_*` and cannot receive collab connections |
| `edit_lock_holder` | uuid | yes |  | FK -&gt; `users`.id | FK users (17c); fallback single-editor lock, used only when `docs.collab.mode='lock'` (F12 R-F12-2) |
| `edit_lock_until` | timestamptz | yes |  |  | lock expiry (heartbeat extended) |
| `edit_lock_conn` | text | yes |  |  | connection or session id holding the lock |
| `edit_lock_since` | timestamptz | yes |  |  | when the current holder acquired (banner "editing since 14:02"); F12 R-F12-13 |
| `edit_lock_epoch` | int | no |  |  | fencing token, +1 whenever the holder changes; every content `PUT`, draft `PUT` and heartbeat carries it (`409 lock_lost` on mismatch) |
| `edit_lock_idle_since` | timestamptz | yes |  |  | set when the holder reports `idle`, cleared by input; idle release after `docs.lock.idle_release_s` |
| `edit_lock_last_beat_at` | timestamptz | yes |  |  | last heartbeat of the holder connection (S2b: same-user reacquire after 1.2 x `docs.lock.heartbeat_s`); written by heartbeat only, see trigger note |
| `content_version` | bigint | no |  |  | bumped only by content writes (lock-mode `PUT`, restore, compaction); optimistic-concurrency token (`409 version_conflict`) |
| `content_mode` | text | no |  |  | check in (`lock`,`yjs`): which store is canonical now |
| `mode_handover` | text | yes |  |  | check in (`to_yjs`,`to_lock`); non-null blocks both writers (`409 mode_switching`) |
| `word_count` | int | no |  |  |  |
| `search` | tsvector | ? |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |
| `origin` | text | no | 'native' |  | macro [origin] |
| `origin_source` | text | yes |  |  | macro [origin] |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | macro [origin] |

- **PK** (documented): `id`
- **Unique** (workspace_id, parent_id, lower(title)) WHERE deleted_at is null and parent_id is not null
- **Unique** (cycle_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, cycle_id) -> `cycles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, parent_id) -> `documents`(workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (last_edited_by_id) -> `users`(id)
- **FK**: (edit_lock_holder) -> `users`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)
- **CHECK** `parent_id &lt;&gt; id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope_type, project_id, parent_id, sort_key, id | deleted_at is null |  | project Documents tab tree (load all children of one parent, keyset by `sort_key,id`); same for `team_id`, `c… |
| UNIQUE | cycle_id |  |  | partial where scope `cycle` = one review note per cycle) |
|  | workspace_id, parent_id, sort_key, id | deleted_at is null |  | sidebar Docs tree expand |
|  | workspace_id, updated_at desc, id desc | deleted_at is null |  | recents and sync; GIN `search`; trigram on `title` (command menu `d` prefix) |
| ix_documents_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_documents_import_job_id | workspace_id, import_job_id | import_job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_jobs) |
| ix_documents_project_id | workspace_id, project_id | project_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (projects) |
| ix_documents_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant** - RLS standard
- Retention: soft delete 30 d purge (cascades to versions, updates, snapshots, comments)
- soft delete 30 d purge (cascades to versions, updates, snapshots, comments)
- Events: `document.created`, `document.updated`, `document.moved`, `document.content_saved`, `document.version_restored`, `document.deleted`, `document.restored`, `document.locked`, `document.unlocked`
- Permission atoms: `doc.read`, `doc.create`, `doc.edit`, `doc.delete`, `doc.comment`, `doc.history.restore`, `doc.template.manage`, `doc.lock`, `doc.share_link.manage`, `cycle.review.edit`, `docs.collab.max_editors`
- JSONB columns: `content_json`
- Referenced by (12): `collab_chunks`, `collab_connections`, `cycles`, `doc_drafts`, `doc_edit_requests`, `doc_rooms`, `doc_snapshots`, `doc_updates`, `document_comments`, `document_links`, `document_versions`, `documents`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `document_versions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#132-document_versions) (line 2244, section 13.2)

**Purpose.** **Columns of `document_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `version_no` | int | no |  |  |  |
| `title` | text | yes |  |  |  |
| `content_json` | jsonb | no |  |  |  |
| `content_text` | text | no |  |  |  |
| `ydoc_seq` | bigint | no |  |  |  |
| `reason` | text | no |  |  | CHECK in (`auto`,`manual`,`restore`,`publish`,`template_apply`) |
| `label` | text | yes |  |  |  |
| `authors` | uuid[] | no | '{}' |  | editors since the previous version (user references, 17c) |
| `size_bytes` | int | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `document_id` | uuid | no |  | FK -&gt; `documents`.id | FK documents, ON DELETE CASCADE |

- **PK** (documented): `id`
- **Unique** (document_id, version_no)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | document_id, version_no |  |  |  |
|  | workspace_id, document_id, created_at desc, id desc |  |  | history list keyset |

- RLS: **tenant**
- Retention: thin out: keep all for 7 d, daily for 90 d, then monthly; named versions never thinned; purge with document
- Events: `document.version_created`
- Permission atoms: `doc.read`, `doc.history.restore`
- JSONB columns: `content_json`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `document_comments`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#133-document_comments) (line 2277, section 13.3)

**Purpose.** **Columns of `document_comments`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `document_id` | uuid | no |  | FK -&gt; `documents`.id | FK documents, ON DELETE CASCADE |
| `parent_id` | uuid | yes |  | FK -&gt; `document_comments`.id |  |
| `author_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | user reference (17c) |
| `body_json` | jsonb | no |  |  |  |
| `body_text` | text | no |  |  |  |
| `anchor` | jsonb | yes |  |  |  |
| `quoted_text` | text | yes |  |  |  |
| `resolved_at` | timestamptz | yes |  |  |  |
| `resolved_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id |  |
| `edited_at` | timestamptz | yes |  |  |  |
| `is_orphaned` | boolean | no | false |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)
- **tenant composite FK**: (workspace_id, parent_id) -> `document_comments`(workspace_id, id)
- **tenant composite FK**: (workspace_id, author_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, resolved_by_id) -> `workspace_members`(workspace_id, user_id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, document_id, created_at, id | deleted_at is null |  | comment panel |
|  | workspace_id, document_id | resolved_at is null and deleted_at is null and anchor is not null |  | open inline threads |
|  | workspace_id, author_id, created_at desc |  |  | Mentions go to the generic `mentions` table (02) with `entity_type='document_comment'` (R20). This table stay… |
| ix_document_comments_parent_id | workspace_id, parent_id | parent_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (document_comments) |

- RLS: **tenant**
- Permission atoms: `doc.comment`, `doc.comment.moderate`
- JSONB columns: `body_json`, `anchor`
- Referenced by (1): `document_comments`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `document_templates`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#134-document_templates) (line 2319, section 13.4)

**Purpose.** **Columns of `document_templates`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `key` | text | yes |  |  |  |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `scope_type` | text | no | 'workspace' |  | check in ('workspace','team','project') |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id |  |
| `content_json` | jsonb | no |  |  |  |
| `suggested_title` | text | yes |  |  |  |
| `is_system` | boolean | no | false |  |  |
| `sort_key` | text | no |  |  | collate "C" |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |
| `created_by_type` | text | no | 'user' |  | standard column |
| `created_by_id` | uuid | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, key) WHERE key is not null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope_type, team_id, sort_key |  |  | Template placeholders v1: `{{date}}`, `{{author}}`, `{{cycle.name}}`, `{{project.name}}` replaced on apply (s… |
| ix_document_templates_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `doc_template.created`, `doc_template.updated`, `doc_template.deleted`
- Permission atoms: `doc.template.manage`
- JSONB columns: `content_json`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `document_links`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#135-document_links) (line 2356, section 13.5)

**Purpose.** **Columns of `document_links`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (assumed: surrogate added, see note) |
| `workspace_id` | uuid | no |  |  |  |
| `target_type` | text | no |  |  | CHECK in (`issue`,`project`,`document`,`view`,`dashboard`,`customer`,`user`,`kb_article`,`url`); `view` = `saved_views` |
| `target_id` | uuid | yes |  |  | NULL for `url` |
| `url` | text | yes |  |  |  |
| `link_kind` | text | no |  |  | CHECK in (`mention`,`issue_ref`,`embed`,`link`) |
| `created_at` | timestamptz | no | now() |  |  |
| `document_id` | uuid | no |  | FK -&gt; `documents`.id | FK documents, ON DELETE CASCADE |

- **PK** (documented): `id`
- **Unique** (document_id, md5(url)) WHERE target_type='url'
- **Unique** (workspace_id, id)
- **Unique** (document_id, target_type, target_id, link_kind) WHERE target_type &lt;&gt; 'url'
- **Unique** (document_id, md5(url)) WHERE target_type = 'url'
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)
- **Polymorphic ref**: (`target_type`, `target_id`) -> `issues`, `projects`, `documents`, `dashboards`, `customers`, `users`, `kb_articles`, `saved_views`
- **CHECK** `target_type='url'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, target_type, target_id |  |  | backlinks ("Documents" section on issue/project), issue live status chips |
|  | workspace_id, document_id |  |  | Events none (derived). `target_type='view'` means `saved_views` (catalogue spelling). Embeds of views/dashboa… |

- RLS: **tenant**
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `doc_updates`

domain `planning-views-content` · scope **tenant** · tags: `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#136-doc_updates-yjs-update-log) (line 2387, section 13.6)

**Purpose.** Monthly range-partitioned by `created_at` from day one (convention).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `created_at` | timestamptz | no |  | PK | partition key |
| `workspace_id` | uuid | no |  |  |  |
| `document_id` | uuid | no |  | FK -&gt; `documents`.id | FK documents (composite; partitioned FK allowed PG16) |
| `seq` | bigint | no |  |  | allocated from `documents.last_seq` |
| `update` | bytea | no |  |  | Yjs v1 binary update, &lt;= 256 KB (larger client updates are chunked by the protocol) |
| `client_id` | text | yes |  |  | collab connection id / Yjs clientID |
| `user_id` | uuid | yes |  |  | author; null for server/import |
| `origin` | text | no |  |  | check in (`client`,`server`,`restore`,`import`,`template`) |
| `size_bytes` | int | no |  |  |  |

- **PK** (documented): `created_at`, `id`
- **Unique** (document_id, seq, created_at)
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, document_id, seq |  |  | room join (replay updates after `snapshot_seq`), compaction |
|  | created_at |  |  | implicit by partition for retention |

- RLS: **tenant** - RLS standard
- Partitioning: range-partitioned by `created_at` from day one (convention)
- Partitioning: partition key must be in unique indexes) plus logical uniqueness `(document_id, seq)` enforced by the allocator
- Retention: rows with `seq &lt;= snapshot_seq` are deleted by the compactor 24 h after the snapshot (grace for late joiners/restore); empty monthly partitions are detached and dropped by the partition job; hard cap 100k updates per doc between…
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `doc_snapshots`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#137-doc_snapshots-compaction) (line 2406, section 13.7)

**Purpose.** **Columns of `doc_snapshots`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `document_id` | uuid | no |  | PK, FK -&gt; `documents`.id | PK (part 1); FK documents, ON DELETE CASCADE |
| `seq` | bigint | no |  | PK | PK (part 2); the state covers all updates &lt;= seq |
| `state` | bytea | no |  |  |  |
| `state_vector` | bytea | no |  |  |  |
| `size_bytes` | int | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `created_by_type` | text | no | 'system' |  | polymorphic actor kind (S9 vocabulary); the compactor is `system` (was `created_by text default 'compactor'`) |
| `created_by_id` | uuid | yes |  |  | null for `system` |

- **PK** (documented): `document_id`, `seq`
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

- RLS: **tenant**
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `doc_rooms`

domain `planning-views-content` · scope **tenant** · tags: `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#138-doc_rooms) (line 2430, section 13.8)

**Purpose.** **Columns of `doc_rooms`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant key |
| `document_id` | uuid | no |  | PK, FK -&gt; `documents`.id | PK; FK documents, ON DELETE CASCADE |
| `connection_count` | int | no | 0 |  |  |
| `editor_count` | int | no | 0 |  |  |
| `max_editors` | int | no | 25 |  |  |
| `opened_at` | timestamptz | no | now() |  |  |
| `last_activity_at` | timestamptz | no | now() |  |  |
| `state` | text | no | 'open' |  | CHECK in (`open`,`idle`,`compacting`) |
| `lease_owner` | text | yes |  |  |  |
| `lease_until` | timestamptz | yes |  |  |  |
| `last_seq_seen` | bigint | no | 0 |  | sweeper heuristic (F12 R-F12-6) |

- **PK** (documented): `document_id`
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | state, last_activity_at | connection_count = 0 |  | idle sweeper (replaces the unfiltered form) (`FOR UPDATE SKIP LOCKED`) |
|  | workspace_id |  |  | UNLOGGED not used (leases must survive restart); rows deleted after compaction when no connections |

- RLS: **tenant** - RLS standard (the sweeper uses a job role with `app.workspace_id` set per batch).
- Referenced by (1): `collab_connections`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `collab_connections`

domain `planning-views-content` · scope **tenant** · tags: `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#139-collab_connections-unlogged-and-presence) (line 2461, section 13.9)

**Purpose.** **Columns of `collab_connections`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant key |
| `connection_id` | text | no |  | PK | PK; API Gateway id or `node:&lt;uuid&gt;` |
| `document_id` | uuid | no |  | FK -&gt; `documents`.id | FK documents, ON DELETE CASCADE |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | FK users |
| `member_type` | text | no |  |  |  |
| `can_edit` | boolean | no |  |  |  |
| `display_name` | text | no |  |  | presence identity, copied at connect |
| `color` | text | no |  |  | presence identity |
| `endpoint` | text | no |  |  | management API URL or node id (container mode) |
| `connected_at` | timestamptz | no | now() |  | (default assumed) |
| `last_seen_at` | timestamptz | no | now() |  |  |
| `perm_checked_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no |  |  | &lt;= connected_at + 2 h (API Gateway hard limit) |

- **PK** (documented): `connection_id`
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id) ON DELETE CASCADE
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, document_id |  |  | fan-out `SELECT connection_id, endpoint ...` |
|  | expires_at |  |  | stale sweeper |
|  | workspace_id, user_id |  |  | revoke all on user disable. **Presence**: awareness (cursor, selection, typing) is ephemeral and NEVER stored… |

- RLS: **tenant** - RLS standard
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `collab_tickets_used`

domain `planning-views-content` · scope **tenant** · tags: `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1310-collab_tickets_used-unlogged-f12-r-f12-3) (line 2508, section 13.10)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `jti` | text | no |  | PK | PK; random 128-bit JWT id |
| `expires_at` | timestamptz | no |  |  |  |

- **PK** (documented): `jti`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  | Never exported or synced |

- RLS: **none** - RLS (the JWT id is a random 128-bit value; table is reachable only by the `collab` function role)
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `collab_chunks`

domain `planning-views-content` · scope **tenant** · tags: `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1311-collab_chunks-unlogged-f12-r-f12-4) (line 2526, section 13.11)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `document_id` | uuid | no |  | PK, FK -&gt; `documents`.id | PK (part 1); composite FK documents ON DELETE CASCADE |
| `msg_id` | text | no |  | PK | PK (part 2) |
| `idx` | smallint | no |  | PK | PK (part 3) |
| `total` | smallint | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | ephemeral user reference (17c: H) |
| `data` | bytea | no |  |  |  |
| `expires_at` | timestamptz | no |  |  | now + 60 s; swept by `doc.sweep_rooms` |

- **PK** (documented): `document_id`, `msg_id`, `idx`
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  |  |
| ix_collab_chunks_user_id | workspace_id, user_id |  |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant** - RLS standard (the request omitted `workspace_id`; added so the standard policy applies)
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `doc_edit_requests`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1312-lock-mode-sweeper-index-and-takeover-requests-doc_edit_requests-f12-r-f12-13-r-f12-14-r-f12-19-spike-s2b) (line 2552, section 13.12)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (assumed: no id in the prose; surrogate added) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `document_id` | uuid | no |  | FK -&gt; `documents`.id | composite FK documents |
| `requester_id` | uuid | no |  | FK -&gt; `workspace_members`.user_id | user reference (17c) |
| `message` | text | yes |  |  | CHECK char_length &lt;= 140 |
| `state` | text | no | 'pending' |  | CHECK in (`pending`,`granted`,`denied`,`expired`,`cancelled`) |
| `created_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no |  |  | = created_at + `docs.lock.request_timeout_s` (default 60 s) |
| `notified_at` | timestamptz | yes |  |  | when the holder's client first received the request |
| `resolved_at` | timestamptz | yes |  |  |  |
| `resolved_by_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | user reference |

- **PK** (documented): `id`
- **Unique** (document_id, requester_id) WHERE state = 'pending'
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)
- **tenant composite FK**: (workspace_id, requester_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, resolved_by_id) -> `workspace_members`(workspace_id, user_id)
- **CHECK** `char_length(message) &lt;= 140`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | document_id, created_at | state = 'pending' |  | (holder bar, FIFO) |
|  | expires_at | state = 'pending' |  | (job `doc.expire_requests`, resolves due requests with `takeover_on_timeout`) |
|  | workspace_id, document_id, state |  |  |  |
| ix_doc_edit_requests_requester_id | workspace_id, requester_id |  |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant** - RLS standard
- Retention: resolved rows 7 days (purged by the daily `doc.purge_drafts` run)
- Events: `document.edit_lock.takeover`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `doc_drafts`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1313-doc_drafts-server-drafts-f12-r-f12-15-s2b-d-1) (line 2587, section 13.13)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `document_id` | uuid | no |  | PK, FK -&gt; `documents`.id | PK (part 1); composite FK documents ON DELETE CASCADE |
| `user_id` | uuid | no |  | PK, FK -&gt; `workspace_members`.user_id | PK (part 2); user reference (17c) |
| `base_content_version` | bigint | no |  |  |  |
| `lock_epoch` | int | yes |  |  |  |
| `seq` | bigint | no | 0 |  |  |
| `encoding` | text | no | 'json' |  | check in ('json','gzip','zstd') |
| `content_json` | jsonb | yes |  |  |  |
| `content_z` | bytea | yes |  |  |  |
| `content_hash` | bytea | no |  |  |  |
| `content_bytes` | int | no |  |  |  |
| `compressed_bytes` | int | no |  |  |  |
| `device` | text | yes |  |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no |  |  |  |

- **PK** (documented): `document_id`, `user_id`
- **Unique** (workspace_id, document_id, user_id)
- **tenant composite FK**: (workspace_id, document_id) -> `documents`(workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **CHECK** `(encoding = 'json') = (content_json is not null)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  | (purge) |
|  | workspace_id, user_id, updated_at desc |  |  | (recovery bar after crash, "my drafts"). `fillfactor 70` (frequent updates, HOT where the indexed columns do … |

- RLS: **tenant** - RLS standard
- JSONB columns: `content_json`
- Referenced by (1): `doc_draft_deltas`
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `doc_draft_deltas`

domain `planning-views-content` · scope **tenant** · tags: `append-only`, `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1314-doc_draft_deltas-f12-r-f12-19-s2b-condition-1) (line 2624, section 13.14)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `document_id` | uuid | no |  | PK, FK -&gt; `doc_drafts`.document_id | PK (part 1) |
| `user_id` | uuid | no |  | PK, FK -&gt; `doc_drafts`.user_id | PK (part 2) |
| `seq` | bigint | no |  | PK | PK (part 3); continues `doc_drafts.seq` |
| `delta` | bytea | no |  |  |  |
| `bytes` | int | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `document_id`, `user_id`, `seq`
- **tenant composite FK**: (workspace_id, document_id, user_id) -> `doc_drafts`(workspace_id, document_id, user_id) ON DELETE CASCADE

- RLS: **tenant** - RLS standard
- Retention: rows disappear at fold or with the draft
- Diagram: [Documents and collaboration](../er/04-planning-views-content-documents.md)

### `kb_sites`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#142-kb_sites) (line 2657, section 14.2)

**Purpose.** **Columns of `kb_sites`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  | UK |  |
| `is_public_enabled` | boolean | no | false |  |  |
| `public_slug` | text | no |  | UK |  |
| `custom_domain` | text | yes |  |  |  |
| `domain_verified_at` | timestamptz | yes |  |  |  |
| `domain_txt_token` | text | yes |  |  |  |
| `domain_check_at` | timestamptz | yes |  |  |  |
| `domain_status` | text | no | 'none' |  | check in ('none','pending','verified','failed') |
| `renderer_state` | jsonb | no | '{}' |  |  |
| `default_language` | text | no | 'en' |  |  |
| `enabled_languages` | text[] | no | '{en}' |  |  |
| `seo` | jsonb | no | '{}' |  |  |
| `content_version` | bigint | no | 0 |  |  |
| `layout` | jsonb | no | '{}' |  |  |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |

- **PK** (documented): `id`
- **Unique** (public_slug)
- **Unique** (lower(custom_domain)) WHERE custom_domain is not null
- **Unique** (workspace_id, id)
- **Unique** (workspace_id)
- **CHECK** `domain_status='verified'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | public_slug |  |  | unique |
| UNIQUE | lower(custom_domain) | custom_domain is not null |  |  |

- RLS: **tenant**
- Events: `kb_site.updated`, `kb_site.published`
- Permission atoms: `kb.public_site.manage`
- JSONB columns: `renderer_state`, `seo`, `layout`
- Referenced by (1): `kb_categories`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_categories`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#143-kb_categories) (line 2693, section 14.3)

**Purpose.** **Columns of `kb_categories`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `parent_id` | uuid | yes |  | FK -&gt; `kb_categories`.id |  |
| `slug` | text | no |  |  |  |
| `language` | text | no |  |  |  |
| `translation_group_id` | uuid | yes |  | FK -&gt; `kb_translation_groups`.id |  |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `icon` | text | yes |  |  |  |
| `audience` | text | no | 'public' |  | check in ('public','customers','internal') |
| `sort_key` | text | no |  |  | collate "C" |
| `article_count` | int | no | 0 |  |  |
| `path` | text | no |  |  |  |
| `depth` | smallint | no | 1 |  | check (depth between 1 and 3) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |
| `version` | int | no | 1 |  | standard column |
| `archived_at` | timestamptz | yes |  |  | standard column |
| `deleted_at` | timestamptz | yes |  |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, translation_group_id) -> `kb_translation_groups`(workspace_id, id)
- **tenant composite FK**: (workspace_id, parent_id) -> `kb_categories`(workspace_id, id)
- **CHECK** `depth between 1 and 3`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, language, audience, parent_id, sort_key, id | deleted_at is null |  | category tree for site and customer shell; unique slug |
| ix_kb_categories_parent_id | workspace_id, parent_id | parent_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_categories) |
| ix_kb_categories_translation_group_id | workspace_id, translation_group_id | translation_group_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_translation_groups) |

- RLS: **tenant**
- Events: `kb_category.created`, `kb_category.updated`, `kb_category.deleted`
- Permission atoms: `kb.category.manage`
- Referenced by (3): `kb_article_versions`, `kb_articles`, `kb_categories`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_translation_groups`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#144-kb_translation_groups) (line 2731, section 14.4)

**Purpose.** **Columns of `kb_translation_groups`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `default_language` | text | no |  |  |  |
| `kind` | text | no |  |  | check in ('article','category') |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (translation_group_id, language)
- **Unique** (workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, kind |  |  | Events none |

- RLS: **tenant**
- Referenced by (2): `kb_articles`, `kb_categories`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_articles`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#145-kb_articles) (line 2755, section 14.5)

**Purpose.** [std] [soft] [ver] [actor]: live (published) head plus pointer to the working draft.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `category_id` | uuid | yes |  | FK -&gt; `kb_categories`.id | FK kb_categories; null = uncategorised (internal only) |
| `translation_group_id` | uuid | no |  | FK -&gt; `kb_translation_groups`.id | FK kb_translation_groups (every article has a group, even alone) |
| `language` | text | no |  |  | BCP-47 e.g. `en`, `pt-BR` |
| `slug` | text | no |  |  | unique per `(workspace_id, language)`; path `/{language}/{category}/{slug}` |
| `audience` | text | no |  |  | check in (`public`,`customers`,`internal`); effective audience must not exceed category audience (service + trigger on publish) |
| `status` | text | no |  |  | check in (`draft`,`in_review`,`published`,`archived`); `published` means a published version exists |
| `title` | text | no |  |  | **published** title (copy of `published_version_id`); drafts live in versions |
| `summary` | text | yes |  |  | &lt;= 300 |
| `body_json` | jsonb | yes |  |  | published body (ADR-007) |
| `body_text` | text | yes |  |  | published derived text |
| `tags` | text[] | no |  |  | GIN |
| `search_config` | regconfig | no |  |  | set from `language` (`english`, `spanish`, ...) |
| `search` | tsvector | ? |  |  |  |
| `published_version_id` | uuid | yes |  | FK -&gt; `kb_article_versions`.id | FK kb_article_versions |
| `draft_version_id` | uuid | yes |  | FK -&gt; `kb_article_versions`.id | FK kb_article_versions |
| `published_at` | timestamptz | yes |  |  |  |
| `scheduled_publish_at` | timestamptz | yes |  |  | job publishes at that time |
| `owner_id` | uuid | yes |  | FK -&gt; `users`.id | FK users (user reference, 17c) |
| `review_due_at` | timestamptz | yes |  |  | default `published_at + kb.review_due_days` |
| `is_machine_translated_draft` | bool | no |  |  | set when draft came from ADR-009 translation, cleared by human review |
| `source_article_id` | uuid | yes |  |  | for translations: the article it was translated from |
| `view_count` | bigint | no |  |  | batched from stats |
| `helpful_yes` | int | no |  |  | batched |
| `helpful_no` | int | no |  |  | batched |
| `etag` | text | no |  |  | md5 of published content, for CDN/304 |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `version` | int | no | 1 |  | macro [ver] |
| `archived_at` | timestamptz | yes |  |  | macro [soft] |
| `deleted_at` | timestamptz | yes |  |  | macro [soft] |
| `created_by_type` | text | no | 'user' |  | macro [actor] |
| `created_by_id` | uuid | yes |  |  | macro [actor] |

- **PK** (documented): `id`
- **Unique** (workspace_id, language, lower(slug)) WHERE deleted_at is null
- **Unique** (translation_group_id, language) WHERE deleted_at is null
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, category_id) -> `kb_categories`(workspace_id, id)
- **tenant composite FK**: (workspace_id, draft_version_id) -> `kb_article_versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, published_version_id) -> `kb_article_versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, translation_group_id) -> `kb_translation_groups`(workspace_id, id)
- **FK**: (owner_id) -> `users`(id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, language, audience, category_id, published_at desc, id desc | status='published' and deleted_at is null |  | category/article lists for site and customer shell |
|  | workspace_id, status, updated_at desc, id desc | deleted_at is null |  | authoring queue (draft/in review) |
|  | workspace_id, owner_id, review_due_at | status='published' |  | review-due list |
|  | workspace_id, review_due_at | status='published' and deleted_at is null |  | workspace-wide review-due scan (F13 R-9) |
|  | workspace_id, scheduled_publish_at | scheduled_publish_at is not null |  | scheduler (predicate widened: a published article can have a scheduled newer draft; F13 R-10) |
|  | workspace_id, helpful_no desc |  |  | gap analysis; GIN `search`; GIN `tags`; trigram `gin_trgm_ops` on `lower(title)` (short queries, typeahead; F… |
|  | translation_group_id |  |  |  |
| ix_kb_articles_category_id | workspace_id, category_id | category_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_categories) |
| ix_kb_articles_draft_version_id | workspace_id, draft_version_id | draft_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_article_versions) |
| ix_kb_articles_published_version_id | workspace_id, published_version_id | published_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_article_versions) |

- RLS: **tenant-custom** - RLS: standard + `public_read` policy for `draqen_public` (14.1)
- Retention: soft delete 90 d; versions kept per `kb_article_versions` policy
- Events: `kb_article.created`, `kb_article.updated`, `kb_article.status_changed`, `kb_article.published`, `kb_article.unpublished`, `kb_article.publish_scheduled`, `kb_article.version_created`, `kb_article.version_restored`, `kb_article.translation_linked`, `kb_article.review_due`, `kb_article.deleted`, `kb_article.inserted_in_reply`
- Permission atoms: `kb.read`, `kb.read.internal`, `kb.author`, `kb.review`, `kb.publish`, `kb.delete`
- JSONB columns: `body_json`
- Referenced by (5): `kb_article_stats_daily`, `kb_article_versions`, `kb_audience_scopes`, `kb_deflections`, `kb_feedback`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_article_versions`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#146-kb_article_versions) (line 2792, section 14.6)

**Purpose.** **Columns of `kb_article_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (assumed: surrogate added; the prose has none and `source_version_id` needs a target) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `article_id` | uuid | no |  | FK -&gt; `kb_articles`.id | FK kb_articles, ON DELETE CASCADE |
| `version_no` | int | no |  |  | unique per article |
| `state` | text | no |  |  | CHECK in (`draft`,`in_review`,`published`,`superseded`) |
| `title` | text | no |  |  | (nullability assumed) |
| `summary` | text | yes |  |  | (nullability assumed) |
| `body_json` | jsonb | no |  |  |  |
| `body_text` | text | no |  |  |  |
| `category_id` | uuid | yes |  | FK -&gt; `kb_categories`.id | FK kb_categories (as proposed) |
| `audience` | text | no |  |  | CHECK in (`public`,`customers`,`internal`) (same list as `kb_articles.audience`) |
| `author_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | user reference |
| `reviewer_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | user reference |
| `review_state` | text | yes |  |  | CHECK in (`requested`,`approved`,`changes_requested`) |
| `review_comment` | text | yes |  |  |  |
| `change_note` | text | yes |  |  |  |
| `machine_translated` | boolean | no | false |  |  |
| `source_version_id` | uuid | yes |  | FK -&gt; `kb_article_versions`.id | F13 R-1: the source article's published version a translation derives from (stale-translation detection); self FK |
| `review_hash` | text | yes |  |  | md5 of title+summary+body at approval |
| `reviewed_human` | boolean | no | false |  | true when a `kb.review` holder approved a machine-translated version (publish gate) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (article_id, version_no)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, source_version_id) -> `versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, article_id) -> `kb_articles`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, category_id) -> `kb_categories`(workspace_id, id)
- **tenant composite FK**: (workspace_id, author_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, reviewer_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, source_version_id) -> `kb_article_versions`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, article_id, version_no desc |  |  | history/restore |
|  | workspace_id, review_state, created_at | review_state='requested' |  | review inbox |
| ix_kb_article_versions_author_id | workspace_id, author_id | author_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |
| ix_kb_article_versions_category_id | workspace_id, category_id | category_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_categories) |
| ix_kb_article_versions_reviewer_id | workspace_id, reviewer_id | reviewer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |
| ix_kb_article_versions_source_version_id | workspace_id, source_version_id | source_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (versions) |

- RLS: **tenant**
- Retention: keep all published versions + last 20 drafts
- Events: `kb_article.version_created`, `kb_article.version_restored`, `kb_article.status_changed`
- Permission atoms: `kb.review`
- JSONB columns: `body_json`
- Referenced by (3): `kb_article_versions`, `kb_articles`, `kb_feedback`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_audience_scopes`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#147-kb_audience_scopes) (line 2838, section 14.7)

**Purpose.** **Columns of `kb_audience_scopes`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `target_type` | text | no |  |  | CHECK in (`article`,`category`) |
| `target_id` | uuid | no |  |  |  |
| `scope_type` | text | no |  |  | CHECK in (`customer`,`tier`) |
| `scope_id` | uuid | no |  |  | polymorphic: `customers(workspace_id,id)` for `customer`, `customer_tiers(workspace_id,id)` for `tier`; enforced by trigger |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (target_type, target_id, scope_type, scope_id)
- **Unique** (workspace_id, id)
- **Polymorphic ref**: (`target_type`, `target_id`) (targets not stated)
- **Polymorphic ref**: (`scope_type`, `scope_id`) -> `customers`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, target_type, target_id |  |  |  |
|  | workspace_id, scope_type, scope_id |  |  |  |

- RLS: **tenant**
- Events: `kb_article.updated`, `kb_category.updated`
- Permission atoms: `kb.publish`, `kb.category.manage`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_feedback`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#148-kb_feedback) (line 2865, section 14.8)

**Purpose.** **Columns of `kb_feedback`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (assumed: surrogate added; the prose has none) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `article_id` | uuid | no |  | FK -&gt; `kb_articles`.id | FK kb_articles, ON DELETE CASCADE |
| `helpful` | boolean | no |  |  |  |
| `comment` | text | yes |  |  | &lt;= 1000, plain text only |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | user reference (17c) |
| `session_hash` | bytea | yes |  |  | daily-rotating HMAC of ip+ua, no raw IP |
| `channel` | text | no |  |  | CHECK in (`public`,`customer`,`agent`) |
| `language` | text | yes |  |  | (nullability assumed) |
| `article_version_id` | uuid | yes |  | FK -&gt; `kb_article_versions`.id | FK kb_article_versions |
| `handled_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (article_id, coalesce(user_id::text, encode(session_…, (created_at::date))
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, article_id) -> `kb_articles`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, article_version_id) -> `kb_article_versions`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, article_id, created_at desc |  |  |  |
|  | workspace_id, helpful, handled_at | helpful=false and comment is not null |  | feedback triage list |
|  | workspace_id, helpful, handled_at | helpful = false AND comment IS NOT NULL |  | feedback triage list |
| ix_kb_feedback_article_version_id | workspace_id, article_version_id | article_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_article_versions) |
| ix_kb_feedback_user_id | workspace_id, user_id | user_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant**
- Retention: 2 years; comment text purged with user on erasure (service)
- Events: `kb_feedback.submitted`
- Permission atoms: `kb.feedback.create`, `kb.feedback.read`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_search_log`

domain `planning-views-content` · scope **tenant** · tags: `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#149-kb_search_log) (line 2900, section 14.9)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (part 2) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `created_at` | timestamptz | no | now() | PK | PK (part 1); partition key (monthly) |
| `query` | text | no |  |  | &lt;= 200, lowercased |
| `normalized_query` | text | no |  |  | stemmed key for grouping |
| `language` | text | yes |  |  | (nullability assumed) |
| `channel` | text | no |  |  | CHECK in (`public`,`customer`,`agent`,`deflection`) |
| `result_count` | int | no |  |  |  |
| `clicked_article_id` | uuid | yes |  |  |  |
| `user_id` | uuid | yes |  |  | user reference (17c) |
| `session_hash` | bytea | yes |  |  |  |

- **PK** (documented): `created_at`, `id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at desc |  |  |  |
|  | workspace_id, normalized_query, created_at | result_count = 0 |  | "no result" gap analysis. Aggregation job writes `kb_daily_stats` |

- RLS: **tenant**
- Partitioning: Monthly partitioned by `created_at`; PK `(created_at, id)`
- Partitioning: partition key is part of the PK); article and user ids may outlive the rows they point at (180 d retention)
- Retention: 180 days (drop partitions)
- Events: `kb_search.logged`
- Permission atoms: `kb.feedback.read`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_deflections`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1410-kb_deflections) (line 2928, section 14.10)

**Purpose.** **Columns of `kb_deflections`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (assumed: surrogate added; the prose has none) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `session_hash` | bytea | yes |  |  |  |
| `user_id` | uuid | yes |  | FK -&gt; `workspace_members`.user_id | customers; user reference (17c) |
| `suggested_article_ids` | uuid[] | no |  |  |  |
| `shown_at` | timestamptz | no | now() |  | (default assumed) |
| `outcome` | text | no | 'shown' |  | CHECK in (`shown`,`solved`,`ticket_created`,`abandoned`) |
| `article_id` | uuid | yes |  | FK -&gt; `kb_articles`.id | the article that solved |
| `issue_id` | uuid | yes |  | FK -&gt; `issues`.id | ticket created after the suggestions |
| `query_text` | text | yes |  |  | &lt;= 200; kept only when workspace setting `kb.log_ticket_titles` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, user_id) -> `workspace_members`(workspace_id, user_id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, article_id) -> `kb_articles`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at desc |  |  |  |
|  | workspace_id, outcome, created_at |  |  | Metric: `deflection_rate = solved / (solved + ticket_created)` per day |
| ix_kb_deflections_article_id | workspace_id, article_id | article_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (kb_articles) |
| ix_kb_deflections_issue_id | workspace_id, issue_id | issue_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issues) |
| ix_kb_deflections_user_id | workspace_id, user_id | user_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_members) |

- RLS: **tenant**
- Events: `kb_deflection.recorded`
- Permission atoms: `kb.feedback.create`, `kb.feedback.read`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_article_stats_daily`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1411-kb_article_stats_daily-and-kb_daily_stats) (line 2964, section 14.11)

**Purpose.** **Columns of `kb_article_stats_daily`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  | tenant key |
| `article_id` | uuid | no |  | PK, FK -&gt; `kb_articles`.id | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2) |
| `channel` | text | no |  | PK | PK (part 3); CHECK in (`public`,`customer`,`agent`) |
| `views` | int | no | 0 |  | (defaults assumed for all counters) |
| `unique_viewers` | int | no | 0 |  | approx via daily session count |
| `helpful_yes` | int | no | 0 |  |  |
| `helpful_no` | int | no | 0 |  |  |
| `search_clicks` | int | no | 0 |  |  |
| `deflected` | int | no | 0 |  |  |
| `inserted_in_replies` | int | no | 0 |  |  |

- **PK** (documented): `article_id`, `stat_date`, `channel`
- **tenant composite FK**: (workspace_id, article_id) -> `kb_articles`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, stat_date |  |  |  |
|  | workspace_id, article_id, stat_date |  |  |  |

- RLS: **tenant-custom** - RLS: standard tenant policy (`workspace_id = current_setting('app.workspace_id')::uuid`), FORCE ROW LEVEL SECURITY (00-conventions section 2).
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_daily_stats`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1411-kb_article_stats_daily-and-kb_daily_stats) (line 2964, section 14.11)

**Purpose.** **Columns of `kb_daily_stats`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `stat_date` | date | no |  | PK | PK (part 2) |
| `language` | text | no |  | PK | PK (part 3) |
| `channel` | text | no |  | PK | PK (part 4); CHECK in (`public`,`customer`,`agent`,`deflection`) (assumed: same list as `kb_search_log.channel`) |
| `searches` | int | no | 0 |  | (defaults assumed) |
| `searches_no_result` | int | no | 0 |  |  |
| `suggestions_shown` | int | no | 0 |  |  |
| `deflected` | int | no | 0 |  |  |
| `tickets_after_suggestion` | int | no | 0 |  |  |

- **PK** (documented): `workspace_id`, `stat_date`, `language`, `channel`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, stat_date |  |  |  |
|  | workspace_id, article_id, stat_date |  |  |  |

- RLS: **tenant** - RLS standard (writes via definer function for the public path)
- Retention: forever (small)
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_slug_redirects`

domain `planning-views-content` · scope **tenant**  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1412-kb_slug_redirects-f13-r-3) (line 3014, section 14.12)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK (part 1) |
| `language` | text | no |  | PK | PK (part 2) |
| `old_path` | text | no |  | PK | PK (part 3) |
| `target_type` | text | no |  |  | CHECK in (`article`,`category`) |
| `target_id` | uuid | no |  |  | polymorphic, no FK (dangling rows answer 404) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `language`, `old_path`
- **Polymorphic ref**: (`target_type`, `target_id`) (targets not stated)

- RLS: **tenant** - RLS standard; `draqen_public` reads only through view `kb_public_redirects` (14.1)
- Retention: kept while the target exists
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `kb_event_buffer`

domain `planning-views-content` · scope **tenant** · tags: `ephemeral`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#1413-kb_event_buffer-unlogged-f13-r-4) (line 3035, section 14.13)

**Purpose.** **Tier:** later

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | bigserial | no |  | PK | PK (identity sequence; the one deliberate non-uuid PK: node-local drain buffer, never referenced, never synced) |
| `workspace_id` | uuid | no |  |  | tenant key |
| `article_id` | uuid | no |  |  |  |
| `kind` | text | no |  |  | CHECK in (`view`,`helpful_yes`,`helpful_no`,`search_click`,`deflected`,`inserted`,`helpful_yes_undo`,`helpful_no_undo`) |
| `channel` | text | no |  |  | CHECK in (`public`,`customer`,`agent`) |
| `language` | text | yes |  |  |  |
| `session_hash` | bytea | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | created_at |  |  | No tenant read policy: written only by the definer helpers and `kb_public_record_event`, drained by job `kb.a… |

- RLS: **tenant-custom** - RLS: no tenant read policy: written only by the definer helpers and `kb_public_record_event`, drained by `draqen_system`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)

### `planning_events`

domain `planning-views-content` · scope **tenant** · tags: `append-only`, `audit`, `partitioned`  
Source: [`04-planning-views-content.md`](../../data-model/04-planning-views-content.md#14a-domain-history-planning_events) (line 3060, section 14a)

**Purpose.** the append-only history behind the Activity/History tabs of projects, cycles, releases, documents, KB articles, saved views and dashboards (catalogue "stores" `project_events`, `cycle_events`, `release_events`, `doc_events`, `kb_events`, `view_events`, `dashboard_events`, `report_runs` are filters of this table by `entity_kind`, except `report_runs` = `dashboard_schedule_runs` and `share_links`/`cycle_snapshots` whic

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | UUIDv7 app-side |
| `created_at` | timestamptz | no |  | PK | partition key |
| `workspace_id` | uuid | no |  |  |  |
| `entity_kind` | text | no |  |  | check in (`project`,`milestone`,`project_update`,`initiative`,`initiative_update`,`cycle`,`release`,`document`,`kb_article`,`kb_category`,`view`,`dashboard`) (batch 27 events already named `planning_… |
| `entity_id` | uuid | no |  |  | no FK (events outlive purged rows) |
| `event_type` | text | no |  |  | exactly a name in `catalogs/events.md` or addenda 04-events |
| `actor_type` | text | no |  |  | `user,api_key,app,rule,loop,integration,sync,import,system,share_link` (S9 list) |
| `actor_id` | uuid | yes |  |  | user reference when `actor_type='user'` (17c) |
| `change_group_id` | uuid | no |  |  | one per request/tx, shared by the rows of one mutation |
| `sync_id` | bigint | no |  |  | `workspace_sync.last_sync_id` allocated in the same transaction (R7) |
| `visibility` | text | no |  |  | `internal` or `customer` (customer rows only for `release.notes_published` and published KB events) |
| `payload` | jsonb | no |  |  | v1 `{"v":1,"changes":[{"field","from","to"}],"data":{...}}`, same shape as `issue_events.payload` (02 3.24), `check (pg_column_size(payload) &lt; 16384)`; rich text never inline |

- **PK** (documented): `created_at`, `id`
- **Polymorphic ref**: (`actor_type`, `actor_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, entity_kind, entity_id, created_at desc, id desc |  |  | History tab keyset |
|  | workspace_id, sync_id |  |  | sync and analytics sink |
|  | workspace_id, event_type, created_at desc |  |  | webhook backfill, ops |

- RLS: **tenant** - RLS standard + restrictive guard (`coalesce(current_setting('app.member_type',true),'customer')='internal' OR visibility='customer'`)
- Partitioning: range-partitioned by `created_at` from day one (convention; partition job `planning.manage_partitions`, 3 months ahead)
- Retention: kept for the life of the entity; `retention_policies` key `planning.events` may detach partitions older than N months (default: keep)
- Permission atoms: `project.read`, `cycle.read`, `release.read`, `doc.read`, `kb.read.internal`, `view.read`, `dashboard.read`
- JSONB columns: `payload`
- Diagram: [Knowledge base and planning history](../er/04-planning-views-content-knowledge-base.md)
