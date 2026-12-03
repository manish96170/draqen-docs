# Extract report

Generated 2026-12-03T09:41:40Z by `db/extract.py` from `docs/data-model/0[1-6]-*.md`. Re-run `bash db/build.sh` after any data-model change.

## Counts

| Metric | Count |
|---|---|
| Tables parsed | 379 |
| Columns | 5383 |
| Edges total (FK + polymorphic + ERD-only + inferred) | 876 |
| Explicit FKs from table text/columns | 611 |
| of which composite tenant FKs `(workspace_id, x_id) -> x(workspace_id, id)` | 473 |
| Inferred FKs (from `*_id` naming) | 60 |
| Polymorphic reference edges | 151 |
| Relationships only found in the ERD blocks | 54 |
| Indexes | 837 |
| Unique constraints | 395 |
| CHECK constraints | 294 |
| JSONB columns | 270 |
| Tables with events | 241 |
| Tables with permission atoms | 221 |
| Patch columns added (ALTER TABLE / gains) | 70 |

## Per domain

| Domain | Tables parsed | Numbered headings with a table name | Columns | FKs | Indexes | Doc claim ("N tables") |
|---|---|---|---|---|---|---|
| 01 identity-access | 45 | 47 | 602 | 107 | 95 | 45 (line 14) |
| 02 issues-core | 34 | 38 | 460 | 89 | 139 | 34 (line 25) |
| 03 workflow-fields-config | 34 | 38 | 438 | 67 | 65 | 35 (line 3) |
| 04 planning-views-content | 83 | 85 | 1177 | 150 | 210 | 78 (line 7); 379 (line 31) |
| 05 service-desk | 43 | 46 | 621 | 99 | 117 | none |
| 06 automation-integrations-platform | 140 | 143 | 2085 | 159 | 211 | none |

Total numbered headings that name a table: 397 (some headings define two tables, some are JSONB/sub-sections, some are reference-only).

## Doc claims about table counts (first 140 lines of each file)

