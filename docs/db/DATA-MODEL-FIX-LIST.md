# Data-model fix list (Nov 20)

Status: **applied and verified; all nine D-DB decisions resolved by the owner on Nov 20 (batch 14)** (`bash db/build.sh`: 29/29 explorer tests pass, all Mermaid blocks valid; `python3 tools/work-units/build.py` and `python3 catalogs/tools/merge.py` re-run clean: 436 atoms, 806 events, 0 conflicts). The plan was written before the first edit (baseline numbers below); the "after" numbers are measured.
Inputs: `db/EXTRACT-REPORT.md`, `db/schema.json`, `db/extract.py`, `data-model/00-conventions.md`, `data-model/99-reconciliation.md`. Re-derive every number with `bash db/build.sh` and `python3 db/audit.py` (read-only audit added in this pass; it reads `schema.json`).
Where the fixes live: (1) `Columns` blocks next to the old prose in `data-model/0N-*.md`, (2) a `## DB fix pass (Nov 20)` section at the end of each of the six files (one DDL statement per line plus a decision table), (3) a few direct text edits listed in sections (a) to (c). No table was added and no event name or permission atom changed, so `catalogs/` is untouched (nothing to add to `Z8-events.md` / `Z8-permissions.md`).

## Before and after (all measured)

| Metric | Before | After |
|---|---|---|
| Tables parsed | 360 | 359 (`text_conditions` is a JSONB value schema, not a table) |
| Columns | 4966 | 5099 |
| Explicit FKs | 314 (312 after the extractor fix) | 583 |
| Composite tenant FKs | 125 | 449 |
| Indexes | 620 | 798 |
| Unique constraints | 287 | 362 |
| CHECK constraints | 301 | 257 (re-counted after the extractor fixes and the prose conversion) |
| (a) Dangling FK targets | 4 | 0 |
| (b) Duplicate definitions (non ref-only) | 3 reported (1 real) | 0 (3 reference-only copies, all marked) |
| (c) Tables without PK | 17 (+3 guessed `id`) | 0 |
| (d) Tables whose columns came from prose | 87 (194 guessed types) | 0 (2 guessed types left, listed by the report) |
| (e1) Referenced tenant tables without a `unique(workspace_id,id)` target | 36 | 0 |
| (e2) Plain single-column FKs to tenant-scoped parents | 126 | 0 (112 upgraded to composite, 2 documented as no-FK by design, 12 became composite through the prose conversion) |
| (e) Tenant tables without `created_at` | 102 | 0 (42 columns added, 53 exempt with a documented reason, the rest already had one) |
| (e) Tenant tables without a retention or soft-delete statement | 199 | 0 undocumented (204 now carry a documented default) |
| (f) FKs without a supporting index | 150 | 0 undocumented (220 indexes added; 105 FKs exempt by documented rule) |
| (g) Inferred FKs (`*_id` names) | 271 | 0 unverified (164 promoted to explicit FKs, 45 unconstrained by design, 6 not an FK, 56 became explicit through the prose conversion) |
| (g) Polymorphic pairs | 83 pairs / 148 edges | 84 pairs / 149 edges, 84 documented as intentionally unconstrained |
| (h) FK column type != target type | 8 | 0 (2 were parser artifacts, 6 are text identifiers that are not FKs) |

## (a) Dangling FK targets: all four were extractor artifacts

Fixed in `db/extract.py` (an explicit FK whose source column is not a column of the table, or whose target is a SQL type word, is dropped). The same rule removed two more bogus edges (`field_change_jobs.multiuser -> users`, `branding.instance -> workspaces`). Also fixed in the extractor: a `PK(...)` sentence about a join table inside another table's section was read as that table's PK (`invitations` and `api_keys` had the wrong PK and phantom columns, `team_issue_counts` a phantom column); `text_conditions` is a JSONB schema (7.1.1), not a table.

| Parsed as | Source text | Verdict |
|---|---|---|
| `field_change_jobs(multiselect) -> text` | 03 3.13 compatibility matrix `multiselect->text (joined)` | artifact |
| `branding(workspace_id) -> jsonb` | 03 3.24 `config.branding_public(workspace_id) -> jsonb` | artifact |
| `email_messages(email) -> contact` | 05 section 7 `contact by lower(email) -> contact` | artifact |
| `rule_references(ref) -> pause_reason` | 06 3.3 `rules.markBroken(ref) -> pause_reason` | artifact |

