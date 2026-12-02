# Planning, views, content: Saved views, favorites, recents

Domain `planning-views-content` (data-model file `04-planning-views-content.md`). 11 tables, 20 relationships drawn, 3 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  saved_views {
    uuid id PK
    uuid workspace_id
    text entity_type
    text scope
    uuid owner_id FK "-> users"
    uuid team_id FK "-> teams"
    text name
    text description "null"
    text icon "null"
    text color "null"
    jsonb filter
    smallint filter_schema_version
    text query_text "null"
    jsonb display
    smallint display_schema_version
    jsonb insights "null"
    bool is_system
    text system_key "null"
    bool customer_visible
    text sort_key
    int last_version_no
    int last_run_ms "null"
    timestamptz last_run_at "null"
    tsvector search
    timestamptz created_at
    timestamptz updated_at
    int version
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    text created_by_type
    uuid created_by_id "null"
  }
  saved_view_versions {
    uuid workspace_id
    uuid saved_view_id PK,FK "-> saved_views"
    int version_no PK
    text name
    jsonb filter
    smallint filter_schema_version
    jsonb display
    smallint display_schema_version
    text query_text "null"
    uuid changed_by_id FK "-> workspace_members"
    text change_note "null"
    timestamptz created_at
  }
  saved_view_shares {
    uuid id PK
    uuid workspace_id
    uuid saved_view_id FK "-> saved_views"
    text target_type
    uuid target_id "null"
    text permission
    timestamptz expires_at "null"
    timestamptz created_at
    timestamptz updated_at
    text created_by_type
    uuid created_by_id "null"
  }
  saved_view_subscriptions {
    uuid id PK
    uuid workspace_id
    uuid saved_view_id FK "-> saved_views"
    jsonb channels
    text delivery
    timestamptz last_checked_at
    timestamptz next_check_at
    boolean is_paused
    bigint last_match_sync_id
    int error_count
    text last_error "null"
    timestamptz created_at
    timestamptz updated_at
    uuid user_id FK "-> users"
  }
  saved_view_subscription_seen {
    uuid workspace_id
    uuid entity_id PK
    timestamptz first_matched_at
    timestamptz notified_at "null"
    uuid subscription_id PK,FK "-> saved_view_subscriptions"
  }
  saved_view_pins {
    uuid id PK
    uuid workspace_id
    uuid saved_view_id FK "-> saved_views"
    text pin_type
    uuid team_id FK "-> teams"
    uuid user_id FK "-> workspace_members"
    text sort_key
    timestamptz created_at
    timestamptz updated_at
  }
  saved_view_user_state {
    uuid workspace_id PK
    jsonb display
    smallint display_schema_version
    jsonb collapsed_groups
    int version
    timestamptz created_at
    timestamptz updated_at
    uuid saved_view_id PK,FK "-> saved_views"
    uuid user_id PK,FK "-> workspace_members"
  }
  favorites {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> workspace_members"
    text target_type
    uuid target_id
    text sort_key
    uuid folder_id FK "-> favorite_folders"
    timestamptz created_at
    timestamptz updated_at
  }
  favorite_folders {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> workspace_members"
    text name
    text sort_key
    timestamptz created_at
    timestamptz updated_at
  }
  recent_items {
    uuid workspace_id
    uuid user_id PK,FK "-> workspace_members"
    text target_type PK
    uuid target_id PK
    timestamptz visited_at
    int visit_count
  }
  recent_searches {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    text query
    jsonb filters "null"
    int result_count "null"
    timestamptz created_at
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
  teams |o--o{ saved_views : "team_id (tenant)"
  users ||--o{ saved_views : "owner_id"
  saved_views ||--o{ saved_view_versions : "saved_view_id (tenant)"
  workspace_members |o--o{ saved_view_versions : "changed_by_id (tenant)"
  saved_views ||--o{ saved_view_shares : "saved_view_id (tenant)"
  saved_views ||--o{ saved_view_subscriptions : "saved_view_id (tenant)"
  workspace_members ||--o{ saved_view_subscriptions : "user_id (tenant)"
  users ||--o{ saved_view_subscriptions : "user_id"
  saved_view_subscriptions ||--o{ saved_view_subscription_seen : "subscription_id (tenant)"
  saved_views ||--o{ saved_view_pins : "saved_view_id (tenant)"
  teams |o--o{ saved_view_pins : "team_id (tenant)"
  workspace_members |o--o{ saved_view_pins : "user_id (tenant)"
  saved_views ||--o{ saved_view_user_state : "saved_view_id (tenant)"
  workspace_members ||--o{ saved_view_user_state : "user_id (tenant)"
  workspace_members ||--o{ favorites : "user_id (tenant)"
  favorite_folders |o--o{ favorites : "folder_id (tenant)"
  workspace_members ||--o{ favorite_folders : "user_id (tenant)"
  workspace_members ||--o{ recent_items : "user_id (tenant)"
  workspace_members ||--o{ recent_searches : "user_id (tenant)"
  users ||--o{ recent_searches : "user_id"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`saved_views`](../tables/04-planning-views-content.md#saved_views) | 31 | `id` | 2 | 8 | - |
| [`saved_view_versions`](../tables/04-planning-views-content.md#saved_view_versions) | 12 | `saved_view_id`, `version_no` | 2 | 0 | - |
| [`saved_view_shares`](../tables/04-planning-views-content.md#saved_view_shares) | 11 | `id` | 1 | 0 | - |
| [`saved_view_subscriptions`](../tables/04-planning-views-content.md#saved_view_subscriptions) | 14 | `id` | 3 | 1 | - |
| [`saved_view_subscription_seen`](../tables/04-planning-views-content.md#saved_view_subscription_seen) | 5 | `subscription_id`, `entity_id` | 1 | 0 | - |
| [`saved_view_pins`](../tables/04-planning-views-content.md#saved_view_pins) | 9 | `id` | 3 | 0 | - |
| [`saved_view_user_state`](../tables/04-planning-views-content.md#saved_view_user_state) | 9 | `workspace_id`, `saved_view_id`, `user_id` | 2 | 0 | - |
| [`favorites`](../tables/04-planning-views-content.md#favorites) | 9 | `id` | 2 | 0 | - |
| [`favorite_folders`](../tables/04-planning-views-content.md#favorite_folders) | 7 | `id` | 1 | 1 | - |
| [`recent_items`](../tables/04-planning-views-content.md#recent_items) | 6 | `user_id`, `target_type`, `target_id` | 1 | 0 | - |
| [`recent_searches`](../tables/04-planning-views-content.md#recent_searches) | 7 | `id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
