# Identity and access: Permissions, roles, groups

Domain `identity-access` (data-model file `01-identity-access.md`). 6 tables, 15 relationships drawn, 6 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  permission_atoms {
    text atom PK
    text kind
    text pattern_regex "null"
    text referent "null"
    boolean is_baseline
    boolean is_instance
    text_array allowed_member_types
    text_array applicable_scopes
    text api_scope
    boolean is_protected
    text entitlement_key "null"
    text audit_level
    text since_version
    timestamptz deprecated_at "null"
  }
  roles {
    uuid id PK
    uuid workspace_id
    text system_key "null"
    text name
    jsonb name_i18n
    text description "null"
    jsonb description_i18n
    text member_type FK "-> roles"
    uuid base_role_id FK "-> roles"
    boolean is_protected
    text blueprint_ref "null"
    int published_version
    text sort_key
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  role_permissions {
    uuid id PK
    uuid workspace_id
    uuid role_id FK "-> roles"
    text permission FK "-> permission_atoms"
    text effect
    jsonb condition "null"
    text scope_type
    uuid scope_id "null"
    timestamptz orphaned_at "null"
    text note "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  role_assignments {
    uuid id PK
    uuid workspace_id
    text subject_type
    uuid user_id FK "-> workspace_members"
    uuid group_id FK "-> groups"
    text subject_member_type FK "-> roles"
    uuid role_id FK "-> roles"
    text scope_type
    uuid scope_id "null"
    text access_level "null"
    text source
    uuid source_ref_id "null"
    timestamptz expires_at "null"
    text reason "null"
    uuid granted_by_id FK "-> users"
    timestamptz revoked_at "null"
    uuid revoked_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  groups {
    uuid id PK
    uuid workspace_id
    text name
    text description "null"
    text member_type
    text source
    text external_id "null"
    uuid customer_id FK "-> customers"
    uuid organization_id FK "-> workspace_organizations"
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  group_members {
    uuid workspace_id
    uuid group_id PK,FK "-> groups"
    uuid user_id PK,FK "-> workspace_members"
    text member_type FK "-> workspace_members"
    text source
    timestamptz created_at
  }
  users {
    uuid id PK
  }
  workspace_members {
    uuid id PK
  }
  customers {
    uuid id PK
  }
  workspace_organizations {
    uuid workspace_id PK
    uuid organization_id PK,FK "-> organizations"
  }
  workspaces {
    uuid id PK
  }
  elevations {
    uuid id PK
  }
  roles ||--o{ roles : "base_role_id, member_type"
  users |o--o{ role_permissions : "created_by_id"
  roles ||--o{ role_permissions : "role_id (tenant)"
  permission_atoms ||--o{ role_permissions : "permission"
  workspace_members ||--o{ role_assignments : "user_id, subject_member_type (tenant)"
  groups ||--o{ role_assignments : "group_id, subject_member_type (tenant)"
  users |o--o{ role_assignments : "granted_by_id"
  users |o--o{ role_assignments : "revoked_by_id"
  roles ||--o{ role_assignments : "role_id, subject_member_type (tenant)"
  customers |o--o{ groups : "customer_id (tenant)"
  workspace_organizations |o--o{ groups : "organization_id (tenant)"
  groups ||--o{ group_members : "group_id, member_type (tenant)"
  workspace_members ||--o{ group_members : "user_id, member_type (tenant)"
  workspaces ||..o{ roles : "has (erd)"
  elevations ||..o{ role_assignments : "materialises (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`permission_atoms`](../tables/01-identity-access.md#permission_atoms) | 14 | `atom` | 0 | 1 | instance-level |
| [`roles`](../tables/01-identity-access.md#roles) | 17 | `id` | 2 | 14 | - |
| [`role_permissions`](../tables/01-identity-access.md#role_permissions) | 13 | `id` | 3 | 0 | - |
| [`role_assignments`](../tables/01-identity-access.md#role_assignments) | 19 | `id` | 6 | 1 | - |
| [`groups`](../tables/01-identity-access.md#groups) | 13 | `id` | 2 | 6 | - |
| [`group_members`](../tables/01-identity-access.md#group_members) | 6 | `group_id`, `user_id` | 2 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