Two doc sentences of the same kind were reworded so the extractor and a human read them the same way: `audit_log.elevation_id` (06, now "logical ref, no FK by design") and `user_prefs.default_home_ref_id` (03, arrow removed; it already said polymorphic).

## (b) Duplicates

- `issue_shares` (owner 01 3.27) and `team_issue_types` (owner 03 3.6): the copies in 02 and 05 are headed "owned by ..., not defined here" and are reference-only per 99 R1/R2. No change.
- `customer_projects`: 05 3.12 is the definition; the patch heading `P1. customer_projects ...` read as a second definition and is now "P1. Roadmap restriction via `customer_projects` (reference only; defined in 3.12)".
- `extract.py` now reports true duplicates (0) separately from reference-only copies (3).

## (c) Tables without a PK (17 + 3 guessed) and result

| Table | Fix |
|---|---|
| invitation_teams | Columns table added; PK `(invitation_id, team_id)` (pure join table) |
| config_epochs | PK `(workspace_id)`: the PK marker sat in the Default column; Notes column added |
| oauth_tokens | full Columns table, PK `id` |
| translation_settings | PK `(workspace_id)` (1:1 extension) |
| recent_searches | surrogate `id` added (assumed); unique `(user_id, md5(query))` kept |
| doc_edit_requests | surrogate `id` added (assumed); partial unique one pending request per requester |
| kb_article_versions | surrogate `id` added (assumed); needed as FK target of `source_version_id` |
| kb_feedback | surrogate `id` added (assumed) |
| kb_deflections | surrogate `id` added (assumed) |
| doc_rooms | PK `(document_id)` |
| collab_connections | PK `(connection_id)` (UNLOGGED, ephemeral) |
| collab_tickets_used | PK `(jti)` (no workspace, replay table) |
| daily_issue_stats_team / _by_label / _by_customer, daily_issue_level_counts | composite dimension PK as stated in the prose; `workspace_id` is now a real column; no FKs by design (rollups) |
| text_conditions | not a table (JSONB schema) |

Guessed PKs (3): `instance_auth_realms`, `project_role_defaults`, `kb_event_buffer` now have declared PKs (`id`, `id`, `id bigserial`). Defect fixes found on the way: `document_links` (prose PK contained a nullable column; surrogate `id` plus two partial unique indexes) and `daily_job_runs` (PK with `coalesce(workspace_id, nil)` is not expressible; the nil uuid is now stored). `issue_events` PK `(created_at, id)` is now complete in its Columns table.

Non-`uuid id` single-column PKs are intentional exceptions to "PK id uuid" (registry or natural keys, 1:1 extensions keyed by `workspace_id`, ephemeral or instance tables): `local_credentials`, `saml_realm_config`, `auth_signing_keys`, `permission_atoms`, `oauth_auth_codes`, `instance_admins`, `team_counters`, `blueprint_trusted_keys`, `workspace_regional`, `languages`, `setting_defs`, `config_epochs`, `doc_rooms`, `collab_connections`, `collab_tickets_used`, `rule_schedules`, `rule_templates`, `gate_types`, `notification_types`, `outbox_relay_state`, `workspace_sync`, `job_kinds`, `job_schedules`, `audit_chain_heads`, `plans`, `feature_registry`, `workspace_plans`, `retention_targets`, `partition_registry`, `translation_settings`, `instance_config`, `control.tenant_databases`, `control.tenant_placements`, `control.tenant_limits`, `app.tenant_fence`, `control.tenant_realm_index`, `control.tenant_summary`.

## (d) Prose-only tables converted (86)

Each now has a `**Columns of `name`**` block (name, type, null, default, notes) with PK, unique, FK (composite tenant form), check and index lines, placed at the end of the section that holds the prose (the prose stays as the explanation). Where the prose did not state a type, nullability or default the convention default is used and the note says `(assumed ...)` (104 table rows carry such a mark). Surrogate keys, `created_at` and `updated_at` that the prose lacked are marked the same way. Nothing else was invented.

