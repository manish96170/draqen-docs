# Automation, integrations, platform: Integrations and Git

Domain `automation-integrations-platform` (data-model file `06-automation-integrations-platform.md`). 13 tables, 24 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  integrations {
    uuid id PK
    uuid workspace_id
    text type
    text name
    text scope_type
    uuid team_id FK "-> teams"
    text variant
    text base_url "null"
    text custom_ca_pem "null"
    text auth_method
    jsonb config
    bytea config_enc "null"
    bytea config_dek_wrapped "null"
    text config_kek_id "null"
    smallint config_enc_version
    timestamptz secret_expires_at "null"
    text status
    text status_detail "null"
    text external_account_id "null"
    text external_account_name "null"
    timestamptz last_checked_at "null"
    timestamptz last_event_at "null"
    timestamptz last_error_at "null"
    timestamptz next_check_at "null"
    int error_count_24h
    uuid connected_by_id FK "-> users"
    int version
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  user_integration_accounts {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    uuid integration_id FK "-> integrations"
    text external_user_id
    text external_handle "null"
    bytea token_enc "null"
    bytea token_dek_wrapped "null"
    text token_kek_id "null"
    text_array scopes
    text status
    timestamptz linked_at
    timestamptz created_at
    timestamptz updated_at
    timestamptz token_expires_at "null"
    text_array purposes
    text last_refresh_error "null"
  }
  integration_event_receipts {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid integration_id
    text provider_delivery_id
    text event_type
    text status
    bytea payload_sha256
    text error "null"
  }
  managed_secrets {
    uuid id PK
    uuid workspace_id
    text owner_domain
    text owner_ref
    text purpose
    text status
    int rotation_days "null"
    int_array expiry_warn_days
    uuid current_version_id FK "-> managed_secret_versions"
    uuid next_version_id FK "-> managed_secret_versions"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  managed_secret_versions {
    uuid id PK
    uuid workspace_id
    uuid secret_id FK "-> managed_secrets"
    int version_no
    text status
    text public_cert_pem "null"
    text fingerprint_sha256 "null"
    timestamptz not_before "null"
    timestamptz not_after "null"
    bytea private_enc "null"
    bytea private_dek_wrapped "null"
    text private_kek_id "null"
    text created_by_type
    uuid created_by_id "null"
    timestamptz activated_at "null"
    timestamptz retired_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  mcp_settings {
    uuid id PK
    uuid workspace_id PK
    boolean enabled
    jsonb tool_allowlist
    boolean include_restricted
    boolean include_internal
    int calls_per_hour "null"
    int version
    uuid updated_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  mcp_usage_log {
    uuid id PK
    timestamptz created_at PK
    uuid workspace_id
    uuid user_id
    text credential_kind
    uuid credential_id "null"
    text client_name "null"
    text tool
    text outcome
    int duration_ms
    int cost
    smallint target_count "null"
    text request_id "null"
    timestamptz updated_at
  }
  git_repo_links {
    uuid id PK
    uuid workspace_id
    uuid integration_id FK "-> integrations"
    uuid team_id FK "-> teams"
    text provider_repo_id
    text full_name
    text web_url
    text default_branch
    text target_branch
    text branch_format
    boolean shorthand_enabled
    text external_hook_id "null"
    text hook_status
    boolean is_active
    timestamptz last_event_at "null"
    timestamptz last_pr_poll_at "null"
    timestamptz created_at
    timestamptz updated_at
    boolean code_access_enabled
    timestamptz code_access_enabled_at "null"
    boolean review_enabled
    timestamptz reviews_synced_at "null"
  }
  git_status_mappings {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    uuid repo_link_id "null"
    text event
    uuid to_status_id FK "-> statuses"
    text_array from_categories "null"
    boolean never_backwards
    boolean require_all_merged
    boolean respect_gates
    boolean is_enabled
    uuid rule_id FK "-> rules"
    timestamptz created_at
    timestamptz updated_at
  }
  git_links {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid integration_id FK "-> integrations"
    uuid repo_link_id "null"
    text provider
    text repo_full_name
    text kind
    text external_id
    text title "null"
    text url
    text state
    text head_branch "null"
    text base_branch "null"
    text author_external "null"
    uuid author_user_id FK "-> users"
    text review_state
    text checks_state
    jsonb checks_summary "null"
    text link_source
    timestamptz opened_at "null"
    timestamptz merged_at "null"
    timestamptz closed_at "null"
    timestamptz last_event_at
    timestamptz created_at
    timestamptz updated_at
    uuid pull_request_id "null"
  }
  chat_thread_links {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid integration_id FK "-> integrations"
    text channel_id
    text thread_id
    text sync_direction
    boolean sync_internal_comments
    text source
    timestamptz last_synced_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  chat_thread_messages {
    uuid id PK
    uuid workspace_id
    uuid thread_link_id FK "-> chat_thread_links"
    text message_id
    uuid comment_id FK "-> comments"
    text direction
    timestamptz created_at
    timestamptz updated_at
  }
  chat_conversation_refs {
    uuid id PK
    uuid workspace_id
    uuid integration_id FK "-> integrations"
    text kind
    text channel_id "null"
    text external_user_id "null"
    text conversation_id
    text service_url
    text tenant_id
    timestamptz created_at
    timestamptz updated_at
  }
  teams {
    uuid id PK
  }
  users {
    uuid id PK
  }
  versions {
    uuid id PK
  }
  rules {
    uuid id PK
  }
  statuses {
    uuid id PK
  }
  issues {
    uuid id PK
  }
  comments {
    uuid id PK
  }
  teams |o--o{ integrations : "team_id (tenant)"
  users |o..o{ integrations : "connected_by_id"
  integrations ||--o{ user_integration_accounts : "integration_id (tenant)"
  users ||--o{ user_integration_accounts : "user_id"
  versions |o--o{ managed_secrets : "next_version_id (tenant)"
  managed_secret_versions ||--o{ managed_secrets : "current_version_id (tenant)"
  managed_secret_versions |o--o{ managed_secrets : "next_version_id (tenant)"
  managed_secrets ||--o{ managed_secret_versions : "secret_id (tenant)"
  users |o..o{ mcp_settings : "updated_by_id"
  integrations ||--o{ git_repo_links : "integration_id (tenant)"
  teams ||--o{ git_repo_links : "team_id (tenant)"
  rules |o--o{ git_status_mappings : "rule_id (tenant)"
  teams ||--o{ git_status_mappings : "team_id (tenant)"
  statuses ||--o{ git_status_mappings : "to_status_id (tenant)"
  users |o--o{ git_links : "author_user_id"
  integrations ||--o{ git_links : "integration_id (tenant)"
  issues ||--o{ git_links : "issue_id (tenant)"
  integrations ||--o{ chat_thread_links : "integration_id (tenant)"
  issues ||--o{ chat_thread_links : "issue_id (tenant)"
  comments |o--o{ chat_thread_messages : "comment_id (tenant)"
  chat_thread_links ||--o{ chat_thread_messages : "thread_link_id (tenant)"
  integrations ||--o{ chat_conversation_refs : "integration_id (tenant)"
  git_repo_links ||..o{ git_status_mappings : "maps (erd)"
  git_repo_links ||..o{ git_links : "produces (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`integrations`](../tables/06-automation-integrations-platform.md#integrations) | 30 | `id` | 2 | 14 | - |
| [`user_integration_accounts`](../tables/06-automation-integrations-platform.md#user_integration_accounts) | 17 | `id` | 2 | 0 | - |
| [`integration_event_receipts`](../tables/06-automation-integrations-platform.md#integration_event_receipts) | 9 | `id`, `created_at` | 0 | 0 | partitioned |
| [`managed_secrets`](../tables/06-automation-integrations-platform.md#managed_secrets) | 13 | `id` | 3 | 1 | - |
| [`managed_secret_versions`](../tables/06-automation-integrations-platform.md#managed_secret_versions) | 18 | `id` | 1 | 2 | - |
| [`mcp_settings`](../tables/06-automation-integrations-platform.md#mcp_settings) | 11 | `id`, `workspace_id` | 1 | 0 | - |
| [`mcp_usage_log`](../tables/06-automation-integrations-platform.md#mcp_usage_log) | 14 | `id`, `created_at` | 0 | 0 | partitioned |
| [`git_repo_links`](../tables/06-automation-integrations-platform.md#git_repo_links) | 22 | `id` | 2 | 2 | - |
| [`git_status_mappings`](../tables/06-automation-integrations-platform.md#git_status_mappings) | 14 | `id` | 4 | 0 | - |
| [`git_links`](../tables/06-automation-integrations-platform.md#git_links) | 27 | `id` | 4 | 0 | - |
| [`chat_thread_links`](../tables/06-automation-integrations-platform.md#chat_thread_links) | 12 | `id` | 2 | 1 | - |
| [`chat_thread_messages`](../tables/06-automation-integrations-platform.md#chat_thread_messages) | 8 | `id` | 2 | 0 | - |
| [`chat_conversation_refs`](../tables/06-automation-integrations-platform.md#chat_conversation_refs) | 11 | `id` | 1 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
