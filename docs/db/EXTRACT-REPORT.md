# Extract report

Generated 2026-11-22T04:59:49Z by `db/extract.py` from `docs/data-model/0[1-6]-*.md`. Re-run `bash db/build.sh` after any data-model change.

## Counts

| Metric | Count |
|---|---|
| Tables parsed | 369 |
| Columns | 5275 |
| Edges total (FK + polymorphic + ERD-only + inferred) | 856 |
| Explicit FKs from table text/columns | 595 |
| of which composite tenant FKs `(workspace_id, x_id) -> x(workspace_id, id)` | 457 |
| Inferred FKs (from `*_id` naming) | 56 |
| Polymorphic reference edges | 150 |
| Relationships only found in the ERD blocks | 55 |
| Indexes | 822 |
| Unique constraints | 379 |
| CHECK constraints | 293 |
| JSONB columns | 265 |
| Tables with events | 235 |
| Tables with permission atoms | 213 |
| Patch columns added (ALTER TABLE / gains) | 71 |

## Per domain

| Domain | Tables parsed | Numbered headings with a table name | Columns | FKs | Indexes | Doc claim ("N tables") |
|---|---|---|---|---|---|---|
| 01 identity-access | 45 | 47 | 604 | 107 | 96 | none |
| 02 issues-core | 32 | 36 | 452 | 86 | 141 | 30 (line 17) |
| 03 workflow-fields-config | 35 | 39 | 444 | 70 | 67 | 35 (line 3) |
| 04 planning-views-content | 75 | 77 | 1053 | 130 | 183 | 72 (line 7) |
| 05 service-desk | 43 | 46 | 621 | 99 | 117 | none |
| 06 automation-integrations-platform | 139 | 144 | 2101 | 159 | 218 | none |

Total numbered headings that name a table: 389 (some headings define two tables, some are JSONB/sub-sections, some are reference-only).

## Doc claims about table counts (first 140 lines of each file)

- `02-issues-core.md:17` claims **30**: Covered tables (30; v0.4 adds the four S1 tables): `issues`, `issue_types`, `issue_type_rules`, `resolutions`, `team_counters`, `issue_assignees`, `la
- `03-workflow-fields-config.md:3` claims **35**: Owner file for: `workflows, statuses, workflow_transitions, workflow_transition_acl, workflow_gates, team_issue_types, status_visibility, status_delet
- `04-planning-views-content.md:7` claims **72**: Covers 72 tables in 11 groups: projects (12), cycles (5), releases/versions (3), share links (1), saved views (7, incl. `saved_view_user_state`), favo

### Claims outside the data-model folder

