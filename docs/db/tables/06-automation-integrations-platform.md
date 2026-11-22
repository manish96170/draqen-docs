# Automation, integrations, platform: table reference (139 tables)

Generated from `docs/data-model/` by `db/extract.py` + `db/generate_diagrams.py`; do not edit by hand. A `~` after a type means the type was inferred from the column name; `?` after an FK target means the FK is inferred from the column name. See [EXTRACT-REPORT](../EXTRACT-REPORT.md) for parse limits.

## Contents

[`rules`](#rules), [`rule_scope_items`](#rule_scope_items), [`rule_references`](#rule_references), [`rule_schedules`](#rule_schedules), [`rule_runs`](#rule_runs), [`rule_run_actions`](#rule_run_actions), [`rule_delays`](#rule_delays), [`rule_chain_visits`](#rule_chain_visits), [`rule_stats_daily`](#rule_stats_daily), [`rule_templates`](#rule_templates), [`gate_types`](#gate_types), [`webhooks`](#webhooks), [`webhook_teams`](#webhook_teams), [`webhook_deliveries`](#webhook_deliveries), [`webhook_event_payloads`](#webhook_event_payloads), [`incoming_webhook_endpoints`](#incoming_webhook_endpoints), [`incoming_webhook_receipts`](#incoming_webhook_receipts), [`integrations`](#integrations), [`user_integration_accounts`](#user_integration_accounts), [`integration_event_receipts`](#integration_event_receipts), [`managed_secrets`](#managed_secrets), [`managed_secret_versions`](#managed_secret_versions), [`mcp_settings`](#mcp_settings), [`mcp_usage_log`](#mcp_usage_log), [`git_repo_links`](#git_repo_links), [`git_status_mappings`](#git_status_mappings), [`git_links`](#git_links), [`chat_thread_links`](#chat_thread_links), [`chat_thread_messages`](#chat_thread_messages), [`chat_conversation_refs`](#chat_conversation_refs), [`channel_routes`](#channel_routes), [`channel_route_targets`](#channel_route_targets), [`channel_route_posts`](#channel_route_posts), [`notification_types`](#notification_types), [`notifications`](#notifications), [`notification_deliveries`](#notification_deliveries), [`notification_prefs`](#notification_prefs), [`notification_user_settings`](#notification_user_settings), [`notification_digests`](#notification_digests), [`inbox_counters`](#inbox_counters), [`push_subscriptions`](#push_subscriptions), [`reminders`](#reminders), [`jobs`](#jobs), [`outbox`](#outbox), [`outbox_relay_state`](#outbox_relay_state), [`idempotency_keys`](#idempotency_keys), [`workspace_sync`](#workspace_sync), [`change_log`](#change_log), [`consumer_inbox`](#consumer_inbox), [`job_kinds`](#job_kinds), [`job_schedules`](#job_schedules), [`daily_job_runs`](#daily_job_runs), [`import_jobs`](#import_jobs), [`import_errors`](#import_errors), [`import_mapping_presets`](#import_mapping_presets), [`import_created_entities`](#import_created_entities), [`import_placeholder_users`](#import_placeholder_users), [`import_bypass_grants`](#import_bypass_grants), [`import_bypass_grant_teams`](#import_bypass_grant_teams), [`sync_connectors`](#sync_connectors), [`sync_field_sets`](#sync_field_sets), [`sync_errors`](#sync_errors), [`sync_conflicts`](#sync_conflicts), [`sync_log`](#sync_log), [`export_jobs`](#export_jobs), [`export_schedules`](#export_schedules), [`export_allowed_recipients`](#export_allowed_recipients), [`audit_chain_heads`](#audit_chain_heads), [`audit_log`](#audit_log), [`audit_anchors`](#audit_anchors), [`audit_verifications`](#audit_verifications), [`audit_sinks`](#audit_sinks), [`plans`](#plans), [`feature_registry`](#feature_registry), [`plan_entitlements`](#plan_entitlements), [`workspace_plans`](#workspace_plans), [`workspace_entitlement_overrides`](#workspace_entitlement_overrides), [`workspace_addons`](#workspace_addons), [`licenses`](#licenses), [`usage_counters`](#usage_counters), [`rate_limit_buckets`](#rate_limit_buckets), [`rate_limit_overrides`](#rate_limit_overrides), [`usage_events`](#usage_events), [`api_usage_hourly`](#api_usage_hourly), [`vouchers`](#vouchers), [`voucher_redemptions`](#voucher_redemptions), [`workspace_discounts`](#workspace_discounts), [`seat_snapshots`](#seat_snapshots), [`billing_events`](#billing_events), [`subscriptions`](#subscriptions), [`invoices`](#invoices), [`retention_targets`](#retention_targets), [`retention_policies`](#retention_policies), [`purge_runs`](#purge_runs), [`partition_registry`](#partition_registry), [`glossaries`](#glossaries), [`glossary_entries`](#glossary_entries), [`translation_providers`](#translation_providers), [`translation_settings`](#translation_settings), [`translation_cache`](#translation_cache), [`translation_usage`](#translation_usage), [`ai_providers`](#ai_providers), [`embeddings`](#embeddings), [`feature_flags`](#feature_flags), [`instance_config`](#instance_config), [`deployment_licences`](#deployment_licences), [`workspace_account_state`](#workspace_account_state), [`ban_events`](#ban_events), [`account_identifiers`](#account_identifiers), [`trial_abuse_signals`](#trial_abuse_signals), [`automation_detections`](#automation_detections), [`git_pull_requests`](#git_pull_requests), [`git_pr_reviewers`](#git_pr_reviewers), [`review_threads_sync`](#review_threads_sync), [`review_user_state`](#review_user_state), [`review_preferences`](#review_preferences), [`repo_review_settings`](#repo_review_settings), [`review_guides`](#review_guides), [`review_cache_entries`](#review_cache_entries), [`control.tenant_databases`](#controltenant_databases), [`control.tenant_placements`](#controltenant_placements), [`control.tenant_limits`](#controltenant_limits), [`control.tenant_moves`](#controltenant_moves), [`control.fleet_migration_runs`](#controlfleet_migration_runs), [`control.fleet_migration_items`](#controlfleet_migration_items), [`tenant_data_keys`](#tenant_data_keys), [`app.tenant_fence`](#apptenant_fence), [`control.tenant_realm_index`](#controltenant_realm_index), [`control.tenant_member_index`](#controltenant_member_index), [`control.tenant_summary`](#controltenant_summary), [`control.tenant_usage_rollup`](#controltenant_usage_rollup), [`support_access_grants`](#support_access_grants), [`instance_operator_scopes`](#instance_operator_scopes), [`archive_manifests`](#archive_manifests), [`archive_runs`](#archive_runs), [`archive_tombstones`](#archive_tombstones), [`issue_external_ids`](#issue_external_ids), [`issue_archive_search`](#issue_archive_search), [`browser_store_keys`](#browser_store_keys)

### `rules`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#31-rules) (line 118, section 3.1)

**Purpose.** one automation (deterministic trigger/conditions/actions).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  | 1..120 chars |
| `description` | text | yes |  |  |  |
| `kind` | text | no | 'automation' |  | check in (`automation`,`channel_route`,`git_mapping`,`system`). Generated kinds are read-only in the rule editor (`managed_by_*`). |
| `managed_by_type` | text | yes |  |  | check in (`channel_route`,`git_status_mapping`,`blueprint`) |
| `managed_by_id` | uuid | yes |  |  | id of the generator row (no FK, polymorphic) |
| `is_enabled` | boolean | no | false |  | user switch |
| `pause_reason` | text | yes |  |  | check in (`plan_limit`,`consecutive_failures`,`owner_lost`,`broken_reference`,`admin`); non-null = engine will not run it even if `is_enabled` |
| `paused_at` | timestamptz | yes |  |  |  |
| `trigger_type` | text | no |  |  | trigger id from `catalogs/events.md` 4.3: `issue_created`, `issue_updated`, `issue_status_changed`, `issue_field_changed`, `comment_added`, `schedule`, `sla_warning`, `sla_breached`, `git_pr_event`, … |
| `definition` | jsonb | no |  |  | published definition, schema in 3.1.1 |
| `definition_schema` | smallint | no | 1 |  | mirror of `definition.v` |
| `definition_hash` | bytea | no |  |  | sha256 of canonical JSON, detects no-op publishes |
| `config_version_id` | uuid | yes |  | FK -&gt; `config_versions`.id | -&gt; `config_versions(id)` (domain 03), the published version row; null only for system-seeded rules before first publish |
| `published_version_no` | int | no | 0 |  | version number inside `config_versions` stream |
| `has_draft` | boolean | no | false |  | mirrors existence of a `config_drafts` row |
| `sort_key` | text | no |  |  | order among rules of the same `trigger_type` (drag order) |
| `stop_processing` | boolean | no | false |  | "stop processing further rules" after this one applied |
| `run_as_type` | text | no | 'system' |  | check in (`system`,`owner`,`role`) (envelope `run_as.kind`) |
| `run_as_role_id` | uuid | yes |  | FK -&gt; `roles`.id | -&gt; `roles(workspace_id,id)` (01); required when `run_as_type='role'` |
| `owner_id` | uuid | no |  | FK -&gt; `users`.id | -&gt; `users(id)`; receives failure alerts |
| `owner_lost_at` | timestamptz | yes |  |  | set when owner loses membership/permission |
| `max_chain_depth` | smallint | yes |  |  | null = workspace default (5); check 1..10 and &lt;= instance cap |
| `allow_rule_origin_events` | boolean | no | false |  | may be triggered by events whose actor is a rule |
| `consecutive_failures` | int | no | 0 |  | reset on a successful run |
| `auto_disable_after` | int | no | 10 |  | check 1..100 |
| `debug_until` | timestamptz | yes |  |  | when in the future, `no_match` evaluations are persisted (explainer) |
| `last_run_at` | timestamptz | yes |  |  |  |
| `last_run_status` | text | yes |  |  | copy of last `rule_runs.status` |
| `is_template` | boolean | no | false |  | saved as workspace template; never dispatched |
| `template_key` | text | yes |  |  | key of instance template it was created from |
| `step_count` | smallint | no | 0 |  | for limits and list |
| `action_count` | smallint | no | 0 |  | check `&lt;=` entitlement `rules.actions_per_rule` unless raised (section 3.1.2) |
| `version` | int | no | 1 |  | optimistic lock for editable metadata |
| `deleted_at` | timestamptz | yes |  |  | soft delete, purge after retention (30 d); no archive state (catalog has no `rule.archived`) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, lower(name)) WHERE deleted_at IS NULL AND NOT is_template
- **tenant composite FK**: (workspace_id, run_as_role_id) -> `roles`(workspace_id, id)
- **tenant composite FK**: (workspace_id, config_version_id) -> `config_versions`(workspace_id, id)
- **FK**: (owner_id) -> `users`(id)
- **Polymorphic ref**: (`managed_by_type`, `managed_by_id`) -> `channel_routes`, `git_status_mappings`, `blueprints`
- **CHECK** `run_as_type &lt;&gt; 'role' OR run_as_role_id IS NOT NULL`
- **CHECK** `NOT (is_template AND is_enabled)`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, trigger_type, sort_key, id | is_enabled AND pause_reason IS NULL AND deleted_at IS NULL AND NOT is_template |  | dispatcher: rules for an event (result also cached per instance 30 s, invalidated by max(updated_at) poll) |
|  | workspace_id, owner_id | deleted_at IS NULL |  | rules list filter "owner" |
|  | workspace_id, last_run_status, last_run_at desc | deleted_at IS NULL |  | list filter "last run result" |
|  | workspace_id, pause_reason | pause_reason IS NOT NULL |  | paused badge / limit page |
|  | name gin_trgm_ops |  | gin | rules list search |
|  | workspace_id, managed_by_type, managed_by_id | managed_by_id IS NOT NULL |  | generator -&gt; rule lookup |
| ix_rules_config_version_id | workspace_id, config_version_id | config_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (config_versions) |
| ix_rules_run_as_role_id | workspace_id, run_as_role_id | run_as_role_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (roles) |

- RLS: **tenant** - RLS: RLS-STD. Retention: soft delete; hard purge 30 d after `deleted_at` (policy `deleted_items`); runs keep `rule_id` logically
- Retention: soft delete; hard purge 30 d after `deleted_at` (policy `deleted_items`); runs keep `rule_id` logically
- soft delete; hard purge 30 d after `deleted_at` (policy `deleted_items`); runs keep `rule_id` logically
- Events: `rule.created`, `rule.updated`, `rule.published`, `rule.version_restored`, `rule.enabled`, `rule.disabled`, `rule.auto_disabled`, `rule.invalidated`, `rule.reordered`, `rule.deleted`, `rule.imported`, `plan_limit.override_set`, `rule.kind`
- Permission atoms: `rule.read`, `rule.create`, `rule.edit`, `rule.delete`, `rule.publish`, `rule.enable`, `rule.test`, `rule.test.live`, `rule.order.manage`, `rule.runas.system`, `rule.runas.restricted`, `rule.template.use`, `rule.limit.raise`
- JSONB columns: `definition`
- Referenced by (10): `channel_routes`, `git_status_mappings`, `incoming_webhook_endpoints`, `rule_chain_visits`, `rule_delays`, `rule_references`, `rule_runs`, `rule_schedules`, `rule_scope_items`, `rule_stats_daily`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_scope_items`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#32-rule_scope_items) (line 237, section 3.2)

**Purpose.** queryable scope of a rule.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `rule_id` | uuid | no |  | PK, FK -&gt; `rules`.id |  |
| `scope_type` | text | no |  | PK | check in (`team`,`issue_type`,`project`,`actor_group`) ; `actor_group` = fire only for changes made by members of the group (R7.6 "automations scoped to groups") |
| `scope_id` | uuid | no |  | PK | team/issue_type/project/group id; polymorphic, validated in service, tracked by `rule_references` |

- **PK** (documented): `rule_id`, `scope_type`, `scope_id`
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`scope_type`, `scope_id`) -> `teams`, `issue_types`, `projects`, `rule_references`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope_type, scope_id |  |  | (overlap checker, "rules touching this team") |

- RLS: **tenant**
- Events: `rule.updated`
- Permission atoms: `rule.edit`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_references`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#33-rule_references) (line 248, section 3.3)

**Purpose.** every entity a rule's definition/scope points at, to power "referenced field/status deleted" alerts, the `field_usage` view and delete-blocking.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `rule_id` | uuid | no |  | PK, FK -&gt; `rules`.id |  |
| `ref_type` | text | no |  | PK | check in (`field`,`custom_field`,`status`,`label`,`team`,`user`,`group`,`role`,`issue_type`,`project`,`integration`,`channel_target`,`webhook`) |
| `ref_id` | uuid | no |  | PK |  |
| `path` | text | no |  | PK | JSON pointer into definition, e.g. `/steps/1/params/status` |

- **PK** (documented): `rule_id`, `ref_type`, `ref_id`, `path`
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)
- **Polymorphic ref**: (`ref_type`, `ref_id`) -> `statuses`, `labels`, `teams`, `users`, `groups`, `roles`, `issue_types`, `projects`, `integrations`, `webhooks`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, ref_type, ref_id |  |  | Rebuilt on publish in the same tx |

- RLS: **tenant**
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_schedules`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#34-rule_schedules) (line 258, section 3.4)

**Purpose.** next-fire state for `schedule` triggers.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `rule_id` | uuid | no |  | PK, FK -&gt; `rules`.id | FK composite |
| `workspace_id` | uuid | no |  |  |  |
| `kind` | text | no |  |  | check in (`cron`,`interval`,`relative_to_field`) |
| `cron` | text | yes |  |  | 5-field cron, min granularity 5 min (instance config) |
| `timezone` | text | no | 'UTC' |  | IANA |
| `interval_s` | int | yes |  |  | check &gt;= 300 |
| `relative` | jsonb | yes |  |  | `{v:1, field:"due_date", offset:"-P1D", at:"09:00", filter:{...}}` evaluated as a bounded batch query each tick (no per-issue rows) |
| `next_fire_at` | timestamptz | yes |  |  | null when the rule is disabled/paused (kept in sync by the enable/disable path) |
| `last_tick_at` | timestamptz | yes |  |  | window start for the next relative query |
| `claimed_by` | text | yes |  |  | sweep lease |
| `claimed_until` | timestamptz | yes |  |  | sweep lease |

- **PK** (documented): `rule_id`
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_fire_at | next_fire_at IS NOT NULL |  | (SYS sweep `tick-rule-schedules` every minute; EventBridge Scheduler invokes `scheduler` which claims due row… |

- RLS: **tenant**
- Events: `rule_schedule.fired`
- JSONB columns: `relative` (v1)
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_runs`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#35-rule_runs-part-m) (line 274, section 3.5)

