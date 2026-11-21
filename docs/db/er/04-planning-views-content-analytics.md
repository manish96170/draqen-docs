# Planning, views, content: Analytics rollups

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 9 tables, 0 relationships drawn, 0 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  daily_issue_stats {
    uuid workspace_id PK
    date stat_date PK
    uuid team_id PK
    uuid project_id PK
    uuid assignee_id PK
    uuid issue_type_id PK
    smallint priority PK
    uuid status_id PK
    uuid security_level_id PK
    text status_category
    int stock_count
    numeric stock_estimate
    int created_count
    int started_count
    int completed_count
    int canceled_count
    int reopened_count
    numeric completed_estimate
    bigint lead_time_sum_s
    bigint cycle_time_sum_s
    int_array lead_time_hist
    int_array cycle_time_hist
    timestamptz computed_at
  }
  daily_issue_stats_team {
    uuid workspace_id PK
    date stat_date PK
    uuid team_id PK
    uuid issue_type_id PK
    smallint priority PK
    text status_category PK
    uuid security_level_id PK
    int stock_count
    numeric stock_estimate
    int created_count
    int started_count
    int completed_count
    int canceled_count
    int reopened_count
    numeric completed_estimate
    bigint lead_time_sum_s
    bigint cycle_time_sum_s
    int_array lead_time_hist
    int_array cycle_time_hist
    timestamptz computed_at
  }
  daily_issue_stats_by_label {
    uuid workspace_id PK
    date stat_date PK
    uuid team_id PK
    uuid label_id PK
    text status_category PK
    smallint priority PK
    uuid security_level_id PK
    int stock_count
    int created_count
    int completed_count
    int canceled_count
    timestamptz computed_at
  }
  daily_issue_stats_by_customer {
    uuid workspace_id PK
    date stat_date PK
    uuid customer_id PK
    uuid team_id PK
    text status_category PK
    smallint priority PK
    uuid security_level_id PK
    int stock_count
    int created_count
    int completed_count
    int canceled_count
    int reopened_count
    bigint lead_time_sum_s
    int_array lead_time_hist
    timestamptz computed_at
  }
  sla_stats_daily {
    uuid workspace_id PK
    date stat_date PK
    text metric PK
    uuid team_id PK
    uuid policy_id PK
    smallint priority PK
    uuid customer_id PK
    uuid security_level_id PK
    uuid assignee_id PK
    int started_count
    int met_count
    int met_late_count
    int breached_count
    int at_risk_count
    int stopped_count
    bigint elapsed_sum_s
    bigint target_sum_s
    bigint paused_sum_s
    int_array elapsed_hist
    timestamptz computed_at
  }
  daily_time_stats {
    uuid workspace_id PK
    date stat_date PK
    uuid user_id PK
    uuid team_id PK
    uuid project_id PK
    uuid issue_type_id PK
    uuid customer_id PK
    boolean is_billable PK
    uuid security_level_id PK
    bigint logged_s
    int entry_count
    bigint estimate_s "null"
    timestamptz computed_at
  }
  analytics_watermarks {
    uuid workspace_id PK
    text rollup PK
    bigint last_sync_id
    timestamptz last_event_at "null"
    jsonb dirty
    timestamptz last_run_at "null"
    timestamptz last_ok_at "null"
    text status
    text error "null"
  }
  analytics_cache {
    uuid workspace_id PK
    bytea key_hash PK
    bytea visibility_hash
    jsonb result
    timestamptz as_of
    timestamptz computed_at
    timestamptz expires_at
    int hit_count
  }
  daily_issue_level_counts {
    uuid workspace_id PK
    date stat_date PK
    uuid security_level_id PK
    uuid team_id PK
    uuid issue_type_id PK
    smallint priority PK
    text status_category PK
    int stock_count
    numeric stock_estimate
    int created_count
    int completed_count
    int canceled_count
    int reopened_count
  }
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`daily_issue_stats`](../tables/04-planning-views-content.md#daily_issue_stats) | 23 | `workspace_id`, `stat_date`, `team_id`, `project_id`, `assignee_id`, `issue_type_id`, `priority`, `status_id`, `security_level_id` | 0 | 0 | partitioned |
| [`daily_issue_stats_team`](../tables/04-planning-views-content.md#daily_issue_stats_team) | 20 | `workspace_id`, `stat_date`, `team_id`, `issue_type_id`, `priority`, `status_category`, `security_level_id` | 0 | 0 | - |
| [`daily_issue_stats_by_label`](../tables/04-planning-views-content.md#daily_issue_stats_by_label) | 12 | `workspace_id`, `stat_date`, `team_id`, `label_id`, `status_category`, `priority`, `security_level_id` | 0 | 0 | - |
| [`daily_issue_stats_by_customer`](../tables/04-planning-views-content.md#daily_issue_stats_by_customer) | 15 | `workspace_id`, `stat_date`, `customer_id`, `team_id`, `status_category`, `priority`, `security_level_id` | 0 | 0 | - |
| [`sla_stats_daily`](../tables/04-planning-views-content.md#sla_stats_daily) | 20 | `workspace_id`, `stat_date`, `metric`, `team_id`, `policy_id`, `priority`, `customer_id`, `assignee_id`, `security_level_id` | 0 | 0 | partitioned |
| [`daily_time_stats`](../tables/04-planning-views-content.md#daily_time_stats) | 13 | `workspace_id`, `stat_date`, `user_id`, `team_id`, `project_id`, `issue_type_id`, `customer_id`, `is_billable`, `security_level_id` | 0 | 0 | partitioned |
| [`analytics_watermarks`](../tables/04-planning-views-content.md#analytics_watermarks) | 9 | `workspace_id`, `rollup` | 0 | 0 | - |
| [`analytics_cache`](../tables/04-planning-views-content.md#analytics_cache) | 8 | `workspace_id`, `key_hash` | 0 | 0 | ephemeral |
| [`daily_issue_level_counts`](../tables/04-planning-views-content.md#daily_issue_level_counts) | 13 | `workspace_id`, `stat_date`, `security_level_id`, `team_id`, `issue_type_id`, `priority`, `status_category` | 0 | 0 | partitioned |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