- `01-identity-access.md:14` claims **45**: - **Alternatives considered.** Snapshot in memory (chosen) vs SQL joins on every request (rejected: p95, S8) vs OpenFGA (rejected: a second system of 
- `02-issues-core.md:25` claims **34**: Covered tables (34 after DEC-4: v0.4 added the four S1 tables, round 3 adds `issue_support` and `issue_stats`): `issues`, `issue_types`, `issue_type_r
- `03-workflow-fields-config.md:3` claims **35**: Owner file for: `workflows, statuses, workflow_transitions, workflow_transition_acl, workflow_gates, team_issue_types, status_visibility, status_delet
- `04-planning-views-content.md:7` claims **78**: Covers 78 tables in 11 groups (batch 27: +`project_statuses`, `initiatives`, `initiative_updates`, `release_pipelines`; Dec 2 2026: +`initiative_relat
- `04-planning-views-content.md:31` claims **379**: / 22 / **Issue labels attached to an initiative (PROPOSAL awaiting owner, batch 38, Dec 3 2026; after the first release; not extracted into the genera

### Claims outside the data-model folder

- `docs/README-docs-index.md:5` says **372** tables (parsed total: 379): Data: `data-model/00-conventions`, `01..06` domain files (372 tables (see docs/db/EXTRACT-REPORT.md); `06` is split into `06`, `06b-account-lifecycle`, `06c-cod
- `docs/README-docs-index.md:12` says **5** tables (parsed total: 379): Nov 20 additions: `features/F30-archive-tiering.md` (cold archive of old closed issues, 18 units; archived stubs searchable by title, key and every source id, D

### Claim vs parsed (per domain)

- identity-access claims 45, parsed 45 (difference +0).
- issues-core claims 34, parsed 34 (difference +0).
  - parsed but not named on the claim line: `rich_text_file_refs`, `team_issue_counts`
  - named on the claim line but not parsed in this domain: none
- workflow-fields-config claims 35, parsed 34 (difference -1).
  - parsed but not named on the claim line: none
  - named on the claim line but not parsed in this domain: `field_requirement_exemptions`
- planning-views-content claims 78, parsed 83 (difference +5).
  - parsed but not named on the claim line: `analytics_cache`, `analytics_watermarks`, `collab_connections`, `cycle_completion_items`, `cycle_completions`, `cycle_snapshots`, `cycles`, `daily_issue_stats`, `daily_issue_stats_by_customer`, `daily_issue_stats_by_label`, `daily_issue_stats_team`, `daily_time_stats`, `dashboard_role_templates`, `dashboard_schedule_runs`, `dashboard_schedules`, `dashboard_shares`, `dashboard_widgets`, `dashboards`, `doc_draft_deltas`, `doc_drafts`, `doc_edit_requests`, `doc_rooms`, `doc_snapshots`, `doc_updates`, `document_comments`, `document_links`, `document_templates`, `document_versions`, `documents`, `favorite_folders`, `favorites`, `issue_versions`, `kb_article_stats_daily`, `kb_article_versions`, `kb_articles`, `kb_audience_scopes`, `kb_categories`, `kb_daily_stats`, `kb_deflections`, `kb_feedback`, `kb_search_log`, `kb_sites`, `kb_translation_groups`, `member_capacity`, `milestones`, `project_dependencies`, `project_label_assignments`, `project_labels`, `project_members`, `project_resources`, `project_snapshots`, `project_subscribers`, `project_teams`, `project_templates`, `project_updates`, `projects`, `recent_items`, `recent_searches`, `releases`, `saved_view_pins`, `saved_view_shares`, `saved_view_subscription_seen`, `saved_view_subscriptions`, `saved_view_versions`, `saved_views`, `share_links`, `versions`
  - named on the claim line but not parsed in this domain: `customer_tiers`, `customers`, `files`, `groups`, `import_jobs`, `issue_sla`, `issues`, `labels`, `roles`, `security_level`, `sla_policies`, `statuses`, `teams`, `users`, `worklogs`, `workspace_members`, `workspaces`
- planning-views-content claims 379, parsed 83 (difference -296).
  - parsed but not named on the claim line: `analytics_cache`, `analytics_watermarks`, `bi_credentials`, `collab_chunks`, `collab_connections`, `collab_tickets_used`, `cycle_completion_items`, `cycle_completions`, `cycle_snapshots`, `cycles`, `daily_issue_level_counts`, `daily_issue_stats`, `daily_issue_stats_by_customer`, `daily_issue_stats_by_label`, `daily_issue_stats_team`, `daily_time_stats`, `dashboard_role_templates`, `dashboard_schedule_runs`, `dashboard_schedules`, `dashboard_shares`, `dashboard_widgets`, `dashboards`, `doc_draft_deltas`, `doc_drafts`, `doc_edit_requests`, `doc_rooms`, `doc_snapshots`, `doc_updates`, `document_comments`, `document_links`, `document_templates`, `document_versions`, `documents`, `favorite_folders`, `favorites`, `initiative_label_assignments`, `initiative_projects`, `initiative_relations`, `initiative_updates`, `issue_versions`, `kb_article_stats_daily`, `kb_article_versions`, `kb_articles`, `kb_audience_scopes`, `kb_categories`, `kb_daily_stats`, `kb_deflections`, `kb_event_buffer`, `kb_feedback`, `kb_search_log`, `kb_sites`, `kb_slug_redirects`, `kb_translation_groups`, `member_capacity`, `milestones`, `planning_events`, `project_dependencies`, `project_label_assignments`, `project_labels`, `project_members`, `project_resources`, `project_snapshots`, `project_statuses`, `project_subscribers`, `project_teams`, `project_templates`, `project_updates`, `projects`, `recent_items`, `recent_searches`, `release_pipelines`, `releases`, `saved_view_pins`, `saved_view_shares`, `saved_view_subscription_seen`, `saved_view_subscriptions`, `saved_view_user_state`, `saved_view_versions`, `saved_views`, `share_links`, `sla_stats_daily`, `versions`
  - named on the claim line but not parsed in this domain: `id`, `initiative_id`, `initiative_issue_labels`, `label_id`, `labels`, `workspace_id`
- service-desk makes no explicit table-count claim; parsed 43.
- automation-integrations-platform makes no explicit table-count claim; parsed 140.

## Validation

- Dangling FK targets (FK parsed but target table not defined anywhere): **1**
  - `oauth_auth_requests(instance_client_id)` -> `oauth_instance_clients`
- Tables with no columns parsed: **0** table(s) emitted with 0 columns, plus 6 heading candidates that are not tables (functions, roles, blueprint names) and were skipped
  - `reassign_user` heading at `01-identity-access.md:2064` (11. `reassign_user` contract and User reference columns (R21)): no column definition found; not emitted as a table
  - `support` heading at `03-workflow-fields-config.md:1537` (7.2 Blueprint `support` (Support / service desk)): no column definition found; not emitted as a table
  - `blank` heading at `03-workflow-fields-config.md:1649` (7.3 Blueprint `blank`): no column definition found; not emitted as a table
  - `draqen_auth` heading at `04-planning-views-content.md:2616` (14.1 Public read path (no-auth), `draqen_auth` resolvers and `draqen_p): no column definition found; not emitted as a table
  - `draqen_public` heading at `04-planning-views-content.md:2616` (14.1 Public read path (no-auth), `draqen_auth` resolvers and `draqen_p): no column definition found; not emitted as a table
  - `default_support_policy` heading at `05-service-desk.md:1412` (9.2 Mapping of the 03 blueprint preset `default_support_policy`): no column definition found; not emitted as a table
- Duplicate definitions (more than one non-reference-only definition): **0**
- Reference-only copies (marked `reference only` / `not defined here` in the heading, one canonical definition): **4**
  - definition of `issue_shares` in 01:1304, 02:593 [ref-only], 05:385 [ref-only] (kept 01:1304)
  - definition of `team_issue_types` in 02:219 [ref-only], 03:241 (kept 03:241)
  - definition of `issues` in 02:246, 06:100 (kept 02:246)
  - definition of `customer_projects` in 05:389, 05:1640 [ref-only] (kept 05:389)
- FK edges whose target exists but only as an ERD hint: 54 (see `source: erd` in schema.json)
- Tables with FK columns but PK inferred as `id`: 0
- Tables without any PK: 1 (`instance_alerts`)
- Tables whose columns come only from prose (heuristic): 2
- Columns with inferred type (bare names in prose): 16
- Inferred FKs (from `*_id` names) not yet verified or decided: **60**; decided as unconstrained (documented reason): 51
- Polymorphic reference pairs: 95, of which documented as intentionally unconstrained: **84**
- DB fix pass decision rows that matched nothing in the schema: 8 (account_identifiers.created_at, account_identifiers.retention, automation_detections.api_key_id, automation_detections.retention, automation_detections.scope_type, automation_detections.scope_id, automation_detections.user_id, trial_abuse_signals.retention)

### Before / after the DB fix pass (baseline: Nov 19 20:00Z (before the DB fix pass))

| Metric | Before | After |
|---|---|---|
| Tables | 360 | 379 |
| Columns | 4966 | 5383 |
| Edges (all kinds) | 796 | 876 |
| Explicit FKs | 314 | 611 |
| Composite tenant FKs | 125 | 473 |
| Indexes | 620 | 837 |
| Dangling FK targets | 4 | 1 |
| Duplicate definitions (non ref-only) | 3 | 0 |
| Tables without PK | 17 | 1 |
| Tables parsed from prose only | 87 | 2 |
| Inferred FKs (unverified) | 271 | 60 |
| Columns with guessed type | 194 | 16 |
| Unique constraints | 287 | 395 |

### Tables parsed from prose only (check these against the source when precision matters)

`oauth_auth_codes`, `instance_alerts`

### Patch columns added

- access_review_items.created_at (01:2364, ALTER TABLE ADD COLUMN)
- view_as_sessions.created_at (01:2365, ALTER TABLE ADD COLUMN)
- attachments.created_at (02:1708, ALTER TABLE ADD COLUMN)
- checklist_items.created_at (02:1709, ALTER TABLE ADD COLUMN)
- components.created_at (02:1710, ALTER TABLE ADD COLUMN)
- files.created_at (02:1711, ALTER TABLE ADD COLUMN)
- issue_drafts.created_at (02:1712, ALTER TABLE ADD COLUMN)
- issue_relations.created_at (02:1713, ALTER TABLE ADD COLUMN)
- issue_templates.created_at (02:1714, ALTER TABLE ADD COLUMN)
- issue_type_rules.created_at (02:1715, ALTER TABLE ADD COLUMN)
- issue_types.created_at (02:1716, ALTER TABLE ADD COLUMN)
- labels.created_at (02:1717, ALTER TABLE ADD COLUMN)
- reactions.created_at (02:1718, ALTER TABLE ADD COLUMN)
- resolutions.created_at (02:1719, ALTER TABLE ADD COLUMN)
- worklogs.created_at (02:1720, ALTER TABLE ADD COLUMN)
- blueprint_versions.updated_at (03:2076, ALTER TABLE ADD COLUMN)
- blueprints.created_at (03:2077, ALTER TABLE ADD COLUMN)
- branding.created_at (03:2078, ALTER TABLE ADD COLUMN)
- branding.updated_at (03:2079, ALTER TABLE ADD COLUMN)
- config_drafts.created_at (03:2080, ALTER TABLE ADD COLUMN)
- config_drafts.updated_at (03:2081, ALTER TABLE ADD COLUMN)
- config_versions.created_at (03:2082, ALTER TABLE ADD COLUMN)
- config_versions.updated_at (03:2083, ALTER TABLE ADD COLUMN)
- custom_domains.created_at (03:2084, ALTER TABLE ADD COLUMN)
- custom_field_defs.created_at (03:2085, ALTER TABLE ADD COLUMN)
- custom_field_defs.updated_at (03:2086, ALTER TABLE ADD COLUMN)
- custom_field_options.created_at (03:2087, ALTER TABLE ADD COLUMN)
- field_change_jobs.created_at (03:2088, ALTER TABLE ADD COLUMN)
- field_configs.created_at (03:2089, ALTER TABLE ADD COLUMN)
- field_configs.updated_at (03:2090, ALTER TABLE ADD COLUMN)
- settings.created_at (03:2091, ALTER TABLE ADD COLUMN)
- settings.updated_at (03:2092, ALTER TABLE ADD COLUMN)
- status_deletion_plans.created_at (03:2093, ALTER TABLE ADD COLUMN)
- status_visibility.created_at (03:2094, ALTER TABLE ADD COLUMN)
- statuses.created_at (03:2095, ALTER TABLE ADD COLUMN)
- statuses.updated_at (03:2096, ALTER TABLE ADD COLUMN)
- team_role_defaults.created_at (03:2097, ALTER TABLE ADD COLUMN)
- terminology.created_at (03:2098, ALTER TABLE ADD COLUMN)
- ui_string_overrides.created_at (03:2099, ALTER TABLE ADD COLUMN)
- user_prefs.created_at (03:2100, ALTER TABLE ADD COLUMN)
- user_prefs.updated_at (03:2101, ALTER TABLE ADD COLUMN)
- workflow_gates.created_at (03:2102, ALTER TABLE ADD COLUMN)
- workflow_gates.updated_at (03:2103, ALTER TABLE ADD COLUMN)
- workflow_transition_acl.created_at (03:2104, ALTER TABLE ADD COLUMN)
- workflow_transitions.created_at (03:2105, ALTER TABLE ADD COLUMN)
- workflow_transitions.updated_at (03:2106, ALTER TABLE ADD COLUMN)
- workflows.created_at (03:2107, ALTER TABLE ADD COLUMN)
- workflows.updated_at (03:2108, ALTER TABLE ADD COLUMN)
- workspace_blueprint_applications.created_at (03:2109, ALTER TABLE ADD COLUMN)
- workspace_regional.created_at (03:2110, ALTER TABLE ADD COLUMN)
- workspace_regional.updated_at (03:2111, ALTER TABLE ADD COLUMN)
- issue_sla.is_cancelled (05:1648, gains)
- email_messages.from_display_name (05:1657, gains)
- customers.no_external_translation (05:1694, prose)
- job_schedules.created_at (06:3883, ALTER TABLE ADD COLUMN)
- workspace_addons.created_at (06:3884, ALTER TABLE ADD COLUMN)
- workspace_addons.updated_at (06:3885, ALTER TABLE ADD COLUMN)
- workspace_plans.created_at (06:3886, ALTER TABLE ADD COLUMN)
- git_repo_links.code_access_enabled (06:274, ALTER TABLE ADD COLUMN)
- git_repo_links.code_access_enabled_at (06:274, ALTER TABLE ADD COLUMN)
- git_repo_links.review_enabled (06:274, ALTER TABLE ADD COLUMN)
- git_repo_links.reviews_synced_at (06:274, ALTER TABLE ADD COLUMN)
- git_links.pull_request_id (06:280, ALTER TABLE ADD COLUMN)
- user_integration_accounts.token_expires_at (06:283, ALTER TABLE ADD COLUMN)
- user_integration_accounts.purposes (06:283, ALTER TABLE ADD COLUMN)
- user_integration_accounts.last_refresh_error (06:283, ALTER TABLE ADD COLUMN)
- feature_flags.rings (06:319, gains)
- issues.storage_tier (06:102, ALTER TABLE ADD COLUMN)
- issues.archive_manifest_id (06:102, ALTER TABLE ADD COLUMN)
- issues.tiered_at (06:102, ALTER TABLE ADD COLUMN)

### Reference-only tables (defined elsewhere)

- `issue_shares` kept from `01:1304`; other mentions: 02:593 ref-only, 05:385 ref-only
- `team_issue_types` kept from `03:241`; other mentions: 02:219 ref-only
- `issues` kept from `02:246`; other mentions: 06:100
- `customer_projects` kept from `05:389`; other mentions: 05:1640 ref-only

### Parse ambiguities and what was not parsed

- Constraint, index and FK extraction is regex based over prose; unusual phrasings can be missed. Counts above are lower bounds.
- Columns marked `type_inferred` (bare backticked names in prose lists) get a type guessed from the name suffix.
- Inferred FKs (`fk.inferred = true`, dashed in the explorer) come from `<x>_id` naming where `x` matches a table; verify before relying on them.
- Polymorphic references are detected from `<p>_type`/`<p>_id` column pairs without an FK; targets are guessed from enum values listed in notes.
- "Requests to other domains" tables are NOT applied as column patches (accept/reject status lives in other sections). Only `ALTER TABLE .. ADD COLUMN` blocks and "gains/adds `table.col type`" lines are applied.
- Dynamic/system objects (SQL functions, GUCs, roles, registries stored as seeds) are not tables and are not extracted.
- Orphan column tables with no table name in scope: 3
  - 01:2197 [orphan columns table] (P3. Instance superadmin bootstrap, rotation, MFA, break-glas)
  - 01:2209 [orphan columns table] (P3. Instance superadmin bootstrap, rotation, MFA, break-glas)
  - 05:9 [orphan columns table] (0. Reading guide and shared column rules)

### Tables mentioned in FKs/ERDs but not defined

`oauth_instance_clients`

