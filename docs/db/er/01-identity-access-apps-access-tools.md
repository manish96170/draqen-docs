# Identity and access: Apps, API keys, OAuth, access tools, shares, instance admin

Domain `identity-access` (data-model file `01-identity-access.md`). 17 tables, 49 relationships drawn, 10 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  app_users {
    uuid id PK
    uuid workspace_id
    uuid user_id FK,UK "-> workspace_members"
    uuid oauth_app_id FK "-> oauth_apps"
    text name
    text description "null"
    boolean is_active
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  api_keys {
    uuid id PK
    uuid workspace_id
    uuid owner_user_id FK "-> workspace_members"
    text kind
    text name
    text prefix
    bytea key_hash UK
    text_array scopes
    timestamptz expires_at "null"
    timestamptz last_used_at "null"
    inet last_used_ip "null"
    bigint use_count
    uuid rotated_from_id "null"
    uuid session_id FK "-> user_sessions"
    text audience
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  oauth_apps {
    uuid id PK
    uuid workspace_id
    text client_id UK
    bytea client_secret_hash "null"
    text name
    text description "null"
    text developer_name "null"
    uuid logo_file_id "null"
    text_array redirect_uris
    text_array scopes
    boolean is_public_client
    text status
    uuid approved_by_id FK "-> users"
    timestamptz approved_at "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  oauth_grants {
    uuid id PK
    uuid workspace_id
    uuid oauth_app_id FK "-> oauth_apps"
    text actor
    uuid grantor_user_id FK "-> users"
    uuid acting_user_id FK "-> users"
    text audience
    text_array scopes
    uuid_array team_ids
    timestamptz last_used_at "null"
    timestamptz revoked_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  oauth_auth_codes {
    bytea code_hash PK
    uuid workspace_id
    uuid oauth_app_id FK "-> oauth_apps"
    uuid grantor_user_id FK "-> users"
    text actor
    text audience
    text_array scopes
    text redirect_uri
    text code_challenge
    text code_challenge_method
    timestamptz expires_at
    timestamptz consumed_at
  }
  oauth_tokens {
    uuid workspace_id
    bytea token_hash UK
    timestamptz expires_at
    timestamptz revoked_at
    uuid rotated_to_id
    timestamptz last_used_at
    inet ip "null"
    text user_agent "null"
  }
  oauth_auth_requests {
    uuid id PK
    uuid workspace_id
    bytea request_hash UK
    uuid oauth_app_id FK "-> oauth_apps"
    text instance_client_id "null"
    text audience
    jsonb params
    uuid session_id FK "-> user_sessions"
    timestamptz expires_at
    timestamptz consumed_at "null"
    timestamptz created_at
    bytea code_hash PK
    uuid grantor_user_id FK "-> users"
    text actor
    text_array scopes
    text redirect_uri
    text code_challenge
    text code_challenge_method
    uuid grant_id FK "-> oauth_grants"
    text kind
    bytea token_hash UK
    timestamptz revoked_at "null"
    uuid rotated_to_id FK "-> oauth_tokens"
    timestamptz last_used_at "null"
    inet ip "null"
    text user_agent "null"
  }
  access_requests {
    uuid id PK
    uuid workspace_id
    uuid requester_user_id FK "-> workspace_members"
    text resource_type
    uuid resource_id "null"
    text resource_key "null"
    text permission "null"
    uuid requested_role_id "null"
    text reason
    text status
    uuid decided_by_id FK "-> users"
    timestamptz decided_at "null"
    text decision_note "null"
    uuid granted_assignment_id FK "-> role_assignments"
    timestamptz granted_expires_at "null"
    timestamptz expires_at
    timestamptz created_at
    timestamptz updated_at
  }
  elevations {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> workspace_members"
    uuid role_id FK "-> roles"
    text scope_type
    uuid scope_id "null"
    text reason
    timestamptz requested_at
    uuid approved_by_id FK "-> users"
    timestamptz approved_at "null"
    timestamptz starts_at "null"
    timestamptz expires_at
    timestamptz ended_at "null"
    text ended_reason "null"
    uuid assignment_id "null"
    text status
    timestamptz created_at
    timestamptz updated_at
  }
  view_as_sessions {
    uuid id PK
    uuid workspace_id
    uuid admin_user_id FK "-> workspace_members"
    text target_kind
    uuid target_user_id FK "-> users"
    uuid target_role_id FK "-> roles"
    uuid target_customer_id FK "-> customers"
    text target_member_type
    text reason "null"
    timestamptz started_at
    timestamptz expires_at
    timestamptz ended_at "null"
    int blocked_write_count
    text jti UK
    inet ip "null"
    timestamptz created_at
  }
  access_reviews {
    uuid id PK
    uuid workspace_id
    text status
    text trigger
    timestamptz period_start
    timestamptz period_end
    jsonb summary
    uuid report_file_id "null"
    uuid reviewer_user_id FK "-> users"
    timestamptz signed_off_at "null"
    text reviewer_note "null"
    timestamptz created_at
    timestamptz updated_at
  }
  access_review_items {
    uuid id PK
    uuid workspace_id
    uuid review_id FK "-> access_reviews"
    text kind
    uuid user_id FK "-> users"
    uuid role_id FK "-> roles"
    uuid ref_id "null"
    jsonb detail
    text decision "null"
    uuid decided_by_id FK "-> users"
    timestamptz decided_at "null"
    text decision_note "null"
    timestamptz applied_at "null"
    timestamptz created_at
  }
  issue_shares {
    uuid id PK
    uuid workspace_id
    uuid issue_id FK "-> issues"
    uuid user_id FK "-> workspace_members"
    uuid customer_id FK "-> customers"
    text level
    timestamptz expires_at "null"
    text note "null"
    uuid created_by_id FK "-> workspace_members"
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  instance_admins {
    uuid user_id PK,FK "-> users"
    uuid granted_by_id FK "-> users"
    timestamptz granted_at
    timestamptz revoked_at "null"
    boolean mfa_required
    timestamptz created_at
    timestamptz updated_at
  }
  instance_auth_realms {
    uuid id PK
    text name
    text provider
    text issuer
    text audience
    jsonb config
    bytea secret_enc "null"
    text_array allowed_email_domains
    boolean require_email_verified
    boolean is_enabled
    timestamptz created_at
    timestamptz updated_at
  }
  instance_sessions {
    uuid id PK
    uuid user_id FK "-> users"
    uuid realm_id FK "-> instance_auth_realms"
    bytea session_key UK
    inet ip "null"
    text user_agent "null"
    timestamptz auth_time
    timestamptz expires_at
    timestamptz absolute_expires_at
    timestamptz revoked_at "null"
    timestamptz created_at
  }
  organization_grants {
    uuid id PK
    uuid workspace_id
    uuid grantor_org_id FK "-> workspace_organizations"
    uuid grantee_org_id
    text scope_type
    uuid scope_id FK "-> teams"
    text level
    timestamptz expires_at
    uuid granted_by_id FK "-> users"
    text note "null"
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  users {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  user_sessions {
    uuid id PK
  }
  role_assignments {
    uuid id PK
  }
  roles {
    uuid id PK
  }
  customers {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  teams {
    uuid id PK
  }
  workspace_organizations {
    uuid workspace_id PK
    uuid organization_id PK,FK "-> organizations"
  }
  workspaces {
    uuid id PK
  }
  users ||--o{ app_users : "created_by_id"
  workspace_members ||--o| app_users : "user_id (tenant)"
  oauth_apps |o--o{ app_users : "oauth_app_id (tenant)"
  users ||--o{ api_keys : "created_by_id"
  users |o--o{ api_keys : "revoked_by_id"
  workspace_members ||--o{ api_keys : "owner_user_id (tenant)"
  user_sessions |o--o{ api_keys : "session_id"
  users |o--o{ oauth_apps : "approved_by_id"
  users ||--o{ oauth_apps : "created_by_id"
  users ||--o{ oauth_grants : "acting_user_id"
  users ||--o{ oauth_grants : "grantor_user_id"
  oauth_apps ||--o{ oauth_grants : "oauth_app_id (tenant)"
  oauth_apps ||..o{ oauth_auth_codes : "oauth_app_id"
  users ||..o{ oauth_auth_codes : "grantor_user_id"
  oauth_apps |o--o{ oauth_auth_requests : "oauth_app_id (tenant)"
  users ||--o{ oauth_auth_requests : "grantor_user_id"
  oauth_grants ||--o{ oauth_auth_requests : "grant_id (tenant)"
  oauth_tokens |o--o{ oauth_auth_requests : "rotated_to_id (tenant)"
  user_sessions |o--o{ oauth_auth_requests : "session_id"
  users |o--o{ access_requests : "decided_by_id"
  workspace_members ||--o{ access_requests : "requester_user_id (tenant)"
  role_assignments |o--o{ access_requests : "granted_assignment_id (tenant)"
  users |o--o{ elevations : "approved_by_id"
  workspace_members ||--o{ elevations : "user_id (tenant)"
  roles ||--o{ elevations : "role_id (tenant)"
  customers |o--o{ view_as_sessions : "target_customer_id (tenant)"
  roles |o--o{ view_as_sessions : "target_role_id (tenant)"
  users |o--o{ view_as_sessions : "target_user_id"
  workspace_members ||--o{ view_as_sessions : "admin_user_id (tenant)"
  users |o--o{ access_reviews : "reviewer_user_id"
  users |o--o{ access_review_items : "decided_by_id"
  users |o--o{ access_review_items : "user_id"
  access_reviews ||--o{ access_review_items : "review_id (tenant)"
  roles |o--o{ access_review_items : "role_id (tenant)"
  users |o--o{ issue_shares : "revoked_by_id"
  issues ||--o{ issue_shares : "issue_id (tenant)"
  workspace_members |o--o{ issue_shares : "user_id (tenant)"
  customers |o--o{ issue_shares : "customer_id (tenant)"
  workspace_members ||--o{ issue_shares : "created_by_id (tenant)"
  users |o--o{ instance_admins : "granted_by_id"
  users ||--o| instance_admins : "user_id"
  users ||--o{ instance_sessions : "user_id"
  instance_auth_realms ||--o{ instance_sessions : "realm_id"
  teams ||--o{ organization_grants : "scope_id (tenant)"
  workspace_organizations ||--o{ organization_grants : "grantor_org_id (tenant)"
  users ||..o{ organization_grants : "granted_by_id"
  users |o..o{ organization_grants : "revoked_by_id"
  oauth_grants ||..o{ oauth_tokens : "issues (erd)"
  workspaces ||..o{ access_reviews : "runs (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`app_users`](../tables/01-identity-access.md#app_users) | 10 | `id` | 3 | 0 | - |
| [`api_keys`](../tables/01-identity-access.md#api_keys) | 20 | `id` | 4 | 1 | - |
| [`oauth_apps`](../tables/01-identity-access.md#oauth_apps) | 18 | `id` | 2 | 5 | - |
| [`oauth_grants`](../tables/01-identity-access.md#oauth_grants) | 13 | `id` | 3 | 2 | - |
| [`oauth_auth_codes`](../tables/01-identity-access.md#oauth_auth_codes) | 12 | `code_hash` | 2 | 0 | - |
| [`oauth_tokens`](../tables/01-identity-access.md#oauth_tokens) | 8 | - | 1 | 1 | - |
| [`oauth_auth_requests`](../tables/01-identity-access.md#oauth_auth_requests) | 26 | `id` | 5 | 0 | - |
| [`access_requests`](../tables/01-identity-access.md#access_requests) | 18 | `id` | 3 | 0 | - |
| [`elevations`](../tables/01-identity-access.md#elevations) | 18 | `id` | 3 | 1 | - |
| [`view_as_sessions`](../tables/01-identity-access.md#view_as_sessions) | 16 | `id` | 4 | 0 | - |
| [`access_reviews`](../tables/01-identity-access.md#access_reviews) | 13 | `id` | 2 | 1 | - |
| [`access_review_items`](../tables/01-identity-access.md#access_review_items) | 14 | `id` | 4 | 0 | - |
| [`issue_shares`](../tables/01-identity-access.md#issue_shares) | 13 | `id` | 5 | 0 | - |
| [`instance_admins`](../tables/01-identity-access.md#instance_admins) | 7 | `user_id` | 2 | 1 | instance-level |
| [`instance_auth_realms`](../tables/01-identity-access.md#instance_auth_realms) | 12 | `id` | 0 | 2 | instance-level |
| [`instance_sessions`](../tables/01-identity-access.md#instance_sessions) | 11 | `id` | 2 | 0 | instance-level |
| [`organization_grants`](../tables/01-identity-access.md#organization_grants) | 15 | `id` | 4 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
