# Workflow, fields, config: Terminology, blueprints, branding, regional

Domain `workflow-fields-config` (data-model file `03-workflow-fields-config.md`). 10 tables, 19 relationships drawn, 4 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  terminology {
    uuid workspace_id PK
    text term_key PK
    text language PK,FK "-> languages"
    text singular
    text plural
    jsonb forms "null"
    uuid updated_by_id FK "-> users"
    timestamptz created_at
  }
  blueprints {
    uuid id PK
    uuid workspace_id "null"
    text key
    jsonb name_i18n
    jsonb description_i18n "null"
    text source
    text source_url "null"
    boolean is_builtin
    int latest_version
    timestamptz archived_at "null"
    timestamptz created_at
  }
  blueprint_versions {
    uuid id PK
    uuid workspace_id "null"
    uuid blueprint_id FK "-> blueprints"
    int version
    int format_version
    jsonb content
    text_array parts
    text min_app_version "null"
    text checksum
    text signature "null"
    text signing_key_id FK "-> blueprint_trusted_keys"
    text changelog "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  blueprint_trusted_keys {
    text key_id PK
    text label
    text public_key
    boolean is_builtin
    timestamptz revoked_at "null"
    timestamptz created_at
  }
  workspace_blueprint_applications {
    uuid id PK
    uuid workspace_id
    uuid blueprint_id FK "-> blueprints"
    uuid blueprint_version_id FK "-> blueprint_versions"
    text mode
    text status
    jsonb selections
    jsonb merge_report
    uuid draft_id FK "-> config_drafts"
    uuid_array config_version_ids
    uuid applied_by_id FK "-> users"
    timestamptz applied_at
    timestamptz created_at
  }
  branding {
    uuid id PK
    text scope
    uuid workspace_id "null"
    text app_name "null"
    uuid logo_file_id FK "-> files"
    uuid logo_dark_file_id FK "-> files"
    uuid favicon_file_id FK "-> files"
    text logo_url "null"
    text logo_dark_url "null"
    text favicon_url "null"
    text accent_color "null"
    jsonb tokens "null"
    boolean allow_follow_host_theme "null"
    jsonb email_templates "null"
    jsonb footer_i18n "null"
    jsonb legal_i18n "null"
    jsonb contrast_report "null"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  custom_domains {
    uuid id PK
    uuid workspace_id
    citext hostname UK
    text purpose
    text verification_method
    text verification_token
    text status
    timestamptz last_check_at "null"
    timestamptz verified_at "null"
    text failure_reason "null"
    text certificate_arn "null"
    boolean cors_allowed
    timestamptz created_at
  }
  workspace_regional {
    uuid workspace_id PK
    text default_language FK "-> languages"
    text timezone
    jsonb formats
    smallint first_weekday
    smallint_array working_days
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  languages {
    text code PK
    text name_en
    text name_native
    boolean rtl
    boolean is_enabled
    text fallback_code FK "-> languages"
    text catalog_version
    smallint completeness_pct
    text sort_key
  }
  workspace_languages {
    uuid workspace_id PK
    text language_code PK,FK "-> languages"
    boolean is_enabled
    text sort_key
  }
  users {
    uuid id PK
  }
  config_drafts {
    uuid id PK
  }
  files {
    uuid id PK
  }
  workspaces {
    uuid id PK
  }
  languages ||--o{ terminology : "language"
  users |o..o{ terminology : "updated_by_id"
  blueprints ||--o{ blueprint_versions : "blueprint_id (tenant)"
  blueprint_trusted_keys |o--o{ blueprint_versions : "signing_key_id"
  users |o..o{ blueprint_versions : "created_by_id"
  blueprints ||--o{ workspace_blueprint_applications : "blueprint_id (tenant)"
  blueprint_versions ||--o{ workspace_blueprint_applications : "blueprint_version_id (tenant)"
  config_drafts |o--o{ workspace_blueprint_applications : "draft_id (tenant)"
  users |o..o{ workspace_blueprint_applications : "applied_by_id"
  files |o--o{ branding : "favicon_file_id (tenant)"
  files |o--o{ branding : "logo_dark_file_id (tenant)"
  files |o--o{ branding : "logo_file_id (tenant)"
  languages ||--o{ workspace_regional : "default_language"
  languages |o--o{ languages : "fallback_code"
  languages ||--o| workspace_languages : "language_code"
  workspaces ||..o{ branding : "overrides (erd)"
  workspaces ||..o{ custom_domains : "verifies (erd)"
  workspaces ||..o{ workspace_regional : "has (erd)"
  workspaces ||..o{ terminology : "renames (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`terminology`](../tables/03-workflow-fields-config.md#terminology) | 8 | `workspace_id`, `term_key`, `language` | 3 | 0 | - |
| [`blueprints`](../tables/03-workflow-fields-config.md#blueprints) | 11 | `id` | 0 | 2 | - |
| [`blueprint_versions`](../tables/03-workflow-fields-config.md#blueprint_versions) | 15 | `id` | 3 | 1 | append-only |
| [`blueprint_trusted_keys`](../tables/03-workflow-fields-config.md#blueprint_trusted_keys) | 6 | `key_id` | 0 | 1 | instance-level |
| [`workspace_blueprint_applications`](../tables/03-workflow-fields-config.md#workspace_blueprint_applications) | 13 | `id` | 4 | 0 | - |
| [`branding`](../tables/03-workflow-fields-config.md#branding) | 20 | `id` | 4 | 0 | - |
| [`custom_domains`](../tables/03-workflow-fields-config.md#custom_domains) | 13 | `id` | 1 | 0 | - |
| [`workspace_regional`](../tables/03-workflow-fields-config.md#workspace_regional) | 9 | `workspace_id` | 2 | 0 | - |
| [`languages`](../tables/03-workflow-fields-config.md#languages) | 9 | `code` | 1 | 12 | instance-level |
| [`workspace_languages`](../tables/03-workflow-fields-config.md#workspace_languages) | 4 | `workspace_id`, `language_code` | 1 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
