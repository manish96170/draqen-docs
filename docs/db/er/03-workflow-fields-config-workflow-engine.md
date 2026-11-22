# Workflow, fields, config: Workflow engine

Domain `workflow-fields-config` (data-model file `03-workflow-fields-config.md`). 8 tables, 24 relationships drawn, 10 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  team_issue_types {
    uuid workspace_id
    uuid team_id PK,FK "-> teams"
    uuid issue_type_id PK,FK "-> issue_types"
    uuid workflow_id FK "-> workflows"
    boolean enabled
    int position
    uuid default_template_id FK "-> issue_templates"
    uuid sla_policy_id FK "-> sla_policies"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  workflows {
    uuid id PK
    uuid workspace_id
    jsonb name_i18n
    text name_default
    jsonb description_i18n "null"
    text seed_key "null"
    uuid cloned_from_workflow_id "null"
    int published_version
    int version
    timestamptz archived_at "null"
    text created_by_type
    uuid created_by_id "null"
    timestamptz created_at
    timestamptz updated_at
  }
  statuses {
    uuid id PK
    uuid workspace_id
    uuid workflow_id FK "-> workflows"
    jsonb name_i18n
    text name_default
    jsonb description_i18n "null"
    text category
    text color
    jsonb customer_label "null"
    text system_key "null"
    boolean is_default
    boolean is_duplicate_target
    text sort_key
    text seed_key "null"
    int version
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  workflow_transitions {
    uuid id PK
    uuid workspace_id
    uuid workflow_id FK "-> workflows"
    uuid from_status_id FK "-> statuses"
    uuid to_status_id FK "-> statuses"
    jsonb name_i18n "null"
    boolean is_enabled
    text access_mode
    text sort_key
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  workflow_transition_acl {
    uuid id PK
    uuid workspace_id
    uuid transition_id FK "-> workflow_transitions"
    text subject_type
    uuid role_id FK "-> roles"
    uuid group_id FK "-> groups"
    text member_type "null"
    text effect
    timestamptz created_at
  }
  workflow_gates {
    uuid id PK
    uuid workspace_id
    uuid workflow_id FK "-> workflows"
    uuid transition_id FK "-> workflow_transitions"
    text gate_type FK "-> gate_types"
    jsonb config
    int config_schema_version
    jsonb when_filter "null"
    jsonb message_i18n "null"
    int position
    boolean is_enabled
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  status_visibility {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid status_id FK "-> statuses"
    text subject_type
    uuid role_id FK "-> roles"
    uuid group_id FK "-> groups"
    text member_type "null"
    timestamptz created_at
  }
  status_deletion_plans {
    uuid id PK
    uuid workspace_id
    uuid workflow_id FK "-> workflows"
    uuid status_id FK "-> statuses"
    jsonb replacements
    int issue_count
    jsonb impact
    text status
    uuid job_id FK "-> jobs"
    int moved_count
    int failed_count
    text error "null"
    uuid requested_by_id FK "-> users"
    timestamptz started_at "null"
    timestamptz finished_at "null"
    timestamptz created_at
  }
  teams {
    uuid id PK
  }
  issue_types {
    uuid id PK
  }
  issue_templates {
    uuid id PK
  }
  sla_policies {
    uuid id PK
  }
  groups {
    uuid id PK
  }
  roles {
    uuid id PK
  }
  gate_types {
    text key PK
  }
  jobs {
    uuid id PK
  }
  users {
    uuid id PK
  }
  workspaces {
    uuid id PK
  }
  teams ||--o{ team_issue_types : "team_id (tenant)"
  issue_types ||--o{ team_issue_types : "issue_type_id (tenant)"
  workflows ||--o{ team_issue_types : "workflow_id (tenant)"
  issue_templates |o--o{ team_issue_types : "default_template_id (tenant)"
  sla_policies |o--o{ team_issue_types : "sla_policy_id (tenant)"
  workflows ||--o{ statuses : "workflow_id (tenant)"
  statuses |o--o{ workflow_transitions : "from_status_id (tenant)"
  statuses ||--o{ workflow_transitions : "to_status_id (tenant)"
  workflows ||--o{ workflow_transitions : "workflow_id (tenant)"
  groups |o--o{ workflow_transition_acl : "group_id (tenant)"
  roles |o--o{ workflow_transition_acl : "role_id (tenant)"
  workflow_transitions ||--o{ workflow_transition_acl : "transition_id (tenant)"
  gate_types ||--o{ workflow_gates : "gate_type"
  workflow_transitions ||--o{ workflow_gates : "transition_id (tenant)"
  workflows ||--o{ workflow_gates : "workflow_id (tenant)"
  groups |o--o{ status_visibility : "group_id (tenant)"
  roles |o--o{ status_visibility : "role_id (tenant)"
  statuses ||--o{ status_visibility : "status_id (tenant)"
  teams ||--o{ status_visibility : "team_id (tenant)"
  jobs |o--o{ status_deletion_plans : "job_id (tenant)"
  statuses ||--o{ status_deletion_plans : "status_id (tenant)"
  workflows ||--o{ status_deletion_plans : "workflow_id (tenant)"
  users ||..o{ status_deletion_plans : "requested_by_id"
  workspaces ||..o{ workflows : "owns (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`team_issue_types`](../tables/03-workflow-fields-config.md#team_issue_types) | 11 | `team_id`, `issue_type_id` | 5 | 0 | - |
| [`workflows`](../tables/03-workflow-fields-config.md#workflows) | 14 | `id` | 1 | 6 | - |
| [`statuses`](../tables/03-workflow-fields-config.md#statuses) | 18 | `id` | 1 | 9 | - |
| [`workflow_transitions`](../tables/03-workflow-fields-config.md#workflow_transitions) | 12 | `id` | 3 | 2 | - |
| [`workflow_transition_acl`](../tables/03-workflow-fields-config.md#workflow_transition_acl) | 9 | `id` | 3 | 0 | - |
| [`workflow_gates`](../tables/03-workflow-fields-config.md#workflow_gates) | 14 | `id` | 3 | 0 | instance-level |
| [`status_visibility`](../tables/03-workflow-fields-config.md#status_visibility) | 9 | `id` | 4 | 0 | - |
| [`status_deletion_plans`](../tables/03-workflow-fields-config.md#status_deletion_plans) | 16 | `id` | 4 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
