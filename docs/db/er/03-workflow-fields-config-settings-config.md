# Workflow, fields, config: Settings, drafts, versions, preferences

Domain `workflow-fields-config` (data-model file `03-workflow-fields-config.md`). 7 tables, 14 relationships drawn, 5 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  setting_defs {
    text key PK
    text category
    text value_type
    jsonb json_schema
    jsonb default_value
    text_array scopes
    text inherit_group "null"
    boolean lockable
    text writer
    boolean affects_authz
    text min_plan "null"
    text feature_key "null"
    boolean is_sensitive
    jsonb instance_max "null"
    text since_version
    timestamptz deprecated_at
  }
  settings {
    uuid id PK
    uuid workspace_id
    text scope_type
    uuid scope_id
    text key FK "-> setting_defs"
    jsonb value
    boolean is_locked
    uuid locked_by_id FK "-> users"
    int version
    uuid updated_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  config_epochs {
    uuid workspace_id PK
    bigint fields_epoch
    bigint workflow_epoch
    bigint terminology_epoch
    bigint settings_epoch
    bigint branding_epoch
    bigint regional_epoch
    bigint roles_epoch
    bigint rules_epoch
    timestamptz updated_at
  }
  config_drafts {
    uuid id PK
    uuid workspace_id
    text domain
    uuid subject_id "null"
    text title "null"
    jsonb document
    int base_version
    text status
    jsonb validation "null"
    timestamptz validated_at "null"
    uuid published_version_id FK "-> config_versions"
    int version
    uuid created_by_id FK "-> users"
    uuid updated_by_id FK "-> users"
    timestamptz published_at "null"
    timestamptz discarded_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  config_versions {
    uuid id PK
    uuid workspace_id
    text domain
    uuid subject_id "null"
    int version
    jsonb snapshot
    jsonb diff "null"
    text source
    int restored_from_version "null"
    text comment "null"
    text checksum
    text published_by_type
    uuid published_by_id
    timestamptz published_at
    timestamptz created_at
    timestamptz updated_at
  }
  user_prefs {
    uuid workspace_id PK
    uuid user_id PK,FK "-> workspace_members"
    text theme "null"
    jsonb custom_theme "null"
    text density "null"
    text font_size "null"
    text ui_language FK "-> languages"
    text timezone "null"
    text date_format "null"
    text time_format "null"
    text number_format "null"
    smallint first_weekday "null"
    boolean pointer_cursor "null"
    boolean underline_links "null"
    boolean reduce_motion "null"
    boolean high_contrast "null"
    boolean larger_targets "null"
    text focus_ring "null"
    boolean disable_single_key_shortcuts "null"
    jsonb shortcut_overrides
    text default_home "null"
    uuid default_home_ref_id "null"
    boolean auto_assign_on_create "null"
    boolean auto_assign_on_start "null"
    text comment_submit_key "null"
    boolean emoji_conversion "null"
    boolean open_links_same_tab "null"
    boolean remember_last_type_team "null"
    text default_issue_layout "null"
    text translate_mode "null"
    text translate_to FK "-> languages"
    boolean show_original "null"
    jsonb shell_layout
    jsonb home_layout
    jsonb my_issues_state
    int version
    text more_columns "+2 more, see tables doc"
  }
  ui_string_overrides {
    uuid workspace_id PK
    text key PK
    text language PK,FK "-> languages"
    text value
    text reason "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
  }
  users {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  languages {
    text code PK
  }
  teams {
    uuid id PK
  }
  workspaces {
    uuid id PK
  }
  setting_defs ||--o{ settings : "key"
  users |o..o{ settings : "locked_by_id"
  users |o..o{ settings : "updated_by_id"
  config_versions |o--o{ config_drafts : "published_version_id (tenant)"
  users ||..o{ config_drafts : "created_by_id"
  users ||..o{ config_drafts : "updated_by_id"
  workspace_members ||--o| user_prefs : "user_id (tenant)"
  languages |o--o{ user_prefs : "ui_language"
  languages |o--o{ user_prefs : "translate_to"
  languages ||--o{ ui_string_overrides : "language"
  users |o..o{ ui_string_overrides : "created_by_id"
  teams ||..o{ settings : "scope team (erd)"
  workspaces ||..o{ config_epochs : "tracks (erd)"
  users ||..o{ user_prefs : "has (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`setting_defs`](../tables/03-workflow-fields-config.md#setting_defs) | 16 | `key` | 0 | 1 | instance-level |
| [`settings`](../tables/03-workflow-fields-config.md#settings) | 12 | `id` | 4 | 0 | - |
| [`config_epochs`](../tables/03-workflow-fields-config.md#config_epochs) | 10 | `workspace_id` | 1 | 0 | - |
| [`config_drafts`](../tables/03-workflow-fields-config.md#config_drafts) | 18 | `id` | 3 | 1 | - |
| [`config_versions`](../tables/03-workflow-fields-config.md#config_versions) | 16 | `id` | 0 | 2 | append-only |
| [`user_prefs`](../tables/03-workflow-fields-config.md#user_prefs) | 38 | `workspace_id`, `user_id` | 4 | 0 | - |
| [`ui_string_overrides`](../tables/03-workflow-fields-config.md#ui_string_overrides) | 7 | `workspace_id`, `key`, `language` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
