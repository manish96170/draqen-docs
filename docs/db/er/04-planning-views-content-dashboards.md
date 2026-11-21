# Planning, views, content: Dashboards

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 7 tables, 13 relationships drawn, 5 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  dashboards {
    uuid id PK
    uuid workspace_id
    text kind
    text system_key "null"
    text name
    text description "null"
    uuid owner_id FK "-> users"
    text scope
    uuid team_id FK "-> teams"
    uuid cloned_from_id FK "-> dashboards"
    jsonb layout
    jsonb global_filters
    int refresh_s
    int widget_count
    bool is_tv_ready
    text sort_key
    tsvector search
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  dashboard_widgets {
    uuid id PK
    uuid workspace_id
    uuid dashboard_id FK "-> dashboards"
    text type
    text title "null"
    smallint x
    int y
    smallint w
    smallint h
    jsonb config
    smallint config_schema_version
    int cache_ttl_s
    int timeout_ms
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  dashboard_shares {
    uuid id PK
    uuid workspace_id
    uuid dashboard_id FK "-> dashboards"
    text target_type
    uuid target_id "null"
    text permission
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  dashboard_schedules {
    uuid id PK
    uuid workspace_id
    uuid dashboard_id FK "-> dashboards"
    text name "null"
    text cron
    text timezone
    text format
    jsonb recipients
    uuid_array widget_ids "null"
    jsonb global_filters
    uuid run_as_user_id FK "-> workspace_members"
    boolean is_enabled
    timestamptz next_run_at
    timestamptz last_run_at "null"
    text lang "null"
    int consecutive_failures
    text last_status "null"
    timestamptz created_at
    timestamptz updated_at
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  dashboard_schedule_runs {
    uuid id PK
    uuid workspace_id
    uuid schedule_id FK "-> dashboard_schedules"
    text status
    uuid file_id FK "-> files"
    text error "null"
    int duration_ms "null"
    timestamptz scheduled_for
    int bytes "null"
    int widgets_total
    text hidden_state "null"
    timestamptz created_at PK
  }
  dashboard_role_templates {
    uuid id PK
    uuid workspace_id
    uuid role_id FK "-> roles"
    uuid dashboard_id FK "-> dashboards"
    boolean auto_provision
    boolean set_as_home
    timestamptz created_at
    timestamptz updated_at
    text sort_key
  }
  bi_credentials {
    uuid id PK
    uuid workspace_id
    text label
    text role_name UK
    uuid created_by_id FK "-> workspace_members"
    timestamptz expires_at
    cidr_array allowed_cidrs
    boolean include_restricted
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> workspace_members"
    timestamptz last_used_at "null"
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
  }
  teams {
    uuid id PK
  }
  users {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  files {
    uuid id PK
  }
  roles {
    uuid id PK
  }
  dashboards |o--o{ dashboards : "cloned_from_id (tenant)"
  teams |o--o{ dashboards : "team_id (tenant)"
  users |o--o{ dashboards : "owner_id"
  dashboards ||--o{ dashboard_widgets : "dashboard_id (tenant)"
  dashboards ||--o{ dashboard_shares : "dashboard_id (tenant)"
  workspace_members ||--o{ dashboard_schedules : "run_as_user_id (tenant)"
  dashboards ||--o{ dashboard_schedules : "dashboard_id (tenant)"
  files |o--o{ dashboard_schedule_runs : "file_id (tenant)"
  dashboard_schedules ||--o{ dashboard_schedule_runs : "schedule_id (tenant)"
  roles ||--o{ dashboard_role_templates : "role_id (tenant)"
  dashboards ||--o{ dashboard_role_templates : "dashboard_id (tenant)"
  workspace_members ||--o{ bi_credentials : "created_by_id (tenant)"
  workspace_members |o--o{ bi_credentials : "revoked_by_id (tenant)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`dashboards`](../tables/04-planning-views-content.md#dashboards) | 24 | `id` | 3 | 6 | - |
| [`dashboard_widgets`](../tables/04-planning-views-content.md#dashboard_widgets) | 16 | `id` | 1 | 0 | - |
| [`dashboard_shares`](../tables/04-planning-views-content.md#dashboard_shares) | 10 | `id` | 1 | 0 | - |
| [`dashboard_schedules`](../tables/04-planning-views-content.md#dashboard_schedules) | 23 | `id` | 2 | 1 | - |
| [`dashboard_schedule_runs`](../tables/04-planning-views-content.md#dashboard_schedule_runs) | 12 | `created_at`, `id` | 2 | 0 | - |
| [`dashboard_role_templates`](../tables/04-planning-views-content.md#dashboard_role_templates) | 9 | `id` | 2 | 0 | - |
| [`bi_credentials`](../tables/04-planning-views-content.md#bi_credentials) | 14 | `id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