`analytics_cache`, `analytics_watermarks`, `bi_credentials`, `blueprint_trusted_keys`, `collab_chunks`, `collab_connections`, `collab_tickets_used`, `cycle_completion_items`, `cycle_completions`, `cycle_snapshots`, `daily_issue_level_counts`, `daily_issue_stats_by_customer`, `daily_issue_stats_by_label`, `daily_issue_stats_team`, `daily_job_runs`, `daily_time_stats`, `dashboard_role_templates`, `dashboard_schedule_runs`, `dashboard_schedules`, `dashboard_shares`, `dashboard_widgets`, `doc_draft_deltas`, `doc_drafts`, `doc_edit_requests`, `doc_rooms`, `doc_snapshots`, `document_comments`, `document_links`, `document_templates`, `document_versions`, `favorites`, `group_members`, `instance_auth_realms`, `instance_sessions`, `invoices`, `issue_components`, `issue_versions`, `kb_article_stats_daily`, `kb_article_versions`, `kb_audience_scopes`, `kb_categories`, `kb_daily_stats`, `kb_deflections`, `kb_event_buffer`, `kb_feedback`, `kb_search_log`, `kb_sites`, `kb_slug_redirects`, `kb_translation_groups`, `languages`, `managed_secret_versions`, `managed_secrets`, `member_capacity`, `milestones`, `oauth_auth_codes`, `oauth_tokens`, `plan_entitlements`, `project_dependencies`, `project_label_assignments`, `project_labels`, `project_members`, `project_resources`, `project_role_defaults`, `project_snapshots`, `project_subscribers`, `project_teams`, `project_templates`, `project_updates`, `recent_items`, `recent_searches`, `releases`, `retention_targets`, `saved_view_pins`, `saved_view_shares`, `saved_view_subscription_seen`, `saved_view_subscriptions`, `saved_view_user_state`, `saved_view_versions`, `subscriptions`, `translation_settings`, `usage_events`, `versions`, `voucher_redemptions`, `workspace_discounts`, `workspace_languages`, `workspace_organizations`

Checked after conversion: every converted table keeps all columns the prose named; only columns that belonged to another table or were parser noise were dropped (`oauth_tokens.instance_client_id` belongs to `oauth_grants`; `plan_entitlements.aliases/owner_domain` belong to `feature_registry`; `daily_time_stats.issue_id/seconds/started_on` come from `worklogs`; `daily_issue_stats_team.status_id/project_id/assignee_id`; `daily_issue_level_counts.restricted_count`).

## (e) Tenant integrity

- **Composite FK targets**: 29 `UNIQUE (workspace_id, id)` constraints added (partitioned `notifications` uses `(workspace_id, id, created_at)` because the partition key must be in every unique). `doc_drafts` gets `unique(workspace_id, document_id, user_id)` for `doc_draft_deltas`.
- **Plain FKs to tenant parents**: 213 FKs are now composite `(workspace_id, x_id) -> x(workspace_id, id)` (plain explicit and verified inferred ones), listed as `ALTER TABLE ... ADD CONSTRAINT fk_...` in each file. User references in 04 use `(workspace_id, col) -> workspace_members(workspace_id, user_id)` as 04's own convention note says; elsewhere they stay `users(id)` (D-DB-1).
- **Justified plain FKs**: `user_prefs.default_home_ref_id` (polymorphic) and `audit_log.elevation_id` (append-only partitioned log must outlive the elevation). Both documented as no FK.
- **RLS**: all 327 tenant tables carry a policy statement or a documented mode (0 without). Instance-level tables keep "read-only to tenants".
- **created_at / updated_at**: 42 `created_at` and 14 `updated_at` columns added by `ALTER TABLE ... ADD COLUMN` (default `now()`); 53 tenant tables are exempt with a reason (rollups, caches, counters, derived rows, pure join rows with their own timestamp): `workspace_organizations`, `team_closure`, `team_counters`, `team_issue_counts`, `issue_assignees`, `issue_undo_entries`, `effective_field_configs`, `config_references`, `workspace_languages`, `config_epochs`, `project_teams`, `project_members`, `project_label_assignments`, `issue_versions`, `saved_view_subscription_seen`, `recent_items`, `daily_issue_stats`, `daily_issue_stats_team`, `daily_issue_stats_by_label`, `daily_issue_stats_by_customer`, `sla_stats_daily`, `daily_time_stats`, `analytics_watermarks`, `analytics_cache`, `daily_issue_level_counts`, `doc_rooms`, `collab_connections`, `collab_chunks`, `doc_drafts`, `kb_article_stats_daily`, `kb_daily_stats`, `template_usage_daily`, `email_loop_state`, `queue_rr_state`, `rule_scope_items`, `rule_references`, `rule_schedules`, `rule_stats_daily`, `channel_route_posts`, `workspace_sync`, `consumer_inbox`, `daily_job_runs`, `audit_chain_heads`, `audit_anchors`, `usage_counters`, `rate_limit_buckets`, `api_usage_hourly`, `translation_usage`, `account_identifiers`, `app.tenant_fence`, `control.tenant_realm_index`, `control.tenant_member_index`, `control.tenant_usage_rollup`.
- **Retention / soft delete**: no retention period was invented. The 204 tables without any statement now carry a one-line default in the decision tables (rows live and die with the parent; configuration lives until the workspace purge; rollups are kept, age limit open: D-DB-5).

