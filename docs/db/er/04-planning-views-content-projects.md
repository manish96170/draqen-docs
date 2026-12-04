# Planning, views, content: Projects

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 19 tables, 40 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  projects {
    uuid id PK
    uuid workspace_id
    text name
    text slug
    text summary "null"
    jsonb description_json "null"
    text description_text "null"
    uuid status_id FK "-> project_statuses"
    text status_category
    uuid converted_from_issue_id FK "-> issues"
    text health "null"
    text health_source
    smallint priority
    smallint priority_sort
    uuid lead_id FK "-> workspace_members"
    date start_date "null"
    date target_date "null"
    timestamptz started_at "null"
    timestamptz completed_at "null"
    timestamptz canceled_at "null"
    text icon "null"
    text color "null"
    text sort_key
    uuid template_id FK "-> project_templates"
    text visibility
    jsonb custom
    text progress_basis "null"
    int scope_count
    int started_count
    int completed_count
    int canceled_count
    numeric scope_estimate
    numeric completed_estimate
    numeric progress_pct
    uuid latest_update_id FK "-> project_updates"
    uuid import_job_id FK "-> import_jobs"
    text more_columns "+13 more, see tables doc"
  }
  project_teams {
    uuid workspace_id
    uuid project_id PK,FK "-> projects"
    uuid team_id PK,FK "-> teams"
    boolean is_primary
    timestamptz added_at
  }
  project_members {
    uuid workspace_id
    uuid project_id PK,FK "-> projects"
    uuid user_id PK,FK "-> workspace_members"
    uuid added_by_id FK "-> workspace_members"
    timestamptz added_at
  }
  project_labels {
    uuid id PK
    uuid workspace_id
    text name
    text color
    text_array applies_to
    text description "null"
    text sort_key
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  project_label_assignments {
    uuid workspace_id
    uuid project_id PK,FK "-> projects"
    uuid label_id PK,FK "-> project_labels"
    timestamptz added_at
  }
  project_updates {
    uuid id PK
    uuid workspace_id
    uuid project_id FK "-> projects"
    uuid author_id FK "-> workspace_members"
    text health
    jsonb body_json
    text body_text
    jsonb scope_snapshot
    boolean is_system
    timestamptz edited_at "null"
    timestamptz deleted_at "null"
    tsvector search "null"
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  project_dependencies {
    uuid id PK
    uuid workspace_id
    uuid blocker_project_id FK "-> projects"
    uuid blocked_project_id FK "-> projects"
    text anchor_blocker
    text anchor_blocked
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  project_resources {
    uuid id PK
    uuid workspace_id
    text kind
    text title
    text url "null"
    uuid file_id FK "-> files"
    text sort_key
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
    uuid project_id FK "-> projects"
  }
  project_templates {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    uuid team_id FK "-> teams"
    jsonb definition
    smallint definition_schema_version
    boolean is_default
    text sort_key
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  project_subscribers {
    uuid workspace_id
    uuid project_id PK,FK "-> projects"
    uuid user_id PK,FK "-> workspace_members"
    text source
    timestamptz created_at
  }
  project_snapshots {
    uuid workspace_id
    uuid security_level_id PK
    uuid project_id PK,FK "-> projects"
    date snapshot_date PK
    int scope_count
    int started_count
    int completed_count
    int canceled_count
    numeric scope_estimate
    numeric completed_estimate
    date target_date "null"
    timestamptz created_at
  }
  milestones {
    uuid id PK
    uuid workspace_id
    uuid project_id FK "-> projects"
    text name
    text description_text "null"
    date target_date "null"
    text sort_key
    int scope_count
    int completed_count
    numeric scope_estimate
    numeric completed_estimate
    numeric progress_pct
    int restricted_count
    timestamptz completed_at "null"
    timestamptz created_at
    timestamptz updated_at
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  project_statuses {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    text category
    text system_key "null"
    text color
    text icon "null"
    text sort_key
    boolean is_default
    text managed_by_source "null"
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
  initiatives {
    uuid id PK
    uuid workspace_id
    text name
    text slug
    text summary "null"
    jsonb description_json "null"
    text description_text "null"
    text status
    smallint priority
    smallint priority_sort
    text health "null"
    uuid owner_id FK "-> workspace_members"
    date start_date "null"
    date target_date "null"
    timestamptz started_at "null"
    timestamptz completed_at "null"
    timestamptz canceled_at "null"
    text icon "null"
    text color "null"
    text sort_key
    uuid latest_update_id FK "-> initiative_updates"
    timestamptz latest_update_at "null"
    tsvector search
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
  initiative_updates {
    uuid id PK
    uuid workspace_id
    uuid initiative_id FK "-> initiatives"
    uuid author_id FK "-> users"
    text health
    jsonb body_json
    text body_text
    jsonb scope_snapshot
    boolean is_system
    timestamptz edited_at "null"
    timestamptz deleted_at "null"
    tsvector search
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  initiative_relations {
    uuid id PK
    uuid workspace_id
    uuid parent_initiative_id FK "-> initiatives"
    uuid child_initiative_id FK "-> initiatives"
    text sort_key
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  initiative_projects {
    uuid id PK
    uuid workspace_id
    uuid initiative_id FK "-> initiatives"
    uuid project_id FK "-> projects"
    text sort_key
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  initiative_label_assignments {
    uuid id PK
    uuid workspace_id
    uuid initiative_id FK "-> initiatives"
    uuid label_id FK "-> project_labels"
    timestamptz created_at
    text created_by_type
    uuid created_by_id "null"
  }
  initiative_issue_labels {
    uuid id PK
    uuid workspace_id
    uuid initiative_id FK "-> initiatives"
    uuid label_id FK "-> labels"
    timestamptz created_at
    text created_by_type
    uuid created_by_id "null"
  }
  issues {
    uuid id PK
  }
  import_jobs {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  teams {
    uuid id PK
  }
  files {
    uuid id PK
  }
  users {
    uuid id PK
  }
  labels {
    uuid id PK
  }
  issues |o--o{ projects : "converted_from_issue_id (tenant)"
  import_jobs |o--o{ projects : "import_job_id (tenant)"
  project_updates |o--o{ projects : "latest_update_id (tenant)"
  workspace_members |o--o{ projects : "lead_id (tenant)"
  project_templates |o--o{ projects : "template_id (tenant)"
  project_statuses ||--o{ projects : "status_id (tenant)"
  projects ||--o{ project_teams : "project_id (tenant)"
  teams ||--o{ project_teams : "team_id (tenant)"
  projects ||--o{ project_members : "project_id (tenant)"
  workspace_members ||--o{ project_members : "user_id (tenant)"
  workspace_members |o--o{ project_members : "added_by_id (tenant)"
  projects ||--o{ project_label_assignments : "project_id (tenant)"
  project_labels ||--o{ project_label_assignments : "label_id (tenant)"
  workspace_members ||--o{ project_updates : "author_id (tenant)"
  projects ||--o{ project_updates : "project_id (tenant)"
  projects ||--o{ project_dependencies : "blocker_project_id (tenant)"
  projects ||--o{ project_dependencies : "blocked_project_id (tenant)"
  files |o--o{ project_resources : "file_id (tenant)"
  projects ||--o{ project_resources : "project_id (tenant)"
  teams |o--o{ project_templates : "team_id (tenant)"
  projects ||--o{ project_subscribers : "project_id (tenant)"
  workspace_members ||--o{ project_subscribers : "user_id (tenant)"
  projects ||--o{ project_snapshots : "project_id (tenant)"
  projects ||--o{ milestones : "project_id (tenant)"
  import_jobs |o..o{ project_statuses : "import_job_id"
  workspace_members |o--o{ initiatives : "owner_id (tenant)"
  initiative_updates |o--o{ initiatives : "latest_update_id (tenant)"
  import_jobs |o..o{ initiatives : "import_job_id"
  initiatives ||--o{ initiative_updates : "initiative_id (tenant)"
  workspace_members ||--o{ initiative_updates : "author_id (tenant)"
  users ||--o{ initiative_updates : "author_id"
  initiatives ||--o{ initiative_relations : "parent_initiative_id (tenant)"
  initiatives ||--o{ initiative_relations : "child_initiative_id (tenant)"
  initiatives ||--o{ initiative_projects : "initiative_id (tenant)"
  projects ||--o{ initiative_projects : "project_id (tenant)"
  initiatives ||--o{ initiative_label_assignments : "initiative_id (tenant)"
  project_labels ||--o{ initiative_label_assignments : "label_id (tenant)"
  initiatives ||--o{ initiative_issue_labels : "initiative_id (tenant)"
  labels ||--o| initiative_issue_labels : "label_id (tenant)"
  project_labels ||..o{ projects : "tagged (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`projects`](../tables/04-planning-views-content.md#projects) | 49 | `id` | 7 | 19 | - |
| [`project_teams`](../tables/04-planning-views-content.md#project_teams) | 5 | `project_id`, `team_id` | 2 | 0 | - |
| [`project_members`](../tables/04-planning-views-content.md#project_members) | 5 | `project_id`, `user_id` | 3 | 0 | - |
| [`project_labels`](../tables/04-planning-views-content.md#project_labels) | 10 | `id` | 0 | 3 | - |
| [`project_label_assignments`](../tables/04-planning-views-content.md#project_label_assignments) | 4 | `project_id`, `label_id` | 2 | 0 | - |
| [`project_updates`](../tables/04-planning-views-content.md#project_updates) | 16 | `id` | 2 | 1 | - |
| [`project_dependencies`](../tables/04-planning-views-content.md#project_dependencies) | 10 | `id` | 2 | 0 | - |
| [`project_resources`](../tables/04-planning-views-content.md#project_resources) | 12 | `id` | 2 | 0 | - |
| [`project_templates`](../tables/04-planning-views-content.md#project_templates) | 16 | `id` | 1 | 1 | - |
| [`project_subscribers`](../tables/04-planning-views-content.md#project_subscribers) | 5 | `project_id`, `user_id` | 2 | 0 | - |
| [`project_snapshots`](../tables/04-planning-views-content.md#project_snapshots) | 12 | `project_id`, `snapshot_date`, `security_level_id` | 1 | 0 | - |
| [`milestones`](../tables/04-planning-views-content.md#milestones) | 20 | `id` | 1 | 1 | - |
| [`project_statuses`](../tables/04-planning-views-content.md#project_statuses) | 21 | `id` | 1 | 1 | - |
| [`initiatives`](../tables/04-planning-views-content.md#initiatives) | 33 | `id` | 3 | 6 | - |
| [`initiative_updates`](../tables/04-planning-views-content.md#initiative_updates) | 16 | `id` | 3 | 1 | - |
| [`initiative_relations`](../tables/04-planning-views-content.md#initiative_relations) | 9 | `id` | 2 | 0 | - |
| [`initiative_projects`](../tables/04-planning-views-content.md#initiative_projects) | 9 | `id` | 2 | 0 | - |
| [`initiative_label_assignments`](../tables/04-planning-views-content.md#initiative_label_assignments) | 7 | `id` | 2 | 0 | - |
| [`initiative_issue_labels`](../tables/04-planning-views-content.md#initiative_issue_labels) | 7 | `id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
