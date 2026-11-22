# Automation, integrations, platform: Audit, retention, translation, AI, flags

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 22 tables, 19 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  audit_chain_heads {
    uuid workspace_id PK
    bigint last_seq
    bytea last_hash
    timestamptz updated_at
  }
  audit_log {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    bigint workspace_seq "null"
    bytea prev_hash "null"
    bytea row_hash "null"
    bytea payload_hash
    timestamptz sealed_at "null"
    text actor_type
    uuid actor_id "null"
    uuid on_behalf_of_user_id "null"
    uuid session_id "null"
    uuid elevation_id "null"
    text action
    text level
    text category
    text target_type "null"
    uuid target_id "null"
    text outcome
    text request_id "null"
    jsonb metadata
  }
  audit_payloads {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    text actor_label "null"
    text target_label "null"
    inet ip "null"
    text user_agent "null"
    jsonb before "null"
    jsonb after "null"
    timestamptz erased_at "null"
  }
  audit_anchors {
    uuid id PK
    uuid workspace_id
    timestamptz anchored_at
    bigint seq_from
    bigint seq_to
    bytea root_hash
    bigint row_count
    text s3_bucket
    text s3_key
    text s3_version_id "null"
    timestamptz object_lock_until "null"
    text status
  }
  audit_verifications {
    uuid id PK
    uuid workspace_id
    uuid requested_by_id FK "-> users"
    bigint seq_from "null"
    bigint seq_to "null"
    text status
    bigint rows_checked
    bigint first_bad_seq "null"
    boolean anchor_mismatch
    timestamptz finished_at "null"
    jsonb report
    timestamptz created_at
    timestamptz updated_at
  }
  audit_sinks {
    uuid id PK
    uuid workspace_id
    text kind
    text name
    jsonb config
    bytea config_enc "null"
    bytea config_dek_wrapped "null"
    text config_kek_id "null"
    text min_level
    text_array categories "null"
    boolean is_enabled
    bigint cursor_seq
    timestamptz last_delivery_at "null"
    timestamptz last_error_at "null"
    int consecutive_failures
    text filter_restricted
    timestamptz created_at
    timestamptz updated_at
  }
  retention_targets {
    text key PK
    text owner_domain
    int default_days "null"
    int min_days
    int max_days
    boolean is_workspace_configurable
    text mechanism
    text class "null"
    text plan_limit_key FK "-> feature_registry"
    boolean supports_importance
    text purge_fn "null"
    text description "null"
  }
  retention_policies {
    uuid id PK
    uuid workspace_id
    text target FK "-> retention_targets"
    uuid team_id FK "-> teams"
    int retention_days "null"
    text action
    boolean is_enabled
    jsonb last_estimate "null"
    int version
    uuid updated_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  purge_runs {
    uuid id PK
    uuid workspace_id "null"
    uuid policy_id "null"
    text target
    text mode
    text kind
    text status
    timestamptz cutoff_at
    bigint estimated_rows "null"
    bigint rows_purged "null"
    bigint estimated_bytes "null"
    bigint bytes_freed "null"
    jsonb cursor "null"
    uuid job_id FK "-> jobs"
    uuid requested_by_id FK "-> users"
    timestamptz estimate_ack_at "null"
    jsonb filter "null"
    uuid estimate_of "null"
    text error "null"
    timestamptz created_at
    timestamptz started_at
    timestamptz finished_at
  }
  partition_registry {
    text partition_name PK
    text parent_table
    text class
    timestamptz range_from
    timestamptz range_to
    text state
    bigint row_estimate "null"
    bigint size_bytes "null"
    bigint held_rows "null"
    text archive_s3_key "null"
    timestamptz created_at
    timestamptz detached_at
    timestamptz dropped_at
  }
  erasure_targets {
    text key PK
    text table_name
    text column_name
    text subject_column
    text mode
    boolean partitioned
    boolean enabled
  }
  notification_keeps {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> workspace_members"
    uuid notification_id FK "-> notifications"
    text type
    jsonb payload
    uuid marked_by_id FK "-> users"
    timestamptz marked_at "null"
    timestamptz original_created_at
    timestamptz created_at
    timestamptz updated_at
  }
  glossaries {
    uuid id PK
    uuid workspace_id
    text name
    text scope
    uuid team_id FK "-> teams"
    uuid customer_id FK "-> customers"
    int version
    boolean is_enabled
    timestamptz created_at
    timestamptz updated_at
  }
  glossary_entries {
    uuid id PK
    uuid workspace_id
    uuid glossary_id FK "-> glossaries"
    text source_lang
    text term
    text term_normalized
    text match_mode
    text action
    jsonb replacements
    text notes "null"
    boolean is_phrase
    smallint priority
    timestamptz created_at
    timestamptz updated_at
  }
  translation_providers {
    uuid id PK
    uuid workspace_id
    text provider
    text name
    smallint priority
    jsonb config
    bytea config_enc "null"
    bytea config_dek_wrapped "null"
    text config_kek_id "null"
    jsonb native_glossaries
    bigint monthly_char_cap "null"
    boolean hard_cap
    boolean is_enabled
    text status
    timestamptz last_tested_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  translation_settings {
    uuid workspace_id PK
    boolean external_providers_allowed
    boolean auto_mode_allowed
    int max_auto_requests_per_hour
    int cache_idle_days
    boolean detect_language
    timestamptz created_at
    timestamptz updated_at
  }
  translation_cache {
    uuid workspace_id PK
    bytea key PK
    text source_lang
    text target_lang
    text provider
    text translated_text
    jsonb applied_terms
    jsonb glossary_versions
    boolean glossary_applied
    text segment_kind
    int chars
    int hits
    timestamptz last_hit_at
    timestamptz created_at
  }
  translation_usage {
    uuid workspace_id PK
    date month PK
    text provider PK
    bigint chars_translated
    int requests
    int cache_hits
    bigint cache_hit_chars
    int failures
    bigint cost_micros "null"
  }
  ai_providers {
    uuid id PK
    uuid workspace_id
    text kind
    text vendor "null"
    text name
    text region "null"
    text role_arn "null"
    text external_id "null"
    text endpoint_url "null"
    jsonb model_map
    bytea config_enc "null"
    bytea config_dek_wrapped "null"
    text config_kek_id "null"
    bigint monthly_token_budget "null"
    boolean hard_cap
    smallint budget_alert_pct
    boolean is_default
    boolean is_enabled
    text status
    timestamptz last_tested_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  embeddings {
    uuid id PK
    uuid workspace_id
    text entity_type
    uuid entity_id
    smallint chunk_no
    text model
    smallint dims
    halfvec embedding
    bytea text_hash
    uuid team_id "null"
    text audience
    uuid security_level_id "null"
    timestamptz created_at
    timestamptz updated_at
  }
  feature_flags {
    uuid id PK
    text key
    uuid workspace_id "null"
    boolean is_enabled
    smallint rollout_percent
    jsonb payload
    text description "null"
    timestamptz expires_at "null"
    uuid updated_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
    text rings "null"
  }
  instance_config {
    text key PK
    jsonb value "null"
    bytea value_enc "null"
    bytea value_dek_wrapped "null"
    text value_kek_id "null"
    boolean is_secret
    boolean is_public
    jsonb value_schema
    text source
    text description
    int version
    uuid updated_by_id FK "-> users"
    timestamptz updated_at
  }
  users {
    uuid id PK
  }
  feature_registry {
    text key PK
  }
  teams {
    uuid id PK
  }
  jobs {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  notifications {
    uuid id PK
    timestamptz created_at PK
  }
  customers {
    uuid id PK
  }
  users ||..o{ audit_verifications : "requested_by_id"
  feature_registry |o--o{ retention_targets : "plan_limit_key"
  teams |o--o{ retention_policies : "team_id (tenant)"
  retention_targets ||--o{ retention_policies : "target"
  users |o..o{ retention_policies : "updated_by_id"
  jobs |o--o{ purge_runs : "job_id (tenant)"
  users |o..o{ purge_runs : "requested_by_id"
  workspace_members ||--o{ notification_keeps : "user_id (tenant)"
  notifications ||..o| notification_keeps : "notification_id"
  users |o..o{ notification_keeps : "marked_by_id"
  customers |o--o{ glossaries : "customer_id (tenant)"
  teams |o--o{ glossaries : "team_id (tenant)"
  glossaries ||--o{ glossary_entries : "glossary_id (tenant)"
  users |o..o{ feature_flags : "updated_by_id"
  users |o..o{ instance_config : "updated_by_id"
  audit_chain_heads ||..o{ audit_log : "chains (erd)"
  audit_anchors ||..o{ audit_log : "anchored (erd)"
  retention_policies ||..o{ purge_runs : "runs (erd)"
  translation_providers ||..o{ translation_usage : "metered (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`audit_chain_heads`](../tables/06-automation-integrations-platform.md#audit_chain_heads) | 4 | `workspace_id` | 0 | 1 | audit |
| [`audit_log`](../tables/06-automation-integrations-platform.md#audit_log) | 21 | `id`, `created_at` | 2 | 0 | audit, partitioned |
| [`audit_payloads`](../tables/06-automation-integrations-platform.md#audit_payloads) | 10 | `id`, `created_at` | 0 | 0 | audit, partitioned |
| [`audit_anchors`](../tables/06-automation-integrations-platform.md#audit_anchors) | 12 | `id` | 0 | 1 | audit |
| [`audit_verifications`](../tables/06-automation-integrations-platform.md#audit_verifications) | 13 | `id` | 1 | 0 | audit |
| [`audit_sinks`](../tables/06-automation-integrations-platform.md#audit_sinks) | 18 | `id` | 0 | 0 | audit |
| [`retention_targets`](../tables/06-automation-integrations-platform.md#retention_targets) | 12 | `key` | 1 | 1 | instance-level |
| [`retention_policies`](../tables/06-automation-integrations-platform.md#retention_policies) | 12 | `id` | 3 | 1 | - |
| [`purge_runs`](../tables/06-automation-integrations-platform.md#purge_runs) | 22 | `id` | 3 | 0 | - |
| [`partition_registry`](../tables/06-automation-integrations-platform.md#partition_registry) | 13 | `partition_name` | 0 | 0 | partitioned, system |
| [`erasure_targets`](../tables/06-automation-integrations-platform.md#erasure_targets) | 7 | `key` | 0 | 0 | - |
| [`notification_keeps`](../tables/06-automation-integrations-platform.md#notification_keeps) | 11 | `id` | 3 | 0 | - |
| [`glossaries`](../tables/06-automation-integrations-platform.md#glossaries) | 10 | `id` | 2 | 1 | - |
| [`glossary_entries`](../tables/06-automation-integrations-platform.md#glossary_entries) | 14 | `id` | 1 | 0 | - |
| [`translation_providers`](../tables/06-automation-integrations-platform.md#translation_providers) | 17 | `id` | 0 | 1 | - |
| [`translation_settings`](../tables/06-automation-integrations-platform.md#translation_settings) | 8 | `workspace_id` | 0 | 0 | - |
| [`translation_cache`](../tables/06-automation-integrations-platform.md#translation_cache) | 14 | `workspace_id`, `key` | 0 | 0 | - |
| [`translation_usage`](../tables/06-automation-integrations-platform.md#translation_usage) | 9 | `workspace_id`, `month`, `provider` | 1 | 0 | - |
| [`ai_providers`](../tables/06-automation-integrations-platform.md#ai_providers) | 22 | `id` | 0 | 0 | - |
| [`embeddings`](../tables/06-automation-integrations-platform.md#embeddings) | 14 | `id` | 0 | 0 | - |
| [`feature_flags`](../tables/06-automation-integrations-platform.md#feature_flags) | 12 | `id` | 1 | 0 | - |
| [`instance_config`](../tables/06-automation-integrations-platform.md#instance_config) | 13 | `key` | 1 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
