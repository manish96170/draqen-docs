# Service desk: Customers, contacts, requests

Domain `service-desk` (data-model file `05-service-desk.md`). 11 tables, 31 relationships drawn, 11 stub entities for tables of other subsystems.

**Legend.** `PK` primary key, `FK` foreign key (comment shows the target table), `UK` single-column unique. Solid line = FK stated in the data-model doc; dotted line = inferred from the `<x>_id` column name or taken only from the doc ERD. Crow-foot: `||` exactly one parent, `|o` optional parent (nullable FK), `o{` many children, `o|` at most one child. Edge label = FK column(s); `(tenant)` = composite tenant FK `(workspace_id, x_id) -> x(workspace_id, id)`. Entities drawn with only their PK are **stubs**: tables defined in another subsystem or domain. Every tenant table also carries `workspace_id` (FK to `workspaces`, omitted from the lines to keep them readable).

```mermaid
erDiagram
  customer_tiers {
    uuid id PK
    uuid workspace_id
    text key
    text name
    text color "null"
    text sort_key
    uuid sla_policy_id FK "-> sla_policies"
    uuid sla_calendar_id FK "-> calendars"
    boolean is_default
    timestamptz archived_at "null"
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  customers {
    uuid id PK
    uuid workspace_id
    text name
    text slug
    text status
    uuid tier_id FK "-> customer_tiers"
    uuid organization_id FK "-> workspace_organizations"
    uuid owner_id FK "-> users"
    jsonb description_json "null"
    text description_text "null"
    text website_url "null"
    uuid logo_file_id FK "-> files"
    text contract_plan "null"
    date contract_start "null"
    date contract_end "null"
    bigint arr_cents "null"
    char currency "null"
    bigint arr_base_cents "null"
    text arr_base_fx_version "null"
    text visibility_mode "null"
    jsonb visibility_filter "null"
    int visibility_filter_version
    uuid hide_label_id FK "-> labels"
    text assignee_display "null"
    uuid sla_policy_id FK "-> sla_policies"
    uuid sla_calendar_id "null"
    smallint health_score "null"
    text health_band "null"
    jsonb health_signals "null"
    timestamptz health_computed_at "null"
    int open_issue_count
    int breached_open_count
    timestamptz last_activity_at "null"
    uuid merged_into_customer_id FK "-> customers"
    text origin
    uuid import_job_id FK "-> import_jobs"
    text more_columns "+8 more, see tables doc"
  }
  customer_health_configs {
    uuid id PK
    uuid workspace_id UK
    boolean is_enabled
    smallint window_days
    jsonb weights
    jsonb bands
    jsonb signal_params
    text recompute_cron
    int version
    timestamptz created_at
    timestamptz updated_at
  }
  customer_domains {
    uuid id PK
    uuid workspace_id
    uuid customer_id FK "-> customers"
    citext domain
    boolean create_contacts_from_email
    timestamptz verified_at "null"
    uuid verified_by_id FK "-> users"
    text verification_token "null"
    timestamptz created_at
    timestamptz updated_at
  }
  customer_contacts {
    uuid id PK
    uuid workspace_id
    uuid customer_id FK "-> customers"
    uuid user_id FK "-> users"
    citext email
    text name "null"
    text title "null"
    text phone "null"
    boolean is_primary
    boolean is_billing_contact
    text locale FK "-> languages"
    text source
    text status
    timestamptz last_seen_at "null"
    timestamptz invited_at "null"
    uuid invitation_id "null"
    timestamptz archived_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  customer_requests {
    uuid id PK
    uuid workspace_id
    uuid customer_id FK "-> customers"
    uuid contact_id FK "-> customer_contacts"
    text source
    text source_ref "null"
    uuid source_email_message_id FK "-> email_messages"
    text title "null"
    jsonb body_json
    text body_text
    text state
    smallint needs_priority "null"
    text created_by_type
    uuid created_by_id "null"
    text origin
    text external_ref "null"
    tsvector search
    timestamptz archived_at "null"
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  customer_request_issues {
    uuid id PK
    uuid workspace_id
    uuid request_id PK,FK "-> customer_requests"
    uuid issue_id PK,FK "-> issues"
    uuid customer_id FK "-> customers"
    uuid linked_by_id FK "-> users"
    timestamptz linked_at
    timestamptz created_at
    timestamptz updated_at
  }
  customer_notes {
    uuid id PK
    uuid workspace_id
    uuid customer_id FK "-> customers"
    uuid author_id
    jsonb body_json
    text body_text
    boolean is_pinned
    timestamptz edited_at "null"
    timestamptz deleted_at "null"
    timestamptz created_at
    timestamptz updated_at
  }
  customer_merges {
    uuid id PK
    uuid workspace_id
    uuid source_customer_id FK "-> customers"
    uuid target_customer_id FK "-> customers"
    uuid performed_by_id FK "-> users"
    timestamptz performed_at
    timestamptz undo_until
    text state
    text error "null"
    jsonb progress
    timestamptz undone_at "null"
    uuid undone_by_id FK "-> users"
    jsonb source_snapshot
    jsonb field_choices "null"
    timestamptz created_at
    timestamptz updated_at
  }
  customer_merge_items {
    uuid merge_id PK
    text entity_type PK
    uuid entity_id PK
  }
  customer_projects {
    uuid id PK
    uuid workspace_id
    uuid customer_id FK "-> customers"
    uuid project_id FK "-> projects"
    uuid linked_by_id FK "-> users"
    timestamptz created_at
    timestamptz updated_at
  }
  calendars {
    uuid id PK
  }
  sla_policies {
    uuid id PK
  }
  labels {
    uuid id PK
  }
  import_jobs {
    uuid id PK
  }
  files {
    uuid id PK
  }
  workspace_organizations {
    uuid workspace_id PK
    uuid organization_id PK,FK "-> organizations"
  }
  users {
    uuid id PK
  }
  languages {
    text code PK
  }
  email_messages {
    uuid id PK
  }
  issues {
    uuid id PK
    uuid client_id PK
  }
  projects {
    uuid id PK
  }
  calendars |o--o{ customer_tiers : "sla_calendar_id (tenant)"
  sla_policies |o--o{ customer_tiers : "sla_policy_id (tenant)"
  labels |o--o{ customers : "hide_label_id (tenant)"
  import_jobs |o--o{ customers : "import_job_id (tenant)"
  files |o--o{ customers : "logo_file_id (tenant)"
  customers |o--o{ customers : "merged_into_customer_id (tenant)"
  sla_policies |o--o{ customers : "sla_policy_id (tenant)"
  customer_tiers |o--o{ customers : "tier_id (tenant)"
  workspace_organizations |o--o{ customers : "organization_id (tenant)"
  users |o--o{ customers : "owner_id"
  customers ||--o{ customer_domains : "customer_id (tenant)"
  users |o..o{ customer_domains : "verified_by_id"
  customers ||--o{ customer_contacts : "customer_id (tenant)"
  users |o--o| customer_contacts : "user_id"
  languages |o--o{ customer_contacts : "locale"
  customer_contacts |o--o{ customer_requests : "contact_id (tenant)"
  customers ||--o{ customer_requests : "customer_id (tenant)"
  email_messages |o--o{ customer_requests : "source_email_message_id (tenant)"
  customers ||--o{ customer_request_issues : "customer_id (tenant)"
  issues ||--o{ customer_request_issues : "issue_id (tenant)"
  customer_requests ||--o{ customer_request_issues : "request_id (tenant)"
  users |o..o{ customer_request_issues : "linked_by_id"
  customers ||--o{ customer_notes : "customer_id (tenant)"
  customers ||--o{ customer_merges : "source_customer_id (tenant)"
  customers ||--o{ customer_merges : "target_customer_id (tenant)"
  users ||..o{ customer_merges : "performed_by_id"
  users |o..o{ customer_merges : "undone_by_id"
  customers ||--o{ customer_projects : "customer_id (tenant)"
  projects ||--o{ customer_projects : "project_id (tenant)"
  users |o..o{ customer_projects : "linked_by_id"
  customer_merges ||..o{ customer_merge_items : "lists (erd)"
```

