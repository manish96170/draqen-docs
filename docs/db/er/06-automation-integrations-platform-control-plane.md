# Automation, integrations, platform: Multi-company control plane

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 20 tables, 29 relationships drawn, 6 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  control__tenant_databases {
    text database_ref PK
    text kind
    text engine
    text access_mode
    text region
    text cloud_account_ref "null"
    text dsn_secret_ref
    text system_dsn_secret_ref "null"
    text migrate_dsn_secret_ref
    text auth_method
    text kms_key_ref "null"
    int pg_version "null"
    int max_client_connections
    int max_schemas "null"
    boolean accepting_new
    text status
    jsonb schema_head
    timestamptz schema_checked_at "null"
    text iac_stack_ref "null"
    jsonb probe_state
    jsonb tags
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  control__tenant_placements {
    uuid workspace_id PK
    citext slug
    text database_ref FK "-> control.tenant_databases"
    text tier
    text schema_name "null"
    text db_role_name "null"
    text region
    bigint epoch
    text status
    text status_reason "null"
    text failed_step "null"
    text ring
    text lane
    text kms_mode
    text kms_key_ref "null"
    int data_key_version
    text s3_bucket "null"
    text s3_prefix
    text s3_scope
    text support_access_policy
    timestamptz support_access_until "null"
    bigint schema_epoch
    text migration_state
    uuid move_id "null"
    text contract_ref "null"
    timestamptz created_at
    timestamptz updated_at
    timestamptz deleted_at "null"
    int version
  }
  control__tenant_limits {
    uuid workspace_id PK,FK "-> control.tenant_placements"
    int rate_rps
    int rate_burst
    int max_concurrency
    boolean strict_concurrency
    int jobs_max_running
    int jobs_per_minute
    int queue_weight
    bigint max_upload_bytes "null"
    bigint max_db_bytes_soft "null"
    bigint max_db_bytes_hard "null"
    bigint max_storage_bytes "null"
    jsonb kill_switches
    text note "null"
    uuid updated_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  control__tenant_moves {
    uuid id PK
    uuid workspace_id FK "-> control.tenant_placements"
    text from_database_ref
    text from_tier
    text from_schema_name "null"
    bigint from_epoch
    text to_database_ref FK "-> control.tenant_databases"
    text to_tier
    text to_schema_name "null"
    text method
    text state
    text publication_name "null"
    text subscription_name "null"
    timestamptz started_at "null"
    timestamptz cutover_at "null"
    timestamptz done_at "null"
    timestamptz write_pause_started_at "null"
    int write_pause_ms "null"
    timestamptz rollback_until "null"
    jsonb verify_report
    text error "null"
    text failed_step "null"
    uuid requested_by_id FK "-> users"
    uuid approved_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  control__fleet_migration_runs {
    uuid id PK
    text code_version
    jsonb min_schema
    jsonb target_head
    text mode
    int parallelism
    boolean fail_fast
    text state
    text current_ring "null"
    timestamptz started_at "null"
    timestamptz finished_at "null"
    text started_by_type
    uuid started_by_id "null"
    timestamptz created_at
  }
  control__fleet_migration_items {
    uuid id PK
    uuid run_id FK "-> control.fleet_migration_runs"
    text database_ref FK "-> control.tenant_databases"
    text schema_name "null"
    text ring
    int ord
    text module
    text migration
    text state
    int attempts
    timestamptz started_at "null"
    timestamptz finished_at "null"
    int duration_ms "null"
    text error "null"
    text sqlstate "null"
  }
  tenant_data_keys {
    uuid id PK
    uuid workspace_id
    int generation
    bytea wrapped_key
    text kek_ref
    jsonb encryption_context
    text status
    timestamptz created_at
    timestamptz retired_at "null"
  }
  app__tenant_fence {
    uuid workspace_id PK
    bigint epoch
    text state
    timestamptz updated_at
  }
  control__tenant_realm_index {
    uuid realm_id PK
    uuid workspace_id FK "-> control.tenant_placements"
    text provider
    text issuer
    text audience
    text member_type "null"
    boolean is_enabled
    timestamptz updated_at
  }
  control__tenant_member_index {
    uuid user_id PK
    uuid workspace_id PK,FK "-> control.tenant_placements"
    text member_type
    text status
    timestamptz updated_at
  }
  control__tenant_summary {
    uuid workspace_id PK,FK "-> control.tenant_placements"
    citext slug
    text name
    text status
    text plan_key "null"
    numeric billable_seats
    bigint storage_bytes
    bigint db_bytes
    int member_count
    citext owner_email "null"
    text tier
    text region
    text ring
    timestamptz created_at
    timestamptz last_active_at "null"
    timestamptz synced_at
  }
  control__tenant_usage_rollup {
    uuid workspace_id PK,FK "-> control.tenant_placements"
    date day PK
    jsonb metrics
  }
  support_access_grants {
    uuid id PK
    uuid workspace_id
    uuid requested_by_id FK "-> users"
    text requested_by_kind
    uuid grantee_user_id FK "-> users"
    text access_level
    text scope_type
    uuid_array scope_ids
    text reason
    text ticket_ref "null"
    text consent_state
    boolean customer_consent
    uuid consent_by_id FK "-> users"
    timestamptz consent_at "null"
    uuid cosigned_by_id FK "-> users"
    timestamptz starts_at "null"
    timestamptz expires_at
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    text revoke_reason "null"
    timestamptz last_used_at "null"
    int use_count
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  instance_operator_scopes {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> instance_admins"
    text_array atoms
    text scope_kind
    text_array rings "null"
    uuid_array workspace_ids "null"
    text_array database_refs "null"
    timestamptz expires_at "null"
    uuid granted_by_id FK "-> users"
    timestamptz revoked_at "null"
    text note "null"
    timestamptz created_at
    timestamptz updated_at
  }
  archive_manifests {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    date period
    smallint seq
    text store_ref
    text object_key
    text index_key
    text format
    smallint schema_version
    int issue_count
    bigint byte_size
    text sha256
    bytea data_key_enc
    int key_epoch
    text state
    timestamptz verified_at "null"
    timestamptz deleted_at "null"
  }
  archive_runs {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    date day
    timestamptz cutoff
    text state
    text skip_reason "null"
    int candidates
    int archived
    int failed
    bigint bytes_written
    bigint hot_bytes_freed_estimate "null"
    jsonb cursor "null"
    text error_code "null"
    timestamptz finished_at "null"
  }
  archive_tombstones {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid issue_id FK "-> issues"
    uuid manifest_id
    text reason
    uuid requested_by_id FK "-> users"
    timestamptz requested_at
    text state
    timestamptz applied_at "null"
  }
  issue_external_ids {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid issue_id FK "-> issues"
    text source
    text id_kind
    text external_id
    text external_url "null"
    uuid external_ref_id FK "-> external_refs"
    uuid import_job_id FK "-> import_jobs"
  }
  issue_archive_search {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid issue_id FK "-> issues"
    int fields_version
    text excerpt "null"
    smallint excerpt_chars "null"
    tsvector search "null"
  }
  browser_store_keys {
    uuid id PK
    uuid workspace_id
    timestamptz created_at
    timestamptz updated_at
    uuid user_id FK "-> users"
    uuid device_id
    uuid session_id FK "-> user_sessions"
    text label "null"
    inet last_ip "null"
    text status
    int key_epoch
    bytea key_salt "null"
    int root_generation FK "-> tenant_data_keys"
    int prev_key_epoch "null"
    bytea prev_key_salt "null"
    int prev_root_generation "null"
    timestamptz prev_valid_until "null"
    timestamptz rotated_at
    int policy_version
    timestamptz last_issued_at
    int issue_count
    timestamptz revoked_at "null"
    text revoke_reason "null"
    text revoked_by_type "null"
    uuid revoked_by_id "null"
  }
  users {
    uuid id PK
  }
  instance_admins {
    uuid user_id PK,FK "-> users"
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  import_jobs {
    uuid id PK
  }
  external_refs {
    uuid id PK
  }
  user_sessions {
    uuid id PK
  }
  control__tenant_databases ||--o{ control__tenant_placements : "database_ref"
  control__tenant_placements ||--o{ control__tenant_limits : "fk"
  users |o..o{ control__tenant_limits : "updated_by_id"
  control__tenant_placements ||--o{ control__tenant_moves : "fk"
  control__tenant_databases ||--o{ control__tenant_moves : "to_database_ref"
  users ||..o{ control__tenant_moves : "requested_by_id"
  users |o..o{ control__tenant_moves : "approved_by_id"
  control__fleet_migration_runs ||--o{ control__fleet_migration_items : "run_id"
  control__tenant_databases ||--o{ control__fleet_migration_items : "database_ref"
  control__tenant_placements ||--o{ control__tenant_realm_index : "fk"
  control__tenant_placements ||--o{ control__tenant_member_index : "fk"
  control__tenant_placements ||--o{ control__tenant_summary : "fk"
  control__tenant_placements ||--o{ control__tenant_usage_rollup : "fk"
  users |o--o{ support_access_grants : "consent_by_id"
  users |o--o{ support_access_grants : "cosigned_by_id"
  users ||--o{ support_access_grants : "grantee_user_id"
  users ||--o{ support_access_grants : "requested_by_id"
  users |o--o{ support_access_grants : "revoked_by_id"
  users ||--o{ instance_operator_scopes : "granted_by_id"
  instance_admins ||--o{ instance_operator_scopes : "user_id"
  issues ||..o{ archive_tombstones : "issue_id"
  users |o..o{ archive_tombstones : "requested_by_id"
  import_jobs |o--o{ issue_external_ids : "import_job_id (tenant)"
  issues ||--o{ issue_external_ids : "issue_id (tenant)"
  external_refs |o..o{ issue_external_ids : "external_ref_id"
  issues ||--o| issue_archive_search : "issue_id (tenant)"
  tenant_data_keys ||--o{ browser_store_keys : "root_generation (tenant)"
  user_sessions |o--o{ browser_store_keys : "session_id (tenant)"
  users ||--o{ browser_store_keys : "user_id"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`control.tenant_databases`](../tables/06-automation-integrations-platform.md#controltenant_databases) | 24 | `database_ref` | 0 | 3 | - |
| [`control.tenant_placements`](../tables/06-automation-integrations-platform.md#controltenant_placements) | 29 | `workspace_id` | 1 | 6 | - |
| [`control.tenant_limits`](../tables/06-automation-integrations-platform.md#controltenant_limits) | 18 | `workspace_id` | 2 | 0 | - |
| [`control.tenant_moves`](../tables/06-automation-integrations-platform.md#controltenant_moves) | 26 | `id` | 4 | 0 | - |
| [`control.fleet_migration_runs`](../tables/06-automation-integrations-platform.md#controlfleet_migration_runs) | 14 | `id` | 0 | 1 | - |
| [`control.fleet_migration_items`](../tables/06-automation-integrations-platform.md#controlfleet_migration_items) | 15 | `id` | 2 | 0 | - |
| [`tenant_data_keys`](../tables/06-automation-integrations-platform.md#tenant_data_keys) | 9 | `id` | 0 | 1 | - |
| [`app.tenant_fence`](../tables/06-automation-integrations-platform.md#apptenant_fence) | 4 | `workspace_id` | 0 | 0 | - |
| [`control.tenant_realm_index`](../tables/06-automation-integrations-platform.md#controltenant_realm_index) | 8 | `realm_id` | 1 | 0 | - |
| [`control.tenant_member_index`](../tables/06-automation-integrations-platform.md#controltenant_member_index) | 5 | `user_id`, `workspace_id` | 1 | 0 | - |
| [`control.tenant_summary`](../tables/06-automation-integrations-platform.md#controltenant_summary) | 16 | `workspace_id` | 1 | 0 | - |
| [`control.tenant_usage_rollup`](../tables/06-automation-integrations-platform.md#controltenant_usage_rollup) | 3 | `workspace_id`, `day` | 1 | 0 | - |
| [`support_access_grants`](../tables/06-automation-integrations-platform.md#support_access_grants) | 25 | `id` | 5 | 0 | - |
| [`instance_operator_scopes`](../tables/06-automation-integrations-platform.md#instance_operator_scopes) | 14 | `id` | 2 | 0 | - |
| [`archive_manifests`](../tables/06-automation-integrations-platform.md#archive_manifests) | 19 | `id` | 0 | 1 | - |
| [`archive_runs`](../tables/06-automation-integrations-platform.md#archive_runs) | 16 | `id` | 0 | 0 | - |
| [`archive_tombstones`](../tables/06-automation-integrations-platform.md#archive_tombstones) | 11 | `id` | 2 | 0 | - |
| [`issue_external_ids`](../tables/06-automation-integrations-platform.md#issue_external_ids) | 11 | `id` | 3 | 0 | - |
| [`issue_archive_search`](../tables/06-automation-integrations-platform.md#issue_archive_search) | 9 | `id` | 1 | 0 | - |
| [`browser_store_keys`](../tables/06-automation-integrations-platform.md#browser_store_keys) | 25 | `id` | 3 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
