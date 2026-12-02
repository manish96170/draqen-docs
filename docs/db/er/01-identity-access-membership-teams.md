# Identity and access: Membership, invitations, organisations, teams

Domain `identity-access` (data-model file `01-identity-access.md`). 11 tables, 39 relationships drawn, 7 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  domain_join_rules {
    uuid id PK
    uuid workspace_id
    citext domain
    text member_type FK "-> roles"
    uuid customer_id FK "-> customers"
    uuid role_id FK "-> roles"
    uuid realm_id "null"
    uuid_array team_ids
    text mode
    boolean create_contacts_from_email
    timestamptz verified_at "null"
    uuid verified_by_id FK "-> users"
    boolean is_enabled
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_members {
    uuid id PK
    uuid workspace_id
    uuid user_id FK "-> users"
    text member_type FK "-> roles"
    uuid role_id FK "-> roles"
    text status
    uuid customer_id FK "-> customers"
    uuid organization_id FK "-> workspace_organizations"
    text title "null"
    timestamptz expires_at "null"
    uuid invited_by_id FK "-> users"
    timestamptz joined_at "null"
    timestamptz last_active_at "null"
    timestamptz suspended_at "null"
    uuid suspended_by_id FK "-> users"
    timestamptz removed_at "null"
    uuid removed_by_id FK "-> users"
    boolean counts_as_seat
    bigint authz_epoch
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  invitations {
    uuid id PK
    uuid workspace_id
    citext email
    text member_type FK "-> roles"
    uuid role_id FK "-> roles"
    uuid customer_id FK "-> customers"
    uuid organization_id FK "-> organizations"
    uuid realm_id FK "-> auth_realms"
    timestamptz member_expires_at "null"
    bytea token_hash UK
    text status
    timestamptz expires_at
    uuid invited_by_id FK "-> users"
    uuid accepted_by_id FK "-> users"
    timestamptz accepted_at "null"
    timestamptz revoked_at "null"
    timestamptz last_sent_at "null"
    smallint send_count
    uuid batch_id "null"
    text message "null"
    timestamptz created_at
    timestamptz updated_at
  }
  invitation_teams {
    uuid workspace_id
    uuid invitation_id PK,FK "-> invitations"
    uuid team_id PK,FK "-> teams"
    text team_role
    timestamptz created_at
  }
  invitation_shares {
    uuid id PK
    uuid workspace_id
    uuid invitation_id FK "-> invitations"
    uuid issue_id FK "-> issues"
    text level
    text note "null"
    timestamptz created_at
    timestamptz updated_at
  }
  organizations {
    uuid id PK
    citext slug
    text name
    text status
    timestamptz created_at
    timestamptz updated_at
  }
  workspace_organizations {
    uuid workspace_id PK
    uuid organization_id PK,FK "-> organizations"
    text status
    timestamptz joined_at
  }
  teams {
    uuid id PK
    uuid workspace_id
    citext key
    text name
    text description "null"
    text icon "null"
    text color "null"
    text sort_key
    boolean is_private
    uuid parent_team_id FK "-> teams"
    uuid organization_id FK "-> organizations"
    uuid default_workflow_id FK "-> workflows"
    timestamptz key_locked_at "null"
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    uuid created_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
    int version
  }
  team_key_aliases {
    uuid id PK
    uuid workspace_id
    uuid team_id FK "-> teams"
    boolean reserved_only
    timestamptz purged_at "null"
    citext key
    timestamptz retired_at
    uuid retired_by_id FK "-> users"
    timestamptz created_at
  }
  team_closure {
    uuid workspace_id
    uuid ancestor_id PK,FK "-> teams"
    uuid descendant_id PK,FK "-> teams"
    smallint depth
  }
  team_members {
    uuid workspace_id
    uuid team_id PK,FK "-> teams"
    uuid user_id PK,FK "-> workspace_members"
    text team_role
    uuid added_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  users {
    uuid id PK
  }
  customers {
    uuid id PK
  }
  roles {
    uuid id PK
  }
  auth_realms {
    uuid id PK
  }
  issues {
    uuid id PK
  }
  workflows {
    uuid id PK
  }
  workspaces {
    uuid id PK
  }
  users |o--o{ domain_join_rules : "created_by_id"
  customers |o--o{ domain_join_rules : "customer_id (tenant)"
  users |o--o{ domain_join_rules : "verified_by_id"
  roles ||--o{ domain_join_rules : "role_id, member_type (tenant)"
  customers |o--o{ workspace_members : "customer_id (tenant)"
  workspace_organizations |o--o{ workspace_members : "organization_id (tenant)"
  users |o--o{ workspace_members : "invited_by_id"
  users |o--o{ workspace_members : "removed_by_id"
  users |o--o{ workspace_members : "suspended_by_id"
  users ||--o| workspace_members : "user_id"
  roles ||--o{ workspace_members : "role_id, member_type (tenant)"
  users |o--o{ invitations : "accepted_by_id"
  customers |o--o{ invitations : "customer_id (tenant)"
  users ||--o{ invitations : "invited_by_id"
  organizations |o--o{ invitations : "organization_id"
  roles ||--o{ invitations : "role_id, member_type (tenant)"
  auth_realms |o--o{ invitations : "realm_id (tenant)"
  invitations ||--o{ invitation_teams : "invitation_id (tenant)"
  teams ||--o{ invitation_teams : "team_id (tenant)"
  invitations ||--o{ invitation_shares : "invitation_id (tenant)"
  issues ||--o{ invitation_shares : "issue_id (tenant)"
  organizations ||--o| workspace_organizations : "organization_id"
  users |o--o{ teams : "created_by_id"
  workflows |o--o{ teams : "default_workflow_id (tenant)"
  organizations |o--o{ teams : "organization_id"
  teams |o--o{ teams : "parent_team_id (tenant)"
  users |o--o{ team_key_aliases : "retired_by_id"
  teams |o--o{ team_key_aliases : "team_id (tenant)"
  teams ||--o{ team_closure : "ancestor_id (tenant)"
  teams ||--o{ team_closure : "descendant_id (tenant)"
  users |o--o{ team_members : "added_by_id"
  teams ||--o{ team_members : "team_id (tenant)"
  workspace_members ||--o{ team_members : "user_id (tenant)"
  workspaces ||..o{ workspace_members : "has (erd)"
  workspaces ||..o{ domain_join_rules : "has (erd)"
  workspaces ||..o{ invitations : "issues (erd)"
  workspaces ||..o{ teams : "owns (erd)"
  workspaces ||..o{ workspace_organizations : "hosts (erd)"
  organizations ||..o{ workspace_members : "employs (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`domain_join_rules`](../tables/01-identity-access.md#domain_join_rules) | 16 | `id` | 5 | 0 | - |
| [`workspace_members`](../tables/01-identity-access.md#workspace_members) | 22 | `id` | 9 | 72 | - |
| [`invitations`](../tables/01-identity-access.md#invitations) | 22 | `id` | 7 | 2 | - |
| [`invitation_teams`](../tables/01-identity-access.md#invitation_teams) | 5 | `invitation_id`, `team_id` | 2 | 0 | - |
| [`invitation_shares`](../tables/01-identity-access.md#invitation_shares) | 8 | `id` | 2 | 0 | - |
| [`organizations`](../tables/01-identity-access.md#organizations) | 6 | `id` | 0 | 4 | instance-level |
| [`workspace_organizations`](../tables/01-identity-access.md#workspace_organizations) | 4 | `workspace_id`, `organization_id` | 2 | 4 | instance-level |
| [`teams`](../tables/01-identity-access.md#teams) | 19 | `id` | 5 | 53 | - |
| [`team_key_aliases`](../tables/01-identity-access.md#team_key_aliases) | 9 | `id` | 2 | 0 | - |
| [`team_closure`](../tables/01-identity-access.md#team_closure) | 4 | `ancestor_id`, `descendant_id` | 2 | 0 | - |
| [`team_members`](../tables/01-identity-access.md#team_members) | 7 | `team_id`, `user_id` | 3 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