## (f) FK indexes

220 `CREATE INDEX ix_<table>_<col> ON <table> (workspace_id, <col>) [WHERE <col> IS NOT NULL]` statements added (partial when the column is nullable); each is annotated with the query it serves (parent delete check and the children list of the parent). Exempt, documented (105 FKs): references to never-deleted registry parents (`languages`, `plans`, `feature_registry`, `licenses`, `gate_types`, `notification_types`, `instance_auth_realms`, `organizations`, control-plane tables) and audit/actor columns pointing at `users` or `workspace_members` (`*_by_id`, `*_by_user_id`), which the `reassign_user` batch serves (D-DB-2). The audit counts an FK as covered when an index or key starts with its first non-tenant column.

## (g) Inferred FKs and polymorphic references

- 271 inferred FKs before; **0 unverified** now. 164 were verified as real relationships and promoted (composite tenant FK, plain FK to `users(id)`, or plain FK to an instance-level parent); 56 disappeared because the prose conversion made them explicit.
- **45 intentionally unconstrained** (rollup, append-only, partitioned or cache tables whose rows must outlive the row they point at): `issue_events.on_behalf_of_user_id`, `project_snapshots.security_level_id`, `cycle_snapshots.security_level_id`, `daily_issue_stats.team_id`, `daily_issue_stats.project_id`, `daily_issue_stats.issue_type_id`, `daily_issue_stats.status_id`, `daily_issue_stats.security_level_id`, `daily_issue_stats_team.team_id`, `daily_issue_stats_team.issue_type_id`, `daily_issue_stats_team.security_level_id`, `daily_issue_stats_by_label.team_id`, `daily_issue_stats_by_label.label_id`, `daily_issue_stats_by_label.security_level_id`, `daily_issue_stats_by_customer.customer_id`, `daily_issue_stats_by_customer.team_id`, `daily_issue_stats_by_customer.security_level_id`, `sla_stats_daily.team_id`, `sla_stats_daily.customer_id`, `sla_stats_daily.security_level_id`, `daily_time_stats.user_id`, `daily_time_stats.team_id`, `daily_time_stats.project_id`, `daily_time_stats.issue_type_id`, `daily_time_stats.customer_id`, `daily_time_stats.security_level_id`, `daily_issue_level_counts.security_level_id`, `daily_issue_level_counts.team_id`, `daily_issue_level_counts.issue_type_id`, `doc_updates.user_id`, `kb_search_log.user_id`, `template_usage_daily.team_id`, `template_usage_daily.user_id`, `rule_runs.parent_run_id`, `rule_stats_daily.rule_id`, `integration_event_receipts.integration_id`, `mcp_usage_log.user_id`, `notifications.issue_id`, `notification_deliveries.user_id`, `change_log.security_level_id`, `audit_log.on_behalf_of_user_id`, `api_usage_hourly.user_id`, `embeddings.team_id`, `embeddings.security_level_id`, `control.tenant_member_index.user_id`.
- **6 not an FK** (text identifiers from other systems): `incoming_webhook_receipts.webhook_id`, `user_integration_accounts.external_user_id`, `chat_conversation_refs.external_user_id`, `import_placeholder_users.source_user_id`, `licenses.license_id`, `review_threads_sync.root_comment_id`.
- Corrected target: `import_jobs.previous_job_id` is a self reference to `import_jobs`, not `jobs`.
- **Polymorphic**: 84 pairs, all recorded in the decision tables with the reason (actor polymorphism, polymorphic scope, polymorphic target, or append-only log). No polymorphic column becomes an FK; integrity is by service or trigger plus cleanup consumers, as most notes already say.