## Tables in this diagram

| Table | Columns | PK | Outgoing FKs | Incoming FKs | Tags |
|---|---|---|---|---|---|
| [`customer_tiers`](../tables/05-service-desk.md#customer_tiers) | 13 | `id` | 2 | 1 | - |
| [`customers`](../tables/05-service-desk.md#customers) | 44 | `id` | 8 | 21 | - |
| [`customer_health_configs`](../tables/05-service-desk.md#customer_health_configs) | 11 | `id` | 0 | 0 | - |
| [`customer_domains`](../tables/05-service-desk.md#customer_domains) | 10 | `id` | 2 | 0 | - |
| [`customer_contacts`](../tables/05-service-desk.md#customer_contacts) | 19 | `id` | 3 | 3 | - |
| [`customer_requests`](../tables/05-service-desk.md#customer_requests) | 21 | `id` | 3 | 1 | - |
| [`customer_request_issues`](../tables/05-service-desk.md#customer_request_issues) | 9 | `request_id`, `issue_id` | 4 | 0 | - |
| [`customer_notes`](../tables/05-service-desk.md#customer_notes) | 11 | `id` | 1 | 0 | - |
| [`customer_merges`](../tables/05-service-desk.md#customer_merges) | 16 | `id` | 4 | 1 | - |
| [`customer_merge_items`](../tables/05-service-desk.md#customer_merge_items) | 3 | `merge_id`, `entity_type`, `entity_id` | 1 | 0 | - |
| [`customer_projects`](../tables/05-service-desk.md#customer_projects) | 7 | `id` | 3 | 0 | - |

Back to [index](../README.md) · [overview](00-overview.md) · [relationships](../relationships.md)