**Purpose.** one execution of a rule for one trigger event (history page, explainer, billing meter).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK part 1 |
| `created_at` | timestamptz | no | now() | PK | PK part 2, partition key; set to trigger event time for idempotent re-insert |
| `workspace_id` | uuid | no |  |  |  |
| `rule_id` | uuid | no |  |  | logical ref |
| `rule_version_no` | int | no |  |  | `rules.published_version_no` at execution time |
| `config_version_id` | uuid | yes |  |  | logical ref |
| `trigger_type` | text | no |  |  |  |
| `trigger_event_id` | uuid | yes |  |  | `issue_events.id` / outbox event id; "link to trigger event" |
| `subject_type` | text | yes |  |  | `issue`,`comment`,`project`,`cycle`,... |
| `subject_id` | uuid | yes |  |  |  |
| `chain_id` | uuid | no |  |  | root event chain (loop guard) |
| `chain_depth` | smallint | no | 0 |  |  |
| `parent_run_id` | uuid | yes |  |  | run whose action produced the trigger event |
| `actor_type` | text | no |  |  | effective actor of the run (`rule`, id = rule id) |
| `actor_id` | uuid | yes |  |  | effective actor of the run (`rule`, id = rule id) |
| `caused_by_actor_type` | text | yes |  |  | who made the change that triggered it |
| `caused_by_actor_id` | uuid | yes |  |  | who made the change that triggered it |
| `run_as_type` | text | no |  |  | resolved value |
| `status` | text | no |  |  | check in (`running`,`applied`,`partial`,`error`,`blocked_loop`,`blocked_limit`,`waiting`,`canceled`,`dry_run`,`skipped_no_match`); `skipped_no_match` persisted only when `debug_until` active or dry r… |
| `skip_reason` | text | yes |  |  | check in (`depth`,`reentry`,`origin`,`disabled`,`limit_throttled`,`cascade_cycle`) (events.md `rule_run.skipped`); set when status is `blocked_*`; `blocked_loop` = `depth`/`reentry`/`origin`/`cascade… |
| `is_dry_run` | boolean | no | false |  | test mode: no side effects, not counted |
| `counted_toward_quota` | boolean | no | false |  | informational: true when this evaluation was counted in the quota (all non-dry-run persisted rows; D-auto-1 answer). The quota itself is read from `usage_counters` (3.5.1), not from this column, beca… |
| `conditions_trace` | jsonb | yes |  |  | `{v:1, nodes:[{id, kind, result:true |
| `duration_ms` | int | yes |  |  |  |
| `error_code` | text | yes |  |  | message truncated to 2 KB |
| `error_message` | text | yes |  |  | message truncated to 2 KB |
| `finished_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`, `created_at`
- **Unique** (workspace_id, id, created_at)
- **Polymorphic ref**: (`subject_type`, `subject_id`) -> `issues`, `comments`, `projects`, `cycles`
- **Polymorphic ref**: (`actor_type`, `actor_id`) -> `rules`
- **Polymorphic ref**: (`caused_by_actor_type`, `caused_by_actor_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, rule_id, created_at desc, id desc |  |  | per-rule run history (keyset) |
|  | workspace_id, created_at desc, id desc |  |  | global run history |
|  | workspace_id, status, created_at desc | status IN ('error','partial','blocked_loop','blocked_limit') |  | failure filter, owner alert badge |
|  | workspace_id, trigger_event_id |  |  | event -&gt; "which rules ran" |
|  | chain_id |  |  | chain inspection / debugging |
|  | workspace_id, subject_type, subject_id, created_at desc |  |  | "automations that touched this issue", explainer lookup (F18) |
|  | workspace_id, rule_id, created_at desc, id desc | status IN ('error','partial','blocked_loop','blocked_limit') |  | per-rule failure filter (F18) |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Partitioning: partition horizon stays 90 days
- Retention: 90 days via partition drop (policy `rule_runs`, configurable per plan, min 7 d)
- Events: `rule_run.completed`, `rule_run.failed`, `rule_run.skipped`, `rule_run.dry_run_completed`
- Permission atoms: `rule.run.read`, `rule.test`, `rule.test.live`
- JSONB columns: `conditions_trace` (v1)
- Referenced by (1): `rule_run_actions`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_run_actions`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#36-rule_run_actions-part-m-same-created_at-as-parent-run) (line 323, section 3.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK part 1 |
| `created_at` | timestamptz | no |  | PK, FK -&gt; `rule_runs`.created_at | = parent run `created_at`; PK part 2 |
| `workspace_id` | uuid | no |  |  |  |
| `run_id` | uuid | no |  | FK -&gt; `rule_runs`.id |  |
| `seq` | smallint | no |  |  | 0-based order inside the run |
| `step_id` | text | no |  |  | node id in definition |
| `action_type` | text | no |  |  | registry key, or `condition`/`delay` for trace rows |
| `target_type` | text | yes |  |  | entity changed |
| `target_id` | uuid | yes |  |  | entity changed |
| `status` | text | no |  |  | check in (`applied`,`skipped`,`error`,`simulated`) |
| `before` | jsonb | yes |  |  | `{field: value}` capped 8 KB (truncated flag) |
| `after` | jsonb | yes |  |  | same |
| `result` | jsonb | yes |  |  | e.g. created issue id, webhook delivery id |
| `error_code` | text | yes |  |  |  |
| `error_message` | text | yes |  |  |  |
| `duration_ms` | int | yes |  |  |  |

- **PK** (documented): `id`, `created_at`
- **Unique** (run_id, seq, created_at)
- **tenant composite FK**: (workspace_id, run_id, created_at) -> `rule_runs`(workspace_id, id, created_at) ON DELETE CASCADE
- **Polymorphic ref**: (`target_type`, `target_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, run_id, seq |  |  | (run detail) |
|  | workspace_id, target_type, target_id, created_at desc |  |  | (issue "automations that touched this") |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- JSONB columns: `before`, `after`, `result`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_delays`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#37-rule_delays) (line 342, section 3.7)

**Purpose.** pending delay steps; scheduler resumes them.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `rule_id` | uuid | no |  | FK -&gt; `rules`.id | composite FK -&gt; rules |
| `rule_version_no` | int | no |  |  | resume uses the version that created it (`config_versions`), unless rule disabled |
| `run_id` | uuid | no |  |  | logical ref to originating run |
| `run_created_at` | timestamptz | no |  |  | logical ref to originating run |
| `step_id` | text | no |  |  | the delay node |
| `resume_path` | text | no |  |  | JSON pointer of the first node after the delay |
| `subject_type` | text | no |  |  | usually issue |
| `subject_id` | uuid | no |  |  | usually issue |
| `trigger_event_id` | uuid | yes |  |  |  |
| `context` | jsonb | no |  |  | snapshot for smart values: `{v:1, trigger:{...}, actor:{...}}`, cap 16 KB |
| `chain_id` | uuid | no |  |  |  |
| `chain_depth` | smallint | no |  |  |  |
| `recheck` | boolean | no | true |  |  |
| `resume_at` | timestamptz | no |  |  | check `resume_at &lt;= created_at + 365 days` and `&lt;=` effective max delay (catalog name `rule_delays.resume_at`) |
| `state` | text | no | 'pending' |  | check in (`pending`,`claimed`,`fired`,`canceled`,`expired`,`error`) |
| `claimed_by` | text | yes |  |  | lease for the resume worker |
| `claimed_until` | timestamptz | yes |  |  | lease for the resume worker |
| `fired_at` | timestamptz | yes |  |  |  |
| `cancel_reason` | text | yes |  |  | check in (`condition_false`,`rule_disabled`,`rule_changed`,`issue_deleted`,`manual`,`expired`) (events.md `rule_delay.canceled`) |
| `external_schedule_id` | text | yes |  |  | optional EventBridge one-shot id; default is the 1-minute sweep |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (run_id, step_id)
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)
- **Polymorphic ref**: (`subject_type`, `subject_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | resume_at | state='pending' |  | (`tick-rule-delays`, SYS) |
|  | workspace_id, rule_id, state |  |  |  |
|  | workspace_id, subject_type, subject_id | state='pending' |  | (cancel when subject deleted / done) |

- RLS: **tenant**
- Retention: resolved rows purged 30 d after `fired_at`/cancel
- Events: `rule_delay.scheduled`, `rule_delay.fired`, `rule_delay.canceled`, `rule.published`
- JSONB columns: `context` (v1)
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_chain_visits`

domain `automation-integrations-platform` · scope **tenant** · tags: `ephemeral`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#38-rule_chain_visits-unlogged-loop-guard) (line 366, section 3.8)

**Purpose.** block same-rule re-entry within one causal chain and record depth.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `chain_id` | uuid | no |  | PK |  |
| `rule_id` | uuid | no |  | PK, FK -&gt; `rules`.id |  |
| `workspace_id` | uuid | no |  |  |  |
| `depth` | smallint | no |  |  |  |
| `created_at` | timestamptz | no |  |  | default now() |

- **PK** (documented): `chain_id`, `rule_id`
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | created_at |  |  | for purge (job deletes rows older than 1 h; crash loses nothing important because depth also rides in payload… |
| ix_rule_chain_visits_rule_id | workspace_id, rule_id |  |  | FK support: parent delete check and the children list of the parent (rules) |

- RLS: **tenant**
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_stats_daily`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#39-rule_stats_daily) (line 377, section 3.9)

**Purpose.** cheap list/usage counters without scanning `rule_runs`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `rule_id` | uuid | no |  | PK |  |
| `day` | date | no |  | PK |  |
| `runs` | int | no | 0 |  |  |
| `errors` | int | no | 0 |  |  |
| `blocked` | int | no | 0 |  |  |
| `actions` | int | no | 0 |  |  |
| `total_ms` | bigint | no | 0 |  |  |

- **PK** (documented): `rule_id`, `day`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, day |  |  |  |

- RLS: **tenant**
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `rule_templates`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#310-rule_templates-inst-ro) (line 387, section 3.10)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | e.g. `pr_opened_in_review`, `parent_done_when_children_done` |
| `name_i18n` | jsonb | no |  |  | `{ "en": "...", "es": "..." }` |
| `description_i18n` | jsonb | no |  |  |  |
| `category` | text | no |  |  | `support`,`dev`,`hygiene`,`sla` |
| `definition` | jsonb | no |  |  | same schema as 3.1.1 with `{{param.*}}` placeholders |
| `params_schema` | jsonb | yes |  |  | JSON Schema of fill-in parameters (status pickers etc.) |
| `min_plan` | text | no |  |  | plan key |
| `position` | int | no |  |  |  |

- **PK** (documented): `key`

- RLS: **instance-readonly**
- JSONB columns: `name_i18n`, `description_i18n`, `definition`, `params_schema`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `gate_types`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#311-gate_types-inst-ro) (line 400, section 3.11)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | `required_fields`, `role_in`, `pr_merged`, `comment_required` (seeded; later types need no schema change) |
| `params_schema` | jsonb | no |  |  | JSON Schema of `workflow_gates.config` (the four schemas in 03 section 3.5), versioned by `schema_version` |
| `schema_version` | int | no |  |  | current version; 03 stores `config_schema_version` |
| `message_key` | text | no |  |  | i18n key of default failure message (overridden by `workflow_gates.message_i18n`) |
| `requires_entitlement` | text | yes |  |  | canonical entitlement key checked at publish: `integrations_git` for `pr_merged`, null otherwise (03 `Gate.RequiresEntitlement`) |
| `applicable_on` | text[] | no |  |  | `{transition}` or `{transition,create}` (03 `Gate.ApplicableOn`) |
| `is_builtin` | boolean | no |  |  |  |

- **PK** (documented): `key`

- RLS: **instance-readonly**
- Events: `gate.failed`, `gate.bypassed`, `import.bypass_gates`
- JSONB columns: `params_schema`
- Referenced by (1): `workflow_gates`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `webhooks`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#41-webhooks-outbound) (line 415, section 4.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `url` | text | no |  |  | check `url ~ '^https://'` unless instance config `webhooks.allow_http` (dev) ; max 2048; SSRF-validated at create and at send (no private ranges unless on-prem config allows) |
| `resource_types` | text[] | no |  |  | check not empty and `&lt;@` the catalog (events.md 4.1: `Issue,Comment,Reaction,IssueLabel,Attachment,Project,ProjectUpdate,Document,Cycle,Customer,CustomerRequest,User,IssueSLA,OAuthApp,Release,Compone… |
| `all_public_teams` | boolean | no | true |  | false = only `webhook_teams` |
| `include_internal` | boolean | no | false |  | opt-in internal comments/hidden fields |
| `include_internal_enabled_by_id` | uuid | yes |  | FK -&gt; `users`.id? | check: non-null when `include_internal` |
| `include_internal_enabled_at` | timestamptz | yes |  |  |  |
| `internal_enabler_lost_access` | boolean | no | false |  | R2-S7: set when `include_internal_enabled_by_id` no longer holds `webhook.internal.enable` or the policy `allow_internal_optin` no longer allows it (re-checked at fan-out, at every send and at redeli… |
| `include_restricted` | boolean | no | false |  | opt-in (S1): deliver events of issues that carry a `security_level_id` (02). Default false: such events are suppressed for this webhook |
| `include_restricted_enabled_by_id` | uuid | yes |  | FK -&gt; `users`.id? | check: non-null when `include_restricted`; the enabling user must hold `webhook.manage` and be able to see every level they cover (level member or `security.level.override`) |
| `include_restricted_enabled_at` | timestamptz | yes |  |  |  |
| `suppressed_restricted_count` | bigint | no | 0 |  | events dropped because of a security level (hourly aggregate written to the audit log) |
| `last_suppressed_restricted_at` | timestamptz | yes |  |  |  |
| `is_enabled` | boolean | no | true |  |  |
| `status` | text | no | 'active' |  | check in (`active`,`disabled_manual`,`disabled_failures`) |
| `disabled_reason` | text | yes |  |  | `failures`, `manual`, `owner_removed` (R2-S7: set when the creator or an enabler is removed or suspended and an opt-in was set) |
| `disabled_at` | timestamptz | yes |  |  |  |
| `secret_enc` | bytea | no |  |  | envelope-encrypted HMAC secret (4.1.1) |
| `secret_dek_wrapped` | bytea | no |  |  | KMS-wrapped data key |
| `secret_kek_id` | text | no |  |  | KMS key id / `local:&lt;id&gt;` on-prem |
| `secret_last4` | text | no |  |  | shown in UI after the one-time reveal |
| `secret_rotated_at` | timestamptz | no | now() |  |  |
| `previous_secret_enc` | bytea | yes |  |  | second signature header valid for 24 h after rotation |
| `previous_secret_dek_wrapped` | bytea | yes |  |  | second signature header valid for 24 h after rotation |
| `previous_secret_expires_at` | timestamptz | yes |  |  |  |
| `custom_headers_enc` | bytea | yes |  |  | optional auth headers (envelope), count &lt;= 5 |
| `timeout_ms` | int | no | 5000 |  | check 1000..5000 |
| `consecutive_failures` | int | no | 0 |  | counts *exhausted* deliveries |
| `auto_disable_after` | int | no | 5 |  | D-auto-11, D-F19-7 (default 5; configurable `CHECK (auto_disable_after BETWEEN 3 AND 20)`; instance cap setting `webhooks.auto_disable_max` 20) |
| `owner_id` | uuid | no |  |  | notified on auto-disable |
| `oauth_app_id` | uuid | yes |  | FK -&gt; `oauth_apps`.id | -&gt; `oauth_apps` (01) for app-owned hooks |
| `last_delivery_at` | timestamptz | yes |  |  |  |
| `last_success_at` | timestamptz | yes |  |  |  |
| `last_failure_at` | timestamptz | yes |  |  |  |
| `version` | int | no | 1 |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, oauth_app_id) -> `oauth_apps`(workspace_id, id)
- **FK (inferred)**: (include_internal_enabled_by_id) -> `users`(id)
- **FK (inferred)**: (include_restricted_enabled_by_id) -> `users`(id)
- **CHECK** `include_internal = (include_internal_enabled_by_id IS NOT NULL)`
- **CHECK** `include_restricted = (include_restricted_enabled_by_id IS NOT NULL)`
- **CHECK** `status = 'active' OR is_enabled = false`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id | is_enabled AND deleted_at IS NULL |  | (fan-out lookup per event) |
|  | resource_types | is_enabled | gin |  |
|  | workspace_id, status |  |  |  |
|  | workspace_id, oauth_app_id | oauth_app_id IS NOT NULL |  | (F19-R2: app-owned hooks on `oauth_app.revoked`) |

- RLS: **tenant**
- Retention: soft delete, purge 30 d
- soft delete, purge 30 d
- Events: `webhook.created`, `webhook.updated`, `webhook.deleted`, `webhook.enabled`, `webhook.disabled`, `webhook.auto_disabled`, `webhook.secret_rotated`, `webhook.internal_access_changed`, `webhook.restricted_access_changed`, `webhook.restricted_suppressed`, `webhook.test_sent`
- Permission atoms: `webhook.read`, `webhook.manage`, `webhook.secret.rotate`, `webhook.internal.enable`, `webhook.redeliver`, `webhooks.max_count`
- Referenced by (2): `webhook_deliveries`, `webhook_teams`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `webhook_teams`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#42-webhook_teams) (line 464, section 4.2)

**Purpose.** PK `(webhook_id, team_id)`; FKs composite to webhooks and teams (03/01).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  |  |
| `webhook_id` | uuid | no |  | PK, FK -&gt; `webhooks`.id |  |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `webhook_id`, `team_id`
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, webhook_id) -> `webhooks`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id |  |  |  |

- RLS: **tenant**
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `webhook_deliveries`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#43-webhook_deliveries-part-m-queue--log) (line 470, section 4.3)

**Purpose.** one row per (webhook, event).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK 1; also sent as `Draqen-Delivery` |
| `created_at` | timestamptz | no |  | PK | PK 2, partition key |
| `workspace_id` | uuid | no |  |  |  |
| `webhook_id` | uuid | no |  |  | logical ref |
| `event_id` | uuid | no |  |  | source event (`issue_events.id`/outbox) |
| `event_type` | text | no |  |  | e.g. `issue.updated` |
| `resource_type` | text | no |  |  | `Issue`, ... |
| `action` | text | no |  |  | check in (`create`,`update`,`remove`,`set`,`high_risk`,`breached`,`revoked`) |
| `state` | text | no | 'pending' |  | check in (`pending`,`delivering`,`succeeded`,`retry_scheduled`,`dead`,`canceled`); `dead` = all attempts exhausted (UI label "failed") |
| `attempt` | smallint | no | 0 |  | number of attempts made; max 4 (initial + 1m, 1h, 6h) |
| `max_attempts` | smallint | no | 4 |  |  |
| `next_attempt_at` | timestamptz | yes |  |  | null when terminal |
| `payload` | jsonb | yes |  |  | **D-03 (batch 15):** no longer stored in clear. Null for every new row; the shared `webhook_event_payloads.payload_enc` holds the body. Kept nullable only for blanked rows (retention) and rows writte… |
| `payload_ref` | uuid | no |  |  | R2-O7: logical ref to the shared projected body in `webhook_event_payloads` (4.3a); with `created_at` (the event time, equal on both rows) it identifies the shared row. The body, `payload_kek_id` and… |
| `webhook_timestamp` | timestamptz | no |  |  | R2-O7: projection time, merged into the JSON at send time in a fixed field order so the body stays byte-identical across retries; a redelivery gets a fresh value |
| `includes_internal` | boolean | no | false |  | **D-03:** the body contains data projected under `include_internal`; readers without `webhook.internal.enable` get the payload redacted |
| `includes_restricted` | boolean | no | false |  | **D-03:** the body contains security-level data (`include_restricted`); readers without access to the level get it redacted |
| `payload_sha256` | bytea | no |  |  | sha256 of the exact bytes sent |
| `is_test` | boolean | no | false |  | test event button |
| `redelivery_of` | uuid | yes |  |  | original delivery id |
| `redelivery_seq` | smallint | no | 0 |  | F19-R1: 0 for the first delivery (`id = uuidv5(webhook_id, event_id)`); each manual redelivery increments it on the new row and uses `id = uuidv5(webhook_id, event_id \|\| ':r' \|\| redelivery_seq)`; `we… |
| `response_status` | int | yes |  |  | last attempt |
| `response_ms` | int | yes |  |  |  |
| `response_excerpt` | text | yes |  |  | first 1 KB; redacted on read unless the reader holds the same opt-in atoms as for the payload (D-03) |
| `error` | text | yes |  |  | `timeout`, `dns`, `tls`, `non_2xx`, `ssrf_blocked`, ... |
| `attempt_log` | jsonb | no | '[]' |  | bounded array (&lt;=4): `[{n,at,status,ms,error}]` |
| `delivered_at` | timestamptz | yes |  |  |  |
| `claimed_by` | text | yes |  |  | lease |
| `claimed_until` | timestamptz | yes |  |  | lease |

- **PK** (documented): `id`, `created_at`
- **Polymorphic ref**: (`event_type`, `event_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_attempt_at | state IN ('pending','retry_scheduled') |  | worker claim and 5 minute reconciliation sweep (SYS, `ClaimDue()` returns `id, created_at, workspace_id` only… |
|  | workspace_id, webhook_id, created_at desc, id desc |  |  | delivery log page (keyset) |
|  | workspace_id, webhook_id, created_at desc | state = 'dead' |  | "failed only" filter, auto-disable evaluation |
|  | workspace_id, event_id |  |  | "deliveries for this event" |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Retention: partition drop after 30 days (policy `webhook_deliveries`, range 7..90); payloads of succeeded deliveries blanked after 7 days (`payload = '{}'`, hash kept) when policy `webhook_payload_days` set
- Events: `webhook_delivery.succeeded`, `webhook_delivery.failed`, `webhook_delivery.dead`, `webhook_delivery.redelivered`
- Permission atoms: `webhook.read`, `webhook.redeliver`
- JSONB columns: `payload`, `attempt_log`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `webhook_event_payloads`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#43a-webhook_event_payloads-part-m-shared-encrypted-payload-per-event-and-audience) (line 512, section 4.3a)

**Purpose.** Purpose (R2-O7): one stored projected body per (event, resource type, audience, restricted flag), referenced by every delivery row of that audience (20 hooks no longer mean 20 encrypted copies).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK 1; `uuidv5(workspace_id, event_id \|\| ':' \|\| resource_type \|\| ':' \|\| audience \|\| ':' \|\| restricted)` so a replayed outbox message does `INSERT ... ON CONFLICT DO NOTHING` |
| `created_at` | timestamptz | no |  | PK | PK 2, partition key (event time) |
| `workspace_id` | uuid | no |  |  |  |
| `event_id` | uuid | no |  |  | source event |
| `resource_type` | text | no |  |  | `Issue`, ... |
| `audience` | text | no |  |  | check in (`customer_safe`,`internal_full`) |
| `includes_internal` | boolean | no | false |  | the body contains data projected under `include_internal` |
| `includes_restricted` | boolean | no | false |  | the body contains security-level data (restricted flag) |
| `payload_enc` | bytea | yes |  |  | AES-256-GCM envelope (KMS-wrapped DEK, `crypto.Envelope`, AAD = workspace id + this payload id) of the projected body without `webhook_timestamp` and `webhook_id`; cap 256 KB else `payload_s3_key` (o… |
| `payload_kek_id` | text | yes |  |  | key id used (rotation) |
| `payload_s3_key` | text | yes |  |  | for oversized payloads |
| `payload_blanked` | boolean | no | false |  | true after erasure or retention blanking |

- **PK** (documented): `id`, `created_at`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, event_id |  |  | (erasure and "deliveries for this event") |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Partitioning: partition key, equal to the referencing deliveries)
- Retention: partition drop with `webhook_deliveries` (policy `webhook_deliveries`)
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `incoming_webhook_endpoints`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#44-incoming_webhook_endpoints) (line 530, section 4.4)

**Purpose.** `POST /v1/webhooks/in/{rule_id}` target configuration, one per rule with an `incoming_webhook` trigger.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `rule_id` | uuid | no |  | FK -&gt; `rules`.id, UK | unique; composite FK |
| `secret_prefix` | text | no |  |  | first 8 chars for UI |
| `secret_hash` | bytea | no |  |  | sha256 of Bearer secret (constant-time compare) |
| `previous_secret_hash` | bytea | yes |  |  | grace window after rotate |
| `previous_secret_expires_at` | timestamptz | yes |  |  |  |
| `ip_allowlist` | cidr[] | no | '{}' |  | empty = any |
| `payload_mapping` | jsonb | no |  |  | schema below |
| `is_enabled` | boolean | no | true |  |  |
| `rate_limit_per_min` | int | no | 60 |  |  |
| `max_body_bytes` | int | no | 262144 |  | check &lt;= 1048576 |
| `last_received_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (rule_id)
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)

- RLS: **tenant**
- Events: `rule_endpoint.created`, `rule_endpoint.secret_rotated`, `rule_endpoint.deleted`, `rule.updated`
- Permission atoms: `rule.webhook_in.manage`
- JSONB columns: `payload_mapping` (v1)
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `incoming_webhook_receipts`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#45-incoming_webhook_receipts-part-m) (line 556, section 4.5)

**Purpose.** Index `(workspace_id, endpoint_id, created_at desc, id desc)`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK `(id, created_at)` |
| `created_at` | uuid | no |  | PK | PK `(id, created_at)` |
| `workspace_id` | uuid | no |  |  | logical ref |
| `endpoint_id` | uuid | no |  |  | logical ref |
| `webhook_id` | text | yes |  |  | value of `Webhook-Id` |
| `status` | text | no |  |  | check in (`accepted`,`duplicate`,`rejected_signature`,`rejected_ip`,`rate_limited`,`invalid_payload`,`error`) (first six = catalog `webhook_in.received.status`; `invalid_payload` covers size and mapp… |
| `http_status` | smallint | no |  |  | 202 on accepted |
| `source_ip` | inet | yes |  |  |  |
| `payload` | jsonb | yes |  |  | &lt;=256 KB, null when rejected before parse |
| `payload_sha256` | bytea | yes |  |  |  |
| `run_id` | uuid | yes |  |  | logical ref to resulting `rule_runs` |
| `error` | text | yes |  |  |  |

- **PK** (documented): `id`, `created_at`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, endpoint_id, created_at desc, id desc |  |  |  |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- JSONB columns: `payload`
- Diagram: [Rules engine and webhooks](../er/06-automation-integrations-platform-rules-webhooks.md)

### `integrations`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#51-integrations) (line 574, section 5.1)

**Purpose.** one configured connection to an external system; holds encrypted credentials.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `type` | text | no |  |  | check in (`github`,`gitlab`,`bitbucket`,`slack`,`teams`,`email_sender`,`email_inbound`,`linear`,`jira_cloud`,`jira_server`) |
| `name` | text | no |  |  |  |
| `scope_type` | text | no | 'workspace' |  | check in (`workspace`,`team`) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | composite FK; required iff `scope_type='team'` |
| `variant` | text | no | 'cloud' |  | check in (`cloud`,`self_hosted`) |
| `base_url` | text | yes |  |  | self-hosted GitLab/GHE/Bitbucket Server/Jira Server; https only |
| `custom_ca_pem` | text | yes |  |  | public CA bundle for self-hosted TLS (not secret) |
| `auth_method` | text | no |  |  | check in (`oauth`,`token`,`pat`,`app_install`,`smtp`,`ses_iam`,`sendgrid_key`,`mailgun_key`,`imap`,`api_key`) (`pat` = Jira Server/DC personal access token, Nov 17) |
| `config` | jsonb | no | '{}' |  | non-secret settings, schema per type (5.1.1) |
| `config_enc` | bytea | yes |  |  | envelope-encrypted secret JSON (5.1.2) |
| `config_dek_wrapped` | bytea | yes |  |  |  |
| `config_kek_id` | text | yes |  |  |  |
| `config_enc_version` | smallint | no | 1 |  |  |
| `secret_expires_at` | timestamptz | yes |  |  | F20-Q1: copy of `config_enc.expires_at` made on every write so the expiry-warning job (`integrations.expiry_warn`) does not decrypt rows; index below |
| `status` | text | no | 'not_setup' |  | check in (`not_setup`,`connected`,`degraded`,`error`,`needs_reauth`,`disabled`); `integration.status_changed` maps `degraded`-&gt;`degraded`, `error`/`needs_reauth`-&gt;`error` (+ `error_code`), others-&gt;`c… |
| `status_detail` | text | yes |  |  | non-secret message |
| `external_account_id` | text | yes |  |  | Slack team id / GitHub installation id / Jira cloud id |
| `external_account_name` | text | yes |  |  |  |
| `last_checked_at` | timestamptz | yes |  |  | overview card "last event" |
| `last_event_at` | timestamptz | yes |  |  | overview card "last event" |
| `last_error_at` | timestamptz | yes |  |  | overview card "last event" |
| `next_check_at` | timestamptz | yes |  |  | `tick-integrations` (IMAP poll 1 min, health/DNS 5 min); partial index `(next_check_at) WHERE next_check_at IS NOT NULL AND deleted_at IS NULL` (SYS) |
| `error_count_24h` | int | no | 0 |  |  |
| `connected_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `version` | int | no | 1 |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, type, external_account_id) WHERE external_account_id IS NOT NULL AND deleted_at IS NULL
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK (inferred)**: (connected_by_id) -> `users`(id)
- **CHECK** `(scope_type='team') = (team_id IS NOT NULL)`
- **CHECK** `variant = 'cloud' OR base_url IS NOT NULL`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, type | deleted_at IS NULL |  | (overview cards) |
|  | workspace_id, status |  |  |  |
|  | workspace_id, team_id | team_id IS NOT NULL |  |  |
|  | secret_expires_at | secret_expires_at IS NOT NULL AND deleted_at IS NULL |  | (F20-Q1, SYS) |

- RLS: **tenant**
- Retention: disconnect = soft delete + secrets nulled immediately; purge row after 30 d
- soft delete + secrets nulled immediately; purge row after 30 d
- Events: `integration.connected`, `integration.updated`, `integration.credentials_rotated`, `integration.status_changed`, `integration.disconnected`
- Permission atoms: `integration.read`, `integration.git.manage`, `integration.slack.manage`, `integration.teams.manage`, `integration.email.manage`, `integration.credentials.rotate`
- JSONB columns: `config` (v1), `config_enc`
- Referenced by (13): `channel_route_targets`, `chat_conversation_refs`, `chat_thread_links`, `email_addresses`, `email_domains`, `email_suppressions`, `git_links`, `git_pull_requests`, `git_repo_links`, `import_jobs`, `intake_sources`, `sync_connectors`, `user_integration_accounts`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `user_integration_accounts`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#52-user_integration_accounts) (line 632, section 5.2)

**Purpose.** Per-user links ("create as me", DMs, Git author mapping, connected accounts in preferences).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | -&gt; users(id) |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id | composite FK |
| `external_user_id` | text | no |  |  |  |
| `external_handle` | text | yes |  |  | `@maria`, git username |
| `token_enc` | bytea | yes |  |  | per-user OAuth token (envelope) |
| `token_dek_wrapped` | bytea | yes |  |  | per-user OAuth token (envelope) |
| `token_kek_id` | text | yes |  |  | per-user OAuth token (envelope) |
| `scopes` | text[] | no |  |  |  |
| `status` | text | no |  |  | `active`/`revoked`/`needs_reauth` |
| `linked_at` | timestamptz | no |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `token_expires_at` | timestamptz | yes |  |  |  |
| `purposes` | text[] | no | '{identity}' |  | identity \| code_read \| review_write |
| `last_refresh_error` | text | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (integration_id, user_id)
- **Unique** (integration_id, external_user_id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id |  |  | (preferences page) |

- RLS: **tenant**
- Events: `external_account.linked`, `external_account.unlinked`
- Permission atoms: `integration.account.link`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `integration_event_receipts`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#53-integration_event_receipts-part-m) (line 647, section 5.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` |  | no |  | PK | PK `(id, created_at)` |
| `created_at` |  | no |  | PK | PK `(id, created_at)` |
| `workspace_id` | uuid | no |  |  |  |
| `integration_id` | uuid | no |  |  |  |
| `provider_delivery_id` | text | no |  |  | `X-GitHub-Delivery`, `X-Gitlab-Event-UUID`, Slack `event_id` |
| `event_type` | text | no |  |  |  |
| `status` | text | no |  |  | `processed`,`duplicate`,`rejected_signature`,`ignored`,`error` |
| `payload_sha256` | bytea | no |  |  |  |
| `error` | text | yes |  |  |  |

- **PK** (documented): `id`, `created_at`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, integration_id, created_at desc |  |  |  |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `managed_secrets`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#54-managed_secrets-and-managed_secret_versions-certificates-and-keys-with-rotation) (line 662, section 5.4)

**Purpose.** **Columns of `managed_secrets`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `owner_domain` | text | no |  |  | `identity`, `integrations`, ... |
| `owner_ref` | text | no |  |  | e.g. `auth_realm:{uuid}` |
| `purpose` | text | no |  |  | CHECK in (`saml_sp_signing`,`saml_sp_encryption`,`saml_idp_signing`,`oidc_client_secret`,`generic`) |
| `status` | text | no | 'active' |  | CHECK in (`active`,`rotating`,`retired`) |
| `rotation_days` | int | yes |  |  | default 365 for SP certificates (applied by the service) |
| `expiry_warn_days` | int[] | no | '{60,30,7}' |  |  |
| `current_version_id` | uuid | no |  | FK -&gt; `managed_secret_versions`.id | composite FK managed_secret_versions, DEFERRABLE INITIALLY DEFERRED (created in the same transaction as the first version) |
| `next_version_id` | uuid | yes |  | FK -&gt; `managed_secret_versions`.id | composite FK managed_secret_versions, DEFERRABLE INITIALLY DEFERRED |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, owner_domain, owner_ref, purpose)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, next_version_id) -> `versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, current_version_id) -> `managed_secret_versions`(workspace_id, id)
- **tenant composite FK**: (workspace_id, next_version_id) -> `managed_secret_versions`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_managed_secrets_current_version_id | workspace_id, current_version_id |  |  | FK support: parent delete check and the children list of the parent (managed_secret_versions) |
| ix_managed_secrets_next_version_id | workspace_id, next_version_id | next_version_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (versions) |

- RLS: **tenant**
- Referenced by (1): `managed_secret_versions`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `managed_secret_versions`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#54-managed_secrets-and-managed_secret_versions-certificates-and-keys-with-rotation) (line 663, section 5.4)

**Purpose.** **Columns of `managed_secret_versions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `secret_id` | uuid | no |  | FK -&gt; `managed_secrets`.id, UK | composite FK managed_secrets, ON DELETE CASCADE |
| `version_no` | int | no |  |  |  |
| `status` | text | no |  |  | CHECK in (`active`,`next`,`retired`) |
| `public_cert_pem` | text | yes |  |  | certificates are public |
| `fingerprint_sha256` | text | yes |  |  | (assumed: null for non-certificate secrets) |
| `not_before` | timestamptz | yes |  |  | (assumed: null for non-certificate secrets) |
| `not_after` | timestamptz | yes |  |  | (assumed: null for non-certificate secrets) |
| `private_enc` | bytea | yes |  |  | KMS envelope (D-auto-9); NULL after the private key is destroyed (retired versions) |
| `private_dek_wrapped` | bytea | yes |  |  |  |
| `private_kek_id` | text | yes |  |  | local KEK on-prem |
| `created_by_type` | text | no | 'user' |  | actor type |
| `created_by_id` | uuid | yes |  |  | actor id |
| `activated_at` | timestamptz | yes |  |  |  |
| `retired_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (secret_id, version_no)
- **Unique** (secret_id) WHERE status='active'
- **Unique** (workspace_id, id)
- **Unique** (secret_id) WHERE status = 'active'
- **tenant composite FK**: (workspace_id, secret_id) -> `managed_secrets`(workspace_id, id) ON DELETE CASCADE
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | not_after | status IN ('active','next') |  | (expiry sweep) |

- RLS: **tenant**
- Events: `secret.rotated`, `secret.expiring`
- Permission atoms: `auth.realm.manage`, `secrets.rotate_due`, `secrets.expiry_warn`, `secrets.refresh_idp_metadata`, `secrets.purge_retired`
- Referenced by (1): `managed_secrets`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `mcp_settings`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#55-mcp_settings-f28-r1-one-row-per-workspace) (line 732, section 5.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | PK | PK, FK `workspaces` |
| `enabled` | boolean | no | false |  | master switch; entitlement `mcp` also required; absent row = disabled (rows are created lazily) |
| `tool_allowlist` | jsonb | no | read tools only; no write tool (D-05, b… |  | `{v:1, read:[...], write:[], admin:[]}` (default = every read tool, `write: []`, `admin: []`; each write tool is added one by one; new tools enter off); names validated against the compiled tool regi… |
| `include_restricted` | boolean | no | false |  | R2-S4: when false, security-level issues never reach any MCP tool (one facade `internal/mcp/facade`); turning it on needs `mcp.manage` plus an acknowledgement and is audited |
| `include_internal` | boolean | no | false |  | R2-S4: when false, internal comments and internal-only fields never reach any MCP tool; same acknowledgement and audit |
| `calls_per_hour` | int | yes |  |  | optional workspace cap below the plan cap, `&gt;= 1` |
| `version` | int | no | 1 |  | optimistic lock (`expected_version`) |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? | records who changed the settings, including the two ceiling switches |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`, `workspace_id`
- **FK (inferred)**: (updated_by_id) -> `users`(id)

- RLS: **tenant**
- Events: `mcp.settings_changed`, `mcp.manage`
- JSONB columns: `tool_allowlist` (v1)
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `mcp_usage_log`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#56-mcp_usage_log-f28-r2-part-m-monthly-on-created_at) (line 746, section 5.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | UUIDv7; PK `(id, created_at)` |
| `created_at` | timestamptz | no |  |  | partition key |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  |  | acting user (the app user for workspace keys) |
| `credential_kind` | text | no |  |  | `api_key` (audience `mcp`), `oauth` (audience `mcp`) |
| `credential_id` | uuid | yes |  |  | key or grant id |
| `client_name` | text | yes |  |  | MCP `clientInfo.name`, truncated to 80 |
| `tool` | text | no |  |  |  |
| `outcome` | text | no |  |  | `ok`,`denied_scope`,`denied_allowlist`,`denied_permission`,`not_found`,`validation_failed`,`gate_failed`,`ratelimited`,`error` |
| `duration_ms` | int | no |  |  |  |
| `cost` | int | no |  |  | complexity units charged |
| `target_count` | smallint | yes |  |  | number of resolved targets (D-05/A17, R2-S6: identifiers and argument hashes are not logged, so the log cannot reveal objects the reader may not see; debugging uses `request_id`) |
| `request_id` | text | yes |  |  | `X-Request-Id` |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at desc, id desc |  |  | (log page keyset) |
|  | workspace_id, user_id, created_at desc |  |  |  |
|  | workspace_id, tool, created_at desc |  |  |  |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Retention: 90 days by partition drop (key `mcp_usage_log`, S, registered in `partition_registry`)
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `git_repo_links`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#61-git_repo_links) (line 766, section 6.1)

**Purpose.** repository linked to a team (branch naming, default target branch, provider hook state).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id | composite FK |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id | composite FK -&gt; teams |
| `provider_repo_id` | text | no |  |  | provider's immutable id |
| `full_name` | text | no |  |  | `acme/api` |
| `web_url` | text | no |  |  |  |
| `default_branch` | text | no | 'main' |  |  |
| `target_branch` | text | no | 'main' |  | PR target default (create-PR deferred; used for branch creation base) |
| `branch_format` | text | no | '{key}-{slug}' |  | tokens: `{key}`,`{number}`,`{slug}`,`{type}`,`{assignee}`; check `branch_format ~ '\{key\}\|\{number\}'` (must carry the key) |
| `shorthand_enabled` | boolean | no | false |  | `lin123`-style matching |
| `external_hook_id` | text | yes |  |  | provider webhook id when auto-registered |
| `hook_status` | text | no | 'unknown' |  | `ok`,`missing`,`invalid_signature`,`unknown` |
| `is_active` | boolean | no | true |  |  |
| `last_event_at` | timestamptz | yes |  |  |  |
| `last_pr_poll_at` | timestamptz | yes |  |  | F20-Q5: Bitbucket Server checks poll-fallback cursor |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `code_access_enabled` | boolean | no | false |  | owner decision: admin opt-in per repository |
| `code_access_enabled_at` | timestamptz | yes |  |  |  |
| `review_enabled` | boolean | no | true |  |  |
| `reviews_synced_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (integration_id, provider_repo_id, team_id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id | is_active |  |  |
|  | integration_id, provider_repo_id |  |  | (inbound event routing) |

- RLS: **tenant**
- Events: `git_repo.linked`, `git_repo.unlinked`, `integration.updated`, `git_branch.created`
- Permission atoms: `integration.git.manage`, `team.settings.git.edit`, `git.branch.create`
- Referenced by (2): `git_links`, `git_status_mappings`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `git_status_mappings`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#62-git_status_mappings) (line 787, section 6.2)

**Purpose.** admin-facing mapping event -&gt; status per team; each row generates/owns a `rules` row (`kind='git_mapping'`, so history, limits and loop guard apply uniformly).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id |  |
| `repo_link_id` | uuid | yes |  |  | null = all repos of the team |
| `event` | text | no |  |  | check in (`branch_created`,`pr_opened`,`pr_draft_opened`,`pr_ready_for_review`,`pr_review_approved`,`pr_changes_requested`,`pr_merged`,`pr_closed_unmerged`,`checks_failed`,`checks_passed`) |
| `to_status_id` | uuid | no |  | FK -&gt; `statuses`.id | composite FK -&gt; statuses (03) |
| `from_categories` | text[] | yes |  |  | null = any; e.g. `{started,unstarted}` |
| `never_backwards` | boolean | no | true |  | do not move to an earlier status category |
| `require_all_merged` | boolean | no | true |  | F20-Q2: the `pr_merged` mapping fires only when the issue has no other open or draft PR in `git_links` |
| `respect_gates` | boolean | no | true |  | false only with audit and permission |
| `is_enabled` | boolean | no | true |  |  |
| `rule_id` | uuid | yes |  | FK -&gt; `rules`.id | generated rule |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (team_id, coalesce(repo_link_id, '00000000-0000-0…, event)
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **tenant composite FK**: (workspace_id, to_status_id) -> `statuses`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id |  |  |  |
| ix_git_status_mappings_rule_id | workspace_id, rule_id | rule_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (rules) |
| ix_git_status_mappings_to_status_id | workspace_id, to_status_id |  |  | FK support: parent delete check and the children list of the parent (statuses) |

- RLS: **tenant**
- Events: `rule.created`, `rule.updated`, `rule.enabled`, `rule.disabled`, `rule.deleted`
- Permission atoms: `team.settings.git.edit`, `integration.git.manage`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `git_links`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#63-git_links) (line 804, section 6.3)

**Purpose.** branch / PR / commit linked to an issue (issue Links tab, gate `pr_merged`, list "has PR" filter).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | composite FK -&gt; issues(workspace_id,id) ON DELETE CASCADE |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id |  |
| `repo_link_id` | uuid | yes |  |  | null if repo not linked to a team (key-matched only) |
| `provider` | text | no |  |  | `github`,`gitlab`,`bitbucket` |
| `repo_full_name` | text | no |  |  |  |
| `kind` | text | no |  |  | check in (`branch`,`pr`,`commit`) |
| `external_id` | text | no |  |  | PR number / commit sha / branch name |
| `title` | text | yes |  |  | PR title or commit subject |
| `url` | text | no |  |  |  |
| `state` | text | no |  |  | pr: `open`,`draft`,`merged`,`closed`; branch: `active`,`deleted`; commit: `n/a` |
| `head_branch` | text | yes |  |  |  |
| `base_branch` | text | yes |  |  |  |
| `author_external` | text | yes |  |  | provider login |
| `author_user_id` | uuid | yes |  | FK -&gt; `users`.id | mapped via `user_integration_accounts` |
| `review_state` | text | no | 'none' |  | `none`,`approved`,`changes_requested`,`review_requested` |
| `checks_state` | text | no | 'none' |  | `none`,`pending`,`success`,`failure`,`neutral` |
| `checks_summary` | jsonb | yes |  |  | `{v:1, total, passed, failed, items:[{name,state,url}]}` &lt;= 2 KB |
| `link_source` | text | no |  |  | `key_in_branch`,`key_in_title`,`key_in_description`,`key_in_commit`,`manual`,`created_by_draqen` |
| `opened_at` | timestamptz | yes |  |  |  |
| `merged_at` | timestamptz | yes |  |  |  |
| `closed_at` | timestamptz | yes |  |  |  |
| `last_event_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |
| `pull_request_id` | uuid | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (issue_id, integration_id, repo_full_name, kind, external_id)
- **FK**: (author_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, issue_id, kind, state |  |  | (Links tab) |
|  | integration_id, repo_full_name, kind, external_id |  |  | (webhook upsert/lookup) |
|  | workspace_id, issue_id | kind='pr' AND state='merged' |  | (`pr_merged` gate) |
|  | workspace_id, issue_id | kind='pr' AND state IN ('open','draft') |  |  |

- RLS: **tenant**
- Retention: cascades with issue; branch rows in `deleted` state purged after 90 d
- Events: `git_link.created`, `git_link.updated`, `git_link.removed`, `git_pr.opened`, `git_pr.ready_for_review`, `git_pr.review_submitted`, `git_pr.checks_changed`, `git_pr.merged`, `git_pr.closed`, `git_pr.reopened`, `git_commit.pushed`
- Permission atoms: `issue.git_link.read`, `issue.git_link.manage`
- JSONB columns: `checks_summary` (v1)
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `chat_thread_links`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#64-chat_thread_links) (line 830, section 6.4)

**Purpose.** Slack/Teams thread &lt;-&gt; issue comments sync (decided: external comments only by default; internal opt-in per mapping).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | composite FK |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id |  |
| `channel_id` | text | no |  |  |  |
| `thread_id` | text | no |  |  | Slack `thread_ts` / Teams message id |
| `sync_direction` | text | no | 'two_way' |  | `in`,`out`,`two_way` |
| `sync_internal_comments` | boolean | no | false |  |  |
| `source` | text | no |  |  | `route_post`,`message_action`,`intake`,`manual` |
| `last_synced_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (integration_id, channel_id, thread_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, issue_id |  |  |  |
|  | workspace_id, integration_id, channel_id |  |  | (F20: channel-deleted cleanup) |

- RLS: **tenant**
- Events: `chat_thread.linked`, `chat_thread.unlinked`, `chat_command.received`, `chat_message_action.received`
- Permission atoms: `integration.chat.use`
- Referenced by (1): `chat_thread_messages`
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `chat_thread_messages`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#65-chat_thread_messages-f20-q3) (line 846, section 6.5)

**Purpose.** Message id &lt;-&gt; comment id map for edit, delete and echo suppression of synced chat threads.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `thread_link_id` | uuid | no |  | FK -&gt; `chat_thread_links`.id | composite FK `(workspace_id, thread_link_id) -&gt; chat_thread_links` ON DELETE CASCADE |
| `message_id` | text | no |  |  | Slack `ts` / Teams message id |
| `comment_id` | uuid | yes |  | FK -&gt; `comments`.id | composite FK `comments(workspace_id,id)` (02) ON DELETE SET NULL |
| `direction` | text | no |  |  | check in (`out`,`in`) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, comment_id) -> `comments`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, thread_link_id) -> `chat_thread_links`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, comment_id | comment_id IS NOT NULL |  |  |
| ix_chat_thread_messages_thread_link_id | workspace_id, thread_link_id |  |  | FK support: parent delete check and the children list of the parent (chat_thread_links) |

- RLS: **tenant**
- Retention: with the thread link (cascade)
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `chat_conversation_refs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#66-chat_conversation_refs-f20-q4-teams-proactive-messaging) (line 857, section 6.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id | composite FK `integrations` |
| `kind` | text | no |  |  | check in (`channel`,`personal`) |
| `channel_id` | text | yes |  |  |  |
| `external_user_id` | text | yes |  |  |  |
| `conversation_id` | text | no |  |  |  |
| `service_url` | text | no |  |  | check `service_url ~ '^https://'` |
| `tenant_id` | text | no |  |  | Teams tenant |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | integration_id, channel_id | channel_id IS NOT NULL |  |  |
|  | integration_id, external_user_id | external_user_id IS NOT NULL |  |  |

- RLS: **tenant**
- Diagram: [Integrations and Git](../er/06-automation-integrations-platform-integrations-git.md)

### `channel_routes`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#71-channel_routes) (line 872, section 7.1)

**Purpose.** simple "post to channel(s) when text matches" page; compiles to a normal `rules` row (`kind='channel_route'`, trigger `issue.created`/`issue.updated`, one `notify` action).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `description` | text | yes |  |  |  |
| `owner_id` | uuid | no |  |  |  |
| `is_enabled` | boolean | no | true |  |  |
| `scope` | jsonb | no | '{"v":1}' |  | `{v:1, team_ids:[], project_ids:[], issue_type_ids:[]}` (empty arrays = all); mirrored into the generated rule's `rule_scope_items` |
| `trigger_events` | text[] | no | {issue.created} |  | subset of (`issue.created`,`issue.updated`) |
| `text_combine` | text | no | 'all' |  | `all` (AND) or `any` (OR) across `text_conditions` |
| `text_conditions` | jsonb | no | '{"v":1,"items":[]}' |  | schema 7.1.1 |
| `filter` | jsonb | yes |  |  | filter AST (priority, labels, customer, ...), ANDed with the text match |
| `message_template` | jsonb | no |  |  | schema 7.1.2 |
| `thread_per_issue` | boolean | no | false |  | later matches reply in the first post's thread |
| `dedupe_mode` | text | no | 'once_per_issue' |  | `once_per_issue`,`once_per_issue_per_target`,`every_match` |
| `rate_limit_per_hour` | int | no | 120 |  | per route, drops are counted in run history as `blocked_limit` |
| `rule_id` | uuid | yes |  | FK -&gt; `rules`.id, UK | generated rule (unique) |
| `version` | int | no | 1 |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, lower(name)) WHERE deleted_at IS NULL
- **Unique** (rule_id)
- **tenant composite FK**: (workspace_id, rule_id) -> `rules`(workspace_id, id)
- **CHECK** `text_combine IN ('all','any')`
- **CHECK** `jsonb_array_length(text_conditions-&gt;'items') &gt; 0 OR filter IS NOT NULL`
- **CHECK** `jsonb_array_length(text_conditions-&gt;'items') &lt;= 8`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id | is_enabled AND deleted_at IS NULL |  | unique |
| UNIQUE | rule_id |  |  |  |

- RLS: **tenant**
- Events: `channel_route.created`, `channel_route.updated`, `channel_route.deleted`, `rule.*`
- Permission atoms: `channel_route.manage`, `integration.chat.use`
- JSONB columns: `scope` (v1), `text_conditions`, `filter`, `message_template` (v1)
- Referenced by (2): `channel_route_posts`, `channel_route_targets`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `channel_route_targets`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#72-channel_route_targets) (line 930, section 7.2)

**Purpose.** Unique `(route_id, integration_id, channel_id)`; index `(workspace_id, integration_id, channel_id)` (channel deleted -&gt; mark routes broken).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `route_id` | uuid | no |  |  | composite FK ON DELETE CASCADE |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id | composite FK (type slack/teams) |
| `channel_id` | text | no |  |  |  |
| `channel_name` | text | no |  |  | snapshot for display |
| `provider_team_id` | text | yes |  |  | Teams team id |
| `audience` | text | no | 'internal' |  | `internal`,`external` (Slack Connect / shared channels flagged external) |
| `position` | smallint | no | 0 |  |  |
| `bound_security_level_ids` | uuid[] | no | '{}' |  | S1: levels this channel is bound to (set by `security.level.manage`). Posts for restricted issues are suppressed unless the issue's level is in this list (and the channel `audience` is `internal`) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (route_id, integration_id, channel_id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, integration_id, channel_id |  |  | (channel deleted -&gt; mark routes broken) |

- RLS: **tenant**
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `channel_route_posts`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#73-channel_route_posts) (line 944, section 7.3)

**Purpose.** Dedupe ledger and thread anchors.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK `(route_id, issue_id, target_id)` |
| `route_id` | uuid | no |  | PK | PK `(route_id, issue_id, target_id)` |
| `issue_id` | uuid | no |  | PK, FK -&gt; `issues`.id | PK `(route_id, issue_id, target_id)` |
| `target_id` | uuid | no |  | PK | PK `(route_id, issue_id, target_id)` |
| `message_id` | text | yes |  |  | Slack `ts` / Teams message id (thread anchor) |
| `posted_at` | timestamptz | no |  |  |  |
| `match_hash` | bytea | yes |  |  | hash of matched text, used when `dedupe_mode = every_match` to skip identical re-posts |

- **PK** (documented): `workspace_id`, `route_id`, `issue_id`, `target_id`
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | posted_at |  |  | for purge (180 days, policy `channel_route_posts`) |
| ix_channel_route_posts_issue_id | workspace_id, issue_id |  |  | FK support: parent delete check and the children list of the parent (issues) |

- RLS: **tenant**
- Events: `chat_message.posted`, `chat_message.failed`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `notification_types`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#81-notification_types-inst-ro) (line 956, section 8.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | exactly the catalog types (events.md 4.2): `mention`,`reply`,`assignment`,`status_change`,`customer_reply`,`sla_warning`,`sla_breach`,`rule_notice`,`system_notice`,`access_request`,`project_update`,`… |
| `category` | text | no |  |  | `activity`,`sla`,`automation`,`system`,`customer` |
| `default_channels` | jsonb | no |  |  | `{"inbox":true,"email":true,"slack":false,"teams":false,"push":true}` (all on by default per inbox.md except chat) |
| `lockable` | boolean | no |  |  | admin may mark mandatory (e.g. `sla_breached`) |
| `customer_visible` | boolean | no |  |  | true only for `ticket_reply`,`ticket_status`,`ticket_survey`,`release_notes` (customer notification centre, events.md section 7 R10) |
| `min_plan_channels` | jsonb | no |  |  | channel -&gt; entitlement key (F17-R6). Seed `{"slack":"chat_integrations","teams":"chat_integrations","email":null,"push":null,"inbox":null}`; a channel cell is shown locked when the key is false for t… |

- **PK** (documented): `key`

- RLS: **instance-readonly**
- JSONB columns: `default_channels`, `min_plan_channels`
- Referenced by (2): `notification_prefs`, `notifications`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `notifications`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#82-notifications-part-m) (line 968, section 8.2)

**Purpose.** PK `(id, created_at)`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK 1 |
| `created_at` | timestamptz | no |  | PK | PK 2; = source event time for idempotent insert |
| `workspace_id` | uuid | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | recipient (logical ref -&gt; users) |
| `type` | text | no |  | FK -&gt; `notification_types`.key | FK -&gt; `notification_types(key)` (instance table) |
| `issue_id` | uuid | yes |  |  | denormalised for group-by-issue |
| `subject_type` | text | yes |  |  | comment, project, sla, rule_run, import_job, export_job |
| `subject_id` | uuid | yes |  |  | comment, project, sla, rule_run, import_job, export_job |
| `group_key` | text | no |  |  | catalog 4.2: `issue:{id}`, `project:{id}`, `rule:{id}`, `access:{request_id}`, `view:{id}`, `release:{id}` or literal `system`; group-by-issue is a read-time feature |
| `actor_type` | text | yes |  |  |  |
| `actor_id` | uuid | yes |  |  |  |
| `visibility` | text | no | 'internal' |  | `internal` or `customer` (customer notification centre only shows `customer`) |
| `payload` | jsonb | no |  |  | `{v:1, summary_key, params:{...}, issue:{key,title}, actor:{name}}` render snapshot, &lt;= 2 KB |
| `source_event_id` | uuid | yes |  |  |  |
| `dedupe_key` | text | no |  |  | catalog IK `notif:{user_id}:{source_event_id}:{type}`; unique `(workspace_id, user_id, dedupe_key, created_at)` (created_at = source event time) |
| `is_mandatory` | boolean | no | false |  | pref lock applied; cannot be disabled |
| `read_at` | timestamptz | yes |  |  |  |
| `snoozed_until` | timestamptz | yes |  |  | user snooze (`H`); `tick-snooze` emits `notification.unsnoozed`. Reminders are separate rows in `reminders` (8.9) and create a `reminder` notification when due |
| `snooze_woken_at` | timestamptz | yes |  |  | set by wake sweep, triggers realtime |
| `surfaced_at` | timestamptz | no | now() |  | F17-R1: ordering key of the inbox; `= created_at` on insert, set to `now()` by the snooze wake sweep so a woken item reappears at the top without rewriting the partition key |
| `archived_at` | timestamptz | yes |  |  | archive/delete from inbox |
| `importance` | text | no | 'normal' |  | check in (`normal`,`not_important`,`keep`); `not_important` = candidate for the "delete not important" purge (14.4); `keep` = exempt from age purge and from the not-important purge |
| `marked_by_id` | uuid | yes |  | FK -&gt; `users`.id? | who set `importance` to a non-normal value (user for own rows; admins use bulk marking by type/age through `retention.cleanup`, audited) |
| `marked_at` | timestamptz | yes |  |  | who set `importance` to a non-normal value (user for own rows; admins use bulk marking by type/age through `retention.cleanup`, audited) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`, `created_at`
- **Unique** (workspace_id, id, created_at)
- **FK**: (user_id) -> `users`(id)
- **FK**: (type) -> `notification_types`(key)
- **FK (inferred)**: (marked_by_id) -> `users`(id)
- **Polymorphic ref**: (`subject_type`, `subject_id`) (targets not stated)
- **Polymorphic ref**: (`actor_type`, `actor_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, surfaced_at desc, id desc | archived_at IS NULL |  | inbox list All/Unread (read filter applied, snooze filter `snoozed_until IS NULL OR &lt;= now()` applied as post… |
|  | workspace_id, user_id, surfaced_at desc, id desc | archived_at IS NULL AND read_at IS NULL |  | Unread tab |
|  | workspace_id, user_id, snoozed_until | snoozed_until IS NOT NULL AND archived_at IS NULL |  | Snoozed tab and wake sweep |
|  | workspace_id, user_id, issue_id, created_at desc | archived_at IS NULL |  | group-by-issue expansion; "mark issue read"; unsubscribe cleanup |
|  | workspace_id, created_at | importance = 'not_important' |  | not-important purge preview and execution (14.4) |
|  | workspace_id, user_id, dedupe_key, created_at |  |  | idempotent fan-out |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Partitioning: partitions dropped after 13 months
- Retention: DELETE batches of read rows older than **60 d** (setting `retention.notification_days`, default 60, D-auto-7 answer), archived older than 30 d, unread older than 365 d; rows with `importance='keep'` are exempt from all age purge…
- Events: `notification.created`, `notification.read`, `notification.unread`, `notification.all_read`, `notification.snoozed`, `notification.unsnoozed`, `notification.archived`, `notification.deleted`
- Permission atoms: `me.notifications.manage`
- JSONB columns: `payload` (v1)
- Referenced by (1): `notification_deliveries`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `notification_deliveries`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#83-notification_deliveries-part-m-same-created_at-as-parent-notification) (line 1004, section 8.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` |  | no |  | PK | PK `(id, created_at)`; created_at = parent's |
| `created_at` |  | no |  | PK, FK -&gt; `notifications`.created_at | PK `(id, created_at)`; created_at = parent's |
| `workspace_id` | uuid | no |  |  |  |
| `notification_id` | uuid | no |  | FK -&gt; `notifications`.id | FK `(workspace_id, notification_id, created_at) -&gt; notifications(workspace_id,id,created_at) ON DELETE CASCADE` (notifications also has `unique(workspace_id,id,created_at)`) |
| `user_id` | uuid | no |  |  |  |
| `channel` | text | no |  |  | `email`,`slack`,`teams`,`push` (inbox is the notification row itself; a digest is an `email` delivery with `digest_id`) |
| `status` | text | no | 'queued' |  | `queued`,`sent`,`failed`,`suppressed_by_pref`,`suppressed_quiet_hours`,`digested`,`skipped_read` (read before send),`rate_limited`,`skipped_not_linked` (no linked chat account),`skipped_expired` (F17… |
| `scheduled_for` | timestamptz | no | now() |  | quiet hours push this forward |
| `attempts` | smallint | no | 0 |  |  |
| `provider_message_id` | text | yes |  |  |  |
| `digest_id` | uuid | yes |  | FK -&gt; `notification_digests`.id | -&gt; notification_digests |
| `error` | text | yes |  |  |  |
| `sent_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`, `created_at`
- **Unique** (notification_id, channel, created_at)
- **tenant composite FK**: (workspace_id, digest_id) -> `notification_digests`(workspace_id, id)
- **tenant composite FK**: (workspace_id, notification_id, created_at) -> `notifications`(workspace_id, id, created_at) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | scheduled_for | status='queued' |  | (sweep) |
|  | workspace_id, notification_id |  |  |  |
|  | workspace_id, user_id, created_at desc | status='digested' AND digest_id IS NULL |  | (digest builder) |
| ix_notification_deliveries_digest_id | workspace_id, digest_id | digest_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (notification_digests) |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Events: `notification.dispatched`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `notification_prefs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#84-notification_prefs) (line 1021, section 8.4)

**Purpose.** matrix type x channel at three scopes.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `scope_type` | text | no |  |  | `workspace`,`team`,`user` |
| `scope_id` | uuid | no |  |  | workspace id / team id / user id |
| `type` | text | no |  |  | notification type key |
| `channel` | text | no |  |  | `inbox`,`email`,`slack`,`teams`,`push` |
| `enabled` | boolean | no |  |  |  |
| `locked_by_admin` | boolean | no | false |  | mandatory: lower scopes cannot change |
| `set_by_type` | text | no | 'user' |  | `user`,`admin`,`default` |
| `set_by_id` | uuid | yes |  | FK -&gt; `users`.id | admin who overrode (audited) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, scope_type, scope_id, type, channel)
- **FK**: (set_by_id) -> `users`(id)
- **Polymorphic ref**: (`scope_type`, `scope_id`) -> `workspaces`, `teams`, `users`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope_type, scope_id |  |  | (matrix load) |
|  | workspace_id, type, channel | locked_by_admin |  | (fan-out locked lookup) |

- RLS: **tenant**
- Events: `notification_prefs.updated`, `notification_default.updated`
- Permission atoms: `me.notifications.manage`, `notification.defaults.manage`, `notification.override.user`, `notification.lock.manage`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `notification_user_settings`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#85-notification_user_settings) (line 1036, section 8.5)

**Purpose.** Timezone from `user_prefs` (03).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | PK | PK `(workspace_id, user_id)` |
| `user_id` | uuid | no |  | PK, FK -&gt; `users`.id | PK `(workspace_id, user_id)` |
| `digest_mode` | text | no | 'off' |  | `off`,`daily`,`weekly` |
| `digest_time` | time | no | '08:00' |  | local |
| `digest_weekday` | smallint | yes |  |  | 1..7 for weekly |
| `quiet_hours` | jsonb | no | '{"v":1,"enabled":false}' |  | `{v:1, enabled:true, start:"22:00", end:"07:00", days:[1,2,3,4,5,6,7], channels:["push","email","slack","teams"]}` |
| `snooze_defaults` | jsonb | no | presets |  | `{v:1, presets:[{"key":"1h","rel":"PT1H"},{"key":"tomorrow","at":"09:00","next_day":true}], default:"tomorrow"}` |
| `group_by_issue` | boolean | no | true |  |  |
| `muted_until` | timestamptz | yes |  |  | do-not-disturb |
| `notify_own_changes` | boolean | no | false |  | F17-R2: events 4.2 step 2, "notify me of my own changes" |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`, `workspace_id`, `user_id`
- **FK**: (user_id) -> `users`(id)

- RLS: **tenant**
- Events: `notification_prefs.updated`
- Permission atoms: `me.notifications.manage`
- JSONB columns: `quiet_hours` (v1), `snooze_defaults` (v1)
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `notification_digests`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#86-notification_digests) (line 1050, section 8.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `user_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `window_start` | timestamptz | no |  |  |  |
| `window_end` | timestamptz | no |  |  |  |
| `status` | text | no |  |  | `pending`,`sent`,`empty`,`failed` |
| `next_send_at` | timestamptz | no |  |  | pending rows only: due time in the user's timezone (`tick-digest`, 15 min) |
| `notification_count` | int | no |  |  |  |
| `job_id` | uuid | yes |  | FK -&gt; `jobs`.id |  |
| `sent_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (user_id, window_start, window_end)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, job_id) -> `jobs`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status, window_end |  |  |  |
|  | next_send_at | status='pending' |  | (SYS sweep) |
| ix_notification_digests_job_id | workspace_id, job_id | job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (jobs) |

- RLS: **tenant**
- Events: `notification.digest_sent`
- Referenced by (1): `notification_deliveries`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `inbox_counters`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#87-inbox_counters) (line 1063, section 8.7)

**Purpose.** Maintained in the same tx as notification insert/read/archive (single-row upsert; reconciled nightly by `count(*)` job).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no | PK |  |  |
| `user_id` | uuid | no | PK | FK -&gt; `users`.id |  |
| `unread_count` | int | no | 0 |  |  |
| `snoozed_count` | int | no | 0 |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **FK**: (user_id) -> `users`(id)

- RLS: **tenant**
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `push_subscriptions`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#88-push_subscriptions) (line 1072, section 8.8)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `user_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `endpoint` | text | no |  |  | Web Push endpoint URL |
| `p256dh` | text | no |  |  | public key |
| `auth_enc` | bytea | no |  |  | auth secret, envelope |
| `auth_dek_wrapped` | bytea | no |  |  | auth secret, envelope |
| `auth_kek_id` | text | no |  |  | auth secret, envelope |
| `user_agent` | text | yes |  |  | sessions/devices list |
| `device_label` | text | yes |  |  | sessions/devices list |
| `expires_at` | timestamptz | yes |  |  |  |
| `failure_count` | int | no | 0 |  | removed after 3 consecutive 404/410 |
| `last_success_at` | timestamptz | yes |  |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, endpoint)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id | revoked_at IS NULL |  | VAPID keys in `instance_config` (secret) |

- RLS: **tenant**
- Events: `push_subscription.registered`, `push_subscription.revoked`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `reminders`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#89-reminders) (line 1087, section 8.9)

**Purpose.** "remind me about this issue" (`H` on an issue; store named `reminders` in events.md 3.16).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | -&gt; `users(id)` (01); owner |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id | composite FK -&gt; `issues(workspace_id,id)` (02) ON DELETE CASCADE |
| `remind_at` | timestamptz | no |  |  |  |
| `state` | text | no | 'pending' |  | `pending`,`fired`,`canceled` |
| `note` | text | yes |  |  | &lt;= 500 chars |
| `fired_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (user_id, issue_id) WHERE state='pending'
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | remind_at | state='pending' |  | (`tick-snooze`, SYS sweep every minute) |
|  | workspace_id, user_id, state, remind_at |  |  | (my reminders list). Unique |
| UNIQUE | user_id, issue_id | state='pending' |  | (one open reminder per issue and user) |
| ix_reminders_issue_id | workspace_id, issue_id |  |  | FK support: parent delete check and the children list of the parent (issues) |

- RLS: **tenant**
- Retention: fired/canceled rows purged after 90 days
- Events: `reminder.set`, `reminder.due`, `reminder.canceled`
- Permission atoms: `me.favorites.manage`
- Diagram: [Channel routing and notifications](../er/06-automation-integrations-platform-routing-notifications.md)

### `jobs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#91-jobs) (line 1104, section 9.1)

**Purpose.** Postgres queue adapter (ADR-004, events.md 5.2) for container/on-prem mode (`cmd/worker`) and the durable record of long jobs in every mode (in AWS mode work arrives through SQS, but `jobs` still tracks import/export/report/purge state and backs the `job.*` events).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK, UK | UUIDv7 (no sequence) |
| `workspace_id` | uuid | yes |  |  | null = system job (partition mgmt, anchor, retention sweep); RLS policy allows `workspace_id IS NULL` only to `draqen_system` |
| `queue` | text | no |  |  | check in the catalog queue names: `events-webhooks`,`events-notifications`,`notify-email`,`notify-slack`,`notify-teams`,`notify-push`,`events-rules`,`events-sla`,`events-analytics`,`events-sync`,`eve… |
| `kind` | text | no |  | FK -&gt; `job_kinds`.key | FK -&gt; `job_kinds(key)` (9.8), e.g. `import.run_chunk`, `export.build`, `embeddings.upsert` |
| `payload` | jsonb | no | '{}' |  | `{v:1, ...}` handler input &lt;= 64 KB; bigger inputs go to S3 with a pointer |
| `group_key` | text | yes |  |  | ordering key in Postgres mode (`issue:&lt;id&gt;`, `webhook:&lt;id&gt;`, channel id); jobs with equal `group_key` in one queue run serially (advisory lock `hash(group_key)` at claim) |
| `priority` | smallint | no | 5 |  | 1 high .. 9 low |
| `state` | text | no | 'queued' |  | `queued`,`running`,`succeeded`,`failed`,`dead`,`canceled` |
| `run_at` | timestamptz | no | now() |  |  |
| `attempts` | smallint | no | 0 |  |  |
| `max_attempts` | smallint | no | 5 |  | default from `job_kinds`; 28.13.5 (G13): equals the SQS `maxReceiveCount` of the queue (5; a kind may lower it, never raise it) |
| `backoff_s` | int | no | 30 |  | exponential, capped 1 h |
| `locked_by` | text | yes |  |  | worker id |
| `locked_until` | timestamptz | yes |  |  | visibility timeout; reaper requeues expired |
| `heartbeat_at` | timestamptz | yes |  |  | long jobs extend `locked_until` |
| `idempotency_key` | text | yes |  |  | producer key |
| `chain_id` | uuid | yes |  |  | loop guard propagation |
| `chain_depth` | smallint | yes |  |  | loop guard propagation |
| `request_id` | text | yes |  |  | log correlation |
| `requested_by_id` | uuid | yes |  | FK -&gt; `users`.id? | user for `job.completed/failed` notices |
| `result` | jsonb | yes |  |  | small result summary |
| `last_error` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `dispatched_at` | timestamptz | yes |  |  | F00: SQS mode only; set when the row has been published to its queue. The `tick-jobs` sweep (job `system.republish_jobs`, 28.13.1) republishes `state='queued' AND dispatched_at IS NULL AND created_at… |

- **PK** (documented): `id`
- **Unique** (id)
- **Unique** (queue, coalesce(workspace_id, nil), idempotency_key) WHERE idempotency_key IS NOT NULL AND state IN
- **Unique** (workspace_id, id)
- **FK**: (kind) -> `job_kinds`(key)
- **FK (inferred)**: (requested_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | queue, priority, run_at, id | state = 'queued' |  | claim: `SELECT id ... WHERE queue=$1 AND state='queued' AND run_at &lt;= now() ORDER BY priority, run_at, id FOR… |
|  | locked_until | state = 'running' |  | reaper |
|  | workspace_id, kind, created_at desc |  |  | job history pages (import/export) |
|  | created_at | state = 'queued' AND dispatched_at IS NULL |  | SQS-mode republish sweep (F00; SYS) |

- RLS: **tenant-custom** - RLS: `USING (workspace_id = current_setting('app.workspace_id')::uuid)`; claim runs as `draqen_system`
- Retention: succeeded rows deleted after 1 day, failed/dead after 14 days (policy `jobs`), batch DELETE hourly by job `system.purge_jobs` (28.13.1; events.md D-evt-9 keeps the `job.*` event history 1 year via `job.completed/failed`)
- Events: `job.started`, `job.progress`, `job.completed`, `job.failed`, `system.dlq_message_received`
- Permission atoms: `instance.health.read`
- JSONB columns: `payload` (v1), `result`
- Referenced by (6): `export_jobs`, `field_change_jobs`, `import_jobs`, `notification_digests`, `purge_runs`, `status_deletion_plans`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `outbox`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#92-outbox-part-d) (line 1141, section 9.2)

**Purpose.** transactional outbox and the durable event record for 7 days (D-evt-1, D-evt-9).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | event id (UUIDv7); PK part 1 |
| `created_at` | timestamptz | no | now() | PK | PK part 2, daily partition key. For timer events (IK `T`) it is the due timestamp so a tick that fires twice lands in the same partition |
| `workspace_id` | uuid | yes |  |  | null only for `instance_*` events |
| `sync_id` | bigint | yes |  |  | value returned by `next_sync_id()` in this transaction (9.5); null only for instance events. **No sequence, no identity column in this table** |
| `seq` | int | no |  |  | 0,1,2... order of events inside the transaction |
| `type` | text | no |  |  | `&lt;entity&gt;.&lt;verb&gt;` exactly as in the catalogue |
| `entity_type` | text | no |  |  |  |
| `entity_id` | uuid | no |  |  |  |
| `ordering_key` | text | no |  |  | `issue:&lt;id&gt;`, `team:&lt;id&gt;`, `user:&lt;id&gt;`, `job:&lt;id&gt;`, `workspace:&lt;id&gt;` per the catalogue `OS` code; SQS FIFO group id (audit/SIEM) or `jobs.group_key` |
| `topics` | text[] | no |  |  | queue names from the generated route table (events.md 5.1); may be empty (event only stored) |
| `envelope` | jsonb | no |  |  | full envelope (events.md section 2) &lt;= 200 KB |
| `payload_ref` | text | yes |  |  | S3 key when the payload spilled |
| `idempotency_key` | text | no |  |  | max 200 chars |
| `relayed_at` | timestamptz | yes |  |  |  |
| `attempts` | smallint | no | 0 |  | relay attempts |
| `next_attempt_at` | timestamptz | yes |  |  | relay back-off |

- **PK** (documented): `id`, `created_at`
- **Unique** (workspace_id, idempotency_key, created_at)
- **Polymorphic ref**: (`entity_type`, `entity_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sync_id, seq, created_at | relayed_at IS NULL |  | (relay: `... ORDER BY workspace_id, sync_id, seq FOR UPDATE SKIP LOCKED LIMIT 100`; also the `tick-outbox` sw… |
|  | workspace_id, entity_type, entity_id, sync_id |  |  | (replay/debug, local per partition). Ordering guarantee: per `ordering_key` via |
|  | sync_id, seq |  |  | plus FIFO group where the consumer needs it (events.md D-evt-6); everything else is at-least-once, unordered |

- RLS: **tenant**
- Partitioning: PART-D: range-partitioned by day on created_at; partitions pre-created 7 days ahead (06 section 0, 14.3)
- Partitioning: daily partitions dropped 7 days after the last row was relayed** (D-evt-9; D-auto-10); a partition that still holds unrelayed rows is never dropped and raises `system.outbox_lag_alert` (an unrelayed row older than 10 min)
- Retention: **daily partitions dropped 7 days after the last row was relayed** (D-evt-9; D-auto-10); a partition that still holds unrelayed rows is never dropped and raises `system.outbox_lag_alert` (an unrelayed row older than 10 min)
- JSONB columns: `envelope`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `outbox_relay_state`

domain `automation-integrations-platform` · scope **system** · tags: `system`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#93-outbox_relay_state-sys-only) (line 1162, section 9.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `relay_name` | text | no |  | PK | e.g. `sqs-events`, `inproc-events`, `analytics` |
| `topics` | text[] | no |  |  |  |
| `leader_id` | text | yes |  |  |  |
| `lease_until` | timestamptz | yes |  |  | single active relay per name (advisory-lock alternative in Postgres mode) |
| `last_relayed_at` | timestamptz | yes |  |  |  |
| `last_relayed_ref` | jsonb | yes |  |  | `{workspace_id, sync_id, seq}` of the last relayed row (monitoring only; correctness comes from `relayed_at`) |
| `lag_seconds` | int | no |  |  | exported as metric; `system.outbox_lag_alert` above threshold |
| `paused` | boolean | no |  |  | ops switch |

- **PK** (documented): `relay_name`

- RLS: **system-only**
- JSONB columns: `last_relayed_ref`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `idempotency_keys`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#94-idempotency_keys) (line 1174, section 9.4)

**Purpose.** `Idempotency-Key` on POST/PATCH (24 h) and internal dedupe scopes (`inwh:&lt;endpoint&gt;`, `intg:&lt;integration&gt;`, `import:&lt;job&gt;`, `ext:&lt;source&gt;` for email Message-ID / git delivery ids claimed before a producer transaction).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `credential_ref` | text | no |  | PK | **D-01 (batch 15):** who sent the request: `apikey:&lt;id&gt;`, `oauth:&lt;grant_id&gt;`, `session:&lt;id&gt;` (first-party session), or `system` for internal scopes (`inwh:`, `intg:`, `import:`, `ext:`). Part of the … |
| `scope` | text | no |  | PK | `http:&lt;METHOD&gt; &lt;route template&gt;`, `inwh:&lt;id&gt;`, ... (OAuth request state no longer lives here: table `oauth_auth_requests`) |
| `key` | text | no |  | PK | client key, 1..255 chars |
| `request_hash` | bytea | no |  |  | R2-X3: sha256 over method, route template, path parameters and the RFC 8785 JCS form of the JSON body; headers excluded; absent and `null` differ (fallback if JCS does not fit rich text: raw bytes af… |
| `actor_id` | uuid | yes |  |  |  |
| `state` | text | no | 'in_progress' |  | `in_progress`,`completed` |
| `response_status` | smallint | yes |  |  |  |
| `resource_ref` | uuid | yes |  |  | R2-X3: id of the resource the request created or changed; an issue-family replay stores this instead of a body and **re-reads** the resource under the caller's predicate |
| `last_sync_id` | bigint | yes |  |  | R2-X3: replayed in the `Draqen-Sync-Id` header and the wrapper |
| `change_group_id` | uuid | yes |  |  | R2-X3 |
| `etag` | text | yes |  |  | R2-X3 |
| `chunk_results` | jsonb | yes |  |  | R2-X3: batch only, the slim result of each committed chunk of 50 (`[{chunk, status, results}]`), so a retry replays committed chunks and runs the rest |
| `response_body` | jsonb | yes |  |  | R2-X3: only for non-issue resources; &lt;= 64 KB else stored as hash only and replay returns 409 `replay_unavailable` |
| `response_headers` | jsonb | yes |  |  |  |
| `response_withheld` | boolean | no | false |  | **D-01:** true when the operation is `x-reveal-once` (webhook secret, API key, client secret, rotate): the response body is **never stored** (`response_body` stays null); a replay answers `409 replay… |
| `created_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | no | now() + interval '24 hours' |  |  |

- **PK** (documented): `workspace_id`, `credential_ref`, `scope`, `key`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | expires_at |  |  | (purge every 10 min). Claim: `INSERT ... ON CONFLICT DO NOTHING`; concurrent duplicate sees `in_progress` -&gt; … |

- RLS: **tenant**
- JSONB columns: `chunk_results`, `response_body`, `response_headers`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `workspace_sync`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#95-workspace_sync-r7) (line 1198, section 9.5)

**Purpose.** the only source of `sync_id` (events.md 1.4, D-evt-2 default (a)).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | FK `workspaces(id)` (01) |
| `last_sync_id` | bigint | no | 0 |  | highest `sync_id` committed; returned to clients as `last_sync_id` |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`

- RLS: **tenant**
- Referenced by (2): `change_log`, `outbox`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `change_log`

domain `automation-integrations-platform` · scope **tenant** · tags: `audit`, `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#96-change_log-part-m) (line 1214, section 9.6)

**Purpose.** compact invalidation record: one row per (changed entity, transaction); read by realtime/SSE, `GET /v1/events/poll?since=`, `GET /v1/sync?since=` (events.md 1.4, 4.4).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `sync_id` | bigint | no |  | PK | from `next_sync_id()` |
| `seq` | int | no |  | PK | position of the row inside the transaction |
| `entity_type` | text | no |  |  | public `type` of the SSE message (`Issue`, `Comment`, `Notification`, `Config`, `Authz`, ...) per events.md 4.4, plus `view_user_state` (F08, audience self) |
| `entity_id` | uuid | no |  |  |  |
| `action` | text | no |  |  | check in (`create`,`update`,`remove`,`revoke`) |
| `scope` | jsonb | no |  |  | `{team_id?, project_id?, issue_id?, customer_id?, user_id?, prev_team_id?, prev_security_level_id?, prev_customer_ids?}` (the `prev_*` keys are set by the emitting module on visibility-changing updat… |
| `audience` | jsonb | no |  |  | envelope `audience` (`internal`, `customer_ids`, `contact_ids`, `shared_user_ids`, `public`) |
| `security_level_id` | uuid | yes |  |  | F17-R5: copy of the subject issue's `security_level_id` (null if none); lets `Coarse` skip restricted rows for non-members cheaply; the exact check stays in hydration; no extra index |
| `channels` | text[] | no |  |  | SSE channels (`ws`,`issue:&lt;id&gt;`,`queue:&lt;team&gt;`,`inbox`,`user`,`job:&lt;id&gt;`,`sys`) |
| `created_at` | timestamptz | no |  | PK | now(); partition key |

- **PK** (documented): `workspace_id`, `sync_id`, `seq`, `created_at`
- **Polymorphic ref**: (`entity_type`, `entity_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, sync_id, seq |  |  | (poll/tail: `WHERE sync_id &gt; $1 ORDER BY sync_id, seq`, keyset) |
|  | workspace_id, entity_type, entity_id, sync_id desc |  |  | (coalescing, debug) |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Partitioning: monthly partitions dropped once older than 60 days; a client whose `since` predates the window gets `410 sync_expired`
- Retention: 30 days (D-evt-9): daily batch DELETE `created_at &lt; now() - 30 d` and monthly partitions dropped once older than 60 days; a client whose `since` predates the window gets `410 sync_expired`
- JSONB columns: `scope`, `audience`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `consumer_inbox`

domain `automation-integrations-platform` · scope **system** · tags: `partitioned`, `system`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#97-consumer_inbox-part-d) (line 1231, section 9.7)

**Purpose.** generic idempotency for consumers that have no natural unique key (`analytics`, `index`, `siem`, `cache-invalidator`); consumers with natural keys (events.md 1.5: `webhook_deliveries`, `notifications`, `rule_runs`, ...) do not use it.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `consumer` | text | no |  | PK | consumer name |
| `event_id` | uuid | no |  | PK | `outbox.id` |
| `workspace_id` | uuid | yes |  |  |  |
| `processed_at` | timestamptz | no |  | PK | now(); partition key |

- **PK** (documented): `consumer`, `event_id`, `processed_at`

- RLS: **system-only** - RLS: SYS-ONLY (consumers run as `draqen_system`, then re-enter tenant context)
- Partitioning: PART-D: range-partitioned by day on created_at; partitions pre-created 7 days ahead (06 section 0, 14.3)
- Partitioning: partitions dropped after 3 days
- Retention: partitions dropped after 3 days
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `job_kinds`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#98-job_kinds-inst-ro) (line 1241, section 9.8)

**Purpose.** Registry of job handler kinds (R18).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | `&lt;module&gt;.&lt;action&gt;`, e.g. `issues.purge_trash` |
| `queue` | text | no |  |  | default queue (one of the catalog queue names) |
| `owner_domain` | text | no |  |  | `01`..`06` (platform kinds are `06`) |
| `cadence` | text | yes |  |  | null = on demand/event-driven; else `1m`,`5m`,`10m`,`15m`,`hourly`,`daily`,`nightly`,`weekly`,`monthly` (28.13.3 widens the earlier enum by `10m`; 2 min, 60 s and 30 s values are normalised to `5m`, … |
| `schedule_slot` | text | yes |  |  | 28.13.3: for `hourly` the minute offset (`:23`), for `daily`/`nightly`/`weekly` the UTC time `HH:MM` (class I) or `local+hash` (class W); null for event-driven |
| `schedule_class` | text | yes |  |  | `T` named tick (claims due rows itself), `I` instance-wide row in `job_schedules`, `W` per-workspace rows in `job_schedules` (local hour), null = not scheduled |
| `run_mode` | text | no |  |  | `queued` (default; goes through the queue) or `inline` (runs inside the `scheduler` Lambda, &lt;= 5 s, class I/T cadence `1m`/`10m` only) |
| `max_attempts` | smallint | no |  |  | default 5 (G13); never above the queue `maxReceiveCount` |
| `timeout_s` | int | no |  |  | visibility timeout |
| `supports_dry_run` | boolean | no |  |  | default false; true for every purge kind (the Jobs page forces a dry run first, 28.13.6) |
| `retention_key` | text | yes |  |  | for purge kinds: the `retention_targets` key it enforces (28.13.2) |
| `enabled` | boolean | no |  |  | default true; mirrored by `instance_config` `jobs.kind.&lt;key&gt;.enabled` (cached 30 s) |
| `event_kind` | text | yes |  |  | value of `job.started.job.kind` in events.md 3.23 when the job is user-visible (`status_replace`, `field_convert`, `field_backfill`, `sla_recalc`, `visibility_recompute`, `search_reindex`, `embedding… |
| `description` | text | no |  |  |  |

- **PK** (documented): `key`

- RLS: **instance-readonly**
- Referenced by (1): `jobs`
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `job_schedules`

domain `automation-integrations-platform` · scope **system** · tags: `system`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#98a-job_schedules-sys-only-28134) (line 1260, section 9.8a)

**Purpose.** Due table of the cadence dispatcher: one row per scheduled kind (class I) and per (kind, workspace) for class W. It replaces one EventBridge schedule per kind.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  |  | job kind or tick name (`tick-sla` rows exist so the Jobs page shows heartbeat and lag) |
| `workspace_id` | uuid | yes |  | PK | null = instance-wide; PK `(key, coalesce(workspace_id, nil))` |
| `next_run_at` | timestamptz | no |  |  | due time; computed in UTC for class I and in the workspace timezone for class W (`daily_hour` setting, default 02, plus `hash(workspace_id, key) mod 50` minutes) |
| `last_run_at` | timestamptz | yes |  |  |  |
| `last_success_at` | timestamptz | yes |  |  |  |
| `last_status` | text | yes |  |  | `ok`,`failed`,`skipped`,`coalesced` |
| `last_duration_ms` | int | yes |  |  |  |
| `last_error` | text | yes |  |  | &lt;= 500 chars |
| `consecutive_failures` | smallint | no |  |  | 0; reset on success; read by `system.health` (28.13.7) |
| `last_job_id` | uuid | yes |  |  | the `jobs` row of the last queued run |
| `enabled` | boolean | no |  |  | true; mirror of `instance_config` `jobs.tick.&lt;key&gt;.enabled` / `jobs.kind.&lt;key&gt;.enabled` |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_run_at | enabled |  |  |

- RLS: **system-only** - RLS: SYS-ONLY (`draqen_system`)
- Retention: rows of a purged workspace are deleted by `identity.purge_workspace`; no history is kept (run history is the `jobs` table and `purge_runs`).
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `daily_job_runs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#99-daily_job_runs) (line 1276, section 9.9)

**Purpose.** **Columns of `daily_job_runs`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no | '00000000-0000-0000-0000-000000000000' | PK | PK (part 3); NIL = instance sweep (`draqen_system` only). Defect fix: the prose PK `(job, day, coalesce(workspace_id, nil))` is not expressible, so the nil uuid is stored instead of NULL |
| `job` | text | no |  | PK | PK (part 1) |
| `day` | date | no |  | PK | PK (part 2) |
| `ran_at` | timestamptz | no | now() |  | written in the same transaction as the job effect |

- **PK** (documented): `job`, `day`, `workspace_id`

- RLS: **tenant** - RLS: tenant policy `workspace_id = app.workspace_id`; NIL-workspace rows are visible to `draqen_system` only.
- Diagram: [Queue, outbox, sync id, idempotency](../er/06-automation-integrations-platform-queue-outbox.md)

### `import_jobs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#101-import_jobs) (line 1295, section 10.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `source` | text | no |  |  | check in (`linear`,`jira_cloud`,`jira_file`,`jira_server_rest`,`github_issues`,`csv`) (`jira_server_rest` = Jira Server/Data Center through the direct REST adapter, D-F21-3 Nov 17; `jira_file` = the … |
| `status` | text | no | 'draft' |  | `draft`,`connecting`,`scoping`,`mapping`,`dry_run_running`,`dry_run_done`,`queued`,`running`,`paused`,`completed`,`completed_with_errors`,`failed`,`canceled`,`rolling_back`,`rolled_back` |
| `is_dry_run` | boolean | no | false |  | dry run is a separate job linked via `dry_run_of_id`; default off |
| `dry_run_of_id` | uuid | yes |  |  |  |
| `is_incremental` | boolean | no | false |  | only entities changed since `previous_job_id` (via `external_refs`) |
| `previous_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id |  |
| `path` | text | no | 'private_fast' |  | `private_fast` (bulk path, one `sync_id` per 250-item chunk) or `public_api` (events.md `import_job.created.path`) |
| `bypass_gates` | boolean | no | false |  | true only on `private_fast`; audited; requires `import.bypass_gates`; emits `gate.bypassed` |
| `include_attachments` | boolean | no | true |  |  |
| `apply_migrated_label` | boolean | no | true |  |  |
| `integration_id` | uuid | yes |  | FK -&gt; `integrations`.id | credentials (`linear`/`jira_*`/`github`) |
| `source_file_id` | uuid | yes |  | FK -&gt; `files`.id | -&gt; `files` for Jira export/CSV |
| `preset_id` | uuid | yes |  | FK -&gt; `import_mapping_presets`.id | -&gt; `import_mapping_presets` |
| `scope` | jsonb | no |  |  | schema 10.1.1 |
| `mapping` | jsonb | no |  |  | schema 10.1.1 |
| `options` | jsonb | no | '{}' |  | `{v:1, open_only, include_archived, since, rate_limit_rps, suppress:[...], import_status_history (bool, true), on_existing (`skip`\|`update_unedited`\|`overwrite`, default `update_unedited`), gate_poli… |
| `progress` | jsonb | no | '{}' |  | `{v:1, by_entity:{issues:{total,done,failed,skipped}, ...}, throughput_per_s}` |
| `stats` | jsonb | no | '{}' |  | final counters, warnings count |
| `checkpoint` | jsonb | yes |  |  | resume cursors per entity |
| `report_file_id` | uuid | yes |  |  | dry-run / final report file |
| `job_id` | uuid | yes |  | FK -&gt; `jobs`.id | current `jobs` row |
| `started_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `paused_at` | timestamptz | yes |  |  |  |
| `rollback_requested_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `rolled_back_at` | timestamptz | yes |  |  |  |
| `source_info` | jsonb | no | '{}' |  | F21-R3: `{v:1, instance_url, cloud_id, account, edition, scopes[]}` (reporting without parsing `stats`) |
| `high_watermark` | timestamptz | yes |  |  | F21-R3: max source `updated_at` seen; start point of the next incremental job |
| `cli_origin` | boolean | no | false |  | F21-R3: created by `dq import` (public-API path only) |
| `submitted_via` | text | no | 'api' |  | **D-10 (batch 15):** `api` (HTTP, any client including `dq import`) or `ops` (the separate `draqen-ops` binary, which runs the private path against the database under an import grant); CHECK in (`api… |
| `error` | text | yes |  |  |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, job_id) -> `jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, preset_id) -> `import_mapping_presets`(workspace_id, id)
- **tenant composite FK**: (workspace_id, previous_job_id) -> `import_jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, source_file_id) -> `files`(workspace_id, id)
- **FK (inferred)**: (started_by_id) -> `users`(id)
- **FK (inferred)**: (rollback_requested_by_id) -> `users`(id)
- **CHECK** `bypass_gates = false OR path = 'private_fast'`
- **CHECK** `is_dry_run = false OR status NOT IN ('rolling_back','rolled_back')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at desc, id desc |  |  | (job history) |
|  | workspace_id, status | status IN ('queued','running','paused','rolling_back') |  |  |
|  | workspace_id, source, finished_at desc |  |  | (re-run lookup for incremental) |
| ix_import_jobs_integration_id | workspace_id, integration_id | integration_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (integrations) |
| ix_import_jobs_job_id | workspace_id, job_id | job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (jobs) |
| ix_import_jobs_preset_id | workspace_id, preset_id | preset_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_mapping_presets) |
| ix_import_jobs_previous_job_id | workspace_id, previous_job_id | previous_job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (import_jobs) |
| ix_import_jobs_source_file_id | workspace_id, source_file_id | source_file_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (files) |

- RLS: **tenant**
- Retention: logs/errors 180 d after finish; rollback records kept until job deleted or 365 d
- Events: `import_job.created`, `gate.bypassed`, `import_job.started`, `import_job.progress`, `import_job.paused`, `import_job.resumed`, `import_job.dry_run_completed`, `import_job.completed`, `import_job.failed`, `import_job.canceled`, `import_job.rollback_started`, `import_job.rollback_completed`
- Permission atoms: `import.create`, `import.read`, `import.rollback`, `import.bypass_gates`
- JSONB columns: `scope`, `mapping` (v1), `options` (v1), `progress` (v1), `stats`, `checkpoint`, `source_info` (v1)
- Referenced by (16): `attachments`, `comments`, `customers`, `cycles`, `documents`, `external_refs`, `import_bypass_grants`, `import_created_entities`, `import_errors`, `import_jobs`, `import_placeholder_users`, `issue_external_ids`, `issues`, `projects`, `versions`, `worklogs`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `import_errors`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#102-import_errors) (line 1349, section 10.2)

**Purpose.** Indexes: `(import_job_id, status, created_at, id)` (error list + retry batch); `(import_job_id, code)` (grouped summary).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `import_job_id` | uuid | no |  | FK -&gt; `import_jobs`.id | composite FK ON DELETE CASCADE |
| `phase` | text | no |  |  | `dry_run`,`run`,`rollback` |
| `severity` | text | no |  |  | `warning`,`error` |
| `entity_type` | text | no |  |  |  |
| `source_ref` | text | yes |  |  | external id/key/row number |
| `code` | text | no |  |  | `unmapped_user`,`unmapped_status`,`file_too_large`,`gate_conflict`,`rate_limited`,`validation_failed`,... |
| `message` | text | no |  |  |  |
| `details` | jsonb | yes |  |  | &lt;= 4 KB |
| `status` | text | no |  |  | default `open`; `retried`,`skipped`,`resolved` |
| `retry_count` | smallint | no |  |  | 0 |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | import_job_id, status, created_at, id |  |  | (error list + retry batch) |
|  | import_job_id, code |  |  | (grouped summary) |

- RLS: **tenant**
- Events: `import_job.*`
- JSONB columns: `details`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `import_mapping_presets`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#103-import_mapping_presets) (line 1365, section 10.3)

**Purpose.** RLS-STD. Events: `import_mapping_preset.saved` (create/update), `import_mapping_preset.deleted` (addendum).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  | unique per `(workspace_id, source, lower(name))` |
| `source` | text | no |  |  | same list as jobs |
| `mapping` | jsonb | no |  |  | same schema as 10.1.1 `mapping` |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `last_used_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK (inferred)**: (created_by_id) -> `users`(id)

- RLS: **tenant**
- Events: `import_mapping_preset.saved`, `import_mapping_preset.deleted`
- Permission atoms: `import.create`
- JSONB columns: `mapping`
- Referenced by (1): `import_jobs`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `import_created_entities`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#104-import_created_entities-rollback-records) (line 1376, section 10.4)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `import_job_id` | uuid | no |  | PK, FK -&gt; `import_jobs`.id |  |
| `entity_type` | text | no |  | PK | `issue`,`comment`,`attachment`,`label`,`project`,`cycle`,`component`,`version`,`custom_field`,`customer`,`user_placeholder` |
| `entity_id` | uuid | no |  | PK |  |
| `op` | text | no |  |  | `created`,`updated`,`linked` (existing entity linked, never deleted by rollback) |
| `source_ref` | text | no |  |  |  |
| `version_at_import` | int | yes |  |  | entity `version` after import; rollback blocked when current version differs (user edited) unless forced |
| `before` | jsonb | yes |  |  | previous values for `updated` (incremental runs), &lt;= 8 KB |
| `created_at` | timestamptz | no |  |  |  |

- **PK** (documented): `import_job_id`, `entity_type`, `entity_id`
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `issues`, `comments`, `attachments`, `labels`, `projects`, `cycles`, `components`, `versions`, `customers`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, entity_type, entity_id |  |  | (is this entity imported?) |
|  | import_job_id, entity_type, op |  |  | (F21-R5: rollback batching in dependency order). Size: ~3 rows per issue; 1M-issue import = 3M narrow rows, d… |

- RLS: **tenant**
- JSONB columns: `before`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `import_placeholder_users`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#105-import_placeholder_users) (line 1389, section 10.5)

**Purpose.** people who exist in the source but not in Draqen.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `import_job_id` | uuid | no |  | FK -&gt; `import_jobs`.id | first job that created it |
| `source` | text | no |  |  |  |
| `source_user_id` | text | no |  |  |  |
| `email` | citext | yes |  |  | claim by verified email match on first login |
| `display_name` | text | no |  |  |  |
| `user_id` | uuid | no |  | FK -&gt; `users`.id | -&gt; `users(id)` placeholder user |
| `claimed_by_id` | uuid | yes |  | FK -&gt; `users`.id | real user it merged into |
| `claimed_at` | timestamptz | yes |  |  |  |
| `merge_job_id` | uuid | yes |  |  | `jobs` row of the reassign-all batch |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, source, source_user_id)
- **FK**: (claimed_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, lower(email) | claimed_at IS NULL |  | (claim on login). Claim = reassign assignee/reporter/comment authorship to the real user in one audited job; … |
| ix_import_placeholder_users_import_job_id | workspace_id, import_job_id |  |  | FK support: parent delete check and the children list of the parent (import_jobs) |

- RLS: **tenant**
- Events: `member.placeholder_created`, `member.placeholder_claimed`
- Permission atoms: `import.create`, `member.merge`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `import_bypass_grants`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#106-import_bypass_grants) (line 1405, section 10.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `granted_to` | uuid | no |  | FK -&gt; `users`.id | the grantee (user who may bypass); FK -&gt; `users(id)`; must hold atom `import.bypass_gates` at use time |
| `granted_by_id` | uuid | yes |  |  | issuer user; null only when issued by instance superadmin (`granted_by_type='system'`) |
| `granted_by_type` | text | no |  |  | `user`,`system`; check in (`user`,`system`) |
| `scope_kind` | text | no |  |  | `team` (default; teams listed in 10.7) or `import_job` (single job, `import_job_id` set); check in (`team`,`import_job`) |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id | composite FK `(workspace_id, import_job_id) -&gt; import_jobs(workspace_id, id)`; required when `scope_kind='import_job'`, null otherwise |
| `source` | text | yes |  |  | optional narrowing to one import source (same list as `import_jobs.source`) |
| `max_issues` | int | yes |  |  | optional cap on issues written under the grant (1..10,000,000); null = no cap |
| `reason` | text | no |  |  | 1..500 chars, required |
| `expires_at` | timestamptz | no |  |  | NOT NULL, explicit; check `expires_at &gt; created_at` and `expires_at &lt;= created_at + interval '168 hours'` (hard ceiling); the service also enforces `import.bypass_grant.max_hours` (default 72) |
| `revoked_at` | timestamptz | yes |  |  | set by `DELETE /v1/import-bypass-grants/{id}`; revoked grants are never reactivated |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id? | user who revoked |
| `first_used_at` | timestamptz | yes |  |  | first gate bypassed under the grant |
| `last_used_at` | timestamptz | yes |  |  | latest gate bypassed |
| `gates_bypassed_count` | bigint | no |  |  | default 0; running total of per-gate, per-team, per-chunk bypass records (`gate.bypass_recorded`); updated by the importer once per chunk |
| `issues_bypassed_count` | bigint | no |  |  | default 0; issues written while the grant was in effect (compared with `max_issues`) |
| `expired_notified_at` | timestamptz | yes |  |  | set when `import_bypass_grant.expired` was emitted (once) |
| `expiry_warned_at` | timestamptz | yes |  |  | set when the 24 h warning notice was sent (once) |
| `created_by_type` | ACTOR | no |  |  | creator actor (S9 vocabulary) |
| `created_by_id` | ACTOR | yes |  |  | creator actor (S9 vocabulary) |
| `version` | int | no |  |  | default 1 |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id)
- **FK**: (granted_to) -> `users`(id)
- **FK (inferred)**: (revoked_by_id) -> `users`(id)
- **Polymorphic ref**: (`granted_by_type`, `granted_by_id`) -> `users`
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)
- **CHECK** `scope_kind = 'import_job'`
- **CHECK** `reason &lt;&gt; '' and char_length(reason) &lt;= 500`
- **CHECK** `granted_by_type = 'system' OR granted_by_id IS NOT NULL`
- **CHECK** `gates_bypassed_count &gt;= 0 and issues_bypassed_count &gt;= 0`
- **CHECK** `revoked_at IS NULL OR revoked_at &gt;= created_at`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, granted_to, expires_at | revoked_at IS NULL |  | (active-grant check at job start and before each chunk) |
|  | workspace_id, created_at desc, id desc |  |  | (grant list, keyset) |
|  | expires_at | revoked_at IS NULL AND expired_notified_at IS NULL |  | (expiry sweep and 24 h warning, run as `draqen_system` by the F21 expiry tick; a new `job_kinds` row is not n… |
|  | workspace_id, import_job_id | import_job_id IS NOT NULL |  |  |

- RLS: **tenant**
- Retention: kept 365 d after `expires_at`/`revoked_at` for audit (the `audit_log` row is the long-term record)
- Events: `import_bypass_grant.issued`, `import_bypass_grant.revoked`, `import_bypass_grant.expired`, `gate.bypass_recorded`
- Permission atoms: `import.bypass_grant.manage`, `import.read`, `import.bypass_gates`, `import.bypass_grant.max_hours`
- Referenced by (1): `import_bypass_grant_teams`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `import_bypass_grant_teams`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#107-import_bypass_grant_teams) (line 1431, section 10.7)

**Purpose.** the teams a `scope_kind='team'` grant covers; a job needs a grant covering every target team (F21 section 17).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  |  |  |
| `grant_id` | uuid | no |  | PK, FK -&gt; `import_bypass_grants`.id | composite FK `(workspace_id, grant_id) -&gt; import_bypass_grants(workspace_id, id)` ON DELETE CASCADE |
| `team_id` | uuid | no |  | PK, FK -&gt; `teams`.id | composite FK `(workspace_id, team_id) -&gt; teams(workspace_id, id)` ON DELETE CASCADE |
| `created_at` | timestamptz | no |  |  | now() |

- **PK** (documented): `grant_id`, `team_id`
- **tenant composite FK**: (workspace_id, grant_id) -> `import_bypass_grants`(workspace_id, id) ON DELETE CASCADE
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, team_id |  |  | (which grants cover this team). Check by service: at least one row for `scope_kind='team'`, none for `import_… |

- RLS: **tenant**
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `sync_connectors`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#111-sync_connectors) (line 1443, section 11.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `system` | text | no |  |  | `linear`,`jira_cloud`,`jira_server`; extensible catalogue (no DB CHECK, validated against the adapter registry): `salesforce` and `hubspot` ship at launch (D-F14-5, Nov 17: native CRM connectors behi… |
| `entity_scope` | text | no | 'issues' |  | check in (`issues`,`customers`) (F14-R5); `customers` connectors map to 05 customers through `external_refs` kinds `customer`/`customer_contact` (02 R20) |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id | credentials (`integrations`) |
| `direction` | text | no |  |  | `in`,`out`,`two_way` (connector default; per field set may be narrower) |
| `status` | text | no | 'draft' |  | `draft`,`active`,`paused`,`error`,`disabled`,`unlinking` |
| `conflict_policy` | text | no | 'last_writer_wins' |  | `last_writer_wins`,`source_wins`,`draqen_wins`,`manual` |
| `origin_tag` | text | no |  |  | stamped on every write for loop prevention; unique per connector (`sync:&lt;system&gt;:&lt;short id&gt;`) |
| `config` | jsonb | no |  |  | schema 11.1.1 |
| `cursor` | jsonb | no | '{}' |  | `{v:1, updated_after, page_cursor, last_webhook_id}` |
| `poll_interval_s` | int | no | 300 |  | check &gt;= 60 |
| `next_poll_at` | timestamptz | yes |  |  |  |
| `last_event_at` | timestamptz | yes |  |  |  |
| `last_success_at` | timestamptz | yes |  |  |  |
| `last_error_at` | timestamptz | yes |  |  |  |
| `lag_s` | int | yes |  |  | health: now - newest unsynced external change |
| `error_count_24h` | int | no | 0 |  |  |
| `mapping_drift` | jsonb | no | '[]' |  | `[{kind:"status_deleted", side:"external", ref:"..."}]` warnings |
| `initial_import_job_id` | uuid | yes |  |  | first one-way import |
| `paused_at` | timestamptz | yes |  |  |  |
| `paused_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, lower(name))
- **Unique** (workspace_id, origin_tag)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **FK (inferred)**: (paused_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status |  |  |  |
|  | next_poll_at | status='active' |  | (poll sweep, SYS) |
| ix_sync_connectors_integration_id | workspace_id, integration_id |  |  | FK support: parent delete check and the children list of the parent (integrations) |

- RLS: **tenant**
- Events: `sync_connector.created`, `sync_connector.updated`, `sync_connector.paused`, `sync_connector.resumed`, `sync_connector.disabled`, `sync_item.unlinked`, `sync_connector.deleted`, `sync_connector.lag_alert`, `sync_connector.drift_detected`
- Permission atoms: `sync.connector.read`, `sync.connector.manage`, `sync.unlink`
- JSONB columns: `config` (v1), `cursor` (v1), `mapping_drift`
- Referenced by (4): `external_refs`, `sync_conflicts`, `sync_errors`, `sync_field_sets`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `sync_field_sets`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#112-sync_field_sets) (line 1489, section 11.2)

**Purpose.** Per field-set direction, owner side and conflict override.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `connector_id` | uuid | no |  |  | composite FK ON DELETE CASCADE |
| `key` | text | no |  |  | `status`,`assignee`,`priority`,`title_description`,`comments`,`labels`,`custom:&lt;field_key&gt;` |
| `fields` | text[] | no |  |  | Draqen field keys in the set |
| `direction` | text | no |  |  | `in`,`out`,`two_way`,`off` |
| `owner_side` | text | no | 'none' |  | `draqen`,`external`,`none` (none = use conflict policy) |
| `conflict_policy` | text | yes |  |  | null = connector default |
| `value_map` | jsonb | yes |  |  | per-set value translation (status/priority) `{v:1, ...}` |
| `is_enabled` | boolean | no | true |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (connector_id, key)

- RLS: **tenant**
- JSONB columns: `value_map` (v1)
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `sync_errors`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#113-sync_errors) (line 1504, section 11.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `connector_id` | uuid | no |  |  |  |
| `direction` | text | no |  |  | `in`,`out` |
| `entity_type` | text | no |  |  |  |
| `entity_id` | uuid | yes |  |  | Draqen entity |
| `external_id` | text | yes |  |  |  |
| `event_ref` | text | yes |  |  | provider event id |
| `code` | text | no |  |  | `validation`,`auth`,`rate_limited`,`not_found`,`mapping_missing`,`conflict`,`gate_failed` |
| `message` | text | no |  |  |  |
| `payload` | jsonb | yes |  |  | &lt;= 16 KB |
| `attempts` | smallint | no |  |  | 0 |
| `next_retry_at` | timestamptz | yes |  |  |  |
| `status` | text | no |  |  | `open`,`retrying`,`resolved`,`skipped`,`dead` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Polymorphic ref**: (`entity_type`, `entity_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | connector_id, status, created_at desc |  |  | (error queue) |
|  | next_retry_at | status='retrying' |  |  |

- RLS: **tenant**
- Events: `sync_error.queued`, `sync_error.retried`, `sync_error.skipped`
- Permission atoms: `sync.connector.manage`
- JSONB columns: `payload`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `sync_conflicts`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#114-sync_conflicts) (line 1522, section 11.4)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `connector_id` | uuid | no |  |  |  |
| `entity_type` | text | no |  |  |  |
| `entity_id` | uuid | no |  |  |  |
| `external_id` | text | no |  |  |  |
| `field_key` | text | no |  |  |  |
| `draqen_value` | jsonb | yes |  |  |  |
| `external_value` | jsonb | yes |  |  |  |
| `draqen_updated_at` | timestamptz | no |  |  |  |
| `external_updated_at` | timestamptz | no |  |  |  |
| `policy_applied` | text | no |  |  |  |
| `status` | text | no |  |  | `pending_review`,`resolved_draqen`,`resolved_external`,`auto_resolved`,`dismissed` |
| `resolved_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `resolved_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **FK (inferred)**: (resolved_by_id) -> `users`(id)
- **Polymorphic ref**: (`entity_type`, `entity_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | connector_id, status, created_at desc |  |  |  |
|  | workspace_id, entity_type, entity_id | status='pending_review' |  | (issue shows pending conflict) |

- RLS: **tenant**
- Events: `sync_conflict.detected`, `sync_conflict.resolved`
- Permission atoms: `sync.conflict.resolve`
- JSONB columns: `draqen_value`, `external_value`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `sync_log`

domain `automation-integrations-platform` · scope **tenant** · tags: `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#114a-sync_log-part-m) (line 1536, section 11.4a)

**Purpose.** Index `(workspace_id, connector_id, created_at desc)`; `(workspace_id, entity_type, entity_id, created_at desc)`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK `(id, created_at)` |
| `created_at` | uuid | no |  | PK | PK `(id, created_at)` |
| `workspace_id` | uuid | no |  |  | logical refs |
| `connector_id` | uuid | no |  |  | logical refs |
| `kind` | text | no |  |  | `event_received`,`item_synced`,`item_unlinked`,`conflict`,`error` |
| `direction` | text | yes |  |  | `in`,`out` |
| `entity_type` | text | yes |  |  |  |
| `entity_id` | uuid | yes |  |  |  |
| `external_id` | text | yes |  |  |  |
| `result` | text | yes |  |  | `created`,`updated`,`noop`,`failed` |
| `fields` | text[] | yes |  |  |  |
| `delivery_id` | text | yes |  |  | provider delivery/event id (IK `X` `sync:{connector_id}:{delivery_id}` claimed in `idempotency_keys` scope `ext:&lt;system&gt;`) |
| `details` | jsonb | yes |  |  | &lt;= 2 KB |

- **PK** (documented): `id`, `created_at`
- **Polymorphic ref**: (`entity_type`, `entity_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, connector_id, created_at desc |  |  |  |
|  | workspace_id, entity_type, entity_id, created_at desc |  |  |  |

- RLS: **tenant**
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- JSONB columns: `details`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `export_jobs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#115-export_jobs) (line 1554, section 11.5)

**Purpose.** _S1: every export (`export.build`) applies the exporter's visibility predicate including security levels (02); restricted rows the exporter cannot see are excluded and the file header notes `restricted_rows_excluded=N` only when `security.show_hidden_counts` is true._

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `kind` | text | no |  |  | `workspace`,`view`,`scheduled`,`linear_csv`,`jira_csv`,`documents` (F12-R8: documents subtree/workspace export, `catalogs/addenda/F12-events.md`) (events.md `export_job.requested.kind`) |
| `format` | text | no |  |  | `json`,`csv`,`xlsx`,`zip` (compat formats are selected by `kind` `linear_csv`/`jira_csv`, format `csv`) |
| `requested_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | scope for per-team permission (`export.view`) |
| `source_view_id` | uuid | yes |  | FK -&gt; `saved_views`.id | -&gt; saved_views (04) |
| `filter` | jsonb | yes |  |  | filter AST, used when no view |
| `options` | jsonb | no | '{}' |  | `{v:1, columns:[...], include_attachments, redact_customer_data, include_internal_comments}`; `include_internal_comments` requires `issue.comment.internal.read` for the requester and is audited |
| `schedule_id` | uuid | yes |  |  |  |
| `status` | text | no | 'queued' |  | `queued`,`running`,`succeeded`,`failed`,`expired`,`canceled` |
| `s3_bucket` | text | yes |  |  | file location (expiring presigned link generated per request, never stored) |
| `s3_key` | text | yes |  |  | file location (expiring presigned link generated per request, never stored) |
| `size_bytes` | bigint | yes |  |  | check &lt;= plan cap |
| `sha256` | bytea | yes |  |  |  |
| `row_count` | bigint | yes |  |  |  |
| `columns_hash` | bytea | yes |  |  | F21-R7: sha256 of the resolved column list (CSV reproducibility) |
| `restricted_rows_excluded` | int | yes |  |  | F21-R7: count of rows left out by security levels (S1 header note) |
| `compat` | text | yes |  |  | F21-R7: `linear`,`jira` for compatibility formats |
| `progress` | jsonb | no | '{}' |  |  |
| `job_id` | uuid | yes |  | FK -&gt; `jobs`.id |  |
| `expires_at` | timestamptz | yes |  |  | default created + 7 d (policy `export_files`) |
| `download_count` | int | no | 0 |  |  |
| `error` | text | yes |  |  |  |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, job_id) -> `jobs`(workspace_id, id)
- **tenant composite FK**: (workspace_id, source_view_id) -> `saved_views`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK (inferred)**: (requested_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, requested_by_id, created_at desc |  |  | ("my exports") |
|  | workspace_id, kind, created_at desc |  |  |  |
|  | expires_at | status='succeeded' |  | (purge deletes S3 object then marks `expired`) |
| ix_export_jobs_job_id | workspace_id, job_id | job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (jobs) |
| ix_export_jobs_source_view_id | workspace_id, source_view_id | source_view_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (saved_views) |
| ix_export_jobs_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `export_job.requested`, `export_job.started`, `export_job.completed`, `export_job.failed`, `export_job.downloaded`, `export_job.expired`
- Permission atoms: `export.view`, `export.workspace`, `export.compat`, `export.customer_data`, `export.download`
- JSONB columns: `filter`, `options` (v1), `progress`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `export_schedules`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#116-export_schedules) (line 1583, section 11.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `owner_id` | uuid | no |  |  |  |
| `kind` | text | no | 'view' |  | `view` only: scheduled **dashboard reports** are owned by 04 (`dashboard_schedules`, `dashboard_schedule_runs`); `tick-reports` scans both tables (events.md 6) |
| `source_view_id` | uuid | yes |  | FK -&gt; `saved_views`.id | -&gt; `saved_views(workspace_id,id)` (04) |
| `filter` | jsonb | yes |  |  |  |
| `format` | text | no |  |  |  |
| `options` | jsonb | no | '{}' |  | as `export_jobs.options` |
| `frequency` | text | no |  |  | `daily`,`weekly`,`monthly`,`cron` |
| `cron` | text | yes |  |  |  |
| `timezone` | text | no | 'UTC' |  |  |
| `delivery` | text | no |  |  | `s3`,`email` |
| `destination` | jsonb | no |  |  | `{v:1, s3:{bucket,prefix}} or {v:1, emails:[...]}`; every recipient must match `export_allowed_recipients` |
| `is_enabled` | boolean | no | true |  |  |
| `next_run_at` | timestamptz | yes |  |  |  |
| `last_run_at` | timestamptz | yes |  |  |  |
| `last_status` | text | yes |  |  |  |
| `consecutive_failures` | int | no | 0 |  | disabled at 5 |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, source_view_id) -> `saved_views`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | next_run_at | is_enabled |  | (SYS sweep) |
|  | workspace_id, owner_id |  |  |  |
| ix_export_schedules_source_view_id | workspace_id, source_view_id | source_view_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (saved_views) |

- RLS: **tenant**
- Events: `export_schedule.created`, `export_schedule.updated`, `export_schedule.deleted`
- Permission atoms: `export.scheduled.manage`
- JSONB columns: `filter`, `options`, `destination` (v1)
- Referenced by (1): `export_jobs`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `export_allowed_recipients`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#117-export_allowed_recipients) (line 1606, section 11.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `kind` | text | no |  |  | `email`,`domain`,`s3_bucket` |
| `value` | text | no |  |  | stored lower-case |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, kind, value)
- **FK (inferred)**: (created_by_id) -> `users`(id)

- RLS: **tenant**
- Events: `export_recipient.added`, `export_recipient.removed`
- Permission atoms: `export.scheduled.manage`
- Diagram: [Import, sync connectors, export](../er/06-automation-integrations-platform-import-sync-export.md)

### `audit_chain_heads`

domain `automation-integrations-platform` · scope **tenant** · tags: `audit`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#121-audit_chain_heads) (line 1617, section 12.1)

**Purpose.** Serialisation point of the per-workspace hash chain (D-auto-4).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | nil UUID `00000000-0000-0000-0000-000000000000` = instance-level events |
| `last_seq` | bigint | no |  |  |  |
| `last_hash` | bytea | no |  |  | 32 bytes; genesis = sha256('draqen-audit-genesis' |
| `updated_at` | timestamptz | no |  |  |  |

- **PK** (documented): `workspace_id`

- RLS: **tenant**
- Referenced by (1): `audit_log`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `audit_log`

domain `automation-integrations-platform` · scope **tenant** · tags: `audit`, `partitioned`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#122-audit_log-part-m) (line 1627, section 12.2)

**Purpose.** PK `(id, created_at)`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK 1 |
| `created_at` | timestamptz | no | now() | PK | PK 2 |
| `workspace_id` | uuid | no |  |  | nil UUID for instance events |
| `workspace_seq` | bigint | no |  |  | position in the chain |
| `prev_hash` | bytea | no |  |  | previous row's `row_hash` |
| `row_hash` | bytea | no |  |  | `sha256(prev_hash |
| `actor_type` | text | no |  |  | actor vocabulary + `anonymous` |
| `actor_id` | uuid | yes |  |  |  |
| `actor_label` | text | yes |  |  | name/email snapshot (survives user deletion) |
| `on_behalf_of_user_id` | uuid | yes |  |  | app user acting for a user; elevation/impersonation target |
| `session_id` | uuid | yes |  |  |  |
| `elevation_id` | uuid | yes |  |  | logical ref to `elevations(id)` (01) when acting under elevation; no FK by design (partitioned append-only log) |
| `action` | text | no |  |  | the catalogue **event type** that caused the row (every event marked `AU` writes one in its transaction), e.g. `role.published`, `webhook.internal_access_changed`, `export_job.downloaded`, `auth.sign… |
| `level` | text | no | 'log' |  | `log`,`security` = permissions catalogue audit levels (1.8); `security`: security events, exports, internal webhook, elevation, impersonation, view-as, denied attempts (`outcome='denied'`) |
| `category` | text | no |  |  | `config`,`security`,`access`,`data`,`integration`,`billing` |
| `target_type` | text | yes |  |  |  |
| `target_id` | uuid | yes |  |  |  |
| `target_label` | text | yes |  |  |  |
| `outcome` | text | no | 'success' |  | `success`,`denied`,`failure` |
| `ip` | inet | yes |  |  |  |
| `user_agent` | text | yes |  |  | truncated 256 |
| `request_id` | text | yes |  |  |  |
| `before` | jsonb | yes |  |  | redacted (secrets removed by a redaction allow-list), &lt;= 16 KB |
| `after` | jsonb | yes |  |  |  |
| `metadata` | jsonb | no | '{}' |  | `{v:1, via, reason, import_job_id, ...}` |

- **PK** (documented): `id`, `created_at`
- **Polymorphic ref**: (`actor_type`, `actor_id`) (targets not stated)
- **Polymorphic ref**: (`target_type`, `target_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, created_at desc, id desc |  |  | audit list default order |
|  | workspace_id, actor_id, created_at desc |  |  | filter by actor |
|  | workspace_id, action, created_at desc |  |  | filter by action |
|  | workspace_id, target_type, target_id, created_at desc |  |  | "audit trail" link on any entity |
|  | workspace_id, level, created_at desc | level='security' |  | security view, access-review report |
|  | workspace_id, workspace_seq |  |  | verify scan + SIEM cursor |
|  | workspace_id, ip, created_at desc |  |  | filter by IP |
|  | workspace_id, ((metadata-&gt;&gt;'level_id')::uuid), created_at desc | metadata ? 'level_id' |  | F22-R1: restricted-row filtering (no `security_level_id` column on `audit_log`; the writer sets `metadata.res… |

- RLS: **tenant** - RLS: tenants `SELECT` own `workspace_id` only (needs `audit.read`); `INSERT` allowed to `draqen_app` through the `audit.write()` function (SECURITY DEFINER) which owns the chain update
- Partitioning: PART-M: range-partitioned by month on created_at; partitions pre-created 3 months ahead (06 section 0, 14.3); PK includes created_at
- Retention: per plan (Plus 1 year, Enterprise configurable up to 7 years; Free/Pro none = nothing offered) via partition drop; policy `audit_log`
- Events: `audit.exported`, `audit.verified`
- Permission atoms: `audit.read`, `audit.entity.read`, `audit.export`, `audit.verify`, `audit.siem.manage`, `instance.audit.read`
- JSONB columns: `before`, `after`, `metadata` (v1)
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `audit_anchors`

domain `automation-integrations-platform` · scope **tenant** · tags: `audit`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#123-audit_anchors) (line 1688, section 12.3)

**Purpose.** Hourly anchor of each workspace chain (only when new rows exist), written to an S3 Object Lock bucket (compliance mode, default retention 1 year; on-prem: configurable sink, e.g.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  | nil UUID allowed |
| `anchored_at` | timestamptz | no |  |  |  |
| `seq_from` | bigint | no |  |  |  |
| `seq_to` | bigint | no |  |  |  |
| `root_hash` | bytea | no |  |  | `row_hash` of `seq_to` (the chain head makes a Merkle tree unnecessary) |
| `row_count` | bigint | no |  |  |  |
| `s3_bucket` | text | no |  |  | `anchors/&lt;workspace_id&gt;/&lt;yyyy&gt;/&lt;mm&gt;/&lt;dd&gt;/&lt;hh&gt;.json` |
| `s3_key` | text | no |  |  | `anchors/&lt;workspace_id&gt;/&lt;yyyy&gt;/&lt;mm&gt;/&lt;dd&gt;/&lt;hh&gt;.json` |
| `s3_version_id` | text | yes |  |  |  |
| `object_lock_until` | timestamptz | yes |  |  |  |
| `status` | text | no |  |  | `pending`,`written`,`failed` |

- **PK** (documented): `id`
- **Unique** (workspace_id, seq_to)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, anchored_at desc |  |  | Anchor object body: `{v:1, workspace_id, seq_from, seq_to, root_hash, anchored_at, prev_anchor_hash}` (anchor… |

- RLS: **tenant**
- Events: `audit_anchor.written`, `audit_anchor.failed`
- Referenced by (1): `audit_log`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `audit_verifications`

domain `automation-integrations-platform` · scope **tenant** · tags: `audit`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#124-audit_verifications) (line 1704, section 12.4)

**Purpose.** Retention 2 years.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `requested_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `seq_from` | bigint | yes |  |  | null = whole retained chain |
| `seq_to` | bigint | yes |  |  | null = whole retained chain |
| `status` | text | no |  |  | `running`,`ok`,`broken`,`failed` |
| `rows_checked` | bigint | no |  |  |  |
| `first_bad_seq` | bigint | yes |  |  |  |
| `anchor_mismatch` | boolean | no |  |  | local root differs from S3 anchor |
| `finished_at` | timestamptz | yes |  |  |  |
| `report` | jsonb | no |  |  | `{v:1, anchors_checked, gaps:[...], notes}` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **FK (inferred)**: (requested_by_id) -> `users`(id)

- RLS: **tenant**
- Events: `audit.verified`
- Permission atoms: `audit.verify`
- JSONB columns: `report` (v1)
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `audit_sinks`

domain `automation-integrations-platform` · scope **tenant** · tags: `audit`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#125-audit_sinks-enterprise-siem-stream) (line 1718, section 12.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `kind` | text | no |  |  | `s3`,`webhook`,`splunk_hec`,`syslog` |
| `name` | text | no |  |  |  |
| `config` | jsonb | no |  |  | non-secret: `{v:1, bucket, prefix}` / `{v:1, url}` / `{v:1, host, port, tls, facility}` |
| `config_enc` |  | yes |  |  | tokens (HEC token, webhook secret) envelope |
| `config_dek_wrapped` |  | yes |  |  | tokens (HEC token, webhook secret) envelope |
| `config_kek_id` |  | yes |  |  | tokens (HEC token, webhook secret) envelope |
| `min_level` | text | no | 'log' |  | `log` or `security` |
| `categories` | text[] | yes |  |  | null = all |
| `is_enabled` | boolean | no | true |  |  |
| `cursor_seq` | bigint | no | 0 |  | last delivered `workspace_seq` (at-least-once, ordered) |
| `last_delivery_at` | timestamptz | yes |  |  |  |
| `last_error_at` | timestamptz | yes |  |  |  |
| `consecutive_failures` | int | no | 0 |  |  |
| `filter_restricted` | text | no | 'drop' |  | F22-R2: `drop`,`redact` (keep action and target id, null label/before/after),`include` (needs `audit.siem.manage`, shown with a warning); applies to rows with `metadata.restricted` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, is_enabled |  |  |  |

- RLS: **tenant**
- Events: `audit_sink.created`, `audit_sink.updated`, `audit_sink.deleted`, `audit_sink.delivery_failed`
- Permission atoms: `audit.siem.manage`
- JSONB columns: `config` (v1)
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `plans`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#131-plans-inst-ro) (line 1737, section 13.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | `free`,`pro`,`plus`,`enterprise`,`internal` |
| `name` | text | no |  |  |  |
| `rank` | smallint | no |  |  | ordering, upgrade prompts |
| `is_public` | boolean | no |  |  | `internal` false |
| `description_i18n` | jsonb | no |  |  |  |

- **PK** (documented): `key`

- RLS: **instance-readonly**
- JSONB columns: `description_i18n`
- Referenced by (3): `plan_entitlements`, `subscriptions`, `workspace_plans`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `feature_registry`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#132-feature_registry-inst-ro) (line 1746, section 13.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | canonical entitlement key: boolean features use the exact names of `catalogs/permissions.md` 1.7 (`rules`, `custom_roles`, `audit_log`, ...); limits and quotas are `&lt;area&gt;.&lt;limit&gt;` (`rules.runs_per_m… |
| `kind` | text | no |  |  | `boolean`,`limit` (number, null = unlimited),`enum`,`quota` (metered per month, backed by `usage_counters`) |
| `unit` | text | yes |  |  | `count`,`bytes`,`chars`,`tokens`,`days`,`rps` |
| `category` | text | no |  |  |  |
| `default_value` | jsonb | no |  |  | used when a plan has no row (fail closed: `false`/`0`) |
| `enforced_in` | text[] | no |  |  | `api`,`ui`,`job` |
| `licensable` | boolean | no |  |  | appears in license files |
| `aliases` | text[] | no |  |  | other spellings accepted by `entitlements.Has()` (section 24.1) |
| `owner_domain` | text | no |  |  | domain that enforces the key (`01`..`06`) |
| `lock_mode` | text | no |  |  | F25-R: behaviour when a plan falls below the key (RULE-31): `write_block` (default; reads stay), `pause` (rules, schedules, sync), `degrade`, `hide`; seeds: `rules`/`sync_connectors`/`scheduled_repor… |
| `description` | text | no |  |  |  |

- **PK** (documented): `key`

- RLS: **instance-readonly**
- JSONB columns: `default_value`
- Referenced by (2): `plan_entitlements`, `retention_targets`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `plan_entitlements`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#133-plan_entitlements-inst-ro) (line 1761, section 13.3)

**Purpose.** **Columns of `plan_entitlements`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `plan_key` | text | no |  | PK, FK -&gt; `plans`.key | PK (part 1); FK `plans(key)` |
| `feature_key` | text | no |  | PK, FK -&gt; `feature_registry`.key | PK (part 2); FK `feature_registry(key)` |
| `value` | jsonb | no |  |  | JSON scalar: boolean, number (`null` = unlimited), string or string array (enum) |

- **PK** (documented): `plan_key`, `feature_key`
- **FK**: (plan_key) -> `plans`(key) ON DELETE CASCADE
- **FK**: (feature_key) -> `feature_registry`(key) ON DELETE CASCADE

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | feature_key |  |  | reverse lookup "which plans have this feature" |

- RLS: **instance-readonly** - RLS: none (instance-level seed table, read-only to tenants)
- JSONB columns: `value`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `workspace_plans`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#134-workspace_plans) (line 1781, section 13.4)

**Purpose.** One current plan row per workspace (history via `plan.changed` events and audit).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `plan_key` | text | no | 'free' | FK -&gt; `plans`.key | FK plans |
| `source` | text | no | 'manual' |  | `manual`,`billing`,`license`,`trial`,`internal` |
| `status` | text | no | 'active' |  | `active`,`trialing`,`past_due`,`grace`,`expired`,`canceled`; `grace`/`past_due` keep entitlements for `grace_days` (column below; default 14 hosted, 30 licensed) then fall back to `free` limits (data… |
| `seats` | int | yes |  |  | purchased seats; placeholder, stub and app users excluded |
| `seat_policy` | text | no | 'all_active_humans' |  | check in (`all_active_humans`,`internal_only`,`weighted`); default from `instance_config` key `billing.seat_policy`; mirrored in 01's `seat_policy` setting (same value, 06 owns it) |
| `seat_weights` | jsonb | yes |  |  | `{v:1, internal:1, customer:0.25, guest:0.25}` used only when `weighted` |
| `billing_cycle` | text | yes |  |  | `month` or `year` (mirror of `subscriptions.interval`) |
| `over_limit_since` | timestamptz | yes |  |  | set by plan fall-back to Free (Linear-style: nothing is deleted; creation of issues above `issues.max` is blocked; members stay, and become admins on Free) |
| `valid_from` | timestamptz | no | now() |  |  |
| `valid_until` | timestamptz | yes | now() |  |  |
| `trial_ends_at` | timestamptz | yes |  |  |  |
| `cancel_effective_at` | timestamptz | yes |  |  | F25: mirror of `subscriptions.period_end` while `cancel_at_period_end` (no join on every page) |
| `grace_days` | int | yes |  |  | F25: per-licence grace; null = instance default (`licence.grace_days` 30 licensed, 14 hosted) |
| `license_id` | uuid | yes |  | FK -&gt; `licenses`.id | -&gt; licenses |
| `billing_ref` | text | yes |  |  | external customer/subscription id |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`
- **FK**: (plan_key) -> `plans`(key)
- **FK**: (license_id) -> `licenses`(id)
- **FK (inferred)**: (updated_by_id) -> `users`(id)

- RLS: **tenant** - RLS: tenants `SELECT` own; writes only by `draqen_system`/instance admin
- Events: `plan.changed`, `plan.expiring`, `license.updated`, `entitlement.changed`
- Permission atoms: `billing.read`, `billing.manage`, `plan.usage.read`, `instance.plan.assign`
- JSONB columns: `seat_weights` (v1)
- Referenced by (1): `workspace_entitlement_overrides`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `workspace_entitlement_overrides`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#135-workspace_entitlement_overrides) (line 1804, section 13.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `feature_key` | text | no |  |  | FK registry |
| `value` | jsonb | no |  |  | same typing as plan value |
| `reason` | text | no |  |  |  |
| `audit_ack` | boolean | no |  |  | admin acknowledged cost warning (raising limits above defaults) |
| `expires_at` | timestamptz | yes |  |  |  |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, feature_key)
- **FK (inferred)**: (created_by_id) -> `users`(id)

- RLS: **tenant**
- Events: `plan_limit.override_set`, `entitlement.changed`
- JSONB columns: `value`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `workspace_addons`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#135a-workspace_addons-nov-19-add-ons-enabled-per-workspace-by-the-instance-superadmin) (line 1817, section 13.5a)

**Purpose.** paid or granted add-ons that raise a plan-resolved boolean entitlement to true for ONE workspace (registry entries: `docs_collab` -&gt; entitlement `docs.collab`, F12/F25 7.12; `strict_data_rules` -&gt; entitlement `strict_data_rules`, section 32, added Nov 20).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `addon_key` | text | no |  | PK |  |
| `status` | text | no | 'enabled' |  |  |
| `enabled_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `enabled_at` | timestamptz | no | now() |  |  |
| `billing_ref` | text | yes |  |  |  |
| `expires_at` | timestamptz | yes |  |  |  |
| `disabled_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `disabled_at` | timestamptz | yes |  |  |  |
| `reason` | text | no |  |  |  |
| `version` | int | no | 1 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `addon_key`
- **FK**: (enabled_by_id) -> `users`(id)
- **FK**: (disabled_by_id) -> `users`(id)
- **CHECK** `(status = 'disabled') = (disabled_at IS NOT NULL)`
- **CHECK** `expires_at IS NULL OR expires_at &gt; enabled_at`
- **CHECK** `addon_key: addon_key IN ('docs_collab','strict_data_rules')`
- **CHECK** `status: status IN ('enabled','disabled','expired')`
- **CHECK** `reason: char_length(reason) &gt;= 10`

- RLS: **tenant**
- Retention: rows kept for the life of the workspace (hard-deleted with it); lifecycle history lives in `instance_audit_log` and the workspace audit log (365 d minimum by the `audit` target)
- Events: `workspace.addon_enabled`, `workspace.addon_disabled`, `workspace.addon_expiring`, `workspace.addon_expired`, `addons.expire`, `workspace.addon_requested`, `workspace_addon.enabled`, `workspace_addon.disabled`, `workspace_addon.expired`
- Permission atoms: `instance.plan.assign`, `instance.console.access`, `plan.usage.read`, `workspace.settings.edit`, `billing.manage`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `licenses`

domain `automation-integrations-platform` · scope **system** · tags: `instance-level`, `system`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#136-licenses-inst-on-prem) (line 1850, section 13.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `license_id` | text | no |  |  | unique, vendor id |
| `customer` | text | no |  |  |  |
| `instance_id` | text | yes |  |  | bound instance fingerprint (optional) |
| `payload` | jsonb | no |  |  | `{v:1, plan:"enterprise", seats:500, features:{"rules.runs_per_month":null}, valid_from, valid_until, issued_at, instance_id}` |
| `signature` | bytea | no |  |  | Ed25519 over canonical payload |
| `public_key_id` | text | no |  |  | key id in the bundled keyring (rotation) |
| `raw` | text | no |  |  | uploaded file |
| `status` | text | no |  |  | `active`,`expired`,`invalid`,`superseded` |
| `installed_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `installed_at` | timestamptz | no |  |  |  |
| `verified_at` | timestamptz | no |  |  |  |

- **PK** (documented): `id`
- **FK (inferred)**: (installed_by_id) -> `users`(id)

- RLS: **system-only**
- Events: `license.updated`, `license.expiring`
- Permission atoms: `instance.license.manage`
- JSONB columns: `payload` (v1)
- Referenced by (2): `deployment_licences`, `workspace_plans`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `usage_counters`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#137-usage_counters) (line 1867, section 13.7)

**Purpose.** metering and enforcement (rule evaluations, translation chars, AI tokens, storage, API cost, emails).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `metric` | text | no |  | PK | check in (`rule_evaluations`,`translation_chars`,`ai_tokens_in`,`ai_tokens_out`,`storage_bytes`,`api_requests`,`api_cost`,`webhook_deliveries`,`emails_sent`,`export_bytes`,`seats_active`,`issues_crea… |
| `period_start` | date | no |  | PK | first day of month (UTC) |
| `dimension` | text | no | '' | PK | e.g. provider, feature (`triage`), rule id for per-rule |
| `kind` | text | no | 'counter' |  | `counter` or `gauge` (`storage_bytes`, `seats_active`, `issues_active`, `teams_active` = latest value; `issues_active`/`teams_active` feed `issues.max`/`teams.max`, F25; **`issues_active` counts arch… |
| `value` | bigint | no | 0 |  |  |
| `limit_snapshot` | bigint | yes |  |  | entitlement at last flush (null = unlimited) |
| `warned_80_at` | timestamptz | yes |  |  |  |
| `limit_reached_at` | timestamptz | yes |  |  |  |
| `last_flushed_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `metric`, `period_start`, `dimension`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, period_start |  |  | (usage page). Writes: in-process buffer flushed every 5 s or 200 increments by one multi-row `INSERT ... ON C… |

- RLS: **tenant**
- Events: `usage.limit_warning`, `usage.limit_reached`, `usage.limit_cleared`
- Permission atoms: `plan.usage.read`, `billing.read`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `rate_limit_buckets`

domain `automation-integrations-platform` · scope **system** · tags: `ephemeral`, `system`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#138-rate_limit_buckets-unlogged-sys-only) (line 1883, section 13.8)

**Purpose.** Leaky buckets (Linear numbers, 12 sec 8).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `subject_kind` | text | no |  | PK | `user` (all keys of a user share), `app_user`, `oauth_app`, `workspace_aggregate` (R2-X6: one bucket for all credentials of a workspace together, so app users and many users do not multiply the quota… |
| `subject_id` | text | no |  | PK | uuid or IP |
| `dimension` | text | no |  | PK | `requests`, `complexity`, `endpoint:&lt;name&gt;` (also `endpoint:auth.*` for sign-in routes, F01-Q8), `class:invite` (F02: bulk invitation cap per day, `workspace` subject) |
| `workspace_id` | uuid | yes |  |  | null for `ip` |
| `level` | double | no |  |  | current fill |
| `capacity` | double | no |  |  | per-hour limit x multiplier |
| `leak_per_s` | double | no |  |  | `capacity / 3600` |
| `updated_at` | timestamptz | no |  |  |  |

- **PK** (documented): `subject_kind`, `subject_id`, `dimension`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | updated_at |  |  | (idle buckets &gt; 2 h purged). Algorithm: `level' = max(0, level - leak_per_s * (now - updated_at)) + cost`; re… |

- RLS: **system-only** - RLS (never exposed to `draqen_app`).
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `rate_limit_overrides`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#139-rate_limit_overrides) (line 1897, section 13.9)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `subject_kind` | text | no |  |  | `workspace`,`user`,`oauth_app`,`api_key`,`oauth_grant` (F19-R5: accepted by the CHECK, no enforcement path at launch) |
| `subject_id` | uuid | yes |  |  | null for kind `workspace` = whole workspace multiplier |
| `multiplier` | numeric(5,2) | yes |  |  |  |
| `requests_per_hour` | int | yes |  |  |  |
| `complexity_per_hour` | int | yes |  |  |  |
| `endpoint_limits` | jsonb | no |  |  | `{v:1, "GET /v1/issues": {"requests_per_hour": 600}}` |
| `reason` | text | no |  |  |  |
| `expires_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, subject_kind, coalesce(subject_id, nil))

- RLS: **tenant**
- Events: `rate_limit_override.set`, `rate_limit_override.removed`
- JSONB columns: `endpoint_limits` (v1)
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `usage_events`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#139a-usage_events) (line 1910, section 13.9a)

**Purpose.** **Columns of `usage_events`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK; standard column |
| `workspace_id` | uuid | no |  |  | standard column |
| `metric` | text | no |  |  |  |
| `period_start` | date | no |  |  |  |
| `kind` | text | no |  |  | CHECK in (`warning_80`,`warning_95`,`limit_reached`,`limit_cleared`) |
| `used` | bigint | no |  |  |  |
| `limit_value` | bigint | yes |  |  |  |
| `behavior` | text | no |  |  | CHECK in (`paused`,`blocked`,`throttled`) |
| `created_at` | timestamptz | no | now() |  | standard column |
| `updated_at` | timestamptz | no | now() |  | standard column |

- **PK** (documented): `id`
- **Unique** (workspace_id, metric, period_start, kind)
- **Unique** (workspace_id, id)

- RLS: **tenant**
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `api_usage_hourly`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1310-api_usage_hourly) (line 1934, section 13.10)

**Purpose.** Request cost accounting for the usage panel and abuse analysis (first-party `ui` traffic is not itemised).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `hour` | timestamptz | no |  | PK | truncated to hour |
| `credential_kind` | text | no |  | PK | `api_key`,`oauth`,`app_user`,`anonymous` |
| `credential_id` | uuid | no |  | PK | key id / app id / nil |
| `user_id` | uuid | yes |  |  | quota owner |
| `endpoint` | text | no |  | PK | route template, e.g. `GET /v1/issues` |
| `requests` | int | no |  |  |  |
| `cost` | bigint | no |  |  | sum of `X-Complexity` |
| `max_cost` | int | no |  |  | largest single request |
| `throttled` | int | no |  |  | 429 count |
| `errors` | int | no |  |  | 5xx |
| `deprecated_calls` | int | no |  |  | calls to endpoints or fields flagged `Deprecation`/`Sunset` (F28-R3; default 0) |

- **PK** (documented): `workspace_id`, `hour`, `credential_kind`, `credential_id`, `endpoint`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, user_id, hour desc |  |  | Flushed with the bucket batches |

- RLS: **tenant**
- Permission atoms: `api.usage.read`, `plan.usage.read`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `vouchers`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1311-vouchers-inst-writable-only-by-instance-admins) (line 1952, section 13.11)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `code` | citext | no |  | UK | unique, 6-32 chars `[A-Z0-9-]`, case-insensitive |
| `kind` | text | no |  |  | check in (`percent`,`amount`,`free_months`) |
| `value` | numeric(12,2) | no |  |  | percent 1..100; amount in `currency` minor-unit-free decimal; free_months integer &gt;= 1 |
| `currency` | text | yes |  |  | ISO 4217, required for `amount` |
| `scope` | text | no |  |  | check in (`plan`,`seats`,`workspace`): `plan` = plan price, `seats` = per-seat price (seat charges only), `workspace` = whole invoice |
| `plan_keys` | text[] | no | '{}' |  | empty = any paid plan; elements reference `plans(key)` (check against registry by trigger) |
| `duration_months` | int | yes |  |  | how long a redemption's discount lasts (null = until `valid_to` of the redemption: 12 months default) |
| `max_redemptions` | int | yes |  |  | null = unlimited |
| `redeemed_count` | int | no | 0 |  | incremented under `UPDATE ... WHERE redeemed_count &lt; max_redemptions` (race-safe) |
| `valid_from` | timestamptz | no | now() |  | redemption window |
| `valid_to` | timestamptz | yes | now() |  | redemption window |
| `program` | text | no | 'custom' |  | check in (`education`,`nonprofit`,`startup`,`custom`) (Linear examples: education free for students 1 year / 75 % staff; non-profit 75 %; startup 6 months free of the Plus equivalent, defined as ordi… |
| `active` | boolean | no | true |  |  |
| `notes` | text | yes |  |  | internal |
| `created_by_id` | uuid | no |  | FK -&gt; `users`.id? | instance admin (`instance_admins.user_id`) |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `id`
- **Unique** (code)
- **FK (inferred)**: (created_by_id) -> `users`(id)
- **CHECK** `kind &lt;&gt; 'amount' OR currency IS NOT NULL`
- **CHECK** `kind &lt;&gt; 'percent' OR value BETWEEN 1 AND 100`
- **CHECK** `valid_to IS NULL OR valid_to &gt; valid_from`
- **CHECK** `max_redemptions IS NULL OR redeemed_count &lt;= max_redemptions`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | code |  |  |  |
|  | active, valid_to |  |  | (expiry job). INST-RO to tenants **except** the redeem function: tenants never `SELECT` the table (only a SEC… |

- RLS: **instance-readonly**
- Events: `voucher.created`, `voucher.updated`, `voucher.expired`, `voucher.expire`, `voucher.redeemed`
- Permission atoms: `instance.voucher.manage`
- Referenced by (1): `voucher_redemptions`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `voucher_redemptions`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1312-voucher_redemptions) (line 1975, section 13.12)

**Purpose.** **Columns of `voucher_redemptions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `voucher_id` | uuid | no |  | FK -&gt; `vouchers`.id | FK vouchers |
| `redeemed_by_id` | uuid | no |  | FK -&gt; `users`.id | user (workspace Owner only: atom `billing.manage`) |
| `redeemed_at` | timestamptz | no | now() |  |  |
| `expires_at` | timestamptz | yes |  |  | = redeemed_at + `duration_months`, or voucher `valid_to` |
| `status` | text | no | 'active' |  | CHECK in (`active`,`expired`,`revoked`) (default assumed) |
| `discount_id` | uuid | yes |  | FK -&gt; `workspace_discounts`.id | composite FK workspace_discounts (nullable because the discount row refers back to the redemption; (assumed)) |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (voucher_id, workspace_id)
- **Unique** (workspace_id, id)
- **FK**: (voucher_id) -> `vouchers`(id)
- **FK**: (redeemed_by_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, discount_id) -> `workspace_discounts`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, status |  |  |  |
|  | expires_at | status='active' |  |  |
|  | expires_at | status = 'active' |  |  |
| ix_voucher_redemptions_discount_id | workspace_id, discount_id | discount_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (workspace_discounts) |

- RLS: **tenant**
- Referenced by (1): `workspace_discounts`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `workspace_discounts`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1313-workspace_discounts) (line 2006, section 13.13)

**Purpose.** the discounts currently applied to a workspace, from a voucher or granted manually by an instance admin (`manual`, e.g. negotiated).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `source` | text | no |  |  | CHECK in (`voucher`,`manual`) |
| `voucher_redemption_id` | uuid | yes |  | FK -&gt; `voucher_redemptions`.id | required for `voucher`; composite FK voucher_redemptions |
| `kind` | text | no |  |  | CHECK in (`percent`,`amount`,`free_months`) |
| `value` | numeric(12,2) | no |  |  |  |
| `currency` | text | yes |  |  |  |
| `scope` | text | no |  |  | CHECK in (`plan`,`seats`,`workspace`) |
| `plan_keys` | text[] | no | '{}' |  | (default assumed) |
| `starts_at` | timestamptz | no |  |  |  |
| `ends_at` | timestamptz | yes |  |  |  |
| `reason` | text | yes |  |  | (nullability assumed) |
| `created_by_type` | text | no | 'user' |  | actor type (assumed default) |
| `created_by_id` | uuid | yes |  |  |  |
| `ended_at` | timestamptz | yes |  |  | early end |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, voucher_redemption_id) -> `voucher_redemptions`(workspace_id, id)
- **Polymorphic ref**: (`created_by_type`, `created_by_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, starts_at, ends_at |  |  | partial |
|  | ends_at | ended_at IS NULL |  | (expiry job). Applied discounts are pushed to the payment provider by the adapter (`subscriptions.discount_re… |
| ix_workspace_discounts_voucher_redemption_id | workspace_id, voucher_redemption_id | voucher_redemption_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (voucher_redemptions) |

- RLS: **tenant**
- Referenced by (1): `voucher_redemptions`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `seat_snapshots`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1314-seat_snapshots) (line 2042, section 13.14)

**Purpose.** daily record of billable seats (Linear model: **unsuspended** users) for billing true-up, usage page and audit of invoices.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | PK |  |
| `day` | date | no |  | PK | UTC day |
| `internal_count` | int | no |  |  | active humans by `workspace_members.member_type` (`counts_as_seat`) |
| `customer_count` | int | no |  |  | active humans by `workspace_members.member_type` (`counts_as_seat`) |
| `guest_count` | int | no |  |  | active humans by `workspace_members.member_type` (`counts_as_seat`) |
| `suspended_count` | int | no |  |  | informational, not billed |
| `excluded_count` | int | no |  |  | placeholders, stubs, app users (never billed) |
| `billable_seats` | numeric(10,2) | no |  |  | by `seat_policy`: `all_active_humans` = sum of the three counts; `internal_only` = internal_count; `weighted` = sum(count x weight) (rounded up on the invoice) |
| `seat_policy` | text | no |  |  | policy in force that day |
| `seat_weights` | jsonb | yes |  |  | policy in force that day |
| `peak_billable_seats` | numeric(10,2) | no |  |  | highest intra-day value from `seat.changed` events (used for peak-based true-up if the provider plan bills on peak) |
| `created_at` | timestamptz | no |  |  |  |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `workspace_id`, `day`

- RLS: **tenant**
- JSONB columns: `seat_weights`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `billing_events`

domain `automation-integrations-platform` · scope **tenant** · tags: `append-only`, `audit`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1315-billing_events-append-only) (line 2057, section 13.15)

**Purpose.** ledger of seat/plan changes for proration true-ups and invoice reconciliation.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `kind` | text | no |  |  | check in (`seat_added`,`seat_removed`,`seat_suspended`,`seat_reactivated`,`policy_changed`,`plan_changed`,`trueup_computed`,`trueup_applied`,`discount_applied`,`discount_ended`,`payment_succeeded`,`p… |
| `occurred_at` | timestamptz | no |  |  | event time |
| `user_id` | uuid | yes |  |  | the seat holder (logical ref) |
| `member_type` | text | yes |  |  |  |
| `delta_seats` | numeric(10,2) | no |  |  | 0 for non-seat kinds |
| `seats_after` | numeric(10,2) | no |  |  | billable seats after the change |
| `plan_key` | text | no |  |  |  |
| `unit_price_cents` | int | yes |  |  | provider price at the time (mirror) |
| `currency` | text | yes |  |  |  |
| `proration_fraction` | numeric(7,6) | yes |  |  | remaining days of the period / period days |
| `amount_cents` | bigint | yes |  |  | computed true-up amount (+ charge, - credit) |
| `period_start` | date | yes |  |  |  |
| `period_end` | date | yes |  |  |  |
| `status` | text | no |  |  | `pending`,`applied`,`skipped`,`failed` |
| `external_ref` | text | yes |  |  | provider invoice item id |
| `source_event_id` | uuid | yes |  |  | `outbox` event id |
| `idempotency_key` | text | no |  |  | `seat:{user_id}:{source_event_id}`; unique `(workspace_id, idempotency_key)` |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, occurred_at desc |  |  |  |
|  | workspace_id, status | status='pending' |  |  |

- RLS: **tenant**
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `subscriptions`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1316-subscriptions-provider-mirror) (line 2080, section 13.16)

**Purpose.** **Columns of `subscriptions`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  | UK | tenant key |
| `billing_provider` | text | no |  |  | `stripe`, `paddle`, `manual` (extensible check, D-auto-21) |
| `external_customer_id` | text | no |  |  |  |
| `external_subscription_id` | text | no |  |  |  |
| `status` | text | no |  |  | CHECK in (`incomplete`,`trialing`,`active`,`past_due`,`paused`,`canceled`) |
| `plan_key` | text | no |  | FK -&gt; `plans`.key | FK `plans(key)` |
| `interval` | text | no |  |  | CHECK in (`month`,`year`) |
| `seats` | int | no |  |  |  |
| `unit_price_cents` | int | no |  |  |  |
| `currency` | text | no |  |  |  |
| `period_start` | timestamptz | no |  |  |  |
| `period_end` | timestamptz | no |  |  |  |
| `cancel_at_period_end` | boolean | no | false |  | (default assumed) |
| `trial_end` | timestamptz | yes |  |  |  |
| `discount_ref` | text | yes |  |  |  |
| `last_synced_at` | timestamptz | no |  |  |  |
| `provider_payload` | jsonb | no | '{}' |  | `{v:1, ...}` trimmed copy, no card data |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (billing_provider, external_subscription_id)
- **Unique** (workspace_id, id)
- **Unique** (workspace_id) WHERE status &lt;&gt; 'canceled'
- **FK**: (plan_key) -> `plans`(key)

- RLS: **tenant**
- JSONB columns: `provider_payload` (v1)
- Referenced by (1): `invoices`
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `invoices`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#1317-invoices-read-only-mirror) (line 2117, section 13.17)

**Purpose.** **Columns of `invoices`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | tenant key |
| `subscription_id` | uuid | no |  | FK -&gt; `subscriptions`.id | composite FK subscriptions |
| `external_invoice_id` | text | no |  |  | unique (per provider via the subscription) |
| `number` | text | yes |  |  |  |
| `status` | text | no |  |  | CHECK in (`draft`,`open`,`paid`,`void`,`uncollectible`) |
| `currency` | text | no |  |  |  |
| `subtotal_cents` | bigint | no |  |  | (type assumed bigint, as `amount_paid_cents`) |
| `discount_cents` | bigint | no | 0 |  | (type and default assumed) |
| `tax_cents` | bigint | no | 0 |  | (type and default assumed) |
| `total_cents` | bigint | no |  |  | (type assumed) |
| `amount_paid_cents` | bigint | no | 0 |  |  |
| `period_start` | date | yes |  |  |  |
| `period_end` | date | yes |  |  |  |
| `issued_at` | timestamptz | yes |  |  |  |
| `due_at` | timestamptz | yes |  |  |  |
| `paid_at` | timestamptz | yes |  |  |  |
| `hosted_invoice_url` | text | yes |  |  |  |
| `pdf_url` | text | yes |  |  |  |
| `lines` | jsonb | no | '{}' |  | `{v:1, items:[{description, quantity, unit_cents, amount_cents, kind: seat |
| `mirrored_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (subscription_id, external_invoice_id)
- **tenant composite FK**: (workspace_id, subscription_id) -> `subscriptions`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, issued_at desc |  |  |  |

- RLS: **tenant**
- JSONB columns: `lines` (v1)
- Diagram: [Plans, entitlements, usage, billing](../er/06-automation-integrations-platform-plans-billing.md)

### `retention_targets`

domain `automation-integrations-platform` · scope **instance** · tags: `instance-level`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#140-retention_targets-inst-ro) (line 2163, section 14.0)

**Purpose.** **Columns of `retention_targets`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | PK |
| `owner_domain` | text | no |  |  |  |
| `default_days` | int | yes |  |  | NULL = keep forever / off |
| `min_days` | int | no |  |  | (assumed: not null) |
| `max_days` | int | no |  |  | (assumed: not null) |
| `is_workspace_configurable` | boolean | no |  |  | false = fixed system retention applied by a job, shown read-only |
| `mechanism` | text | no |  |  | CHECK in (`partition_drop`,`batch_delete`,`archive`) |
| `plan_limit_key` | text | yes |  | FK -&gt; `feature_registry`.key | e.g. `audit.retention_days`; FK feature_registry(key) |
| `supports_importance` | boolean | no | false |  | (default assumed) |
| `purge_fn` | text | yes |  |  | (14.4) |
| `description` | text | yes |  |  |  |

- **PK** (documented): `key`
- **FK**: (plan_limit_key) -> `feature_registry`(key)

- RLS: **instance-readonly** - RLS: none (instance-level registry seeded by migration, read-only to tenants)
- Referenced by (1): `retention_policies`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `retention_policies`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#141-retention_policies) (line 2189, section 14.1)

**Purpose.** Unique `(workspace_id, target, coalesce(team_id, nil))`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `target` | text | no |  | FK -&gt; `retention_targets`.key | FK `retention_targets(key)` (14.0); core keys below, plus the keys contributed by 01-05 (section 24.4) |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | only for `closed_issue_archive` (S13: per-team trash retention is a team-scope value of the setting `issues.trash_retention_days`, not a row here) |
| `retention_days` | int | yes |  |  | null = keep forever (or off for `closed_issue_archive`); bounds in table below |
| `action` | text | no | 'purge' |  | `purge`, `archive` (closed issues -&gt; archived) |
| `is_enabled` | boolean | no | true |  |  |
| `last_estimate` | jsonb | yes |  |  | `{v:1, rows, bytes, computed_at}` shown before saving |
| `version` | int | no | 1 |  |  |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, target, coalesce(team_id, nil))
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **FK**: (target) -> `retention_targets`(key)
- **FK (inferred)**: (updated_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_retention_policies_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `retention_policy.updated`
- JSONB columns: `last_estimate` (v1)
- Referenced by (1): `purge_runs`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `purge_runs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#142-purge_runs) (line 2222, section 14.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | yes |  |  | null = instance sweep (partition management) |
| `policy_id` | uuid | yes |  |  |  |
| `target` | text | no |  |  |  |
| `mode` | text | no |  |  | `estimate`,`execute` |
| `kind` | text | no |  |  | `age` (default, retention by age) or `not_important` (14.4); for `not_important` the `target` is `notifications`, `files` or `email_messages` |
| `status` | text | no |  |  | `queued`,`running`,`succeeded`,`failed`,`canceled` |
| `cutoff_at` | timestamptz | no |  |  |  |
| `estimated_rows` | bigint | yes |  |  |  |
| `rows_purged` | bigint | yes |  |  |  |
| `estimated_bytes` | bigint | yes |  |  |  |
| `bytes_freed` | bigint | yes |  |  |  |
| `cursor` | jsonb | yes |  |  | `{v:1, last_created_at, last_id}` resume point for batched DELETE (5k rows/batch, 200 ms pauses) |
| `job_id` | uuid | yes |  | FK -&gt; `jobs`.id |  |
| `requested_by_id` | uuid | yes |  | FK -&gt; `users`.id? | null = scheduled |
| `estimate_ack_at` | timestamptz | yes |  |  | F22-R3: when the admin acknowledged the estimate (execute requires it) |
| `filter` | jsonb | yes |  |  | F22-R3: `{v:1, types[], older_than_days, size_min}` used by the estimate and by the execute run |
| `estimate_of` | uuid | yes |  |  | F22-R3: id of the estimate run an execute run refers to |
| `error` | text | yes |  |  |  |
| `created_at` | timestamptz | ? |  |  |  |
| `started_at` | timestamptz | ? |  |  |  |
| `finished_at` | timestamptz | ? |  |  |  |

- **PK** (documented): `id`
- **tenant composite FK**: (workspace_id, job_id) -> `jobs`(workspace_id, id)
- **FK (inferred)**: (requested_by_id) -> `users`(id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, target, created_at desc |  |  |  |
| ix_purge_runs_job_id | workspace_id, job_id | job_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (jobs) |

- RLS: **tenant** - RLS: tenant select own; instance rows (`workspace_id IS NULL`) invisible
- JSONB columns: `cursor` (v1), `filter` (v1)
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `partition_registry`

domain `automation-integrations-platform` · scope **system** · tags: `system`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#143-partition_registry-sys-only) (line 2255, section 14.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `partition_name` | text | no |  | PK | e.g. `rule_runs_2026_11` |
| `parent_table` | text | no |  |  |  |
| `range_from` | timestamptz | no |  |  |  |
| `range_to` | timestamptz | no |  |  |  |
| `state` | text | no |  |  | `attached`,`detached`,`archived`,`dropped` |
| `row_estimate` | bigint | yes |  |  |  |
| `size_bytes` | bigint | yes |  |  |  |
| `archive_s3_key` | text | yes |  |  | optional parquet/CSV archive before drop (audit, issue_events) |
| `created_at` | timestamptz | ? |  |  |  |
| `detached_at` | timestamptz | ? |  |  |  |
| `dropped_at` | timestamptz | ? |  |  |  |

- **PK** (documented): `partition_name`

- RLS: **system-only**
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `glossaries`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#151-glossaries) (line 2269, section 15.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `name` | text | no |  |  |  |
| `scope` | text | no | 'workspace' |  | `workspace`,`team`,`customer` |
| `team_id` | uuid | yes |  | FK -&gt; `teams`.id | composite FK (scope=team) |
| `customer_id` | uuid | yes |  | FK -&gt; `customers`.id | composite FK -&gt; customers (05) (scope=customer) |
| `version` | int | no | 1 |  | bumped on any entry change; invalidates cache |
| `is_enabled` | boolean | no | true |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, customer_id) -> `customers`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_glossaries_customer_id | workspace_id, customer_id | customer_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (customers) |
| ix_glossaries_team_id | workspace_id, team_id | team_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `glossary.created`, `glossary.updated`, `glossary.deleted`
- Permission atoms: `translation.glossary.read`, `translation.glossary.manage`
- Referenced by (1): `glossary_entries`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `glossary_entries`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#152-glossary_entries) (line 2282, section 15.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `glossary_id` | uuid | no |  | FK -&gt; `glossaries`.id | composite FK ON DELETE CASCADE |
| `source_lang` | text | no |  |  | BCP-47 (`en`, `pt-BR`) |
| `term` | text | no |  |  | word, phrase or whole sentence, &lt;= 500 chars |
| `term_normalized` | text | no |  |  | lower-cased, NFKC, collapsed spaces |
| `match_mode` | text | no | 'word' |  | `exact`,`case_insensitive`,`word`,`regex` (events.md `glossary_entry.created.match_mode`; `regex` = RE2, &lt;= 200 chars, compiled and tested at save, anchored to a segment, no backtracking) |
| `action` | text | no | 'keep' |  | `keep` (never translate) or `replace` (catalog `action`) |
| `replacements` | jsonb | no | '{}' |  | `{"es":"Entrega continua","fr":"Livraison continue"}` (catalog `replacements`); missing language falls back to `keep` |
| `notes` | text | yes |  |  |  |
| `is_phrase` | boolean | no | false |  | generated: term contains whitespace |
| `priority` | smallint | no | 100 |  | F24-R4: tie-break inside one scope, lower wins; `case_sensitive` is derived from `match_mode` (no column) |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (glossary_id, source_lang, term_normalized, match_mode)
- **tenant composite FK**: (workspace_id, glossary_id) -> `glossaries`(workspace_id, id)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | glossary_id, source_lang |  |  | (load for Aho-Corasick build, cached per glossary version) |
|  | term_normalized gin_trgm_ops |  | gin | (admin search/conflicts view). Conflicts view = same normalized term in two scopes / duplicate `replace` with… |

- RLS: **tenant**
- Events: `glossary_entry.created`, `glossary_entry.updated`, `glossary_entry.deleted`, `glossary_entry.imported`, `glossaries.version`
- Permission atoms: `translation.glossary.read`, `translation.glossary.manage`
- JSONB columns: `replacements`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `translation_providers`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#153-translation_providers) (line 2298, section 15.3)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `provider` | text | no |  |  | `libretranslate`,`google`,`aws_translate`,`deepl`,`bedrock` |
| `name` | text | no |  |  |  |
| `priority` | smallint | no | 100 |  | lower = tried first (fallback chain) |
| `config` | jsonb | no | '{}' |  | `{v:1, region, endpoint, model_id, formality, native_glossary:{enabled}, local_only, max_concurrency}` (F24-R1: `local_only` true = counts as a private provider when `external_providers_allowed=false… |
| `config_enc` |  | yes |  |  | API key (envelope) |
| `config_dek_wrapped` |  | yes |  |  | API key (envelope) |
| `config_kek_id` |  | yes |  |  | API key (envelope) |
| `native_glossaries` | jsonb | no | '{}' |  | `{v:1, "&lt;glossary_id&gt;": {"provider_glossary_id":"...", "version":7}}` |
| `monthly_char_cap` | bigint | yes |  |  | null = no provider cap (plan quota still applies) |
| `hard_cap` | boolean | no | true |  | stop vs warn at cap |
| `is_enabled` | boolean | no | true |  |  |
| `status` | text | no | 'untested' |  | `untested`,`ok`,`error` |
| `last_tested_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, provider, lower(name))

- RLS: **tenant**
- Events: `translation_provider.configured`, `translation_provider.tested`
- Permission atoms: `translation.provider.manage`
- JSONB columns: `config` (v1), `native_glossaries` (v1)
- Referenced by (1): `translation_usage`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `translation_settings`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#154-translation_settings) (line 2315, section 15.4)

**Purpose.** **Columns of `translation_settings`** (DB fix pass Nov 20: converted from the prose above, no change of meaning; `(assumed)` = type, nullability or default not stated in the prose, convention default applied)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK | PK; FK workspaces(id), one row per workspace |
| `external_providers_allowed` | boolean | no | true |  | privacy switch: false = only self-hosted `libretranslate` / in-region `bedrock` (per `config.local_only`) |
| `auto_mode_allowed` | boolean | no | true |  | (nullability assumed) |
| `max_auto_requests_per_hour` | int | no | 600 |  | F24-R5: per-user auto-mode throttle |
| `cache_idle_days` | int | no | 90 |  | (nullability assumed) |
| `detect_language` | boolean | no | true |  | (nullability assumed) |
| `created_at` | timestamptz | no | now() |  | (assumed) |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`

- RLS: **tenant**
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `translation_cache`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#155-translation_cache) (line 2335, section 15.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `key` | bytea | no |  | PK | sha256(text_hash, source_lang, target_lang, provider, glossary_versions, markup_mode) |
| `source_lang` | text | no |  |  |  |
| `target_lang` | text | no |  |  |  |
| `provider` | text | no |  |  |  |
| `translated_text` | text | no |  |  | translated plain segment (or JSON-node batch) |
| `applied_terms` | jsonb | no | '[]' |  | `[{"entry_id":"...","action":"replace"}]` ("applied terms" display) |
| `glossary_versions` | jsonb | no | '{}' |  | `{"&lt;glossary_id&gt;": 7}` |
| `glossary_applied` | boolean | no | true |  | false = placeholder validation failed once ("glossary not applied") |
| `segment_kind` | text | no | 'block' |  | F24-R2: `block`,`run`; statistics only (not part of the key) |
| `chars` | int | no |  |  |  |
| `hits` | int | no | 0 |  |  |
| `last_hit_at` | timestamptz | no | now() |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`, `key`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, last_hit_at |  |  | (idle purge) |
|  | workspace_id, glossary_applied | glossary_applied = false |  | (F24-R2: "glossary not applied" report). Source text is never stored (hash only); translated text may be sens… |

- RLS: **tenant**
- JSONB columns: `applied_terms`, `glossary_versions`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `translation_usage`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#156-translation_usage) (line 2353, section 15.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `month` | date | no |  | PK |  |
| `provider` | text | no |  | PK |  |
| `chars_translated` | bigint | no |  |  | billed characters |
| `requests` | int | no |  |  |  |
| `cache_hits` | int | no |  |  |  |
| `cache_hit_chars` | bigint | no |  |  | chars avoided |
| `failures` | int | no |  |  |  |
| `cost_micros` | bigint | yes |  |  | estimate in micro-USD when provider price known |

- **PK** (documented): `workspace_id`, `month`, `provider`

- RLS: **tenant**
- Events: `translation.completed`, `translation.failed`, `usage.limit_warning`, `usage.limit_reached`
- Permission atoms: `translation.usage.read`, `translation.use`, `translation.reply_preview`, `translation.chars_per_month`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `ai_providers`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#161-ai_providers) (line 2369, section 16.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | standard column (macro) |
| `workspace_id` | uuid | no |  | UK | standard column (macro) |
| `kind` | text | no |  |  | `bedrock` (IAM), `api_key`, `local` (later) |
| `vendor` | text | yes |  |  | `anthropic`,`openai`,`mistral`,`custom` for `api_key` |
| `name` | text | no |  |  |  |
| `region` | text | yes |  |  | Bedrock region |
| `role_arn` | text | yes |  |  | optional cross-account assume-role |
| `external_id` | text | yes |  |  | STS external id generated by us (not secret) |
| `endpoint_url` | text | yes |  |  | `api_key`/`local` custom endpoint |
| `model_map` | jsonb | no |  |  | `{v:1, tasks:{triage:"anthropic.claude-sonnet", reply_draft:"...", nl_search:"...", embed:"amazon.titan-embed-text-v2:0"}}` |
| `config_enc` |  | yes |  |  | API key envelope; null for `bedrock` |
| `config_dek_wrapped` |  | yes |  |  | API key envelope; null for `bedrock` |
| `config_kek_id` |  | yes |  |  | API key envelope; null for `bedrock` |
| `monthly_token_budget` | bigint | yes |  |  | null = plan quota only |
| `hard_cap` | boolean | no | true |  |  |
| `budget_alert_pct` | smallint | no | 80 |  |  |
| `is_default` | boolean | no | false |  | one default per workspace (partial unique) |
| `is_enabled` | boolean | no | true |  |  |
| `status` | text | no | 'untested' |  | `untested`,`ok`,`error` |
| `last_tested_at` | timestamptz | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id) WHERE is_default

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | workspace_id | is_default |  |  |
|  | workspace_id, is_enabled |  |  | Token usage is metered in `usage_counters` (`ai_tokens_in/out`, dimension = task key). BYO key requires `ai.b… |

- RLS: **tenant**
- Events: `ai_provider.configured`, `ai_provider.tested`, `usage.limit_warning`, `usage.limit_reached`
- Permission atoms: `ai.provider.manage`, `ai.use`, `ai.usage.read`, `ai.tokens_per_month`
- JSONB columns: `model_map` (v1)
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `embeddings`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#162-embeddings) (line 2391, section 16.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `entity_type` | text | no |  |  | `issue`,`document`,`kb_article`,`customer_request`,`comment` (comments off by default) |
| `entity_id` | uuid | no |  |  | polymorphic, no FK (cleanup by `embeddings.delete` job on entity events) |
| `chunk_no` | smallint | no | 0 |  |  |
| `model` | text | no |  |  | model id used |
| `dims` | smallint | no | 1024 |  | check = 1024 (D-auto-6) |
| `embedding` | halfvec(1024) | no |  |  |  |
| `text_hash` | bytea | no |  |  | sha256 of embedded text; skip re-embed when unchanged |
| `team_id` | uuid | yes |  |  | prefilter |
| `audience` | text | no | 'internal' |  | `internal` or `customer` (prefilter; final visibility predicate still applied via entity join, ADR-008) |
| `security_level_id` | uuid | yes |  |  | S1 (P04.4): copy of the issue's level (and of comments of that issue); retrieval for duplicate hints, NL search, related issues and AI filters on the caller's visible levels (prefilter) and still app… |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, entity_type, entity_id, chunk_no, model)
- **Polymorphic ref**: (`entity_type`, `entity_id`) -> `issues`, `documents`, `kb_articles`, `customer_requests`, `comments`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | embedding halfvec_cosine_ops |  | hnsw | (duplicate hints, NL search, related issues; query sets `hnsw.ef_search=100`, `hnsw.iterative_scan='relaxed_o… |
|  | workspace_id, entity_type, entity_id |  |  | (upsert/delete) |
|  | workspace_id, team_id |  |  | Sizing: 1M issues x ~1.5 chunks x ~2.1 KB halfvec ~ 3 GB heap + similar HNSW; comments excluded by default (1… |

- RLS: **tenant**
- Retention: removed with entity
- Permission atoms: `search.semantic`, `ai.duplicate.detect`, `ai.use`, `search.reindex`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `feature_flags`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#171-feature_flags) (line 2411, section 17.1)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `key` | text | no |  |  |  |
| `workspace_id` | uuid | yes |  |  | null = instance-wide default |
| `is_enabled` | boolean | no | false |  |  |
| `rollout_percent` | smallint | no | 100 |  | check 0..100; stable hash of (key, workspace_id or user_id) |
| `payload` | jsonb | no | '{}' |  | `{v:1, ...}` variant config |
| `description` | text | yes |  |  |  |
| `expires_at` | timestamptz | yes |  |  | flags must be removed in code after expiry; lint reports |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `rings` | text | yes |  |  | added by patch/request text |

- **PK** (documented): `id`
- **Unique** (key, coalesce(workspace_id, nil))
- **FK (inferred)**: (updated_by_id) -> `users`(id)

- RLS: **tenant-custom** - RLS: `workspace_id IS NULL OR workspace_id = current_setting('app.workspace_id')::uuid` for SELECT; writes only `draqen_system`/instance admin
- Events: `instance_setting.updated`, `feature_flag.<key>`
- Permission atoms: `instance.settings.manage`
- JSONB columns: `payload` (v1)
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `instance_config`

domain `automation-integrations-platform` · scope **instance**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#172-instance_config) (line 2426, section 17.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `key` | text | no |  | PK | dotted key |
| `value` | jsonb | yes |  |  | non-secret value |
| `value_enc` |  | yes |  |  | secret values (envelope) |
| `value_dek_wrapped` |  | yes |  |  | secret values (envelope) |
| `value_kek_id` |  | yes |  |  | secret values (envelope) |
| `is_secret` | boolean | no | false |  | secrets never returned by any API |
| `is_public` | boolean | no | false |  | readable by `draqen_app` (e.g. `limits.max_upload_bytes`) |
| `value_schema` | jsonb | no |  |  | JSON Schema for validation |
| `source` | text | no | 'default' |  | `default`,`db`,`env` (env wins, shown read-only in UI) |
| `description` | text | no |  |  |  |
| `version` | int | no | 1 |  |  |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `key`
- **FK (inferred)**: (updated_by_id) -> `users`(id)

- RLS: **none** - RLS: not applicable (no tenant column); `GRANT SELECT (key, value, version) ON ... TO draqen_app` through view `instance_config_public WHERE is_public`.
- Events: `instance_setting.updated`
- Permission atoms: `instance.settings.manage`, `instance.health.read`
- JSONB columns: `value`, `value_schema`
- Diagram: [Audit, retention, translation, AI, flags](../er/06-automation-integrations-platform-audit-retention-platform.md)

### `deployment_licences`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#282-deployment_licences) (line 3217, section 28.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `hosting` | text | no | 'ours' |  | CHECK in (`ours`,`customer`) (F25 `deployment.hosting`) |
| `ban_enforced` | boolean | no |  |  | defaults true for `ours`, false for `customer` (instance config `licence.ban_enforced`); false means the lifecycle only gates features (Free limits) |
| `source` | text | no | 'first_boot_trial' |  | `first_boot_trial`, `licence_file`, `subscription`, `manual` |
| `license_id` | uuid | yes |  | FK -&gt; `licenses`.id | FK `licenses(id)` (the active signed file when `source='licence_file'`) |
| `state` | text | no | 'trial' |  | CHECK in (`trial`,`grace`,`banned`,`active`,`free`); `free` = customer-hosted fall-back (no ban), `active` = valid licence or paid |
| `trial_started_at` | timestamptz | no | now() |  | first boot; stored once, also inside the signed install record |
| `trial_ends_at` | timestamptz | no |  |  | `trial_started_at + trial_days` (instance config `licence.trial_days`, 30) |
| `grace_ends_at` | timestamptz | yes |  |  | `trial_ends_at + grace_days` (`licence.trial_grace_days`, 30) when the trial lapses without licence/payment |
| `banned_at` | timestamptz | yes |  |  |  |
| `state_changed_at` | timestamptz | no | now() |  |  |
| `install_record` | bytea | yes |  |  | signed first-boot record (anti clock rollback and re-install) |
| `instance_fingerprint` | text | yes |  |  | same value as `licenses.instance_id` |
| `is_current` | boolean | no | true |  | partial unique `(is_current) WHERE is_current` (one current row); history rows kept |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (license_id) -> `licenses`(id)
- **CHECK** `state &lt;&gt; 'banned' OR ban_enforced`
- **CHECK** `(state IN ('grace','banned')) = (grace_ends_at IS NOT NULL OR state = 'banned')`

- RLS: **tenant**
- Retention: forever
- Events: `account.trial_started`, `account.grace_started`, `account.banned`, `account.unbanned`
- Referenced by (2): `ban_events`, `workspace_account_state`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `workspace_account_state`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#283-workspace_account_state) (line 3237, section 28.3)

**Purpose.** One **base** row per workspace (scope `workspace`, state `trial\|grace\|banned\|active`) plus any number of **exception** rows (`readonly_exception`) scoped to the workspace, a team or a project.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  | UK | FK `workspaces(id)` (01); composite unique `(workspace_id, id)` |
| `scope_type` | text | no | 'workspace' |  | CHECK in (`workspace`,`team`,`project`) |
| `scope_id` | uuid | no |  |  | equals `workspace_id` for scope `workspace`; team/project validated by trigger (composite existence check, same pattern as `settings`) |
| `state` | text | no | 'trial' |  | CHECK in (`trial`,`grace`,`banned`,`active`,`readonly_exception`) |
| `source` | text | no | 'trial_clock' |  | `trial_clock`, `deployment_licence`, `subscription`, `superadmin` |
| `deployment_licence_id` | uuid | yes |  | FK -&gt; `deployment_licences`.id | FK `deployment_licences(id)` (propagated state) |
| `trial_started_at` | timestamptz | yes |  |  | base rows only |
| `trial_ends_at` | timestamptz | yes |  |  | base rows only |
| `grace_started_at` | timestamptz | yes |  |  | base rows only |
| `grace_ends_at` | timestamptz | yes |  |  | base rows only |
| `banned_at` | timestamptz | yes |  |  |  |
| `ban_reason_code` | text | yes |  |  | `trial_expired`, `grace_expired`, `payment_failed`, `abuse`, `manual` (CHECK) |
| `ban_note` | text | yes |  |  | &lt;= 1000 chars, shown in the console only |
| `allow_export` | boolean | no | false |  | exception rows only: lets a read-only grant also export; settable only by an instance admin with a reason; audited |
| `granted_by_id` | uuid | yes |  | FK -&gt; `users`.id | `users.id`; **required** for exception rows and superadmin-sourced base transitions |
| `granted_at` | timestamptz | yes |  |  |  |
| `expires_at` | timestamptz | yes |  |  | exception rows: null = until revoked or reinstated, otherwise &lt;= 365 days ahead (UI default 90) |
| `revoked_at` | timestamptz | yes |  |  | exception rows only; revocation never deletes the row |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id | exception rows only; revocation never deletes the row |
| `version` | int | no | 1 |  | optimistic concurrency for console actions |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id) WHERE state &lt;&gt; 'readonly_exception'
- **tenant composite FK**: (workspace_id, deployment_licence_id) -> `deployment_licences`(workspace_id, id)
- **FK**: (granted_by_id) -> `users`(id)
- **FK**: (revoked_by_id) -> `users`(id)
- **Polymorphic ref**: (`scope_type`, `scope_id`) -> `workspaces`, `teams`, `projects`, `settings`
- **CHECK** `state &lt;&gt; 'readonly_exception' OR (granted_by_id IS NOT NULL AND granted_at IS NOT NULL)`
- **CHECK** `scope_type = 'workspace' OR state = 'readonly_exception'`
- **CHECK** `state &lt;&gt; 'banned' OR banned_at IS NOT NULL`
- **CHECK** `allow_export = false OR state = 'readonly_exception'`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | workspace_id, scope_type, scope_id | state = 'readonly_exception' AND revoked_at IS NULL |  | (exception lookup per request) |
|  | expires_at | state = 'readonly_exception' AND revoked_at IS NULL |  | (expiry job) |
|  | state, grace_ends_at |  |  | (lifecycle tick) |
|  | state | state = 'banned' |  | (console list) |
| ix_workspace_account_state_deployment_licence_id | workspace_id, deployment_licence_id | deployment_licence_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (deployment_licences) |

- RLS: **tenant-custom** - RLS: SELECT `workspace_id = app.workspace_id`; INSERT/UPDATE/DELETE only `draqen_instance`/`draqen_system` (no tenant write policy)
- Events: `account.trial_started`, `account.grace_started`, `account.banned`, `account.unbanned`, `account.readonly_granted`, `account.readonly_revoked`, `licence.exception_expiry`, `workspaces.self_service_signup`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `ban_events`

domain `automation-integrations-platform` · scope **tenant** · tags: `append-only`, `audit`  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#284-ban_events-append-only-ledger) (line 3265, section 28.4)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK (UUIDv7) |
| `workspace_id` | uuid | yes |  |  | null for deployment-level transitions |
| `deployment_licence_id` | uuid | yes |  | FK -&gt; `deployment_licences`.id |  |
| `scope_type` | text | yes |  |  | exception scope |
| `scope_id` | text | yes |  |  | exception scope |
| `event` | text | no |  |  | CHECK in (`trial_started`,`grace_started`,`banned`,`unbanned`,`readonly_granted`,`readonly_revoked`,`readonly_expired`,`reinstated`) |
| `from_state` | text | yes |  |  |  |
| `to_state` | text | yes |  |  |  |
| `actor_kind` | text | no |  |  | `instance_admin`, `system`, `billing_hook`, `licence_hook` |
| `actor_user_id` | uuid | yes |  | FK -&gt; `users`.id | `users.id` for `instance_admin` |
| `reason_code` | text | no |  |  |  |
| `note` | text | yes |  |  |  |
| `allow_export` | boolean | yes |  |  | for readonly grants |
| `request_id` | text | yes |  |  |  |
| `ip` | text | yes |  |  |  |
| `created_at` | timestamptz | no |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, event, created_at)
- **FK**: (actor_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, deployment_licence_id) -> `deployment_licences`(workspace_id, id)
- **Polymorphic ref**: (`scope_type`, `scope_id`) (targets not stated)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| UNIQUE | workspace_id, event, created_at |  |  | not required; index |
|  | workspace_id, created_at DESC |  |  | (console history) |
|  | event, created_at DESC |  |  | Every row is mirrored by the instance audit (`instance_audit_log`, 17.3) and the workspace `audit_log` (`acto… |
| ix_ban_events_deployment_licence_id | workspace_id, deployment_licence_id | deployment_licence_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (deployment_licences) |

- RLS: **tenant**
- Retention: 7 years
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `account_identifiers`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#285-trial-abuse-matching-account_identifiers-trial_abuse_signals) (line 3285, section 28.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK | PK |
| `workspace_id` | uuid | no |  |  | **plain column, no FK** (evidence survives workspace deletion) |
| `kind` | text | no |  |  | CHECK in (`company_name`,`company_domain`,`email`,`email_domain`,`billing_name`,`tax_id`,`postal_address`,`card_fingerprint`,`ip_prefix`,`device_fingerprint`); IP stored as /24 (IPv4) or /48 (IPv6) p… |
| `hash` | bytea | no |  |  | 32 bytes |
| `pepper_version` | smallint | no |  |  |  |
| `standing` | text | no |  |  | `active`, `trial`, `expired`, `banned`, `abusive`; updated on every transition by trigger from `workspace_account_state` / console confirmation; the matcher compares new trials only against `expired`… |
| `first_seen_at` | timestamptz | no |  |  |  |
| `last_seen_at` | timestamptz | no |  |  |  |
| `retain_until` | timestamptz | yes |  |  | set when `standing` becomes `expired`/`banned`/`abusive`: last ban or expiry + 24 months (`abuse.hash_retention_months`) |

- **PK** (documented): `id`
- **Unique** (workspace_id, kind, hash)

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | kind, hash | standing IN ('expired','banned','abusive') |  | (matcher) |
|  | workspace_id |  |  |  |
|  | retain_until | retain_until IS NOT NULL |  | (purge job) |

- RLS: **tenant**
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `trial_abuse_signals`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#285-trial-abuse-matching-account_identifiers-trial_abuse_signals) (line 3297, section 28.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `new_workspace_id` | uuid | no |  |  | the trial that resembles an older account (plain column) |
| `matched_workspace_id` | uuid | no |  |  | the expired/banned/abusive account it resembles (plain column) |
| `matched_standing` | text | no |  |  | snapshot of `standing` |
| `score` | numeric(5,2) | no |  |  | sum of weights of distinct matching kinds: card_fingerprint 5, tax_id 5, company_domain 4, email 4 (exact address; email_domain alone 1), company_name 2, device_fingerprint 2, ip_prefix 1 (instance c… |
| `evidence` | jsonb | no |  |  | `{v:1, matches:[{kind, weight, identifier_id}], computed_at}` (identifier ids only, no values) |
| `status` | text | no | 'open' |  | `open`, `dismissed`, `confirmed` |
| `needs_review` | boolean | no | false |  | true when `score &gt;= abuse.match.threshold_notify` (8): trial continues, superadmin notified |
| `notified_at` | timestamptz | yes |  |  |  |
| `reviewed_by_id` | uuid | yes |  | FK -&gt; `users`.id? | `users.id` (instance admin) |
| `reviewed_at` | timestamptz | yes |  |  |  |
| `review_note` | text | yes |  |  |  |
| `retain_until` | timestamptz | yes |  |  | dismissed: `reviewed_at + 90 days`; open/confirmed: last related ban + 24 months |
| `created_at` | timestamptz | no | now() |  | standard column (macro) |
| `updated_at` | timestamptz | no | now() |  | standard column (macro) |

- **PK** (documented): `id`
- **Unique** (new_workspace_id, matched_workspace_id)
- **FK (inferred)**: (reviewed_by_id) -> `users`(id)
- **CHECK** `score &gt;= 0`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | status, score DESC, created_at DESC |  |  | (queue) |
|  | new_workspace_id |  |  |  |
|  | retain_until |  |  | Triggers: computed on trial creation, on billing detail entry and when a member with a new email domain joins… |

- RLS: **tenant**
- Events: `trial_abuse.flagged`, `trial_abuse.reviewed`
- JSONB columns: `evidence` (v1)
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `automation_detections`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#286-automation_detections-and-instance_config-additions) (line 3317, section 28.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no | app | PK | PK |
| `workspace_id` | uuid | yes |  |  | plain column; null for pre-auth traffic |
| `scope_type` | text | yes |  |  | banned scope that triggered it |
| `scope_id` | text | yes |  |  | banned scope that triggered it |
| `user_id` | uuid | yes |  | FK -&gt; `users`.id | `users.id` when authenticated |
| `session_id` | uuid | yes |  |  | `user_sessions.id` |
| `api_key_id` | uuid | yes |  | FK -&gt; `api_keys`.id |  |
| `actor_type` | text | no | 'user' |  | S9 vocabulary |
| `signals` | jsonb | no |  |  | `{v:1, signals:[{key, weight, detail}]}`; keys: `webdriver`, `headless_ua`, `cdp_devtools`, `impossible_timing`, `non_browser_on_ui_route`, `scripted_api_pattern` (fixed-interval polling, id enumerat… |
| `score` | smallint | no |  |  | sum of weights, 0..100 |
| `client_fingerprint_hash` | bytea | yes |  |  | HMAC of the client-signal hash (F01-U34); same pepper as 28.5 |
| `ip` | inet | yes |  |  | full address kept 30 days then truncated by the purge job |
| `user_agent` | text | yes |  |  | truncated to 300 chars |
| `method` | text | yes |  |  | route template, not the URL with ids |
| `route` | text | yes |  |  | route template, not the URL with ids |
| `was_banned_scope` | boolean | no | false |  | true when raised on a banned scope (these are the ones notified) |
| `action_taken` | text | no | 'logged' |  | `logged`, `blocked`, `blocked_notified`, `rate_limited` |
| `dedupe_key` | text | no |  | UK | `&lt;workspace or ip&gt;:&lt;fingerprint&gt;:&lt;10-minute bucket&gt;`; unique; repeat hits increment `occurrences` and `last_seen_at` |
| `occurrences` | int | no | 1 |  |  |
| `first_seen_at` | timestamptz | no | now() |  |  |
| `last_seen_at` | timestamptz | no | now() |  |  |
| `review_status` | text | no | 'new' |  | `new`, `acknowledged`, `ignored`, `escalated` |
| `reviewed_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `reviewed_at` | timestamptz | yes |  |  |  |
| `retain_until` | timestamptz | no |  |  | default created + 180 days (`automation.detection_retention_days`) |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Unique** (dedupe_key)
- **tenant composite FK**: (workspace_id, api_key_id) -> `api_keys`(workspace_id, id)
- **FK**: (user_id) -> `users`(id)
- **FK (inferred)**: (reviewed_by_id) -> `users`(id)
- **Polymorphic ref**: (`scope_type`, `scope_id`) (targets not stated)
- **CHECK** `score BETWEEN 0 AND 100`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
|  | review_status, last_seen_at DESC |  |  | (console queue) |
|  | workspace_id, last_seen_at DESC |  |  |  |
|  | retain_until |  |  | Detection runs for every request on a banned scope; for non-banned scopes only ordinary abuse rate limiting a… |
|  | acknowledged_at NULLS FIRST, created_at DESC |  |  | Notification delivery: in-app plus email to all active `instance_admins` through `system_notice` (deduped by … |
| ix_automation_detections_api_key_id | workspace_id, api_key_id | api_key_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (api_keys) |

- RLS: **tenant**
- Events: `automation.detected`, `automation.blocked`
- JSONB columns: `signals` (v1)
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `git_pull_requests`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#292-git_pull_requests) (line 3573, section 29.2)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `integration_id` | uuid | no |  | FK -&gt; `integrations`.id |  |
| `repo_link_id` | uuid | no |  |  |  |
| `provider` | text | no |  |  |  |
| `provider_repo_id` | text | no |  |  |  |
| `repo_full_name` | text | no |  |  |  |
| `number` | bigint | no |  |  |  |
| `external_id` | text | yes |  |  |  |
| `url` | text | no |  |  |  |
| `title` | text | no |  |  |  |
| `author_external` | text | yes |  |  |  |
| `author_user_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `author_is_bot` | boolean | no | false |  |  |
| `state` | text | no |  |  |  |
| `draft` | boolean | no | false |  |  |
| `head_branch` | text | yes |  |  |  |
| `base_branch` | text | yes |  |  |  |
| `head_sha` | text | yes |  |  |  |
| `base_sha` | text | yes |  |  |  |
| `review_state` | text | no | 'none' |  |  |
| `approvals_count` | int | no | 0 |  |  |
| `approvals_required` | int | yes |  |  |  |
| `checks_state` | text | no | 'none' |  |  |
| `checks_summary` | jsonb | yes |  |  |  |
| `merge_state` | text | no | 'unknown' |  |  |
| `merge_queue_position` | int | yes |  |  |  |
| `total_additions` | int | no | 0 |  |  |
| `total_deletions` | int | no | 0 |  |  |
| `total_files` | int | no | 0 |  |  |
| `impl_additions` | int | no | 0 |  |  |
| `impl_deletions` | int | no | 0 |  |  |
| `impl_files` | int | no | 0 |  |  |
| `counts_status` | text | no | 'provider_totals' |  |  |
| `counts_head_sha` | text | yes |  |  |  |
| `size_bucket` | smallint | no | 0 |  |  |
| `labels` | text[] | no | '{}' |  |  |
| `labels_lc` | text[] | no | '{}' |  |  |
| `stack_id` | uuid | yes |  |  |  |
| `stack_parent_pr_id` | uuid | yes |  |  |  |
| `stack_position` | smallint | yes |  |  |  |
| `stack_kind` | text | yes |  |  |  |
| `risk_level` | smallint | yes |  |  |  |
| `risk` | jsonb | yes |  |  |  |
| `risk_reporter` | text | yes |  |  |  |
| `risk_updated_at` | timestamptz | yes |  |  |  |
| `preview_links` | jsonb | no | '[]' |  |  |
| `agent` | jsonb | yes |  |  |  |
| `primary_issue_id` | uuid | yes |  | FK -&gt; `issues`.id |  |
| `team_id` | uuid | no |  | FK -&gt; `teams`.id |  |
| `project_id` | uuid | yes |  | FK -&gt; `projects`.id |  |
| `restricted_level_ids` | uuid[] | no | '{}' |  |  |
| `effective_mode` | text | no | 'list' |  |  |
| `opened_at` | timestamptz | yes |  |  |  |
| `merged_at` | timestamptz | yes |  |  |  |
| `closed_at` | timestamptz | yes |  |  |  |
| `head_pushed_at` | timestamptz | yes |  |  |  |
| `last_event_at` | timestamptz | no | now() |  |  |
| `last_synced_at` | timestamptz | yes |  |  |  |
| `sync_error` | text | yes |  |  |  |
| `version` | int | no | 1 |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (integration_id, provider_repo_id, number)
- **FK**: (author_user_id) -> `users`(id)
- **tenant composite FK**: (workspace_id, integration_id) -> `integrations`(workspace_id, id)
- **tenant composite FK**: (workspace_id, primary_issue_id) -> `issues`(workspace_id, id)
- **tenant composite FK**: (workspace_id, project_id) -> `projects`(workspace_id, id)
- **tenant composite FK**: (workspace_id, team_id) -> `teams`(workspace_id, id)
- **CHECK** `provider: provider IN ('github','gitlab','bitbucket','bitbucket_server')`
- **CHECK** `url: url ~ '^https://'`
- **CHECK** `title: char_length(title) &lt;= 300`
- **CHECK** `state: state IN ('open','merged','closed')`
- **CHECK** `review_state: review_state IN ('none','review_requested','approved','changes_requested')`
- **CHECK** `checks_state: checks_state IN ('none','pending','success','failure','neutral')`
- **CHECK** `merge_state: merge_state IN ('unknown','mergeable','blocked','conflicting','behind','queued','merged')`
- **CHECK** `counts_status: counts_status IN ('provider_totals','computed','partial')`
- **CHECK** `size_bucket: size_bucket BETWEEN 0 AND 4`
- **CHECK** `labels: cardinality(labels) &lt;= 50`
- **CHECK** `stack_kind: stack_kind IN ('native','inferred')`
- **CHECK** `risk_level: risk_level BETWEEN 1 AND 4`
- ... 2 more CHECK constraints in the source

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_git_pull_requests_primary_issue_id | workspace_id, primary_issue_id | primary_issue_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (issues) |
| ix_git_pull_requests_project_id | workspace_id, project_id | project_id IS NOT NULL |  | FK support: parent delete check and the children list of the parent (projects) |
| ix_git_pull_requests_team_id | workspace_id, team_id |  |  | FK support: parent delete check and the children list of the parent (teams) |

- RLS: **tenant**
- Events: `review_pr.synced`, `review_pr.risk_updated`, `review_pr.stack_changed`, `review_pr.labels_changed`, `review_pr.draft_converted`, `review_pr.merge_requested`
- Permission atoms: `review.read`, `review.manage`
- JSONB columns: `checks_summary`, `risk`, `preview_links`, `agent`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `git_pr_reviewers`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#293-git_pr_reviewers) (line 3640, section 29.3)

**Purpose.** Rows are replaced as a set per sync (diff applied: insert, update status, delete missing).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `pr_id` | uuid | no |  |  |  |
| `reviewer_kind` | text | no |  |  |  |
| `reviewer_external` | text | no |  |  |  |
| `reviewer_user_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `is_bot` | boolean | no | false |  |  |
| `via_team` | text | yes |  |  |  |
| `team_member_count` | int | yes |  |  |  |
| `status` | text | no |  |  |  |
| `requested_at` | timestamptz | yes |  |  |  |
| `reviewed_at` | timestamptz | yes |  |  |  |
| `last_review_sha` | text | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (reviewer_user_id) -> `users`(id)
- **CHECK** `reviewer_kind: reviewer_kind IN ('user','team')`
- **CHECK** `status: status IN ('requested','approved','changes_requested','commented','dismissed')`

- RLS: **tenant**
- Events: `review_pr.review_requested`
- Permission atoms: `review.read`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `review_threads_sync`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#294-review_threads_sync) (line 3663, section 29.4)

**Purpose.** Holds ids and flags for badges ("3 unresolved"), unread markers and the thread count per file; **never** comment text.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `pr_id` | uuid | no |  |  |  |
| `provider_thread_id` | text | no |  |  |  |
| `root_comment_id` | text | yes |  |  |  |
| `kind` | text | no | 'inline' |  |  |
| `path` | text | yes |  |  |  |
| `side` | text | yes |  |  |  |
| `line` | int | yes |  |  |  |
| `start_line` | int | yes |  |  |  |
| `outdated` | boolean | no | false |  |  |
| `resolved` | boolean | no | false |  |  |
| `comment_count` | int | no | 0 |  |  |
| `last_comment_at` | timestamptz | yes |  |  |  |
| `last_comment_author_external` | text | yes |  |  |  |
| `last_comment_is_bot` | boolean | no | false |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (pr_id, provider_thread_id)
- **CHECK** `kind: kind IN ('inline','file','conversation')`
- **CHECK** `path: char_length(path) &lt;= 1024`
- **CHECK** `side: side IN ('old','new')`

- RLS: **tenant**
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `review_user_state`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#295-review_user_state) (line 3685, section 29.5)

**Purpose.** Events: `review_snooze.set`, `review_snooze.cleared`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `user_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `pr_id` | uuid | no |  |  |  |
| `last_seen_at` | timestamptz | yes |  |  |  |
| `last_seen_head_sha` | text | yes |  |  |  |
| `last_seen_comment_at` | timestamptz | yes |  |  |  |
| `snooze_mode` | text | yes |  |  |  |
| `snooze_until` | timestamptz | yes |  |  |  |
| `snoozed_at` | timestamptz | yes |  |  |  |
| `snooze_baseline_comment_at` | timestamptz | yes |  |  |  |
| `reviewed_paths` | jsonb | no | '{}' |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (user_id, pr_id)
- **FK**: (user_id) -> `users`(id)
- **CHECK** `(snooze_mode IS NULL) = (snoozed_at IS NULL)`
- **CHECK** `snooze_mode IS DISTINCT FROM 'time' OR snooze_until IS NOT NULL`
- **CHECK** `snooze_mode: snooze_mode IN ('time','until_comment','until_rereview')`

- RLS: **tenant**
- Events: `review_snooze.set`, `review_snooze.cleared`
- Permission atoms: `review.read`
- JSONB columns: `reviewed_paths`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `review_preferences`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#296-review_preferences) (line 3710, section 29.6)

**Purpose.** Events: `review_prefs.updated`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `user_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `enabled` | boolean | no | true |  |  |
| `tab_order` | text[] | no | '{created |  |  |
| `list_display` | jsonb | no | '{}' |  |  |
| `include_team_requests_in_list` | boolean | no | true |  |  |
| `count_team_requests_in_badge` | boolean | no | true |  |  |
| `merge_strategy` | text | no | 'squash' |  |  |
| `auto_convert_drafts` | boolean | no | false |  |  |
| `diff_layout` | text | no | 'unified' |  |  |
| `structural_highlight` | boolean | no | false |  |  |
| `hide_test` | boolean | no | true |  |  |
| `hide_generated` | boolean | no | true |  |  |
| `hide_reviewed` | boolean | no | false |  |  |
| `code_theme_light` | text | no | 'github-light' |  |  |
| `code_theme_dark` | text | no | 'github-dark' |  |  |
| `theme_use_background` | boolean | no | false |  |  |
| `show_diagonal_lines` | boolean | no | false |  |  |
| `font_size` | smallint | no | 13 |  |  |
| `line_height` | smallint | no | 150 |  |  |
| `notif_comments` | text | no | 'all' |  |  |
| `notif_review_requests` | boolean | no | true |  |  |
| `notif_team_review_requests` | boolean | no | true |  |  |
| `notif_checks` | boolean | no | true |  |  |
| `open_prs_in` | text | no | 'draqen' |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, user_id)
- **FK**: (user_id) -> `users`(id)
- **CHECK** `list_display: pg_column_size(list_display) &lt;= 4096`
- **CHECK** `merge_strategy: merge_strategy IN ('squash','rebase','merge','ask')`
- **CHECK** `diff_layout: diff_layout IN ('unified','split')`
- **CHECK** `font_size: font_size BETWEEN 10 AND 20`
- **CHECK** `line_height: line_height BETWEEN 100 AND 200`
- **CHECK** `notif_comments: notif_comments IN ('all','exclude_bots','none')`
- **CHECK** `open_prs_in: open_prs_in IN ('draqen','provider')`

- RLS: **tenant**
- Events: `review_prefs.updated`
- Permission atoms: `review.preferences`
- JSONB columns: `list_display`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `repo_review_settings`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#297-repo_review_settings) (line 3743, section 29.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `repo_link_id` | uuid | no |  | UK |  |
| `ai_allowed` | boolean | no | false |  |  |
| `ai_allowed_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `ai_allowed_at` | timestamptz | yes |  |  |  |
| `allow_merge_from_draqen` | boolean | no | true |  |  |
| `secret_scan` | boolean | yes |  |  |  |
| `category_overrides` | jsonb | no | '[]' |  |  |
| `attr_rules` | jsonb | yes |  |  |  |
| `attr_rules_sha` | text | yes |  |  |  |
| `attr_rules_fetched_at` | timestamptz | yes |  |  |  |
| `attr_rules_truncated` | boolean | no | false |  |  |
| `trusted_extension_authors` | text[] | no | '{}' |  |  |
| `allowed_merge_methods` | text[] | no | '{}' |  |  |
| `merge_methods_checked_at` | timestamptz | yes |  |  |  |
| `hook_has_review_events` | boolean | no | false |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (repo_link_id)
- **FK (inferred)**: (ai_allowed_by_id) -> `users`(id)
- **CHECK** `category_overrides: jsonb_array_length(category_overrides) &lt;= 100`
- **CHECK** `trusted_extension_authors: cardinality(trusted_extension_authors) &lt;= 50`

- RLS: **tenant**
- Events: `review_code_access.changed`, `review_mode.changed`
- Permission atoms: `review.manage`, `review.code_access.manage`
- JSONB columns: `category_overrides`, `attr_rules`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `review_guides`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#298-review_guides) (line 3766, section 29.8)

**Purpose.** Events: `review_guide.requested\|generated\|failed`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `pr_id` | uuid | no |  |  |  |
| `head_sha` | text | no |  |  |  |
| `prompt_version` | smallint | no |  |  |  |
| `model_id` | text | no |  |  |  |
| `status` | text | no |  |  |  |
| `error_code` | text | yes |  |  |  |
| `requested_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `trigger` | text | no |  |  |  |
| `sections` | jsonb | yes |  |  |  |
| `risk_areas` | jsonb | yes |  |  |  |
| `input_tokens` | int | yes |  |  |  |
| `output_tokens` | int | yes |  |  |  |
| `generated_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (pr_id, head_sha, prompt_version, model_id)
- **FK (inferred)**: (requested_by_id) -> `users`(id)
- **CHECK** `status: status IN ('queued','running','ready','failed','stale')`
- **CHECK** `error_code: error_code IN ('quota','too_large','provider_error','not_allowed')`
- **CHECK** `trigger: trigger IN ('user','auto')`
- **CHECK** `sections: pg_column_size(sections) &lt;= 65536`

- RLS: **tenant**
- Events: `review_guide.requested`, `review_guide.generated`, `review_guide.failed`
- JSONB columns: `sections`, `risk_areas`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `review_cache_entries`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#299-review_cache_entries-option-2-normally-empty) (line 3788, section 29.9)

**Purpose.** Events: `review_cache.changed`.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `repo_link_id` | uuid | no |  |  |  |
| `pr_id` | uuid | yes |  |  |  |
| `head_sha` | text | no |  |  |  |
| `key_hash` | bytea | no |  |  |  |
| `storage` | text | no |  |  |  |
| `s3_key` | text | yes |  |  |  |
| `bytes` | int | no |  |  |  |
| `expires_at` | timestamptz | no |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, repo_link_id, head_sha, key_hash)
- **CHECK** `storage: storage IN ('s3','memory')`

- RLS: **tenant**
- Events: `review_cache.changed`
- Diagram: [Licences, abuse state, code reviews](../er/06-automation-integrations-platform-licensing-code-reviews.md)

### `control.tenant_databases`

domain `automation-integrations-platform` · scope **instance**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#302-controltenant_databases) (line 3882, section 30.2)

**Purpose.** one row per physical database (pooled databases and silos) that can host companies.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `database_ref` | text | no |  | PK |  |
| `kind` | text | no |  |  |  |
| `engine` | text | no |  |  |  |
| `access_mode` | text | no | 'rds' |  |  |
| `region` | text | no |  |  |  |
| `cloud_account_ref` | text | yes |  |  |  |
| `dsn_secret_ref` | text | no |  |  |  |
| `system_dsn_secret_ref` | text | yes |  |  |  |
| `migrate_dsn_secret_ref` | text | no |  |  |  |
| `auth_method` | text | no | 'secret' |  |  |
| `kms_key_ref` | text | yes |  |  |  |
| `pg_version` | int | yes |  |  |  |
| `max_client_connections` | int | no | 100 |  |  |
| `max_schemas` | int | yes |  |  |  |
| `accepting_new` | boolean | no | true |  |  |
| `status` | text | no | 'provisioning' |  |  |
| `schema_head` | jsonb | no | '{}'::jsonb |  |  |
| `schema_checked_at` | timestamptz | yes |  |  |  |
| `iac_stack_ref` | text | yes |  |  |  |
| `probe_state` | jsonb | no | '{}'::jsonb |  |  |
| `tags` | jsonb | no | '{}'::jsonb |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `database_ref`
- **CHECK** `dsn_secret_ref !~ '://' AND migrate_dsn_secret_ref !~ '://' AND coalesce(system_dsn_secret_ref,'') !~ '://'`
- **CHECK** `dsn_secret_ref ~ '^(arn:aws[a-z-]*:(secretsmanager\|ssm):\|ssm:\|secretsmanager:\|file:\|iam:)'`
- **CHECK** `kind = 'pooled' OR max_schemas IS NULL`
- **CHECK** `database_ref: database_ref ~ '^[a-z][a-z0-9-]{1,40}$'`
- **CHECK** `kind: kind IN ('pooled','silo')`
- **CHECK** `engine: engine IN ('rds','aurora','neon','external')`
- **CHECK** `access_mode: access_mode IN ('rds','rds-proxy','neon')`
- **CHECK** `auth_method: auth_method IN ('secret','iam')`
- **CHECK** `max_client_connections: max_client_connections &gt; 0`
- **CHECK** `max_schemas: max_schemas IS NULL OR max_schemas &gt; 0`
- **CHECK** `status: status IN ('provisioning','active','read_only','draining','failed','retired')`

- RLS: **none** - RLS: none (control schema, role-gated)
- Events: `tenant_database.registered`, `tenant_database.status_changed`, `tenant.placement_changed`
- Permission atoms: `instance.tenant.database.manage`
- JSONB columns: `schema_head`, `probe_state`, `tags`
- Referenced by (3): `control.fleet_migration_items`, `control.tenant_moves`, `control.tenant_placements`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_placements`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#303-controltenant_placements) (line 3920, section 30.3)

**Purpose.** **the** workspace -&gt; database mapping.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `slug` | citext | no |  |  |  |
| `database_ref` | text | no |  | FK -&gt; `control.tenant_databases`.database_ref |  |
| `tier` | text | no | 'pooled' |  |  |
| `schema_name` | text | yes |  |  |  |
| `db_role_name` | text | yes |  |  |  |
| `region` | text | no |  |  |  |
| `epoch` | bigint | no | 1 |  |  |
| `status` | text | no | 'provisioning' |  |  |
| `status_reason` | text | yes |  |  |  |
| `failed_step` | text | yes |  |  |  |
| `ring` | text | no | 'standard' |  |  |
| `lane` | text | no | 'standard' |  |  |
| `kms_mode` | text | no | 'shared_kek' |  |  |
| `kms_key_ref` | text | yes |  |  |  |
| `data_key_version` | int | no | 1 |  |  |
| `s3_bucket` | text | yes |  |  |  |
| `s3_prefix` | text | no |  |  |  |
| `s3_scope` | text | no | 'prefix_check' |  |  |
| `support_access_policy` | text | no | 'consent_required' |  |  |
| `support_access_until` | timestamptz | yes |  |  |  |
| `schema_epoch` | bigint | no | 0 |  |  |
| `migration_state` | text | no | 'current' |  |  |
| `move_id` | uuid | yes |  |  |  |
| `contract_ref` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `workspace_id`
- **FK**: (database_ref) -> `control.tenant_databases`(database_ref)
- **CHECK** `(tier = 'schema') = (schema_name IS NOT NULL AND db_role_name IS NOT NULL)`
- **CHECK** `kms_mode &lt;&gt; 'company_cmk' OR kms_key_ref IS NOT NULL`
- **CHECK** `status &lt;&gt; 'failed' OR failed_step IS NOT NULL`
- **CHECK** `s3_prefix ~ '^[A-Za-z0-9/_-]+/$' AND s3_prefix NOT LIKE '%//%' AND s3_prefix NOT LIKE '%..%'`
- **CHECK** `slug: slug ~ '^[a-z0-9][a-z0-9-]{1,38}$'`
- **CHECK** `tier: tier IN ('pooled','schema','silo')`
- **CHECK** `epoch: epoch &gt;= 1`
- **CHECK** `status: status IN ('provisioning','active','read_only','suspended','moving','exporting','pending_deletion','deleted','failed')`
- **CHECK** `ring: ring IN ('internal','early','standard','late')`
- **CHECK** `lane: lane IN ('standard','priority','isolated')`
- **CHECK** `kms_mode: kms_mode IN ('shared_kek','company_cmk')`
- **CHECK** `s3_scope: s3_scope IN ('prefix_check','session_policy')`
- ... 2 more CHECK constraints in the source

- RLS: **tenant-custom** - RLS: none (role-gated)
- Events: `tenant.provisioned`, `tenant.placement_changed`, `tenant.status_changed`, `tenant.ring_changed`
- Permission atoms: `instance.tenant.provision`, `instance.tenant.placement.manage`, `workspace.placement.read`
- Referenced by (6): `control.tenant_limits`, `control.tenant_member_index`, `control.tenant_moves`, `control.tenant_realm_index`, `control.tenant_summary`, `control.tenant_usage_rollup`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_limits`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#304-controltenant_limits) (line 3969, section 30.4)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK, FK -&gt; `control.tenant_placements`.workspace_id |  |
| `rate_rps` | int | no | 50 |  |  |
| `rate_burst` | int | no | 200 |  |  |
| `max_concurrency` | int | no | 10 |  |  |
| `strict_concurrency` | boolean | no | false |  |  |
| `jobs_max_running` | int | no | 4 |  |  |
| `jobs_per_minute` | int | no | 300 |  |  |
| `queue_weight` | int | no | 1 |  |  |
| `max_upload_bytes` | bigint | yes |  |  |  |
| `max_db_bytes_soft` | bigint | yes |  |  |  |
| `max_db_bytes_hard` | bigint | yes |  |  |  |
| `max_storage_bytes` | bigint | yes |  |  |  |
| `kill_switches` | jsonb | no | '{}'::jsonb |  |  |
| `note` | text | yes |  |  |  |
| `updated_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `workspace_id`
- **FK**: (workspace_id) -> `control.tenant_placements`(workspace_id)
- **FK (inferred)**: (updated_by_id) -> `users`(id)
- **CHECK** `rate_rps: rate_rps &gt; 0`
- **CHECK** `rate_burst: rate_burst &gt; 0`
- **CHECK** `max_concurrency: max_concurrency &gt; 0`
- **CHECK** `jobs_max_running: jobs_max_running &gt; 0`
- **CHECK** `jobs_per_minute: jobs_per_minute &gt; 0`
- **CHECK** `queue_weight: queue_weight BETWEEN 1 AND 100`
- **CHECK** `max_db_bytes_hard: max_db_bytes_hard IS NULL OR max_db_bytes_soft IS NULL OR max_db_bytes_hard &gt;= max_db_bytes_soft`
- **CHECK** `kill_switches: jsonb_typeof(kill_switches) = 'object'`

- RLS: **tenant**
- Events: `tenant.limits_changed`, `tenant.kill_switch_set`
- Permission atoms: `instance.tenant.limits.manage`, `instance.tenant.killswitch.manage`
- JSONB columns: `kill_switches`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_moves`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#305-controltenant_moves-controlfleet_migration_runs-controlfleet_migration_items) (line 3994, section 30.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  | FK -&gt; `control.tenant_placements`.workspace_id |  |
| `from_database_ref` | text | no |  |  |  |
| `from_tier` | text | no |  |  |  |
| `from_schema_name` | text | yes |  |  |  |
| `from_epoch` | bigint | no |  |  |  |
| `to_database_ref` | text | no |  | FK -&gt; `control.tenant_databases`.database_ref |  |
| `to_tier` | text | no |  |  |  |
| `to_schema_name` | text | yes |  |  |  |
| `method` | text | no |  |  |  |
| `state` | text | no | 'planned' |  |  |
| `publication_name` | text | yes |  |  |  |
| `subscription_name` | text | yes |  |  |  |
| `started_at` | timestamptz | yes |  |  |  |
| `cutover_at` | timestamptz | yes |  |  |  |
| `done_at` | timestamptz | yes |  |  |  |
| `write_pause_started_at` | timestamptz | yes |  |  |  |
| `write_pause_ms` | int | yes |  |  |  |
| `rollback_until` | timestamptz | yes |  |  |  |
| `verify_report` | jsonb | no | '{}'::jsonb |  |  |
| `error` | text | yes |  |  |  |
| `failed_step` | text | yes |  |  |  |
| `requested_by_id` | uuid | no |  | FK -&gt; `users`.id? |  |
| `approved_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **FK**: (workspace_id) -> `control.tenant_placements`(workspace_id)
- **FK**: (to_database_ref) -> `control.tenant_databases`(database_ref)
- **FK (inferred)**: (requested_by_id) -> `users`(id)
- **FK (inferred)**: (approved_by_id) -> `users`(id)
- **CHECK** `to_database_ref &lt;&gt; from_database_ref OR to_tier &lt;&gt; from_tier OR to_schema_name IS DISTINCT FROM from_schema_name`
- **CHECK** `to_tier: to_tier IN ('pooled','schema','silo')`
- **CHECK** `method: method IN ('logical_replication','copy_readonly')`
- **CHECK** `state: state IN ('planned','provisioning','copying','verifying','cutover','soak','cleanup','done','failed','aborted','rolled_back')`

- RLS: **tenant**
- JSONB columns: `verify_report`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.fleet_migration_runs`

domain `automation-integrations-platform` · scope **instance**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#305-controltenant_moves-controlfleet_migration_runs-controlfleet_migration_items) (line 3994, section 30.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `code_version` | text | no |  |  |  |
| `min_schema` | jsonb | no |  |  |  |
| `target_head` | jsonb | no |  |  |  |
| `mode` | text | no |  |  |  |
| `parallelism` | int | no | 4 |  |  |
| `fail_fast` | boolean | no | false |  |  |
| `state` | text | no | 'planned' |  |  |
| `current_ring` | text | yes |  |  |  |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `started_by_type` | text | no |  |  |  |
| `started_by_id` | uuid | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **Polymorphic ref**: (`started_by_type`, `started_by_id`) (targets not stated)
- **CHECK** `mode: mode IN ('expand','contract')`
- **CHECK** `parallelism: parallelism BETWEEN 1 AND 32`
- **CHECK** `state: state IN ('planned','running','halted','done','failed','cancelled')`
- **CHECK** `started_by_type: started_by_type IN ('pipeline','instance_admin')`

- RLS: **none**
- JSONB columns: `min_schema`, `target_head`
- Referenced by (1): `control.fleet_migration_items`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.fleet_migration_items`

domain `automation-integrations-platform` · scope **instance**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#305-controltenant_moves-controlfleet_migration_runs-controlfleet_migration_items) (line 3994, section 30.5)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `run_id` | uuid | no |  | FK -&gt; `control.fleet_migration_runs`.id |  |
| `database_ref` | text | no |  | FK -&gt; `control.tenant_databases`.database_ref |  |
| `schema_name` | text | yes |  |  |  |
| `ring` | text | no |  |  |  |
| `ord` | int | no |  |  |  |
| `module` | text | no |  |  |  |
| `migration` | text | no |  |  |  |
| `state` | text | no | 'pending' |  |  |
| `attempts` | int | no | 0 |  |  |
| `started_at` | timestamptz | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |
| `duration_ms` | int | yes |  |  |  |
| `error` | text | yes |  |  |  |
| `sqlstate` | text | yes |  |  |  |

- **PK** (documented): `id`
- **FK**: (run_id) -> `control.fleet_migration_runs`(id)
- **FK**: (database_ref) -> `control.tenant_databases`(database_ref)
- **CHECK** `ring: ring IN ('internal','early','standard','late')`
- **CHECK** `state: state IN ('pending','running','done','failed','skipped')`

- RLS: **none**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `tenant_data_keys`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#306-tenant-side-keys-and-fence) (line 4041, section 30.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `generation` | int | no |  |  |  |
| `wrapped_key` | bytea | no |  |  |  |
| `kek_ref` | text | no |  |  |  |
| `encryption_context` | jsonb | no |  |  |  |
| `status` | text | no | 'active' |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `retired_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, generation)
- **CHECK** `encryption_context-&gt;&gt;'workspace_id' = workspace_id::text`
- **CHECK** `status: status IN ('active','rotating','retired','shredded')`

- RLS: **tenant**
- JSONB columns: `encryption_context`
- Referenced by (1): `browser_store_keys`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `app.tenant_fence`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#306-tenant-side-keys-and-fence) (line 4041, section 30.6)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK |  |
| `epoch` | bigint | no |  |  |  |
| `state` | text | no |  |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`
- **CHECK** `epoch: epoch &gt;= 1`
- **CHECK** `state: state IN ('target','active','read_only','moved','deleted')`

- RLS: **tenant**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_realm_index`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#307-controltenant_realm_index-controltenant_member_index-controltenant_summary-controltenant_usage_rollup) (line 4085, section 30.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `realm_id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  | FK -&gt; `control.tenant_placements`.workspace_id |  |
| `provider` | text | no |  |  |  |
| `issuer` | text | no |  |  |  |
| `audience` | text | no |  |  |  |
| `member_type` | text | yes |  |  |  |
| `is_enabled` | boolean | no | true |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `realm_id`
- **FK**: (workspace_id) -> `control.tenant_placements`(workspace_id)

- RLS: **tenant**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_member_index`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#307-controltenant_realm_index-controltenant_member_index-controltenant_summary-controltenant_usage_rollup) (line 4085, section 30.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `user_id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  | PK, FK -&gt; `control.tenant_placements`.workspace_id |  |
| `member_type` | text | no |  |  |  |
| `status` | text | no |  |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `user_id`, `workspace_id`
- **FK**: (workspace_id) -> `control.tenant_placements`(workspace_id)
- **CHECK** `member_type: member_type IN ('internal','customer','guest')`

- RLS: **tenant**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_summary`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#307-controltenant_realm_index-controltenant_member_index-controltenant_summary-controltenant_usage_rollup) (line 4085, section 30.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK, FK -&gt; `control.tenant_placements`.workspace_id |  |
| `slug` | citext | no |  |  |  |
| `name` | text | no |  |  |  |
| `status` | text | no |  |  |  |
| `plan_key` | text | yes |  |  |  |
| `billable_seats` | numeric(10,2) | no | 0 |  |  |
| `storage_bytes` | bigint | no | 0 |  |  |
| `db_bytes` | bigint | no | 0 |  |  |
| `member_count` | int | no | 0 |  |  |
| `owner_email` | citext | yes |  |  |  |
| `tier` | text | no |  |  |  |
| `region` | text | no |  |  |  |
| `ring` | text | no |  |  |  |
| `created_at` | timestamptz | no |  |  |  |
| `last_active_at` | timestamptz | yes |  |  |  |
| `synced_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `workspace_id`
- **FK**: (workspace_id) -> `control.tenant_placements`(workspace_id)

- RLS: **tenant**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `control.tenant_usage_rollup`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#307-controltenant_realm_index-controltenant_member_index-controltenant_summary-controltenant_usage_rollup) (line 4085, section 30.7)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `workspace_id` | uuid | no |  | PK, FK -&gt; `control.tenant_placements`.workspace_id |  |
| `day` | date | no |  | PK |  |
| `metrics` | jsonb | no |  |  |  |

- **PK** (documented): `workspace_id`, `day`
- **FK**: (workspace_id) -> `control.tenant_placements`(workspace_id)
- **CHECK** `metrics: jsonb_typeof(metrics) = 'object'`

- RLS: **tenant**
- JSONB columns: `metrics`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `support_access_grants`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#308-support_access_grants-tenant-table-rls-std-and-instance_operator_scopes) (line 4121, section 30.8)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `requested_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `requested_by_kind` | text | no |  |  |  |
| `grantee_user_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `access_level` | text | no |  |  |  |
| `scope_type` | text | no | 'workspace' |  |  |
| `scope_ids` | uuid[] | no | '{}' |  |  |
| `reason` | text | no |  |  |  |
| `ticket_ref` | text | yes |  |  |  |
| `consent_state` | text | no | 'pending' |  |  |
| `customer_consent` | boolean | no | false |  |  |
| `consent_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `consent_at` | timestamptz | yes |  |  |  |
| `cosigned_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `starts_at` | timestamptz | yes |  |  |  |
| `expires_at` | timestamptz | no |  |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  | FK -&gt; `users`.id |  |
| `revoke_reason` | text | yes |  |  |  |
| `last_used_at` | timestamptz | yes |  |  |  |
| `use_count` | int | no | 0 |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `version` | int | no | 1 |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **FK**: (consent_by_id) -> `users`(id)
- **FK**: (cosigned_by_id) -> `users`(id)
- **FK**: (grantee_user_id) -> `users`(id)
- **FK**: (requested_by_id) -> `users`(id)
- **FK**: (revoked_by_id) -> `users`(id)
- **CHECK** `expires_at &gt; coalesce(starts_at, created_at)`
- **CHECK** `expires_at &lt;= coalesce(starts_at, created_at) + CASE access_level WHEN 'write' THEN interval '8 hours' ELSE interval '72 hours' END`
- **CHECK** `consent_state &lt;&gt; 'approved' OR (customer_consent AND consent_by_id IS NOT NULL)`
- **CHECK** `consent_state &lt;&gt; 'emergency' OR cosigned_by_id IS NOT NULL`
- **CHECK** `scope_type = 'workspace' OR cardinality(scope_ids) &gt; 0`
- **CHECK** `requested_by_kind: requested_by_kind IN ('operator','company_admin','superadmin')`
- **CHECK** `access_level: access_level IN ('diagnostics','read','write')`
- **CHECK** `scope_type: scope_type IN ('workspace','team')`
- **CHECK** `reason: length(reason) BETWEEN 10 AND 1000`
- **CHECK** `consent_state: consent_state IN ('pending','approved','denied','emergency')`

- RLS: **tenant**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `instance_operator_scopes`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#308-support_access_grants-tenant-table-rls-std-and-instance_operator_scopes) (line 4121, section 30.8)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  | standard column (macro) |
| `user_id` | uuid | no |  | FK -&gt; `instance_admins`.user_id |  |
| `atoms` | text[] | no |  |  |  |
| `scope_kind` | text | no | 'all' |  |  |
| `rings` | text[] | yes |  |  |  |
| `workspace_ids` | uuid[] | yes |  |  |  |
| `database_refs` | text[] | yes |  |  |  |
| `expires_at` | timestamptz | yes |  |  |  |
| `granted_by_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `note` | text | yes |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |

- **PK** (documented): `id`
- **FK**: (granted_by_id) -> `users`(id)
- **FK**: (user_id) -> `instance_admins`(user_id)
- **CHECK** `(scope_kind='rings') = (rings IS NOT NULL)`
- **CHECK** `(scope_kind='workspaces') = (workspace_ids IS NOT NULL)`
- **CHECK** `(scope_kind='databases') = (database_refs IS NOT NULL)`
- **CHECK** `atoms: cardinality(atoms) &gt; 0`
- **CHECK** `scope_kind: scope_kind IN ('all','rings','workspaces','databases')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_instance_operator_scopes_user_id | workspace_id, user_id |  |  | FK support: parent delete check and the children list of the parent (instance_admins) |

- RLS: **tenant**
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `archive_manifests`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#312-archive_manifests) (line 4206, section 31.2)

**Purpose.** Indexes: `ix_am_period (workspace_id, period DESC) WHERE state IN ('verified','live')` (manifest list for the admin page and rewrite jobs); `ix_am_open (updated_at) WHERE state IN ('writing','rewriting')` (janitor for abandoned writes).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `period` | date | no |  |  |  |
| `seq` | smallint | no | 1 |  |  |
| `store_ref` | text | no |  |  |  |
| `object_key` | text | no |  |  |  |
| `index_key` | text | no |  |  |  |
| `format` | text | no | 'jsonl_zstd_frames' |  |  |
| `schema_version` | smallint | no | 1 |  |  |
| `issue_count` | int | no |  |  |  |
| `byte_size` | bigint | no |  |  |  |
| `sha256` | text | no |  |  |  |
| `data_key_enc` | bytea | no |  |  |  |
| `key_epoch` | int | no |  |  |  |
| `state` | text | no | 'writing' |  |  |
| `verified_at` | timestamptz | yes |  |  |  |
| `deleted_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, object_key)
- **Unique** (workspace_id, period, seq)
- **CHECK** `period: period = date_trunc('month', period)::date`
- **CHECK** `format: format IN ('jsonl_zstd_frames')`
- **CHECK** `issue_count: issue_count &gt;= 0`
- **CHECK** `byte_size: byte_size &gt;= 0`
- **CHECK** `sha256: sha256 ~ '^[0-9a-f]{64}$'`
- **CHECK** `state: state IN ('writing','verified','live','rewriting','deleted')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_am_period | workspace_id, period DESC | state IN ('verified','live') |  | (manifest list for the admin page and rewrite jobs) |
| ix_am_open | updated_at | state IN ('writing','rewriting') |  | (janitor for abandoned writes) |

- RLS: **tenant**
- Events: `archive.object_written`, `archive.object_deleted`
- Referenced by (1): `issues`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `archive_runs`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#313-archive_runs) (line 4237, section 31.3)

**Purpose.** Indexes: `ix_ar_day (workspace_id, day DESC)` (admin history).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `day` | date | no |  |  |  |
| `cutoff` | timestamptz | no |  |  |  |
| `state` | text | no | 'running' |  |  |
| `skip_reason` | text | yes |  |  |  |
| `candidates` | int | no | 0 |  |  |
| `archived` | int | no | 0 |  |  |
| `failed` | int | no | 0 |  |  |
| `bytes_written` | bigint | no | 0 |  |  |
| `hot_bytes_freed_estimate` | bigint | yes |  |  |  |
| `cursor` | jsonb | yes |  |  |  |
| `error_code` | text | yes |  |  |  |
| `finished_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, day)
- **Unique** (workspace_id, id)
- **CHECK** `state: state IN ('running','done','partial','failed','skipped')`
- **CHECK** `skip_reason: skip_reason IN ('flag_off','legal_hold','banned','object_store_down','lock_busy')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_ar_day | workspace_id, day DESC |  |  | (admin history) |

- RLS: **tenant**
- Retention: 400 days (SYS purge, same job as `daily_job_runs`)
- JSONB columns: `cursor`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `archive_tombstones`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#314-archive_tombstones) (line 4258, section 31.4)

**Purpose.** Indexes: `ix_at_pending (workspace_id, manifest_id) WHERE state = 'pending'` (rewrite job input).

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id? |  |
| `manifest_id` | uuid | no |  |  |  |
| `reason` | text | no |  |  |  |
| `requested_by_id` | uuid | yes |  | FK -&gt; `users`.id? |  |
| `requested_at` | timestamptz | no | now() |  |  |
| `state` | text | no | 'pending' |  |  |
| `applied_at` | timestamptz | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, issue_id, manifest_id)
- **FK (inferred)**: (issue_id) -> `issues`(id)
- **FK (inferred)**: (requested_by_id) -> `users`(id)
- **CHECK** `reason: reason IN ('erasure_request','retention_purge','workspace_delete','legal_removal')`
- **CHECK** `state: state IN ('pending','applied','blocked_legal_hold')`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_at_pending | workspace_id, manifest_id | state = 'pending' |  | (rewrite job input) |

- RLS: **tenant**
- Retention: applied rows kept 400 days as the erasure record (no personal data: ids only).
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `issue_external_ids`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#319-issue_external_ids) (line 4323, section 31.9)

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id |  |
| `source` | text | no |  |  |  |
| `id_kind` | text | no |  |  |  |
| `external_id` | text | no |  |  |  |
| `external_url` | text | yes |  |  |  |
| `external_ref_id` | uuid | yes |  | FK -&gt; `external_refs`.id? |  |
| `import_job_id` | uuid | yes |  | FK -&gt; `import_jobs`.id |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, source, external_id)
- **tenant composite FK**: (workspace_id, import_job_id) -> `import_jobs`(workspace_id, id) ON DELETE SET NULL
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **FK (inferred)**: (external_ref_id) -> `external_refs`(id)
- **CHECK** `source: source ~ '^[a-z][a-z0-9_]{1,31}$'`
- **CHECK** `id_kind: id_kind IN ('key','uuid','ref','number')`
- **CHECK** `external_id: length(external_id) BETWEEN 1 AND 300`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_iei_issue | workspace_id, issue_id |  |  | (child list of an issue and the cascade FK check) |
| ix_iei_lookup | workspace_id, lower(external_id) |  |  | (exact, case-insensitive lookup for `GET /v1/issues/by-external-id` and the search box when the query looks l… |
| ix_iei_trgm | workspace_id, lower(external_id) gin_trgm_ops |  | gin | (prefix and substring lookup of source ids in search; `btree_gin` makes the tenant column leading; ids are sh… |
| ix_iei_import_job | workspace_id, import_job_id | import_job_id IS NOT NULL |  | (rollback and import report) |

- RLS: **tenant-custom** - RLS: standard
- Retention: kept with the issue and the stub; deleted by the cascade when the stub is purged (including erasure) and by import rollback; **never** cleared by tiering
- Events: `issue.updated`, `import_jobs.stats`
- Permission atoms: `issue.read`, `import.create`, `issue.update`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `issue_archive_search`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#3110-issue_archive_search) (line 4350, section 31.10)

**Purpose.** the searchable projection of a stub that goes beyond the stub columns.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `issue_id` | uuid | no |  | FK -&gt; `issues`.id |  |
| `fields_version` | int | no |  |  |  |
| `excerpt` | text | yes |  |  |  |
| `excerpt_chars` | smallint | yes |  |  |  |
| `search` | tsvector | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, issue_id)
- **Unique** (workspace_id, id)
- **tenant composite FK**: (workspace_id, issue_id) -> `issues`(workspace_id, id) ON DELETE CASCADE
- **CHECK** `(excerpt IS NULL) = (excerpt_chars IS NULL)`
- **CHECK** `excerpt: excerpt IS NULL OR length(excerpt) &lt;= 1000`
- **CHECK** `excerpt_chars: excerpt_chars IS NULL OR excerpt_chars BETWEEN 50 AND 1000`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_ias_search | workspace_id, search | excerpt IS NOT NULL | gin | (excerpt search, partial: only workspaces that turned the excerpt on pay for it) |
| ix_ias_version | workspace_id, fields_version |  |  | (the rebuild job finds stubs with `fields_version &lt; current`, resumable by cursor); the unique |
| UNIQUE | workspace_id, issue_id |  |  | doubles as the FK index |

- RLS: **tenant-custom** - RLS: standard; the excerpt is read only through the issue's visibility predicate (security level, customer visibility), as the title is
- Retention: deleted by the cascade with the stub, **and** the row's excerpt is deleted in the same transaction as an erasure tombstone is written (A7), and when an admin unarchives the issue (the row is removed)
- Events: `setting.updated`, `archive.stub_rebuild_completed`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)

### `browser_store_keys`

domain `automation-integrations-platform` · scope **tenant**  
Source: [`06-automation-integrations-platform.md`](../../data-model/06-automation-integrations-platform.md#321-browser_store_keys) (line 4392, section 32.1)

**Purpose.** one row per (workspace, user, browser profile) that has asked for an encryption key.

| Column | Type | Null | Default | Keys | Notes |
|---|---|---|---|---|---|
| `id` | uuid | no |  | PK |  |
| `workspace_id` | uuid | no |  |  |  |
| `created_at` | timestamptz | no | now() |  |  |
| `updated_at` | timestamptz | no | now() |  |  |
| `user_id` | uuid | no |  | FK -&gt; `users`.id |  |
| `device_id` | uuid | no |  |  |  |
| `session_id` | uuid | yes |  | FK -&gt; `user_sessions`.id |  |
| `label` | text | yes |  |  |  |
| `last_ip` | inet | yes |  |  |  |
| `status` | text | no | 'active' |  |  |
| `key_epoch` | int | no | 1 |  |  |
| `key_salt` | bytea | yes |  |  |  |
| `root_generation` | int | no |  | FK -&gt; `tenant_data_keys`.generation |  |
| `prev_key_epoch` | int | yes |  |  |  |
| `prev_key_salt` | bytea | yes |  |  |  |
| `prev_root_generation` | int | yes |  |  |  |
| `prev_valid_until` | timestamptz | yes |  |  |  |
| `rotated_at` | timestamptz | no | now() |  |  |
| `policy_version` | int | no |  |  |  |
| `last_issued_at` | timestamptz | no | now() |  |  |
| `issue_count` | int | no | 1 |  |  |
| `revoked_at` | timestamptz | yes |  |  |  |
| `revoke_reason` | text | yes |  |  |  |
| `revoked_by_type` | text | yes |  |  |  |
| `revoked_by_id` | uuid | yes |  |  |  |

- **PK** (documented): `id`
- **Unique** (workspace_id, id)
- **Unique** (workspace_id, user_id, device_id)
- **Unique** (workspace_id, generation)
- **tenant composite FK**: (workspace_id, root_generation) -> `tenant_data_keys`(workspace_id, generation)
- **tenant composite FK**: (workspace_id, session_id) -> `user_sessions`(workspace_id, id) ON DELETE SET NULL
- **FK**: (user_id) -> `users`(id)
- **Polymorphic ref**: (`revoked_by_type`, `revoked_by_id`) (targets not stated)
- **CHECK** `(status = 'active') = (key_salt IS NOT NULL)`
- **CHECK** `(status = 'revoked') = (revoked_at IS NOT NULL AND revoke_reason IS NOT NULL)`
- **CHECK** `(prev_key_epoch IS NULL) = (prev_key_salt IS NULL) AND (prev_key_epoch IS NULL) = (prev_valid_until IS NULL) AND (prev_key_epoch IS NULL) = (prev_root_generati…`
- **CHECK** `label: label IS NULL OR char_length(label) &lt;= 80`
- **CHECK** `status: status IN ('active','revoked')`
- **CHECK** `key_epoch: key_epoch &gt;= 1`
- **CHECK** `key_salt: key_salt IS NULL OR octet_length(key_salt) = 32`
- **CHECK** `prev_key_salt: prev_key_salt IS NULL OR octet_length(prev_key_salt) = 32`
- **CHECK** `issue_count: issue_count &gt;= 1`
- **CHECK** `revoke_reason: revoke_reason IN ('sign_out','device_removed','session_revoked','member_removed','banned','user_rotated','admin_rotated','policy_disabled','work…`

| Index | Columns | Predicate | Method | Purpose |
|---|---|---|---|---|
| ix_bsk_user | workspace_id, user_id | status = 'active' |  | (device cap check of 10 per user, "my devices", revoke all for a member) |
| ix_bsk_session | workspace_id, session_id | status = 'active' AND session_id IS NOT NULL |  | (revoke on `auth.session_revoked`, also the FK check) |
| ix_bsk_root | workspace_id, root_generation |  |  | (FK support and "which devices depend on this data key generation" when a generation is shredded) |
| ix_bsk_idle | last_issued_at | status = 'active' |  | (revoke after 180 days without an unlock, `idle_expired`) |
| ix_bsk_prev | prev_valid_until | prev_key_epoch IS NOT NULL |  | (clear expired previous keys) |
| ix_bsk_purge | revoked_at | status = 'revoked' |  | (purge 90 days after revoke) |

- RLS: **tenant** - RLS: tenant policy plus a **RESTRICTIVE** policy `AS RESTRICTIVE FOR ALL USING (user_id = nullif(current_setting('app.user_id', true), '')::uuid)`; admins never read rows: the admin page reads aggreg…
- Retention: purged 90 days after `revoked_at`; active rows unused for 180 days are revoked (`idle_expired`) first
- Events: `browser_store_key.registered`, `strict_data_rules.enabled`
- Permission atoms: `security_policy.manage`, `security_policy.read`, `me.sessions.manage`
- Diagram: [Multi-company control plane](../er/06-automation-integrations-platform-control-plane.md)
