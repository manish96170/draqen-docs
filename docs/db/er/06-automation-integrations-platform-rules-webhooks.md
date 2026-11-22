# Automation, integrations, platform: Rules engine and webhooks

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 17 tables, 18 relationships drawn, 5 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  rules {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    text kind
    text managed_by_type "null"
    uuid managed_by_id "null"
    boolean is_enabled
    text pause_reason "null"
    timestamptz paused_at "null"
    text trigger_type
    jsonb definition
    smallint definition_schema
    bytea definition_hash
    uuid config_version_id FK "-> config_versions"
    int published_version_no
    boolean has_draft
    text sort_key
    boolean stop_processing
    text run_as_type
    uuid run_as_role_id FK "-> roles"
    uuid owner_id FK "-> users"
    timestamptz owner_lost_at "null"
    smallint max_chain_depth "null"
    boolean allow_rule_origin_events
    int consecutive_failures
    int auto_disable_after
    timestamptz debug_until "null"
    timestamptz last_run_at "null"
    text last_run_status "null"
    boolean is_template
    text template_key "null"
    smallint step_count
    smallint action_count
    int version
    timestamptz deleted_at "null"
    text more_columns "+2 more, see tables doc"
  }
  rule_scope_items {
    uuid workspace_id
    uuid rule_id PK,FK "-> rules"
    text scope_type PK
    uuid scope_id PK
  }
  rule_references {
    uuid workspace_id
    uuid rule_id PK,FK "-> rules"
    text ref_type PK
    uuid ref_id PK
    text path PK
  }
  rule_schedules {
    uuid rule_id PK,FK "-> rules"
    uuid workspace_id
    text kind
    text cron "null"
    text timezone
    int interval_s "null"
    jsonb relative "null"
    timestamptz next_fire_at "null"
    timestamptz last_tick_at "null"
    text claimed_by "null"
    timestamptz claimed_until "null"
  }
  rule_runs {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid rule_id
    int rule_version_no
    uuid config_version_id "null"
    text trigger_type
    uuid trigger_event_id "null"
    text subject_type "null"
    uuid subject_id "null"
    uuid chain_id
    smallint chain_depth
    uuid parent_run_id "null"
    text actor_type
    uuid actor_id "null"
    text caused_by_actor_type "null"
    uuid caused_by_actor_id "null"
    text run_as_type
    text status
    text skip_reason "null"
    boolean is_dry_run
    boolean counted_toward_quota
    jsonb conditions_trace "null"
    int duration_ms "null"
    text error_code "null"
    text error_message "null"
    timestamptz finished_at "null"
  }
  rule_run_actions {
    uuid id PK
    timestamptz created_at PK,FK "-> rule_runs"
    uuid workspace_id
    uuid run_id FK "-> rule_runs"
    smallint seq
    text step_id
    text action_type
    text target_type "null"
    uuid target_id "null"
    text status
    jsonb before "null"
    jsonb after "null"
    jsonb result "null"
    text error_code "null"
    text error_message "null"
    int duration_ms "null"
  }
  rule_delays {
    uuid id PK
    uuid workspace_id
    uuid rule_id FK "-> rules"
    int rule_version_no
    uuid run_id
    timestamptz run_created_at
    text step_id
    text resume_path
    text subject_type
    uuid subject_id
    uuid trigger_event_id "null"
    jsonb context
    uuid chain_id
    smallint chain_depth
    boolean recheck
    timestamptz resume_at
    text state
    text claimed_by "null"
    timestamptz claimed_until "null"
    timestamptz fired_at "null"
    text cancel_reason "null"
    text external_schedule_id "null"
    timestamptz created_at
    timestamptz updated_at
  }
  rule_chain_visits {
    uuid chain_id PK
    uuid rule_id PK,FK "-> rules"
    uuid workspace_id
    smallint depth
    timestamptz created_at
  }
  rule_stats_daily {
    uuid workspace_id
    uuid rule_id PK
    date day PK
    int runs
    int errors
    int blocked
    int actions
    bigint total_ms
  }
  rule_templates {
    text key PK
    jsonb name_i18n
    jsonb description_i18n
    text category
    jsonb definition
    jsonb params_schema "null"
    text min_plan
    int position
  }
  gate_types {
    text key PK
    jsonb params_schema
    int schema_version
    text message_key
    text requires_entitlement "null"
    text_array applicable_on
    boolean is_builtin
  }
  webhooks {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    text url
    text_array resource_types
    boolean all_public_teams
    boolean include_internal
    uuid include_internal_enabled_by_id FK "-> users"
    timestamptz include_internal_enabled_at "null"
    boolean internal_enabler_lost_access
    boolean include_restricted
    uuid include_restricted_enabled_by_id FK "-> users"
    timestamptz include_restricted_enabled_at "null"
    bigint suppressed_restricted_count
    timestamptz last_suppressed_restricted_at "null"
    boolean is_enabled
    text status
    text disabled_reason "null"
    timestamptz disabled_at "null"
    bytea secret_enc
    bytea secret_dek_wrapped
    text secret_kek_id
    text secret_last4
    timestamptz secret_rotated_at
    bytea previous_secret_enc "null"
    bytea previous_secret_dek_wrapped "null"
    timestamptz previous_secret_expires_at "null"
    bytea custom_headers_enc "null"
    int timeout_ms
    int consecutive_failures
    int auto_disable_after
    uuid owner_id
    uuid oauth_app_id FK "-> oauth_apps"
    timestamptz last_delivery_at "null"
    timestamptz last_success_at "null"
    text more_columns "+5 more, see tables doc"
  }
  webhook_teams {
    uuid id PK
    uuid workspace_id
    uuid webhook_id PK,FK "-> webhooks"
    uuid team_id PK,FK "-> teams"
    timestamptz created_at
    timestamptz updated_at
  }
  webhook_deliveries {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid webhook_id
    uuid event_id
    text event_type
    text resource_type
    text action
    text state
    smallint attempt
    smallint max_attempts
    timestamptz next_attempt_at "null"
    jsonb payload "null"
    uuid entity_id "null"
    uuid payload_ref
    timestamptz webhook_timestamp
    boolean includes_internal
    boolean includes_restricted
    bytea payload_sha256
    boolean is_test
    uuid redelivery_of "null"
    smallint redelivery_seq
    int response_status "null"
    int response_ms "null"
    text response_excerpt "null"
    text error "null"
    jsonb attempt_log
    timestamptz delivered_at "null"
    text claimed_by "null"
    timestamptz claimed_until "null"
  }
  webhook_event_payloads {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid event_id
    text resource_type
    text audience
    boolean includes_internal
    boolean includes_restricted
    bytea payload_enc "null"
    text payload_kek_id "null"
    text payload_s3_key "null"
    boolean payload_blanked
  }
  incoming_webhook_endpoints {
    uuid id PK
    uuid workspace_id
    uuid rule_id FK,UK "-> rules"
    text secret_prefix
    bytea secret_hash
    bytea previous_secret_hash "null"
    timestamptz previous_secret_expires_at "null"
    cidr_array ip_allowlist
    jsonb payload_mapping
    boolean is_enabled
    int rate_limit_per_min
    int max_body_bytes
    timestamptz last_received_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  incoming_webhook_receipts {
    uuid id PK
    uuid created_at PK
    uuid workspace_id
    uuid endpoint_id
    text webhook_id "null"
    text status
    smallint http_status
    inet source_ip "null"
    jsonb payload "null"
    bytea payload_sha256 "null"
    uuid run_id "null"
    text error "null"
  }
  roles {
    uuid id PK
  }
  config_versions {
    uuid id PK
  }
  users {
    uuid id PK
  }
  oauth_apps {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  roles |o--o{ rules : "run_as_role_id (tenant)"
  config_versions |o--o{ rules : "config_version_id (tenant)"
  users ||--o{ rules : "owner_id"
  rules ||--o{ rule_scope_items : "rule_id (tenant)"
  rules ||--o{ rule_references : "rule_id (tenant)"
  rules ||--o| rule_schedules : "rule_id (tenant)"
  rule_runs ||--o{ rule_run_actions : "run_id, created_at (tenant)"
  rules ||--o{ rule_delays : "rule_id (tenant)"
  rules ||--o{ rule_chain_visits : "rule_id (tenant)"
  oauth_apps |o--o{ webhooks : "oauth_app_id (tenant)"
  users |o..o{ webhooks : "include_internal_enabled_by_id"
  users |o..o{ webhooks : "include_restricted_enabled_by_id"
  teams ||--o{ webhook_teams : "team_id (tenant)"
  webhooks ||--o{ webhook_teams : "webhook_id (tenant)"
  rules ||--o| incoming_webhook_endpoints : "rule_id (tenant)"
  rules ||..o{ rule_runs : "executes (erd)"
  rules ||..o{ rule_stats_daily : "counted (erd)"
  webhooks ||..o{ webhook_deliveries : "sends (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`rules`](../tables/06-automation-integrations-platform.md#rules) | 38 | `id` | 3 | 10 | - |
| [`rule_scope_items`](../tables/06-automation-integrations-platform.md#rule_scope_items) | 4 | `rule_id`, `scope_type`, `scope_id` | 1 | 0 | - |
| [`rule_references`](../tables/06-automation-integrations-platform.md#rule_references) | 5 | `rule_id`, `ref_type`, `ref_id`, `path` | 1 | 0 | - |
| [`rule_schedules`](../tables/06-automation-integrations-platform.md#rule_schedules) | 11 | `rule_id` | 1 | 0 | - |
| [`rule_runs`](../tables/06-automation-integrations-platform.md#rule_runs) | 27 | `id`, `created_at` | 1 | 1 | partitioned |
| [`rule_run_actions`](../tables/06-automation-integrations-platform.md#rule_run_actions) | 16 | `id`, `created_at` | 1 | 0 | partitioned |
| [`rule_delays`](../tables/06-automation-integrations-platform.md#rule_delays) | 24 | `id` | 1 | 0 | - |
| [`rule_chain_visits`](../tables/06-automation-integrations-platform.md#rule_chain_visits) | 5 | `chain_id`, `rule_id` | 1 | 0 | ephemeral |
| [`rule_stats_daily`](../tables/06-automation-integrations-platform.md#rule_stats_daily) | 8 | `rule_id`, `day` | 1 | 0 | - |
| [`rule_templates`](../tables/06-automation-integrations-platform.md#rule_templates) | 8 | `key` | 0 | 0 | instance-level |
| [`gate_types`](../tables/06-automation-integrations-platform.md#gate_types) | 7 | `key` | 0 | 1 | instance-level |
| [`webhooks`](../tables/06-automation-integrations-platform.md#webhooks) | 41 | `id` | 3 | 2 | - |
| [`webhook_teams`](../tables/06-automation-integrations-platform.md#webhook_teams) | 6 | `webhook_id`, `team_id` | 2 | 0 | - |
| [`webhook_deliveries`](../tables/06-automation-integrations-platform.md#webhook_deliveries) | 30 | `id`, `created_at` | 1 | 0 | partitioned |
| [`webhook_event_payloads`](../tables/06-automation-integrations-platform.md#webhook_event_payloads) | 12 | `id`, `created_at` | 0 | 0 | partitioned |
| [`incoming_webhook_endpoints`](../tables/06-automation-integrations-platform.md#incoming_webhook_endpoints) | 15 | `id` | 1 | 0 | - |
| [`incoming_webhook_receipts`](../tables/06-automation-integrations-platform.md#incoming_webhook_receipts) | 12 | `id`, `created_at` | 0 | 0 | partitioned |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
