# Issues core: Checklists, worklogs, drafts, events, undo, security levels

Domain `issues-core` (data-model file `02-issues-core.md`). 13 tables, 35 relationships drawn, 9 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  checklist_items {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    text text
    boolean is_done
    uuid assignee_id FK "-> workspace_members"
    timestamptz done_at "null"
    uuid done_by_id FK "-> workspace_members"
    text sort_key
    uuid converted_issue_id FK "-> issues"
    int version
    timestamptz updated_at
    timestamptz created_at
  }
  worklogs {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid user_id FK "-> workspace_members"
    timestamptz started_at
    date started_on
    boolean is_billable
    int seconds
    text description "null"
    boolean is_customer_visible
    int remaining_estimate_after_s "null"
    text origin
    text origin_source "null"
    uuid import_job_id FK "-> import_jobs"
    int version
    timestamptz updated_at
    timestamptz created_at
  }
  issue_drafts {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> workspace_members"
    uuid team_id FK "-> teams"
    uuid instance_id
    jsonb payload
    timestamptz updated_at
    timestamptz expires_at
    timestamptz created_at
  }
  issue_templates {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid issue_type_id FK "-> issue_types"
    uuid owner_id "null"
    text name
    text description "null"
    boolean is_default_for_type
    jsonb payload
    text sort_key
    timestamptz archived_at "null"
    int version
    timestamptz updated_at
    timestamptz created_at
  }
  issue_events {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid issue_id
    uuid team_id "null"
    text type
    jsonb payload
    jsonb updated_from "null"
    text actor_type
    uuid actor_id "null"
    uuid on_behalf_of_user_id "null"
    jsonb origin "null"
    text origin_tag "null"
    uuid chain_id "null"
    smallint chain_depth
    text source
    uuid change_group_id
    text request_id "null"
    uuid rule_run_id "null"
    smallint seq
    bigint sync_id
    text subject_type "null"
    uuid subject_id "null"
    text visibility
  }
  issue_text_versions {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    text field
    int seq
    jsonb body_json "null"
    text editor_type
    uuid editor_id
    text reason
    timestamptz created_at
  }
  issue_undo_entries {
    uuid id PK
    uuid workspace_id
    uuid change_group_id
    uuid issue_id
    uuid actor_id
    text op
    jsonb before
    timestamptz expires_at
    timestamptz consumed_at "null"
  }
  issue_merges {
    uuid id PK
    uuid workspace_id
    uuid source_issue_id FK "-> issues"
    uuid target_issue_id FK "-> issues"
    uuid change_group_id
    jsonb moved
    jsonb cross_domain
    uuid merged_by_id FK "-> workspace_members"
    timestamptz undo_until
    timestamptz undone_at "null"
    timestamptz created_at
  }
  external_refs {
    uuid id PK
    uuid workspace_id
    text entity_type
    uuid entity_id
    text kind
    text source
    text external_id
    text external_key "null"
    text external_url "null"
    uuid connector_id FK "-> sync_connectors"
    uuid import_job_id FK "-> import_jobs"
    timestamptz external_updated_at "null"
    timestamptz last_synced_at "null"
    bytea last_synced_hash "null"
    text sync_origin_tag "null"
    jsonb field_hashes "null"
    timestamptz redirect_until "null"
    timestamptz created_at
    timestamptz updated_at
  }
  security_levels {
    uuid id PK
    uuid workspace_id
    text key
    jsonb name
    text description "null"
    text color
    text icon
    int position
    boolean is_active
    timestamptz archived_at "null"
    uuid created_by_id FK "-> workspace_members"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  security_level_owners {
    uuid id PK
    uuid workspace_id
    uuid level_id FK "-> security_levels"
    text subject_type
    uuid user_id FK "-> workspace_members"
    uuid group_id FK "-> groups"
    text subject_member_type FK "-> groups"
    uuid created_by_id FK "-> workspace_members"
    timestamptz created_at
  }
  security_level_members {
    uuid id PK
    uuid workspace_id
    uuid level_id FK "-> security_levels"
    text subject_type
    uuid user_id FK "-> workspace_members"
    uuid group_id FK "-> groups"
    uuid role_id FK "-> roles"
    text dynamic_kind "null"
    text subject_member_type FK "-> roles"
    uuid added_by_id FK "-> workspace_members"
    timestamptz created_at
  }
  security_default_rules {
    uuid id PK
    uuid workspace_id
    text scope_type
    uuid team_id FK "-> teams"
    uuid project_id FK "-> projects"
    uuid issue_type_id FK "-> issue_types"
    uuid level_id FK "-> security_levels"
    uuid created_by_id FK "-> workspace_members"
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_members {
    uuid id PK
  }
  issues {
    uuid id PK
  }
  import_jobs {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  issue_types {
    uuid id PK
  }
  sync_connectors {
    uuid id PK
  }
  groups {
    uuid id PK
  }
  roles {
    uuid id PK
  }
  projects {
    uuid id PK
  }
  workspace_members |o--o{ checklist_items : "done_by_id (tenant)"
  issues ||--o{ checklist_items : "issue_id (tenant)"
  workspace_members |o--o{ checklist_items : "assignee_id (tenant)"
  issues |o--o{ checklist_items : "converted_issue_id (tenant)"
  import_jobs |o--o{ worklogs : "import_job_id (tenant)"
  issues ||--o{ worklogs : "issue_id (tenant)"
  workspace_members ||--o{ worklogs : "user_id (tenant)"
  teams |o--o{ issue_drafts : "team_id (tenant)"
  workspace_members ||--o{ issue_drafts : "user_id (tenant)"
  issue_types |o--o{ issue_templates : "issue_type_id (tenant)"
  teams |o--o{ issue_templates : "team_id (tenant)"
  issues ||--o{ issue_text_versions : "issue_id (tenant)"
  issues ||--o{ issue_merges : "source_issue_id (tenant)"
  issues ||--o{ issue_merges : "target_issue_id (tenant)"
  workspace_members ||--o{ issue_merges : "merged_by_id (tenant)"
  sync_connectors |o--o{ external_refs : "connector_id (tenant)"
  import_jobs |o--o{ external_refs : "import_job_id (tenant)"
  workspace_members ||--o{ security_levels : "created_by_id (tenant)"
  workspace_members ||--o{ security_level_owners : "user_id, subject_member_type (tenant)"
  groups ||--o{ security_level_owners : "group_id, subject_member_type (tenant)"
  security_levels ||--o{ security_level_owners : "level_id (tenant)"
  workspace_members ||--o{ security_level_owners : "created_by_id (tenant)"
  groups |o--o{ security_level_members : "group_id (tenant)"
  workspace_members |o--o{ security_level_members : "user_id (tenant)"
  security_levels ||--o{ security_level_members : "level_id (tenant)"
  roles ||--o{ security_level_members : "role_id, subject_member_type (tenant)"
  workspace_members ||--o{ security_level_members : "added_by_id (tenant)"
  teams |o--o{ security_default_rules : "team_id (tenant)"
  projects |o--o{ security_default_rules : "project_id (tenant)"
  issue_types |o--o{ security_default_rules : "issue_type_id (tenant)"
  security_levels ||--o{ security_default_rules : "level_id (tenant)"
  workspace_members ||--o{ security_default_rules : "created_by_id (tenant)"
  issues ||..o{ issue_events : "logs (erd)"
  issues ||..o{ issue_undo_entries : "undo (erd)"
  issues ||..o{ external_refs : "ids elsewhere (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`checklist_items`](../tables/02-issues-core.md#checklist_items) | 13 | `id` | 4 | 0 | - |
| [`worklogs`](../tables/02-issues-core.md#worklogs) | 17 | `id` | 3 | 0 | - |
| [`issue_drafts`](../tables/02-issues-core.md#issue_drafts) | 9 | `id` | 2 | 0 | - |
| [`issue_templates`](../tables/02-issues-core.md#issue_templates) | 14 | `id` | 2 | 2 | - |
| [`issue_events`](../tables/02-issues-core.md#issue_events) | 24 | `id`, `created_at` | 1 | 0 | append-only, audit |
| [`issue_text_versions`](../tables/02-issues-core.md#issue_text_versions) | 10 | `id` | 1 | 0 | - |
| [`issue_undo_entries`](../tables/02-issues-core.md#issue_undo_entries) | 9 | `id` | 1 | 0 | - |
| [`issue_merges`](../tables/02-issues-core.md#issue_merges) | 11 | `id` | 3 | 0 | - |
| [`external_refs`](../tables/02-issues-core.md#external_refs) | 19 | `id` | 3 | 1 | - |
| [`security_levels`](../tables/02-issues-core.md#security_levels) | 14 | `id` | 1 | 4 | - |
| [`security_level_owners`](../tables/02-issues-core.md#security_level_owners) | 9 | `id` | 4 | 0 | - |
| [`security_level_members`](../tables/02-issues-core.md#security_level_members) | 11 | `id` | 5 | 0 | - |
| [`security_default_rules`](../tables/02-issues-core.md#security_default_rules) | 10 | `id` | 5 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
