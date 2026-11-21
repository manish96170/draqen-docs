# Actor column rename map (D-DB-3 (b), owner decision Nov 20, batch 14)

Status: **applied** across `data-model/*.md`, `features/*.md`, `ui/*.md`, `adr/`, `diagrams/`, `testing-strategy.md`, `11-data-model.md`, `db/` tooling and the work-units sources. Regenerated: `db/` (schema.json, explorer, ER, tables), `tools/work-units`, `catalogs` merge, `browser-db`. The check script is `db/check_actor_names.py`.

## The scheme (one rule)

| Case | Column(s) | Type | Used for |
|---|---|---|---|
| Human-only actor of record | `<verb>_by_id` | uuid, FK to `users(id)` or composite to `workspace_members` (D-DB-1) | `created_by_id`, `updated_by_id`, `added_by_id`, `revoked_by_id`, `last_edited_by_id`, `invited_by_id` |
| Polymorphic actor (human, API key, app, rule, system, integration, importer) | `<verb>_by_type` + `<verb>_by_id` | text (S9 `actor_type` vocabulary) + uuid null | `created_by_type`/`created_by_id`, `deleted_by_*`, `uploaded_by_*`, `granted_by_*` on `import_bypass_grants`, `published_by_*`, `added_by_*`, `started_by_*` on `control.fleet_migration_runs`, `set_by_type`/`set_by_id` on `notification_prefs`, `created_by_*` on `doc_snapshots` |
| Never used any more | `<verb>_by`, `<verb>_by_user_id`, `creator_id` | | removed |

Rules: the verb is a past participle; the suffix is always `_id`; a column holding a user id never repeats `user` in its name; polymorphic pairs keep the `_type` column next to the id. A NULL id means system, import or bootstrap, as documented per column.

## Exceptions (kept on purpose)

| Column | Where | Why it is not renamed |
|---|---|---|
| `author_id` + `author_type` | `comments`, `project_updates`, `document_comments`, `kb_article_versions`, `customer_notes` | Domain role of written content (attribution shown as `author` in UI and API, set on import "on behalf of", bot or customer authors). It is not the record actor: `project_updates` and `document_comments` also carry `created_by_type`/`created_by_id`. Rule: `author_*` only on rows holding user-visible written content; every other table uses `<verb>_by_id`. |
| `claimed_by` | `rule_schedules`, `rule_delays`, `webhook_deliveries` | text lease owner (worker id), not a user |
| `locked_by` | `jobs` | text worker id, not a user (`settings.locked_by` is a user and became `locked_by_id`); also the API field `source.locked_by` of the resolved config in F03 |
| `editable_by` | `field_configs` | jsonb role/group allow-list |
| `managed_by_type` + `managed_by_id` | `rules` | already on the polymorphic scheme (owner of the rule, not the creator) |
| `actor_user_id`, `acting_user_id`, `admin_user_id`, `on_behalf_of_user_id`, `target_user_id`, `grantee_user_id`, `grantor_user_id`, `requester_user_id`, `recipient_user_id`, `reviewer_user_id`, `owner_user_id`, `run_as_user_id`, `merged_into_user_id`, `author_user_id`, `last_user_id` | various | role or subject columns (who it is about, run as, owned by), not "who performed the write". `owner_id`, `assignee_id`, `reporter_id`, `lead_id` stay for the same reason. Event-log `actor_*` follows S9. |
| API, webhook and event payload field names | `catalogs/*`, event rows and API schemas in `features/*` | Client-facing contracts follow Linear conventions and are not changed by this pass (mapping below). OpenAPI schemas that mirrored a column one to one (admin objects such as `invited_by_user_id`) were renamed with the column. |

## DB-to-API mapping note

| DB column | API / event name | Note |
|---|---|---|
| `issues.created_by_id` (was `creator_id`) | `creator_id` in the F04 issue JSON; `creator` in filters, search, import mapping and Linear compatibility | **R5 exception handled.** Binding rule R5 (`data-model/99-reconciliation.md`) named `creator_id`; it now lists `created_by_id` (paired with `created_by_type`), reworded in place with the old name noted. Index `ix_issues_creator` keeps its name. The API layer maps `created_by_id` to `creator_id`; clients never see the DB name. |
| `comments.author_id` | `author` | unchanged |
| `<verb>_by_id` columns in event payloads | `<verb>_by` (for example `revoked_by`, `approved_by`, `requested_by`) | payload names are versioned and unchanged; the outbox serializer maps column to payload name |
| `notification_prefs.set_by_type` / `set_by_id` | `set_by` enum `user`/`admin` in `notification_prefs.updated` | F17 wording `set_by='admin'` is the column `set_by_type='admin'` |
| `created_by_type` + `created_by_id` | `created_by` (`ActorRef` object) in F05 and F14 | built from the pair |

