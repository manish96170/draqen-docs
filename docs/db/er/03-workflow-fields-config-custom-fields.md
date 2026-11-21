# Workflow, fields, config: Custom fields and field configuration

Domain `workflow-fields-config` (data-model file `03-workflow-fields-config.md`). 10 tables, 22 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  custom_field_defs {
    uuid id PK
    uuid workspace_id
    text key
    text type
    jsonb name_i18n
    jsonb description_i18n "null"
    boolean is_role_field
    text entity_type
    jsonb type_config
    boolean is_filterable
    text filter_group "null"
    boolean is_indexed
    int schema_version
    timestamptz index_suggested_at "null"
    text seed_key "null"
    text sort_key
    int version
    timestamptz archived_at "null"
    text created_by_type
    text created_by_id
    timestamptz created_at
    timestamptz updated_at
  }
  custom_field_options {
    uuid id PK
    uuid workspace_id
    uuid field_id FK "-> custom_field_defs"
    text key
    jsonb label_i18n
    text color "null"
    text sort_key
    text seed_key "null"
    timestamptz archived_at "null"
    timestamptz created_at
  }
  field_configs {
    uuid id PK
    uuid workspace_id
    text builtin_key "null"
    uuid custom_field_id FK "-> custom_field_defs"
    uuid team_id FK "-> teams"
    uuid issue_type_id FK "-> issue_types"
    smallint level
    boolean is_visible "null"
    text required_mode "null"
    uuid_array required_status_ids "null"
    text_array required_status_categories "null"
    boolean customer_visible "null"
    text customer_editable "null"
    text edit_mode "null"
    jsonb editable_by "null"
    jsonb label_i18n "null"
    jsonb help_i18n "null"
    text default_kind "null"
    jsonb default_value "null"
    text group_key "null"
    text sort_key "null"
    jsonb placement "null"
    int version
    text seed_key "null"
    timestamptz created_at
    timestamptz updated_at
  }
  effective_field_configs {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid issue_type_id FK "-> issue_types"
    jsonb fields
    jsonb source_map
    bigint fields_epoch
    text etag
    timestamptz computed_at
  }
  field_change_jobs {
    uuid id PK
    uuid workspace_id
    uuid field_id FK "-> custom_field_defs"
    text kind
    text status
    jsonb params
    jsonb preview "null"
    int processed
    int failed
    uuid job_id FK "-> jobs"
    timestamptz rollback_until "null"
    uuid requested_by_id FK "-> users"
    timestamptz started_at "null"
    timestamptz finished_at "null"
    text error "null"
    timestamptz created_at
  }
  field_change_backups {
    uuid job_id PK,FK "-> field_change_jobs"
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    jsonb old_value "null"
    timestamptz created_at
  }
  field_requirement_exemptions {
    uuid workspace_id PK
    uuid field_id PK,FK "-> custom_field_defs"
    text builtin_key PK
    uuid issue_id PK,FK "-> issues"
    uuid job_id FK "-> field_change_jobs"
    timestamptz created_at
  }
  config_references {
    uuid id PK
    uuid workspace_id
    text referrer_type
    uuid referrer_id
    text target_type
    uuid target_id
    text ref_path
  }
  team_role_defaults {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid field_id FK "-> custom_field_defs"
    uuid issue_type_id FK "-> issue_types"
    uuid user_id FK "-> workspace_members"
    text sort_key
    timestamptz created_at
  }
  project_role_defaults {
    uuid id PK
    uuid workspace_id
    uuid project_id FK "-> projects"
    uuid field_id FK "-> custom_field_defs"
    uuid user_id FK "-> users"
    text sort_key
    timestamptz created_at
  }
  issue_types {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  jobs {
    uuid id PK
  }
  users {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  workspace_members {
    uuid id PK
  }
  projects {
    uuid id PK
  }
  custom_field_defs ||--o{ custom_field_options : "field_id (tenant)"
  custom_field_defs |o--o{ field_configs : "custom_field_id (tenant)"
  issue_types |o--o{ field_configs : "issue_type_id (tenant)"
  teams |o--o{ field_configs : "team_id (tenant)"
  issue_types |o--o{ effective_field_configs : "issue_type_id (tenant)"
  teams ||--o{ effective_field_configs : "team_id (tenant)"
  custom_field_defs ||--o{ field_change_jobs : "field_id (tenant)"
  jobs |o--o{ field_change_jobs : "job_id (tenant)"
  users ||..o{ field_change_jobs : "requested_by_id"
  issues ||--o{ field_change_backups : "issue_id (tenant)"
  field_change_jobs ||--o{ field_change_backups : "job_id (tenant)"
  custom_field_defs ||--o{ field_requirement_exemptions : "field_id (tenant)"
  issues ||--o{ field_requirement_exemptions : "issue_id (tenant)"
  field_change_jobs ||--o{ field_requirement_exemptions : "job_id (tenant)"
  custom_field_defs ||--o{ team_role_defaults : "field_id (tenant)"
  issue_types |o--o{ team_role_defaults : "issue_type_id (tenant)"
  teams ||--o{ team_role_defaults : "team_id (tenant)"
  workspace_members |o--o{ team_role_defaults : "user_id (tenant)"
  projects ||--o{ project_role_defaults : "project_id (tenant)"
  custom_field_defs ||--o{ project_role_defaults : "field_id (tenant)"
  users |o--o{ project_role_defaults : "user_id"
  effective_field_configs ||..o{ field_configs : "folded into (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`custom_field_defs`](../tables/03-workflow-fields-config.md#custom_field_defs) | 22 | `id` | 0 | 6 | - |
| [`custom_field_options`](../tables/03-workflow-fields-config.md#custom_field_options) | 10 | `id` | 1 | 0 | - |
| [`field_configs`](../tables/03-workflow-fields-config.md#field_configs) | 26 | `id` | 4 | 0 | - |
| [`effective_field_configs`](../tables/03-workflow-fields-config.md#effective_field_configs) | 9 | `id` | 2 | 1 | - |
| [`field_change_jobs`](../tables/03-workflow-fields-config.md#field_change_jobs) | 16 | `id` | 3 | 2 | - |
| [`field_change_backups`](../tables/03-workflow-fields-config.md#field_change_backups) | 5 | `job_id`, `issue_id` | 2 | 0 | - |
| [`field_requirement_exemptions`](../tables/03-workflow-fields-config.md#field_requirement_exemptions) | 6 | `workspace_id`, `issue_id`, `field_id`, `builtin_key` | 3 | 0 | - |
| [`config_references`](../tables/03-workflow-fields-config.md#config_references) | 7 | `id` | 0 | 0 | - |
| [`team_role_defaults`](../tables/03-workflow-fields-config.md#team_role_defaults) | 8 | `id` | 4 | 0 | - |
| [`project_role_defaults`](../tables/03-workflow-fields-config.md#project_role_defaults) | 7 | `id` | 3 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