## (h) Naming drift and enum drift

- Actor columns with the same meaning (before Nov 20 batch 14): `created_by` (10 tables), `created_by_id` (32), `created_by_user_id` (9), `creator_id` (1, `issues`, binding R5), `author_id` (5), `added_by`/`added_by_id` (4), `updated_by` (9), `last_edited_by` (1), plus 60 more `<verb>_by` / `<verb>_by_user_id` columns found by the extract scan. **D-DB-3 RESOLVED Nov 20 batch 14 as (b): renamed now to one scheme** (human-only actor = `<verb>_by_id` uuid; polymorphic actor = `<verb>_by_type` + `<verb>_by_id`). The old alias-map wording (keep) is superseded; the complete rename map, the exceptions (`author_id`, event payload and API names, worker/lease columns) and the grep proof are in `ACTOR-COLUMN-RENAME.md`.
- Time columns: `*_at` timestamptz and `*_date` date are consistent; `worklogs.started_on` and `daily_time_stats` (date) follow 02 D-issues-11, `auth_time` is the OIDC claim name, `digest_time` is a time of day. No change.
- `actor_type` list is one spelling everywhere (S9: `user, api_key, app, rule, loop, integration, sync, import, system, share_link`); `apikey` appears only inside permission atoms. Verified, no change.
- **Customer-facing visibility vocabulary differs per entity** (`issues.visibility`: `internal`/`customer_shared`; `projects`: `internal`/`customer_visible`; `comments`, `attachments`, `canned_responses`: `internal`/`external`; events and notifications: `internal`/`customer`). Consistent inside each table, but four spellings for one idea: D-DB-4.
- FK vs target type: the 6 text/uuid mismatches are provider identifiers (documented no-FK); the 2 others were parser artifacts (`added_at`).

## Decisions: all resolved (owner, Nov 20, batch 14)

| ID | Question | Picked | Result in the docs |
|---|---|---|---|
| D-DB-1 | User references in tenant tables: how strict? | (a) `users(id)` everywhere except 04 | RESOLVED, as applied |
| D-DB-2 | Index user-reference and audit FKs (105 FKs exempt)? | (a) exempt, rely on the `reassign_user` batch | RESOLVED, as applied |
| D-DB-3 | Naming drift of actor columns | **(b) rename now to one scheme** (changed from the proposed (a)) | RESOLVED: 108 columns in 86 tables or objects renamed, see `ACTOR-COLUMN-RENAME.md` |
| D-DB-4 | One spelling for customer-visibility values? | (a) keep per entity | RESOLVED, as applied |
| D-DB-5 | Age limit for rollups and `*_stats_daily` tables | (a) keep forever | RESOLVED, as applied |
| D-DB-6 | Surrogate `id` added to 6 tables | (a) surrogate uuid, marked `(assumed)` | RESOLVED, as applied |
| D-DB-7 | ON DELETE actions of promoted composite FKs | (a) `NO ACTION` plus soft delete; owners state cascades per table before the migrations | RESOLVED, as applied |
| D-DB-8 | `created_at` backfill for the 42 added columns | (a) `DEFAULT now()` at migration time | RESOLVED, as applied |
| D-DB-9 | Assumed types and nullability in the 86 converted tables | (a) accept until the schema review | RESOLVED, as applied |

## Tooling changes (so the next run stays honest)

- `db/extract.py`: drops FK arrows that are not FKs; ignores a foreign `PK(...)` sentence when the table already has PK columns; `text_conditions` is a non-table; understands the `## DB fix pass` DDL and decision tables; reports true duplicates vs reference-only copies, inferred/polymorphic decisions and a before/after table (`db/baseline-before-fixpass.json`).
- `db/audit.py` (new, read only): the checks behind this list.
- `db/README.md`: format of the fix-pass sections.