## Rename map (table, old, new, type, reason)


| # | Table | Old | New | Type | Reason |
|---|---|---|---|---|---|
| 1 | `access_requests` | `decided_by_user_id` | `decided_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 2 | `access_review_items` | `decided_by_user_id` | `decided_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 3 | `api_keys` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 4 | `api_keys` | `revoked_by_user_id` | `revoked_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 5 | `app_users` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 6 | `archive_tombstones` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 7 | `audit_verifications` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 8 | `automation_detections` | `reviewed_by` | `reviewed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 9 | `blueprint_versions` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 10 | `config_drafts` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 11 | `config_drafts` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 12 | `control.fleet_migration_runs` | `started_by` | `started_by_type + started_by_id` | text | text "pipeline or instance admin id" became the polymorphic pair |
| 13 | `control.tenant_limits` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 14 | `control.tenant_moves` | `approved_by` | `approved_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 15 | `control.tenant_moves` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 16 | `csat_responses` | `answered_by_user_id` | `answered_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 17 | `customer_domains` | `verified_by` | `verified_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 18 | `customer_merges` | `performed_by` | `performed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 19 | `customer_merges` | `undone_by` | `undone_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 20 | `customer_projects` | `linked_by` | `linked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 21 | `customer_request_issues` | `linked_by` | `linked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 22 | `cycle_completions` | `completed_by` | `completed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 23 | `cycle_completions` | `undone_by` | `undone_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 24 | `doc_edit_requests` | `resolved_by` | `resolved_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 25 | `doc_snapshots` | `created_by` | `created_by_type + created_by_id` | text | text actor id became the polymorphic pair; compactor = system actor, id null |
| 26 | `document_comments` | `resolved_by` | `resolved_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 27 | `documents` | `last_edited_by` | `last_edited_by_id` | uuid | id suffix; last editor kept as its own verb |
| 28 | `domain_join_rules` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 29 | `domain_join_rules` | `verified_by_user_id` | `verified_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 30 | `elevations` | `approved_by_user_id` | `approved_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 31 | `email_messages` | `marked_by` | `marked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 32 | `email_suppressions` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 33 | `export_allowed_recipients` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 34 | `export_jobs` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 35 | `feature_flags` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 36 | `field_change_jobs` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 37 | `git_repo_links` | `code_access_enabled_by` | `code_access_enabled_by_id` | uuid | `_by` -> `_by_id` (06 ALTER, F29 Q1) |
| 38 | `import_bypass_grants` | `granted_by` | `granted_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 39 | `import_bypass_grants` | `revoked_by` | `revoked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 40 | `import_jobs` | `rollback_requested_by` | `rollback_requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 41 | `import_mapping_presets` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 42 | `import_placeholder_users` | `claimed_by_user_id` | `claimed_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 43 | `instance_admins` | `granted_by_user_id` | `granted_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 44 | `instance_alerts` | `acknowledged_by` | `acknowledged_by_id` | uuid | `_by` -> `_by_id` (prose-only table, console feed) |
| 45 | `instance_config` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 46 | `instance_operator_scopes` | `granted_by_user_id` | `granted_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 47 | `integrations` | `connected_by` | `connected_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 48 | `invitations` | `accepted_by_user_id` | `accepted_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 49 | `invitations` | `invited_by_user_id` | `invited_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 50 | `issue_shares` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 51 | `issue_shares` | `revoked_by_user_id` | `revoked_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 52 | `issue_versions` | `added_by` | `added_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 53 | `issues` | `creator_id` | `created_by_id` | uuid | R5 exception: binding rule R5 named creator_id; rule reworded, pairs with created_by_type |
| 54 | `jobs` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 55 | `licenses` | `installed_by` | `installed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 56 | `mcp_settings` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 57 | `notification_prefs` | `set_by` | `set_by_type` | text | values user/admin/default are a source kind, not a user; the user id is set_by_id (was set_by_user_id) |
| 58 | `notification_prefs` | `set_by_user_id` | `set_by_id` | uuid | _by_user_id -> _by_id (admin who overrode) |
| 59 | `notifications` | `marked_by` | `marked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 60 | `oauth_apps` | `approved_by_user_id` | `approved_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 61 | `oauth_apps` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 62 | `organization_grants` | `granted_by` | `granted_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 63 | `organization_grants` | `revoked_by` | `revoked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 64 | `project_members` | `added_by` | `added_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 65 | `purge_runs` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 66 | `releases` | `published_by` | `published_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 67 | `repo_review_settings` | `ai_allowed_by` | `ai_allowed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 68 | `retention_policies` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 69 | `review_guides` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 70 | `role_assignments` | `granted_by_user_id` | `granted_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 71 | `role_assignments` | `revoked_by_user_id` | `revoked_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 72 | `role_permissions` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 73 | `role_versions (API schema only)` | `published_by_user_id` | `published_by_id` | uuid | `_by_user_id` -> `_by_id` (F02 RoleVersion schema mirrors the column name) |
| 74 | `saml_certificates` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 75 | `saved_view_versions` | `changed_by` | `changed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 76 | `settings` | `locked_by` | `locked_by_id` | uuid | uuid user lock owner; jobs.locked_by is a worker id text and is not an actor |
| 77 | `settings` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 78 | `share_links` | `revoked_by` | `revoked_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 79 | `sla_policy_versions` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 80 | `status_deletion_plans` | `requested_by` | `requested_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 81 | `support_access_grants` | `consent_by_user_id` | `consent_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 82 | `support_access_grants` | `cosigned_by_user_id` | `cosigned_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 83 | `support_access_grants` | `requested_by_user_id` | `requested_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 84 | `support_access_grants` | `revoked_by_user_id` | `revoked_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 85 | `sync_conflicts` | `resolved_by` | `resolved_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 86 | `sync_connectors` | `paused_by` | `paused_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 87 | `team_key_aliases` | `retired_by_user_id` | `retired_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 88 | `team_members` | `added_by_user_id` | `added_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 89 | `teams` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 90 | `terminology` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 91 | `trial_abuse_signals` | `reviewed_by` | `reviewed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 92 | `ui_string_overrides` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 93 | `user_sessions` | `revoked_by_user_id` | `revoked_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 94 | `voucher_redemptions` | `redeemed_by` | `redeemed_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 95 | `vouchers` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 96 | `webhooks` | `include_internal_enabled_by` | `include_internal_enabled_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 97 | `webhooks` | `include_restricted_enabled_by` | `include_restricted_enabled_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 98 | `workspace_account_state` | `granted_by_user_id` | `granted_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 99 | `workspace_account_state` | `revoked_by_user_id` | `revoked_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 100 | `workspace_addons` | `disabled_by` | `disabled_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 101 | `workspace_addons` | `enabled_by` | `enabled_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 102 | `workspace_blueprint_applications` | `applied_by` | `applied_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 103 | `workspace_entitlement_overrides` | `created_by` | `created_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 104 | `workspace_members` | `invited_by_user_id` | `invited_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 105 | `workspace_members` | `removed_by_user_id` | `removed_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 106 | `workspace_members` | `suspended_by_user_id` | `suspended_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |
| 107 | `workspace_plans` | `updated_by` | `updated_by_id` | uuid | `_by` -> `_by_id` (uuid reference gets the `_id` suffix) |
| 108 | `workspaces` | `created_by_user_id` | `created_by_id` | uuid | `_by_user_id` -> `_by_id` (human-only actor, one suffix) |

