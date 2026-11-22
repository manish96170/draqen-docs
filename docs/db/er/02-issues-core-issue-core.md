# Issues core: Issues, types, counters, assignees, labels, relations

Domain `issues-core` (data-model file `02-issues-core.md`). 15 tables, 41 relationships drawn, 12 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  team_counters {
    uuid workspace_id
    uuid team_id PK,FK "-> teams"
    bigint next_number
    timestamptz updated_at
  }
  team_issue_counts {
    uuid workspace_id
    uuid team_id PK,FK "-> teams"
    text status_category PK
    bigint n
  }
  issue_types {
    uuid id PK
    uuid workspace_id
    text key
    jsonb name
    jsonb plural_name
    text description "null"
    text icon
    text color
    smallint level
    boolean allow_top_level
    boolean default_customer_visible
    boolean is_system
    int position
    timestamptz archived_at "null"
    int version
    timestamptz updated_at
    timestamptz created_at
  }
  issue_type_rules {
    uuid workspace_id
    uuid parent_type_id PK,FK "-> issue_types"
    uuid child_type_id PK,FK "-> issue_types"
    timestamptz created_at
  }
  resolutions {
    uuid id PK
    uuid workspace_id
    text kind
    text key
    jsonb name
    text system_key "null"
    int position
    timestamptz archived_at "null"
    timestamptz created_at
  }
  issues {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    bigint number
    uuid client_id "null"
    uuid issue_type_id FK "-> issue_types"
    text title
    text title_text
    jsonb description_json "null"
    text description_text "null"
    jsonb acceptance_criteria_json "null"
    jsonb resolution_notes_json "null"
    uuid status_id FK "-> statuses"
    text status_category
    smallint priority
    smallint priority_sort
    uuid assignee_id FK "-> workspace_members"
    uuid created_by_id FK "-> workspace_members"
    text created_by_type
    uuid reporter_id FK "-> workspace_members"
    uuid customer_id FK "-> customers"
    uuid requester_contact_id FK "-> customer_contacts"
    uuid merged_into_issue_id FK "-> issues"
    uuid parent_id FK "-> issues"
    smallint depth
    uuid project_id FK "-> projects"
    uuid milestone_id FK "-> milestones"
    uuid cycle_id FK "-> cycles"
    numeric estimate_points "null"
    uuid resolution_id FK "-> resolutions"
    uuid triaged_by_id FK "-> workspace_members"
    uuid intake_source_id FK "-> intake_sources"
    uuid security_level_id FK "-> security_levels"
    uuid import_job_id FK "-> import_jobs"
    uuid archived_by_id FK "-> workspace_members"
    uuid archive_manifest_id FK "-> archive_manifests"
    text more_columns "+32 more, see tables doc"
  }
  issue_support {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    uuid team_id FK "-> teams"
    timestamptz last_customer_reply_at "null"
    timestamptz last_agent_reply_at "null"
    timestamptz sla_next_due_at "null"
    text sla_state
    boolean has_sla
    int demand_customer_count
    int demand_request_count
    bigint demand_revenue_cents
    timestamptz updated_at
  }
  issue_stats {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    int child_count
    int child_done_count
    int comment_count
    int external_comment_count
    int attachment_count
    int customer_attachment_count
    int time_spent_s
    numeric rollup_points
    int rollup_original_estimate_s
    int rollup_remaining_estimate_s
    int rollup_time_spent_s
    timestamptz updated_at
  }
  issue_assignees {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    uuid user_id PK,FK "-> workspace_members"
    boolean is_primary
    timestamptz added_at
    text added_by_type "null"
    uuid added_by_id "null"
  }
  labels {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid parent_label_id FK "-> labels"
    boolean is_group
    text name
    jsonb name_i18n "null"
    text color
    text description "null"
    boolean is_system
    text system_key "null"
    boolean is_customer_visible
    timestamptz archived_at "null"
    int version
    timestamptz updated_at
    timestamptz created_at
  }
  issue_labels {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    uuid label_id PK,FK "-> labels"
    timestamptz created_at
    text created_by_type "null"
    uuid created_by_id "null"
  }
  components {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    text name
    text description "null"
    uuid lead_id FK "-> workspace_members"
    uuid default_assignee_id "null"
    timestamptz archived_at "null"
    int version
    timestamptz updated_at
    timestamptz created_at
  }
  issue_components {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    uuid component_id PK,FK "-> components"
    timestamptz created_at
  }
  issue_relations {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid related_issue_id FK "-> issues"
    text type
    text created_by_type
    uuid created_by_id "null"
    timestamptz created_at
  }
  issue_subscribers {
    uuid workspace_id
    uuid issue_id PK,FK "-> issues"
    uuid user_id PK,FK "-> workspace_members"
    text state
    text source
    timestamptz created_at
    timestamptz updated_at
  }
  teams {
    uuid id PK
  }
  statuses {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  customers {
    uuid id PK
  }
  customer_contacts {
    uuid id PK
  }
  projects {
    uuid id PK
  }
  milestones {
    uuid id PK
  }
  cycles {
    uuid id PK
  }
  intake_sources {
    uuid id PK
  }
  security_levels {
    uuid id PK
  }
  import_jobs {
    uuid id PK
  }
  archive_manifests {
    uuid id PK
  }
  teams ||--o| team_counters : "team_id (tenant)"
  teams ||--o{ team_issue_counts : "team_id (tenant)"
  issue_types ||--o{ issue_type_rules : "parent_type_id (tenant)"
  issue_types ||--o{ issue_type_rules : "child_type_id (tenant)"
  teams ||--o{ issues : "team_id (tenant)"
  statuses ||--o{ issues : "status_id (tenant)"
  workspace_members |o--o{ issues : "assignee_id (tenant)"
  workspace_members |o--o{ issues : "created_by_id (tenant)"
  workspace_members |o--o{ issues : "reporter_id (tenant)"
  customers |o--o{ issues : "customer_id (tenant)"
  customer_contacts |o--o{ issues : "requester_contact_id (tenant)"
  projects |o--o{ issues : "project_id (tenant)"
  milestones |o--o{ issues : "milestone_id (tenant)"
  cycles |o--o{ issues : "cycle_id (tenant)"
  resolutions |o--o{ issues : "resolution_id (tenant)"
  workspace_members |o--o{ issues : "triaged_by_id (tenant)"
  intake_sources |o--o{ issues : "intake_source_id (tenant)"
  security_levels |o--o{ issues : "security_level_id (tenant)"
  import_jobs |o--o{ issues : "import_job_id (tenant)"
  issue_types ||--o{ issues : "issue_type_id (tenant)"
  issues |o--o{ issues : "parent_id (tenant)"
  issues |o--o{ issues : "merged_into_issue_id (tenant)"
  workspace_members |o--o{ issues : "archived_by_id (tenant)"
  archive_manifests |o..o{ issues : "archive_manifest_id"
  issues ||--o| issue_support : "issue_id (tenant)"
  teams ||..o{ issue_support : "team_id"
  issues ||--o| issue_stats : "issue_id (tenant)"
  issues ||--o{ issue_assignees : "issue_id (tenant)"
  workspace_members ||--o{ issue_assignees : "user_id (tenant)"
  labels |o--o{ labels : "parent_label_id (tenant)"
  teams |o--o{ labels : "team_id (tenant)"
  issues ||--o{ issue_labels : "issue_id (tenant)"
  labels ||--o{ issue_labels : "label_id (tenant)"
  teams ||--o{ components : "team_id (tenant)"
  workspace_members |o--o{ components : "lead_id (tenant)"
  issues ||--o{ issue_components : "issue_id (tenant)"
  components ||--o{ issue_components : "component_id (tenant)"
  issues ||--o{ issue_relations : "issue_id (tenant)"
  issues ||--o{ issue_relations : "related_issue_id (tenant)"
  issues ||--o{ issue_subscribers : "issue_id (tenant)"
  workspace_members ||--o{ issue_subscribers : "user_id (tenant)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`team_counters`](../tables/02-issues-core.md#team_counters) | 4 | `team_id` | 1 | 0 | - |
| [`team_issue_counts`](../tables/02-issues-core.md#team_issue_counts) | 4 | `team_id`, `status_category` | 1 | 0 | - |
| [`issue_types`](../tables/02-issues-core.md#issue_types) | 17 | `id` | 0 | 11 | - |
| [`issue_type_rules`](../tables/02-issues-core.md#issue_type_rules) | 4 | `parent_type_id`, `child_type_id` | 2 | 0 | - |
| [`resolutions`](../tables/02-issues-core.md#resolutions) | 9 | `id` | 0 | 1 | - |
| [`issues`](../tables/02-issues-core.md#issues) | 68 | `id` | 20 | 47 | - |
| [`issue_support`](../tables/02-issues-core.md#issue_support) | 12 | `issue_id` | 2 | 0 | - |
| [`issue_stats`](../tables/02-issues-core.md#issue_stats) | 14 | `issue_id` | 1 | 0 | - |
| [`issue_assignees`](../tables/02-issues-core.md#issue_assignees) | 7 | `issue_id`, `user_id` | 2 | 0 | - |
| [`labels`](../tables/02-issues-core.md#labels) | 16 | `id` | 2 | 3 | - |
| [`issue_labels`](../tables/02-issues-core.md#issue_labels) | 6 | `issue_id`, `label_id` | 2 | 0 | - |
| [`components`](../tables/02-issues-core.md#components) | 11 | `id` | 2 | 1 | - |
| [`issue_components`](../tables/02-issues-core.md#issue_components) | 4 | `issue_id`, `component_id` | 2 | 0 | - |
| [`issue_relations`](../tables/02-issues-core.md#issue_relations) | 8 | `id` | 2 | 0 | - |
| [`issue_subscribers`](../tables/02-issues-core.md#issue_subscribers) | 7 | `issue_id`, `user_id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
