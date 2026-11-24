# Identity and access: Tenancy, users and authentication

Domain `identity-access` (data-model file `01-identity-access.md`). 11 tables, 15 relationships drawn, 2 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  workspaces {
    uuid id PK
    citext slug UK
    text name
    text status
    text mode
    jsonb security_policy
    bigint roles_epoch
    text suspended_reason "null"
    timestamptz suspended_at "null"
    uuid created_by_id FK "-> users"
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  users {
    uuid id PK
    text kind
    citext email "null"
    timestamptz email_verified_at "null"
    text name
    text avatar_url "null"
    timestamptz claimed_at "null"
    text status
    boolean is_instance_admin
    uuid merged_into_user_id FK "-> users"
    timestamptz last_seen_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  auth_identities {
    uuid id PK
    uuid user_id FK "-> users"
    text provider
    text issuer
    text subject
    citext email_at_provider "null"
    jsonb claims
    timestamptz last_login_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  local_credentials {
    uuid user_id PK,FK "-> users"
    text password_hash
    timestamptz password_updated_at
    bytea totp_secret_enc "null"
    timestamptz totp_enabled_at "null"
    text_array recovery_codes_hash
    int failed_attempts
    bigint totp_last_step "null"
    timestamptz locked_until "null"
    timestamptz created_at
    timestamptz updated_at
  }
  auth_realms {
    uuid id PK
    uuid workspace_id
    text name
    text member_type
    text provider
    text issuer "null"
    text audience "null"
    jsonb config
    bytea secret_enc "null"
    timestamptz verified_at "null"
    text_array allowed_email_domains
    boolean require_email_verified
    boolean is_default
    boolean is_enabled
    timestamptz last_tested_at "null"
    boolean last_test_ok "null"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  saml_realm_config {
    uuid realm_id PK,FK "-> auth_realms"
    uuid workspace_id
    text idp_entity_id
    text idp_sso_url
    text idp_sso_binding
    text idp_slo_url "null"
    text idp_metadata_url "null"
    text idp_metadata_xml "null"
    text sp_entity_id UK
    text acs_url
    text slo_url "null"
    text name_id_format
    boolean sign_authn_requests
    boolean want_assertions_signed
    boolean want_assertions_encrypted
    boolean force_authn
    integer max_auth_age_s "null"
    integer clock_skew_s
    boolean jit_provisioning
    uuid jit_default_role_id "null"
    jsonb attribute_map
    jsonb group_role_map
    boolean slo_enabled
    timestamptz metadata_refreshed_at "null"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  saml_certificates {
    uuid id PK
    uuid workspace_id
    uuid realm_id FK "-> auth_realms"
    text use
    text status
    text cert_pem
    text fingerprint_sha256
    timestamptz not_before
    timestamptz not_after
    bytea private_key_enc "null"
    uuid rotated_from_id "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  auth_challenges {
    uuid id PK
    uuid workspace_id "null"
    uuid realm_id FK "-> auth_realms"
    uuid instance_realm_id FK "-> instance_auth_realms"
    citext email "null"
    uuid user_id FK "-> users"
    jsonb payload
    text purpose
    bytea code_hash UK
    smallint attempts
    timestamptz expires_at
    timestamptz consumed_at "null"
    inet ip "null"
    timestamptz created_at
  }
  session_refresh_tokens {
    uuid id PK
    uuid workspace_id
    uuid session_id FK "-> user_sessions"
    uuid family_id
    bytea token_hash UK
    timestamptz expires_at
    timestamptz used_at "null"
    uuid rotated_to_id "null"
    timestamptz revoked_at "null"
    timestamptz created_at
  }
  auth_signing_keys {
    text kid PK
    text alg
    jsonb public_jwk
    bytea private_key_enc "null"
    text status
    timestamptz not_before
    timestamptz retire_after "null"
    timestamptz created_at
  }
  user_sessions {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> workspace_members"
    uuid realm_id FK "-> auth_realms"
    bytea session_key
    text client
    text user_agent "null"
    inet ip "null"
    inet last_ip "null"
    timestamptz auth_time "null"
    timestamptz last_seen_at
    text sso_session_ref "null"
    text_array amr
    timestamptz mfa_verified_at "null"
    text provider
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    timestamptz created_at
  }
  instance_auth_realms {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  users |o--o{ workspaces : "created_by_id"
  users |o--o{ users : "merged_into_user_id"
  users ||--o{ auth_identities : "user_id"
  users ||--o| local_credentials : "user_id"
  auth_realms ||--o| saml_realm_config : "realm_id (tenant)"
  users |o--o{ saml_certificates : "created_by_id"
  auth_realms ||--o{ saml_certificates : "realm_id (tenant)"
  users |o--o{ auth_challenges : "user_id"
  auth_realms |o--o{ auth_challenges : "realm_id (tenant)"
  instance_auth_realms |o--o{ auth_challenges : "instance_realm_id"
  user_sessions ||--o{ session_refresh_tokens : "session_id (tenant)"
  users |o--o{ user_sessions : "revoked_by_id"
  workspace_members ||--o{ user_sessions : "user_id (tenant)"
  auth_realms |o--o{ user_sessions : "realm_id (tenant)"
  workspaces ||..o{ auth_realms : "defines (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`workspaces`](../tables/01-identity-access.md#workspaces) | 14 | `id` | 1 | 14 | - |
| [`users`](../tables/01-identity-access.md#users) | 13 | `id` | 1 | 141 | - |
| [`auth_identities`](../tables/01-identity-access.md#auth_identities) | 10 | `id` | 1 | 0 | - |
| [`local_credentials`](../tables/01-identity-access.md#local_credentials) | 11 | `user_id` | 1 | 0 | - |
| [`auth_realms`](../tables/01-identity-access.md#auth_realms) | 19 | `id` | 1 | 5 | - |
| [`saml_realm_config`](../tables/01-identity-access.md#saml_realm_config) | 27 | `realm_id` | 1 | 0 | - |
| [`saml_certificates`](../tables/01-identity-access.md#saml_certificates) | 14 | `id` | 2 | 0 | - |
| [`auth_challenges`](../tables/01-identity-access.md#auth_challenges) | 14 | `id` | 3 | 0 | - |
| [`session_refresh_tokens`](../tables/01-identity-access.md#session_refresh_tokens) | 10 | `id` | 1 | 0 | - |
| [`auth_signing_keys`](../tables/01-identity-access.md#auth_signing_keys) | 8 | `kid` | 0 | 0 | instance-level |
| [`user_sessions`](../tables/01-identity-access.md#user_sessions) | 18 | `id` | 3 | 4 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