**108 columns in 86 tables/objects renamed** (105 columns in 83 tables found by the schema extract, plus 3 prose-only or API-only names). Constraint names followed the columns (`fk_<table>_<col>`, for example `fk_api_keys_created_by_id`). The summary doc `11-data-model.md` lists the same columns (`rules.created_by_id`, `webhooks.created_by_id`, `customer_requests.created_by_id`, `rule_versions.published_by_id`, `role_assignments.granted_by_id`, `import_jobs.started_by_id`). Columns already on the scheme and untouched include `created_by_id`, `added_by_id`, `deleted_by_id`, `triaged_by_id`, `archived_by_id`, `resolved_by_id` (comments), `done_by_id`, `merged_by_id`, `marked_by_id` (files), `uploaded_by_*`, `published_by_*` (config_versions), `managed_by_*`.

## `reassign_user` batch job: columns it rewrites

`identity.merge_members` (job on `jobs-bulk`) calls `reassign_user(workspace_id, from, to)` across all domains. Its actor-of-record column list is now exactly the `*_by_id` columns below plus the exception `author_id` and the role columns listed in each file's "User reference columns" section (R21). Polymorphic pairs are rewritten only when the `_type` column is `user`. History tables (`audit_log`, `issue_events`) are never rewritten.


| Table | Columns |
|---|---|
| `access_requests` | `decided_by_id` |
| `access_review_items` | `decided_by_id` |
| `api_keys` | `revoked_by_id`, `created_by_id` |
| `app_users` | `created_by_id` |
| `archive_tombstones` | `requested_by_id` |
| `attachments` | `created_by_id` |
| `audit_verifications` | `requested_by_id` |
| `automation_detections` | `reviewed_by_id` |
| `bi_credentials` | `created_by_id`, `revoked_by_id` |
| `blueprint_versions` | `created_by_id` |
| `checklist_items` | `done_by_id` |
| `comments` | `author_id`, `resolved_by_id`, `deleted_by_id` |
| `config_drafts` | `created_by_id`, `updated_by_id` |
| `config_versions` | `published_by_id` |
| `control.fleet_migration_runs` | `started_by_id` |
| `control.tenant_limits` | `updated_by_id` |
| `control.tenant_moves` | `requested_by_id`, `approved_by_id` |
| `csat_responses` | `answered_by_id` |
| `custom_field_defs` | `created_by_id` |
| `customer_domains` | `verified_by_id` |
| `customer_merges` | `performed_by_id`, `undone_by_id` |
| `customer_notes` | `author_id` |
| `customer_projects` | `linked_by_id` |
| `customer_request_issues` | `linked_by_id` |
| `customer_requests` | `created_by_id` |
| `cycle_completions` | `completed_by_id`, `undone_by_id` |
| `cycles` | `created_by_id` |
| `dashboard_schedules` | `created_by_id` |
| `dashboard_shares` | `created_by_id` |
| `dashboards` | `created_by_id` |
| `doc_edit_requests` | `resolved_by_id` |
| `doc_snapshots` | `created_by_id` |
| `document_comments` | `author_id`, `resolved_by_id`, `created_by_id` |
| `document_templates` | `created_by_id` |
| `documents` | `last_edited_by_id`, `created_by_id` |
| `domain_join_rules` | `verified_by_id`, `created_by_id` |
| `elevations` | `approved_by_id` |
| `email_messages` | `created_by_id`, `marked_by_id` |
| `email_suppressions` | `created_by_id` |
| `export_allowed_recipients` | `created_by_id` |
| `export_jobs` | `requested_by_id` |
| `feature_flags` | `updated_by_id` |
| `field_change_jobs` | `requested_by_id` |
| `files` | `uploaded_by_id`, `marked_by_id` |
| `import_bypass_grants` | `granted_by_id`, `revoked_by_id`, `created_by_id` |
| `import_jobs` | `started_by_id`, `rollback_requested_by_id` |
| `import_mapping_presets` | `created_by_id` |
| `import_placeholder_users` | `claimed_by_id` |
| `instance_admins` | `granted_by_id` |
| `instance_config` | `updated_by_id` |
| `instance_operator_scopes` | `granted_by_id` |
| `integrations` | `connected_by_id` |
| `invitations` | `invited_by_id`, `accepted_by_id` |
| `issue_assignees` | `added_by_id` |
| `issue_labels` | `created_by_id` |
| `issue_merges` | `merged_by_id` |
| `issue_relations` | `created_by_id` |
| `issue_shares` | `created_by_id`, `revoked_by_id` |
| `issue_versions` | `added_by_id` |
| `issues` | `created_by_id`, `triaged_by_id`, `archived_by_id`, `deleted_by_id` |
| `jobs` | `requested_by_id` |
| `kb_article_versions` | `author_id` |
| `kb_articles` | `created_by_id` |
| `licenses` | `installed_by_id` |
| `managed_secret_versions` | `created_by_id` |
| `mcp_settings` | `updated_by_id` |
| `member_capacity` | `set_by_id` |
| `milestones` | `created_by_id` |
| `notification_prefs` | `set_by_id` |
| `notifications` | `marked_by_id` |
| `oauth_apps` | `approved_by_id`, `created_by_id` |
| `organization_grants` | `granted_by_id`, `revoked_by_id` |
| `project_dependencies` | `created_by_id` |
| `project_members` | `added_by_id` |
| `project_resources` | `created_by_id` |
| `project_templates` | `created_by_id` |
| `project_updates` | `author_id`, `created_by_id` |
| `projects` | `created_by_id` |
| `purge_runs` | `requested_by_id` |
| `releases` | `published_by_id`, `created_by_id` |
| `repo_review_settings` | `ai_allowed_by_id` |
| `retention_policies` | `updated_by_id` |
| `review_guides` | `requested_by_id` |
| `role_assignments` | `granted_by_id`, `revoked_by_id` |
| `role_permissions` | `created_by_id` |
| `rules` | `managed_by_id` |
| `saml_certificates` | `created_by_id` |
| `saved_view_shares` | `created_by_id` |
| `saved_view_versions` | `changed_by_id` |
| `saved_views` | `created_by_id` |
| `security_default_rules` | `created_by_id` |
| `security_level_members` | `added_by_id` |
| `security_level_owners` | `created_by_id` |
| `security_levels` | `created_by_id` |
| `settings` | `locked_by_id`, `updated_by_id` |
| `share_links` | `revoked_by_id`, `created_by_id` |
| `sla_policy_versions` | `created_by_id` |
| `status_deletion_plans` | `requested_by_id` |
| `support_access_grants` | `requested_by_id`, `consent_by_id`, `cosigned_by_id`, `revoked_by_id` |
| `sync_conflicts` | `resolved_by_id` |
| `sync_connectors` | `paused_by_id` |
| `team_key_aliases` | `retired_by_id` |
| `team_members` | `added_by_id` |
| `teams` | `created_by_id` |
| `terminology` | `updated_by_id` |
| `trial_abuse_signals` | `reviewed_by_id` |
| `ui_string_overrides` | `created_by_id` |
| `user_sessions` | `revoked_by_id` |
| `versions` | `created_by_id` |
| `voucher_redemptions` | `redeemed_by_id` |
| `vouchers` | `created_by_id` |
| `webhooks` | `include_internal_enabled_by_id`, `include_restricted_enabled_by_id` |
| `workflows` | `created_by_id` |
| `workspace_account_state` | `granted_by_id`, `revoked_by_id` |
| `workspace_addons` | `enabled_by_id`, `disabled_by_id` |
| `workspace_blueprint_applications` | `applied_by_id` |
| `workspace_discounts` | `created_by_id` |
| `workspace_entitlement_overrides` | `created_by_id` |
| `workspace_members` | `invited_by_id`, `suspended_by_id`, `removed_by_id` |
| `workspace_plans` | `updated_by_id` |
| `workspaces` | `created_by_id` |

158 columns in 121 tables (from `db/schema.json`).

## Verification (grep proof)

`python3 db/check_actor_names.py` scans every `*.md/csv/yaml/json/py/js` under `docs/` for the old spellings (`creator_id`, `<verb>_by`, `<verb>_by_user_id`, `set_by`, `started_by`) outside history files (`PATCH-LOG`, `DECISIONS-*`, review packs, this file, the fix list), `catalogs/` (event payloads) and the allow-list inside the script (API names listed above). Result after the rebuild:

```
old-name hits: 0
```

Allowed residuals are listed in the script: event rows in F21, `created_by` ActorRef objects (F05, F14), the F00 trace header `requested_by`, the F04 issue JSON `creator_id`, S7 prototype text. `jobs.locked_by`, `claimed_by`, `editable_by` are not old names (see exceptions). Build results: `bash db/build.sh` 29/29 explorer tests, schema 366 tables, `db/audit.py` drift: `created_by_id` 53, `added_by_id` 5, `author_id` 5, `deleted_by_id` 2, `updated_by_id` 9; no old spelling.
