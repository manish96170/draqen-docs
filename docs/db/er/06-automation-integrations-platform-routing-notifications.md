# Automation, integrations, platform: Channel routing and notifications

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 12 tables, 19 relationships drawn, 5 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  channel_routes {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    uuid owner_id
    boolean is_enabled
    jsonb scope
    text_array trigger_events
    text text_combine
    jsonb text_conditions
    jsonb filter "null"
    jsonb message_template
    boolean thread_per_issue
    text dedupe_mode
    int rate_limit_per_hour
    uuid rule_id FK,UK "-> rules"
    int version
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  channel_route_targets {
    uuid id PK
    uuid workspace_id
    uuid route_id
    uuid integration_id FK "-> integrations"
    text channel_id
    text channel_name
    text provider_team_id "null"
    text audience
    smallint position
    uuid_array bound_security_level_ids
    timestamptz created_at
    timestamptz updated_at
  }
  channel_route_posts {
    uuid workspace_id PK
    uuid route_id PK
    uuid issue_id PK,FK "-> issues"
    uuid target_id PK
    text message_id "null"
    timestamptz posted_at
    bytea match_hash "null"
  }
  notification_types {
    text key PK
    text category
    jsonb default_channels
    boolean lockable
    boolean customer_visible
    jsonb min_plan_channels
  }
  notifications {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid user_id FK "-> users"
    text type FK "-> notification_types"
    uuid issue_id "null"
    text subject_type "null"
    uuid subject_id "null"
    text group_key
    text actor_type "null"
    uuid actor_id "null"
    text visibility
    jsonb payload
    uuid source_event_id "null"
    text dedupe_key
    boolean is_mandatory
    timestamptz read_at "null"
    timestamptz snoozed_until "null"
    timestamptz snooze_woken_at "null"
    timestamptz surfaced_at
    timestamptz archived_at "null"
    text importance
    uuid marked_by_id FK "-> users"
    timestamptz marked_at "null"
    timestamptz updated_at
  }
  notification_deliveries {
    text id PK
    text created_at PK,FK "-> notifications"
    uuid workspace_id
    uuid notification_id FK "-> notifications"
    uuid user_id
    text channel
    text status
    timestamptz scheduled_for
    smallint attempts
    text provider_message_id "null"
    uuid digest_id FK "-> notification_digests"
    text error "null"
    timestamptz sent_at "null"
  }
  notification_prefs {
    uuid id PK
    uuid workspace_id
    text scope_type
    uuid scope_id
    text type
    text channel
    boolean enabled
    boolean locked_by_admin
    text set_by_type
    uuid set_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  notification_user_settings {
    uuid id PK
    uuid workspace_id PK
    uuid user_id PK,FK "-> users"
    text digest_mode
    time digest_time
    smallint digest_weekday "null"
    jsonb quiet_hours
    jsonb snooze_defaults
    boolean group_by_issue
    timestamptz muted_until "null"
    boolean notify_own_changes
    timestamptz created_at
    timestamptz updated_at
  }
  notification_digests {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    timestamptz window_start
    timestamptz window_end
    text status
    timestamptz next_send_at
    int notification_count
    uuid job_id FK "-> jobs"
    timestamptz sent_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  inbox_counters {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    int unread_count
    int snoozed_count
    timestamptz updated_at
    timestamptz created_at
  }
  push_subscriptions {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    text endpoint
    text p256dh
    bytea auth_enc
    bytea auth_dek_wrapped
    text auth_kek_id
    text user_agent "null"
    text device_label "null"
    timestamptz expires_at "null"
    int failure_count
    timestamptz last_success_at "null"
    timestamptz revoked_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  reminders {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    uuid issue_id FK "-> issues"
    timestamptz remind_at
    text state
    text note "null"
    timestamptz fired_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  rules {
    uuid id PK
  }
  integrations {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  users {
    uuid id PK
  }
  jobs {
    uuid id PK
  }
  rules |o--o| channel_routes : "rule_id (tenant)"
  integrations ||--o{ channel_route_targets : "integration_id (tenant)"
  issues ||--o{ channel_route_posts : "issue_id (tenant)"
  users ||--o{ notifications : "user_id"
  notification_types ||--o{ notifications : "type"
  users |o..o{ notifications : "marked_by_id"
  notification_digests |o--o{ notification_deliveries : "digest_id (tenant)"
  notifications ||--o{ notification_deliveries : "notification_id, created_at (tenant)"
  users |o--o{ notification_prefs : "set_by_id"
  users ||--o{ notification_user_settings : "user_id"
  jobs |o--o{ notification_digests : "job_id (tenant)"
  users ||--o{ notification_digests : "user_id"
  users ||--o{ inbox_counters : "user_id"
  users ||--o{ push_subscriptions : "user_id"
  issues ||--o{ reminders : "issue_id (tenant)"
  users ||--o{ reminders : "user_id"
  channel_routes ||..o{ channel_route_targets : "has (erd)"
  channel_routes ||..o{ channel_route_posts : "dedupes (erd)"
  notification_types ||..o{ notification_prefs : "for (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`channel_routes`](../tables/06-automation-integrations-platform.md#channel_routes) | 20 | `id` | 1 | 2 | - |
| [`channel_route_targets`](../tables/06-automation-integrations-platform.md#channel_route_targets) | 12 | `id` | 2 | 0 | - |
| [`channel_route_posts`](../tables/06-automation-integrations-platform.md#channel_route_posts) | 7 | `workspace_id`, `route_id`, `issue_id`, `target_id` | 2 | 0 | - |
| [`notification_types`](../tables/06-automation-integrations-platform.md#notification_types) | 6 | `key` | 0 | 2 | instance-level |
| [`notifications`](../tables/06-automation-integrations-platform.md#notifications) | 25 | `id`, `created_at` | 3 | 1 | partitioned |
| [`notification_deliveries`](../tables/06-automation-integrations-platform.md#notification_deliveries) | 13 | `id`, `created_at` | 2 | 0 | partitioned |
| [`notification_prefs`](../tables/06-automation-integrations-platform.md#notification_prefs) | 12 | `id` | 2 | 0 | - |
| [`notification_user_settings`](../tables/06-automation-integrations-platform.md#notification_user_settings) | 13 | `id`, `workspace_id`, `user_id` | 1 | 0 | - |
| [`notification_digests`](../tables/06-automation-integrations-platform.md#notification_digests) | 12 | `id` | 2 | 1 | - |
| [`inbox_counters`](../tables/06-automation-integrations-platform.md#inbox_counters) | 7 | `id` | 1 | 0 | - |
| [`push_subscriptions`](../tables/06-automation-integrations-platform.md#push_subscriptions) | 16 | `id` | 1 | 0 | - |
| [`reminders`](../tables/06-automation-integrations-platform.md#reminders) | 10 | `id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
