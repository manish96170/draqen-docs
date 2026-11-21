# Automation, integrations, platform: Import, sync connectors, export

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 15 tables, 31 relationships drawn, 6 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  import_jobs {
    uuid id PK
    uuid workspace_id
    text name
    text source
    text status
    boolean is_dry_run
    uuid dry_run_of_id "null"
    boolean is_incremental
    uuid previous_job_id FK "-> import_jobs"
    text path
    boolean bypass_gates
    boolean include_attachments
    boolean apply_migrated_label
    uuid integration_id FK "-> integrations"
    uuid source_file_id FK "-> files"
    uuid preset_id FK "-> import_mapping_presets"
    jsonb scope
    jsonb mapping
    jsonb options
    jsonb progress
    jsonb stats
    jsonb checkpoint "null"
    uuid report_file_id "null"
    uuid job_id FK "-> jobs"
    uuid started_by_id FK "-> users"
    timestamptz started_at "null"
    timestamptz finished_at "null"
    timestamptz paused_at "null"
    uuid rollback_requested_by_id FK "-> users"
    timestamptz rolled_back_at "null"
    jsonb source_info
    timestamptz high_watermark "null"
    boolean cli_origin
    text submitted_via
    text error "null"
    int version
    text more_columns "+2 more, see tables doc"
  }
  import_errors {
    uuid id PK
    uuid workspace_id
    uuid import_job_id FK "-> import_jobs"
    text phase
    text severity
    text entity_type
    text source_ref "null"
    text code
    text message
    jsonb details "null"
    text status
    smallint retry_count
    timestamptz created_at
    timestamptz updated_at
  }
  import_mapping_presets {
    uuid id PK
    uuid workspace_id
    text name
    text source
    jsonb mapping
    uuid created_by_id FK "-> users"
    timestamptz last_used_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  import_created_entities {
    uuid workspace_id
    uuid import_job_id PK,FK "-> import_jobs"
    text entity_type PK
    uuid entity_id PK
    text op
    text source_ref
    int version_at_import "null"
    jsonb before "null"
    timestamptz created_at
  }
  import_placeholder_users {
    uuid id PK
    uuid workspace_id
    uuid import_job_id FK "-> import_jobs"
    text source
    text source_user_id
    citext email "null"
    text display_name
    uuid user_id FK "-> users"
    uuid claimed_by_id FK "-> users"
    timestamptz claimed_at "null"
    uuid merge_job_id "null"
    timestamptz created_at
    timestamptz updated_at
  }
  import_bypass_grants {
    uuid id PK
    uuid workspace_id
    uuid granted_to FK "-> users"
    uuid granted_by_id "null"
    text granted_by_type
    text scope_kind
    uuid import_job_id FK "-> import_jobs"
    text source "null"
    int max_issues "null"
    text reason
    timestamptz expires_at
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    timestamptz first_used_at "null"
    timestamptz last_used_at "null"
    bigint gates_bypassed_count
    bigint issues_bypassed_count
    timestamptz expired_notified_at "null"
    timestamptz expiry_warned_at "null"
    ACTOR created_by_type
    ACTOR created_by_id "null"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  import_bypass_grant_teams {
    uuid workspace_id
    uuid grant_id PK,FK "-> import_bypass_grants"
    uuid team_id PK,FK "-> teams"
    timestamptz created_at
  }
  sync_connectors {
    uuid id PK
    uuid workspace_id
    text name
    text system
    text entity_scope
    uuid integration_id FK "-> integrations"
    text direction
    text status
    text conflict_policy
    text origin_tag
    jsonb config
    jsonb cursor
    int poll_interval_s
    timestamptz next_poll_at "null"
    timestamptz last_event_at "null"
    timestamptz last_success_at "null"
    timestamptz last_error_at "null"
    int lag_s "null"
    int error_count_24h
    jsonb mapping_drift
    uuid initial_import_job_id "null"
    timestamptz paused_at "null"
    uuid paused_by_id FK "-> users"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  sync_field_sets {
    uuid id PK
    uuid workspace_id
    uuid connector_id
    text key
    text_array fields
    text direction
    text owner_side
    text conflict_policy "null"
    jsonb value_map "null"
    boolean is_enabled
    timestamptz created_at
    timestamptz updated_at
  }
  sync_errors {
    uuid id PK
    uuid workspace_id
    uuid connector_id
    text direction
    text entity_type
    uuid entity_id "null"
    text external_id "null"
    text event_ref "null"
    text code
    text message
    jsonb payload "null"
    smallint attempts
    timestamptz next_retry_at "null"
    text status
    timestamptz created_at
    timestamptz updated_at
  }
  sync_conflicts {
    uuid id PK
    uuid workspace_id
    uuid connector_id
    text entity_type
    uuid entity_id
    text external_id
    text field_key
    jsonb draqen_value "null"
    jsonb external_value "null"
    timestamptz draqen_updated_at
    timestamptz external_updated_at
    text policy_applied
    text status
    uuid resolved_by_id FK "-> users"
    timestamptz resolved_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  sync_log {
    uuid id PK
    uuid created_at PK
    uuid workspace_id
    uuid connector_id
    text kind
    text direction "null"
    text entity_type "null"
    uuid entity_id "null"
    text external_id "null"
    text result "null"
    text_array fields "null"
    text delivery_id "null"
    jsonb details "null"
  }
  export_jobs {
    uuid id PK
    uuid workspace_id
    text kind
    text format
    uuid requested_by_id FK "-> users"
    uuid team_id FK "-> teams"
    uuid source_view_id FK "-> saved_views"
    jsonb filter "null"
    jsonb options
    uuid schedule_id "null"
    text status
    text s3_bucket "null"
    text s3_key "null"
    bigint size_bytes "null"
    bytea sha256 "null"
    bigint row_count "null"
    bytea columns_hash "null"
    int restricted_rows_excluded "null"
    text compat "null"
    jsonb progress
    uuid job_id FK "-> jobs"
    timestamptz expires_at "null"
    int download_count
    text error "null"
    timestamptz started_at "null"
    timestamptz finished_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  export_schedules {
    uuid id PK
    uuid workspace_id
    text name
    uuid owner_id
    text kind
    uuid source_view_id FK "-> saved_views"
    jsonb filter "null"
    text format
    jsonb options
    text frequency
    text cron "null"
    text timezone
    text delivery
    jsonb destination
    boolean is_enabled
    timestamptz next_run_at "null"
    timestamptz last_run_at "null"
    text last_status "null"
    int consecutive_failures
    timestamptz created_at
    timestamptz updated_at
  }
  export_allowed_recipients {
    uuid id PK
    uuid workspace_id
    text kind
    text value
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  integrations {
    uuid id PK
  }
  jobs {
    uuid id PK
  }
  files {
    uuid id PK
  }
  users {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  saved_views {
    uuid id PK
  }
  integrations |o--o{ import_jobs : "integration_id (tenant)"
  jobs |o--o{ import_jobs : "job_id (tenant)"
  import_mapping_presets |o--o{ import_jobs : "preset_id (tenant)"
  import_jobs |o--o{ import_jobs : "previous_job_id (tenant)"
  files |o--o{ import_jobs : "source_file_id (tenant)"
  users ||..o{ import_jobs : "started_by_id"
  users |o..o{ import_jobs : "rollback_requested_by_id"
  import_jobs ||--o{ import_errors : "import_job_id (tenant)"
  users ||..o{ import_mapping_presets : "created_by_id"
  import_jobs ||--o{ import_created_entities : "import_job_id (tenant)"
  users |o--o{ import_placeholder_users : "claimed_by_id"
  import_jobs ||--o{ import_placeholder_users : "import_job_id (tenant)"
  users ||--o{ import_placeholder_users : "user_id"
  import_jobs |o--o{ import_bypass_grants : "import_job_id (tenant)"
  users ||--o{ import_bypass_grants : "granted_to"
  users |o..o{ import_bypass_grants : "revoked_by_id"
  import_bypass_grants ||--o{ import_bypass_grant_teams : "grant_id (tenant)"
  teams ||--o{ import_bypass_grant_teams : "team_id (tenant)"
  integrations ||--o{ sync_connectors : "integration_id (tenant)"
  users |o..o{ sync_connectors : "paused_by_id"
  users |o..o{ sync_conflicts : "resolved_by_id"
  jobs |o--o{ export_jobs : "job_id (tenant)"
  saved_views |o--o{ export_jobs : "source_view_id (tenant)"
  teams |o--o{ export_jobs : "team_id (tenant)"
  users ||..o{ export_jobs : "requested_by_id"
  saved_views |o--o{ export_schedules : "source_view_id (tenant)"
  users ||..o{ export_allowed_recipients : "created_by_id"
  sync_connectors ||..o{ sync_field_sets : "fields (erd)"
  sync_connectors ||..o{ sync_errors : "queue (erd)"
  sync_connectors ||..o{ sync_conflicts : "review (erd)"
  export_schedules ||..o{ export_jobs : "runs (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`import_jobs`](../tables/06-automation-integrations-platform.md#import_jobs) | 38 | `id` | 7 | 16 | - |
| [`import_errors`](../tables/06-automation-integrations-platform.md#import_errors) | 14 | `id` | 1 | 0 | - |
| [`import_mapping_presets`](../tables/06-automation-integrations-platform.md#import_mapping_presets) | 9 | `id` | 1 | 1 | - |
| [`import_created_entities`](../tables/06-automation-integrations-platform.md#import_created_entities) | 9 | `import_job_id`, `entity_type`, `entity_id` | 1 | 0 | - |
| [`import_placeholder_users`](../tables/06-automation-integrations-platform.md#import_placeholder_users) | 13 | `id` | 3 | 0 | - |
| [`import_bypass_grants`](../tables/06-automation-integrations-platform.md#import_bypass_grants) | 24 | `id` | 3 | 1 | - |
| [`import_bypass_grant_teams`](../tables/06-automation-integrations-platform.md#import_bypass_grant_teams) | 4 | `grant_id`, `team_id` | 2 | 0 | - |
| [`sync_connectors`](../tables/06-automation-integrations-platform.md#sync_connectors) | 26 | `id` | 2 | 4 | - |
| [`sync_field_sets`](../tables/06-automation-integrations-platform.md#sync_field_sets) | 12 | `id` | 1 | 0 | - |
| [`sync_errors`](../tables/06-automation-integrations-platform.md#sync_errors) | 16 | `id` | 1 | 0 | - |
| [`sync_conflicts`](../tables/06-automation-integrations-platform.md#sync_conflicts) | 17 | `id` | 2 | 0 | - |
| [`sync_log`](../tables/06-automation-integrations-platform.md#sync_log) | 13 | `id`, `created_at` | 0 | 0 | partitioned |
| [`export_jobs`](../tables/06-automation-integrations-platform.md#export_jobs) | 28 | `id` | 5 | 0 | - |
| [`export_schedules`](../tables/06-automation-integrations-platform.md#export_schedules) | 21 | `id` | 1 | 1 | - |
| [`export_allowed_recipients`](../tables/06-automation-integrations-platform.md#export_allowed_recipients) | 7 | `id` | 1 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
