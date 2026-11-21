# Service desk: SLA policies, calendars, timers

Domain `service-desk` (data-model file `05-service-desk.md`). 13 tables, 24 relationships drawn, 5 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  calendars {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    text time_zone
    boolean is_24x7
    boolean is_default
    int version
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  calendar_hours {
    uuid id PK
    uuid workspace_id
    uuid calendar_id FK "-> calendars"
    smallint weekday
    smallint start_minute
    smallint end_minute
    timestamptz created_at
    timestamptz updated_at
  }
  holidays {
    uuid id PK
    uuid workspace_id
    uuid calendar_id FK "-> calendars"
    date holiday_date
    text name
    text kind
    jsonb hours "null"
    text source
    timestamptz created_at
    timestamptz updated_at
  }
  sla_calendar_assignments {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid calendar_id FK "-> calendars"
    timestamptz created_at
    timestamptz updated_at
  }
  sla_policies {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    text name
    text description "null"
    boolean is_enabled
    boolean is_default
    uuid current_version_id FK "-> sla_policy_versions"
    int version
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  sla_policy_versions {
    uuid id PK
    uuid workspace_id
    uuid policy_id FK "-> sla_policies"
    int version
    text reopen_behavior
    boolean skip_first_response_if_staff_created
    boolean count_automated_replies
    boolean escalate_when_paused
    text change_note "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  sla_targets {
    uuid id PK
    uuid workspace_id
    uuid policy_version_id FK "-> sla_policy_versions"
    smallint priority
    uuid issue_type_id FK "-> issue_types"
    int triage_s "null"
    text triage_mode
    int first_response_s "null"
    text first_response_mode
    int resolution_s "null"
    text resolution_mode
    timestamptz created_at
    timestamptz updated_at
  }
  sla_applicability_rules {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    text sort_key
    text name
    jsonb filter
    uuid policy_id FK "-> sla_policies"
    boolean is_enabled
    timestamptz created_at
    timestamptz updated_at
  }
  sla_pause_rules {
    uuid id PK
    uuid workspace_id
    text scope
    uuid policy_version_id FK "-> sla_policy_versions"
    text kind
    uuid status_id FK "-> statuses"
    jsonb filter "null"
    text applies_to
    text reason_key
    text reason_label "null"
    smallint position
    boolean is_enabled
    text source
    timestamptz created_at
    timestamptz updated_at
  }
  sla_escalation_steps {
    uuid id PK
    uuid workspace_id
    uuid policy_version_id
    text metric
    text trigger_kind
    smallint percent "null"
    int offset_s "null"
    text webhook_event "null"
    jsonb actions
    smallint position
    timestamptz created_at
    timestamptz updated_at
  }
  issue_sla {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    text metric
    uuid policy_id FK "-> sla_policies"
    uuid policy_version_id FK "-> sla_policy_versions"
    uuid calendar_id FK "-> calendars"
    int calendar_version
    text time_mode
    int target_s
    int extension_s
    timestamptz started_at
    timestamptz paused_since "null"
    int paused_total_s
    timestamptz due_at "null"
    text state
    timestamptz breached_at "null"
    timestamptz stopped_at "null"
    int elapsed_s "null"
    timestamptz next_check_at "null"
    uuid_array fired_step_ids
    int epoch
    timestamptz recomputed_at
    int version
    text stop_reason "null"
    timestamptz created_at
    timestamptz updated_at
    boolean is_cancelled
  }
  issue_sla_pauses {
    uuid id PK
    uuid workspace_id
    uuid issue_sla_id FK "-> issue_sla"
    uuid issue_id FK "-> issues"
    timestamptz paused_at
    timestamptz resumed_at "null"
    text reason_key
    boolean counted
    uuid rule_id "null"
    uuid status_id FK "-> statuses"
    int work_s "null"
    timestamptz created_at
    timestamptz updated_at
  }
  sla_overrides {
    uuid id PK
    uuid workspace_id
    uuid issue_sla_id
    uuid issue_id FK "-> issues"
    text action
    int delta_s "null"
    text reason
    uuid actor_id
    jsonb before
    jsonb after
    timestamptz created_at
    timestamptz updated_at
  }
  teams {
    uuid id PK
  }
  users {
    uuid id PK
  }
  issue_types {
    uuid id PK
  }
  statuses {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  calendars ||--o{ calendar_hours : "calendar_id (tenant)"
  calendars ||--o{ holidays : "calendar_id (tenant)"
  calendars ||--o{ sla_calendar_assignments : "calendar_id (tenant)"
  teams |o--o| sla_calendar_assignments : "team_id (tenant)"
  sla_policy_versions |o--o{ sla_policies : "current_version_id (tenant)"
  teams |o--o| sla_policies : "team_id (tenant)"
  sla_policies ||--o{ sla_policy_versions : "policy_id (tenant)"
  users ||..o{ sla_policy_versions : "created_by_id"
  issue_types |o--o{ sla_targets : "issue_type_id (tenant)"
  sla_policy_versions ||--o{ sla_targets : "policy_version_id (tenant)"
  sla_policies ||--o{ sla_applicability_rules : "policy_id (tenant)"
  teams |o--o{ sla_applicability_rules : "team_id (tenant)"
  sla_policy_versions |o--o{ sla_pause_rules : "policy_version_id (tenant)"
  statuses |o--o{ sla_pause_rules : "status_id (tenant)"
  calendars ||--o{ issue_sla : "calendar_id (tenant)"
  issues ||--o{ issue_sla : "issue_id (tenant)"
  sla_policies ||--o{ issue_sla : "policy_id (tenant)"
  sla_policy_versions ||--o{ issue_sla : "policy_version_id (tenant)"
  issues ||--o{ issue_sla_pauses : "issue_id (tenant)"
  issue_sla ||--o{ issue_sla_pauses : "issue_sla_id (tenant)"
  statuses |o--o{ issue_sla_pauses : "status_id (tenant)"
  issues ||--o{ sla_overrides : "issue_id (tenant)"
  sla_policy_versions ||..o{ sla_escalation_steps : "has (erd)"
  issue_sla ||..o{ sla_overrides : "overridden (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`calendars`](../tables/05-service-desk.md#calendars) | 11 | `id` | 0 | 5 | - |
| [`calendar_hours`](../tables/05-service-desk.md#calendar_hours) | 8 | `id` | 1 | 0 | - |
| [`holidays`](../tables/05-service-desk.md#holidays) | 10 | `id` | 1 | 0 | - |
| [`sla_calendar_assignments`](../tables/05-service-desk.md#sla_calendar_assignments) | 6 | `id` | 2 | 0 | - |
| [`sla_policies`](../tables/05-service-desk.md#sla_policies) | 12 | `id` | 2 | 6 | - |
| [`sla_policy_versions`](../tables/05-service-desk.md#sla_policy_versions) | 12 | `id` | 2 | 5 | append-only |
| [`sla_targets`](../tables/05-service-desk.md#sla_targets) | 13 | `id` | 2 | 0 | - |
| [`sla_applicability_rules`](../tables/05-service-desk.md#sla_applicability_rules) | 10 | `id` | 2 | 0 | - |
| [`sla_pause_rules`](../tables/05-service-desk.md#sla_pause_rules) | 15 | `id` | 2 | 0 | append-only |
| [`sla_escalation_steps`](../tables/05-service-desk.md#sla_escalation_steps) | 12 | `id` | 1 | 0 | - |
| [`issue_sla`](../tables/05-service-desk.md#issue_sla) | 28 | `id` | 4 | 2 | - |
| [`issue_sla_pauses`](../tables/05-service-desk.md#issue_sla_pauses) | 13 | `id` | 3 | 0 | - |
| [`sla_overrides`](../tables/05-service-desk.md#sla_overrides) | 12 | `id` | 2 | 0 | append-only |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