- `docs/README-docs-index.md:5` says **369** tables (parsed total: 369): Data: `data-model/00-conventions`, `01..06` domain files (369 tables (see docs/db/EXTRACT-REPORT.md)), `96-interview-patches`, `98-decisions-register`, `99-reco
- `docs/README-docs-index.md:12` says **5** tables (parsed total: 369): Nov 20 additions: `features/F30-archive-tiering.md` (cold archive of old closed issues, 18 units; archived stubs searchable by title, key and every source id, D

### Claim vs parsed (per domain)

- issues-core claims 30, parsed 32 (difference +2).
  - parsed but not named on the claim line: `rich_text_file_refs`, `team_issue_counts`
  - named on the claim line but not parsed in this domain: none
- workflow-fields-config claims 35, parsed 35 (difference +0).
  - parsed but not named on the claim line: none
  - named on the claim line but not parsed in this domain: none
- planning-views-content claims 72, parsed 75 (difference +3).
  - parsed but not named on the claim line: `analytics_cache`, `analytics_watermarks`, `collab_connections`, `cycle_completion_items`, `cycle_completions`, `cycle_snapshots`, `cycles`, `daily_issue_stats`, `daily_issue_stats_by_customer`, `daily_issue_stats_by_label`, `daily_issue_stats_team`, `daily_time_stats`, `dashboard_role_templates`, `dashboard_schedule_runs`, `dashboard_schedules`, `dashboard_shares`, `dashboard_widgets`, `dashboards`, `doc_draft_deltas`, `doc_drafts`, `doc_edit_requests`, `doc_rooms`, `doc_snapshots`, `doc_updates`, `document_comments`, `document_links`, `document_templates`, `document_versions`, `documents`, `favorites`, `issue_versions`, `kb_article_stats_daily`, `kb_article_versions`, `kb_articles`, `kb_audience_scopes`, `kb_categories`, `kb_daily_stats`, `kb_deflections`, `kb_feedback`, `kb_search_log`, `kb_sites`, `kb_translation_groups`, `member_capacity`, `milestones`, `project_dependencies`, `project_label_assignments`, `project_labels`, `project_members`, `project_resources`, `project_snapshots`, `project_subscribers`, `project_teams`, `project_templates`, `project_updates`, `projects`, `recent_items`, `recent_searches`, `releases`, `saved_view_pins`, `saved_view_shares`, `saved_view_subscription_seen`, `saved_view_subscriptions`, `saved_view_versions`, `saved_views`, `share_links`, `versions`
  - named on the claim line but not parsed in this domain: `customer_tiers`, `customers`, `files`, `groups`, `import_jobs`, `issue_sla`, `issues`, `labels`, `roles`, `security_level`, `sla_policies`, `statuses`, `teams`, `users`, `worklogs`, `workspace_members`, `workspaces`
- identity-access makes no explicit table-count claim; parsed 45.
- service-desk makes no explicit table-count claim; parsed 43.
- automation-integrations-platform makes no explicit table-count claim; parsed 139.

## Validation

- Dangling FK targets (FK parsed but target table not defined anywhere): **1**
  - `oauth_auth_requests(instance_client_id)` -> `oauth_instance_clients`
- Tables with no columns parsed: **0** table(s) emitted with 0 columns, plus 6 heading candidates that are not tables (functions, roles, blueprint names) and were skipped
  - `reassign_user` heading at `01-identity-access.md:1873` (11. `reassign_user` contract and User reference columns (R21)): no column definition found; not emitted as a table
  - `support` heading at `03-workflow-fields-config.md:1466` (7.2 Blueprint `support` (Support / service desk)): no column definition found; not emitted as a table
  - `blank` heading at `03-workflow-fields-config.md:1578` (7.3 Blueprint `blank`): no column definition found; not emitted as a table
  - `draqen_auth` heading at `04-planning-views-content.md:2199` (14.1 Public read path (no-auth), `draqen_auth` resolvers and `draqen_p): no column definition found; not emitted as a table
  - `draqen_public` heading at `04-planning-views-content.md:2199` (14.1 Public read path (no-auth), `draqen_auth` resolvers and `draqen_p): no column definition found; not emitted as a table
  - `default_support_policy` heading at `05-service-desk.md:1330` (9.2 Mapping of the 03 blueprint preset `default_support_policy`): no column definition found; not emitted as a table
- Duplicate definitions (more than one non-reference-only definition): **0**
- Reference-only copies (marked `reference only` / `not defined here` in the heading, one canonical definition): **4**
  - definition of `issue_shares` in 01:1179, 02:511 [ref-only], 05:367 [ref-only] (kept 01:1179)
  - definition of `team_issue_types` in 02:188 [ref-only], 03:232 (kept 03:232)
  - definition of `issues` in 02:213, 06:4279 (kept 02:213)
  - definition of `customer_projects` in 05:371, 05:1558 [ref-only] (kept 05:371)
- FK edges whose target exists but only as an ERD hint: 55 (see `source: erd` in schema.json)
- Tables with FK columns but PK inferred as `id`: 0
- Tables without any PK: 1 (`oauth_tokens`)
- Tables whose columns come only from prose (heuristic): 2
- Columns with inferred type (bare names in prose): 15
- Inferred FKs (from `*_id` names) not yet verified or decided: **56**; decided as unconstrained (documented reason): 51
- Polymorphic reference pairs: 89, of which documented as intentionally unconstrained: **85**
- DB fix pass decision rows that matched nothing in the schema: 0

### Before / after the DB fix pass (baseline: Nov 19 20:00Z (before the DB fix pass))

| Metric | Before | After |
|---|---|---|
| Tables | 360 | 369 |
| Columns | 4966 | 5275 |
| Edges (all kinds) | 796 | 856 |
| Explicit FKs | 314 | 595 |
| Composite tenant FKs | 125 | 457 |
| Indexes | 620 | 822 |
| Dangling FK targets | 4 | 1 |
| Duplicate definitions (non ref-only) | 3 | 0 |
| Tables without PK | 17 | 1 |
| Tables parsed from prose only | 87 | 2 |
| Inferred FKs (unverified) | 271 | 56 |
| Columns with guessed type | 194 | 15 |
| Unique constraints | 287 | 379 |

### Tables parsed from prose only (check these against the source when precision matters)

`oauth_auth_codes`, `oauth_tokens`

### Patch columns added

- access_review_items.created_at (01:2087, ALTER TABLE ADD COLUMN)
- view_as_sessions.created_at (01:2088, ALTER TABLE ADD COLUMN)
- attachments.created_at (02:1491, ALTER TABLE ADD COLUMN)
- checklist_items.created_at (02:1492, ALTER TABLE ADD COLUMN)
- components.created_at (02:1493, ALTER TABLE ADD COLUMN)
- files.created_at (02:1494, ALTER TABLE ADD COLUMN)
- issue_drafts.created_at (02:1495, ALTER TABLE ADD COLUMN)
- issue_relations.created_at (02:1496, ALTER TABLE ADD COLUMN)
- issue_templates.created_at (02:1497, ALTER TABLE ADD COLUMN)
- issue_type_rules.created_at (02:1498, ALTER TABLE ADD COLUMN)
- issue_types.created_at (02:1499, ALTER TABLE ADD COLUMN)
- labels.created_at (02:1500, ALTER TABLE ADD COLUMN)
- reactions.created_at (02:1501, ALTER TABLE ADD COLUMN)
- resolutions.created_at (02:1502, ALTER TABLE ADD COLUMN)
- worklogs.created_at (02:1503, ALTER TABLE ADD COLUMN)
- blueprint_versions.updated_at (03:1925, ALTER TABLE ADD COLUMN)
- blueprints.created_at (03:1926, ALTER TABLE ADD COLUMN)
- branding.created_at (03:1927, ALTER TABLE ADD COLUMN)
- branding.updated_at (03:1928, ALTER TABLE ADD COLUMN)
- config_drafts.created_at (03:1929, ALTER TABLE ADD COLUMN)
- config_drafts.updated_at (03:1930, ALTER TABLE ADD COLUMN)
- config_versions.created_at (03:1931, ALTER TABLE ADD COLUMN)
- config_versions.updated_at (03:1932, ALTER TABLE ADD COLUMN)
- custom_domains.created_at (03:1933, ALTER TABLE ADD COLUMN)
- custom_field_defs.created_at (03:1934, ALTER TABLE ADD COLUMN)
- custom_field_defs.updated_at (03:1935, ALTER TABLE ADD COLUMN)
- custom_field_options.created_at (03:1936, ALTER TABLE ADD COLUMN)
- field_change_jobs.created_at (03:1937, ALTER TABLE ADD COLUMN)
- field_configs.created_at (03:1938, ALTER TABLE ADD COLUMN)
- field_configs.updated_at (03:1939, ALTER TABLE ADD COLUMN)
- settings.created_at (03:1940, ALTER TABLE ADD COLUMN)
- settings.updated_at (03:1941, ALTER TABLE ADD COLUMN)
- status_deletion_plans.created_at (03:1942, ALTER TABLE ADD COLUMN)
- status_visibility.created_at (03:1943, ALTER TABLE ADD COLUMN)
- statuses.created_at (03:1944, ALTER TABLE ADD COLUMN)
- statuses.updated_at (03:1945, ALTER TABLE ADD COLUMN)
- team_role_defaults.created_at (03:1946, ALTER TABLE ADD COLUMN)
- terminology.created_at (03:1947, ALTER TABLE ADD COLUMN)
- ui_string_overrides.created_at (03:1948, ALTER TABLE ADD COLUMN)
- user_prefs.created_at (03:1949, ALTER TABLE ADD COLUMN)
- user_prefs.updated_at (03:1950, ALTER TABLE ADD COLUMN)
- workflow_gates.created_at (03:1951, ALTER TABLE ADD COLUMN)
- workflow_gates.updated_at (03:1952, ALTER TABLE ADD COLUMN)
- workflow_transition_acl.created_at (03:1953, ALTER TABLE ADD COLUMN)
- workflow_transitions.created_at (03:1954, ALTER TABLE ADD COLUMN)
- workflow_transitions.updated_at (03:1955, ALTER TABLE ADD COLUMN)
- workflows.created_at (03:1956, ALTER TABLE ADD COLUMN)
- workflows.updated_at (03:1957, ALTER TABLE ADD COLUMN)
- workspace_blueprint_applications.created_at (03:1958, ALTER TABLE ADD COLUMN)
- workspace_regional.created_at (03:1959, ALTER TABLE ADD COLUMN)
- workspace_regional.updated_at (03:1960, ALTER TABLE ADD COLUMN)
- issue_sla.is_cancelled (05:1566, gains)
- email_messages.from_display_name (05:1575, gains)
- customers.no_external_translation (05:1612, prose)
- git_repo_links.code_access_enabled (06:3808, ALTER TABLE ADD COLUMN)
- git_repo_links.code_access_enabled_at (06:3808, ALTER TABLE ADD COLUMN)
- git_repo_links.review_enabled (06:3808, ALTER TABLE ADD COLUMN)
- git_repo_links.reviews_synced_at (06:3808, ALTER TABLE ADD COLUMN)
- git_links.pull_request_id (06:3814, ALTER TABLE ADD COLUMN)
- user_integration_accounts.token_expires_at (06:3817, ALTER TABLE ADD COLUMN)
- user_integration_accounts.purposes (06:3817, ALTER TABLE ADD COLUMN)
- user_integration_accounts.last_refresh_error (06:3817, ALTER TABLE ADD COLUMN)
- issues.storage_tier (06:4281, ALTER TABLE ADD COLUMN)
- issues.archive_manifest_id (06:4281, ALTER TABLE ADD COLUMN)
- issues.tiered_at (06:4281, ALTER TABLE ADD COLUMN)
- automation_detections.created_at (06:4496, ALTER TABLE ADD COLUMN)
- job_schedules.created_at (06:4497, ALTER TABLE ADD COLUMN)
- workspace_addons.created_at (06:4498, ALTER TABLE ADD COLUMN)
- workspace_addons.updated_at (06:4499, ALTER TABLE ADD COLUMN)
- workspace_plans.created_at (06:4500, ALTER TABLE ADD COLUMN)
- feature_flags.rings (06:4168, gains)

### Reference-only tables (defined elsewhere)

- `issue_shares` kept from `01:1179`; other mentions: 02:511 ref-only, 05:367 ref-only
- `team_issue_types` kept from `03:232`; other mentions: 02:188 ref-only
- `issues` kept from `02:213`; other mentions: 06:4279
- `customer_projects` kept from `05:371`; other mentions: 05:1558 ref-only

### Parse ambiguities and what was not parsed

- Constraint, index and FK extraction is regex based over prose; unusual phrasings can be missed. Counts above are lower bounds.
- Columns marked `type_inferred` (bare backticked names in prose lists) get a type guessed from the name suffix.
- Inferred FKs (`fk.inferred = true`, dashed in the explorer) come from `<x>_id` naming where `x` matches a table; verify before relying on them.
- Polymorphic references are detected from `<p>_type`/`<p>_id` column pairs without an FK; targets are guessed from enum values listed in notes.
- "Requests to other domains" tables are NOT applied as column patches (accept/reject status lives in other sections). Only `ALTER TABLE .. ADD COLUMN` blocks and "gains/adds `table.col type`" lines are applied.
- Dynamic/system objects (SQL functions, GUCs, roles, registries stored as seeds) are not tables and are not extracted.
- Orphan column tables with no table name in scope: 3
  - 01:2002 [orphan columns table] (P3. Instance superadmin bootstrap, rotation, MFA, break-glas)
  - 01:2013 [orphan columns table] (P3. Instance superadmin bootstrap, rotation, MFA, break-glas)
  - 05:9 [orphan columns table] (0. Reading guide and shared column rules)

### Tables mentioned in FKs/ERDs but not defined

`oauth_instance_clients`

