# Planning, views, content: Cycles, releases, share links

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 10 tables, 33 relationships drawn, 12 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  cycles {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    int number
    text name "null"
    text description_text "null"
    timestamptz starts_at
    timestamptz ends_at
    timestamptz cooldown_ends_at
    timestamptz completed_at "null"
    bool auto_created
    uuid review_document_id FK "-> documents"
    text capacity_unit
    int scope_count
    int started_count
    int completed_count
    int canceled_count
    numeric scope_estimate
    numeric completed_estimate
    int scope_added_count
    int scope_removed_count
    numeric capacity_total
    timestamptz completion_undone_at "null"
    int restricted_count
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
    text origin
    text origin_source "null"
    uuid import_job_id FK "-> import_jobs"
  }
  cycle_snapshots {
    uuid workspace_id
    uuid security_level_id PK
    uuid cycle_id PK,FK "-> cycles"
    date snapshot_date PK
    int scope_count
    int unstarted_count
    int started_count
    int completed_count
    int canceled_count
    numeric scope_estimate
    numeric started_estimate
    numeric completed_estimate
    int scope_added_count
    int scope_removed_count
    numeric capacity_total "null"
    jsonb by_status
    boolean is_final
    timestamptz computed_at
    timestamptz created_at
  }
  member_capacity {
    uuid id PK
    uuid workspace_id
    uuid cycle_id FK "-> cycles"
    numeric capacity
    text unit
    smallint availability_pct
    numeric time_off_days
    text note "null"
    uuid set_by_id FK "-> workspace_members"
    boolean auto_copied
    timestamptz created_at
    timestamptz updated_at
    uuid user_id FK "-> users"
  }
  cycle_completions {
    uuid id PK
    uuid workspace_id
    uuid cycle_id FK "-> cycles"
    text mode
    uuid completed_by_id FK "-> workspace_members"
    jsonb summary
    uuid target_cycle_id FK "-> cycles"
    timestamptz undo_until
    timestamptz undone_at "null"
    uuid undone_by_id FK "-> workspace_members"
    timestamptz created_at
    timestamptz updated_at
  }
  cycle_completion_items {
    uuid workspace_id
    text action
    uuid from_cycle_id FK "-> cycles"
    uuid to_cycle_id FK "-> cycles"
    uuid prev_status_id FK "-> statuses"
    uuid completion_id PK,FK "-> cycle_completions"
    uuid issue_id PK,FK "-> issues"
    timestamptz created_at
  }
  versions {
    uuid id PK
    uuid workspace_id
    text scope_type
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    text name
    text description_text "null"
    text state
    date start_date "null"
    date release_date "null"
    timestamptz released_at "null"
    text sort_key
    int issue_count
    int fixed_count
    int done_count
    int unresolved_count
    int restricted_count
    uuid pipeline_id FK "-> release_pipelines"
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
    text origin
    text origin_source "null"
    uuid import_job_id FK "-> import_jobs"
  }
  issue_versions {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    text kind PK
    timestamptz added_at
    uuid added_by_id FK "-> workspace_members"
    uuid version_id PK,FK "-> versions"
  }
  releases {
    uuid id PK
    uuid workspace_id
    uuid version_id FK,UK "-> versions"
    text status
    text title
    jsonb notes_json "null"
    text notes_text "null"
    jsonb generator_config
    text audience
    text slug
    timestamptz published_at "null"
    uuid published_by_id FK "-> workspace_members"
    int publish_seq
    jsonb announce
    timestamptz announced_at "null"
    tsvector search "null"
    timestamptz created_at
    timestamptz updated_at
    int version
    text created_by_type
    uuid created_by_id "null"
  }
  release_pipelines {
    uuid id PK
    uuid workspace_id
    text name
    text kind
    text scope_type
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    jsonb stages
    boolean is_active
    text sort_key
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  share_links {
    uuid id PK
    uuid workspace_id
    text target_type
    uuid target_id "null"
    text purpose
    bytea token_hash UK
    text token_prefix
    text mode
    text permission_ceiling
    uuid restrict_customer_id FK "-> customers"
    text restrict_mode
    jsonb config
    timestamptz expires_at
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    uuid snapshot_file_id FK "-> files"
    timestamptz snapshot_refreshed_at "null"
    int snapshot_refresh_interval_s "null"
    bigint access_count
    timestamptz last_accessed_at "null"
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  import_jobs {
    uuid id PK
  }
  documents {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  users {
    uuid id PK
  }
  issues {
    uuid id PK
  }
  statuses {
    uuid id PK
  }
  projects {
    uuid id PK
  }
  customers {
    uuid id PK
  }
  files {
    uuid id PK
  }
  saved_views {
    uuid id PK
  }
  dashboards {
    uuid id PK
  }
  import_jobs |o--o{ cycles : "import_job_id (tenant)"
  documents |o--o{ cycles : "review_document_id (tenant)"
  teams ||--o{ cycles : "team_id (tenant)"
  cycles ||--o{ cycle_snapshots : "cycle_id (tenant)"
  cycles ||--o{ member_capacity : "cycle_id (tenant)"
  workspace_members ||--o{ member_capacity : "user_id (tenant)"
  workspace_members |o--o{ member_capacity : "set_by_id (tenant)"
  users ||--o{ member_capacity : "user_id"
  cycles |o--o{ cycle_completions : "target_cycle_id (tenant)"
  cycles ||--o{ cycle_completions : "cycle_id (tenant)"
  workspace_members |o--o{ cycle_completions : "completed_by_id (tenant)"
  workspace_members |o--o{ cycle_completions : "undone_by_id (tenant)"
  cycle_completions ||--o{ cycle_completion_items : "completion_id (tenant)"
  issues ||--o{ cycle_completion_items : "issue_id (tenant)"
  cycles ||--o{ cycle_completion_items : "from_cycle_id (tenant)"
  cycles |o--o{ cycle_completion_items : "to_cycle_id (tenant)"
  statuses |o--o{ cycle_completion_items : "prev_status_id (tenant)"
  teams |o--o{ versions : "team_id (tenant)"
  projects |o--o{ versions : "project_id (tenant)"
  import_jobs |o--o{ versions : "import_job_id (tenant)"
  release_pipelines |o--o{ versions : "pipeline_id (tenant)"
  issues ||--o{ issue_versions : "issue_id (tenant)"
  versions ||--o{ issue_versions : "version_id (tenant)"
  workspace_members |o--o{ issue_versions : "added_by_id (tenant)"
  versions ||--o| releases : "version_id (tenant)"
  workspace_members |o--o{ releases : "published_by_id (tenant)"
  teams |o--o{ release_pipelines : "team_id (tenant)"
  projects |o--o{ release_pipelines : "project_id (tenant)"
  customers |o--o{ share_links : "restrict_customer_id (tenant)"
  files |o--o{ share_links : "snapshot_file_id (tenant)"
  users |o--o{ share_links : "revoked_by_id"
  saved_views ||..o{ share_links : "link (erd)"
  dashboards ||..o{ share_links : "link_tv (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`cycles`](../tables/04-planning-views-content.md#cycles) | 34 | `id` | 3 | 8 | - |
| [`cycle_snapshots`](../tables/04-planning-views-content.md#cycle_snapshots) | 19 | `cycle_id`, `snapshot_date`, `security_level_id` | 1 | 0 | - |
| [`member_capacity`](../tables/04-planning-views-content.md#member_capacity) | 13 | `id` | 4 | 0 | - |
| [`cycle_completions`](../tables/04-planning-views-content.md#cycle_completions) | 12 | `id` | 4 | 1 | - |
| [`cycle_completion_items`](../tables/04-planning-views-content.md#cycle_completion_items) | 8 | `completion_id`, `issue_id` | 5 | 0 | - |
| [`versions`](../tables/04-planning-views-content.md#versions) | 28 | `id` | 4 | 4 | - |
| [`issue_versions`](../tables/04-planning-views-content.md#issue_versions) | 6 | `issue_id`, `version_id`, `kind` | 3 | 0 | - |
| [`releases`](../tables/04-planning-views-content.md#releases) | 21 | `id` | 2 | 0 | - |
| [`release_pipelines`](../tables/04-planning-views-content.md#release_pipelines) | 17 | `id` | 2 | 1 | - |
| [`share_links`](../tables/04-planning-views-content.md#share_links) | 24 | `id` | 5 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
